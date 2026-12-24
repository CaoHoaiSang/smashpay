"""Dữ liệu của bạn (mẫu DL1–DL7, 22/12/2026).

Every phone (header X-Device-Key, writes also X-SmashPay-App: 1):
- `POST /api/my-data/consent`, `POST /api/my-data/withdraw`: the consent book (api/consents.py).
- `GET /api/my-data?member_id=`: what DL4 / DL5 show, plus what waits for a host of this group.
- `GET /api/my-data/export.csv?member_id=`: a copy of what the group keeps about that name.
- `POST /api/my-data/name` · `/bank/remove` · `/leave`: correct the name, delete the account
  number, take the name out of the group. The person proves it is their name by a login the
  Trưởng nhóm approved (name_claims); the Trưởng nhóm's phone may too. Any other phone only
  picked a name, which proves nothing, so the same tap asks the Trưởng nhóm (`member_wishes`).
- `POST /api/my-data/requests`, `…/{id}/read`: anything else, answered by a person.
Hosts: `POST /api/group/wishes/{id} {ok}`, `POST /api/group/reported-stories/{id} {keep}`.
Site owner: `/api/admin/data-requests…`, `/api/admin/consents.csv`.
"""

import csv
import io
import json
import re
import secrets
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import data_rights as dr
from api import consents, gear, name_claims, pay_marks
from api.deps import _client_ip, _optional_group_id, ensure_host, login_account_id, require_access, require_admin, require_admin_write
from api.ledger import _load_session_full
from api.money_log import actor_of, add_log, now_vn_text
from api.routes_fund import device_member
from api.shuttle_alerts import now_vn
from database import db_cursor
from monetization import record_monetization_event
from rate_limit import SlidingWindowLimiter

router = APIRouter()

# A whole group standing at the court shares one wifi, so the answers to DL1 get plenty of room.
_consent_limiter = SlidingWindowLimiter(limit=240, window_seconds=3600)
_ask_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
_export_limiter = SlidingWindowLimiter(limit=20, window_seconds=3600)
MAX_OPEN_REQUESTS = 5
MAX_SESSIONS = 400
TEXT_MAX = 1000


class ConsentIn(BaseModel):
    age: str = Field(..., pattern="^(adult|child)$")
    agree: bool
    guardian_ok: bool = False
    guardian: str = Field("", max_length=80)
    place: str = Field("", max_length=20)
    terms: str = Field("", max_length=12)  # the date of the terms the first screen showed (GD1)


class NameIn(BaseModel):
    member_id: int
    name: str = Field("", max_length=80)


class RequestIn(BaseModel):
    kind: str = Field(..., max_length=10)
    text: str = Field(..., max_length=TEXT_MAX)
    member_id: Optional[int] = None


class WishAnswerIn(BaseModel):
    ok: bool


class KeepIn(BaseModel):
    keep: bool


class ReplyIn(BaseModel):
    text: str = Field(..., max_length=TEXT_MAX)


def _from_app(request: Request) -> None:
    if request.headers.get("x-smashpay-app") != "1":
        raise HTTPException(status_code=403, detail="Chỉ làm được từ trong app.")


def _device(request: Request) -> str:
    device = consents.phone(request)
    if not device:
        raise HTTPException(status_code=400, detail="Máy này chưa sẵn sàng. Tải lại trang rồi thử lại nhé.")
    return device


def _limit(limiter: SlidingWindowLimiter, request: Request) -> None:
    if not limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Chậm lại chút nhé, thử lại sau ít phút.")


def _member(cur, group_id: int, member_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM members WHERE id = ? AND group_id = ?", (int(member_id), group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy tên này trong nhóm.")
    return dict(row)


# ---------- đồng ý ----------
@router.post("/api/my-data/consent")
def give_consent(payload: ConsentIn, request: Request):
    _from_app(request)
    device = _device(request)
    _limit(_consent_limiter, request)
    if not payload.agree:
        raise HTTPException(status_code=400, detail="Bấm vào ô đồng ý trước nhé.")
    guardian = dr.clean_name(payload.guardian)
    if payload.age == dr.CHILD and not (payload.guardian_ok and len(guardian) >= 2):
        raise HTTPException(status_code=400, detail="Nhờ ba, mẹ hoặc người giám hộ bấm đồng ý và ghi tên giúp nhé.")
    place = payload.place if payload.place in dr.PLACES else ""
    with db_cursor() as cur:
        consents.note(cur, device, "core", "give", place, payload.age, guardian if payload.age == dr.CHILD else "")
        if payload.terms:
            consents.note(cur, device, "terms", "give", place, version=dr.clean_name(payload.terms, 12))
        return consents.view(cur, device)


@router.post("/api/my-data/withdraw")
def withdraw_consent(request: Request):
    _from_app(request)
    device = _device(request)
    with db_cursor() as cur:
        row = consents.latest(cur, device)
        if row and row["action"] == "give":
            consents.note(cur, device, "core", "withdraw", "settings", row["age"])
        return consents.view(cur, device)


# ---------- những gì đang lưu ----------
def _requests_of(cur, device: str) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM data_requests WHERE device_hash = ? ORDER BY id DESC LIMIT 20", (device,))
    return [_request_view(r) for r in cur.fetchall()]


def _request_view(r: Any, admin: bool = False) -> Dict[str, Any]:
    today = now_vn().date()
    waiting = r["status"] != "done"
    until = r["due"] if r["status"] == "more" else r["first_due"]
    out = {
        "id": r["id"],
        "kind": r["kind"],
        "label": dr.REQUEST_KINDS.get(r["kind"], {}).get("label", ""),
        "text": r["body"],
        "at": r["created_at"][:10],
        "status": r["status"],
        "until": until if waiting else "",
        "days_left": dr.days_left(until, today) if waiting else None,
        "reply": r["reply"],
        "more_reason": r["more_reason"],
        "answered_at": r["answered_at"][:10],
        "unread": bool(r["unread"]),
    }
    if admin:
        out.update(name=r["name"], group_id=r["from_group"], due=r["due"], first_due=r["first_due"], can_extend=r["status"] == "open")
    return out


@router.get("/api/my-data")
def my_data(request: Request, member_id: int = 0, authorization: Optional[str] = Header(default=None)):
    device = _device(request)
    group_id = _optional_group_id(authorization)
    with db_cursor() as cur:
        out: Dict[str, Any] = {"consent": consents.view(cur, device), "requests": _requests_of(cur, device), "me": None, "wishes": [], "host": None}
        if not group_id:
            return out
        token = str(authorization or "").split(" ")[-1]
        cur.execute("SELECT role, is_leader FROM access_tokens WHERE token = ? AND status = 'active'", (token,))
        seat = cur.fetchone()
        if member_id:
            cur.execute("SELECT * FROM members WHERE id = ? AND group_id = ?", (member_id, group_id))
            m = cur.fetchone()
            if m:
                out["me"] = _about(cur, group_id, dict(m), request)
        cur.execute(
            "SELECT kind, value, status, created_at FROM member_wishes WHERE group_id = ? AND device_hash = ? AND status = 'open'",
            (group_id, device),
        )
        out["wishes"] = [{"kind": r["kind"], "value": r["value"], "at": r["created_at"][:10]} for r in cur.fetchall()]
        if seat and seat["role"] == "owner":
            out["host"] = _for_hosts(cur, group_id, bool(seat["is_leader"]), token)
        return out


def _about(cur, group_id: int, m: Dict[str, Any], request: Request) -> Dict[str, Any]:
    cur.execute("SELECT COUNT(*) AS n FROM session_participants sp JOIN sessions s ON s.id = sp.session_id WHERE s.group_id = ? AND s.is_template = 0 AND sp.member_id = ?", (group_id, m["id"]))
    sessions = int(cur.fetchone()["n"])
    cur.execute("SELECT COUNT(*) AS n FROM matches WHERE group_id = ? AND ? IN (a1_id, a2_id, b1_id, b2_id)", (group_id, m["id"]))
    matches = int(cur.fetchone()["n"])
    number = str(m["account_no"] or "")
    return {
        "member_id": m["id"],
        "name": m["name"],
        "name_at": str(m["created_at"] or "")[:10],
        "bank": {"bank_id": m["bank_id"], "last4": number[-4:], "by": dr.typed_by(m["bank_changed_by"]), "at": str(m["bank_changed_at"] or m["created_at"] or "")[:10]} if number else None,
        "sessions": sessions,
        "matches": matches,
        "verified": pay_marks.verified_member(cur, group_id, login_account_id(request)) == m["id"],
    }


# ---------- bản sao ----------
def _cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@") else text


def _csv(rows: List[List[Any]], name: str) -> Response:
    out = io.StringIO()
    writer = csv.writer(out)
    for row in rows:
        writer.writerow([_cell(c) if not isinstance(c, int) else c for c in row])
    return Response(
        ("\ufeff" + out.getvalue()).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )


@router.get("/api/my-data/export.csv")
def export_my_data(member_id: int, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """Everything here is already on the group's screens except the fund lines, which only the
    phone that holds the name in Sổ quỹ (or its login) gets."""
    device = _device(request)
    _limit(_export_limiter, request)
    gid = int(access["group_id"])
    with db_cursor() as cur:
        m = _member(cur, gid, member_id)
        mine = _whose(cur, access, request, m) == "self"
        rows: List[List[Any]] = [["Dữ liệu của", m["name"]], ["Nhóm", access["name"]], ["Lấy lúc", now_vn_text()], []]
        rows += [["THÔNG TIN"], ["Tên trong nhóm", m["name"]], ["Ghi ngày", dr.vn_day(m["created_at"])]]
        rows += [["Ngân hàng", m["bank_id"]], ["Số tài khoản", m["account_no"]], ["Chủ tài khoản", m["account_name"]]]
        if m["gender"]:
            rows.append(["Giới tính (để tính giá khách)", {"m": "Nam", "f": "Nữ"}.get(m["gender"], "")])
        cur.execute(
            """SELECT s.id FROM sessions s JOIN session_participants sp ON sp.session_id = s.id
               WHERE s.group_id = ? AND s.is_template = 0 AND sp.member_id = ? ORDER BY s.played_at DESC, s.id DESC LIMIT ?""",
            (gid, m["id"], MAX_SESSIONS),
        )
        evenings, moves = [], []
        for sid in [int(r["id"]) for r in cur.fetchall()]:
            full = _load_session_full(cur, sid, gid)
            s = full["session"]
            line = next((x for x in full["summary"]["member_summaries"] if int(x["member_id"]) == m["id"]), {})
            evenings.append([dr.vn_day(s["played_at"]), s["title"], int(line.get("consumed") or 0), int(line.get("paid") or 0)])
            for t in full["settlements"]:
                if m["id"] in (t["from_member_id"], t["to_member_id"]):
                    moves.append([dr.vn_day(s["played_at"]), t["from_name"], t["to_name"], int(t["amount"]), "Đã trả" if t["is_paid"] else "Chưa trả"])
        rows += [[], ["BUỔI CHƠI"], ["Ngày", "Buổi", "Phần phải chịu (đ)", "Đã ứng (đ)"], *evenings]
        rows += [[], ["CHUYỂN TIỀN"], ["Ngày", "Người chuyển", "Người nhận", "Số tiền (đ)", "Tình trạng"], *moves]
        cur.execute("SELECT id, name FROM members WHERE group_id = ?", (gid,))
        names = {int(r["id"]): r["name"] for r in cur.fetchall()}
        cur.execute("SELECT * FROM matches WHERE group_id = ? AND ? IN (a1_id, a2_id, b1_id, b2_id) ORDER BY played_at DESC, id DESC", (gid, m["id"]))
        rows += [[], ["TRẬN ĐẤU"], ["Ngày", "Đội A", "Đội B", "Tỷ số", "Kết quả"]]
        for r in cur.fetchall():
            side = lambda *ids: " & ".join(names.get(int(i), "") for i in ids if i)
            a, b = side(r["a1_id"], r["a2_id"]), side(r["b1_id"], r["b2_id"])
            won = r["winner"] == ("a" if m["id"] in (r["a1_id"], r["a2_id"]) else "b")
            try:
                score = ", ".join(f"{x[0]}–{x[1]}" for x in json.loads(r["set_scores"] or "[]"))
            except (ValueError, TypeError, IndexError):
                score = ""
            rows.append([dr.vn_day(r["played_at"]), a, b, score or f"{r['sets_a']}–{r['sets_b']}", "Thắng" if won else "Thua"])
        if mine or device_member(cur, gid, request.headers.get("x-device-key")) == m["id"]:
            cur.execute("SELECT entry_date, kind, amount, note FROM fund_entries WHERE group_id = ? AND member_id = ? ORDER BY id DESC", (gid, m["id"]))
            kinds = {"deposit": "Nộp quỹ", "withdraw": "Rút quỹ"}
            rows += [[], ["QUỸ NHÓM"], ["Ngày", "Loại", "Số tiền (đ)", "Ghi chú"]]
            rows += [[dr.vn_day(r["entry_date"]), kinds.get(r["kind"], "Trừ quỹ cho buổi"), int(r["amount"]), r["note"] or ""] for r in cur.fetchall()]
        login = login_account_id(request)
        things = gear.read(cur, login)["items"] if login else []
        if things:  # kept with this login, seen by nobody else
            rows += [[], ["TỦ ĐỒ CỦA TÔI"], ["Loại", "Tên", "Cước", "Độ căng (kg)", "Từ ngày"]]
            rows += [[gear.KIND_NAMES[i["kind"]], i["name"], i["strings"], i["tension"] or "", dr.vn_day(i["since"])] for i in things]
        style = gear.taste_rows(gear.read_taste(cur, login)["profile"]) if login else []
        if style:
            rows += [[], ["LỐI ĐÁNH CỦA TÔI"], *style]
        cur.execute("SELECT * FROM consents WHERE device_hash = ? ORDER BY id DESC", (device,))
        rows += [[], ["ĐỒNG Ý TRÊN MÁY NÀY"], ["Lúc", "Việc", "Trả lời", "Bản chính sách"]]
        rows += [[r["at"], dr.PURPOSES.get(r["purpose"], r["purpose"]), "Đồng ý" if r["action"] == "give" else "Rút lại", r["version"]] for r in cur.fetchall()]
    return _csv(rows, "du-lieu-cua-toi.csv")


# ---------- sửa, xoá ----------
def _whose(cur, access: Dict[str, Any], request: Request, m: Dict[str, Any]) -> str:
    """'self' = the login that holds this name; 'leader' = the Trưởng nhóm's phone; '' = a phone
    that only picked the name. A name somebody else's login holds is not this phone's to touch."""
    gid = int(access["group_id"])
    claim = name_claims.approved_for_member(cur, gid, m["id"])
    if claim:
        if login_account_id(request) == claim["account_id"]:
            return "self"
        raise HTTPException(status_code=403, detail=f"Tên {m['name']} đã có người giữ. Đăng nhập đúng tài khoản đó rồi làm nhé.")
    return "leader" if access.get("is_leader") else ""


def _wish(cur, group_id: int, member_id: int, device: str, kind: str, value: str = "") -> Dict[str, Any]:
    cur.execute("SELECT id FROM member_wishes WHERE group_id = ? AND member_id = ? AND kind = ? AND status = 'open'", (group_id, member_id, kind))
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE member_wishes SET value = ?, device_hash = ? WHERE id = ?", (value, device, row["id"]))
    else:
        cur.execute(
            "INSERT INTO member_wishes (group_id, member_id, device_hash, kind, value, status, created_at) VALUES (?, ?, ?, ?, ?, 'open', ?)",
            (group_id, member_id, device, kind, value, now_vn_text()),
        )
    return {"asked": True, "done": False}


def _rename(cur, group_id: int, m: Dict[str, Any], name: str, actor: str) -> None:
    cur.execute("UPDATE members SET name = ? WHERE id = ?", (name, m["id"]))
    add_log(cur, group_id, None, "Đổi tên thành viên", now_vn_text()[:10], actor, [f"{m['name']} → {name}"])


def _clear_bank(cur, group_id: int, m: Dict[str, Any], actor: str) -> None:
    old = name_claims.bank_key(m["bank_id"], m["account_no"], m["account_name"])
    now = now_vn_text()
    cur.execute(
        """UPDATE members SET bank_id = '', account_no = '', account_name = '', bank_first = 0, bank_changed_deputy = 0,
                              bank_changed_at = ?, bank_changed_by = ? WHERE id = ?""",
        (now, actor, m["id"]),
    )
    # The number from before the claim goes too: giving the name up must not bring one back.
    cur.execute("UPDATE name_claims SET prev_bank = '', bank_self = 0 WHERE group_id = ? AND member_id = ?", (group_id, m["id"]))
    if old[1]:
        add_log(cur, group_id, None, "Tài khoản nhận tiền", now[:10], actor, [f"Xóa tài khoản nhận tiền của {m['name']} ({name_claims.bank_text(old)})"])


def _bank_blockers(cur, group_id: int, m: Dict[str, Any]) -> List[str]:
    from api.routes_members import _money_role

    out = []
    role = _money_role(cur, group_id, m["id"])
    if role:
        out.append(f"{m['name']} đang là {role}: Trưởng nhóm chọn người khác trước")
    cur.execute("SELECT 1 FROM bank_hooks WHERE group_id = ? AND member_id = ?", (group_id, m["id"]))
    if cur.fetchone():
        out.append("đang nối SePay: Trưởng nhóm ngắt kết nối trước")
    return out


def _vnd(amount: int) -> str:
    return f"{abs(int(amount)):,}đ".replace(",", ".")


def leave_blockers(cur, group_id: int, m: Dict[str, Any]) -> List[str]:
    """Money that still names this person. It is settled first, or the others lose their book."""
    out = _bank_blockers(cur, group_id, m)
    cur.execute(
        """SELECT COUNT(*) AS n, COALESCE(SUM(st.amount), 0) AS total FROM settlements st JOIN sessions s ON s.id = st.session_id
           WHERE s.group_id = ? AND s.is_template = 0 AND st.is_paid = 0 AND ? IN (st.from_member_id, st.to_member_id)""",
        (group_id, m["id"]),
    )
    row = cur.fetchone()
    if row["n"]:
        out.append(f"còn {row['n']} khoản chưa chuyển xong, tổng {_vnd(row['total'])}")
    cur.execute("SELECT COALESCE(SUM(amount), 0) AS bal FROM fund_entries WHERE group_id = ? AND member_id = ?", (group_id, m["id"]))
    balance = int(cur.fetchone()["bal"])
    if balance:
        out.append(f"quỹ nhóm còn {'giữ' if balance > 0 else 'thiếu'} {_vnd(balance)}")
    cur.execute(
        """SELECT e.name FROM signup_entries e JOIN signups g ON g.id = e.signup_id
           WHERE g.group_id = ? AND g.session_id IS NULL AND COALESCE(e.paid_amount, 0) > 0""",
        (group_id,),
    )
    if any(name_claims.name_key(r["name"]) == name_claims.name_key(m["name"]) for r in cur.fetchall()):
        out.append("đã cọc cho một lịch chưa đánh")
    cur.execute("SELECT 1 FROM session_passes WHERE group_id = ? AND ? IN (member_id, to_member_id) AND COALESCE(closed_on, '') = ''", (group_id, m["id"]))
    if cur.fetchone():
        out.append("còn thẻ buổi đang dùng")
    cur.execute(
        """SELECT COALESCE(SUM(b.tubes * b.per_tube - b.spent_before - COALESCE((SELECT SUM(u.count) FROM shuttle_usage u WHERE u.batch_id = b.id), 0)), 0) AS n
           FROM shuttle_batches b WHERE b.group_id = ? AND b.payer_id = ? AND b.closed_at IS NULL""",
        (group_id, m["id"]),
    )
    left = int(cur.fetchone()["n"])
    if left > 0:
        out.append(f"kho còn {left} quả cầu do {m['name']} mua")
    return out


def _refuse(reasons: List[str]) -> None:
    if reasons:
        raise HTTPException(status_code=409, detail="Chưa xoá được: " + "; ".join(reasons) + ".")


def erase_member(cur, group_id: int, m: Dict[str, Any]) -> str:
    """The name leaves the group for good. Evenings, transfers and matches stay (they are the
    other people's book too) under "Thành viên đã rời"; everything that says who it was goes."""
    from api import routes_stories

    mid, old = int(m["id"]), str(m["name"])
    cur.execute("SELECT name FROM members WHERE group_id = ? AND id != ?", (group_id, mid))
    others = [r["name"] for r in cur.fetchall()]
    new = dr.gone_name(others)
    cur.execute(
        """UPDATE members SET name = ?, bank_id = '', account_no = '', account_name = '', gender = '', avatar = '', photo_hidden = 0,
                  is_regular = 0, is_active = 0, default_payer_id = NULL, passport_account = NULL, passport_level = '',
                  bank_changed_at = NULL, bank_changed_by = NULL, bank_changed_deputy = 0, bank_first = 0 WHERE id = ?""",
        (new, mid),
    )
    cur.execute("UPDATE members SET default_payer_id = NULL WHERE group_id = ? AND default_payer_id = ?", (group_id, mid))
    cur.execute("UPDATE groups SET gather_member_id = 0 WHERE id = ? AND gather_member_id = ?", (group_id, mid))
    routes_stories.ensure_tables(cur)
    cur.execute("SELECT photo FROM group_stories WHERE group_id = ? AND member_id = ?", (group_id, mid))
    for r in cur.fetchall():
        routes_stories._remove_file(group_id, r["photo"])
    for table in ("group_stories", "name_claims", "push_subscriptions", "fund_viewers", "guest_book", "company_members", "member_wishes"):
        cur.execute(f"DELETE FROM {table} WHERE group_id = ? AND member_id = ?", (group_id, mid))
    cur.execute("UPDATE account_links SET member_id = NULL WHERE group_id = ? AND member_id = ?", (group_id, mid))
    cur.execute("DELETE FROM pay_promises WHERE group_id = ? AND ? IN (from_member_id, to_member_id)", (group_id, mid))
    cur.execute("UPDATE settlement_claims SET device_hash = '' WHERE group_id = ? AND from_member_id = ?", (group_id, mid))
    # A check-in stays as "somebody was there"; which phone it was does not.
    cur.execute("SELECT c.session_id FROM session_checkins c JOIN sessions s ON s.id = c.session_id WHERE s.group_id = ? AND c.member_id = ?", (group_id, mid))
    for r in cur.fetchall():
        cur.execute("UPDATE session_checkins SET device_hash = ? WHERE session_id = ? AND member_id = ?", (f"gone-{secrets.token_hex(6)}", r["session_id"], mid))
    key = name_claims.name_key(old)
    today = now_vn().date().isoformat()
    cur.execute("SELECT e.id, e.name, g.starts_at, g.session_id FROM signup_entries e JOIN signups g ON g.id = e.signup_id WHERE g.group_id = ?", (group_id,))
    for r in [dict(x) for x in cur.fetchall()]:
        if name_claims.name_key(r["name"]) != key:
            continue
        if r["session_id"] is None and str(r["starts_at"] or "")[:10] >= today:
            cur.execute("DELETE FROM signup_entries WHERE id = ? OR with_entry_id = ?", (r["id"], r["id"]))
        else:
            cur.execute("UPDATE signup_entries SET name = ?, name_key = ?, device_key = '', passport_account = NULL WHERE id = ?", (new, name_claims.name_key(new), r["id"]))
    cur.execute("DELETE FROM reliability_marks WHERE group_id = ? AND name_key = ?", (group_id, key))
    # Free text that names people: the money book's lines. A name that is also part of somebody
    # else's name ("An" / "An Nhỏ") is left alone rather than spoil the other person's lines.
    word = re.compile(rf"(?<!\w){re.escape(old)}(?!\w)")
    if old.strip() and not any(word.search(o) for o in others):
        cur.execute("SELECT id, actor, lines FROM money_log WHERE group_id = ?", (group_id,))
        for r in [dict(x) for x in cur.fetchall()]:
            actor, lines = word.sub(new, r["actor"] or ""), word.sub(new, r["lines"] or "")
            if (actor, lines) != (r["actor"], r["lines"]):
                cur.execute("UPDATE money_log SET actor = ?, lines = ? WHERE id = ?", (actor, lines, r["id"]))
        for table, column, where in (
            ("settlements", "marked_by", "session_id IN (SELECT id FROM sessions WHERE group_id = ?)"),
            ("settlement_unmarks", "by_name", "group_id = ?"),
            ("expenses", "added_by", "session_id IN (SELECT id FROM sessions WHERE group_id = ?)"),
            ("access_tokens", "label", "group_id = ?"),
        ):
            cur.execute(f"UPDATE {table} SET {column} = REPLACE({column}, ?, ?) WHERE {where} AND {column} LIKE ?", (old, new, group_id, f"%{old}%"))
    cur.execute("SELECT sn.session_id, sn.data FROM money_snapshots sn JOIN sessions s ON s.id = sn.session_id WHERE s.group_id = ?", (group_id,))
    for r in [dict(x) for x in cur.fetchall()]:
        try:
            data = json.loads(r["data"])
        except ValueError:
            continue
        if data.get("names", {}).get(str(mid)) in (None, new):
            continue
        data["names"][str(mid)] = new
        cur.execute("UPDATE money_snapshots SET data = ? WHERE session_id = ?", (json.dumps(data, ensure_ascii=False, sort_keys=True), r["session_id"]))
    add_log(cur, group_id, None, "Xoá tên khỏi nhóm", today, "SmashPay", ["Một thành viên đã xoá tên của mình. Buổi cũ và số tiền giữ nguyên."])
    return new


@router.post("/api/my-data/name")
def fix_my_name(payload: NameIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _from_app(request)
    device = _device(request)
    _limit(_ask_limiter, request)
    name = dr.clean_name(payload.name, 80)
    if not name:
        raise HTTPException(status_code=400, detail="Gõ tên đúng của bạn nhé.")
    gid = int(access["group_id"])
    with db_cursor() as cur:
        m = _member(cur, gid, payload.member_id)
        who = _whose(cur, access, request, m)
        if name == m["name"]:
            return {"asked": False, "done": True}
        # Without an account number any phone of the group may correct a name, as in Thành viên.
        if who or access.get("role") == "owner" or not m["account_no"]:
            _rename(cur, gid, m, name, f"{m['name']} (chính chủ)" if who == "self" else actor_of(access))
            return {"asked": False, "done": True}
        return _wish(cur, gid, m["id"], device, "name", name)


@router.post("/api/my-data/bank/remove")
def remove_my_bank(payload: NameIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _from_app(request)
    device = _device(request)
    _limit(_ask_limiter, request)
    gid = int(access["group_id"])
    with db_cursor() as cur:
        m = _member(cur, gid, payload.member_id)
        who = _whose(cur, access, request, m)
        if who != "self":
            if not m["account_no"]:
                return {"asked": False, "done": True, "groups": 0}
            _refuse(_bank_blockers(cur, gid, m))
            if who == "leader":
                _clear_bank(cur, gid, m, actor_of(access))
                return {"asked": False, "done": True, "groups": 1}
            return _wish(cur, gid, m["id"], device, "bank")
        # "Khỏi mọi nhóm bạn giữ tên": every group where this login holds a name.
        cur.execute(
            """SELECT m.*, g.name AS group_name FROM name_claims c JOIN members m ON m.id = c.member_id JOIN groups g ON g.id = c.group_id
               WHERE c.account_id = ? AND c.status = 'approved'""",
            (login_account_id(request),),
        )
        done, kept = 0, []
        for row in [dict(r) for r in cur.fetchall()]:
            if not row["account_no"]:
                continue
            stop = _bank_blockers(cur, int(row["group_id"]), row)
            if stop:
                kept.append(f"nhóm {row['group_name']}: {'; '.join(stop)}")
                continue
            _clear_bank(cur, int(row["group_id"]), row, f"{row['name']} (chính chủ)")
            done += 1
        if kept and not done:
            _refuse(kept)
        return {"asked": False, "done": True, "groups": done, "kept": kept}


@router.post("/api/my-data/leave")
def take_me_out(payload: NameIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _from_app(request)
    device = _device(request)
    _limit(_ask_limiter, request)
    gid = int(access["group_id"])
    with db_cursor() as cur:
        m = _member(cur, gid, payload.member_id)
        who = _whose(cur, access, request, m)
        _refuse(leave_blockers(cur, gid, m))
        if who:
            erase_member(cur, gid, m)
            return {"asked": False, "done": True}
        return _wish(cur, gid, m["id"], device, "gone")


# ---------- host ----------
def _for_hosts(cur, group_id: int, leader: bool, token: str) -> Dict[str, Any]:
    from api import routes_stories
    from api.routes_claims import _device_use

    cur.execute(
        "SELECT w.*, m.name AS member_name FROM member_wishes w JOIN members m ON m.id = w.member_id WHERE w.group_id = ? AND w.status = 'open' ORDER BY w.id",
        (group_id,),
    )
    wishes = []
    for r in [dict(x) for x in cur.fetchall()]:
        if r["kind"] != "name" and not leader:
            continue  # an account number or a name leaving is the Trưởng nhóm's to settle
        use = _device_use(cur, group_id, r["device_hash"])
        known = "yes" if r["member_id"] in use else "other" if use else "no"
        wishes.append({"id": r["id"], "kind": r["kind"], "value": r["value"], "name": r["member_name"], "at": r["created_at"][:10], "known": known})
    return {"wishes": wishes, "stories": routes_stories.reported(cur, group_id, routes_stories._phone({"token": token}))}


@router.post("/api/group/wishes/{wish_id}")
def answer_wish(wish_id: int, payload: WishAnswerIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _from_app(request)
    ensure_host(access, "Chỉ Trưởng nhóm trả lời được yêu cầu này.")
    gid = int(access["group_id"])
    with db_cursor() as cur:
        cur.execute("SELECT * FROM member_wishes WHERE id = ? AND group_id = ? AND status = 'open'", (wish_id, gid))
        w = cur.fetchone()
        if not w:
            raise HTTPException(status_code=404, detail="Yêu cầu này đã được trả lời.")
        if w["kind"] != "name" and not access.get("is_leader"):
            raise HTTPException(status_code=403, detail="Chỉ Trưởng nhóm trả lời được yêu cầu này.")
        m = _member(cur, gid, w["member_id"])
        if payload.ok:
            if name_claims.approved_for_member(cur, gid, m["id"]):
                raise HTTPException(status_code=409, detail=f"Tên {m['name']} vừa có người đăng nhập giữ. Người đó tự làm được.")
            if w["kind"] == "name":
                _rename(cur, gid, m, w["value"], actor_of(access))
            elif w["kind"] == "bank":
                _refuse(_bank_blockers(cur, gid, m))
                _clear_bank(cur, gid, m, actor_of(access))
            else:
                _refuse(leave_blockers(cur, gid, m))
                erase_member(cur, gid, m)
        cur.execute(
            "UPDATE member_wishes SET status = ?, closed_at = ?, closed_by = ? WHERE id = ?",
            ("done" if payload.ok else "declined", now_vn_text(), actor_of(access), wish_id),
        )
        return _for_hosts(cur, gid, bool(access.get("is_leader")), access["token"])


@router.post("/api/group/reported-stories/{story_id}")
def answer_reported_story(story_id: int, payload: KeepIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    from api import routes_stories

    _from_app(request)
    ensure_host(access, "Chỉ Trưởng nhóm, Phó nhóm xem Tin bị báo.")
    gid = int(access["group_id"])
    with db_cursor() as cur:
        routes_stories.settle_report(cur, gid, story_id, payload.keep, access)
        return _for_hosts(cur, gid, bool(access.get("is_leader")), access["token"])


# ---------- yêu cầu khác ----------
@router.post("/api/my-data/requests")
def send_request(payload: RequestIn, request: Request, authorization: Optional[str] = Header(default=None)):
    _from_app(request)
    device = _device(request)
    if payload.kind not in dr.REQUEST_KINDS:
        raise HTTPException(status_code=400, detail="Chọn bạn muốn xem, sửa, xoá hay phản đối nhé.")
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", payload.text.replace("\r\n", "\n")).strip()
    if len(text) < 4:
        raise HTTPException(status_code=400, detail="Viết vài chữ để SmashPay biết bạn cần gì nhé.")
    _limit(_ask_limiter, request)
    group_id = _optional_group_id(authorization)
    now = now_vn()
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM data_requests WHERE device_hash = ? AND status != 'done'", (device,))
        if int(cur.fetchone()["n"]) >= MAX_OPEN_REQUESTS:
            raise HTTPException(status_code=409, detail=f"Bạn đang có {MAX_OPEN_REQUESTS} yêu cầu chờ trả lời. Đợi SmashPay trả lời rồi gửi thêm nhé.")
        name = ""
        if group_id and payload.member_id:
            cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ?", (payload.member_id, group_id))
            row = cur.fetchone()
            name = row["name"] if row else ""
        term = dr.deadlines(payload.kind, now.date())
        cur.execute(
            """INSERT INTO data_requests (device_hash, from_group, name, kind, body, status, first_due, due, created_at)
               VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?)""",
            (device, group_id, name, payload.kind, text, term["first"], term["due"], now_vn_text()),
        )
        record_monetization_event(cur, "data_request", payload.kind)
        return {"requests": _requests_of(cur, device)}


@router.post("/api/my-data/requests/{request_id}/read")
def read_request(request_id: int, request: Request):
    device = _device(request)
    with db_cursor() as cur:
        cur.execute("UPDATE data_requests SET unread = 0 WHERE id = ? AND device_hash = ?", (request_id, device))
        return {"requests": _requests_of(cur, device)}


def sweep(cur, today: Optional[date] = None) -> None:
    """Two years after an answer or a withdrawal the proof has done its job."""
    before = ((today or now_vn().date()) - timedelta(days=dr.KEEP_DAYS)).isoformat()
    cur.execute("DELETE FROM data_requests WHERE status = 'done' AND answered_at != '' AND answered_at < ?", (before,))
    cur.execute(
        """DELETE FROM consents WHERE id IN (
             SELECT c.id FROM consents c WHERE (SELECT l.action FROM consents l WHERE l.device_hash = c.device_hash AND l.purpose = c.purpose ORDER BY l.id DESC LIMIT 1) = 'withdraw'
             AND (SELECT MAX(l.at) FROM consents l WHERE l.device_hash = c.device_hash AND l.purpose = c.purpose) < ?)""",
        (before,),
    )
    cur.execute("DELETE FROM member_wishes WHERE status != 'open' AND closed_at < ?", (before,))


# ---------- chủ web (DL6) ----------
def _admin_view(cur) -> Dict[str, Any]:
    sweep(cur)
    cur.execute("SELECT * FROM data_requests ORDER BY status = 'done', CASE WHEN status = 'done' THEN -id ELSE 0 END, CASE status WHEN 'more' THEN due ELSE first_due END, id LIMIT 200")
    items = [_request_view(r, admin=True) for r in cur.fetchall()]
    cur.execute("SELECT COUNT(*) AS n FROM consents WHERE action = 'give'")
    total = int(cur.fetchone()["n"])
    cur.execute("SELECT * FROM consents ORDER BY id DESC LIMIT 20")
    recent = [_consent_line(r) for r in cur.fetchall()]
    return {
        "items": items,
        "waiting": sum(1 for i in items if i["status"] != "done"),
        "consents": total,
        "recent": recent,
        "terms": [["Trả lời lần đầu", f"{dr.FIRST_ANSWER_WORKDAYS} ngày làm việc"], ["Xem, sửa", "10 ngày"], ["Rút đồng ý, phản đối", "15 ngày"], ["Xoá", "20 ngày"]],
    }


def _consent_line(r: Any) -> Dict[str, Any]:
    return {
        "phone": r["device_hash"][:8],
        "at": r["at"],
        "what": dr.PURPOSES.get(r["purpose"], r["purpose"]),
        "action": "Đồng ý" if r["action"] == "give" else "Rút lại",
        "age": {"adult": "Từ 16 tuổi", "child": "Dưới 16, ba mẹ đồng ý"}.get(r["age"], ""),
        "version": r["version"],
    }


@router.get("/api/admin/data-requests")
def admin_requests(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        return _admin_view(cur)


@router.post("/api/admin/data-requests/{request_id}/{action}")
def admin_answer(request_id: int, action: str, payload: ReplyIn, _: str = Depends(require_admin_write)):
    text = payload.text.strip()
    if action not in ("reply", "more"):
        raise HTTPException(status_code=404, detail="Không có việc này.")
    if len(text) < 2:
        raise HTTPException(status_code=400, detail="Viết lý do cần thêm giờ nhé." if action == "more" else "Viết câu trả lời trước nhé.")
    with db_cursor() as cur:
        cur.execute("SELECT * FROM data_requests WHERE id = ?", (request_id,))
        r = cur.fetchone()
        if not r or r["status"] == "done":
            raise HTTPException(status_code=404, detail="Yêu cầu này đã trả lời xong.")
        if action == "more":
            if r["status"] == "more":
                raise HTTPException(status_code=409, detail="Luật cho gia hạn một lần, yêu cầu này đã gia hạn rồi.")
            cur.execute("UPDATE data_requests SET status = 'more', due = ?, more_reason = ?, unread = 1 WHERE id = ?", (dr.extended(r["kind"], r["due"]), text, request_id))
        else:
            cur.execute("UPDATE data_requests SET status = 'done', reply = ?, answered_at = ?, unread = 1 WHERE id = ?", (text, now_vn_text(), request_id))
        return _admin_view(cur)


@router.get("/api/admin/consents.csv")
def admin_consents_csv(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM consents ORDER BY id")
        rows: List[List[Any]] = [["Số", "Máy (mã băm)", "Lúc (giờ VN)", "Việc", "Trả lời", "Tuổi", "Người giám hộ", "Hỏi ở đâu", "Bản chính sách", "Chữ trên màn hình"]]
        places = {"create": "Tạo nhóm", "join": "Vào nhóm", "signup": "Ghi tên buổi chơi", "tour": "Đăng ký giải", "keo": "Xin vào kèo", "settings": "Dữ liệu của bạn"}
        for r in cur.fetchall():
            line = _consent_line(r)
            words = dr.TEXTS.get(r["version"], {})
            said = words.get(r["purpose"], "") + (f" {words.get('guardian', '')}" if r["age"] == dr.CHILD else "")
            rows.append([int(r["id"]), r["device_hash"], r["at"], line["what"], line["action"], line["age"], r["guardian"], places.get(r["place"], r["place"]), r["version"], said])
    return _csv(rows, "so-dong-y.csv")


def reset_limiters() -> None:
    for limiter in (_consent_limiter, _ask_limiter, _export_limiter):
        limiter.clear()
