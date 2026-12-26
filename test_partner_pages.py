"""Đợt 3 — trang nhà phân phối / nhà tài trợ và trang quản trị Đối tác (mẫu NP1, TT1, AD1).

The switch closes the pages; a link opens nothing without the partner's confirmed login; the
distributor sees name + phone only for orders that ship; the sponsor never sees anyone; a player's
"mã không dùng được" is counted, not named; any partner's link can be changed from AD1."""
import os
import tempfile

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-test-partner-pages-")

import pytest
from fastapi.testclient import TestClient

from api import routes_challenge, routes_group_buy, routes_partner_pages
from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app

ADMIN_KEY = "partner-pages-admin-key-123"
ADMIN = {"X-Admin-Key": ADMIN_KEY}
APP = {"X-SmashPay-App": "1"}


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", ADMIN_KEY)
    init_db()
    reset_limiters()
    state = {"account": None}
    monkeypatch.setattr(routes_partner_pages, "login_account_id", lambda request: state["account"])
    on = {"partner_pages", "group_buy", "challenge"}
    monkeypatch.setattr(routes_partner_pages, "feature_on", lambda name: name in on)
    monkeypatch.setattr(routes_group_buy, "feature_on", lambda name: name in on)
    yield state
    reset_limiters()


def _account(name):
    with db_cursor() as cur:
        cur.execute("INSERT INTO accounts (name, created_at) VALUES (?, '2026-11-03 10:00:00')", (name,))
        return int(cur.lastrowid)


def _group(client, name):
    made = client.post("/api/groups", json={"name": name}).json()
    return made["token"], made["group"]["id"]


def test_switch_off_closes_the_pages(env, monkeypatch):
    monkeypatch.setattr(routes_partner_pages, "feature_on", lambda name: False)
    with TestClient(app) as client:
        p = client.post("/api/admin/partner-pages", headers=ADMIN, json={"kind": "sponsor", "name": "Phượng Hoàng"}).json()
        assert client.get(f"/api/partner/{p['token']}").status_code == 403


def test_distributor_page_shows_only_orders_that_ship(env):
    with TestClient(app) as client:
        a_tok, a_id = _group(client, "CLB NPP Một")
        b_tok, b_id = _group(client, "CLB NPP Hai")
        rnd = client.put(
            "/api/admin/group-buy/rounds",
            headers=ADMIN,
            json={"seller": "Minh Phát", "seller_legal": "Công ty TNHH Minh Phát", "seller_tax": "0101234567", "close_at": "2099-12-26 20:00",
                  "items": [{"brand": "Thành Công 3 sao", "price_per_tube": 230000, "box_tubes": 50}, {"brand": "Kumpoo K11", "price_per_tube": 255000, "box_tubes": 50}]},
        ).json()
        rid, (tc, kp) = rnd["id"], [i["id"] for i in rnd["items"]]
        client.post(f"/api/admin/group-buy/rounds/{rid}/open", headers=ADMIN)
        order = {"round_id": rid, "item_id": tc, "tubes": 50, "venue": "Sân Cầu Giấy", "deliver_on": "", "recipient": "Hoàng", "phone": "0912345123", "consent": True}
        assert client.post("/api/group-buy/orders", headers={"Authorization": f"Bearer {a_tok}"}, json=order).status_code == 201
        assert client.post("/api/group-buy/orders", headers={"Authorization": f"Bearer {b_tok}"}, json={**order, "item_id": kp, "tubes": 12, "recipient": "Lan", "phone": "0987222111"}).status_code == 201

        p = client.post("/api/admin/partner-pages", headers=ADMIN, json={"kind": "distributor", "name": "Minh Phát", "link_id": rid}).json()
        token = p["token"]
        # nobody logged in: only the name, nothing about orders
        page = client.get(f"/api/partner/{token}").json()
        assert page == {"owner": False, "kind": "distributor", "name": "Minh Phát", "logged_in": False, "asked": False, "taken": False}
        owner = _account("Minh Phát")
        env["account"] = owner
        assert client.post(f"/api/partner/{token}/claim").status_code == 403  # needs the app header
        assert client.post(f"/api/partner/{token}/claim", headers=APP).json()["asked"] is True
        assert client.get(f"/api/partner/{token}").json()["owner"] is False  # not yet confirmed
        listed = client.get("/api/admin/partner-pages", headers=ADMIN).json()
        assert listed["partners"][0]["pending_owner"]["name"] == "Minh Phát"
        assert "0912" not in str(listed)
        client.post(f"/api/admin/partner-pages/{p['id']}/owner_ok", headers=ADMIN)

        page = client.get(f"/api/partner/{token}").json()
        assert page["owner"] is True and page["round"]["status"] == "open"
        assert [(i["brand"], i["tubes"], i["full"]) for i in page["round"]["items"]] == [("Thành Công 3 sao", 50, True), ("Kumpoo K11", 12, False)]
        assert page["deliveries"] == []  # nothing ships before closing

        client.post(f"/api/admin/group-buy/rounds/{rid}/close", headers=ADMIN)
        page = client.get(f"/api/partner/{token}").json()
        assert [(d["recipient"], d["phone"], d["status"]) for d in page["deliveries"]] == [("Hoàng", "0912345123", "todo")]
        assert "0987222111" not in str(page)  # the box that did not fill never reaches the distributor
        csv_text = client.get(f"/api/partner/{token}/deliveries.csv").text
        assert "Hoàng" in csv_text and "0912345123" in csv_text and "Lan" not in csv_text
        oid = page["deliveries"][0]["id"]
        assert client.post(f"/api/partner/{token}/orders/{oid}/delivered").status_code == 403  # app header
        done = client.post(f"/api/partner/{token}/orders/{oid}/delivered", headers=APP).json()
        assert done["deliveries"][0]["status"] == "done"
        assert client.post(f"/api/partner/{token}/orders/{oid}/delivered", headers=APP).status_code == 409

        # someone else's login, or a new link, opens nothing
        env["account"] = _account("Người lạ")
        assert client.get(f"/api/partner/{token}/deliveries.csv").status_code == 403
        env["account"] = owner
        new = client.post(f"/api/admin/partners/{p['id']}/rotate", headers=ADMIN).json()
        assert new["param"] == "doitac" and new["token"] != token
        assert client.get(f"/api/partner/{token}").status_code == 404
        assert client.get(f"/api/partner/{new['token']}").json()["owner"] is True


def test_sponsor_page_counts_only_and_takes_codes(env, monkeypatch):
    monkeypatch.setattr(routes_challenge, "feature_on", lambda name: True)
    with TestClient(app) as client:
        from monetization import today_vn

        month = today_vn().strftime("%Y-%m")
        body = {"month": month, "goal": 8, "sponsor": "Phượng Hoàng", "prize": "Mã giảm 100.000đ", "contract_on": today_vn().isoformat(),
                "notice_no": "123/TB-SCT", "terms_url": "https://example.com/the-le"}
        ch = client.put("/api/admin/challenges", headers=ADMIN, json=body).json()
        client.post(f"/api/admin/challenges/{ch['id']}/codes", headers=ADMIN, json={"codes": "PHG-0001\nPHG-0002"})
        assert client.post(f"/api/admin/challenges/{ch['id']}/status", headers=ADMIN, json={"status": "open"}).status_code == 200
        p = client.post("/api/admin/partner-pages", headers=ADMIN, json={"kind": "sponsor", "name": "Phượng Hoàng", "link_id": ch["id"]}).json()
        owner = _account("Phượng Hoàng")
        env["account"] = owner
        client.post(f"/api/partner/{p['token']}/claim", headers=APP)
        client.post(f"/api/admin/partner-pages/{p['id']}/owner_ok", headers=ADMIN)

        # a player who got a code says it did not work
        player = _account("Minh")
        with db_cursor() as cur:
            cur.execute("INSERT INTO challenge_entries (challenge_id, account_id, status, joined_at) VALUES (?, ?, 'given', ?)", (ch["id"], player, f"{month}-02 20:00:00"))
            eid = cur.lastrowid
            cur.execute("UPDATE challenge_codes SET entry_id = ?, given_at = ? WHERE code = 'PHG-0001' AND challenge_id = ?", (eid, f"{month}-09 20:00:00", ch["id"]))
        env["account"] = player
        assert client.post(f"/api/challenge/{ch['id']}/code-report").status_code == 403  # app header
        assert client.post(f"/api/challenge/{ch['id']}/code-report", headers=APP).json() == {"reported": True}
        env["account"] = _account("Chưa có mã")
        assert client.post(f"/api/challenge/{ch['id']}/code-report", headers=APP).status_code == 404

        env["account"] = owner
        page = client.get(f"/api/partner/{p['token']}").json()
        c = page["challenge"]
        assert (c["joined"], c["given"], c["codes"], c["codes_left"], c["reports"]) == (1, 1, 2, 1, 1)
        assert "Minh" not in str(page) and "PHG" not in str(page)
        added = client.post(f"/api/partner/{p['token']}/codes", headers=APP, json={"codes": "PHG-0002\nPHG-0003\n=bad"}).json()
        assert added["added"] == 1 and added["challenge"]["codes"] == 3
        report = client.get(f"/api/partner/{p['token']}/report.csv").text
        assert "Ngày" in report and "Minh" not in report and "PHG" not in report


def test_overview_lists_partners_and_problems(env):
    with TestClient(app) as client:
        p = client.post("/api/admin/partner-pages", headers=ADMIN, json={"kind": "sponsor", "name": "Phượng Hoàng"}).json()
        env["account"] = _account("Ai đó")
        client.post(f"/api/partner/{p['token']}/claim", headers=APP)
        ov = client.get("/api/admin/partners/overview", headers=ADMIN).json()
        assert any(r["name"] == "Phượng Hoàng" and r["tag"] == "Chờ xác nhận" for r in ov["review"])
        assert [r["kind"] for r in ov["running"]] == ["court", "shop", "distributor", "sponsor"]
        assert any(x["name"] == "Phượng Hoàng" for x in ov["partners"])
        assert "token" not in str(ov)
        assert client.get("/api/admin/partners/overview").status_code in (401, 403)
