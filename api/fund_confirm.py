"""Khoản quỹ phải được người đó xác nhận (18/12/2026, mẫu Q1–Q4 chủ web duyệt).

Who writes the fund: only the treasurer's phone (the phone holding the treasurer's name in
Sổ quỹ), the Trưởng nhóm and Phó nhóm (`ensure_writer`). A deposit / withdrawal they type in
for someone counts in the balances at once but waits for that person to say it is right:
- the member's phone (the one holding that name in Sổ quỹ, `fund_viewers`) answers "Đúng" or
  "Không đúng" with the amount they really sent and a note;
- a writer then fixes the amount to what the member said ("Sửa thành …") or answers with a
  note, and the member is asked again;
- no answer in CONFIRM_DAYS days counts as right ("auto");
- an entry the writer typed in for themself is confirmed by the Trưởng nhóm (by a Phó nhóm
  when the writer is the Trưởng nhóm);
- the phone that wrote an entry never confirms it.
Nothing to confirm: the member's own "Mình đã chuyển" report, money that SePay saw arrive,
sessions paid through the fund (their amounts are in the session itself).

Pushes ("Quỹ của bạn", push_subscriptions.fund) go to the member's phone when an entry waits
for them, and to the writer's phone and the treasurer's when an entry is said to be wrong.
"""

import hashlib
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

import push_notify
import api.pay_marks as pay_marks
from api.deps import login_required_error
from database import db_cursor
from monetization import VN_TZ

CONFIRM_DAYS = 7
ROLE_LABEL = {"holder": "thủ quỹ", "leader": "Trưởng nhóm", "deputy": "Phó nhóm"}
CONFIRMER_LABEL = {"leader": "Trưởng nhóm", "deputy": "Phó nhóm"}
WRITE_DENIED = "Chỉ thủ quỹ, Trưởng nhóm và Phó nhóm ghi được quỹ. Bạn đã chuyển thì bấm “Mình đã chuyển” trong Sổ quỹ."


def now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def device_hash(key: Optional[str]) -> str:
    key = str(key or "").strip()
    return hashlib.sha256(key.encode()).hexdigest()[:16] if len(key) >= 16 else ""


def fund_member_of(cur, group_id: int, device_key: Optional[str]) -> Optional[int]:
    key = str(device_key or "")
    if len(key) < 16:
        return None
    cur.execute("SELECT member_id FROM fund_viewers WHERE group_id = ? AND device_key = ?", (group_id, key[:64]))
    row = cur.fetchone()
    return int(row["member_id"]) if row else None


def holder_id(cur, group_id: int) -> Optional[int]:
    cur.execute("SELECT holder_member_id FROM fund_settings WHERE group_id = ?", (group_id,))
    row = cur.fetchone()
    return int(row["holder_member_id"]) if row and row["holder_member_id"] is not None else None


def holder_trusted(cur, group_id: int, device_key: Optional[str], account_id: Optional[int], holder: Optional[int]) -> bool:
    """Soát tiền 20/12/2026 (B02): this phone is the treasurer's — its login holds the
    treasurer's name (approved), or the Trưởng / Phó nhóm vouched that the phone which picked
    the treasurer's name on the Sổ quỹ link is really theirs. Picking the name alone proves
    nothing: anyone could pick it before the treasurer did."""
    if holder is None:
        return False
    if account_id is not None and pay_marks.verified_member(cur, group_id, account_id) == int(holder):
        return True
    key = str(device_key or "")
    if len(key) < 16:
        return False
    cur.execute(
        "SELECT vouched_at FROM fund_viewers WHERE group_id = ? AND member_id = ? AND device_key = ?",
        (group_id, int(holder), key[:64]),
    )
    row = cur.fetchone()
    return bool(row and row["vouched_at"])


def member_device_trusted(cur, group_id: int, device_key: Optional[str], account_id: Optional[int], member_id: int) -> bool:
    """Rà 20/12/2026 (F11): the phone that picked a name on the Sổ quỹ is that person's only
    when something else says so — a QR check-in under that name (the code changes every 30 s,
    so it was at the court), the login holding the name, or the Trưởng / Phó nhóm's word."""
    if holder_trusted(cur, group_id, device_key, account_id, member_id):
        return True
    dev = device_hash(device_key)
    if not dev:
        return False
    cur.execute(
        """
        SELECT 1 FROM session_checkins c JOIN sessions s ON s.id = c.session_id
        WHERE s.group_id = ? AND c.member_id = ? AND c.device_hash = ? AND COALESCE(c.flag, '') = '' LIMIT 1
        """,
        (group_id, int(member_id), dev),
    )
    return cur.fetchone() is not None


def writer(cur, access: Dict[str, Any]) -> Dict[str, Any]:
    """Who this phone is for the fund, and whether it may write it."""
    group_id = access["group_id"]
    device = str(access.get("fund_device") or "")
    me = fund_member_of(cur, group_id, device)
    holder = holder_id(cur, group_id)
    account_id = access.get("fund_account")
    if account_id is not None and holder is not None and me is None:
        # A treasurer whose login holds the name writes from any of their phones.
        if pay_marks.verified_member(cur, group_id, account_id) == holder:
            me = holder
    is_holder = me is not None and holder is not None and me == holder and holder_trusted(cur, group_id, device, account_id, holder)
    leader = bool(access.get("is_leader"))
    owner = access.get("role") == "owner"
    label = "holder" if is_holder else "leader" if leader else "deputy" if owner else ""
    name = ""
    if me is not None:
        cur.execute("SELECT name FROM members WHERE id = ?", (me,))
        row = cur.fetchone()
        name = row["name"] if row else ""
    return {
        "me": me,
        "name": name,
        "role": label,
        "leader": leader,
        "owner": owner,
        "can_write": bool(label),
        # The phone picked the treasurer's name but nobody vouched for it yet.
        "holder_unverified": me is not None and holder is not None and me == holder and not is_holder,
        "device": device_hash(device),
    }


def ensure_writer(cur, access: Dict[str, Any], detail: str = WRITE_DENIED) -> Dict[str, Any]:
    w = writer(cur, access)
    if not w["can_write"]:
        if access.get("host_needs_login"):
            raise login_required_error()
        raise HTTPException(status_code=403, detail=detail)
    return w


def stamp_new_entry(cur, entry_id: int, member_id: int, w: Dict[str, Any]) -> str:
    """A writer typed this entry in: it now waits for its person (or for the Trưởng / Phó
    nhóm when the writer typed it in for themself). Returns confirm_by."""
    if w["me"] is not None and int(w["me"]) == int(member_id):
        confirm_by = "deputy" if w["leader"] else "leader"
    else:
        confirm_by = "member"
    cur.execute(
        """
        UPDATE fund_entries SET confirm = 'pending', confirm_by = ?, source = 'manual', added_by = ?,
            added_role = ?, added_device = ?, asked_at = ?
        WHERE id = ?
        """,
        (confirm_by, w["name"], w["role"], w["device"], now_vn(), entry_id),
    )
    return confirm_by


def sweep(cur, group_id: int) -> None:
    """No answer in CONFIRM_DAYS days: the entry counts as right (shown as such)."""
    cutoff = (datetime.now(VN_TZ) - timedelta(days=CONFIRM_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        UPDATE fund_entries SET confirm = 'auto', confirmed_at = ?
        WHERE group_id = ? AND confirm = 'pending' AND asked_at IS NOT NULL AND asked_at < ?
        """,
        (now_vn(), group_id, cutoff),
    )


def entry_fields(row: Any) -> Dict[str, Any]:
    """The confirmation part of one deposit / withdrawal row, for the app and the Sổ quỹ page."""
    keys = row.keys()

    def get(key, default=None):
        return row[key] if key in keys and row[key] is not None else default

    confirm = get("confirm", "")
    asked = get("asked_at")
    due = None
    if confirm == "pending" and asked:
        try:
            due = (datetime.strptime(asked, "%Y-%m-%d %H:%M:%S") + timedelta(days=CONFIRM_DAYS)).strftime("%Y-%m-%d")
        except ValueError:
            due = None
    return {
        "confirm": confirm,
        "confirm_by": get("confirm_by", ""),
        "confirmer": CONFIRMER_LABEL.get(get("confirm_by", ""), ""),
        "source": get("source", ""),
        "added_by": get("added_by", ""),
        "added_role": ROLE_LABEL.get(get("added_role", ""), ""),
        "asked_at": asked,
        "auto_on": due,
        "confirmed_at": get("confirmed_at"),
        "dispute_amount": get("dispute_amount"),
        "dispute_note": get("dispute_note", ""),
        "disputed_at": get("disputed_at"),
        "reply_note": get("reply_note", ""),
        "fixed_from": get("fixed_from"),
        "created_at": get("created_at"),
    }


def load_entry(cur, group_id: int, entry_id: int):
    cur.execute(
        """
        SELECT f.*, m.name AS member_name FROM fund_entries f
        LEFT JOIN members m ON m.id = f.member_id
        WHERE f.id = ? AND f.group_id = ? AND f.kind IN ('deposit', 'withdraw')
        """,
        (entry_id, group_id),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy khoản quỹ này.")
    return row


def check_answerer(
    cur,
    group_id: int,
    entry,
    device_key: Optional[str],
    access: Optional[Dict[str, Any]] = None,
    agree: bool = False,
    account_id: Optional[int] = None,
) -> None:
    """403 unless this phone is the one that should answer this entry. "Đúng" (agree) needs a
    phone known to be the person's; "Không đúng" only needs the phone holding the name."""
    if entry["confirm"] not in ("pending", "disputed"):
        raise HTTPException(status_code=409, detail="Khoản này đã được xác nhận rồi.")
    dev = device_hash(device_key)
    if dev and dev == (entry["added_device"] or ""):
        raise HTTPException(status_code=403, detail="Máy đã ghi khoản này không tự xác nhận được.")
    by = entry["confirm_by"]
    if by == "member":
        if fund_member_of(cur, group_id, device_key) != int(entry["member_id"]):
            raise HTTPException(
                status_code=403,
                detail=f"Chỉ máy của {entry['member_name'] or 'người này'} xác nhận được khoản này (máy đã chọn tên đó trong Sổ quỹ).",
            )
        if agree:
            acc = account_id if account_id is not None else (access or {}).get("fund_account")
            if not member_device_trusted(cur, group_id, device_key, acc, int(entry["member_id"])):
                name = entry["member_name"] or "người này"
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"App chưa chắc máy này là của {name}: cần một lần điểm danh QR dưới tên {name}, "
                        f"đăng nhập và nhận tên, hoặc Trưởng nhóm bấm “Đúng máy của {name}”. "
                        "Thấy khoản này sai thì vẫn bấm “Không đúng” được."
                    ),
                )
        return
    if not access:
        raise HTTPException(status_code=403, detail="Khoản này do Trưởng nhóm xác nhận trong app.")
    if by == "leader" and not access.get("is_leader"):
        raise HTTPException(status_code=403, detail="Khoản thủ quỹ tự ghi cho mình do Trưởng nhóm xác nhận.")
    # A Trưởng nhóm's other phone (same login) is still the Trưởng nhóm: it does not count.
    if by == "deputy" and (access.get("role") != "owner" or access.get("is_leader")):
        raise HTTPException(status_code=403, detail="Khoản Trưởng nhóm tự ghi cho mình do Phó nhóm xác nhận.")


def confirm_entry(cur, group_id: int, entry) -> None:
    cur.execute(
        "UPDATE fund_entries SET confirm = 'confirmed', confirmed_at = ? WHERE id = ?",
        (now_vn(), entry["id"]),
    )


def dispute_entry(cur, entry, amount: int, note: str) -> None:
    if entry["confirm"] != "pending":
        raise HTTPException(status_code=409, detail="Khoản này đang chờ thủ quỹ xem lại rồi.")
    cur.execute(
        "UPDATE fund_entries SET confirm = 'disputed', dispute_amount = ?, dispute_note = ?, disputed_at = ? WHERE id = ?",
        (int(amount), " ".join(str(note or "").split())[:160], now_vn(), entry["id"]),
    )


def todo(cur, access: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What waits for this phone: entries to confirm, entries said to be wrong (writers)."""
    group_id = access["group_id"]
    sweep(cur, group_id)
    w = writer(cur, access)
    cur.execute(
        """
        SELECT f.*, m.name AS member_name FROM fund_entries f
        LEFT JOIN members m ON m.id = f.member_id
        WHERE f.group_id = ? AND f.confirm IN ('pending', 'disputed') AND f.kind IN ('deposit', 'withdraw')
        ORDER BY f.id ASC
        """,
        (group_id,),
    )
    items: List[Dict[str, Any]] = []
    for r in cur.fetchall():
        mine = w["device"] and w["device"] == (r["added_device"] or "")
        kind = None
        if r["confirm"] == "pending" and not mine:
            by = r["confirm_by"]
            if by == "member" and w["me"] is not None and int(r["member_id"]) == int(w["me"]):
                kind = "confirm"
            elif by == "leader" and w["leader"]:
                kind = "confirm"
            elif by == "deputy" and w["owner"] and not w["leader"]:
                kind = "confirm"
        elif r["confirm"] == "disputed" and w["can_write"]:
            kind = "dispute"
        if not kind:
            continue
        items.append(
            {
                "todo": kind,
                "id": int(r["id"]),
                "type": r["kind"],
                "member_id": int(r["member_id"]),
                "member_name": r["member_name"] or "",
                "amount": abs(int(r["amount"])),
                "entry_date": r["entry_date"],
                "note": r["note"] or "",
                # False: "Đúng" would be refused (check_answerer) — the sheet says what is missing.
                "can_agree": kind != "confirm"
                or r["confirm_by"] != "member"
                or member_device_trusted(cur, group_id, access.get("fund_device"), access.get("fund_account"), int(r["member_id"])),
                **entry_fields(r),
            }
        )
    return items


# ---------- Pushes ----------


def _send_all(subs: List[Dict[str, Any]], message: Dict[str, Any]) -> int:
    from api.routes_push import _after_send

    sent = 0
    for sub in subs:
        result = push_notify.send(sub, message, ttl=3 * 24 * 3600, urgency="normal")
        _after_send(sub, result, None)
        sent += result == "ok"
    return sent


def _vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "đ"


def _day(iso: str) -> str:
    try:
        d = datetime.strptime(str(iso)[:10], "%Y-%m-%d")
        return f"{d.day:02d}/{d.month:02d}"
    except ValueError:
        return ""


def _host_phones(cur, group_id: int, leader: bool) -> List[str]:
    """access_tokens.device_key of the Trưởng nhóm's phones (leader=True: the leader row, and
    any other host phone logged in to the same account — the leader follows the login) or of
    the Phó nhóm phones (the other host phones)."""
    cur.execute(
        "SELECT device_key, is_leader, account_id FROM access_tokens WHERE group_id = ? AND status = 'active' AND role = 'owner'",
        (group_id,),
    )
    rows = cur.fetchall()
    accounts = {r["account_id"] for r in rows if int(r["is_leader"] or 0) == 1 and r["account_id"]}
    leads = [r for r in rows if int(r["is_leader"] or 0) == 1 or (r["account_id"] and r["account_id"] in accounts)]
    keys = {r["device_key"] for r in (leads if leader else [r for r in rows if r not in leads])}
    return sorted(k for k in keys if k)


def notify(group_id: int, entry_id: int, event: str) -> int:
    """event "ask": the entry waits for its member (new, fixed, or answered with a note);
    "dispute": the member said it is wrong. Runs after the reply (BackgroundTasks)."""
    if not push_notify.enabled():
        return 0
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT f.*, m.name AS member_name FROM fund_entries f LEFT JOIN members m ON m.id = f.member_id
            WHERE f.id = ? AND f.group_id = ?
            """,
            (entry_id, group_id),
        )
        e = cur.fetchone()
        if not e:
            return 0
        targets: List[str] = []
        phones: List[str] = []  # access_tokens.device_key (push_subscriptions.token_device)
        if event == "ask" and e["confirm"] == "pending" and e["confirm_by"] in ("leader", "deputy"):
            # The treasurer wrote for themself (or the Trưởng nhóm did): the Trưởng nhóm's phones
            # are asked (the Phó nhóm phones when the Trưởng nhóm wrote it).
            phones = _host_phones(cur, group_id, leader=e["confirm_by"] == "leader")
            who = e["added_by"] or ROLE_LABEL.get(e["added_role"], "Thủ quỹ").capitalize()
            role = ROLE_LABEL.get(e["added_role"], "")
            what = "nộp quỹ" if e["kind"] == "deposit" else "rút quỹ"
            if e["fixed_from"] is not None and not e["reply_note"]:
                body = f"{who} đã sửa khoản {what} của mình thành {_vnd(abs(e['amount']))}. Bạn xác nhận giúp nhé."
            elif e["reply_note"]:
                body = f"{who} trả lời khoản {what} {_vnd(abs(e['amount']))}: “{e['reply_note'][:80]}”"
            else:
                body = f"{who}{f' ({role})' if role else ''} tự ghi {what} {_vnd(abs(e['amount']))} cho mình ({_day(e['entry_date'])}). Bạn xác nhận giúp nhé."
        elif event == "ask":
            if e["confirm"] != "pending" or e["confirm_by"] != "member":
                return 0
            cur.execute("SELECT device_key FROM fund_viewers WHERE group_id = ? AND member_id = ?", (group_id, e["member_id"]))
            targets = [device_hash(r["device_key"]) for r in cur.fetchall()]
            who = e["added_by"] or ROLE_LABEL.get(e["added_role"], "Thủ quỹ").capitalize()
            what = "nộp quỹ" if e["kind"] == "deposit" else "rút quỹ"
            if e["fixed_from"] is not None and not e["reply_note"]:
                body = f"{who} đã sửa khoản {what} thành {_vnd(abs(e['amount']))} theo lời bạn. Đúng chưa?"
            elif e["reply_note"]:
                body = f"{who} trả lời khoản {what} {_vnd(abs(e['amount']))}: “{e['reply_note'][:80]}”"
            else:
                body = f"{who} ghi bạn {what} {_vnd(abs(e['amount']))} ({_day(e['entry_date'])}). Đúng không?"
            targets = [t for t in targets if t and t != (e["added_device"] or "")]
        elif event == "dispute":
            if e["confirm"] != "disputed":
                return 0
            targets = [e["added_device"] or ""]
            holder = holder_id(cur, group_id)
            if holder is not None:
                cur.execute("SELECT device_key FROM fund_viewers WHERE group_id = ? AND member_id = ?", (group_id, holder))
                targets += [device_hash(r["device_key"]) for r in cur.fetchall()]
            amount = e["dispute_amount"]
            said = "chưa chuyển" if not amount else f"đã chuyển {_vnd(amount)}"
            body = f"{e['member_name'] or 'Một bạn'} báo khoản quỹ {_day(e['entry_date'])} chưa đúng: {said}."
        else:
            return 0
        targets = sorted({t for t in targets if t})
        if phones:
            # Never the phone that wrote it, even when it is a host phone itself.
            marks = ",".join("?" for _ in phones)
            cur.execute(
                f"SELECT * FROM push_subscriptions WHERE group_id = ? AND fund = 1 AND token_device IN ({marks}) AND device_hash != ?",
                (group_id, *phones, e["added_device"] or ""),
            )
        elif targets:
            marks = ",".join("?" for _ in targets)
            cur.execute(
                f"SELECT * FROM push_subscriptions WHERE group_id = ? AND fund = 1 AND device_hash IN ({marks})",
                (group_id, *targets),
            )
        else:
            return 0
        subs = [dict(r) for r in cur.fetchall()]
    message = {
        "title": "Quỹ nhóm",
        "body": body,
        "tag": f"fund-{entry_id}",
        "url": f"/?{'quyxn' if event == 'ask' else 'quysua'}={entry_id}&g={group_id}",
    }
    return _send_all(subs, message)


def notify_sepay(group_id: int, entry_id: int) -> int:
    """T5 (19/12/2026): money for the fund came in through SePay. The bank already told the
    amount, so nobody is asked to confirm — the treasurer and the payer are just told (only the
    phones that turned on "Quỹ của bạn"). No link but the app's own page, no ad."""
    if not push_notify.enabled():
        return 0
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT f.*, m.name AS member_name FROM fund_entries f LEFT JOIN members m ON m.id = f.member_id
            WHERE f.id = ? AND f.group_id = ? AND f.source = 'sepay'
            """,
            (entry_id, group_id),
        )
        e = cur.fetchone()
        if not e or e["member_id"] is None:
            return 0

        def subs_for(member_id: Optional[int]) -> List[Dict[str, Any]]:
            if member_id is None:
                return []
            cur.execute("SELECT device_key FROM fund_viewers WHERE group_id = ? AND member_id = ?", (group_id, member_id))
            hashes = sorted({device_hash(r["device_key"]) for r in cur.fetchall()} - {""})
            if not hashes:
                return []
            marks = ",".join("?" for _ in hashes)
            cur.execute(f"SELECT * FROM push_subscriptions WHERE group_id = ? AND fund = 1 AND device_hash IN ({marks})", (group_id, *hashes))
            return [dict(r) for r in cur.fetchall()]

        holder = holder_id(cur, group_id)
        payer = subs_for(int(e["member_id"]))
        to_holder = subs_for(holder) if holder is not None and int(holder) != int(e["member_id"]) else []
        cur.execute("SELECT COALESCE(SUM(amount), 0) AS n FROM fund_entries WHERE group_id = ? AND member_id = ?", (group_id, e["member_id"]))
        balance = int(cur.fetchone()["n"] or 0)
    name = e["member_name"] or "Một bạn"
    amount = _vnd(abs(int(e["amount"] or 0)))
    url = f"/?quysua={entry_id}&g={group_id}"
    sent = 0
    if to_holder:
        sent += _send_all(to_holder, {"title": "Quỹ nhóm", "body": f"Tiền về qua SePay: {name} nộp quỹ {amount}. App đã tự ghi vào quỹ.", "tag": f"fund-sepay-{entry_id}", "url": url})
    if payer:
        left = f"Số dư quỹ của bạn: {_vnd(balance)}." if balance >= 0 else f"Bạn còn thiếu quỹ {_vnd(-balance)}."
        sent += _send_all(payer, {"title": "Quỹ nhóm", "body": f"Quỹ đã nhận {amount} của bạn. {left}", "tag": f"fund-sepay-{entry_id}", "url": url})
    return sent
