"""Đợt 8.7 Nhật ký sửa tiền và khóa buổi cũ.

Every session keeps a snapshot of what its money depends on (`money_snapshots`): amounts and
people of each expense, who joined, guest prices, deposits, passes, match counts used to
share shuttles, and which transfers are marked paid. `_load_session_full` compares the
snapshot with the database each time it runs; any difference becomes a line in
`money_log` (who, when, from → to). Because every write path ends by loading the session,
and every read loads it too, no change to a session's money can skip the log: a path that
forgets to pass who did it is still logged, as "Tự tính lại".

Sessions lock LOCK_DAYS after the later of the play day and the day they were entered: the API refuses edits (423) until a host unlocks the
session for UNLOCK_HOURS with a reason. Marking transfers paid stays open (old debts are
paid late all the time) and is logged like everything else. While locked, values the app
derives from elsewhere (pass uses, match counts, a guest's gender) come from the snapshot,
so saving a match or a pass later cannot change a locked evening.
"""

import json
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Mapping, Optional

from fastapi import HTTPException

from monetization import VN_TZ, today_vn

PLAN_DAYS = 60
LOCK_DAYS = 7
UNLOCK_HOURS = 24
AUTO_ACTOR = "Tự tính lại"
SEPAY_ACTOR = "Tự động (SePay)"
LOCKED_DETAIL = (
    f"Buổi này đã khóa vì quá {LOCK_DAYS} ngày. Host mở khóa (ghi lý do) rồi mới sửa được — "
    "đánh dấu đã trả thì vẫn được."
)


def now_vn_text() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def actor_of(access: Mapping[str, Any]) -> str:
    label = " ".join(str(access.get("label") or "").split())[:40]
    role = "host" if access.get("role") == "owner" else "thành viên"
    return f"{label} ({role})" if label else ("Máy host" if role == "host" else "Máy thành viên")


def is_locked(session: Mapping[str, Any]) -> bool:
    """Locked LOCK_DAYS after the later of the play day and the day it was entered, so an
    evening typed in late can still be filled in for a week."""
    keys = session.keys()
    days = []
    for key in ("played_at", "created_at"):
        try:
            days.append(date.fromisoformat(str(session[key] or "")[:10]) if key in keys else None)
        except ValueError:
            days.append(None)
    if days[0] and days[1]:
        # Soát 22/12/2026 (A16): an evening is planned at most PLAN_DAYS ahead; a later day typed
        # in would have kept its money open for ever.
        days[0] = min(days[0], days[1] + timedelta(days=PLAN_DAYS))
    known = [d for d in days if d]
    if not known or max(known) >= today_vn() - timedelta(days=LOCK_DAYS):
        return False
    until = str(session["unlocked_until"] or "") if "unlocked_until" in session.keys() else ""
    return not (until and until > now_vn_text())


def guard_session(cur, session_id: int) -> None:
    """423 when the session is locked (old and not unlocked by a host)."""
    cur.execute("SELECT played_at, created_at, unlocked_until FROM sessions WHERE id = ?", (session_id,))
    row = cur.fetchone()
    if row and is_locked(row):
        raise HTTPException(status_code=423, detail=LOCKED_DETAIL)


def _vnd(amount: Any) -> str:
    return f"{int(amount or 0):,}".replace(",", ".") + "đ"


def money_state(cur, session_id: int, pass_uses: List[Dict[str, Any]], matches: Optional[Dict[int, int]]) -> Dict[str, Any]:
    """What the session's money depends on, in a stable JSON-friendly shape."""
    cur.execute(
        "SELECT played_at, parking_fee, guest_fee, guest_fee_female, shuttle_by_matches FROM sessions WHERE id = ?",
        (session_id,),
    )
    s = cur.fetchone()
    names: Dict[str, str] = {}
    cur.execute(
        """
        SELECT sp.member_id, m.name, m.gender, sp.is_guest, sp.payer_member_id
        FROM session_participants sp JOIN members m ON m.id = sp.member_id
        WHERE sp.session_id = ? ORDER BY sp.member_id
        """,
        (session_id,),
    )
    people = {}
    for r in cur.fetchall():
        names[str(r["member_id"])] = r["name"]
        people[str(r["member_id"])] = {"guest": int(r["is_guest"] or 0), "payer": r["payer_member_id"], "gender": r["gender"] or ""}
    cur.execute("SELECT * FROM expenses WHERE session_id = ? ORDER BY id", (session_id,))
    expenses = {}
    for e in [dict(r) for r in cur.fetchall()]:
        cur.execute("SELECT member_id FROM expense_participants WHERE expense_id = ? ORDER BY member_id", (e["id"],))
        who = [int(r["member_id"]) for r in cur.fetchall()]
        cur.execute("SELECT * FROM expense_items WHERE expense_id = ? ORDER BY id", (e["id"],))
        items = []
        for it in [dict(r) for r in cur.fetchall()]:
            cur.execute("SELECT member_id FROM expense_item_participants WHERE item_id = ? ORDER BY member_id", (it["id"],))
            items.append([it.get("item_name") or "", int(it.get("amount") or 0), it.get("pricing_mode") or "", [int(r["member_id"]) for r in cur.fetchall()]])
        expenses[str(e["id"])] = {
            "title": e.get("title") or "",
            "category": e.get("category") or "",
            "split": e.get("split_type") or "",
            "payer": e.get("payer_id"),
            "total": int(e.get("total_amount") or 0),
            "unit_fee": int(e.get("unit_fee") or 0),
            "parking_mode": e.get("parking_mode") or "",
            "who": who,
            "items": items,
        }
        if e.get("payer_id"):
            cur.execute("SELECT name FROM members WHERE id = ?", (e["payer_id"],))
            row = cur.fetchone()
            if row:
                names[str(e["payer_id"])] = row["name"]
    cur.execute(
        "SELECT from_member_id, to_member_id, amount FROM session_prepayments WHERE session_id = ? ORDER BY id",
        (session_id,),
    )
    prepay = [[int(r["from_member_id"]), int(r["to_member_id"]), int(r["amount"])] for r in cur.fetchall()]
    cur.execute("SELECT pass_id FROM session_pass_skips WHERE session_id = ? ORDER BY pass_id", (session_id,))
    skips = [int(r["pass_id"]) for r in cur.fetchall()]
    cur.execute(
        """
        SELECT st.from_member_id, st.to_member_id, st.amount, st.is_paid, mf.name AS from_name, mt.name AS to_name
        FROM settlements st JOIN members mf ON mf.id = st.from_member_id JOIN members mt ON mt.id = st.to_member_id
        WHERE st.session_id = ? ORDER BY st.from_member_id, st.to_member_id
        """,
        (session_id,),
    )
    paid, owed = {}, {}
    for r in cur.fetchall():
        (paid if int(r["is_paid"]) else owed)[f"{r['from_member_id']}>{r['to_member_id']}"] = int(r["amount"])
        names[str(r["from_member_id"])] = r["from_name"]
        names[str(r["to_member_id"])] = r["to_name"]
    for use in pass_uses or []:
        names[str(use.get("member_id"))] = use.get("from_name", "")
        names[str(use.get("to_member_id"))] = use.get("to_name", "")
    return {
        "session": {
            "played_at": s["played_at"],
            "parking_fee": int(s["parking_fee"] or 0),
            "guest_fee": int(s["guest_fee"] or 0),
            "guest_fee_female": int(s["guest_fee_female"] or 0),
            "shuttle_by_matches": int(s["shuttle_by_matches"] or 0),
        },
        "people": people,
        "expenses": expenses,
        "prepay": prepay,
        "skips": skips,
        "paid": paid,
        "owed": owed,
        "pass_uses": [dict(u) for u in (pass_uses or [])],
        "matches": {str(k): int(v) for k, v in (matches or {}).items()} if matches is not None else None,
        "names": names,
    }


def stored_state(cur, session_id: int) -> Optional[Dict[str, Any]]:
    cur.execute("SELECT data FROM money_snapshots WHERE session_id = ?", (session_id,))
    row = cur.fetchone()
    if not row:
        return None
    try:
        return json.loads(row["data"])
    except ValueError:
        return None


def frozen_states(cur, sessions: List[Mapping[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """Snapshots of the locked sessions among these (for lists that score many at once)."""
    locked = [int(s["id"]) for s in sessions if is_locked(s)]
    out: Dict[int, Dict[str, Any]] = {}
    for start in range(0, len(locked), 400):
        chunk = locked[start : start + 400]
        marks = ",".join("?" for _ in chunk)
        cur.execute(f"SELECT session_id, data FROM money_snapshots WHERE session_id IN ({marks})", chunk)
        for row in cur.fetchall():
            try:
                out[int(row["session_id"])] = json.loads(row["data"])
            except ValueError:
                pass
    return out


def frozen_matches(state: Dict[str, Any]) -> Optional[Dict[int, int]]:
    raw = state.get("matches")
    return None if raw is None else {int(k): int(v) for k, v in raw.items()}


def _comparable(state: Dict[str, Any]) -> str:
    """Names and a pass's running turn number are labels, not money: they do not count as a change."""
    body = {k: v for k, v in state.items() if k not in ("names", "pass_uses", "owed")}
    body["pass_uses"] = sorted([u.get("pass_id"), u.get("member_id"), u.get("to_member_id")] for u in state.get("pass_uses") or [])
    return json.dumps(body, sort_keys=True, ensure_ascii=False)


def describe(old: Dict[str, Any], new: Dict[str, Any]) -> List[str]:
    """Human lines for what changed, from → to, in the group's words."""
    names = {**old.get("names", {}), **new.get("names", {})}
    who = lambda mid: names.get(str(mid), f"#{mid}")  # noqa: E731
    lines: List[str] = []
    labels = {
        "played_at": "Ngày đánh",
        "parking_fee": "Phí gửi xe mặc định",
        "guest_fee": "Giá khách (nam)",
        "guest_fee_female": "Giá khách (nữ)",
    }
    os_, ns = old.get("session", {}), new.get("session", {})
    for key, label in labels.items():
        if os_.get(key) != ns.get(key):
            fmt = (lambda v: str(v)) if key == "played_at" else _vnd
            lines.append(f"{label}: {fmt(os_.get(key))} → {fmt(ns.get(key))}")
    if os_.get("shuttle_by_matches") != ns.get("shuttle_by_matches"):
        lines.append("Tiền cầu: " + ("chia theo số trận" if ns.get("shuttle_by_matches") else "chia đều như cũ"))

    op, np_ = old.get("people", {}), new.get("people", {})
    added = [who(k) for k in np_ if k not in op]
    gone = [who(k) for k in op if k not in np_]
    if added:
        lines.append("Thêm người: " + ", ".join(added))
    if gone:
        lines.append("Bỏ người: " + ", ".join(gone))
    for k in np_:
        if k in op:
            a, b = op[k], np_[k]
            if a.get("payer") != b.get("payer"):
                lines.append(f"{who(k)} trả kèm: {who(a['payer']) if a.get('payer') else 'tự trả'} → {who(b['payer']) if b.get('payer') else 'tự trả'}")
            if a.get("guest") != b.get("guest"):
                lines.append(f"{who(k)}: {'khách' if a.get('guest') else 'thành viên'} → {'khách' if b.get('guest') else 'thành viên'}")
            if a.get("gender") != b.get("gender"):
                lines.append(f"{who(k)}: đổi giới tính (giá khách nữ)")

    oe, ne = old.get("expenses", {}), new.get("expenses", {})
    for k, e in ne.items():
        title = f"“{e['title']}”"
        if k not in oe:
            amount = _vnd(e["total"]) if e["total"] else f"{len(e['items'])} món"
            payer = f" ({who(e['payer'])} ứng)" if e.get("payer") else ""
            lines.append(f"Thêm khoản chi {title}: {amount}{payer}")
            continue
        o = oe[k]
        if o["title"] != e["title"]:
            lines.append(f"Đổi tên khoản chi “{o['title']}” → {title}")
        if o["total"] != e["total"]:
            lines.append(f"{title}: {_vnd(o['total'])} → {_vnd(e['total'])}")
        if o.get("payer") != e.get("payer"):
            lines.append(f"{title} người ứng: {who(o['payer']) if o.get('payer') else '—'} → {who(e['payer']) if e.get('payer') else '—'}")
        if o["unit_fee"] != e["unit_fee"] and e["split"] == "parking":
            lines.append(f"{title} mỗi xe: {_vnd(o['unit_fee'])} → {_vnd(e['unit_fee'])}")
        if o["split"] != e["split"] or o["parking_mode"] != e["parking_mode"]:
            lines.append(f"{title}: đổi cách chia")
        plus = [who(m) for m in e["who"] if m not in o["who"]]
        minus = [who(m) for m in o["who"] if m not in e["who"]]
        if plus or minus:
            parts = ([f"+ {', '.join(plus)}"] if plus else []) + ([f"− {', '.join(minus)}"] if minus else [])
            lines.append(f"{title} chia cho: {'; '.join(parts)}")
        if o["items"] != e["items"]:
            before = {it[0]: it for it in o["items"]}
            after = {it[0]: it for it in e["items"]}
            for name, it in after.items():
                if name not in before:
                    lines.append(f"{title} thêm món {name}: {_vnd(it[1])}")
                elif before[name][1] != it[1]:
                    lines.append(f"{title} món {name}: {_vnd(before[name][1])} → {_vnd(it[1])}")
                elif before[name][3] != it[3]:
                    lines.append(f"{title} món {name}: đổi người dùng")
            for name, it in before.items():
                if name not in after:
                    lines.append(f"{title} bỏ món {name}: {_vnd(it[1])}")
    for k, o in oe.items():
        if k not in ne:
            lines.append(f"Xóa khoản chi “{o['title']}”: {_vnd(o['total']) if o['total'] else str(len(o['items'])) + ' món'}")

    for row in new.get("prepay", []):
        if row not in old.get("prepay", []):
            lines.append(f"Thêm tiền cọc trước: {who(row[0])} → {who(row[1])} {_vnd(row[2])}")
    for row in old.get("prepay", []):
        if row not in new.get("prepay", []):
            lines.append(f"Bỏ tiền cọc trước: {who(row[0])} → {who(row[1])} {_vnd(row[2])}")
    if old.get("skips") != new.get("skips"):
        lines.append("Đổi thẻ buổi: trừ / không trừ thẻ buổi này")
    uses = lambda st: sorted(f"{who(u.get('member_id'))} → {who(u.get('to_member_id'))}" for u in st.get("pass_uses", []))  # noqa: E731
    if uses(old) != uses(new):
        lines.append("Thẻ buổi dùng trong buổi: " + (", ".join(uses(new)) or "không còn"))
    if old.get("matches") != new.get("matches"):
        after = new.get("matches") or {}
        lines.append("Số trận để chia tiền cầu: " + (", ".join(f"{who(k)} {v}" for k, v in sorted(after.items(), key=lambda kv: who(kv[0]))) or "chưa có"))

    op_, np2 = old.get("paid", {}), new.get("paid", {})
    for key, amount in np2.items():
        a, b = key.split(">")
        if key not in op_:
            lines.append(f"✓ Đã trả: {who(a)} → {who(b)} {_vnd(amount)}")
        elif op_[key] != amount:
            lines.append(f"Khoản đã trả {who(a)} → {who(b)}: {_vnd(op_[key])} → {_vnd(amount)}")
    owed_now = new.get("owed") or {}
    owed_before = old.get("owed") or {}
    for key, amount in np2.items():
        # Soát tiền 20/12/2026 (A13): a paid transfer stays paid when the costs change; what is
        # left (or comes back) is a new transfer — say so next to what was already paid.
        if key not in op_:
            continue
        a, b = key.split(">")
        rest, back = owed_now.get(key), owed_now.get(f"{b}>{a}")
        if rest and owed_before.get(key) != rest:
            lines.append(f"{who(a)} → {who(b)} đã trả {_vnd(amount)}, chi phí đổi nên còn {_vnd(rest)} chưa trả")
        if back and owed_before.get(f"{b}>{a}") != back:
            lines.append(f"{who(a)} → {who(b)} đã trả {_vnd(amount)}, chi phí giảm nên {who(b)} chuyển lại {_vnd(back)}")
    for key, amount in op_.items():
        if key not in np2:
            a, b = key.split(">")
            if key in owed_now and owed_now[key] != amount:
                # The amounts moved under a paid transfer (an expense changed): say so plainly.
                lines.append(f"{who(a)} → {who(b)} đã trả {_vnd(amount)}, nay số tiền thành {_vnd(owed_now[key])} — cần đánh dấu lại")
            else:
                lines.append(f"Bỏ đánh dấu đã trả: {who(a)} → {who(b)} {_vnd(amount)}")
    return lines or ["Đổi số liệu tiền của buổi"]


def fund_line(verb: str, kind: str, name: str, amount: int, note: str = "") -> str:
    what = "nộp quỹ" if kind == "deposit" else "rút quỹ"
    tail = f" ({' '.join(str(note).split())[:60]})" if note and str(note).strip() else ""
    return f"{verb} {what}: {name} {_vnd(amount)}{tail}"


def add_log(cur, group_id: int, session_id: Optional[int], title: str, played_at: str, actor: str, lines: List[str]) -> None:
    cur.execute(
        """
        INSERT INTO money_log (group_id, session_id, session_title, played_at, at, actor, lines)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (group_id, session_id, title, str(played_at or "")[:10], now_vn_text(), actor, json.dumps(lines, ensure_ascii=False)),
    )


def log_money(cur, session: Mapping[str, Any], group_id: int, actor: Optional[str], pass_uses, matches) -> None:
    """Compare with the stored snapshot; log what changed (the first look only stores it)."""
    session_id = int(session["id"])
    new = money_state(cur, session_id, pass_uses, matches)
    old = stored_state(cur, session_id)
    text = json.dumps(new, ensure_ascii=False, sort_keys=True)
    if old is not None and _comparable(old) == _comparable(new):
        return
    cur.execute(
        "INSERT INTO money_snapshots (session_id, data) VALUES (?, ?) ON CONFLICT(session_id) DO UPDATE SET data = excluded.data",
        (session_id, text),
    )
    if old is None:
        return
    add_log(cur, group_id, session_id, session["title"], session["played_at"], actor or AUTO_ACTOR, describe(old, new))


def read_log(cur, group_id: int, session_id: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
    if session_id is None:
        cur.execute("SELECT * FROM money_log WHERE group_id = ? ORDER BY id DESC LIMIT ?", (group_id, limit))
    else:
        cur.execute("SELECT * FROM money_log WHERE group_id = ? AND session_id = ? ORDER BY id DESC LIMIT ?", (group_id, session_id, limit))
    out = []
    for r in cur.fetchall():
        try:
            lines = json.loads(r["lines"])
        except ValueError:
            lines = []
        out.append(
            {
                "id": int(r["id"]),
                "session_id": r["session_id"],
                "session_title": r["session_title"],
                "played_at": r["played_at"],
                "at": r["at"],
                "actor": r["actor"],
                "lines": lines,
            }
        )
    return out


def unlock_until() -> str:
    return (datetime.now(VN_TZ) + timedelta(hours=UNLOCK_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
