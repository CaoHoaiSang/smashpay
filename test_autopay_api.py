"""SePay webhook marks transfers paid: session transfers, debts, fund deposits, sign-up deposits."""

import json
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-autopay-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

SEPAY_ID = [9000]


AUTOPAY_ON = {"value": True}


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    import api.routes_autopay as routes

    AUTOPAY_ON["value"] = True  # Đợt 8.10: the site owner's switch, off by default
    monkeypatch.setattr(routes, "feature_on", lambda name: name == "autopay" and AUTOPAY_ON["value"])
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name):
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    ids = {}
    for n, acc in (("Tú", "0011223344"), ("Lan", ""), ("Minh", "")):
        body = {"name": n, "bank_id": "VCB" if acc else "", "account_no": acc, "account_name": "TRAN TU" if acc else ""}
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    return token, ids


def _session(client, token, ids, title, total=300000, people=("Tú", "Lan", "Minh")):
    pids = [ids[n] for n in people]
    sid = client.post("/api/sessions", headers=_auth(token), json={"title": title, "played_at": "2026-12-11", "participant_ids": pids}).json()["session"]["id"]
    body = {"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Tú"], "total_amount": total, "participant_ids": pids}
    assert client.post(f"/api/sessions/{sid}/expenses", headers=_auth(token), json=body).status_code in (200, 201)
    return sid


def _hook(client, token, member_id):
    res = client.post("/api/autopay/hooks", headers=_auth(token), json={"member_id": member_id})
    assert res.status_code == 200, res.text
    return next(h for h in res.json()["hooks"] if h["member_id"] == member_id)


def _send(client, hook, content, amount, sepay_id=None, key=None, kind="in", account="0011223344", sub=None):
    if sepay_id is None:
        SEPAY_ID[0] += 1
        sepay_id = SEPAY_ID[0]
    body = {"id": sepay_id, "gateway": "Vietcombank", "transactionDate": "2026-12-12 21:30:00", "accountNumber": account, "subAccount": sub,
            "code": None, "content": content, "transferType": kind, "transferAmount": amount, "accumulated": 9999999,
            "referenceCode": f"FT{sepay_id}", "description": f"BankAPINotify {content}"}
    path = "/api/hooks/sepay/" + hook["webhook_url"].rsplit("/", 1)[1]
    return client.post(path, content=json.dumps(body), headers={"Authorization": f"Apikey {key or hook['api_key']}", "Content-Type": "application/json"})


def _st(client, token, sid, frm):
    return next(s for s in client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"] if s["from_member_id"] == frm)


def test_session_transfer_marked_when_the_money_arrives():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Tiền Về")
        sid = _session(client, token, ids, "Cầu T6")
        assert "pay_code" not in _st(client, token, sid, ids["Lan"])  # nothing changes until a bank is linked

        hook = _hook(client, token, ids["Tú"])
        assert hook["webhook_url"].startswith("https://") and len(hook["api_key"]) >= 30
        code = _st(client, token, sid, ids["Lan"])["pay_code"]
        assert code.startswith("SP") and len(code) == 10
        assert _st(client, token, sid, ids["Minh"])["pay_code"] != code

        # wrong key / unknown hook
        assert _send(client, hook, f"{code} LAN", 100000, key="wrong-key").status_code == 401
        assert client.post("/api/hooks/sepay/nope", content="{}", headers={"Authorization": "Apikey x"}).status_code == 404
        # money out of the account, or a transfer without our code: ignored, nothing stored
        assert _send(client, hook, f"{code} LAN", 100000, kind="out").json() == {"success": True}
        assert _send(client, hook, "CHUYEN TIEN AN SANG", 100000).json() == {"success": True}
        # too little: kept open
        assert _send(client, hook, f"{code} LAN", 50000).status_code == 200
        assert _st(client, token, sid, ids["Lan"])["is_paid"] == 0
        # the right amount, the bank glued the words together
        res = _send(client, hook, f"MBVCB.991.{code.lower()}lan chuyen tien", 100000, sepay_id=777)
        assert res.json() == {"success": True}
        assert _st(client, token, sid, ids["Lan"])["is_paid"] == 1
        # SePay retries the same transfer: handled once
        assert _send(client, hook, f"{code} LAN", 100000, sepay_id=777).status_code == 200

        view = client.get("/api/autopay", headers=_auth(token)).json()
        results = [e["result"] for e in view["events"]]
        assert results == ["matched", "partial"]
        assert "Lan → Tú" in view["events"][0]["detail"]
        assert view["hooks"][0]["last_event_at"] and view["month_count"] == 2
        with db_cursor() as cur:
            cur.execute("SELECT * FROM bank_events")
            stored = [dict(r) for r in cur.fetchall()]
        assert all("LAN" not in json.dumps(r) and "9999999" not in json.dumps(r) for r in stored)  # no description, no balance

        # Minh pays too: the session is settled
        _send(client, hook, f"{_st(client, token, sid, ids['Minh'])['pay_code']} MINH", 100000)
        assert client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["session"]["status"] == "settled"


def test_debt_across_sessions_oldest_first():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Nợ Nhiều Buổi")
        s1 = _session(client, token, ids, "Buổi 1")
        s2 = _session(client, token, ids, "Buổi 2", total=240000)
        hook = _hook(client, token, ids["Tú"])
        pair = next(p for p in client.get("/api/debts", headers=_auth(token)).json()["pairs"] if p["from_member_id"] == ids["Minh"])
        assert pair["total"] == 180000 and pair["pay_code"].startswith("SP")
        _send(client, hook, f"{pair['pay_code']} MINH", 150000)
        assert [_st(client, token, s, ids["Minh"])["is_paid"] for s in (s1, s2)] == [1, 0]
        _send(client, hook, f"{pair['pay_code']} MINH", 90000)
        assert _st(client, token, s2, ids["Minh"])["is_paid"] == 1
        details = [e["detail"] for e in client.get("/api/autopay", headers=_auth(token)).json()["events"]]
        assert "còn 1 buổi" in details[1] and "dư" in details[0]


def test_fund_deposit_and_codes_stay_inside_their_group():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Quỹ Tự Ghi")
        client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Tú"], "monthly_amount": 200000})
        assert client.get("/api/fund", headers=_auth(token)).json()["pay_codes"] == {}
        hook = _hook(client, token, ids["Tú"])
        codes = client.get("/api/fund", headers=_auth(token)).json()["pay_codes"]
        lan_code = codes[str(ids["Lan"])]
        _send(client, hook, f"{lan_code} QUY LAN", 200000)
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert next(m for m in fund["members"] if m["member_id"] == ids["Lan"])["balance"] == 200000
        assert fund["cash"] == 200000

        # Another group's hook cannot use this group's code.
        other_token, other_ids = _group(client, "CLB Khác")
        other_hook = _hook(client, other_token, other_ids["Tú"])
        _send(client, other_hook, f"{lan_code} QUY LAN", 200000)
        assert client.get("/api/fund", headers=_auth(token)).json()["cash"] == 200000
        assert client.get("/api/autopay", headers=_auth(other_token)).json()["events"][0]["result"] == "unmatched"

        # Only the owner device creates hooks; members do not see the key.
        assert client.post("/api/autopay/hooks", headers=_auth(token), json={"member_id": ids["Lan"]}).status_code == 400  # no account
        rotated = client.post(f"/api/autopay/hooks/{hook['id']}/rotate", headers=_auth(token)).json()["hooks"][0]
        assert rotated["api_key"] != hook["api_key"]
        assert _send(client, hook, f"{lan_code} QUY LAN", 1000).status_code == 401  # old key
        assert client.delete(f"/api/autopay/hooks/{hook['id']}", headers=_auth(token)).json()["hooks"] == []
        assert client.get("/api/fund", headers=_auth(token)).json()["pay_codes"] == {}


def test_signup_deposit_for_two_names_from_one_phone():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Cọc Tự Ghi")
        assert client.post("/api/group/pro-trial", headers=_auth(token)).status_code == 200
        body = {"title": "Cầu tối", "date": "2026-12-18", "time": "19:00", "slots": 4, "deposit": 50000, "deposit_member_id": ids["Tú"]}
        sheet = client.post("/api/signups", headers=_auth(token), json=body).json()
        link = sheet["token"]
        for n in ("Vy", "Bảo"):
            client.post(f"/api/public/signups/{link}/entries", json={"name": n, "device_key": "phone-vy-12345"})
        assert all("pay_code" not in e for e in client.get(f"/api/public/signups/{link}").json()["going"])
        hook = _hook(client, token, ids["Tú"])
        going = client.get(f"/api/public/signups/{link}").json()["going"]
        code = going[0]["pay_code"]
        _send(client, hook, f"{code} COC VY BAO", 100000)
        going = client.get(f"/api/public/signups/{link}").json()["going"]
        assert [e["paid"] for e in going] == [True, True]
        assert "pay_code" not in going[0]


def test_pro_switch_blocks_new_links_for_free_groups(monkeypatch):
    import api.routes_autopay as routes

    selling = {"enabled": True, "price_month": 29000, "price_year": 249000, "autopay_pro_only": True}
    monkeypatch.setattr(routes, "pro_settings", lambda: dict(selling))
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Cần PRO")
        assert client.get("/api/autopay", headers=_auth(token)).json()["can_use"] is False
        assert client.post("/api/autopay/hooks", headers=_auth(token), json={"member_id": ids["Tú"]}).status_code == 402
        assert client.post("/api/group/pro-trial", headers=_auth(token)).status_code == 200
        assert client.post("/api/autopay/hooks", headers=_auth(token), json={"member_id": ids["Tú"]}).status_code == 200


def test_switch_off_blocks_new_links_but_connected_groups_keep_working():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Công Tắc SePay")
        sid = _session(client, token, ids, "Buổi có sẵn kết nối")
        hook = _hook(client, token, ids["Tú"])  # connected while the switch was on
        AUTOPAY_ON["value"] = False
        view = client.get("/api/autopay", headers=_auth(token)).json()
        assert view["enabled"] is False and view["hooks"]  # still shown to the group that has it
        code = next(s for s in client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"] if s["from_member_id"] == ids["Lan"])["pay_code"]
        assert code.startswith("SP")
        res = _send(client, hook, f"{code} chuyen tien", 100000)
        assert res.status_code == 200
        lan = next(s for s in client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()["settlements"] if s["from_member_id"] == ids["Lan"])
        assert lan["is_paid"]

        other, other_ids = _group(client, "CLB Chưa Kết Nối")
        res = client.post("/api/autopay/hooks", headers=_auth(other), json={"member_id": other_ids["Tú"]})
        assert res.status_code == 403
        fresh = client.get("/api/autopay", headers=_auth(other)).json()
        assert fresh["enabled"] is False and fresh["hooks"] == []
        sid2 = _session(client, other, other_ids, "Buổi trả tay như cũ")
        transfers = client.get(f"/api/sessions/{sid2}", headers=_auth(other)).json()["settlements"]
        assert transfers and not any(s.get("pay_code") for s in transfers)
        mark = client.patch(f"/api/settlements/{transfers[0]['id']}", headers=_auth(other), json={"is_paid": True})
        assert mark.status_code == 200


def test_money_into_another_linked_account_pays_nothing():
    """One SePay login can link several bank accounts to one webhook (16/12/2026): a code only
    counts when the money reached the connected member's own account."""
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Nhiều Tài Khoản")
        sid = _session(client, token, ids, "Cầu T7")
        hook = _hook(client, token, ids["Tú"])
        code = _st(client, token, sid, ids["Lan"])["pay_code"]

        assert _send(client, hook, f"{code} LAN", 100000, account="9999888877").status_code == 200
        assert _st(client, token, sid, ids["Lan"])["is_paid"] == 0
        event = client.get("/api/autopay", headers=_auth(token)).json()["events"][0]
        assert event["result"] == "wrong_account" and "…8877" in event["detail"]

        # Paid into a virtual account of Tú's: SePay reports Tú's number as the sub-account.
        assert _send(client, hook, f"{code} LAN", 100000, account="5550001111", sub="0011223344").status_code == 200
        assert _st(client, token, sid, ids["Lan"])["is_paid"] == 1

        # Nothing reported at all (an older payload): still matched by the code, as before.
        minh = _st(client, token, sid, ids["Minh"])["pay_code"]
        assert _send(client, hook, f"{minh} MINH", 100000, account=None).status_code == 200
        assert _st(client, token, sid, ids["Minh"])["is_paid"] == 1
