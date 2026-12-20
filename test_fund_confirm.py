"""18/12/2026 (mẫu Q1–Q4): only the treasurer's phone, the Trưởng and Phó nhóm write the fund,
and an entry typed in for someone waits for that person to confirm it."""

import importlib.util
import os
import tempfile
from datetime import datetime, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-fund-confirm-")

import pytest
from fastapi.testclient import TestClient

import push_notify
from api.deps import reset_limiters
from api.routes_push import _push_limiter
from database import db_cursor, init_db
from main import app
from monetization import VN_TZ

PHONE_TU = "tu-phone-key-0003-confirm-aa"
PHONE_MINH = "minh-phone-key-0002-confirm"
PHONE_HOANG = "hoang-phone-key-0001-confirm"
PHONE_HOST = "host-phone-key-0009-confirm"
KEYS = {"p256dh": "p256dh-value-0123456789", "auth": "auth-secret-xyz"}

_VAPID_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "make_vapid_keys.py")
_spec = importlib.util.spec_from_file_location("smashpay_make_vapid_keys_fund", _VAPID_PATH)
_vapid_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_vapid_tools)


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    _push_limiter.clear()
    yield
    reset_limiters()


def _auth(token, device=None):
    headers = {"Authorization": f"Bearer {token}"}
    if device:
        headers["X-Device-Key"] = device
    return headers


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _setup(client, name="CLB Xác Nhận Quỹ"):
    created = client.post("/api/groups", json={"name": name}).json()
    owner = created["token"]
    ids = {n: client.post("/api/members", headers=_auth(owner), json={"name": n}).json()["id"] for n in ("Hoàng", "Tú", "Minh")}
    assert client.put("/api/fund/settings", headers=_auth(owner), json={"holder_member_id": ids["Hoàng"], "monthly_amount": 0}).status_code == 200
    invite = client.get("/api/group", headers=_auth(owner)).json()["invite_code"]
    phones = {}
    for who, key in (("Hoàng", PHONE_HOANG), ("Tú", PHONE_TU), ("Minh", PHONE_MINH)):
        tok = _member_token(client, owner, invite, f"Máy {who}")
        assert client.post("/api/fund/me", headers=_auth(tok, key), json={"member_id": ids[who], "device_key": key}).status_code == 200
        phones[who] = (tok, key)
    # Soát tiền 20/12/2026 (B02): the Trưởng nhóm vouches that this phone is the treasurer's;
    # rà 20/12/2026 (F11): and that the members' phones are theirs (or they checked in by QR).
    for who in ("Hoàng", "Tú", "Minh"):
        assert client.post(f"/api/fund/viewers/{ids[who]}/vouch", headers=_auth(owner)).status_code == 200
    return owner, ids, phones


def _entry(data, entry_id):
    return next(h for h in data["history"] if h.get("id") == entry_id)


def _add(client, token, device, member_id, amount, note=""):
    res = client.post("/api/fund/entries", headers=_auth(token, device), json={"member_id": member_id, "amount": amount, "note": note})
    assert res.status_code == 201, res.text
    data = res.json()
    return max(h["id"] for h in data["history"] if h.get("id")), data


def test_only_the_treasurer_and_the_leaders_write_the_fund():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client)
        tu_tok, tu_key = phones["Tú"]
        hoang_tok, hoang_key = phones["Hoàng"]
        # A plain member phone: no deposits, no deleting, no paying a session from the fund.
        denied = client.post("/api/fund/entries", headers=_auth(tu_tok, tu_key), json={"member_id": ids["Tú"], "amount": 100000})
        assert denied.status_code == 403 and "Mình đã chuyển" in denied.json()["detail"]
        assert client.get("/api/fund", headers=_auth(tu_tok, tu_key)).json()["can_write"] is False
        # The treasurer's phone (a member phone holding Hoàng's name) and the host do.
        assert client.get("/api/fund", headers=_auth(hoang_tok, hoang_key)).json()["can_write"] is True
        eid, _ = _add(client, hoang_tok, hoang_key, ids["Tú"], 100000)
        assert client.delete(f"/api/fund/entries/{eid}", headers=_auth(tu_tok, tu_key)).status_code == 403
        assert client.delete(f"/api/fund/entries/{eid}", headers=_auth(owner)).status_code == 200
        # A member phone cannot reset the Sổ quỹ link (that frees every name) nor free a name.
        assert client.post("/api/fund/share", headers=_auth(owner), json={}).status_code == 200
        assert client.post("/api/fund/share", headers=_auth(tu_tok, tu_key), json={"reset": True}).status_code == 403
        assert client.delete(f"/api/fund/viewers/{ids['Minh']}", headers=_auth(tu_tok, tu_key)).status_code == 403


def test_member_confirms_the_entry_written_for_them():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Xác Nhận Đúng")
        hoang_tok, hoang_key = phones["Hoàng"]
        tu_tok, tu_key = phones["Tú"]
        minh_tok, minh_key = phones["Minh"]
        eid, data = _add(client, hoang_tok, hoang_key, ids["Tú"], 100000, "nộp quỹ tháng 12")
        row = _entry(data, eid)
        assert row["confirm"] == "pending" and row["confirm_by"] == "member"
        assert row["added_by"] == "Hoàng" and row["added_role"] == "thủ quỹ"
        # It counts in the balance at once.
        tu_view = client.get("/api/fund", headers=_auth(tu_tok, tu_key)).json()
        assert tu_view["members"][0]["balance"] == 100000
        assert [t["id"] for t in tu_view["todo"] if t["todo"] == "confirm"] == [eid]
        # Nobody else's phone sees it waiting, and nobody else may answer it.
        assert client.get("/api/fund", headers=_auth(minh_tok, minh_key)).json()["todo"] == []
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(minh_tok, minh_key)).status_code == 403
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(hoang_tok, hoang_key)).status_code == 403
        done = client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(tu_tok, tu_key))
        assert done.status_code == 200, done.text
        assert _entry(done.json(), eid)["confirm"] == "confirmed" and done.json()["todo"] == []
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(tu_tok, tu_key)).status_code == 409


def test_wrong_entry_is_sent_back_fixed_and_confirmed_again():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Báo Sai")
        hoang_tok, hoang_key = phones["Hoàng"]
        tu_tok, tu_key = phones["Tú"]
        eid, _ = _add(client, hoang_tok, hoang_key, ids["Tú"], 150000)
        said = client.post(f"/api/fund/entries/{eid}/dispute", headers=_auth(tu_tok, tu_key), json={"amount": 200000, "note": "Mình chuyển 2 lần 100k"})
        assert said.status_code == 200, said.text
        row = _entry(said.json(), eid)
        assert row["confirm"] == "disputed" and row["dispute_amount"] == 200000 and "2 lần" in row["dispute_note"]
        # The treasurer sees it to look at again; a plain member phone cannot fix it.
        todo = client.get("/api/fund", headers=_auth(hoang_tok, hoang_key)).json()["todo"]
        assert [(t["id"], t["todo"]) for t in todo] == [(eid, "dispute")]
        assert client.post(f"/api/fund/entries/{eid}/fix", headers=_auth(tu_tok, tu_key), json={}).status_code == 403
        fixed = client.post(f"/api/fund/entries/{eid}/fix", headers=_auth(hoang_tok, hoang_key), json={})
        assert fixed.status_code == 200, fixed.text
        row = _entry(fixed.json(), eid)
        assert row["amount"] == 200000 and row["fixed_from"] == 150000 and row["confirm"] == "pending"
        tu_view = client.get("/api/fund", headers=_auth(tu_tok, tu_key)).json()
        assert tu_view["members"][0]["balance"] == 200000
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(tu_tok, tu_key)).status_code == 200
        # The money log says who did what.
        lines = [line for e in client.get("/api/money-log", headers=_auth(owner)).json()["entries"] for line in e["lines"]]
        assert any("Báo sai" in line for line in lines) and any("Sửa theo lời người nộp" in line for line in lines)


def test_not_sent_takes_the_entry_away_and_a_reply_asks_again():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Chưa Chuyển")
        tu_tok, tu_key = phones["Tú"]
        eid, _ = _add(client, owner, PHONE_HOST, ids["Tú"], 100000)
        client.post(f"/api/fund/entries/{eid}/dispute", headers=_auth(tu_tok, tu_key), json={"amount": 0, "note": "Mình chưa chuyển"})
        gone = client.post(f"/api/fund/entries/{eid}/fix", headers=_auth(owner, PHONE_HOST), json={}).json()
        assert all(h.get("id") != eid for h in gone["history"])
        assert next(m for m in gone["members"] if m["member_id"] == ids["Tú"])["balance"] == 0

        eid2, _ = _add(client, owner, PHONE_HOST, ids["Tú"], 100000)
        client.post(f"/api/fund/entries/{eid2}/dispute", headers=_auth(tu_tok, tu_key), json={"amount": 50000, "note": "50k thôi"})
        replied = client.post(f"/api/fund/entries/{eid2}/reply", headers=_auth(owner, PHONE_HOST), json={"note": "Mình thấy 100k về ngày 12"}).json()
        row = _entry(replied, eid2)
        assert row["confirm"] == "pending" and row["amount"] == 100000 and row["reply_note"] == "Mình thấy 100k về ngày 12"
        assert [t["id"] for t in client.get("/api/fund", headers=_auth(tu_tok, tu_key)).json()["todo"]] == [eid2]


def test_treasurer_entry_for_themself_waits_for_the_leader():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Tự Ghi")
        hoang_tok, hoang_key = phones["Hoàng"]
        tu_tok, tu_key = phones["Tú"]
        eid, data = _add(client, hoang_tok, hoang_key, ids["Hoàng"], 300000)
        row = _entry(data, eid)
        assert row["confirm_by"] == "leader" and row["confirmer"] == "Trưởng nhóm"
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(hoang_tok, hoang_key)).status_code == 403
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(tu_tok, tu_key)).status_code == 403
        lead = client.get("/api/fund", headers=_auth(owner, PHONE_HOST)).json()
        assert [t["id"] for t in lead["todo"]] == [eid]
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(owner, PHONE_HOST)).status_code == 200


def test_no_answer_in_seven_days_counts_as_right():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Bảy Ngày")
        tu_tok, tu_key = phones["Tú"]
        eid, _ = _add(client, owner, PHONE_HOST, ids["Tú"], 100000)
        old = (datetime.now(VN_TZ) - timedelta(days=8)).strftime("%Y-%m-%d %H:%M:%S")
        with db_cursor() as cur:
            cur.execute("UPDATE fund_entries SET asked_at = ? WHERE id = ?", (old, eid))
        view = client.get("/api/fund", headers=_auth(tu_tok, tu_key)).json()
        assert _entry(view, eid)["confirm"] == "auto" and view["todo"] == []
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(tu_tok, tu_key)).status_code == 409


def test_own_report_and_the_sso_quy_link():
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Link Quỹ")
        link = client.post("/api/fund/share", headers=_auth(owner), json={}).json()["share_token"]
        # The person's own "Mình đã chuyển", confirmed at that amount: nothing to confirm.
        client.post(f"/api/public/fund/{link}/me/paid", json={"device_key": PHONE_MINH, "amount": 100000})
        claim = client.get("/api/fund", headers=_auth(owner)).json()["claims"][0]
        ok = client.post(f"/api/fund/claims/{claim['id']}/confirm", headers=_auth(owner), json={}).json()
        row = next(h for h in ok["history"] if h.get("member_id") == ids["Minh"])
        assert row["confirm"] == "" and row["source"] == "claim"
        # An entry for Tú answered on the Sổ quỹ page by Tú's phone.
        eid, _ = _add(client, owner, PHONE_HOST, ids["Tú"], 120000)
        page = client.get(f"/api/public/fund/{link}", headers={"X-Device-Key": PHONE_TU}).json()
        assert next(h for h in page["me"]["history"] if h.get("id") == eid)["confirm"] == "pending"
        other = client.post(f"/api/public/fund/{link}/me/entries/{eid}/confirm", json={"device_key": PHONE_MINH})
        assert other.status_code == 403
        said = client.post(f"/api/public/fund/{link}/me/entries/{eid}/dispute", json={"device_key": PHONE_TU, "amount": 100000, "note": "100k thôi"})
        assert said.status_code == 200, said.text
        assert next(h for h in said.json()["me"]["history"] if h.get("id") == eid)["confirm"] == "disputed"


def test_fund_push_goes_to_the_phone_holding_the_name(monkeypatch):
    private, _public = _vapid_tools.make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", private)
    sent = []

    def fake(subscription, message, **kwargs):
        sent.append((subscription["endpoint"], message))
        return "ok"

    monkeypatch.setattr(push_notify, "send", fake)
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Báo Quỹ")
        tu_tok, tu_key = phones["Tú"]
        hoang_tok, hoang_key = phones["Hoàng"]
        for tok, key, who in ((tu_tok, tu_key, "Tú"), (hoang_tok, hoang_key, "Hoàng")):
            res = client.post(
                "/api/push/subscribe",
                headers=_auth(tok, key),
                json={"member_id": ids[who], "endpoint": f"https://fcm.googleapis.com/fcm/send/{who}", "keys": KEYS, "topic": "all"},
            )
            assert res.status_code == 200 and res.json()["fund"] is True, res.text
        assert client.get("/api/push/me", headers=_auth(tu_tok, tu_key)).json()["fund"] is True
        eid, _ = _add(client, hoang_tok, hoang_key, ids["Tú"], 100000)
        assert [s[0].rsplit("/", 1)[1] for s in sent] == ["Tú"]
        assert "Hoàng ghi bạn nộp quỹ 100.000đ" in sent[0][1]["body"] and f"quyxn={eid}" in sent[0][1]["url"]
        sent.clear()
        client.post(f"/api/fund/entries/{eid}/dispute", headers=_auth(tu_tok, tu_key), json={"amount": 0, "note": ""})
        assert [s[0].rsplit("/", 1)[1] for s in sent] == ["Hoàng"]
        # "all" off: the phone loses every topic.
        off = client.request("DELETE", "/api/push/subscribe", headers=_auth(tu_tok, tu_key), json={"endpoint": "", "topic": "all"}).json()
        assert off == {"subscribed": False, "stock": False, "fund": False}


def test_fund_switch_claims_the_name_or_says_why_not(monkeypatch):
    private, _public = _vapid_tools.make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", private)
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Giữ Tên")
        tu_tok, tu_key = phones["Tú"]
        # Tú's phone holds Tú in Sổ quỹ: asking for Minh's fund pushes is refused.
        res = client.post(
            "/api/push/subscribe",
            headers=_auth(tu_tok, tu_key),
            json={"member_id": ids["Minh"], "endpoint": "https://fcm.googleapis.com/fcm/send/x", "keys": KEYS, "topic": "fund"},
        )
        assert res.status_code == 409
        # "all" still turns the rest on and says why fund stayed off.
        res = client.post(
            "/api/push/subscribe",
            headers=_auth(tu_tok, tu_key),
            json={"member_id": ids["Minh"], "endpoint": "https://fcm.googleapis.com/fcm/send/x", "keys": KEYS, "topic": "all"},
        )
        body = res.json()
        assert res.status_code == 200 and body["subscribed"] is True and body["fund_note"]


def test_entry_written_for_themself_is_pushed_to_the_leader_then_the_deputy(monkeypatch):
    private, _public = _vapid_tools.make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", private)
    sent = []

    def fake(subscription, message, **kwargs):
        sent.append((subscription["endpoint"].rsplit("/", 1)[1], message))
        return "ok"

    monkeypatch.setattr(push_notify, "send", fake)
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Báo Trưởng")
        ids["Lan"] = client.post("/api/members", headers=_auth(owner), json={"name": "Lan"}).json()["id"]
        assert client.post("/api/fund/me", headers=_auth(owner, PHONE_HOST), json={"member_id": ids["Lan"], "device_key": PHONE_HOST}).status_code == 200
        hoang_tok, hoang_key = phones["Hoàng"]
        tu_tok, tu_key = phones["Tú"]
        subs = (("Lan", owner, PHONE_HOST), ("Hoàng", hoang_tok, hoang_key), ("Tú", tu_tok, tu_key))
        for who, tok, key in subs:
            res = client.post(
                "/api/push/subscribe",
                headers=_auth(tok, key),
                json={"member_id": ids[who], "endpoint": f"https://fcm.googleapis.com/fcm/send/{who}", "keys": KEYS, "topic": "all"},
            )
            assert res.status_code == 200, res.text
        # The treasurer writes a deposit for themself: only the Trưởng nhóm's phone hears of it.
        eid, _ = _add(client, hoang_tok, hoang_key, ids["Hoàng"], 300000)
        assert [s[0] for s in sent] == ["Lan"]
        assert "Hoàng (thủ quỹ) tự ghi nộp quỹ 300.000đ cho mình" in sent[0][1]["body"]
        assert f"quyxn={eid}" in sent[0][1]["url"]
        assert client.post(f"/api/fund/entries/{eid}/confirm", headers=_auth(owner, PHONE_HOST)).status_code == 200
        # Tú becomes Phó nhóm; the Trưởng nhóm writes for themself: the Phó nhóm is asked.
        devices = client.get("/api/group/devices", headers=_auth(owner)).json()
        tu_device = next(d["device_key"] for d in devices if d["label"] == "Máy Tú")
        assert client.post(f"/api/group/devices/{tu_device}/role", headers=_auth(owner), json={"role": "owner"}).status_code == 200
        sent.clear()
        lan_eid, _ = _add(client, owner, PHONE_HOST, ids["Lan"], 200000)
        assert [s[0] for s in sent] == ["Tú"]
        assert "Lan (Trưởng nhóm) tự ghi nộp quỹ 200.000đ cho mình" in sent[0][1]["body"]
        # The Trưởng nhóm cannot answer it from any phone; the Phó nhóm can.
        assert client.post(f"/api/fund/entries/{lan_eid}/confirm", headers=_auth(owner, "host-second-phone-key-01")).status_code == 403
        assert [t["id"] for t in client.get("/api/fund", headers=_auth(owner, "host-second-phone-key-01")).json()["todo"]] == []
        assert client.post(f"/api/fund/entries/{lan_eid}/confirm", headers=_auth(tu_tok, tu_key)).status_code == 200


def test_money_in_through_sepay_tells_the_treasurer_and_the_payer(monkeypatch):
    """T5 (19/12/2026): the bank already told the amount — nobody is asked, both are told."""
    import json

    import api.routes_autopay as autopay

    private, _public = _vapid_tools.make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", private)
    monkeypatch.setattr(autopay, "feature_on", lambda name: name == "autopay")
    sent = []

    def fake(subscription, message, **kwargs):
        sent.append((subscription["endpoint"].rsplit("/", 1)[1], message))
        return "ok"

    monkeypatch.setattr(push_notify, "send", fake)
    with TestClient(app) as client:
        owner, ids, phones = _setup(client, "CLB Quỹ SePay")
        bank = {"name": "Hoàng", "bank_id": "VCB", "account_no": "0099887766", "account_name": "LE HOANG"}
        assert client.put(f"/api/members/{ids['Hoàng']}", headers=_auth(owner), json=bank).status_code == 200
        for who in ("Hoàng", "Tú", "Minh"):
            tok, key = phones[who]
            res = client.post(
                "/api/push/subscribe",
                headers=_auth(tok, key),
                json={"member_id": ids[who], "endpoint": f"https://fcm.googleapis.com/fcm/send/{who}", "keys": KEYS, "topic": "all"},
            )
            assert res.status_code == 200, res.text
        hooks = client.post("/api/autopay/hooks", headers=_auth(owner), json={"member_id": ids["Hoàng"]}).json()["hooks"]
        hook = next(h for h in hooks if h["member_id"] == ids["Hoàng"])
        code = client.get("/api/fund", headers=_auth(owner)).json()["pay_codes"][str(ids["Tú"])]
        body = {"id": 70001, "gateway": "Vietcombank", "accountNumber": "0099887766", "code": None, "content": f"{code} QUY TU",
                "transferType": "in", "transferAmount": 200000, "referenceCode": "FT70001"}
        path = "/api/hooks/sepay/" + hook["webhook_url"].rsplit("/", 1)[1]
        res = client.post(path, content=json.dumps(body), headers={"Authorization": f"Apikey {hook['api_key']}", "Content-Type": "application/json"})
        assert res.status_code == 200
        assert sorted(s[0] for s in sent) == ["Hoàng", "Tú"]  # Minh is not told
        to = dict(sent)
        assert "Tiền về qua SePay: Tú nộp quỹ 200.000đ" in to["Hoàng"]["body"]
        assert "Quỹ đã nhận 200.000đ của bạn. Số dư quỹ của bạn: 200.000đ." in to["Tú"]["body"]
        assert all("http" not in m["url"] and m["url"].startswith("/?quysua=") for m in to.values())  # no outside link
        # Nobody is asked to confirm money the bank already reported.
        fund = client.get("/api/fund", headers=_auth(*phones["Tú"])).json()
        sepay = [h for h in fund["history"] if h.get("source") == "sepay" or "SePay" in (h.get("note") or "")]
        assert sepay and all(h.get("confirm") in (None, "", "ok", "auto", "confirmed") for h in sepay)
        # SePay sending the same transfer again tells nobody again.
        sent.clear()
        client.post(path, content=json.dumps(body), headers={"Authorization": f"Apikey {hook['api_key']}", "Content-Type": "application/json"})
        assert sent == []
