"""Tên trong nhóm thuộc về ai (15/12/2026).

A logged-in person says "tôi là Hoàng"; a host confirms it once. From then on the account
money for that name is sent to is that person's alone: a host can take the claim away
(which puts the earlier account back) but cannot type another number over it. Nothing here
is needed to pay, sign up or see the group: people who never log in keep picking a name on
their phone as before, with no power over any account.

Helpers only (no routes), so `routes_members` and `accounts` can use them without a cycle.
"""

import hashlib
import json
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

import login_providers
from api.money_log import add_log, now_vn_text

LOG_TITLE = "Nhận tên"
OPEN = ("pending", "approved")
MAX_PAID_LISTED = 30
CHANGE_NOTICE_DAYS = 7  # a QR says "số tài khoản vừa đổi" this long after the account changed
_VN = timezone(timedelta(hours=7))


def device_hash(key: Any) -> str:
    text = str(key or "").strip()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16] if 8 <= len(text) <= 128 else ""


def name_key(value: Any) -> str:
    text = unicodedata.normalize("NFD", str(value or "").lower().replace("đ", "d"))
    return " ".join("".join(ch for ch in text if not unicodedata.combining(ch)).split())


def names_alike(login_name: Any, member_name: Any) -> bool:
    """"Hoàng" and "Trần Minh Hoàng": every word of the shorter name is in the longer one."""
    a, b = set(name_key(login_name).split()), set(name_key(member_name).split())
    if not a or not b:
        return False
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return small <= big


def bank_key(bank_id: Any, account_no: Any, account_name: Any) -> Tuple[str, str, str]:
    """What a transfer is addressed to. Without an account number there is nothing to pay
    into, so a bank or a holder name on its own does not count as an account."""
    number = "".join(str(account_no or "").split())
    if not number:
        return ("", "", "")
    # The app re-types the holder's name in capitals without accents on every save, so
    # "Nguyễn Hoàng" and "NGUYEN HOANG" are the same holder, not a change.
    holder = unicodedata.normalize("NFD", str(account_name or "").upper().replace("Đ", "D"))
    holder = " ".join("".join(ch for ch in holder if not unicodedata.combining(ch)).split())
    return (str(bank_id or "").strip().upper(), number, holder)


def bank_text(key: Tuple[str, str, str]) -> str:
    number = key[1]
    if not number:
        return "chưa có"
    return f"{key[0] or '?'} ••••{number[-4:]}" if len(number) > 4 else f"{key[0] or '?'} ••••"


def person(cur, account_id: Any) -> Dict[str, str]:
    """How a host sees the login behind a claim: the name the provider gave at the last
    login (the one that goes with the masked e-mail), the masked e-mail when there is one,
    and which login it is. Never the provider's own id."""
    cur.execute("SELECT name FROM accounts WHERE id = ?", (account_id,))
    row = cur.fetchone()
    cur.execute(
        "SELECT provider, name, hint FROM account_identities WHERE account_id = ? ORDER BY (hint = '') ASC, created_at ASC",
        (account_id,),
    )
    first = cur.fetchone()
    provider = first["provider"] if first else ""
    return {
        "name": (first["name"] if first else "") or (row["name"] if row else "") or "Người đăng nhập",
        "hint": (first["hint"] if first else "") or "",
        "provider": login_providers.LABELS.get(provider, provider) if provider else "",
    }


def person_text(who: Mapping[str, str]) -> str:
    return f"{who['name']} ({who['hint']})" if who.get("hint") else who["name"]


def approved_for_member(cur, group_id: int, member_id: int) -> Optional[Dict[str, Any]]:
    cur.execute(
        "SELECT * FROM name_claims WHERE group_id = ? AND member_id = ? AND status = 'approved'",
        (group_id, member_id),
    )
    row = cur.fetchone()
    return dict(row) if row else None


def open_for_account(cur, group_id: int, account_id: int) -> Optional[Dict[str, Any]]:
    cur.execute(
        "SELECT * FROM name_claims WHERE group_id = ? AND account_id = ? AND status IN ('pending', 'approved')",
        (group_id, account_id),
    )
    row = cur.fetchone()
    return dict(row) if row else None


def bank_snapshot(cur, member_id: int) -> Dict[str, Any]:
    cur.execute(
        "SELECT bank_id, account_no, account_name, bank_changed_at, bank_changed_by FROM members WHERE id = ?",
        (member_id,),
    )
    row = cur.fetchone()
    return dict(row) if row else {}


def _moment(text: Any) -> Optional[datetime]:
    """`settlements.paid_at` comes in three shapes: UTC with a Z, an offset, or VN wall time."""
    raw = str(text or "").strip()
    if not raw:
        return None
    try:
        when = datetime.fromisoformat(raw.replace("Z", "+00:00").replace(" ", "T", 1))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=_VN)


def paid_since(cur, group_id: int, member_id: int, since: Any) -> List[Dict[str, Any]]:
    """Transfers to this name marked paid from `since` on: what the group must check by hand
    when the account on the name turns out to have been someone else's."""
    start = _moment(since)
    if not start:
        return []
    cur.execute(
        """
        SELECT st.amount, st.paid_at, s.title, s.played_at, fm.name AS from_name
        FROM settlements st
        JOIN sessions s ON s.id = st.session_id
        JOIN members fm ON fm.id = st.from_member_id
        WHERE s.group_id = ? AND st.to_member_id = ? AND st.is_paid = 1 AND st.paid_at IS NOT NULL
        ORDER BY st.paid_at ASC, st.id ASC
        """,
        (group_id, member_id),
    )
    out = []
    for row in cur.fetchall():
        when = _moment(row["paid_at"])
        if when and when >= start:
            out.append(
                {
                    "from_name": row["from_name"],
                    "amount": int(row["amount"]),
                    "title": row["title"],
                    "played_at": str(row["played_at"] or "")[:10],
                    "paid_at": when.astimezone(_VN).strftime("%Y-%m-%d %H:%M"),
                }
            )
    return out


def account_notes(cur, group_id: int, member_ids: Any) -> Dict[int, Dict[str, Any]]:
    """What a payer should know about the account next to a QR: whose word the number is,
    and whether it changed in the last week (the day only)."""
    ids = sorted({int(i) for i in member_ids})
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    cur.execute(
        f"""
        SELECT m.id, m.account_no, m.bank_changed_at, m.bank_first, COALESCE(c.bank_self, 0) AS bank_self
        FROM members m
        LEFT JOIN name_claims c ON c.member_id = m.id AND c.group_id = m.group_id AND c.status = 'approved'
        WHERE m.group_id = ? AND m.id IN ({marks})
        """,
        (group_id, *ids),
    )
    now = datetime.now(_VN)
    out: Dict[int, Dict[str, Any]] = {}
    for row in cur.fetchall():
        changed = _moment(row["bank_changed_at"])
        fresh = bool(row["account_no"]) and not int(row["bank_first"] or 0) and changed is not None and now - changed <= timedelta(days=CHANGE_NOTICE_DAYS)
        out[int(row["id"])] = {
            "self": bool(row["account_no"]) and bool(row["bank_self"]),
            "changed": changed.astimezone(_VN).strftime("%Y-%m-%d") if fresh else "",
        }
    return out


def _vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "đ"


def close_claim(cur, claim: Mapping[str, Any], actor: str, why: str, status: str = "removed") -> Dict[str, Any]:
    """Take a claim away: the person gives the name up, a host removes it, or it loses to
    the real owner. If the person had put their own account on the name, the account from
    before the host's yes comes back, the change is stamped (QR pages warn for a week) and
    the money log lists what was paid to the name meanwhile."""
    now = now_vn_text()
    cur.execute(
        "UPDATE name_claims SET status = ?, decided_at = ?, decided_by = ? WHERE id = ?",
        (status, now, actor, claim["id"]),
    )
    result: Dict[str, Any] = {"restored": False, "paid_during": []}
    if claim["status"] != "approved":
        return result
    group_id, member_id = int(claim["group_id"]), int(claim["member_id"])
    cur.execute("SELECT name, bank_id, account_no, account_name FROM members WHERE id = ?", (member_id,))
    member = cur.fetchone()
    if not member:
        return result
    who = person(cur, claim["account_id"])
    lines = [f"{why}: {person_text(who)} không còn là {member['name']}"]
    if claim["bank_self"]:
        try:
            before = json.loads(claim["prev_bank"] or "{}") or {}
        except ValueError:
            before = {}
        now_key = bank_key(member["bank_id"], member["account_no"], member["account_name"])
        old_key = bank_key(before.get("bank_id"), before.get("account_no"), before.get("account_name"))
        if now_key != old_key:
            cur.execute(
                """
                UPDATE members SET bank_id = ?, account_no = ?, account_name = ?, bank_first = 0, bank_changed_at = ?, bank_changed_by = ?
                WHERE id = ?
                """,
                (
                    str(before.get("bank_id") or ""),
                    str(before.get("account_no") or ""),
                    str(before.get("account_name") or ""),
                    now,
                    actor,
                    member_id,
                ),
            )
            result["restored"] = True
            lines.append(f"Tài khoản nhận tiền của {member['name']}: {bank_text(now_key)} → {bank_text(old_key)}")
            paid = paid_since(cur, group_id, member_id, claim["bank_set_at"])
            result["paid_during"] = paid[:MAX_PAID_LISTED]
            if paid:
                total = sum(p["amount"] for p in paid)
                lines.append(
                    f"Trong lúc đó có {len(paid)} lượt đã trả cho {member['name']}, tổng {_vnd(total)}. Nhóm tự đối chiếu:"
                )
                lines.extend(f"{p['from_name']} {_vnd(p['amount'])} ({p['title']})" for p in paid[:MAX_PAID_LISTED])
    add_log(cur, group_id, None, LOG_TITLE, now[:10], actor, lines)
    return result


def close_for_account(cur, group_id: int, account_id: int, actor: str, why: str) -> None:
    claim = open_for_account(cur, group_id, account_id)
    if claim:
        close_claim(cur, claim, actor, why)


def account_deleted(cur, account_id: int) -> None:
    """The person erases their login. Not a dispute: the account they typed stays on the
    name, the name goes back to the host's care, and the group's log says so. Call before
    the login rows go (the log line names the person)."""
    cur.execute("SELECT * FROM name_claims WHERE account_id = ? AND status = 'approved'", (account_id,))
    for claim in [dict(r) for r in cur.fetchall()]:
        cur.execute("SELECT name FROM members WHERE id = ?", (claim["member_id"],))
        member = cur.fetchone()
        if not member:
            continue
        who = person_text(person(cur, account_id))
        lines = [
            f"Xóa tài khoản đăng nhập: {who} không còn là {member['name']}",
            f"Tài khoản nhận tiền của {member['name']} giữ nguyên, host quản lý lại",
        ]
        add_log(cur, int(claim["group_id"]), None, LOG_TITLE, now_vn_text()[:10], "Người đăng nhập", lines)
    cur.execute("DELETE FROM name_claims WHERE account_id = ?", (account_id,))


def account_merged(cur, keep: int, gone: int) -> None:
    """Two logins turned out to be one person: their claims become that person's. Where both
    had one in the same group, the kept login's stays."""
    cur.execute("SELECT * FROM name_claims WHERE account_id = ? AND status IN ('pending', 'approved')", (gone,))
    for claim in [dict(r) for r in cur.fetchall()]:
        if open_for_account(cur, int(claim["group_id"]), keep):
            close_claim(cur, claim, "SmashPay", "Gộp hai cách đăng nhập")
        else:
            cur.execute("UPDATE name_claims SET account_id = ? WHERE id = ?", (keep, claim["id"]))
    cur.execute("UPDATE name_claims SET account_id = ? WHERE account_id = ?", (keep, gone))
