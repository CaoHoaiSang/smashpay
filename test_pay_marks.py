"""Ai được đánh dấu đã trả (mockups R1–R4, 19/12/2026).

- Only the person who receives the money (logged in, name approved by the Trưởng nhóm),
  the Trưởng nhóm and the Phó nhóm mark a transfer paid or take the mark back.
- A phone that only picked "Bạn là ai" proves nothing: it is refused.
- The person who pays reports "Mình đã chuyển" from the app; that marks nothing.
- Taking a mark back needs a reason; the person who paid sees who, when and why.
Providers are faked: no network."""

import os
import tempfile
from urllib.parse import parse_qs, urlparse

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-marks-")

import pytest
from fastapi.testclient import TestClient

import login_providers
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

APP = {"X-SmashPay-App": "1"}
PEOPLE = {
    "code-an": ("google", "g-an-marks", "Nguyễn Văn An", "a•••n@gmail.com"),
    "code-binh": ("google", "g-binh-marks", "Trần Bình", "b•••h@gmail.com"),
}
DEVICE = "pay-marks-device-0001"


@pytest.fixture(autouse=True)
def fake_providers(monkeypatch):
    init_db()
    reset_limiters()
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_ID", "google-id")
    monkeypatch.setenv("SMASHPAY_GOOGLE_CLIENT_SECRET", "google-secret-value")

    def fake_profile(provider, code, verifier):
        if code not in PEOPLE:
            raise login_providers.LoginError("bad code")
        _, subject, name, hint = PEOPLE[code]
        return {"subject": subject, "name": name, "hint": hint}

    monkeypatch.setattr(login_providers, "fetch_profile", fake_profile)
    yield
    reset_limiters()


def _auth(token, **more):
    return {"Authorization": f"Bearer {token}", **more}


def _app(token, device=DEVICE):
    return _auth(token, **APP, **{"X-Device-Key": device})


def _login(client, code, tokens=()):
    started = client.post("/api/auth/start", headers=APP, json={"provider": "google", "next": "/", "tokens": list(tokens)})
    assert started.status_code == 200, started.text
    state = parse_qs(urlparse(started.json()["url"]).query)["state"][0]
    res = client.get("/api/auth/google/callback", params={"code": code, "state": state}, follow_redirects=False)
    assert res.status_code == 303, res.text


def _member_token(client, owner_token, invite_code, label):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": label}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == label)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _setup(host, name):
    """An fronts 300.000đ for An, Bình, Chi: Bình → An and Chi → An, 100.000đ each."""
    owner = host.post("/api/groups", json={"name": name}).json()["token"]
    group = host.get("/api/group", headers=_auth(owner)).json()
    ids = {n: host.post("/api/members", headers=_auth(owner), json={"name": n}).json()["id"] for n in ("An", "Bình", "Chi")}
    sid = host.post(
        "/api/sessions",
        headers=_auth(owner),
        json={"title": "Tối thứ 6", "played_at": today_vn().isoformat(), "participant_ids": list(ids.values())},
    ).json()["session"]["id"]
    res = host.post(
        f"/api/sessions/{sid}/expenses",
        headers=_auth(owner),
        json={"category": "court", "title": "Tiền sân", "split_type": "equal_split", "payer_id": ids["An"], "total_amount": 300000, "participant_ids": list(ids.values())},
    )
    assert res.status_code == 201, res.text
    return owner, group, ids, sid, res.json()


def _transfer(full, name):
    return next(s for s in full["settlements"] if s["from_name"] == name)


def _verified(owner, group, host, ids, label, code, name):
    """A member phone, logged in, whose name the Trưởng nhóm approved."""
    phone = TestClient(app)
    token = _member_token(phone, owner, group["invite_code"], label)
    _login(phone, code, tokens=[token])
    assert phone.post("/api/claims", headers=_app(token), json={"member_id": ids[name]}).status_code == 201
    waiting = host.get("/api/claims", headers=_auth(owner)).json()["pending"]
    claim = next(c for c in waiting if c["member_id"] == ids[name])
    assert host.post(f"/api/claims/{claim['id']}/approve", headers=_auth(owner)).status_code == 200
    return phone, token


def test_only_the_receiver_the_leader_and_the_deputy_mark_paid():
    with TestClient(app) as host:
        owner, group, ids, sid, full = _setup(host, "Nhóm Đánh Dấu")
        binh_to_an, chi_to_an = _transfer(full, "Bình"), _transfer(full, "Chi")

        # A member phone that only picked a name: refused for its own payment and others'.
        plain = TestClient(app)
        plain_token = _member_token(plain, owner, group["invite_code"], "Máy Bình")
        for st in (binh_to_an, chi_to_an):
            res = plain.patch(f"/api/settlements/{st['id']}", headers=_auth(plain_token), json={"is_paid": True})
            assert res.status_code == 403 and "Mình đã chuyển" in res.json()["detail"]
        assert plain.post("/api/settlements/mark-paid", headers=_auth(plain_token), json={"settlement_ids": [binh_to_an["id"]]}).status_code == 403

        # An, logged in and approved: marks what is sent to An.
        an, an_token = _verified(owner, group, host, ids, "Máy An", "code-an", "An")
        res = an.patch(f"/api/settlements/{binh_to_an['id']}", headers=_app(an_token), json={"is_paid": True})
        assert res.status_code == 200, res.text
        assert int(_transfer(res.json(), "Bình")["is_paid"]) == 1

        # Bình, logged in and approved, is not the receiver: still refused.
        binh, binh_token = _verified(owner, group, host, ids, "Máy Bình 2", "code-binh", "Bình")
        assert binh.patch(f"/api/settlements/{chi_to_an['id']}", headers=_app(binh_token), json={"is_paid": True}).status_code == 403

        # A Phó nhóm marks any row.
        deputy = TestClient(app)
        deputy_token = _member_token(deputy, owner, group["invite_code"], "Máy Phó")
        key = next(d["device_key"] for d in host.get("/api/group/devices", headers=_auth(owner)).json() if d["label"] == "Máy Phó")
        assert host.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "owner"}).status_code == 200
        res = deputy.post("/api/settlements/mark-paid", headers=_auth(deputy_token), json={"settlement_ids": [chi_to_an["id"]]})
        assert res.status_code == 200 and res.json()["updated"] == 1


def test_taking_a_mark_back_needs_a_reason_and_the_payer_sees_it():
    with TestClient(app) as host:
        owner, group, ids, sid, full = _setup(host, "Nhóm Bỏ Đánh Dấu")
        st = _transfer(full, "Bình")
        an, an_token = _verified(owner, group, host, ids, "Máy An", "code-an", "An")
        assert an.patch(f"/api/settlements/{st['id']}", headers=_app(an_token), json={"is_paid": True}).status_code == 200

        assert an.patch(f"/api/settlements/{st['id']}", headers=_app(an_token), json={"is_paid": False}).status_code == 400
        assert an.patch(f"/api/settlements/{st['id']}", headers=_app(an_token), json={"is_paid": False, "reason": "other"}).status_code == 400
        assert an.patch(f"/api/settlements/{st['id']}", headers=_app(an_token), json={"is_paid": False, "reason": "lazy"}).status_code == 400
        res = an.patch(f"/api/settlements/{st['id']}", headers=_app(an_token), json={"is_paid": False, "reason": "not_arrived"})
        assert res.status_code == 200, res.text
        back = _transfer(res.json(), "Bình")["unmarked"]
        assert back["by"] == "An" and back["why"] == "Chưa thấy tiền về" and len(back["at"]) == 19

        # The payer's pay page says it too.
        link = host.post(f"/api/sessions/{sid}/pay-link", headers=_auth(owner)).json()["token"]
        page = host.get(f"/api/public/pay/{link}", params={"me": ids["Bình"]}).json()
        assert page["me"]["pays"][0]["unmarked"]["why"] == "Chưa thấy tiền về"
        # ... and the money log.
        lines = [line for e in host.get(f"/api/sessions/{sid}/money-log", headers=_auth(owner)).json()["entries"] for line in e["lines"]]
        assert "An bỏ đánh dấu Bình → An 100.000đ · Chưa thấy tiền về" in lines

        # Marked again: the note goes away.
        res = an.patch(f"/api/settlements/{st['id']}", headers=_app(an_token), json={"is_paid": True})
        assert _transfer(res.json(), "Bình")["unmarked"] is None
        res = host.patch(f"/api/settlements/{st['id']}", headers=_auth(owner), json={"is_paid": False, "reason": "other", "note": "Ghi nhầm buổi"})
        assert _transfer(res.json(), "Bình")["unmarked"] == {**_transfer(res.json(), "Bình")["unmarked"], "by": "Trưởng nhóm", "why": "Ghi nhầm buổi"}


def test_the_payer_reports_from_the_app_and_the_receiver_answers():
    with TestClient(app) as host:
        owner, group, ids, sid, full = _setup(host, "Nhóm Báo Chuyển")
        st = _transfer(full, "Bình")
        plain = TestClient(app)
        plain_token = _member_token(plain, owner, group["invite_code"], "Máy Bình")
        res = plain.post(f"/api/settlements/{st['id']}/claim", headers=_auth(plain_token), json={"device_key": DEVICE})
        assert res.status_code == 201, res.text
        claim = _transfer(res.json(), "Bình")["claim"]
        assert claim and int(_transfer(res.json(), "Bình")["is_paid"]) == 0
        # The payer's phone cannot answer its own report.
        assert plain.post(f"/api/settlement-claims/{claim['id']}/confirm", headers=_auth(plain_token)).status_code == 403
        assert plain.post(f"/api/settlement-claims/{claim['id']}/dismiss", headers=_auth(plain_token)).status_code == 403
        # The receiver does.
        an, an_token = _verified(owner, group, host, ids, "Máy An", "code-an", "An")
        res = an.post(f"/api/settlement-claims/{claim['id']}/confirm", headers=_app(an_token))
        assert res.status_code == 200, res.text
        assert int(_transfer(res.json(), "Bình")["is_paid"]) == 1
        # Nothing left to report.
        assert plain.post(f"/api/settlements/{st['id']}/claim", headers=_auth(plain_token), json={"device_key": DEVICE}).status_code == 409

        # Another group's transfer is not found.
        other = host.post("/api/groups", json={"name": "Nhóm Khác Hẳn"}).json()["token"]
        assert host.post(f"/api/settlements/{st['id']}/claim", headers=_auth(other), json={"device_key": DEVICE}).status_code == 404
        assert host.patch(f"/api/settlements/{st['id']}", headers=_auth(other), json={"is_paid": False, "reason": "not_arrived"}).status_code == 404


def test_a_slip_is_taken_back_at_once_by_the_same_phone_only():
    """DN2 (21/12/2026): "Hoàn tác" right after "Nhận" — no reason, nothing for the payer to
    read, and only for the phone that tapped, for a minute."""
    with TestClient(app) as host:
        owner, group, ids, sid, full = _setup(host, "Bấm nhầm")
        phone, token = _verified(owner, group, host, ids, "Máy An", "code-an", "An")
        binh = _transfer(full, "Bình")
        url = f"/api/settlements/{binh['id']}"

        done = phone.patch(url, headers=_auth(token), json={"is_paid": True}).json()
        paid = _transfer(done, "Bình")
        assert paid["is_paid"] and "marked_key" not in paid and paid["marked_at"] is None
        # another phone, even the Trưởng nhóm's, says why instead
        assert host.patch(url, headers=_auth(owner), json={"is_paid": False, "undo": True}).status_code == 409
        assert host.patch(url, headers=_auth(owner), json={"is_paid": False}).status_code == 400
        back = phone.patch(url, headers=_auth(token), json={"is_paid": False, "undo": True})
        assert back.status_code == 200
        row = _transfer(back.json(), "Bình")
        assert not row["is_paid"] and row["paid_at"] is None and row["unmarked"] is None and row["id"] == binh["id"]
        log = " ".join(line for e in host.get(f"/api/sessions/{sid}/money-log", headers=_auth(owner)).json()["entries"] for line in e["lines"])
        assert "Bỏ đánh dấu đã trả" in log

        # too late
        phone.patch(url, headers=_auth(token), json={"is_paid": True})
        with db_cursor() as cur:
            cur.execute("UPDATE settlements SET marked_at = '2026-01-01 00:00:00' WHERE id = ?", (binh["id"],))
        late = phone.patch(url, headers=_auth(token), json={"is_paid": False, "undo": True})
        assert late.status_code == 409 and "Bỏ đánh dấu" in late.json()["detail"]


def test_undoing_an_answered_report_makes_it_wait_again():
    with TestClient(app) as host:
        owner, group, ids, sid, full = _setup(host, "Bấm nhầm báo")
        phone, token = _verified(owner, group, host, ids, "Máy An", "code-an", "An")
        binh = _transfer(full, "Bình")
        payer = _member_token(host, owner, group["invite_code"], "Máy Bình")
        host.post(f"/api/settlements/{binh['id']}/claim", headers=_auth(payer), json={"device_key": "binh-device-key-000001"})
        claim = _transfer(host.get(f"/api/sessions/{sid}", headers=_auth(owner)).json(), "Bình")["claim"]
        done = phone.post(f"/api/settlement-claims/{claim['id']}/confirm", headers=_auth(token))
        assert done.status_code == 200 and _transfer(done.json(), "Bình")["is_paid"]
        back = phone.patch(f"/api/settlements/{binh['id']}", headers=_auth(token), json={"is_paid": False, "undo": True})
        row = _transfer(back.json(), "Bình")
        assert back.status_code == 200 and not row["is_paid"] and row["claim"]["id"] == claim["id"]
        with db_cursor() as cur:  # an undone answer is no proof for the prizes
            cur.execute("SELECT status, by_receiver, resolved_at FROM settlement_claims WHERE id = ?", (claim["id"],))
            assert tuple(cur.fetchone()) == ("pending", 0, None)


def test_the_receiver_sees_who_marked_it_for_them():
    """DN3 (21/12/2026): a Trưởng / Phó nhóm marking for somebody is named; the name picked on a
    phone is believed only while nobody holds the receiver's name."""
    with TestClient(app) as host:
        owner, group, ids, sid, full = _setup(host, "Đánh dấu hộ")
        me = lambda n: {"X-SmashPay-Me": str(ids[n])}  # noqa: E731
        url = lambda n: f"/api/settlements/{_transfer(full, n)['id']}"  # noqa: E731
        # nobody holds An's name: An's own phone (Trưởng nhóm) is not somebody helping
        row = _transfer(host.patch(url("Chi"), headers=_auth(owner, **me("An")), json={"is_paid": True}).json(), "Chi")
        assert row["is_paid"] and row["marked_by"] is None and row["marked_at"] is None
        host.patch(url("Chi"), headers=_auth(owner), json={"is_paid": False, "undo": True})
        # the same phone as Chi: a helper
        row = _transfer(host.patch(url("Chi"), headers=_auth(owner, **me("Chi")), json={"is_paid": True}).json(), "Chi")
        assert row["marked_by"] == "Trưởng nhóm" and row["marked_at"]
        back = _transfer(host.patch(url("Chi"), headers=_auth(owner), json={"is_paid": False, "undo": True}).json(), "Chi")
        assert back["marked_by"] is None

        phone, token = _verified(owner, group, host, ids, "Máy An", "code-an", "An")
        # An holds the name now: saying "I am An" on the leader's phone does not hide the leader
        row = _transfer(host.patch(url("Chi"), headers=_auth(owner, **me("An")), json={"is_paid": True}).json(), "Chi")
        assert row["marked_by"] == "Trưởng nhóm"
        row = _transfer(phone.patch(url("Bình"), headers=_auth(token), json={"is_paid": True}).json(), "Bình")
        assert row["marked_by"] is None
        phone.patch(url("Bình"), headers=_auth(token), json={"is_paid": False, "undo": True})

        # a report answered by the leader, then a list of debts marked at once
        payer = _member_token(host, owner, group["invite_code"], "Máy Bình")
        host.post(f"{url('Bình')}/claim", headers=_auth(payer), json={"device_key": "binh-device-key-000002"})
        claim = _transfer(host.get(f"/api/sessions/{sid}", headers=_auth(owner)).json(), "Bình")["claim"]
        done = host.post(f"/api/settlement-claims/{claim['id']}/confirm", headers=_auth(owner)).json()
        assert _transfer(done, "Bình")["marked_by"] == "Trưởng nhóm"
        host.patch(url("Bình"), headers=_auth(owner), json={"is_paid": False, "undo": True})
        host.post("/api/settlements/mark-paid", headers=_auth(owner), json={"settlement_ids": [_transfer(full, "Bình")["id"]]})
        assert _transfer(host.get(f"/api/sessions/{sid}", headers=_auth(token)).json(), "Bình")["marked_by"] == "Trưởng nhóm"

        # a deputy who is logged in is named
        deputy, dtoken = _verified(owner, group, host, ids, "Máy Bình 2", "code-binh", "Bình")
        key = next(x["device_key"] for x in host.get("/api/group/devices", headers=_auth(owner)).json() if x["label"] == "Máy Bình 2")
        assert host.post(f"/api/group/devices/{key}/role", headers=_auth(owner), json={"role": "owner"}).status_code == 200
        host.patch(url("Chi"), headers=_auth(owner), json={"is_paid": False, "reason": "not_arrived"})
        row = _transfer(deputy.patch(url("Chi"), headers=_auth(dtoken), json={"is_paid": True}).json(), "Chi")
        assert row["marked_by"] == "Bình"
