"""Group fund (Quỹ nhóm): members pay into a fund, each session is taken out of it.

Bookkeeping (see database._ensure_fund_tables): every row is a signed amount.
- deposit / withdraw: a member hands money to / gets money back from the fund holder.
- a session paid through the fund: each member's balance moves by what the session's
  split says (paid - share, after pay chains). The holder (thủ quỹ) is assumed to pay
  out of the fund's cash, so their own payments are not credited to them; instead one
  cash row (member_id NULL) records that the cash went down by that much.
The cash therefore always equals the sum of all member balances.
"""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

import fund_outlook
from api import fund_confirm
from api.deps import ensure_leader, login_account_id, require_access
from api.ledger import _load_session_full
from api.paycodes import fund_codes
from api.routes_pro import _selling
from api.schemas import FundDisputeIn, FundEntryIn, FundFixIn, FundPickIn, FundReplyIn, FundSettingsIn
from api.money_log import actor_of, add_log, fund_line
from database import db_cursor
from monetization import VN_TZ, pro_is_active, pro_settings, record_monetization_event, today_vn

router = APIRouter()

HISTORY_LIMIT = 60


# ---------- Access ----------


def _fund_access(access: Dict[str, Any]) -> Dict[str, bool]:
    pro = pro_settings()
    pro_only = bool(pro.get("fund_pro_only")) and _selling(pro)
    can_edit = (not pro_only) or pro_is_active(access.get("plan"), access.get("pro_until"))
    return {"pro_only": pro_only, "can_edit": can_edit}


def _require_edit(access: Dict[str, Any]) -> None:
    if not _fund_access(access)["can_edit"]:
        raise HTTPException(
            status_code=402,
            detail="Quỹ nhóm dành cho nhóm PRO. Trưởng nhóm nâng cấp ở thẻ ⭐ PRO trong tab Thành viên (có dùng thử).",
        )


def _member(cur, member_id: int, group_id: int):
    cur.execute(
        "SELECT id, name, is_active, bank_id, account_no, account_name FROM members WHERE id = ? AND group_id = ?",
        (member_id, group_id),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Thành viên không thuộc nhóm này.")
    return row


def _settings(cur, group_id: int) -> Dict[str, Any]:
    cur.execute("SELECT holder_member_id, monthly_amount FROM fund_settings WHERE group_id = ?", (group_id,))
    row = cur.fetchone()
    if not row:
        return {"holder_member_id": None, "monthly_amount": 0}
    return {"holder_member_id": row["holder_member_id"], "monthly_amount": int(row["monthly_amount"] or 0)}


def _link_info(cur, group_id: int) -> Dict[str, Any]:
    """Sổ quỹ link (routes_fund_link): the link, who opened their own fund, and the
    "Mình đã chuyển" reports waiting for the holder."""
    cur.execute("SELECT share_token FROM fund_settings WHERE group_id = ?", (group_id,))
    row = cur.fetchone()
    cur.execute("SELECT member_id, claimed_at, vouched_at FROM fund_viewers WHERE group_id = ?", (group_id,))
    rows = cur.fetchall()
    viewers = {int(r["member_id"]): r["claimed_at"] for r in rows}
    vouched = {int(r["member_id"]) for r in rows if r["vouched_at"]}
    cur.execute(
        """
        SELECT c.id, c.member_id, c.amount, c.created_at, m.name FROM fund_claims c
        JOIN members m ON m.id = c.member_id
        WHERE c.group_id = ? AND c.status = 'pending' ORDER BY c.id ASC
        """,
        (group_id,),
    )
    claims = [dict(r) for r in cur.fetchall()]
    return {"share_token": row["share_token"] if row else None, "viewers": viewers, "vouched": vouched, "claims": claims}


# ---------- Session plan ----------


def _chain_root(by_id: Dict[int, Dict[str, Any]], member_id: int) -> int:
    """Whose balance absorbed this member's (calculator._resolve_joint_payments)."""
    links: Dict[int, int] = {}
    for mid, info in by_id.items():
        payer = info.get("payer_member_id")
        if payer is None or info.get("couple_cycle"):
            continue
        payer = int(payer)
        if payer in by_id and payer != mid and not by_id[payer].get("couple_cycle"):
            links[mid] = payer
    seen = set()
    cur = member_id
    while cur in links and cur not in seen:
        seen.add(cur)
        cur = links[cur]
    return cur


def _through_fund(full: Dict[str, Any]) -> set:
    """Transfers of this evening that "Trừ quỹ" marked paid (not paid by hand)."""
    try:
        return {int(i) for i in json.loads((full.get("session") or {}).get("fund_marked_ids") or "[]")}
    except (TypeError, ValueError):
        return set()


def session_fund_plan(full: Dict[str, Any], holder_id: Optional[int]) -> Tuple[Dict[int, int], int, bool]:
    """(balance change per member, cash change, balanced) for paying this session from the fund."""
    by_id = {int(m["member_id"]): m for m in full["summary"]["member_summaries"]}
    changes = {mid: int(m["net"]) for mid, m in by_id.items()}
    balanced = sum(changes.values()) == 0
    cash = 0
    if holder_id is not None and int(holder_id) in by_id:
        paid = int(by_id[int(holder_id)]["paid"] or 0)
        if paid:
            changes[_chain_root(by_id, int(holder_id))] -= paid
            cash = -paid
        # Deposits (cọc giữ chỗ) the holder collected went into the fund's cash, not
        # out of the holder's own balance.
        received = int(by_id[int(holder_id)].get("prepaid_in") or 0)
        if received:
            changes[int(holder_id)] += received
            cash += received
    # 21/12/2026: transfers already paid by hand are done. Charging the fund for the whole share
    # took Minh's 100.000đ twice (once by bank transfer, once from his balance). What went to or
    # from the treasurer moved the fund's cash, like what the treasurer fronted.
    through_fund = _through_fund(full)
    holder = int(holder_id) if holder_id is not None else None
    for s in full.get("settlements") or []:
        if not int(s["is_paid"] or 0) or int(s["id"]) in through_fund:
            continue
        amount, src, dst = int(s["amount"] or 0), int(s["from_member_id"]), int(s["to_member_id"])
        if src == holder:
            cash -= amount
        else:
            changes[src] = changes.get(src, 0) + amount
        if dst == holder:
            cash += amount
        else:
            changes[dst] = changes.get(dst, 0) - amount
    return {mid: c for mid, c in changes.items() if c}, cash, balanced


def _paid_by_hand(full: Dict[str, Any]) -> int:
    """How many transfers of this evening were paid outside the fund."""
    through_fund = _through_fund(full)
    return sum(1 for s in full.get("settlements") or [] if int(s["is_paid"] or 0) and int(s["id"]) not in through_fund)


def _stored_session_rows(cur, session_id: int) -> Tuple[Dict[int, int], int]:
    cur.execute("SELECT member_id, amount FROM fund_entries WHERE session_id = ?", (session_id,))
    members: Dict[int, int] = {}
    cash = 0
    for row in cur.fetchall():
        if row["member_id"] is None:
            cash += int(row["amount"])
        else:
            members[int(row["member_id"])] = members.get(int(row["member_id"]), 0) + int(row["amount"])
    return members, cash


def _group_has_fund(cur, group_id: int) -> bool:
    cur.execute("SELECT 1 FROM fund_entries WHERE group_id = ? LIMIT 1", (group_id,))
    if cur.fetchone():
        return True
    return _settings(cur, group_id)["holder_member_id"] is not None


def _session_status(cur, full: Dict[str, Any], access: Dict[str, Any]) -> Dict[str, Any]:
    group_id = access["group_id"]
    session = full["session"]
    settings = _settings(cur, group_id)
    holder_id = settings["holder_member_id"]
    changes, cash, balanced = session_fund_plan(full, holder_id)
    stored, stored_cash = _stored_session_rows(cur, int(session["id"]))
    applied = bool(session.get("fund_applied_at"))
    names = {int(m["member_id"]): m["name"] for m in full["summary"]["member_summaries"]}
    holder = None
    if holder_id is not None:
        cur.execute("SELECT id, name FROM members WHERE id = ?", (holder_id,))
        row = cur.fetchone()
        holder = {"member_id": int(row["id"]), "name": row["name"]} if row else None
    return {
        "session_id": int(session["id"]),
        "has_fund": _group_has_fund(cur, group_id),
        "applied": applied,
        "applied_at": session.get("fund_applied_at"),
        "outdated": applied and (stored != changes or stored_cash != cash),
        "balanced": balanced,
        "paid_by_hand": _paid_by_hand(full),
        "holder": holder,
        "cash_change": cash,
        "changes": [
            {"member_id": mid, "name": names.get(mid, ""), "change": change}
            for mid, change in sorted(changes.items(), key=lambda kv: (kv[1], names.get(kv[0], "")))
        ],
        **_fund_access(access),
        "can_write": fund_confirm.writer(cur, access)["can_write"],
    }


# ---------- Overview ----------


def _recent_session_changes(cur, group_id: int) -> List[Dict[int, int]]:
    """Member balance changes of the latest fund sessions, newest first (fund_outlook)."""
    cur.execute(
        """
        SELECT session_id FROM fund_entries
        WHERE group_id = ? AND session_id IS NOT NULL
        GROUP BY session_id
        ORDER BY MIN(entry_date) DESC, session_id DESC
        LIMIT ?
        """,
        (group_id, fund_outlook.RECENT_SESSIONS),
    )
    ids = [int(r["session_id"]) for r in cur.fetchall()]
    if not ids:
        return []
    marks = ",".join("?" for _ in ids)
    cur.execute(
        f"""
        SELECT session_id, member_id, SUM(amount) AS change FROM fund_entries
        WHERE session_id IN ({marks}) AND member_id IS NOT NULL
        GROUP BY session_id, member_id
        """,
        ids,
    )
    by_session: Dict[int, Dict[int, int]] = {sid: {} for sid in ids}
    for r in cur.fetchall():
        by_session[int(r["session_id"])][int(r["member_id"])] = int(r["change"] or 0)
    return [by_session[sid] for sid in ids]


def fund_access(request: Request, access: Dict[str, Any] = Depends(require_access)) -> Dict[str, Any]:
    """require_access plus the phone's own key (X-Device-Key), which says whose balance a
    member phone may see (the same key the Sổ quỹ link page uses)."""
    return {
        **access,
        "fund_device": str(request.headers.get("X-Device-Key") or "")[:64],
        # B02: a treasurer whose login holds the name is the treasurer on any of their phones.
        "fund_account": login_account_id(request),
    }


def device_member(cur, group_id: int, device_key: Optional[str]) -> Optional[int]:
    key = str(device_key or "")
    if len(key) < 16:
        return None
    cur.execute("SELECT member_id FROM fund_viewers WHERE group_id = ? AND device_key = ?", (group_id, key[:64]))
    row = cur.fetchone()
    return int(row["member_id"]) if row else None


def claim_name(cur, group_id: int, member_id: int, device_key: str) -> bool:
    """One name per phone, one phone per name (Sổ quỹ). True when a new claim was written."""
    mine = device_member(cur, group_id, device_key)
    if mine is not None and mine != member_id:
        raise HTTPException(
            status_code=409,
            detail="Máy này đã mở sổ quỹ của một người khác. Mỗi máy chỉ xem được 1 người — chọn nhầm thì nhờ thủ quỹ bấm “Mở lại”.",
        )
    if mine is not None:
        return False
    cur.execute("SELECT name FROM members WHERE id = ? AND group_id = ? AND is_active = 1", (member_id, group_id))
    member = cur.fetchone()
    if not member:
        raise HTTPException(status_code=400, detail="Tên này không có trong nhóm.")
    cur.execute("SELECT 1 FROM fund_viewers WHERE group_id = ? AND member_id = ?", (group_id, member_id))
    if cur.fetchone():
        raise HTTPException(
            status_code=409,
            detail=f"Sổ quỹ của {member['name']} đã được mở trên một máy khác. Nếu không phải bạn mở, nhờ thủ quỹ bấm “Mở lại”.",
        )
    now = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "INSERT INTO fund_viewers (group_id, member_id, device_key, claimed_at, last_seen_at) VALUES (?, ?, ?, ?, ?)",
        (group_id, member_id, device_key, now, now),
    )
    return True


def _private_view(cur, access: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
    """8.1: a member phone sees the fund total and its own balance only; hosts and the
    holder's own phone see everyone. A phone that has not said who it is gets the names
    (no money) to pick from."""
    if access.get("role") == "owner" or not data.get("has_fund"):
        return data
    group_id = access["group_id"]
    me = device_member(cur, group_id, access.get("fund_device"))
    holder = data.get("holder")
    if holder and fund_confirm.writer(cur, access)["role"] == "holder":
        # B02: only the treasurer's phone that was vouched for (or whose login holds the
        # name) sees everyone's balance — not any phone that picked the treasurer's name.
        return {**data, "me": int(holder["member_id"])}
    cur.execute("SELECT member_id FROM fund_viewers WHERE group_id = ?", (group_id,))
    taken = {int(r["member_id"]) for r in cur.fetchall()}
    names = [
        {"member_id": m["member_id"], "name": m["name"], "taken": m["member_id"] in taken and m["member_id"] != me}
        for m in data["members"]
        if m.get("is_active")
    ]
    outlook = dict(data.get("outlook") or {})
    if isinstance(outlook.get("members"), dict):
        outlook["members"] = {k: v for k, v in outlook["members"].items() if me is not None and int(k) == me}
    return {
        **data,
        "members": [m for m in data["members"] if me is not None and m["member_id"] == me],
        "names": names,
        "history": _my_history(cur, group_id, me, data["history"]),
        "claims": [],
        "pay_codes": {k: v for k, v in (data.get("pay_codes") or {}).items() if me is not None and int(k) == me},
        "private_view": True,
        "me": me,
    }


def _my_history(cur, group_id: int, me: Optional[int], history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Mẫu Q4: a member's own deposits / withdrawals and what each fund session took from (or
    gave back to) them, newest first."""
    if me is None:
        return []
    mine = [h for h in history if h.get("member_id") == me]
    cur.execute(
        """
        SELECT f.session_id, s.title, MIN(f.entry_date) AS entry_date, SUM(f.amount) AS amount
        FROM fund_entries f JOIN sessions s ON s.id = f.session_id
        WHERE f.group_id = ? AND f.member_id = ? AND f.session_id IS NOT NULL
        GROUP BY f.session_id
        ORDER BY entry_date DESC, f.session_id DESC
        LIMIT ?
        """,
        (group_id, me, HISTORY_LIMIT),
    )
    mine += [
        {"type": "session_me", "session_id": int(r["session_id"]), "title": r["title"], "entry_date": r["entry_date"], "amount": int(r["amount"] or 0)}
        for r in cur.fetchall()
    ]
    mine.sort(key=lambda h: (str(h.get("entry_date") or ""), int(h.get("id") or 0)), reverse=True)
    return mine[:HISTORY_LIMIT]


def _overview(cur, access: Dict[str, Any]) -> Dict[str, Any]:
    data = _private_view(cur, access, _full_overview(cur, access))
    w = fund_confirm.writer(cur, access)
    # 18/12/2026 (Q1–Q4): only the treasurer's phone, the Trưởng and Phó nhóm write the fund;
    # `todo` = entries waiting for this phone (confirm) or for a writer (said to be wrong).
    return {
        **data,
        "me": w["me"],
        "can_write": w["can_write"],
        "writer_role": w["role"],
        "holder_unverified": w["holder_unverified"],
        "todo": fund_confirm.todo(cur, access) if data.get("has_fund") else [],
        "confirm_days": fund_confirm.CONFIRM_DAYS,
    }


def _full_overview(cur, access: Dict[str, Any]) -> Dict[str, Any]:
    group_id = access["group_id"]
    settings = _settings(cur, group_id)
    cur.execute(
        "SELECT id, name, is_active, bank_id, account_no, account_name FROM members WHERE group_id = ? ORDER BY name COLLATE NOCASE",
        (group_id,),
    )
    members = {int(r["id"]): dict(r) for r in cur.fetchall()}
    cur.execute(
        """
        SELECT member_id, SUM(amount) AS balance,
               MAX(CASE WHEN kind = 'deposit' THEN entry_date END) AS last_deposit,
               SUM(CASE WHEN kind = 'deposit' THEN amount ELSE 0 END) AS deposited
        FROM fund_entries
        WHERE group_id = ? AND member_id IS NOT NULL
        GROUP BY member_id
        """,
        (group_id,),
    )
    sums = {int(r["member_id"]): dict(r) for r in cur.fetchall()}
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS cash, COUNT(*) AS n FROM fund_entries WHERE group_id = ? AND (member_id IS NULL OR kind IN ('deposit', 'withdraw'))",
        (group_id,),
    )
    cash_row = cur.fetchone()

    rows: List[Dict[str, Any]] = []
    for mid, m in members.items():
        info = sums.get(mid, {})
        balance = int(info.get("balance") or 0)
        if not int(m["is_active"]) and not balance and mid not in sums:
            continue
        rows.append(
            {
                "member_id": mid,
                "name": m["name"],
                "is_active": int(m["is_active"]),
                "balance": balance,
                "deposited": int(info.get("deposited") or 0),
                "last_deposit": info.get("last_deposit"),
            }
        )
    rows.sort(key=lambda r: (r["balance"], r["name"].casefold()))

    fund_confirm.sweep(cur, group_id)
    cur.execute(
        """
        SELECT f.*, m.name AS member_name
        FROM fund_entries f
        LEFT JOIN members m ON m.id = f.member_id
        WHERE f.group_id = ? AND f.kind IN ('deposit', 'withdraw')
        ORDER BY f.entry_date DESC, f.id DESC
        LIMIT ?
        """,
        (group_id, HISTORY_LIMIT),
    )
    history = [
        {
            "type": r["kind"],
            "id": int(r["id"]),
            "member_id": r["member_id"],
            "member_name": r["member_name"] or "",
            "amount": abs(int(r["amount"])),
            "note": r["note"],
            "entry_date": r["entry_date"],
            "sort": f"{r['entry_date']} {r['created_at']}",
            **fund_confirm.entry_fields(r),
        }
        for r in cur.fetchall()
    ]
    cur.execute(
        """
        SELECT f.session_id, s.title, MIN(f.entry_date) AS entry_date, MAX(f.created_at) AS created_at,
               SUM(CASE WHEN f.member_id IS NULL THEN f.amount ELSE 0 END) AS cash,
               SUM(CASE WHEN f.member_id IS NOT NULL AND f.amount < 0 THEN -f.amount ELSE 0 END) AS charged,
               SUM(CASE WHEN f.member_id IS NOT NULL AND f.amount > 0 THEN f.amount ELSE 0 END) AS credited,
               SUM(CASE WHEN f.member_id IS NOT NULL THEN 1 ELSE 0 END) AS people
        FROM fund_entries f
        JOIN sessions s ON s.id = f.session_id
        WHERE f.group_id = ? AND f.session_id IS NOT NULL
        GROUP BY f.session_id
        ORDER BY entry_date DESC, f.session_id DESC
        LIMIT ?
        """,
        (group_id, HISTORY_LIMIT),
    )
    history += [
        {
            "type": "session",
            "session_id": int(r["session_id"]),
            "title": r["title"],
            "entry_date": r["entry_date"],
            "cash": int(r["cash"] or 0),
            "charged": int(r["charged"] or 0),
            "credited": int(r["credited"] or 0),
            "people": int(r["people"] or 0),
            "sort": f"{r['entry_date']} {r['created_at']}",
        }
        for r in cur.fetchall()
    ]
    history.sort(key=lambda h: h["sort"], reverse=True)
    for item in history:
        item.pop("sort", None)

    cash = int(cash_row["cash"] or 0)
    forecast = fund_outlook.outlook(
        cash,
        {r["member_id"]: r["balance"] for r in rows},
        _recent_session_changes(cur, group_id),
        settings["monthly_amount"],
        active=[r["member_id"] for r in rows if r["is_active"]],
    )
    link = _link_info(cur, group_id)
    for r in rows:
        r.update(forecast["members"].get(r["member_id"], {}))
        r["viewed_at"] = link["viewers"].get(r["member_id"])
        r["vouched"] = r["member_id"] in link["vouched"]
    forecast.pop("members")

    holder = None
    if settings["holder_member_id"] is not None and int(settings["holder_member_id"]) in members:
        h = members[int(settings["holder_member_id"])]
        holder = {
            "member_id": int(h["id"]),
            "name": h["name"],
            "bank_id": h["bank_id"] or "",
            "account_no": h["account_no"] or "",
            "account_name": h["account_name"] or "",
        }
    return {
        "has_fund": int(cash_row["n"] or 0) > 0 or holder is not None or bool(sums),
        "cash": cash,
        "holder": holder,
        "monthly_amount": settings["monthly_amount"],
        "members": rows,
        "owing": sum(1 for r in rows if r["balance"] < 0),
        "running_low": sum(1 for r in rows if r.get("status") == "low"),
        "outlook": forecast,
        "history": history[:HISTORY_LIMIT],
        "share_token": link["share_token"],
        "claims": link["claims"],
        "pay_codes": fund_codes(cur, group_id, holder["member_id"] if holder else None, [r["member_id"] for r in rows if r["is_active"]]),
        **_fund_access(access),
    }


@router.post("/api/fund/me")
def pick_my_name(payload: FundPickIn, access: Dict[str, Any] = Depends(fund_access)):
    """A member phone in the app says whose balance it is (same rule as the Sổ quỹ link)."""
    with db_cursor() as cur:
        if claim_name(cur, access["group_id"], payload.member_id, payload.device_key):
            record_monetization_event(cur, "fund_link", "claim_app", group_id=access["group_id"])
        return _overview(cur, {**access, "fund_device": payload.device_key})


@router.get("/api/fund")
def get_fund(access: Dict[str, Any] = Depends(fund_access)):
    with db_cursor() as cur:
        return _overview(cur, access)


@router.put("/api/fund/settings")
def update_fund_settings(payload: FundSettingsIn, access: Dict[str, Any] = Depends(fund_access)):
    _require_edit(access)
    group_id = access["group_id"]
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access)
        new_holder = _member(cur, payload.holder_member_id, group_id) if payload.holder_member_id is not None else None
        cur.execute(
            "SELECT s.holder_member_id, m.name FROM fund_settings s LEFT JOIN members m ON m.id = s.holder_member_id WHERE s.group_id = ?",
            (group_id,),
        )
        saved = cur.fetchone()
        old_holder = saved["holder_member_id"] if saved else None
        if payload.holder_member_id != old_holder:
            # Fund payments are addressed to the holder's account: whoever picks the holder
            # picks where everyone's money goes.
            ensure_leader(access, "Chỉ Trưởng nhóm chọn hoặc đổi thủ quỹ — tiền nộp quỹ chuyển vào tài khoản thủ quỹ.")
            add_log(
                cur,
                group_id,
                None,
                "Quỹ nhóm",
                today_vn().isoformat(),
                actor_of(access),
                [f"Đổi thủ quỹ: {(saved['name'] if saved and saved['name'] else 'chưa có')} → {(new_holder['name'] if new_holder else 'không có')}"],
            )
        cur.execute(
            """
            INSERT INTO fund_settings (group_id, holder_member_id, monthly_amount, updated_at)
            VALUES (?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(group_id) DO UPDATE SET
                holder_member_id = excluded.holder_member_id,
                monthly_amount = excluded.monthly_amount,
                updated_at = excluded.updated_at
            """,
            (group_id, payload.holder_member_id, payload.monthly_amount),
        )
        return _overview(cur, access)


@router.post("/api/fund/entries", status_code=201)
def add_fund_entry(payload: FundEntryIn, background: BackgroundTasks, access: Dict[str, Any] = Depends(fund_access)):
    _require_edit(access)
    group_id = access["group_id"]
    with db_cursor() as cur:
        w = fund_confirm.ensure_writer(cur, access)
        person = _member(cur, payload.member_id, group_id)
        _check_entry(cur, group_id, payload, person["name"])
        amount = payload.amount if payload.kind == "deposit" else -payload.amount
        cur.execute(
            """
            INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                group_id,
                payload.member_id,
                payload.kind,
                amount,
                payload.note.strip(),
                payload.entry_date or today_vn().isoformat(),
            ),
        )
        entry_id = int(cur.lastrowid)
        fund_confirm.stamp_new_entry(cur, entry_id, payload.member_id, w)
        background.add_task(fund_confirm.notify, group_id, entry_id, "ask")
        record_monetization_event(cur, "fund_entry", payload.kind, group_id=group_id)
        add_log(cur, group_id, None, "Quỹ nhóm", payload.entry_date or today_vn().isoformat(), actor_of(access), [fund_line("Ghi", payload.kind, person["name"], payload.amount, payload.note)])
        return _overview(cur, access)


def _check_entry(cur, group_id: int, payload: FundEntryIn, name: str) -> None:
    """Soát 22/12/2026 (B10): a day that has not come, or taking out more than there is. Paying a
    person back their own balance stays possible when the treasurer has fronted the money."""
    if payload.entry_date:
        try:
            day = date.fromisoformat(payload.entry_date)
        except ValueError:
            day = None
        # One day of slack: the phone's clock may be ahead of Vietnam's date.
        if day is None or not date(2000, 1, 1) <= day <= today_vn() + timedelta(days=1):
            raise HTTPException(status_code=400, detail="Ngày ghi quỹ chưa đúng: chọn hôm nay hoặc một ngày đã qua.")
    if payload.kind != "withdraw":
        return
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS cash, COALESCE(SUM(CASE WHEN member_id = ? THEN amount ELSE 0 END), 0) AS own "
        "FROM fund_entries WHERE group_id = ?",
        (payload.member_id, group_id),
    )
    row = cur.fetchone()
    cash, own = int(row["cash"]), int(row["own"])
    if payload.amount > max(cash, own, 0):
        held = f"{max(cash, 0):,}đ".replace(",", ".")
        mine = f"{own:,}đ".replace(",", ".")
        raise HTTPException(status_code=400, detail=f"Quỹ đang có {held}, số dư của {name} là {mine}, nên chưa rút được số này.")


@router.delete("/api/fund/entries/{entry_id}")
def delete_fund_entry(entry_id: int, access: Dict[str, Any] = Depends(fund_access)):
    _require_edit(access)
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access)
        cur.execute(
            """
            SELECT f.kind, f.amount, f.note, f.entry_date, m.name FROM fund_entries f
            LEFT JOIN members m ON m.id = f.member_id
            WHERE f.id = ? AND f.group_id = ? AND f.kind IN ('deposit', 'withdraw')
            """,
            (entry_id, access["group_id"]),
        )
        gone = cur.fetchone()
        cur.execute(
            "DELETE FROM fund_entries WHERE id = ? AND group_id = ? AND kind IN ('deposit', 'withdraw')",
            (entry_id, access["group_id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy khoản nộp/rút này.")
        add_log(cur, access["group_id"], None, "Quỹ nhóm", gone["entry_date"], actor_of(access), [fund_line("Xóa", gone["kind"], gone["name"] or "?", abs(int(gone["amount"])), gone["note"])])
        return _overview(cur, access)


# ---------- One session through the fund ----------


@router.get("/api/sessions/{session_id}/fund")
def session_fund_status(session_id: int, access: Dict[str, Any] = Depends(fund_access)):
    with db_cursor() as cur:
        full = _load_session_full(cur, session_id, access["group_id"])
        return _session_status(cur, full, access)


@router.post("/api/sessions/{session_id}/fund")
def apply_session_fund(session_id: int, access: Dict[str, Any] = Depends(fund_access)):
    """Pay this session from the fund (again, if its costs changed since)."""
    _require_edit(access)
    group_id = access["group_id"]
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access, "Chỉ thủ quỹ, Trưởng nhóm và Phó nhóm trừ quỹ cho buổi.")
        full = _load_session_full(cur, session_id, group_id)
        changes, cash, balanced = session_fund_plan(full, _settings(cur, group_id)["holder_member_id"])
        if not balanced:
            raise HTTPException(
                status_code=400,
                detail="Số tiền buổi này chưa cân (tổng đã trả khác tổng phải chịu). Xem cảnh báo trong buổi rồi thử lại.",
            )
        if not changes and not cash:
            raise HTTPException(status_code=400, detail="Buổi này chưa có khoản chi nào để trừ quỹ.")
        session = full["session"]
        day = str(session.get("played_at") or today_vn().isoformat())[:10]
        title = str(session.get("title") or "")[:120]
        cur.execute("DELETE FROM fund_entries WHERE session_id = ? AND group_id = ?", (session_id, group_id))
        for member_id, change in changes.items():
            cur.execute(
                """
                INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date, session_id)
                VALUES (?, ?, 'session', ?, ?, ?, ?)
                """,
                (group_id, member_id, change, title, day, session_id),
            )
        if cash:
            cur.execute(
                """
                INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date, session_id)
                VALUES (?, NULL, 'session_cash', ?, ?, ?, ?)
                """,
                (group_id, cash, title, day, session_id),
            )
        # Nobody transfers to anybody: everything went through the fund.
        try:
            before = set(int(i) for i in json.loads(session.get("fund_marked_ids") or "[]"))
        except (TypeError, ValueError):
            before = set()
        cur.execute("SELECT id, is_paid FROM settlements WHERE session_id = ?", (session_id,))
        rows = cur.fetchall()
        existing = {int(r["id"]) for r in rows}
        unpaid = [int(r["id"]) for r in rows if not int(r["is_paid"])]
        if unpaid:
            paid_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            cur.execute(
                f"UPDATE settlements SET is_paid = 1, paid_at = ? WHERE id IN ({','.join('?' for _ in unpaid)})",
                (paid_at, *unpaid),
            )
        marked = sorted((before & existing) | set(unpaid))
        cur.execute(
            "UPDATE sessions SET fund_applied_at = datetime('now', 'localtime'), fund_marked_ids = ? WHERE id = ?",
            (json.dumps(marked), session_id),
        )
        record_monetization_event(cur, "fund_session", "", group_id=group_id)
        full = _load_session_full(cur, session_id, group_id, actor=actor_of(access))
        return {"fund": _session_status(cur, full, access), "session": full}


@router.delete("/api/sessions/{session_id}/fund")
def undo_session_fund(session_id: int, access: Dict[str, Any] = Depends(fund_access)):
    """Take a session back out of the fund; transfers it had marked paid are unpaid again."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        fund_confirm.ensure_writer(cur, access, "Chỉ thủ quỹ, Trưởng nhóm và Phó nhóm hoàn tác trừ quỹ.")
        full = _load_session_full(cur, session_id, group_id)
        try:
            marked = [int(i) for i in json.loads(full["session"].get("fund_marked_ids") or "[]")]
        except (TypeError, ValueError):
            marked = []
        cur.execute("DELETE FROM fund_entries WHERE session_id = ? AND group_id = ?", (session_id, group_id))
        if marked:
            cur.execute(
                f"UPDATE settlements SET is_paid = 0, paid_at = NULL WHERE session_id = ? AND id IN ({','.join('?' for _ in marked)})",
                (session_id, *marked),
            )
        cur.execute(
            "UPDATE sessions SET fund_applied_at = NULL, fund_marked_ids = '[]' WHERE id = ?",
            (session_id,),
        )
        full = _load_session_full(cur, session_id, group_id, actor=actor_of(access))
        return {"fund": _session_status(cur, full, access), "session": full}


# ---------- Khoản quỹ phải được người đó xác nhận (18/12/2026, mẫu Q1–Q4) ----------


def _said(entry) -> str:
    amount = entry["dispute_amount"]
    return "chưa chuyển" if not amount else f"đã chuyển {int(amount):,}đ".replace(",", ".")


@router.post("/api/fund/entries/{entry_id}/confirm")
def confirm_fund_entry(entry_id: int, access: Dict[str, Any] = Depends(fund_access)):
    """"Đúng": the person (or the Trưởng / Phó nhóm for a writer's own entry) agrees."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        fund_confirm.sweep(cur, group_id)
        entry = fund_confirm.load_entry(cur, group_id, entry_id)
        fund_confirm.check_answerer(cur, group_id, entry, access.get("fund_device"), access, agree=True)
        fund_confirm.confirm_entry(cur, group_id, entry)
        add_log(cur, group_id, None, "Quỹ nhóm", entry["entry_date"], actor_of(access),
                [fund_line("Xác nhận đúng", entry["kind"], entry["member_name"] or "?", abs(int(entry["amount"])), entry["note"])])
        record_monetization_event(cur, "fund_confirm", "yes", group_id=group_id)
        return _overview(cur, access)


@router.post("/api/fund/entries/{entry_id}/dispute")
def dispute_fund_entry(entry_id: int, payload: FundDisputeIn, background: BackgroundTasks, access: Dict[str, Any] = Depends(fund_access)):
    """"Không đúng": what the person really sent (0 = not yet) and a note for the writer."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        fund_confirm.sweep(cur, group_id)
        entry = fund_confirm.load_entry(cur, group_id, entry_id)
        fund_confirm.check_answerer(cur, group_id, entry, access.get("fund_device"), access)
        fund_confirm.dispute_entry(cur, entry, payload.amount, payload.note)
        entry = fund_confirm.load_entry(cur, group_id, entry_id)
        add_log(cur, group_id, None, "Quỹ nhóm", entry["entry_date"], actor_of(access),
                [fund_line("Báo sai", entry["kind"], entry["member_name"] or "?", abs(int(entry["amount"])), entry["note"]) + f" → {_said(entry)}"])
        background.add_task(fund_confirm.notify, group_id, entry_id, "dispute")
        record_monetization_event(cur, "fund_confirm", "no", group_id=group_id)
        return _overview(cur, access)


@router.post("/api/fund/entries/{entry_id}/fix")
def fix_fund_entry(entry_id: int, payload: FundFixIn, background: BackgroundTasks, access: Dict[str, Any] = Depends(fund_access)):
    """"Sửa thành …": a writer takes the amount the person said; 0 takes the entry away.
    The person is asked again."""
    _require_edit(access)
    group_id = access["group_id"]
    with db_cursor() as cur:
        w = fund_confirm.ensure_writer(cur, access)
        entry = fund_confirm.load_entry(cur, group_id, entry_id)
        if entry["confirm"] != "disputed":
            raise HTTPException(status_code=409, detail="Khoản này không có ai báo sai.")
        amount = payload.amount if payload.amount is not None else int(entry["dispute_amount"] or 0)
        old = abs(int(entry["amount"]))
        name = entry["member_name"] or "?"
        if amount == 0:
            cur.execute("DELETE FROM fund_entries WHERE id = ?", (entry_id,))
            add_log(cur, group_id, None, "Quỹ nhóm", entry["entry_date"], actor_of(access),
                    [fund_line("Xóa theo lời người nộp", entry["kind"], name, old, entry["note"])])
        else:
            signed = amount if entry["kind"] == "deposit" else -amount
            cur.execute(
                """
                UPDATE fund_entries SET amount = ?, fixed_from = ?, confirm = 'pending', asked_at = ?, reply_note = '',
                    added_by = ?, added_role = ?, added_device = ?
                WHERE id = ?
                """,
                (signed, old, fund_confirm.now_vn(), w["name"], w["role"], w["device"], entry_id),
            )
            add_log(cur, group_id, None, "Quỹ nhóm", entry["entry_date"], actor_of(access),
                    [f"Sửa theo lời người nộp: {fund_line('', entry['kind'], name, old).strip()} → {amount:,}đ".replace(",", ".")])
            background.add_task(fund_confirm.notify, group_id, entry_id, "ask")
        record_monetization_event(cur, "fund_confirm", "fix", group_id=group_id)
        return _overview(cur, access)


@router.post("/api/fund/entries/{entry_id}/reply")
def reply_fund_entry(entry_id: int, payload: FundReplyIn, background: BackgroundTasks, access: Dict[str, Any] = Depends(fund_access)):
    """"Trả lời": a writer keeps the amount and explains; the person is asked again."""
    _require_edit(access)
    group_id = access["group_id"]
    with db_cursor() as cur:
        w = fund_confirm.ensure_writer(cur, access)
        entry = fund_confirm.load_entry(cur, group_id, entry_id)
        if entry["confirm"] != "disputed":
            raise HTTPException(status_code=409, detail="Khoản này không có ai báo sai.")
        note = " ".join(payload.note.split())[:160]
        cur.execute(
            "UPDATE fund_entries SET confirm = 'pending', asked_at = ?, reply_note = ?, added_by = ?, added_role = ?, added_device = ? WHERE id = ?",
            (fund_confirm.now_vn(), note, w["name"], w["role"], w["device"], entry_id),
        )
        add_log(cur, group_id, None, "Quỹ nhóm", entry["entry_date"], actor_of(access),
                [fund_line("Giữ số, trả lời", entry["kind"], entry["member_name"] or "?", abs(int(entry["amount"])), note)])
        background.add_task(fund_confirm.notify, group_id, entry_id, "ask")
        record_monetization_event(cur, "fund_confirm", "reply", group_id=group_id)
        return _overview(cur, access)
