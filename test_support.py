"""Hỏi Bông (api/routes_support.py, support.py): who sees a message, how long it stays, and that
Bông's ready answers point at things the app really has."""

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="smashpay-support-"))

import pytest
from fastapi.testclient import TestClient

import support
from api import routes_support
from api.deps import reset_limiters
from api.shuttle_alerts import now_vn
from database import db_cursor
from main import app
from test_stories import _jpeg

ROOT = Path(__file__).resolve().parent
KEY = "support-admin-key-123"
ADMIN = {"X-Admin-Key": KEY}


def _h(phone, token=""):
    head = {"X-Device-Key": f"device-key-{phone}-0123456789", "X-SmashPay-App": "1"}
    if token:
        head["Authorization"] = f"Bearer {token}"
    return head


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SMASHPAY_ADMIN_KEY", KEY)
    monkeypatch.setattr(routes_support, "feature_on", lambda name: name == "support_chat")
    reset_limiters()
    routes_support._send_limiter.clear()
    routes_support._say_limiter.clear()
    with TestClient(app) as c:
        with db_cursor() as cur:
            cur.execute("DELETE FROM support_tickets")
            cur.execute("DELETE FROM support_answers")
        yield c


def _send(c, phone, text="Bấm Chốt thì quay hoài", kind="bug", token="", **extra):
    return c.post("/api/support/tickets", headers=_h(phone, token), json={"kind": kind, "text": text, **extra})


def _group(c, name="Cầu lông sáng"):
    made = c.post("/api/groups", json={"name": name}).json()
    token = made["token"]
    lan = c.post("/api/members", headers={"Authorization": f"Bearer {token}"}, json={"name": "Lan"}).json()
    return token, made["group"], lan


def test_a_bug_goes_to_the_owner_and_the_answer_comes_back_to_that_phone_only(client):
    token, made, lan = _group(client)
    sent = _send(client, "lan", token=token, member_id=lan["id"], info="iPhone · Safari · bản 5.70", photo=base64.b64encode(_jpeg()).decode())
    assert sent.status_code == 201, sent.text
    tid = sent.json()["id"]
    box = client.get("/api/admin/support", headers=ADMIN).json()
    item = next(i for i in box["items"] if i["id"] == tid)
    assert (item["name"], item["group_name"], item["kind"], item["photo"]) == ("Lan", "Cầu lông sáng", "bug", True)
    assert item["info"] == "iPhone · Safari · bản 5.70" and box["waiting"] == 1
    pic = client.get(f"/api/admin/support/{tid}/photo", headers=ADMIN)
    assert pic.status_code == 200 and pic.headers["content-type"] == "image/jpeg" and "no-store" in pic.headers["cache-control"]

    done = client.post(f"/api/admin/support/{tid}/reply", headers=ADMIN, json={"text": "Đã sửa, bạn mở lại app nhé.", "fixed": True}).json()
    assert done["waiting"] == 0
    mine = client.get("/api/support/mine", headers=_h("lan")).json()["tickets"][0]
    assert (mine["status"], mine["fixed"], mine["unread"]) == ("answered", True, True)
    assert [m["who"] for m in mine["messages"]] == ["player", "team"]
    # another phone sees nothing and can touch nothing
    assert client.get("/api/support/mine", headers=_h("minh")).json()["tickets"] == []
    for call in (
        client.post(f"/api/support/tickets/{tid}/messages", headers=_h("minh"), json={"text": "chen vào"}),
        client.post(f"/api/support/tickets/{tid}/result", headers=_h("minh"), json={"ok": True}),
        client.delete(f"/api/support/tickets/{tid}", headers=_h("minh")),
    ):
        assert call.status_code == 404
    client.post(f"/api/support/tickets/{tid}/read", headers=_h("minh"))
    assert client.get("/api/support/mine", headers=_h("lan")).json()["tickets"][0]["unread"] is True

    assert client.post(f"/api/support/tickets/{tid}/read", headers=_h("lan")).json()["tickets"][0]["unread"] is False
    still = client.post(f"/api/support/tickets/{tid}/result", headers=_h("lan"), json={"ok": False}).json()["tickets"][0]
    assert still["status"] == "open" and still["fixed"] is False and still["messages"][-1]["text"] == "Vẫn còn lỗi."
    client.post(f"/api/admin/support/{tid}/reply", headers=ADMIN, json={"text": "Giờ thì xong hẳn.", "fixed": True})
    end = client.post(f"/api/support/tickets/{tid}/result", headers=_h("lan"), json={"ok": True}).json()["tickets"][0]
    assert end["status"] == "done"


def test_the_owner_page_needs_the_key_and_the_phone_side_the_app(client):
    tid = _send(client, "lan").json()["id"]
    assert client.get("/api/admin/support").status_code in (401, 403)
    assert client.get(f"/api/admin/support/{tid}/photo").status_code in (401, 403)
    assert client.post(f"/api/admin/support/{tid}/reply", json={"text": "x"}).status_code in (401, 403)
    assert client.post("/api/admin/support/answers", json={"question": "Câu hỏi", "answer": "Trả lời"}).status_code in (401, 403)
    plain = {k: v for k, v in _h("lan").items() if k != "X-SmashPay-App"}
    assert client.post("/api/support/tickets", headers=plain, json={"kind": "bug", "text": "abcdef"}).status_code == 403
    for bad in ("", "ngan", "x" * 129):  # never fall back to one shared mailbox
        assert client.get("/api/support/mine", headers={"X-Device-Key": bad}).status_code == 400


def test_someone_outside_a_group_reports_a_scam_link(client):
    token, made, lan = _group(client, "Nhóm Lạ")
    auth = {"Authorization": f"Bearer {token}"}
    s = client.post("/api/sessions", headers=auth, json={"title": "Tối", "played_at": now_vn().date().isoformat(), "participant_ids": [lan["id"]]}).json()
    link = client.post(f"/api/sessions/{s['session']['id']}/pay-link", headers=auth).json()
    pay = re.search(r"[A-Za-z0-9_-]{8,}$", link.get("token") or link["url"]).group(0)
    _send(client, "bug-first", "Nút bấm không ăn")
    got = _send(client, "stranger", f"Có người gửi link này đòi tiền https://x.vn/?tra={pay}", "scam", member_id=lan["id"])
    assert got.status_code == 201
    first = client.get("/api/admin/support", headers=ADMIN).json()["items"][0]
    assert first["kind"] == "scam" and first["about"] == {"id": made["id"], "name": "Nhóm Lạ"}
    assert first["name"] == "" and first["group_id"] is None  # a member id without that group's token says nothing


def test_limits_double_taps_and_bad_pictures(client):
    a = _send(client, "lan").json()
    assert _send(client, "lan").json()["id"] == a["id"]  # the same words again: one message
    for bad in ("không phải ảnh", base64.b64encode(b"<svg></svg>" * 20).decode()):
        assert _send(client, "lan", "Ảnh hỏng", photo=bad).status_code == 400
    assert _send(client, "lan", "ab").status_code == 400
    assert _send(client, "lan", "Loại lạ", kind="spam").status_code == 400
    assert list(routes_support.PHOTOS.glob("*.jpg")) == []
    for i in range(4):
        assert _send(client, "lan", f"Lỗi số {i}").status_code == 201
    assert _send(client, "lan", "Lỗi thứ sáu").status_code == 409
    routes_support._send_limiter.clear()
    codes = [_send(client, f"may{i}", "Tin khác nhau").status_code for i in range(12)]
    assert codes.count(429) == 2


def test_messages_leave_by_themselves_and_when_the_person_says_so(client):
    photo = base64.b64encode(_jpeg()).decode()
    old, wait, mine = (_send(client, p, f"Tin của {p}", photo=photo).json()["id"] for p in ("cu", "cho", "minh"))
    assert len(list(routes_support.PHOTOS.glob("*.jpg"))) == 3
    client.post(f"/api/admin/support/{old}/reply", headers=ADMIN, json={"text": "Xong rồi nhé."})
    now = now_vn()
    with db_cursor() as cur:
        routes_support.sweep(cur, now + timedelta(days=support.AUTO_CLOSE_DAYS + 1))
        cur.execute("SELECT status FROM support_tickets WHERE id = ?", (old,))
        assert cur.fetchone()["status"] == "done"
        routes_support.sweep(cur, now + timedelta(days=support.AUTO_CLOSE_DAYS + support.KEEP_DAYS - 1))
        cur.execute("SELECT COUNT(*) AS n FROM support_tickets")
        assert cur.fetchone()["n"] == 3
        routes_support.sweep(cur, now + timedelta(days=support.AUTO_CLOSE_DAYS + support.KEEP_DAYS + 2))
        cur.execute("SELECT id FROM support_tickets ORDER BY id")
        assert [r["id"] for r in cur.fetchall()] == [wait, mine]  # still waiting for an answer: kept
        cur.execute("SELECT COUNT(*) AS n FROM support_messages WHERE ticket_id = ?", (old,))
        assert cur.fetchone()["n"] == 0
    assert client.delete(f"/api/support/tickets/{mine}", headers=_h("minh")).json()["tickets"] == []
    assert len(list(routes_support.PHOTOS.glob("*.jpg"))) == 1


def test_a_group_backup_and_a_deleted_group_do_not_touch_messages(client):
    token, made, lan = _group(client, "Nhóm Sao Lưu")
    auth = {"Authorization": f"Bearer {token}"}
    tid = _send(client, "lan", "Chuyện riêng của mình", "complaint", token=token, member_id=lan["id"]).json()["id"]
    backup = client.get("/api/group/backup", headers=auth)
    assert backup.status_code == 200 and "Chuyện riêng của mình".encode() not in backup.content
    assert client.request("DELETE", "/api/group", headers=auth, json={"confirm_name": "Nhóm Sao Lưu"}).status_code == 200
    item = next(i for i in client.get("/api/admin/support", headers=ADMIN).json()["items"] if i["id"] == tid)
    assert item["group_id"] == made["id"] and item["group_name"] == ""


def test_the_owner_writes_an_answer_for_what_many_asked(client):
    for i, text in enumerate(("Rời nhóm rồi vào lại được không?", "rời nhóm xong vào lại nhóm được ko", "Rời nhóm rồi có vào lại được không ạ")):
        assert _send(client, f"hoi{i}", text, "ask").status_code == 201
    misses = client.get("/api/admin/support", headers=ADMIN).json()["misses"]
    assert misses[0]["n"] == 3
    saved = client.post("/api/admin/support/answers", headers=ADMIN, json={"question": misses[0]["text"], "answer": "Được, xin lại link mời."}).json()
    assert saved["misses"] == [] and len(saved["answers"]) == 1
    seen = client.get("/api/support", headers=_h("moi")).json()["answers"]
    assert seen[0]["q"] == misses[0]["text"] and seen[0]["a"] == "Được, xin lại link mời."
    own = saved["answers"][0]["id"]
    client.post("/api/admin/support/answers", headers=ADMIN, json={"id": own, "question": "Vào lại nhóm được không?", "answer": "Được."})
    assert client.delete(f"/api/admin/support/answers/{own}", headers=ADMIN).json()["answers"] == []


def test_switched_off_nobody_sends_but_answers_still_arrive(client, monkeypatch):
    tid = _send(client, "lan").json()["id"]
    monkeypatch.setattr(routes_support, "feature_on", lambda name: False)
    assert _send(client, "lan", "Thêm một lỗi").status_code == 403
    client.post(f"/api/admin/support/{tid}/reply", headers=ADMIN, json={"text": "Mình xem rồi."})
    home = client.get("/api/support", headers=_h("lan")).json()
    assert home["enabled"] is False and home["tickets"][0]["unread"] is True


class ReadyAnswersTest(unittest.TestCase):
    """An answer that names a button the app no longer has is worse than no answer."""

    def setUp(self):
        self.app = "\n".join((ROOT / "static" / f).read_text(encoding="utf-8") for f in ("app.js", "index.html", "advisor.js"))

    def test_shape(self):
        ids = [a["id"] for a in support.ANSWERS]
        self.assertEqual(len(ids), len(set(ids)))
        topics = {t["key"] for t in support.TOPICS}
        for a in support.ANSWERS:
            self.assertIn(a["topic"], topics)
            self.assertTrue(a["also"], a["id"])
            self.assertLess(len(a["a"]), 420, a["id"])
            self.assertEqual(a["a"].count("**") % 2, 0, a["id"])

    def test_every_button_it_names_is_in_the_app(self):
        composed = {  # parts joined by → or words the app fills in
            "Nhắc … chưa trả", "Nợ cũ chưa trả", "Rời nhóm:", "Xoá hẳn nhóm:", "người nhận tiền", "không giữ tiền",
        }
        for a in support.ANSWERS:
            for bold in re.findall(r"\*\*(.+?)\*\*", a["a"]):
                if bold in composed:
                    continue
                for part in bold.split(" → "):
                    self.assertIn(part, self.app, f"{a['id']}: {part}")

    def test_every_go_button_has_somewhere_to_go(self):
        chat = (ROOT / "static" / "support.js").read_text(encoding="utf-8")
        for a in support.ANSWERS:
            if a.get("go"):
                self.assertRegex(chat, rf"\b{a['go'][0]}: ", a["id"])

    def test_matching_rules_pass_under_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        data = json.dumps({"answers": support.ANSWERS}, ensure_ascii=False)
        done = subprocess.run([node, str(ROOT / "test_support.js")], input=data, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
