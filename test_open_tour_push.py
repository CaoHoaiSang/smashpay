"""Giải mở: báo VĐV "Mời bạn vào sân" / "Sắp tới trận" khi đã đóng trang (Web Push, 12/2026)."""

import importlib.util
import json
import os
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-ot-push-")

import pytest
from fastapi.testclient import TestClient

import api.routes_open_tour_push as ot_push
import api.routes_open_tours as routes
import main as main_mod
import push_notify
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

_VAPID_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "make_vapid_keys.py")
_spec = importlib.util.spec_from_file_location("smashpay_make_vapid_keys_ot", _VAPID_PATH)
_vapid_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_vapid_tools)

KEYS = {"p256dh": "p256dh-value-0123456789", "auth": "auth-secret-xyz"}
REF = "ref-phone-aaaa-0001"


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    monkeypatch.setattr(main_mod, "load_dotenv", lambda *_a, **_k: None)
    monkeypatch.delenv("SMASHPAY_VAPID_PRIVATE_KEY", raising=False)
    monkeypatch.setattr(routes, "pro_settings", lambda: {"tour_free_entries": 100, "tour_price": 199000})
    init_db()
    reset_limiters()
    ot_push._limiter.clear()
    yield
    reset_limiters()
    ot_push._limiter.clear()


@pytest.fixture
def sent(monkeypatch):
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", _vapid_tools.make_pair()[0])
    out = []

    def fake(sub, message, ttl=600, urgency="high"):
        out.append({"endpoint": sub["endpoint"], "ttl": ttl, "urgency": urgency, **message})
        return "ok"

    monkeypatch.setattr(push_notify, "send", fake)
    return out


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _drawn_tour(client, name, courts=1, day=None):
    """One doubles event, 4 pairs from 4 phones, drawn, with a referee link."""
    token = client.post("/api/groups", json={"name": name}).json()["token"]
    tu = client.post(
        "/api/members",
        headers=_auth(token),
        json={"name": "Tú", "bank_id": "VCB", "account_no": "0011223344", "account_name": "TRAN TU"},
    ).json()["id"]
    tour = client.post(
        "/api/open-tours",
        headers=_auth(token),
        json={
            "title": "Giải Báo Trận",
            "date": day or today_vn().isoformat(),
            "time": "07:30",
            "venue": "Sân Quận 10",
            "receiver_member_id": tu,
            "courts": courts,
            "events": [{"name": "Đôi nam", "kind": "doubles", "fee": 0}],
        },
    ).json()
    link, ev = tour["token"], tour["events"][0]["id"]
    phones = {}
    for i in range(4):
        device = f"player-phone-{i:04d}"
        res = client.post(
            f"/api/public/open-tours/{link}/entries",
            json={"event_id": ev, "player1": f"Nam {i + 1}", "player2": f"Bạn {i + 1}", "device_key": device},
        )
        assert res.status_code == 201, res.text
        phones[res.json()["entry_id"]] = device
    assert client.post(f"/api/open-tours/{tour['id']}/events/{ev}/draw", headers=_auth(token), json={}).status_code == 200
    ref = client.post(f"/api/open-tours/{tour['id']}/referee", headers=_auth(token), json={}).json()["ref_token"]
    return token, tour, ev, phones, ref


def _subscribe(client, link, device, endpoint):
    return client.post(
        f"/api/public/open-tours/{link}/push",
        headers={"X-Device-Key": device},
        json={"endpoint": endpoint, "keys": KEYS},
    )


def _first_ready(client, link, ev):
    view = client.get(f"/api/public/open-tours/{link}").json()
    bracket = view["events"][0]["bracket"]
    return [m for m in bracket["matches"] if m["a"] is not None and m["b"] is not None and m["score_a"] is None]


def test_only_a_registered_phone_turns_it_on(sent):
    with TestClient(app) as client:
        _, tour, ev, phones, _ = _drawn_tour(client, "CLB Báo Trận 1")
        link = tour["token"]
        stranger = client.get(f"/api/public/open-tours/{link}/push", headers={"X-Device-Key": "stranger-phone-01"}).json()
        assert stranger["enabled"] is True and stranger["can"] is False and stranger["subscribed"] is False
        assert _subscribe(client, link, "stranger-phone-01", "https://fcm.googleapis.com/fcm/send/x").status_code == 403

        device = next(iter(phones.values()))
        assert client.get(f"/api/public/open-tours/{link}/push", headers={"X-Device-Key": device}).json()["can"] is True
        assert _subscribe(client, link, device, "https://evil.example/push").status_code == 400
        assert _subscribe(client, link, device, "https://fcm.googleapis.com/fcm/send/p0").status_code == 200
        me = client.get(f"/api/public/open-tours/{link}/push", headers={"X-Device-Key": device}).json()
        assert me["subscribed"] is True
        # Nothing about the phone or its endpoint shows on the public page.
        assert "fcm.googleapis" not in client.get(f"/api/public/open-tours/{link}").text
        with db_cursor() as cur:
            cur.execute("SELECT device_hash FROM open_tour_push")
            assert all(device not in r["device_hash"] for r in cur.fetchall())

        assert client.delete(f"/api/public/open-tours/{link}/push", headers={"X-Device-Key": device}).json() == {"subscribed": False}
        assert client.get(f"/api/public/open-tours/{link}/push", headers={"X-Device-Key": device}).json()["subscribed"] is False


def test_called_players_are_told_once(sent):
    with TestClient(app) as client:
        _, tour, ev, phones, ref = _drawn_tour(client, "CLB Báo Trận 2", courts=1)
        link = tour["token"]
        for i, device in enumerate(phones.values()):
            assert _subscribe(client, link, device, f"https://fcm.googleapis.com/fcm/send/p{i}").status_code == 200
        match = _first_ready(client, link, ev)[0]
        playing = {phones[match["a"]], phones[match["b"]]}

        res = client.post(
            f"/api/ref/open-tours/{ref}/events/{ev}/matches/{match['no']}/call",
            json={"court": 1, "referee": "Trọng tài Hùng", "device_key": REF},
        )
        assert res.status_code == 200, res.text
        calls = [m for m in sent if "Mời bạn vào Sân 1" in m["title"]]
        assert len(calls) == 2 and all(m["urgency"] == "high" and m["url"] == f"/?giai={link}" for m in calls)
        assert "gặp" in calls[0]["body"]
        # The other pair is next on the only court: told to warm up.
        soon = [m for m in sent if m["title"].startswith("⏱")]
        assert len(soon) == 2 and all("trận kế tiếp" in m["body"] for m in soon)
        assert "shopee" not in json.dumps(sent).lower()

        # Calling again (e.g. a second tap) sends nothing new.
        before = len(sent)
        client.post(f"/api/ref/open-tours/{ref}/events/{ev}/matches/{match['no']}/call",
                    json={"court": 1, "referee": "Trọng tài Hùng", "device_key": REF})
        assert len(sent) == before

        # A score frees the court; nobody is told twice about the same match.
        client.put(f"/api/ref/open-tours/{ref}/events/{ev}/matches/{match['no']}",
                   json={"score_a": 21, "score_b": 15, "referee": "Trọng tài Hùng", "device_key": REF})
        keys = [(m["endpoint"], m["tag"]) for m in sent]
        assert len(keys) == len(set(keys))
        called_endpoints = {m["endpoint"] for m in calls}
        assert len(called_endpoints) == len(playing) == 2


def test_no_alerts_on_other_days_or_after_the_tournament(sent):
    with TestClient(app) as client:
        day = (today_vn() + timedelta(days=5)).isoformat()
        token, tour, ev, phones, ref = _drawn_tour(client, "CLB Báo Trận 3", day=day)
        link = tour["token"]
        device = next(iter(phones.values()))
        assert _subscribe(client, link, device, "https://fcm.googleapis.com/fcm/send/q").status_code == 200
        match = _first_ready(client, link, ev)[0]
        client.post(f"/api/ref/open-tours/{ref}/events/{ev}/matches/{match['no']}/call",
                    json={"court": 1, "referee": "Trọng tài", "device_key": REF})
        assert sent == []

        assert client.patch(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={"status": "finished"}).status_code == 200
        assert _subscribe(client, link, device, "https://fcm.googleapis.com/fcm/send/q").status_code == 409


def test_push_off_on_the_server_means_off_everywhere():
    with TestClient(app) as client:
        _, tour, _ev, phones, _ = _drawn_tour(client, "CLB Báo Trận 4")
        device = next(iter(phones.values()))
        state = client.get(f"/api/public/open-tours/{tour['token']}/push", headers={"X-Device-Key": device}).json()
        assert state["enabled"] is False and state["public_key"] is None
        assert _subscribe(client, tour["token"], device, "https://fcm.googleapis.com/fcm/send/z").status_code == 503
