"""Who may mark a transfer paid, or take the mark back (mockups R1–R4, 19/12/2026).

The person who receives the money, the Trưởng nhóm and the Phó nhóm. "The person who
receives" means a phone logged in with the account the Trưởng nhóm approved for that name
(name_claims): picking "Bạn là ai" on a phone proves nothing, anybody can pick any name.
The person who pays reports "Mình đã chuyển" instead, and sees who took a mark back, when
and why. SePay and "Trừ quỹ" mark transfers by themselves and do not come through here.
"""

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Mapping, Optional, Tuple

from fastapi import HTTPException

from api.deps import login_required_error
from monetization import VN_TZ

REASONS = {
    "not_arrived": "Chưa thấy tiền về",
    "wrong_person": "Đánh dấu nhầm người",
    "other": "Khác",
}

# DN2 (21/12/2026): "Hoàn tác" right after a tap. The bar shows for 12 seconds; the rest is for
# a slow network. After that a mark is taken back with a reason, which the payer reads.
UNDO_SECONDS = 60


def now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def verified_member(cur, group_id: int, account_id: Optional[int]) -> Optional[int]:
    """The member this login is, once the Trưởng nhóm approved the name (None otherwise)."""
    if not account_id:
        return None
    cur.execute(
        "SELECT member_id FROM name_claims WHERE group_id = ? AND account_id = ? AND status = 'approved'",
        (group_id, int(account_id)),
    )
    row = cur.fetchone()
    return int(row["member_id"]) if row else None


def mark_role(cur, access: Mapping[str, Any], account_id: Optional[int], to_member_id: int) -> str:
    """'leader' / 'deputy' / 'receiver', or '' when this phone may not mark that transfer."""
    if access.get("is_leader"):
        return "leader"
    if access.get("role") == "owner":
        return "deputy"
    me = verified_member(cur, int(access["group_id"]), account_id)
    if me is not None and int(me) == int(to_member_id):
        return "receiver"
    return ""


def ensure_can_mark(cur, access: Mapping[str, Any], account_id: Optional[int], to_member_id: int, to_name: str) -> str:
    role = mark_role(cur, access, account_id, to_member_id)
    if role:
        return role
    if access.get("host_needs_login"):
        raise login_required_error()
    who = to_name or "người nhận tiền"
    raise HTTPException(
        status_code=403,
        detail=f"Chỉ {who}, Trưởng nhóm hoặc Phó nhóm đánh dấu được khoản này. "
        "Bạn đã chuyển thì bấm “Mình đã chuyển”.",
    )


def actor_name(cur, group_id: int, role: str, account_id: Optional[int]) -> str:
    """How the payer sees who did it: the person's name when the login holds one, else the role."""
    me = verified_member(cur, group_id, account_id)
    name = ""
    if me is not None:
        cur.execute("SELECT name FROM members WHERE id = ?", (me,))
        row = cur.fetchone()
        name = row["name"] if row else ""
    label = {"leader": "Trưởng nhóm", "deputy": "Phó nhóm"}.get(role, "")
    if name and label:
        return f"{name} ({label})"
    return name or label or "Người nhận"


def clean_reason(reason: Optional[str], note: Optional[str]) -> Tuple[str, str]:
    key = str(reason or "").strip()
    if key not in REASONS:
        raise HTTPException(status_code=400, detail="Chọn lý do bỏ đánh dấu: chưa thấy tiền về, đánh dấu nhầm người hoặc khác.")
    text = " ".join(str(note or "").split())[:80]
    if key == "other" and not text:
        raise HTTPException(status_code=400, detail="Ghi ngắn lý do bỏ đánh dấu nhé.")
    return key, text


def reason_text(key: str, note: str) -> str:
    if key == "other":
        return note or REASONS["other"]
    return REASONS.get(key, key) + (f" · {note}" if note else "")


def phone_key(access: Mapping[str, Any]) -> str:
    return hashlib.sha256(str(access["token"]).encode()).hexdigest()[:16]


def helper_name(cur, access: Mapping[str, Any], account_id: Optional[int], role: str, to_member_id: int, says_me: str) -> str:
    """DN3: who marked it on behalf of the receiver ('' when the receiver did). `says_me` is the
    name picked on that phone, which proves nothing: it is believed only while no login holds
    the receiver's name. Once somebody holds it, every other phone is a helper and is named."""
    group_id = int(access["group_id"])
    me = verified_member(cur, group_id, account_id)
    if me == int(to_member_id):
        return ""
    if says_me == str(int(to_member_id)):
        cur.execute("SELECT 1 FROM name_claims WHERE group_id = ? AND member_id = ? AND status = 'approved'", (group_id, int(to_member_id)))
        if cur.fetchone() is None:
            return ""
    if me is not None:
        cur.execute("SELECT name FROM members WHERE id = ?", (me,))
        row = cur.fetchone()
        if row:
            return str(row["name"])[:60]
    return "Trưởng nhóm" if role == "leader" else "Phó nhóm"


def stamp(cur, settlement_id: int, access: Mapping[str, Any], by: str) -> None:
    cur.execute(
        "UPDATE settlements SET marked_key = ?, marked_at = ?, marked_by = ? WHERE id = ?",
        (phone_key(access), now_vn(), by, settlement_id),
    )


def undo(cur, settlement: Mapping[str, Any], access: Mapping[str, Any]) -> None:
    """Take back the mark this phone made a moment ago: no reason asked, nothing shown to the
    payer, and a report it answered waits again. The money log keeps both lines."""
    made = str(settlement["marked_at"] or "")
    since = datetime.now(VN_TZ) - timedelta(seconds=UNDO_SECONDS)
    if settlement["marked_key"] != phone_key(access) or made < since.strftime("%Y-%m-%d %H:%M:%S"):
        raise HTTPException(status_code=409, detail="Quá lâu để hoàn tác rồi. Mở tên bạn đó, bấm “Bỏ đánh dấu” nhé.")
    cur.execute(
        "UPDATE settlements SET is_paid = 0, paid_at = NULL, marked_key = '', marked_at = '', marked_by = '' WHERE id = ?",
        (settlement["id"],),
    )
    cur.execute(
        """
        UPDATE settlement_claims SET status = 'pending', resolved_at = NULL, by_receiver = 0
        WHERE id = (
            SELECT id FROM settlement_claims
            WHERE session_id = ? AND from_member_id = ? AND to_member_id = ? AND status = 'done' AND resolved_at >= ?
            ORDER BY id DESC LIMIT 1
        )
        """,
        (
            settlement["session_id"], settlement["from_member_id"], settlement["to_member_id"],
            since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    )


def record_unmark(cur, group_id: int, session_id: int, frm: int, to: int, amount: int, by: str, key: str, note: str) -> None:
    """Only the latest one per transfer is kept: that is what the payer reads."""
    cur.execute(
        "DELETE FROM settlement_unmarks WHERE session_id = ? AND from_member_id = ? AND to_member_id = ?",
        (session_id, frm, to),
    )
    cur.execute(
        """
        INSERT INTO settlement_unmarks (group_id, session_id, from_member_id, to_member_id, amount, by_name, reason, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (group_id, session_id, frm, to, int(amount), by[:60], key, note, now_vn()),
    )


def clear_unmark(cur, session_id: int, frm: int, to: int) -> None:
    cur.execute(
        "DELETE FROM settlement_unmarks WHERE session_id = ? AND from_member_id = ? AND to_member_id = ?",
        (session_id, frm, to),
    )


def unmarks_of(cur, session_id: int) -> Dict[Tuple[int, int], Dict[str, Any]]:
    cur.execute(
        "SELECT from_member_id, to_member_id, by_name, reason, note, created_at FROM settlement_unmarks WHERE session_id = ?",
        (session_id,),
    )
    out: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for r in cur.fetchall():
        out[(int(r["from_member_id"]), int(r["to_member_id"]))] = {
            "by": r["by_name"],
            "why": reason_text(r["reason"], r["note"]),
            "at": r["created_at"],
        }
    return out
