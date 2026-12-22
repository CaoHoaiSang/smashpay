"""Làm tròn tiền chuyển (18/12/2026, mockup L6–L7): a group switch, off by default, that
rounds every transfer up to whole thousands. The owner chose "Lên nghìn" only: whoever
fronted the money never gets less. An amount people were already asked to send, or sent,
never changes when the switch is turned later."""

import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-round-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from api.ledger import round_transfers
from database import init_db
from main import app


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _evening(client, token, ids, title="Cầu tối T6", day="2026-12-18"):
    people = list(ids.values())
    sid = client.post(
        "/api/sessions", headers=_auth(token), json={"title": title, "played_at": day, "participant_ids": people}
    ).json()["session"]["id"]
    res = client.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(token),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["Hoàng"], "total_amount": 370_000, "participant_ids": people},
    )
    assert res.status_code == 201, res.text
    return sid


def _group(client, name):
    created = client.post("/api/groups", json={"name": name}).json()
    token = created["token"]
    ids = {}
    for n in ("Hoàng", "Tú", "Lan", "Minh", "Vy", "Chi"):
        body = {"name": n}
        if n == "Hoàng":
            body.update({"bank_id": "VCB", "account_no": "0011001233344", "account_name": "TRAN HOANG"})
        ids[n] = client.post("/api/members", headers=_auth(token), json=body).json()["id"]
    return token, ids


def _switch(client, token, on):
    res = client.put("/api/group/features", headers=_auth(token), json={"features": {"round": on}})
    assert res.status_code == 200, res.text
    assert res.json()["features"]["round"] is on


def _amounts(client, token, sid):
    full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
    return full, sorted((s["amount"], s["exact"]) for s in full["settlements"])


def test_rounding_up_never_leaves_the_receiver_short():
    transfers = [
        {"from_member_id": 1, "to_member_id": 9, "amount": 61_667},
        {"from_member_id": 2, "to_member_id": 9, "amount": 61_001},
        {"from_member_id": 3, "to_member_id": 9, "amount": 62_000},
    ]
    exact = round_transfers(transfers, True)
    assert [t["amount"] for t in transfers] == [62_000, 62_000, 62_000]
    assert exact == {(1, 9): 61_667, (2, 9): 61_001}  # a whole amount is left as it is
    off = [{"from_member_id": 1, "to_member_id": 9, "amount": 61_667}]
    assert round_transfers(off, False) == {} and off[0]["amount"] == 61_667


def test_off_by_default_then_on_for_an_evening_still_open():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Làm Tròn")
        assert client.get("/api/group/features", headers=_auth(token)).json()["features"]["round"] is False
        sid = _evening(client, token, ids)
        full, amounts = _amounts(client, token, sid)
        assert full["session"]["rounds"] is False
        assert all(e is None for _, e in amounts) and len(amounts) == 5
        owed = sum(a for a, _ in amounts)  # 370.000đ minus Hoàng's own share
        assert owed in (308_333, 308_334)

        _switch(client, token, True)
        full, amounts = _amounts(client, token, sid)
        assert full["session"]["rounds"] is True
        assert all(a == 62_000 for a, _ in amounts) and len(amounts) == 5
        assert sum(e for _, e in amounts) == owed  # what each one really owes
        # Shares and the fund (net) stay exact; only what people send is rounded.
        assert sum(m["consumed"] for m in full["summary"]["member_summaries"]) == 370_000

        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
        page = client.get(f"/api/public/pay/{link}?me={ids['Tú']}").json()
        pay = page["me"]["pays"][0]
        assert pay["amount"] == 62_000 and pay["exact"] in (61_666, 61_667)
        assert page["per_person"] == 62_000  # "~X/người" of the summary line, rounded up too

        # The history list counts paid people from the same rounded amounts.
        client.patch(f"/api/settlements/{full['settlements'][0]['id']}", headers=_auth(token), json={"is_paid": True})
        card = next(s for s in client.get("/api/sessions", headers=_auth(token)).json() if s["id"] == sid)
        assert (card["debtors"], card["paid_debtors"]) == (5, 1)

        _switch(client, token, False)
        res = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        # Someone paid 62.000đ: the evening keeps the rounding and the paid mark.
        assert all(s["amount"] == 62_000 for s in res["settlements"])
        assert sum(1 for s in res["settlements"] if s["is_paid"]) == 1


def test_an_evening_paid_before_keeps_its_exact_amounts():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Đã Trả")
        sid = _evening(client, token, ids)
        full, _ = _amounts(client, token, sid)
        first = full["settlements"][0]
        client.patch(f"/api/settlements/{first['id']}", headers=_auth(token), json={"is_paid": True})
        _switch(client, token, True)
        full, amounts = _amounts(client, token, sid)
        assert full["session"]["rounds"] is False
        assert all(e is None for _, e in amounts) and sum(a for a, _ in amounts) in (308_333, 308_334)
        paid = [s for s in full["settlements"] if s["is_paid"]]
        assert [(s["id"], s["amount"]) for s in paid] == [(first["id"], first["amount"])]


def test_chot_keeps_the_amounts_and_opening_the_costs_again_follows_the_switch():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Chốt")
        sid = _evening(client, token, ids)
        full, _ = _amounts(client, token, sid)
        stamp = full["session"]["updated_at"]
        closed = client.post(f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": True, "base_updated_at": stamp})
        assert closed.status_code == 200, closed.text
        _switch(client, token, True)
        full, amounts = _amounts(client, token, sid)
        assert full["session"]["rounds"] is False and all(e is None for _, e in amounts)

        # A new evening follows the switch.
        other = _evening(client, token, ids, title="Cầu tối CN", day="2026-12-20")
        assert all(a == 62_000 for a, _ in _amounts(client, token, other)[1])

        reopened = client.post(
            f"/api/sessions/{sid}/close", headers=_auth(token), json={"closed": False, "base_updated_at": full["session"]["updated_at"]}
        )
        assert reopened.status_code == 200, reopened.text
        assert reopened.json()["session"]["rounds"] is True
        assert all(s["amount"] == 62_000 for s in reopened.json()["settlements"])


def test_a_report_of_paying_keeps_the_amount_it_was_made_for():
    with TestClient(app) as client:
        token, ids = _group(client, "CLB Báo Chuyển")
        _switch(client, token, True)
        sid = _evening(client, token, ids)
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
        res = client.post(
            f"/api/public/pay/{link}/claims",
            json={"from_member_id": ids["Tú"], "to_member_id": ids["Hoàng"], "device_key": "r" * 24},
        )
        assert res.status_code in (200, 201), res.text
        _switch(client, token, False)
        full, amounts = _amounts(client, token, sid)
        assert full["session"]["rounds"] is True and all(a == 62_000 for a, _ in amounts)


@pytest.mark.parametrize("gather", [False, True])
def test_the_evening_can_be_finished_after_the_costs_change(gather):
    """21/12/2026: the few hundred đồng a payer rounded up came back as a new 1.000đ transfer,
    over and over, once the costs changed after somebody had paid."""
    with TestClient(app) as client:
        token, ids = _group(client, f"Tròn rồi sửa {gather}")
        _switch(client, token, True)
        sid = _evening(client, token, ids)
        people = list(ids.values())
        more = lambda who, amount, ps: client.post(  # noqa: E731
            f"/api/sessions/{sid}/expenses",
            headers=_auth(token),
            json={"category": "other", "title": "Khác", "split_type": "equal_split", "payer_id": ids[who], "total_amount": amount, "participant_ids": ps},
        )
        more("Tú", 125_000, people[:3])
        if gather:
            assert client.put(f"/api/sessions/{sid}/gather", headers=_auth(token), json={"member_id": ids["Hoàng"]}).status_code == 200
        full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        paid = 0
        for turn in range(30):
            open_ = [s for s in full["settlements"] if not s["is_paid"]]
            if not open_:
                break
            client.patch(f"/api/settlements/{open_[0]['id']}", headers=_auth(token), json={"is_paid": True})
            paid += 1
            if turn == 1:
                more("Minh", 91_000, people[1:])
            full = client.get(f"/api/sessions/{sid}", headers=_auth(token)).json()
        assert full["session"]["status"] == "settled" and paid <= 12
        net = {m["member_id"]: m["net"] for m in full["summary"]["member_summaries"]}
        got = {i: 0 for i in people}
        for s in full["settlements"]:
            got[s["to_member_id"]] += s["amount"]
            got[s["from_member_id"]] -= s["amount"]
        senders = {s["from_member_id"] for s in full["settlements"]}
        for i in people:
            assert got[i] >= net[i] - (999 if i in senders else 0) or net[i] < 0
        card = next(s for s in client.get("/api/sessions", headers=_auth(token)).json() if s["id"] == sid)
        assert card["status"] == "settled" and card["total_transfers"] == len(full["settlements"])
