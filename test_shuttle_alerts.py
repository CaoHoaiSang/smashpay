"""Kho cầu, nhắc mua đúng lúc: số quả mỗi buổi + ngày đánh qua API, chọn loại cầu theo buổi,
bật / tắt nhắc tách khỏi "Đến lượt bạn", và gửi nhắc đúng lúc (không gửi 2 lần, không gửi đêm)."""

import importlib.util
import os
import tempfile
from datetime import datetime, time, timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-shuttle-alerts-")

import pytest
from fastapi.testclient import TestClient

import main as main_mod
import push_notify
from api import shuttle_alerts
from api.deps import reset_limiters
from api.routes_push import _push_limiter, notify_turns
from database import db_cursor, init_db
from main import app
from monetization import today_vn

_VAPID_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "make_vapid_keys.py")
_spec = importlib.util.spec_from_file_location("smashpay_make_vapid_keys_alerts", _VAPID_PATH)
_vapid_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_vapid_tools)

KEYS = {"p256dh": "p256dh-value-0123456789", "auth": "auth-secret-xyz"}
DEVICE_AN = "device-an-stock-01"
DEVICE_CHI = "device-chi-stock-02"
TODAY = today_vn()
NOON = datetime.combine(TODAY, time(10, 5))


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    monkeypatch.setattr(main_mod, "load_dotenv", lambda *_a, **_k: None)
    monkeypatch.delenv("SMASHPAY_VAPID_PRIVATE_KEY", raising=False)
    monkeypatch.setattr(shuttle_alerts, "now_vn", lambda: NOON)
    init_db()
    reset_limiters()
    _push_limiter.clear()
    yield
    reset_limiters()
    _push_limiter.clear()


def _auth(token, device=None):
    headers = {"Authorization": f"Bearer {token}"}
    if device:
        headers["X-Device-Key"] = device
    return headers


def _group(client, name="CLB Nhắc Cầu", names=("An", "Bình", "Chi", "Dũng")):
    made = client.post("/api/groups", json={"name": name}).json()
    token = made["token"]
    ids = {n: client.post("/api/members", headers=_auth(token), json={"name": n}).json()["id"] for n in names}
    gid = client.get("/api/group", headers=_auth(token)).json()["id"]
    return token, ids, gid


def _session(client, token, people, day):
    res = client.post("/api/sessions", headers=_auth(token), json={"title": f"Buổi {day}", "played_at": day.isoformat(), "participant_ids": people})
    assert res.status_code in (200, 201), res.text
    return res.json()["session"]["id"]


def _buy(client, token, payer, brand="Thành Công 77", tubes=1, price=240000, bought=None):
    body = {"brand": brand, "tubes": tubes, "per_tube": 12, "price_per_tube": price, "payer_id": payer}
    if bought:
        body["bought_on"] = bought.isoformat()
    res = client.post("/api/shuttles/batches", headers=_auth(token), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def _use(client, token, sid, count, picks=None, device=None):
    body = {"count": count}
    if picks is not None:
        body["picks"] = picks
    return client.put(f"/api/sessions/{sid}/shuttles", headers=_auth(token, device), json=body)


def _enable(monkeypatch):
    private, _public = _vapid_tools.make_pair()
    monkeypatch.setenv("SMASHPAY_VAPID_PRIVATE_KEY", private)


def _patch_send(monkeypatch):
    sent = []

    def fake(subscription, message, **kwargs):
        sent.append((subscription["endpoint"], message, kwargs))
        return "ok"

    monkeypatch.setattr(push_notify, "send", fake)
    return sent


def _subscribe(client, token, device, member_id, name, topic="stock"):
    res = client.post(
        "/api/push/subscribe",
        headers=_auth(token, device),
        json={"member_id": member_id, "endpoint": f"https://fcm.googleapis.com/fcm/send/{name}", "keys": KEYS, "topic": topic},
    )
    assert res.status_code == 200, res.text
    return res.json()


def _weekly_group(client, name, evenings=(21, 14, 7), each=8, tubes=3):
    """A group that plays every week on today's weekday and used `each` shuttles each time."""
    token, ids, gid = _group(client, name)
    people = list(ids.values())
    _buy(client, token, ids["An"], tubes=tubes, bought=TODAY - timedelta(days=30))
    for back in evenings:
        sid = _session(client, token, people, TODAY - timedelta(days=back))
        assert _use(client, token, sid, each).status_code == 200
    return token, ids, gid


def _alert(gid):
    with db_cursor() as cur:
        return shuttle_alerts.alert_row(cur, gid)


def test_overview_learns_the_usual_evening_the_play_days_and_the_next_evening():
    with TestClient(app) as client:
        token, ids, gid = _group(client, "CLB Thói Quen")
        people = list(ids.values())
        _buy(client, token, ids["An"], tubes=3, bought=TODAY - timedelta(days=30))
        tomorrow = TODAY + timedelta(days=1)
        for back, count in ((13, 8), (6, 7), (11, 9), (4, 8)):  # two weekdays, two weeks each
            sid = _session(client, token, people, TODAY - timedelta(days=back))
            assert _use(client, token, sid, count).status_code == 200
        data = client.get("/api/shuttles", headers=_auth(token)).json()
        assert data["stock"] == 36 - 32 and data["need"] == 8
        assert data["low"] is True and data["alert"] is True and data["snoozed"] is False
        assert data["play_days"] == sorted({tomorrow.weekday(), (TODAY - timedelta(days=4)).weekday()})
        assert data["next_play"] == tomorrow.isoformat() and data["next_play_from"] == "habit" and data["days_to_play"] == 1
        # A sign-up sheet for today wins over tomorrow's habit evening.
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO signups (group_id, token, title, starts_at) VALUES (?, ?, 'Tối nay', ?)",
                (gid, f"tok-alert-{gid}", TODAY.isoformat() + " 19:00"),
            )
        data = client.get("/api/shuttles", headers=_auth(token)).json()
        assert data["next_play"] == TODAY.isoformat() and data["next_play_from"] == "plan" and data["days_to_play"] == 0
        # Buying a tube ends the "low" spell.
        data = _buy(client, token, ids["An"])
        assert data["stock"] == 16 and data["low"] is False and data["alert"] is False and data["sessions_left"] == 2


def test_two_kinds_stay_apart_and_the_evening_says_which_was_used():
    with TestClient(app) as client:
        token, ids, _gid = _group(client, "CLB Hai Loại Cầu")
        people = list(ids.values())
        _buy(client, token, ids["An"], brand="Hải Yến S70", tubes=1, price=240000, bought=TODAY - timedelta(days=20))
        old = _session(client, token, people, TODAY - timedelta(days=3))
        assert _use(client, token, old, 9).status_code == 200  # 3 Hải Yến left
        _buy(client, token, ids["Bình"], brand="Thành Công 77", tubes=2, price=300000)
        sid = _session(client, token, people, TODAY)
        state = client.get(f"/api/sessions/{sid}/shuttles", headers=_auth(token)).json()
        assert [(k["brand"], k["remaining"]) for k in state["kinds"]] == [("Hải Yến S70", 3), ("Thành Công 77", 24)]
        overview = client.get("/api/shuttles", headers=_auth(token)).json()
        assert [(k["brand"], k["remaining"]) for k in overview["kinds"]] == [("Hải Yến S70", 3), ("Thành Công 77", 24)]

        # Tonight only the new kind was opened: the old 3 stay, the price is the new tube's.
        res = _use(client, token, sid, 6, picks=[{"brand": "  thành công 77 ", "count": 6}])
        assert res.status_code == 200, res.text
        applied = res.json()["shuttles"]["applied"]
        assert applied["count"] == 6 and applied["amount"] == 150000
        assert [(l["brand"], l["count"]) for l in applied["lines"]] == [("Thành Công 77", 6)]
        left = {b["brand"]: b["remaining"] for b in client.get("/api/shuttles", headers=_auth(token)).json()["batches"]}
        assert left == {"Hải Yến S70": 3, "Thành Công 77": 18}

        # Some of each: each kind at its own price, paid back to whoever bought it.
        res = _use(client, token, sid, 6, picks=[{"brand": "Hải Yến S70", "count": 2}, {"brand": "Thành Công 77", "count": 4}])
        assert res.status_code == 200, res.text
        lines = {l["brand"]: (l["count"], l["amount"], l["payer_name"]) for l in res.json()["shuttles"]["applied"]["lines"]}
        assert lines == {"Hải Yến S70": (2, 40000, "An"), "Thành Công 77": (4, 100000, "Bình")}

        assert _use(client, token, sid, 7, picks=[{"brand": "Thành Công 77", "count": 6}]).status_code == 400
        short = _use(client, token, sid, 5, picks=[{"brand": "Hải Yến S70", "count": 5}])
        assert short.status_code == 400 and "chỉ còn 3 quả" in short.json()["detail"]
        assert _use(client, token, sid, 2, picks=[{"brand": "Vina Star", "count": 2}]).status_code == 400
        # The failed tries changed nothing; without picks the oldest tube still goes first.
        res = _use(client, token, sid, 4)
        assert [(l["brand"], l["count"]) for l in res.json()["shuttles"]["applied"]["lines"]] == [("Hải Yến S70", 3), ("Thành Công 77", 1)]


def test_stock_reminders_are_asked_for_apart_from_the_turn_call(monkeypatch):
    _enable(monkeypatch)
    sent = _patch_send(monkeypatch)
    with TestClient(app) as client:
        token, ids, gid = _group(client, "CLB Bật Nhắc")
        assert client.get("/api/push/me", headers=_auth(token, DEVICE_AN)).json()["stock"] is False
        out = _subscribe(client, token, DEVICE_AN, ids["An"], "an-stock", topic="stock")
        assert out == {"subscribed": False, "stock": True, "fund": False, "fund_note": "", "member_id": ids["An"]}
        # A phone that only asked about the stock is not called to a court.
        assert notify_turns(gid, {ids["An"]: {"court": 1, "key": "d:1:1", "partners": [], "opponents": []}}) == 0 and sent == []
        out = _subscribe(client, token, DEVICE_AN, ids["An"], "an-stock", topic="turn")
        assert out["subscribed"] is True and out["stock"] is True
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM push_subscriptions WHERE group_id = ?", (gid,))
            assert cur.fetchone()["n"] == 1
        off = client.request("DELETE", "/api/push/subscribe", headers=_auth(token, DEVICE_AN), json={"endpoint": "", "topic": "stock"}).json()
        assert off == {"subscribed": True, "stock": False, "fund": False}
        assert client.get("/api/push/me", headers=_auth(token, DEVICE_AN)).json()["subscribed"] is True
        # The old app sends no topic: that is the turn call; nothing left means the row goes.
        off = client.request("DELETE", "/api/push/subscribe", headers=_auth(token, DEVICE_AN), json={"endpoint": ""}).json()
        assert off == {"subscribed": False, "stock": False, "fund": False}
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM push_subscriptions WHERE group_id = ?", (gid,))
            assert cur.fetchone()["n"] == 0


def test_first_notice_after_the_evening_then_two_days_and_one_day_before_the_next(monkeypatch):
    _enable(monkeypatch)
    sent = _patch_send(monkeypatch)
    with TestClient(app) as client:
        token, ids, gid = _weekly_group(client, "CLB Nhắc Đúng Lúc")  # 36 − 24 = 12 left, ~8 an evening
        _subscribe(client, token, DEVICE_AN, ids["An"], "an-phone")
        _subscribe(client, token, DEVICE_CHI, ids["Chi"], "chi-phone")
        assert shuttle_alerts.process_group(gid, NOON) is None and sent == []  # 12 ≥ 8: fine

        tonight = _session(client, token, list(ids.values()), TODAY)
        assert _use(client, token, tonight, 8, device=DEVICE_AN).status_code == 200  # 4 left < 8
        # Sent right after the answer, to the other phone only (An's shows the pop-up).
        assert [e for e, _m, _k in sent] == ["https://fcm.googleapis.com/fcm/send/chi-phone"]
        _endpoint, message, kwargs = sent[0]
        next_week = TODAY + timedelta(days=7)
        assert "Còn 4 quả" in message["body"] and "~8 quả" in message["body"]
        assert f"{next_week.day}/{next_week.month}" in message["body"] and "còn 7 ngày" in message["body"]
        assert message["url"] == f"/?kho=1&g={gid}" and message["actions"][0]["action"] == "bought"
        assert kwargs == {"ttl": push_notify.STOCK_TTL_SECONDS, "urgency": "normal"}
        assert _alert(gid)["pushes"] == 1

        # Nothing more today, nothing while the next evening is far.
        assert shuttle_alerts.process_group(gid, NOON + timedelta(hours=5)) is None
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=3)) is None
        assert len(sent) == 1
        # Two days before, then the day before: both phones; never twice, never on the day.
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=5)) == "d2"
        assert len(sent) == 3 and "còn 2 ngày" in sent[-1][1]["body"]
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=5, hours=4)) is None
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=6)) == "d1"
        assert len(sent) == 5 and "ngày mai" in sent[-1][1]["body"]
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=7)) is None
        assert len(sent) == 5 and _alert(gid)["pushes"] == 3

        # "Đã mua": the purchase is recorded, the spell ends and so do the reminders.
        _buy(client, token, ids["An"], tubes=2)
        assert _alert(gid) == {}
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=6)) is None and len(sent) == 5


def test_no_push_at_night_it_waits_for_the_morning(monkeypatch):
    _enable(monkeypatch)
    sent = _patch_send(monkeypatch)
    night = datetime.combine(TODAY, time(21, 40))
    monkeypatch.setattr(shuttle_alerts, "now_vn", lambda: night)
    with TestClient(app) as client:
        token, ids, gid = _weekly_group(client, "CLB Đánh Khuya", tubes=2)  # 24 − 24 = 0... one tube more below
        _buy(client, token, ids["An"], tubes=1)  # 12 left
        _subscribe(client, token, DEVICE_AN, ids["An"], "an-night")
        tonight = _session(client, token, list(ids.values()), TODAY)
        assert _use(client, token, tonight, 8, device=DEVICE_CHI).status_code == 200
        assert sent == [] and _alert(gid)["pushes"] == 0
        assert shuttle_alerts.process_group(gid, datetime.combine(TODAY + timedelta(days=1), time(7, 30))) is None
        assert shuttle_alerts.process_group(gid, datetime.combine(TODAY + timedelta(days=1), time(8, 10))) == "first"
        assert len(sent) == 1


def test_snooze_holds_the_push_until_tomorrow(monkeypatch):
    _enable(monkeypatch)
    sent = _patch_send(monkeypatch)
    with TestClient(app) as client:
        token, ids, gid = _weekly_group(client, "CLB Nhắc Sau", evenings=(21, 14, 7, 0), tubes=3)  # 4 left
        _subscribe(client, token, DEVICE_AN, ids["An"], "an-snooze")
        res = client.post("/api/shuttles/alert/snooze", headers=_auth(token))
        assert res.status_code == 200 and res.json()["snoozed"] is True
        assert res.json()["snooze_until"] == (TODAY + timedelta(days=1)).isoformat()
        assert shuttle_alerts.process_group(gid, NOON) is None and sent == []
        assert shuttle_alerts.process_group(gid, NOON + timedelta(days=1)) == "first"
        assert len(sent) == 1


def test_only_groups_with_a_short_stock_and_a_phone_that_asked(monkeypatch):
    _enable(monkeypatch)
    sent = _patch_send(monkeypatch)
    with TestClient(app) as client:
        low_token, low_ids, low_gid = _weekly_group(client, "CLB Hết Cầu Không Ai Bật", evenings=(21, 14, 7, 0))
        fine_token, fine_ids, fine_gid = _weekly_group(client, "CLB Còn Nhiều Cầu", tubes=6)
        _subscribe(client, fine_token, DEVICE_CHI, fine_ids["Chi"], "chi-fine")
        # Low but nobody asked: no push, no row. Asked but not low: no push either.
        assert shuttle_alerts.process_group(low_gid, NOON) is None and _alert(low_gid) == {}
        assert shuttle_alerts.process_group(fine_gid, NOON) is None
        assert shuttle_alerts.run_due(NOON) == 0 and sent == []
        _subscribe(client, low_token, DEVICE_AN, low_ids["An"], "an-low")
        assert shuttle_alerts.run_due(NOON) >= 1
        assert [e for e, _m, _k in sent] == ["https://fcm.googleapis.com/fcm/send/an-low"]
        # A group that stopped using its stock a long time ago is left alone.
        with db_cursor() as cur:
            cur.execute("UPDATE sessions SET played_at = ? WHERE group_id = ?", ((TODAY - timedelta(days=60)).isoformat(), low_gid))
            cur.execute("DELETE FROM shuttle_alerts WHERE group_id = ?", (low_gid,))
        assert shuttle_alerts.process_group(low_gid, NOON) is None and len(sent) == 1


def test_everything_is_off_without_the_server_key(monkeypatch):
    sent = _patch_send(monkeypatch)
    with TestClient(app) as client:
        token, ids, gid = _weekly_group(client, "CLB Chưa Bật Push", evenings=(21, 14, 7, 0))
        assert client.get("/api/shuttles", headers=_auth(token)).json()["alert"] is True  # the card still warns
        assert shuttle_alerts.process_group(gid, NOON) is None and shuttle_alerts.run_due(NOON) == 0 and sent == []
