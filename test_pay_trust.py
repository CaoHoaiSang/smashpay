"""Public pay page (/?tra=): the trust box and "Báo cáo trang này" (12/2026)."""

import os
import sqlite3
import tempfile
from datetime import timedelta

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-pay-trust-")

import pytest
from fastapi.testclient import TestClient

from api import routes_pay_link
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn

ADMIN_KEY = "strong-admin-key-2026"
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    init_db()
    reset_limiters()
    with db_cursor() as cur:
        cur.execute("DELETE FROM pay_reports")
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name, evenings=1):
    """A group with `evenings` evenings of 2 people, each with a pay link; returns the last link."""
    created = client.post("/api/groups", json={"name": name}).json()
    token = created["token"]
    a = client.post("/api/members", headers=_auth(token), json={"name": "Lan"}).json()["id"]
    b = client.post("/api/members", headers=_auth(token), json={"name": "Minh"}).json()["id"]
    link = ""
    for i in range(evenings):
        day = (today_vn() - timedelta(days=i + 1)).isoformat()
        sid = client.post(
            "/api/sessions",
            headers=_auth(token),
            json={"title": f"Buổi {i + 1}", "played_at": day, "participant_ids": [a, b]},
        ).json()["session"]["id"]
        link = client.post(f"/api/sessions/{sid}/pay-link", headers=_auth(token)).json()["token"]
    return token, created["group"], link


def test_trust_box_counts_real_evenings_and_flags_new_groups():
    with TestClient(app) as client:
        _, group, link = _group(client, "CLB Tin Cậy", evenings=2)
        trust = client.get(f"/api/public/pay/{link}").json()["trust"]
        assert trust["sessions"] == 2
        assert trust["since"] == today_vn().isoformat()[:7]
        assert trust["new"] is True  # just created

        # An evening in the future, or with one person, is not a real evening played.
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO sessions (group_id, title, played_at) VALUES (?, 'Mai', ?)",
                (group["id"], (today_vn() + timedelta(days=3)).isoformat()),
            )
            old = (today_vn() - timedelta(days=60)).isoformat()
            cur.execute("UPDATE groups SET created_at = ? WHERE id = ?", (f"{old} 09:00:00", group["id"]))
        trust = client.get(f"/api/public/pay/{link}").json()["trust"]
        assert trust["sessions"] == 2
        assert trust["since"] == old[:7]
        assert trust["new"] is True  # old, but only 2 evenings

        _, _, busy_link = _group(client, "CLB Nhiều Buổi", evenings=3)
        with db_cursor() as cur:
            cur.execute(
                "UPDATE groups SET created_at = ? WHERE name = 'CLB Nhiều Buổi'",
                (f"{old} 09:00:00",),
            )
        assert client.get(f"/api/public/pay/{busy_link}").json()["trust"]["new"] is False


def test_report_reaches_only_the_site_owner_and_changes_nothing():
    with TestClient(app) as client:
        token, group, link = _group(client, "CLB Bị Báo", evenings=1)
        before = client.get(f"/api/public/pay/{link}").json()

        assert client.post(f"/api/public/pay/{link}/report", json={"reason": "nonsense"}).status_code == 422
        assert client.post("/api/public/pay/ZZZZZZZZZZ/report", json={"reason": "scam"}).status_code == 404
        ok = client.post(f"/api/public/pay/{link}/report", json={"reason": "scam"})
        assert ok.status_code == 200 and ok.json() == {"ok": True}
        # Same phone network, same evening: still one report.
        assert client.post(f"/api/public/pay/{link}/report", json={"reason": "other"}).status_code == 200
        with db_cursor() as cur:
            cur.execute("SELECT ip_hash, reason FROM pay_reports WHERE group_id = ?", (group["id"],))
            rows = [dict(r) for r in cur.fetchall()]
        assert len(rows) == 1 and rows[0]["reason"] == "scam"
        assert "testclient" not in rows[0]["ip_hash"] and len(rows[0]["ip_hash"]) == 16

        # The page and the group look exactly the same afterwards.
        assert client.get(f"/api/public/pay/{link}").json() == before
        assert "reports" not in client.get("/api/group", headers=_auth(token)).text

        # Only the site owner reads them.
        assert client.get("/api/admin/pay-reports").status_code == 401
        items = client.get("/api/admin/pay-reports", headers=ADMIN).json()["items"]
        mine = next(i for i in items if i["group_id"] == group["id"])
        assert mine["group_name"] == "CLB Bị Báo"
        assert mine["reports"] == 1 and mine["reasons"] == {"scam": 1} and mine["evenings"] == 1
        assert mine["sessions"] == 1 and mine["new"] is True
        assert "ip_hash" not in str(items)

        assert client.post(f"/api/admin/pay-reports/{group['id']}/dismiss").status_code == 401
        left = client.post(f"/api/admin/pay-reports/{group['id']}/dismiss", headers=ADMIN).json()["items"]
        assert all(i["group_id"] != group["id"] for i in left)


def test_reports_are_rate_limited_and_left_out_of_backups():
    with TestClient(app) as client:
        token, group, link = _group(client, "CLB Giới Hạn", evenings=1)
        assert client.post(f"/api/public/pay/{link}/report", json={"reason": "unknown"}).status_code == 200
        backup = client.get("/api/group/backup", headers=_auth(token))
        assert backup.status_code == 200
        path = os.path.join(tempfile.mkdtemp(prefix="smashpay-pay-trust-bk-"), "b.db")
        with open(path, "wb") as fh:
            fh.write(backup.content)
        con = sqlite3.connect(path)
        try:
            assert con.execute("SELECT COUNT(*) FROM pay_reports").fetchone()[0] == 0
        finally:
            con.close()

        for _ in range(routes_pay_link._pay_report_limiter.limit - 1):
            client.post(f"/api/public/pay/{link}/report", json={"reason": "other"})
        assert client.post(f"/api/public/pay/{link}/report", json={"reason": "other"}).status_code == 429
