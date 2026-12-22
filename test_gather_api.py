"""Cả nhóm chuyển hết cho một người (GM1–GM5, 21/12/2026), through the API."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-gather-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

NAMES = ("Hoàng", "Tú", "Minh", "Hà", "Phúc", "Trang", "Dũng", "Lan")
PHONE = {"X-Device-Key": "may-cua-dung-0001"}


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name):
    created = client.post("/api/groups", json={"name": name}).json()
    ids = {}
    for n in NAMES:
        body = {"name": n, "bank_id": "VCB", "account_no": "0000000000", "account_name": "TEN MAU"} if n in ("Hoàng", "Tú") else {"name": n}
        ids[n] = client.post("/api/members", headers=_auth(created["token"]), json=body).json()["id"]
    return created, ids


def _member(client, created, name="Máy thành viên"):
    ask = client.post("/api/groups/requests", json={"code": created["group"]["invite_code"], "display_name": name}).json()
    lead = _auth(created["token"])
    rq = next(r for r in client.get("/api/group/requests", headers=lead).json() if r["display_name"] == name)
    assert client.post(f"/api/group/requests/{rq['id']}/approve", headers=lead, json={}).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": ask["claim_code"]}).json()["token"]


def _cost(client, token, sid, ids, who, amount, people, cat="court"):
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": cat, "title": cat, "split_type": "equal_split", "payer_id": ids[who], "total_amount": amount, "participant_ids": [ids[p] for p in people]},
    )
    assert res.status_code == 201, res.text


def _evening(client, token, ids, closed=True, unit=1):
    """Hoàng fronts the court, Tú the cakes, Minh the drinks: Lan has to send three times."""
    sid = client.post(
        "/api/sessions", headers=_auth(token), json={"title": "Cầu sáng", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())}
    ).json()["session"]["id"]
    _cost(client, token, sid, ids, "Hoàng", 400_000 * unit, NAMES)
    _cost(client, token, sid, ids, "Tú", 120_000 * unit, ("Tú", "Hà", "Phúc", "Trang"), "snack")
    _cost(client, token, sid, ids, "Minh", 80_000 * unit, ("Minh", "Hà", "Dũng", "Lan"), "drink")
    if closed:
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True}).status_code == 200
    return sid


def _full(client, token, sid):
    return client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()


def _rows(full, ids):
    who = {v: k for k, v in ids.items()}
    return {(who[s["from_member_id"]], who[s["to_member_id"]]): s["amount"] for s in full["settlements"]}


def _choose(client, token, sid, member_id, **more):
    return client.put(f"/api/sessions/{sid}/gather", headers=_auth(token), json={"member_id": member_id, **more})


def _pay(client, token, full, ids, frm, to):
    s = next(s for s in full["settlements"] if s["from_member_id"] == ids[frm] and s["to_member_id"] == ids[to])
    res = client.patch(f"/api/settlements/{s['id']}", headers=_auth(token), json={"is_paid": True})
    assert res.status_code == 200, res.text
    return res.json()


GATHERED = {("Hà", "Hoàng"): 100_000, ("Phúc", "Hoàng"): 80_000, ("Trang", "Hoàng"): 80_000, ("Dũng", "Hoàng"): 70_000, ("Lan", "Hoàng"): 70_000,
            ("Hoàng", "Tú"): 40_000, ("Hoàng", "Minh"): 10_000}


def test_choose_and_go_back():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom một người")
        token = created["token"]
        sid = _evening(client, token, ids)
        before = _rows(_full(client, token, sid), ids)
        assert _full(client, token, sid)["session"]["gather"] is None

        g = client.get(f"/api/sessions/{sid}/gather", headers=_auth(token)).json()
        assert g["open"] and g["current"] == 0 and g["group"] == 0
        assert g["twice"] == [{"member_id": ids["Lan"], "times": 3, "name": "Lan"}]
        best = g["people"][0]  # whoever fronted the most comes first
        assert (best["name"], best["paid"], best["bank"], best["in_total"], len(best["senders"])) == ("Hoàng", 400_000, "VCB ••0000", 400_000, 5)
        assert [(b["name"], b["amount"]) for b in best["back"]] == [("Tú", 40_000), ("Minh", 10_000)]

        member = _member(client, created)
        assert _choose(client, member, sid, ids["Hoàng"]).status_code == 403
        assert _choose(client, token, sid, 999999).status_code == 400
        res = _choose(client, token, sid, ids["Hoàng"])
        assert res.status_code == 200, res.text
        assert _rows(res.json(), ids) == GATHERED
        view = res.json()["session"]["gather"]
        assert (view["name"], view["people"], view["people_paid"], view["in_total"], view["keep"]) == ("Hoàng", 5, 0, 400_000, 350_000)
        # The list and the evening agree, and the gatherer is not one more person who owes.
        card = next(s for s in client.get("/api/sessions", headers=_auth(token)).json() if s["id"] == sid)
        assert (card["debtors"], card["paid_debtors"], card["gather_left"], card["total_transfers"]) == (5, 0, 2, 7)
        log = client.get(f"/api/sessions/{sid}/money-log", headers=_auth(token)).json()
        assert "chuyển hết cho Hoàng" in str(log)

        res = _choose(client, token, sid, 0)
        assert _rows(res.json(), ids) == before and res.json()["session"]["gather"] is None


def test_fixed_once_somebody_sent_or_reported():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom khoá")
        token = created["token"]
        sid = _evening(client, token, ids)
        full = _choose(client, token, sid, ids["Hoàng"]).json()
        full = _pay(client, token, full, ids, "Hà", "Hoàng")
        assert full["session"]["gather_open"] is False
        assert _choose(client, token, sid, 0).status_code == 409
        assert _choose(client, token, sid, ids["Tú"]).status_code == 409
        # The one holding the money stays in the evening.
        left = [i for n, i in ids.items() if n != "Hoàng"]
        assert client.put(f"/api/sessions/{sid}", headers=_auth(token), json={"participant_ids": left}).status_code == 409

        other = _evening(client, token, ids)
        link = client.post(f"/api/sessions/{other}/pay-link", headers=_auth(token)).json()["token"]
        me = client.get(f"/api/public/pay/{link}", params={"me": ids["Hà"]}, headers=PHONE).json()["me"]["pays"][0]
        body = {"from_member_id": ids["Hà"], "to_member_id": me["to_member_id"], "device_key": PHONE["X-Device-Key"]}
        assert client.post(f"/api/public/pay/{link}/claims", json=body).status_code == 201
        assert _choose(client, token, other, ids["Hoàng"]).status_code == 409


def test_the_pay_page_tells_each_person_their_part():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom trang trả tiền")
        token = created["token"]
        sid = _evening(client, token, ids)
        full = _choose(client, token, sid, ids["Hoàng"]).json()
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
        page = lambda n: client.get(f"/api/public/pay/{link}", params={"me": ids[n]}, headers=PHONE).json()  # noqa: E731

        lan = page("Lan")
        assert [(p["to_name"], p["amount"]) for p in lan["me"]["pays"]] == [("Hoàng", 70_000)]
        assert lan["me"]["gather"] == {"name": "Hoàng", "role": "payer", "back": ["Tú", "Minh"]}
        assert (lan["payers"], lan["paid"]) == (5, 0)

        full = _pay(client, token, full, ids, "Lan", "Hoàng")
        assert page("Lan")["paid"] == 1
        tu = page("Tú")["me"]
        assert tu["pays"] == [] and tu["receive_total"] == 40_000
        assert (tu["gather"]["role"], tu["gather"]["missing"], tu["gather"]["is_paid"]) == ("owed", 0, False)
        assert page("Minh")["me"]["gather"]["missing"] == 0  # 70.000đ covers 40.000đ and 10.000đ
        hoang = page("Hoàng")["me"]
        assert (hoang["gather"]["role"], hoang["gather"]["in_paid"], hoang["gather"]["people_paid"]) == ("gatherer", 70_000, 1)
        assert sorted(p["amount"] for p in hoang["pays"]) == [10_000, 40_000]


def test_the_evening_is_done_only_when_the_fronters_are_paid_back():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom tới cuối")
        token = created["token"]
        sid = _evening(client, token, ids)
        full = _choose(client, token, sid, ids["Hoàng"]).json()
        # Money that has not reached Hoàng is not Hoàng's debt (and is not counted twice).
        debts = client.get("/api/debts", headers=_auth(token)).json()
        assert (debts["total_unpaid"], debts["people_owing"]) == (400_000, 5)
        for n in ("Hà", "Phúc", "Trang", "Dũng", "Lan"):
            full = _pay(client, token, full, ids, n, "Hoàng")
        assert full["session"]["status"] == "open"
        assert (full["session"]["gather"]["people_paid"], [b["is_paid"] for b in full["session"]["gather"]["back"]]) == (5, [False, False])
        debts = client.get("/api/debts", headers=_auth(token)).json()["pairs"]
        assert {(p["from_name"], p["to_name"], p["items"][0]["gather"]) for p in debts} == {("Hoàng", "Tú", True), ("Hoàng", "Minh", True)}
        full = _pay(client, token, full, ids, "Hoàng", "Tú")
        full = _pay(client, token, full, ids, "Hoàng", "Minh")
        assert full["session"]["status"] == "settled"
        card = next(s for s in client.get("/api/sessions", headers=_auth(token)).json() if s["id"] == sid)
        assert (card["status"], card["gather_left"], card["paid_debtors"]) == ("settled", 0, 5)


def test_costs_change_after_some_paid_and_every_dong_still_adds_up():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom rồi sửa chi phí")
        token = created["token"]
        sid = _evening(client, token, ids)
        full = _choose(client, token, sid, ids["Hoàng"]).json()
        full = _pay(client, token, full, ids, "Hà", "Hoàng")
        full = _pay(client, token, full, ids, "Hoàng", "Tú")
        assert client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": False}).status_code == 200
        _cost(client, token, sid, ids, "Minh", 80_000, NAMES, "other")
        full = _full(client, token, sid)
        assert full["session"]["gather"]["name"] == "Hoàng"
        moved = {i: 0 for i in ids.values()}
        for s in full["settlements"]:
            moved[s["from_member_id"]] += s["amount"]
            moved[s["to_member_id"]] -= s["amount"]
        nets = {m["member_id"]: m["net"] for m in full["summary"]["member_summaries"]}
        assert all(moved[i] == -nets[i] for i in ids.values())
        # Nobody new is asked to send twice: what is left still goes to Hoàng.
        open_from = [s["from_name"] for s in full["settlements"] if not s["is_paid"] and s["from_name"] != "Hoàng"]
        assert len(open_from) == len(set(open_from))
        card = next(s for s in client.get("/api/sessions", headers=_auth(token)).json() if s["id"] == sid)
        assert card["total_transfers"] == len(full["settlements"])


def test_next_evenings_follow_the_groups_choice():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom buổi sau")
        token = created["token"]
        sid = _evening(client, token, ids)
        assert _choose(client, token, sid, ids["Hoàng"], next=True).status_code == 200
        later = _evening(client, token, ids)
        full = _full(client, token, later)
        assert _rows(full, ids) == GATHERED
        assert client.get(f"/api/sessions/{later}/gather", headers=_auth(token)).json()["group"] == ids["Hoàng"]
        # Tonight only: each fronter is paid directly, the group's choice stays.
        assert _choose(client, token, later, 0).json()["session"]["gather"] is None
        assert _full(client, token, _evening(client, token, ids))["session"]["gather"]["name"] == "Hoàng"
        # Only Minh fronted: everybody pays Minh once, nothing goes through Hoàng.
        sid2 = client.post("/api/sessions", headers=_auth(token), json={"title": "B", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())}).json()["session"]["id"]
        _cost(client, token, sid2, ids, "Minh", 80_000, NAMES)
        full = _full(client, token, sid2)
        assert full["session"]["gather"] is None and {s["to_name"] for s in full["settlements"]} == {"Minh"}
        # Switched off for the evenings to come; the ones made before keep theirs.
        assert _choose(client, token, sid, ids["Hoàng"], next=False).status_code == 200
        assert _full(client, token, _evening(client, token, ids))["session"]["gather"] is None
        assert _full(client, token, sid)["session"]["gather"]["name"] == "Hoàng"


def test_group_fund_with_a_gatherer():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom và quỹ")
        token = created["token"]
        assert client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": ids["Hoàng"], "suggested_amount": 100_000}).status_code == 200
        for n in NAMES:
            assert client.post("/api/fund/entries", headers=_auth(token), json={"member_id": ids[n], "kind": "deposit", "amount": 300_000}).status_code == 201
        sid = _evening(client, token, ids)
        full = _choose(client, token, sid, ids["Hoàng"]).json()
        _pay(client, token, full, ids, "Hà", "Hoàng")
        res = client.post(f"/api/sessions/{sid}/fund", headers=_auth(token), json={})
        assert res.status_code == 200, res.text
        fund = client.get("/api/fund", headers=_auth(token)).json()
        assert fund["cash"] == sum(m["balance"] for m in fund["members"])
        balance = {m["member_id"]: m["balance"] for m in fund["members"]}
        assert balance[ids["Hà"]] == 300_000  # paid by hand, not charged again
        assert balance[ids["Lan"]] == 230_000 and balance[ids["Tú"]] == 340_000
        assert _choose(client, token, sid, 0).status_code == 409


def test_a_drink_added_on_the_link_goes_to_who_fronted():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom và món riêng")
        token = created["token"]
        sid = _evening(client, token, ids)
        assert _choose(client, token, sid, ids["Dũng"]).status_code == 200  # Dũng fronted nothing
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
        body = {"member_id": ids["Lan"], "name": "Trà", "amount": 10_000, "kind": "drink"}
        res = client.post(f"/api/public/pay/{link}/items", headers=PHONE, json=body)
        assert res.status_code == 201, res.text
        full = _full(client, token, sid)
        assert next(e for e in full["expenses"] if e.get("added_via") == "self")["payer_id"] == ids["Hoàng"]
        assert _rows(full, ids)[("Lan", "Dũng")] == 80_000


def test_rounding_never_costs_the_gatherer():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom và làm tròn")
        token = created["token"]
        client.put("/api/group/features", headers=_auth(token), json={"features": {"round": True}})
        sid = client.post("/api/sessions", headers=_auth(token), json={"title": "A", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())}).json()["session"]["id"]
        _cost(client, token, sid, ids, "Hoàng", 370_000, NAMES)
        _cost(client, token, sid, ids, "Tú", 125_000, ("Tú", "Hà", "Phúc"), "snack")
        _cost(client, token, sid, ids, "Minh", 100_000, ("Minh", "Hà", "Lan"), "drink")
        full = _choose(client, token, sid, ids["Hoàng"]).json()
        ins = [s for s in full["settlements"] if s["to_member_id"] == ids["Hoàng"]]
        assert all(s["amount"] % 1000 == 0 for s in ins)
        net = {m["name"]: m["net"] for m in full["summary"]["member_summaries"]}
        out = {s["to_name"]: s["amount"] for s in full["settlements"] if s["from_member_id"] == ids["Hoàng"]}
        assert out["Tú"] >= net["Tú"] and out["Minh"] >= net["Minh"]
        assert sum(s["amount"] for s in ins) - sum(out.values()) >= net["Hoàng"]
        for n in ("Hà", "Phúc", "Trang", "Dũng", "Lan"):
            full = _pay(client, token, full, ids, n, "Hoàng")
        full = _pay(client, token, full, ids, "Hoàng", "Tú")
        full = _pay(client, token, full, ids, "Hoàng", "Minh")
        assert full["session"]["status"] == "settled" and len(full["settlements"]) == 7


def test_other_groups_and_locked_evenings():
    with TestClient(app) as client:
        created, ids = _group(client, "Gom nhóm A")
        other, _ = _group(client, "Gom nhóm B")
        sid = _evening(client, created["token"], ids)
        assert _choose(client, other["token"], sid, 0).status_code == 404
        assert client.get(f"/api/sessions/{sid}/gather", headers=_auth(other["token"])).status_code == 404
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET played_at = '2026-01-05', created_at = '2026-01-05 10:00:00' WHERE id = ?", (sid,))
        assert _choose(client, created["token"], sid, ids["Hoàng"]).status_code == 423
