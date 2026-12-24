"""Money safety (15/12/2026): what must hold so nobody can point other people's money at
themselves, lose track of money already paid, or read another group's books.

- A group's backup holds that group only, and nothing that lets the holder act as someone else.
- Only a host adds or changes the account a transfer is addressed to; the change is logged.
- A deposit / entry fee is set by a host; once someone has paid, the receiver cannot be
  swapped, the deposit cannot be switched off and the sheet / tournament cannot be deleted.
- Two tube orders at the same moment cannot both go through.
"""

import os
import sqlite3
import tempfile
from datetime import timedelta

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="smashpay-safety-"))

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import db_cursor, init_db
from main import app
from monetization import today_vn


@pytest.fixture(autouse=True)
def _open_tour_fees_on(monkeypatch):
    # D17: paid open tournaments sit behind features.open_tour_fees (off by default).
    import api.routes_open_tours as routes_open_tours
    import monetization

    real = monetization.feature_on
    monkeypatch.setattr(routes_open_tours, "feature_on", lambda name: True if name == "open_tour_fees" else real(name))

DAY = (today_vn() + timedelta(days=9)).isoformat()
BANK = {"bank_id": "VCB", "account_no": "0123456789", "account_name": "NGUYEN HOANG"}


@pytest.fixture(autouse=True)
def _fresh_state():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _group(client, name):
    made = client.post("/api/groups", json={"name": name}).json()
    return made["token"], made["group"]


def _member_token(client, owner_token, invite_code, display_name):
    sent = client.post("/api/groups/requests", json={"code": invite_code, "display_name": display_name}).json()
    pending = client.get("/api/group/requests", headers=_auth(owner_token)).json()
    req = next(r for r in pending if r["display_name"] == display_name)
    assert client.post(f"/api/group/requests/{req['id']}/approve", headers=_auth(owner_token)).status_code == 200
    return client.get("/api/groups/requests/status", params={"claim": sent["claim_code"]}).json()["token"]


def _make_pro(client, token):
    group_id = client.get("/api/group", headers=_auth(token)).json()["id"]
    with db_cursor() as cur:
        cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", ((today_vn() + timedelta(days=10)).isoformat(), group_id))


def _log_lines(client, token):
    return [line for entry in client.get("/api/money-log", headers=_auth(token)).json()["entries"] for line in entry["lines"]]


# ---------------------------------------------------------------- backup


def test_backup_holds_this_group_only_and_no_keys():
    with TestClient(app) as client:
        token_a, a = _group(client, "CLB Sao Lưu Alpha")
        token_b, b = _group(client, "CLB Bí Mật Bravo")
        mine = client.post("/api/members", headers=_auth(token_a), json={"name": "Alpha Thành Viên", **BANK}).json()
        client.post("/api/members", headers=_auth(token_b), json={"name": "Bravo Thành Viên Kín", **BANK, "account_no": "9988776655"})
        session = client.post(
            "/api/sessions", headers=_auth(token_a), json={"title": "Buổi Alpha", "played_at": today_vn().isoformat(), "participant_ids": [mine["id"]]}
        )
        assert session.status_code in (200, 201), session.text
        client.post("/api/sessions", headers=_auth(token_b), json={"title": "Buổi Bravo Kín", "played_at": today_vn().isoformat(), "participant_ids": []})
        member_a = _member_token(client, token_a, a["invite_code"], "Máy thành viên Alpha")
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO bank_hooks (group_id, member_id, hook_token, api_key, created_at) VALUES (?, ?, ?, ?, ?)",
                (a["id"], mine["id"], "hook-token-alpha-0001", "sepay-api-key-alpha-0001", "2026-12-15 20:00:00"),
            )
            cur.execute(
                "INSERT INTO app_settings (key, value) VALUES ('safety_test_setting', 'site-owner-setting-value') "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
            )

        res = client.get("/api/group/backup", headers=_auth(token_a))
        assert res.status_code == 200
        payload = res.content
        assert payload.startswith(b"SQLite format 3")

        # Nothing of the other group, not even in a free page of the file.
        for secret in ("CLB Bí Mật Bravo", "Bravo Thành Viên Kín", "Buổi Bravo Kín", "9988776655", token_b, b["owner_code"], b["invite_code"]):
            assert secret.encode("utf-8") not in payload, secret
        # Nothing that lets the holder act as a device of this group either, and nothing of the site's.
        for secret in (token_a, member_a, "hook-token-alpha-0001", "sepay-api-key-alpha-0001", "site-owner-setting-value"):
            assert secret.encode() not in payload, secret

        path = os.path.join(tempfile.mkdtemp(prefix="smashpay-backup-"), "copy.db")
        with open(path, "wb") as handle:
            handle.write(payload)
        con = sqlite3.connect(path)
        try:
            assert [r[0] for r in con.execute("SELECT name FROM groups")] == ["CLB Sao Lưu Alpha"]
            assert [r[0] for r in con.execute("SELECT name FROM members")] == ["Alpha Thành Viên"]
            assert [r[0] for r in con.execute("SELECT title FROM sessions")] == ["Buổi Alpha"]
            assert con.execute("SELECT account_no FROM members").fetchone()[0] == "0123456789"  # their own data stays
            for table in ("access_tokens", "app_settings", "admin_sessions", "account_sessions", "push_subscriptions"):
                assert con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
            assert con.execute("SELECT COUNT(*) FROM bank_hooks").fetchone()[0] == 1  # the connection is on record, its keys are not
            assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert con.execute("PRAGMA freelist_count").fetchone()[0] == 0
        finally:
            con.close()

        # The live database is untouched.
        assert client.get("/api/members", headers=_auth(token_b)).json()[0]["name"] == "Bravo Thành Viên Kín"
        assert client.get("/api/group", headers=_auth(token_a)).status_code == 200

        # pytest shares one database across test files, so by now it holds every other
        # test's groups too: none of their owner codes or sign-in tokens is in this file.
        with db_cursor() as cur:
            cur.execute("SELECT owner_code FROM groups WHERE id != ?", (a["id"],))
            foreign = [row["owner_code"] for row in cur.fetchall()]
            cur.execute("SELECT token FROM access_tokens")
            foreign += [row["token"] for row in cur.fetchall()]
        assert len(foreign) >= 3
        leaked = [secret for secret in foreign if secret and secret.encode() in payload]
        assert not leaked, f"{len(leaked)} secrets of other groups / devices are in the backup"


def test_backup_is_for_hosts():
    with TestClient(app) as client:
        token, made = _group(client, "CLB Chỉ Host Tải")
        member = _member_token(client, token, made["invite_code"], "Máy thành viên")
        assert client.get("/api/group/backup", headers=_auth(member)).status_code == 403


# ---------------------------------------------------------------- bank account


def test_only_a_host_changes_the_receiving_account_and_it_is_logged():
    with TestClient(app) as client:
        token, made = _group(client, "CLB Tài Khoản")
        member = _member_token(client, token, made["invite_code"], "Máy của Chi")
        hoang = client.post("/api/members", headers=_auth(token), json={"name": "Hoàng", **BANK}).json()
        assert hoang["bank_changed_at"] and hoang["bank_changed_by"]

        # A member device cannot point Hoàng's QR at another account...
        swap = client.put(
            f"/api/members/{hoang['id']}",
            headers=_auth(member),
            json={"name": "Hoàng", "bank_id": "CAKE", "account_no": "0900000000", "account_name": "KE GIAN"},
        )
        assert swap.status_code == 403
        assert "host" in swap.json()["detail"]
        # ...nor blank it, nor keep the number and change the bank.
        assert client.put(f"/api/members/{hoang['id']}", headers=_auth(member), json={"name": "Hoàng"}).status_code == 403
        assert client.put(f"/api/members/{hoang['id']}", headers=_auth(member), json={"name": "Hoàng", **BANK, "bank_id": "TCB"}).status_code == 403
        assert client.get("/api/members", headers=_auth(token)).json()[0]["account_no"] == "0123456789"

        # Nor rename the one who receives money: people check that name against their bank app.
        assert client.put(f"/api/members/{hoang['id']}", headers=_auth(member), json={"name": "Hoàng Anh", **BANK}).status_code == 403
        renamed = client.put(f"/api/members/{hoang['id']}", headers=_auth(token), json={"name": "Hoàng Anh", **BANK})
        assert renamed.status_code == 200 and renamed.json()["name"] == "Hoàng Anh"

        # The app re-types the holder's name without accents on every save: not a change.
        with db_cursor() as cur:
            cur.execute("UPDATE members SET account_name = 'Nguyễn Hoàng', account_no = '0123 456 789' WHERE id = ?", (hoang["id"],))
        same = client.put(f"/api/members/{hoang['id']}", headers=_auth(member), json={"name": "Hoàng Anh", **BANK})
        assert same.status_code == 200, same.text

        # A member device adds a person, but not a person with an account.
        assert client.post("/api/members", headers=_auth(member), json={"name": "Khách mới"}).status_code == 201
        assert client.post("/api/members", headers=_auth(member), json={"name": "Khách có STK", **BANK}).status_code == 403
        # A bank name without a number is not an account.
        assert client.post("/api/members", headers=_auth(member), json={"name": "Chưa có số", "bank_id": "VCB"}).status_code == 201

        # The host changes it; the log shows the last 4 digits only.
        changed = client.put(
            f"/api/members/{hoang['id']}",
            headers=_auth(token),
            json={"name": "Hoàng Anh", "bank_id": "CAKE", "account_no": "0366000111", "account_name": "NGUYEN HOANG"},
        )
        assert changed.status_code == 200
        lines = _log_lines(client, token)
        assert any("Thêm tài khoản nhận tiền cho Hoàng: VCB ••••6789" in line for line in lines)
        assert any("Đổi tài khoản nhận tiền của Hoàng Anh: VCB ••••6789 → CAKE ••••0111" in line for line in lines)
        assert not any("0366000111" in line or "0123456789" in line for line in lines)

        # Saving again without touching the account adds nothing to the log.
        before = len(_log_lines(client, token))
        client.put(f"/api/members/{hoang['id']}", headers=_auth(token), json={"name": "Hoàng Anh", "bank_id": "cake", "account_no": " 0366000111 ", "account_name": "nguyen hoang"})
        assert len(_log_lines(client, token)) == before


# ---------------------------------------------------------------- deposits


def _sheet_with_deposit(client):
    token, made = _group(client, "CLB Cọc An Toàn")
    _make_pro(client, token)
    hoang = client.post("/api/members", headers=_auth(token), json={"name": "Hoàng", **BANK}).json()["id"]
    lan = client.post("/api/members", headers=_auth(token), json={"name": "Lan", **BANK, "account_no": "5550001111"}).json()["id"]
    body = {"title": "Cầu tối thứ 6", "date": DAY, "time": "19:00", "venue": "Sân Quận 10", "slots": 4, "deposit": 50000, "deposit_member_id": hoang}
    sheet = client.post("/api/signups", headers=_auth(token), json=body)
    assert sheet.status_code == 201, sheet.text
    return token, made, hoang, lan, sheet.json(), body


def test_a_deposit_is_the_hosts_to_set():
    with TestClient(app) as client:
        token, made, hoang, lan, sheet, body = _sheet_with_deposit(client)
        member = _member_token(client, token, made["invite_code"], "Máy thành viên")
        # A member device opens an ordinary sheet, but not one that collects money.
        assert client.post("/api/signups", headers=_auth(member), json={**body, "deposit": 0, "deposit_member_id": None}).status_code == 201
        assert client.post("/api/signups", headers=_auth(member), json=body).status_code == 403
        # Nor can it move the deposit to another account or change the amount.
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(member), json={"deposit_member_id": lan}).status_code == 403
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(member), json={"deposit": 500000}).status_code == 403
        # Nor run it at all (21/12/2026): the sheet is the leader's.
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(member), json={"status": "closed"}).status_code == 403
        # Sending the deposit back unchanged is not a change.
        same = {"status": "open", "deposit": 50000, "deposit_member_id": hoang}
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json=same).status_code == 200


def test_paid_deposits_cannot_be_lost_or_moved():
    with TestClient(app) as client:
        token, made, hoang, lan, sheet, body = _sheet_with_deposit(client)
        joined = client.post(f"/api/public/signups/{sheet['token']}/entries", json={"name": "Khách Minh", "device_key": "phone-minh-0001"})
        assert joined.status_code in (200, 201), joined.text
        view = client.get("/api/signups", headers=_auth(token)).json()[0]
        entry_id = next(e["id"] for e in view["going"] if e["name"] == "Khách Minh")
        assert client.post(f"/api/signups/{sheet['id']}/entries/{entry_id}/paid", headers=_auth(token), json={"paid": True}).status_code == 200
        assert any("Đánh dấu đã cọc: Khách Minh 50.000đ" in line for line in _log_lines(client, token))

        # Minh's 50k is in Hoàng's account: the sheet cannot vanish, the receiver cannot be
        # swapped for Lan, and the deposit cannot be switched off.
        gone = client.delete(f"/api/signups/{sheet['id']}", headers=_auth(token))
        assert gone.status_code == 409 and "1 người đã cọc" in gone.json()["detail"]
        assert client.get(f"/api/public/signups/{sheet['token']}").status_code == 200
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"deposit_member_id": lan}).status_code == 409
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"deposit": 0}).status_code == 409
        # The amount for the people who have not paid yet may still change.
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"deposit": 60000}).status_code == 200

        # After the refund the host unticks it, and then the sheet can go.
        assert client.post(f"/api/signups/{sheet['id']}/entries/{entry_id}/paid", headers=_auth(token), json={"paid": False}).status_code == 200
        assert any("Bỏ đánh dấu đã cọc: Khách Minh" in line for line in _log_lines(client, token))
        assert client.patch(f"/api/signups/{sheet['id']}", headers=_auth(token), json={"deposit_member_id": lan}).status_code == 200
        assert client.delete(f"/api/signups/{sheet['id']}", headers=_auth(token)).status_code == 200


# ---------------------------------------------------------------- fund holder


def test_only_a_host_picks_who_holds_the_fund():
    with TestClient(app) as client:
        token, made = _group(client, "CLB Thủ Quỹ")
        member = _member_token(client, token, made["invite_code"], "Máy của Chi")
        hoang = client.post("/api/members", headers=_auth(token), json={"name": "Hoàng", **BANK}).json()["id"]
        chi = client.post("/api/members", headers=_auth(token), json={"name": "Chi", **BANK, "account_no": "5550001111"}).json()["id"]
        first = client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": hoang, "monthly_amount": 200000})
        assert first.status_code == 200, first.text
        # Chi's phone cannot make Chi the one everybody pays the fund to...
        grab = client.put("/api/fund/settings", headers=_auth(member), json={"holder_member_id": chi, "monthly_amount": 200000})
        assert grab.status_code == 403 and "thủ quỹ" in grab.json()["detail"]
        assert client.get("/api/fund", headers=_auth(token)).json()["holder"]["member_id"] == hoang
        # 18/12/2026: a plain member phone does not write the fund at all (not even the amount).
        assert client.put("/api/fund/settings", headers=_auth(member), json={"holder_member_id": hoang, "monthly_amount": 300000}).status_code == 403
        assert client.put("/api/fund/settings", headers=_auth(token), json={"holder_member_id": chi, "monthly_amount": 300000}).status_code == 200
        lines = _log_lines(client, token)
        assert any("Đổi thủ quỹ: chưa có → Hoàng" in line for line in lines)
        assert any("Đổi thủ quỹ: Hoàng → Chi" in line for line in lines)


# ---------------------------------------------------------------- tournament fees


def test_tournament_fees_are_the_hosts_and_stay_with_their_receiver():
    with TestClient(app) as client:
        token, made = _group(client, "CLB Giải An Toàn")
        member = _member_token(client, token, made["invite_code"], "Máy thành viên")
        tu = client.post("/api/members", headers=_auth(token), json={"name": "Tú", **BANK}).json()["id"]
        lan = client.post("/api/members", headers=_auth(token), json={"name": "Lan", **BANK, "account_no": "5550001111"}).json()["id"]
        body = {
            "title": "Giải Mùa Đông",
            "date": DAY,
            "time": "07:30",
            "venue": "Nhà thi đấu",
            "receiver_member_id": tu,
            "events": [{"name": "Đơn nam", "kind": "singles", "fee": 100000}],
        }
        assert client.post("/api/open-tours", headers=_auth(member), json=body).status_code == 403
        made_tour = client.post("/api/open-tours", headers=_auth(token), json=body)
        assert made_tour.status_code == 201, made_tour.text
        tour = made_tour.json()
        event = tour["events"][0]
        edit = {**body, "events": [{"id": event["id"], "name": "Đơn nam", "kind": "singles", "fee": 100000}]}

        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(member), json={**edit, "receiver_member_id": lan}).status_code == 403
        entry = client.post(
            f"/api/public/open-tours/{tour['token']}/entries", json={"event_id": event["id"], "player1": "VĐV Nam", "player2": "", "device_key": "phone-nam-00001"}
        )
        assert entry.status_code in (200, 201), entry.text
        full = client.get(f"/api/open-tours/{tour['id']}", headers=_auth(token)).json()
        entry_id = full["events"][0]["entries"][0]["id"]
        assert client.post(f"/api/open-tours/{tour['id']}/entries/{entry_id}/paid", headers=_auth(token), json={"paid": True}).status_code == 200
        assert any("Đánh dấu đã đóng lệ phí: VĐV Nam · giải “Giải Mùa Đông”" in line for line in _log_lines(client, token))

        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={**edit, "receiver_member_id": lan}).status_code == 409
        assert client.put(f"/api/open-tours/{tour['id']}", headers=_auth(token), json=edit).status_code == 200  # other edits still work
        assert client.delete(f"/api/open-tours/{tour['id']}", headers=_auth(token)).status_code == 409
        assert client.get(f"/api/public/open-tours/{tour['token']}").status_code == 200
        # A finished tournament can be cleared away.
        assert client.patch(f"/api/open-tours/{tour['id']}", headers=_auth(token), json={"status": "finished"}).status_code == 200
        assert client.delete(f"/api/open-tours/{tour['id']}", headers=_auth(token)).status_code == 200


# ---------------------------------------------------------------- tube orders


def test_one_waiting_tube_order_per_group_even_at_the_same_moment():
    with TestClient(app) as client:
        token, _ = _group(client, "CLB Đổi Cầu")
        group_id = client.get("/api/group", headers=_auth(token)).json()["id"]
    insert = "INSERT INTO shuttle_redemptions (group_id, tube, cost, recipient, phone, address, note, created_at) VALUES (?, '6', 6, 'A', '0', 'x', '', '2026-12-15 20:00:00')"
    with db_cursor() as cur:
        cur.execute(insert, (group_id,))
    with pytest.raises(sqlite3.IntegrityError):
        with db_cursor() as cur:
            cur.execute(insert, (group_id,))
    with db_cursor() as cur:  # once the first is delivered, the next order is fine
        cur.execute("UPDATE shuttle_redemptions SET status = 'delivered' WHERE group_id = ?", (group_id,))
        cur.execute(insert, (group_id,))
