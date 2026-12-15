"""Đợt 8.5 Web Push: "Đến lượt bạn" — khóa VAPID, endpoint, lượt sân, đăng ký và gửi."""

import importlib.util
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-push-")

import pytest
from fastapi.testclient import TestClient

import main as main_mod
import push_notify
from api.deps import reset_limiters
from api.routes_push import _push_limiter
from database import db_cursor, init_db
from main import app

_VAPID_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "make_vapid_keys.py")
_spec = importlib.util.spec_from_file_location("smashpay_make_vapid_keys", _VAPID_PATH)
_vapid_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_vapid_tools)
make_pair = _vapid_tools.make_pair

P256 = "p256dh-value-0123456789"
AUTH = "auth-secret-xyz"
AN_ENDPOINT = "https://fcm.googleapis.com/fcm/send/an-phone"
CHI_ENDPOINT = "https://updates.push.services.mozilla.com/wpush/v2/chi-phone"
AN_ENDPOINT_2 = "https://web.push.apple.com/an-phone-replaced"
DEVICE_AN = "device-an-0001"
DEVICE_CHI = "device-chi-0002"
DEVICE_HOST = "device-host-0009"

BOARD = {
    "day": "2026-12-14",
    "round": 2,
    "locked": True,
    "plan": {
        "courts": [
            {
                "court": 1,
                "side_a": [{"id": 1, "name": "An"}, {"id": 2, "name": "Bình"}],
                "side_b": [{"id": 3, "name": "Chi"}, {"id": 4, "name": "Dũng"}],
            }
        ]
    },
}


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    # startup() nạp .env bằng setdefault; chặn để bài test tự quyết định khóa, không đụng file .env.
    monkeypatch.setattr(main_mod, "load_dotenv", lambda *_a, **_k: None)
    monkeypatch.delenv("SMASHPAY_VAPID_PRIVATE_KEY", raising=False)
    init_db()
    reset_limiters()
    _push_limiter.clear()
    yield
    reset_limiters()
    _push_limiter.clear()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _hdr(token, device=None):
    headers = _auth(token)
    if device is not None:
        headers["X-Device-Key"] = device
    return headers


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _enable(monkeypatch):
    private, public = make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", private)
    return public


def _body(member_id, endpoint, p256dh=P256, auth=AUTH):
    return {"member_id": member_id, "endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}


def _patch_send(monkeypatch, result="ok"):
    sent = []

    def fake(subscription, message):
        sent.append((subscription["endpoint"], message))
        if callable(result):
            return result(subscription, message)
        return result

    monkeypatch.setattr(push_notify, "send", fake)
    return sent


def _add_member(client, token, name):
    res = client.post("/api/members", headers=_auth(token), json={"name": name})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _subs(group_id):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM push_subscriptions WHERE group_id = ? ORDER BY id", (group_id,))
        return [dict(r) for r in cur.fetchall()]


def _court(an, binh, chi, dung, round_no):
    return {
        "day": "2026-12-14",
        "round": round_no,
        "locked": True,
        "plan": {
            "courts": [
                {
                    "court": 1,
                    "side_a": [{"id": an, "name": "An"}, {"id": binh, "name": "Bình"}],
                    "side_b": [{"id": chi, "name": "Chi"}, {"id": dung, "name": "Dũng"}],
                }
            ]
        },
    }


def _open_group(client, name="CLB Push"):
    made = client.post("/api/groups", json={"name": name}).json()
    token = made["token"]
    an = _add_member(client, token, "An")
    binh = _add_member(client, token, "Bình")
    chi = _add_member(client, token, "Chi")
    dung = _add_member(client, token, "Dũng")
    phone = _member_token(client, token, made["group"]["invite_code"], "Máy Chi")
    return token, phone, made["group"]["id"], (an, binh, chi, dung)


# ---------------------------------------------------------------- khóa & endpoint


def test_config_off_without_key_on_with_public_key_off_for_garbage(monkeypatch):
    with TestClient(app) as client:
        off = client.get("/api/push/config")
        assert off.status_code == 200
        assert off.json()["enabled"] is False

        public = _enable(monkeypatch)
        on = client.get("/api/push/config").json()
        assert on["enabled"] is True
        assert on["public_key"] == public

        monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", "not-a-valid-vapid-key")
        bad = client.get("/api/push/config").json()
        assert bad["enabled"] is False


def test_endpoint_ok_accepts_only_browser_push_services():
    assert push_notify.endpoint_ok("https://fcm.googleapis.com/fcm/send/x")
    assert push_notify.endpoint_ok("https://updates.push.services.mozilla.com/wpush/v2/x")
    assert push_notify.endpoint_ok("https://web.push.apple.com/x")
    assert push_notify.endpoint_ok("https://wns2-par02p.notify.windows.com/w/?token=x")
    assert not push_notify.endpoint_ok("http://fcm.googleapis.com/fcm/send/x")
    assert not push_notify.endpoint_ok("https://evil.example.com/fcm/send/x")
    assert not push_notify.endpoint_ok("https://fcm.googleapis.com:8443/fcm/send/x")
    assert not push_notify.endpoint_ok("javascript:alert(1)")


def test_turns_empty_until_locked_and_a_new_round():
    assert push_notify.turns({**BOARD, "locked": False}) == {}
    got = push_notify.turns(BOARD)
    assert set(got) == {1, 2, 3, 4}
    assert got[1] == {
        "court": 1,
        "key": "2026-12-14:2:1",
        "partners": ["Bình"],
        "opponents": ["Chi", "Dũng"],
    }
    assert got[2]["court"] == 1 and got[2]["partners"] == ["An"] and got[2]["opponents"] == ["Chi", "Dũng"]
    assert got[3]["court"] == 1 and got[3]["partners"] == ["Dũng"] and got[3]["opponents"] == ["An", "Bình"]
    assert got[4]["court"] == 1 and got[4]["partners"] == ["Chi"] and got[4]["opponents"] == ["An", "Bình"]
    assert push_notify.new_turns(BOARD, BOARD) == {}
    again = push_notify.new_turns(BOARD, {**BOARD, "round": 3})
    assert set(again) == {1, 2, 3, 4}
    assert again[1]["key"] == "2026-12-14:3:1"
    assert again[1]["court"] == 1


def test_turn_message_names_court_partner_and_opponents():
    msg = push_notify.turn_message(push_notify.turns(BOARD)[1])
    assert "Sân 1" in msg["body"]
    assert "Bình" in msg["body"]
    assert "Chi" in msg["body"] and "Dũng" in msg["body"]


# ---------------------------------------------------------------- đăng ký


def test_subscribe_needs_device_key_push_on_good_endpoint_and_own_member(monkeypatch):
    _enable(monkeypatch)
    with TestClient(app) as client:
        token, _, _, (an, _, _, _) = _open_group(client)
        missing = client.post("/api/push/subscribe", headers=_auth(token), json=_body(an, AN_ENDPOINT))
        assert missing.status_code == 400

        monkeypatch.delenv("SMASHPAY_VAPID_PRIVATE_KEY", raising=False)
        off = client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(an, AN_ENDPOINT))
        assert off.status_code == 503

        monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", make_pair()[0])
        bad = client.post(
            "/api/push/subscribe",
            headers=_hdr(token, DEVICE_AN),
            json=_body(an, "https://evil.example.com/push"),
        )
        assert bad.status_code == 400

        other = client.post("/api/groups", json={"name": "Nhóm khác"}).json()
        stranger = _add_member(client, other["token"], "Người lạ")
        foreign = client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(stranger, AN_ENDPOINT))
        assert foreign.status_code == 404

        ok = client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(an, AN_ENDPOINT))
        assert ok.status_code == 200
        assert ok.json()["subscribed"] is True and ok.json()["member_id"] == an


def test_resubscribe_replaces_row_me_hides_secrets_and_delete_removes_it(monkeypatch):
    _enable(monkeypatch)
    with TestClient(app) as client:
        token, _, gid, (an, _, _, _) = _open_group(client)
        assert client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(an, AN_ENDPOINT)).status_code == 200
        again = client.post(
            "/api/push/subscribe",
            headers=_hdr(token, DEVICE_AN),
            json=_body(an, AN_ENDPOINT_2, p256dh=P256 + "bbbb", auth=AUTH + "bbbb"),
        )
        assert again.status_code == 200
        rows = _subs(gid)
        assert len(rows) == 1
        assert rows[0]["endpoint"] == AN_ENDPOINT_2
        assert rows[0]["member_id"] == an

        me = client.get("/api/push/me", headers=_hdr(token, DEVICE_AN))
        assert me.status_code == 200
        body = me.json()
        assert body["subscribed"] is True
        assert body["member_id"] == an
        assert AN_ENDPOINT_2 not in me.text
        assert P256 not in me.text
        assert AUTH not in me.text
        assert "p256dh" not in body and "auth" not in body and "endpoint" not in body

        deleted = client.delete("/api/push/subscribe", headers=_hdr(token, DEVICE_AN))
        assert deleted.status_code == 200
        assert deleted.json()["subscribed"] is False
        assert _subs(gid) == []
        after = client.get("/api/push/me", headers=_hdr(token, DEVICE_AN)).json()
        assert after["subscribed"] is False
        assert after["member_id"] is None


def test_push_test_sends_one_message_or_404(monkeypatch):
    sent = _patch_send(monkeypatch)
    _enable(monkeypatch)
    with TestClient(app) as client:
        token, _, _, (an, _, _, _) = _open_group(client)
        missing = client.post("/api/push/test", headers=_hdr(token, DEVICE_AN))
        assert missing.status_code == 404
        assert sent == []

        assert client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(an, AN_ENDPOINT)).status_code == 200
        ok = client.post("/api/push/test", headers=_hdr(token, DEVICE_AN))
        assert ok.status_code == 200
        assert ok.json()["result"] == "ok"
        assert len(sent) == 1
        assert sent[0][0] == AN_ENDPOINT
        assert sent[0][1]["title"]


# ---------------------------------------------------------------- hàng chờ


def test_board_push_reaches_both_phones_except_the_writer(monkeypatch):
    sent = _patch_send(monkeypatch)
    _enable(monkeypatch)
    with TestClient(app) as client:
        token, phone, _, (an, binh, chi, dung) = _open_group(client)
        assert client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(an, AN_ENDPOINT)).status_code == 200
        assert client.post("/api/push/subscribe", headers=_hdr(phone, DEVICE_CHI), json=_body(chi, CHI_ENDPOINT)).status_code == 200

        first = client.put(
            "/api/pairing-board",
            headers=_hdr(token, DEVICE_HOST),
            json={"data": _court(an, binh, chi, dung, 2), "base_version": 0},
        )
        assert first.status_code == 200
        by_ep = {ep: msg for ep, msg in sent}
        assert set(by_ep) == {AN_ENDPOINT, CHI_ENDPOINT}
        assert "Sân 1" in by_ep[AN_ENDPOINT]["body"]
        assert "Bình" in by_ep[AN_ENDPOINT]["body"]
        assert "Chi" in by_ep[AN_ENDPOINT]["body"] and "Dũng" in by_ep[AN_ENDPOINT]["body"]
        assert "Sân 1" in by_ep[CHI_ENDPOINT]["body"]

        sent.clear()
        again = client.put(
            "/api/pairing-board",
            headers=_hdr(token, DEVICE_HOST),
            json={"data": _court(an, binh, chi, dung, 2), "base_version": first.json()["version"]},
        )
        assert again.status_code == 200
        assert sent == []

        written = client.put(
            "/api/pairing-board",
            headers=_hdr(token, DEVICE_AN),
            json={"data": _court(an, binh, chi, dung, 3), "base_version": again.json()["version"]},
        )
        assert written.status_code == 200
        assert [ep for ep, _ in sent] == [CHI_ENDPOINT]
        assert "Sân 1" in sent[0][1]["body"]
        assert "Dũng" in sent[0][1]["body"]
        assert "An" in sent[0][1]["body"] and "Bình" in sent[0][1]["body"]


def test_gone_and_five_errors_delete_the_subscription(monkeypatch):
    assert push_notify.MAX_FAILS == 5

    def result(subscription, _message):
        if subscription["endpoint"] == CHI_ENDPOINT:
            return "gone"
        return "error"

    sent = _patch_send(monkeypatch, result)
    _enable(monkeypatch)
    with TestClient(app) as client:
        token, phone, gid, (an, binh, chi, dung) = _open_group(client)
        assert client.post("/api/push/subscribe", headers=_hdr(token, DEVICE_AN), json=_body(an, AN_ENDPOINT)).status_code == 200
        assert client.post("/api/push/subscribe", headers=_hdr(phone, DEVICE_CHI), json=_body(chi, CHI_ENDPOINT)).status_code == 200

        version = 0
        for n in range(push_notify.MAX_FAILS):
            res = client.put(
                "/api/pairing-board",
                headers=_hdr(token, DEVICE_HOST),
                json={"data": _court(an, binh, chi, dung, n + 1), "base_version": version},
            )
            assert res.status_code == 200, res.text
            version = res.json()["version"]
            rows = _subs(gid)
            assert all(r["endpoint"] != CHI_ENDPOINT for r in rows)
            an_rows = [r for r in rows if r["endpoint"] == AN_ENDPOINT]
            if n + 1 < push_notify.MAX_FAILS:
                assert len(an_rows) == 1
                assert an_rows[0]["fails"] == n + 1
            else:
                assert an_rows == []
        assert _subs(gid) == []
        assert sum(1 for ep, _ in sent if ep == AN_ENDPOINT) == push_notify.MAX_FAILS
        assert sum(1 for ep, _ in sent if ep == CHI_ENDPOINT) == 1


def test_private_key_accepts_whole_line_and_quotes(monkeypatch):
    import push_notify

    for pasted in ("abc123", "  abc123 ", "SMASHPAY_VAPID_PRIVATE_KEY=abc123", '"abc123"', "'abc123'", 'SMASHPAY_VAPID_PRIVATE_KEY="abc123"'):
        monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", pasted)
        assert push_notify.private_key() == "abc123", pasted


def test_public_key_from_whole_pasted_line(monkeypatch):
    import push_notify
    from tools.make_vapid_keys import make_pair

    private, public = make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", f"SMASHPAY_VAPID_PRIVATE_KEY={private}")
    assert push_notify.public_key() == public
