"""Session/expense helpers shared by the routers: loading, scoring, copying, pruning."""

import json
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException

import api.company_cover as company_cover
import api.cost_lock as cost_lock
import api.pay_marks as pay_marks
from api.paycodes import attach_settlement_codes
from api.schemas import ExpenseIn
from api.money_log import LOCK_DAYS, frozen_matches, frozen_states, is_locked, log_money, stored_state
import gathering
import price_book
import promises
from calculator import calculate_session_summary, session_is_settled, simplify_debts
from monetization import today_vn
from session_passes import EARLIEST, allocate as allocate_passes, to_utc


def _session_checkins(cur, session_id: int) -> Dict[str, str]:
    """Đợt 8.6: {member id: "HH:MM"} of people who checked in by QR."""
    cur.execute("SELECT member_id, checked_at FROM session_checkins WHERE session_id = ?", (session_id,))
    return {str(r["member_id"]): str(r["checked_at"])[11:16] for r in cur.fetchall()}


def _price_plan(text: Any) -> Dict[str, Any]:
    """sessions.price_plan (JSON) as a dict: the evening's own prices, {} = the group's."""
    try:
        return price_book.clean_plan(json.loads(text or "{}"))
    except (TypeError, ValueError):
        return {}


def _guard_fresh(updated_at: Optional[str], base_updated_at: Optional[str]) -> None:
    if base_updated_at and updated_at and base_updated_at != updated_at:
        raise HTTPException(
            status_code=409,
            detail="Buổi này vừa được sửa trên máy khác. Hãy tải lại.",
        )


def _assert_members_in_group(cur, member_ids: List[int], group_id: int) -> None:
    ids = list({int(mid) for mid in member_ids})
    if not ids:
        return
    placeholders = ",".join("?" for _ in ids)
    cur.execute(
        f"SELECT id FROM members WHERE group_id = ? AND id IN ({placeholders})",
        (group_id, *ids),
    )
    found = {row["id"] for row in cur.fetchall()}
    if found != set(ids):
        raise HTTPException(status_code=400, detail="Có thành viên không thuộc nhóm này.")


def _expense_member_ids(payload: ExpenseIn) -> List[int]:
    ids: List[int] = []
    if payload.payer_id:
        ids.append(payload.payer_id)
    ids.extend(payload.participant_ids)
    for item in payload.items:
        ids.extend(item.participant_ids)
    return ids


def _session_participant_ids(cur, session_id: int) -> set:
    cur.execute("SELECT member_id FROM session_participants WHERE session_id = ?", (session_id,))
    return {row["member_id"] for row in cur.fetchall()}


def _prune_all_orphaned_expense_participants(cur, session_id: Optional[int] = None) -> None:
    """Remove expense/item splits for members not in that session's participants."""
    scope = "AND e.session_id = ?" if session_id is not None else ""
    params: Tuple[Any, ...] = (session_id,) if session_id is not None else ()
    cur.execute(
        f"""
        DELETE FROM expense_participants
        WHERE EXISTS (
            SELECT 1 FROM expenses e
            WHERE e.id = expense_participants.expense_id
              {scope}
              AND NOT EXISTS (
                  SELECT 1 FROM session_participants sp
                  WHERE sp.session_id = e.session_id
                    AND sp.member_id = expense_participants.member_id
              )
        )
        """,
        params,
    )
    cur.execute(
        f"""
        DELETE FROM expense_item_participants
        WHERE EXISTS (
            SELECT 1
            FROM expense_items ei
            JOIN expenses e ON e.id = ei.expense_id
            WHERE ei.id = expense_item_participants.item_id
              {scope}
              AND NOT EXISTS (
                  SELECT 1 FROM session_participants sp
                  WHERE sp.session_id = e.session_id
                    AND sp.member_id = expense_item_participants.member_id
              )
        )
        """,
        params,
    )


def session_match_counts(cur, group_id: int, sessions: List[Dict[str, Any]]) -> Dict[int, Dict[int, int]]:
    """Đợt 8.3: matches each person played on the session's day (saved matches of the
    group, Bảng điểm / Nhập trận / Giải mini), only for sessions that share shuttles by
    match count. {session_id: {member_id: n}}."""
    out: Dict[int, Dict[int, int]] = {}
    for s in sessions:
        if not int(s.get("shuttle_by_matches") or 0):
            continue
        day = str(s.get("played_at") or "")[:10]
        counts: Dict[int, int] = {}
        cur.execute(
            "SELECT a1_id, a2_id, b1_id, b2_id FROM matches WHERE group_id = ? AND substr(played_at, 1, 10) = ? AND sport = 'badminton'",
            (group_id, day),
        )
        for row in cur.fetchall():
            for key in ("a1_id", "a2_id", "b1_id", "b2_id"):
                if row[key] is not None:
                    counts[int(row[key])] = counts.get(int(row[key]), 0) + 1
        out[int(s["id"])] = counts
    return out


ROUND_UNIT = 1000


def group_rounds(cur, group_id: int) -> bool:
    """Nhóm dùng những gì → "Làm tròn tiền chuyển" (18/12/2026, mockup L6). Off until saved."""
    cur.execute("SELECT features FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    try:
        data = json.loads((row["features"] if row else "") or "{}")
    except ValueError:
        return False
    return isinstance(data, dict) and bool(data.get("round"))


def session_rounding(cur, session: Dict[str, Any], group_round: bool, money_moved: bool, locked: bool) -> bool:
    """Whether this evening's transfers are rounded up to whole thousands.

    While nothing is settled the evening follows the group switch. Once it is closed (Chốt),
    someone paid or reported paying, the fund paid it, or it is locked, the value of that
    moment is kept in sessions.round_up: a paid transfer is matched by its amount, so turning
    the switch later must not change an amount people were already asked to send. Opening
    the costs again (no money moved) lets it follow the switch again."""
    keep = money_moved or locked or bool(session.get("closed_at")) or bool(session.get("fund_applied_at"))
    pinned = session.get("round_up")
    if keep:
        if pinned is None:
            pinned = 1 if group_round else 0
            cur.execute("UPDATE sessions SET round_up = ? WHERE id = ?", (pinned, session["id"]))
            session["round_up"] = pinned
        return bool(pinned)
    if pinned is not None:
        cur.execute("UPDATE sessions SET round_up = NULL WHERE id = ?", (session["id"],))
        session["round_up"] = None
    return bool(group_round)


def round_transfers(transfers: List[Dict[str, Any]], on: bool, gatherer: int = 0) -> Dict[Tuple[int, int], int]:
    """Round each transfer up to ROUND_UNIT in place and return the exact amounts of the ones
    that changed, by (from, to). Up, never to the nearest: whoever fronted the money gets at
    most 999đ more from each person and never less (the owner chose this, 18/12/2026)."""
    exact: Dict[Tuple[int, int], int] = {}
    if not on:
        return exact
    if gatherer:
        return gathering.round_up(transfers, gatherer, ROUND_UNIT)
    for tr in transfers:
        amount = int(tr["amount"])
        rounded = -(-amount // ROUND_UNIT) * ROUND_UNIT
        if rounded != amount:
            exact[(int(tr["from_member_id"]), int(tr["to_member_id"]))] = amount
            tr["amount"] = rounded
    return exact


def _gather(session: Dict[str, Any], summary: Dict[str, Any]) -> int:
    """GM1–GM5: the member everybody pays this evening, and the transfers that go with it;
    0 = everyone pays whoever fronted the money (the default, or gathering makes no sense)."""
    who = int(session.get("gather_member_id") or 0)
    if not gathering.applies(summary["member_summaries"], who):
        return 0
    summary["transfers"] = gathering.transfers(summary["member_summaries"], who)
    return who


def _rest_transfers(
    member_summaries: List[Dict[str, Any]], paid_rows: List[Dict[str, Any]], rounds: bool, gatherer: int
) -> Tuple[List[Dict[str, Any]], Dict[Tuple[int, int], int]]:
    """What is still to be sent when the costs changed after some people paid (A13), and the
    exact amounts of the rounded ones.

    21/12/2026: with "Làm tròn" on, somebody who sent 62.000đ for 61.667đ is not owed 333đ.
    That credit used to become a new transfer, rounded up to 1.000đ, whose own extra became
    the next one: the evening could never be finished. Credit under 1.000đ of a person who
    already sent something is the rounding they agreed to, so nobody sends it back."""
    if rounds:
        senders = {int(row["from_member_id"]) for row in paid_rows}
        member_summaries = [
            {**m, "net": 0} if 0 < int(m["net"]) < ROUND_UNIT and int(m["member_id"]) in senders else m for m in member_summaries
        ]
    rows = gathering.transfers(member_summaries, gatherer) if gatherer else simplify_debts(member_summaries)
    return rows, round_transfers(rows, rounds, gatherer)


def _money_moved(cur, session_id: int) -> bool:
    cur.execute("SELECT 1 FROM settlements WHERE session_id = ? AND is_paid = 1 LIMIT 1", (session_id,))
    if cur.fetchone() is not None:
        return True
    cur.execute("SELECT 1 FROM settlement_claims WHERE session_id = ? AND status = 'pending' LIMIT 1", (session_id,))
    return cur.fetchone() is not None


def _load_session_full(cur, session_id: int, group_id: int, actor: Optional[str] = None) -> Dict[str, Any]:
    """The whole session with its money worked out. Đợt 8.7: compares the result with the
    stored snapshot and logs any change (`actor` = who made it; None = "Tự tính lại")."""
    # age_minutes: both sides in the server's clock, for "cả nhóm trả đủ trong 2 giờ" (Đợt 4.7).
    cur.execute(
        "SELECT *, CAST((julianday('now', 'localtime') - julianday(created_at)) * 1440 AS INTEGER) AS age_minutes"
        " FROM sessions WHERE id = ? AND group_id = ?",
        (session_id, group_id),
    )
    sess_row = cur.fetchone()
    if not sess_row:
        raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
    session = dict(sess_row)
    session.pop("checkin_secret", None)  # makes the check-in codes; never leaves the server
    session.pop("chot_sig", None)
    session["chot_changed"] = cost_lock.chot_changed(session.get("chot_changed"))
    session["price_plan"] = _price_plan(session.get("price_plan"))
    locked = is_locked(session)
    stored = stored_state(cur, session_id)
    frozen = stored if locked and stored is not None else None

    cur.execute(
        """
        SELECT m.*, sp.payer_member_id, sp.is_guest, mp.name AS payer_member_name
        FROM session_participants sp
        JOIN members m ON m.id = sp.member_id
        LEFT JOIN members mp ON mp.id = sp.payer_member_id
        WHERE sp.session_id = ?
        ORDER BY m.name COLLATE NOCASE ASC
        """,
        (session_id,),
    )
    participants = [dict(r) for r in cur.fetchall()]
    session_pids = {p["id"] for p in participants}
    if frozen is not None:
        for p in participants:
            p["gender"] = frozen.get("people", {}).get(str(p["id"]), {}).get("gender", p.get("gender"))

    cur.execute(
        """
        SELECT e.*, m.name AS payer_name
        FROM expenses e
        LEFT JOIN members m ON m.id = e.payer_id
        WHERE e.session_id = ?
        ORDER BY e.id ASC
        """,
        (session_id,),
    )
    expense_rows = [dict(r) for r in cur.fetchall()]
    for exp in expense_rows:
        # Which phone added a self item stays on the server (pay page checks it there).
        exp.pop("added_device", None)

    expenses: List[Dict[str, Any]] = []
    for exp in expense_rows:
        exp_id = exp["id"]
        cur.execute(
            "SELECT member_id FROM expense_participants WHERE expense_id = ? ORDER BY member_id ASC",
            (exp_id,),
        )
        exp["participant_ids"] = [r["member_id"] for r in cur.fetchall() if r["member_id"] in session_pids]

        cur.execute(
            "SELECT * FROM expense_items WHERE expense_id = ? ORDER BY id ASC",
            (exp_id,),
        )
        item_rows = [dict(r) for r in cur.fetchall()]
        for item in item_rows:
            cur.execute(
                "SELECT member_id FROM expense_item_participants WHERE item_id = ? ORDER BY member_id ASC",
                (item["id"],),
            )
            item["participant_ids"] = [r["member_id"] for r in cur.fetchall() if r["member_id"] in session_pids]
        exp["items"] = item_rows
        expenses.append(exp)

    prepayments = session_prepayments(cur, [session_id]).get(session_id, [])
    if frozen is not None:
        # Locked: a pass or a match saved later cannot change this evening.
        passes_here = frozen.get("pass_uses") or []
        shuttle_counts = frozen_matches(frozen)
    else:
        passes_here = session_pass_uses(cur, group_id, [session_id]).get(session_id, [])
        shuttle_counts = session_match_counts(cur, group_id, [session]).get(session_id)
    company_in = company_cover.company_input(cur, group_id, session, participants, expenses)
    summary = calculate_session_summary(
        participants,
        expenses,
        guest_fee=session.get("guest_fee") or 0,
        prepayments=prepayments,
        guest_fee_female=session.get("guest_fee_female") or 0,
        guest_exact=int(session.get("guest_exact") or 0),
        pass_uses=passes_here,
        shuttle_matches=shuttle_counts,
        company=company_in,
    )

    money_moved = _money_moved(cur, session_id)
    company_cover.pin(cur, session, summary.get("company"), money_moved or locked or bool(session.get("closed_at")) or bool(session.get("fund_applied_at")))
    session["company"] = company_cover.view(cur, group_id, summary.get("company"), {int(p["id"]): p.get("name", "") for p in participants}, session)
    rounds = session_rounding(cur, session, group_rounds(cur, group_id), money_moved, locked)
    gatherer = _gather(session, summary)
    exact_amounts = round_transfers(summary["transfers"], rounds, gatherer)
    session["rounds"] = rounds

    # Sync settlements only when transfer set actually changes, preserving stable IDs and is_paid flags
    cur.execute("SELECT * FROM settlements WHERE session_id = ?", (session_id,))
    existing_rows = cur.fetchall()
    existing_map = {
        (row["from_member_id"], row["to_member_id"], row["amount"]): (row["is_paid"], row["paid_at"])
        for row in existing_rows
    }
    desired_keys = [
        (tr["from_member_id"], tr["to_member_id"], tr["amount"])
        for tr in summary["transfers"]
    ]

    # 20/12/2026 (soát tiền, A13): money already paid is never forgotten. When the costs change
    # after someone paid (a paid transfer is no longer one of the transfers), every paid
    # transfer stays as it is and counts as money already handed over; only what is still owed
    # (or owed back) becomes new transfers. Before, the paid row was dropped and the payer was
    # asked for the whole new amount again.
    left = Counter(desired_keys)
    paid_rows = [row for row in existing_rows if int(row["is_paid"] or 0)]
    orphaned = False
    for row in paid_rows:
        key = (row["from_member_id"], row["to_member_id"], row["amount"])
        if left[key] > 0:
            left[key] -= 1
        else:
            orphaned = True
    if orphaned:
        already = [
            {"from_member_id": int(row["from_member_id"]), "to_member_id": int(row["to_member_id"]), "amount": int(row["amount"])}
            for row in paid_rows
        ]
        rest = calculate_session_summary(
            participants,
            expenses,
            guest_fee=session.get("guest_fee") or 0,
            prepayments=list(prepayments) + already,
            guest_fee_female=session.get("guest_fee_female") or 0,
            guest_exact=int(session.get("guest_exact") or 0),
            pass_uses=passes_here,
            shuttle_matches=shuttle_counts,
            company=company_in,
        )
        # The gatherer is decided on the whole evening, so it does not flip when little is left.
        rest["transfers"], exact_amounts = _rest_transfers(rest["member_summaries"], already, rounds, gatherer)
        want = Counter((tr["from_member_id"], tr["to_member_id"], tr["amount"]) for tr in rest["transfers"])
        for row in existing_rows:
            if int(row["is_paid"] or 0):
                continue
            key = (row["from_member_id"], row["to_member_id"], row["amount"])
            if want[key] > 0:
                want[key] -= 1
                continue
            cur.execute("DELETE FROM fund_entries WHERE settlement_id = ? AND group_id = ?", (row["id"], group_id))
            cur.execute("DELETE FROM settlements WHERE id = ?", (row["id"],))
        for (src, dst, amount), count in want.items():
            for _ in range(count):
                cur.execute(
                    "INSERT INTO settlements (session_id, from_member_id, to_member_id, amount, is_paid, paid_at) VALUES (?, ?, ?, ?, 0, NULL)",
                    (session_id, src, dst, amount),
                )
    elif sorted(existing_map.keys()) != sorted(desired_keys):
        # 19/12/2026: a transfer that did not change keeps its row (and id), so what hangs on
        # the id stays right — the treasurer's surplus / shortfall fund row (8.1, M1–M3), the
        # ids "Trừ quỹ" marked. A transfer that went away takes its fund row with it.
        desired = set(desired_keys)
        kept: Dict[Any, int] = {}
        for row in existing_rows:
            key = (row["from_member_id"], row["to_member_id"], row["amount"])
            if key in desired and key not in kept:
                kept[key] = int(row["id"])
                continue
            cur.execute("DELETE FROM fund_entries WHERE settlement_id = ? AND group_id = ?", (row["id"], group_id))
            cur.execute("DELETE FROM settlements WHERE id = ?", (row["id"],))
        for tr in summary["transfers"]:
            key = (tr["from_member_id"], tr["to_member_id"], tr["amount"])
            if key in kept:
                continue
            cur.execute(
                """
                INSERT INTO settlements (session_id, from_member_id, to_member_id, amount, is_paid, paid_at)
                VALUES (?, ?, ?, ?, 0, NULL)
                """,
                (session_id, tr["from_member_id"], tr["to_member_id"], tr["amount"]),
            )

    cur.execute(
        """
        SELECT
            s.*,
            mf.name AS from_name,
            mt.name AS to_name,
            mt.bank_id AS to_bank_id,
            mt.account_no AS to_account_no,
            mt.account_name AS to_account_name
        FROM settlements s
        JOIN members mf ON mf.id = s.from_member_id
        JOIN members mt ON mt.id = s.to_member_id
        WHERE s.session_id = ?
        ORDER BY s.is_paid ASC, s.amount DESC
        """,
        (session_id,),
    )
    settlements = [dict(r) for r in cur.fetchall()]
    # Receivers who linked their bank (SePay) get a payment code in the transfer note.
    attach_settlement_codes(cur, group_id, session_id, settlements)
    # "Mình đã chuyển" reports from the public pay page, waiting for a device of the group.
    cur.execute(
        "SELECT id, from_member_id, to_member_id, created_at FROM settlement_claims WHERE session_id = ? AND status = 'pending' ORDER BY id",
        (session_id,),
    )
    reports: Dict[Any, Dict[str, Any]] = {}
    for r in cur.fetchall():
        reports.setdefault((int(r["from_member_id"]), int(r["to_member_id"])), {"id": int(r["id"]), "created_at": r["created_at"]})
    # "Hẹn ngày chuyển" from the same page: the day the person who owes said they would pay.
    cur.execute("SELECT from_member_id, to_member_id, due_on FROM pay_promises WHERE session_id = ?", (session_id,))
    promised = {(int(r["from_member_id"]), int(r["to_member_id"])): r["due_on"] for r in cur.fetchall()}
    # R3: a mark taken back says who, when, why — the payer reads it until it is paid again.
    taken_back = pay_marks.unmarks_of(cur, session_id)
    today = today_vn()
    for st in settlements:
        st.pop("marked_key", None)  # only for "Hoàn tác" on the server (pay_marks.undo)
        if not (int(st["is_paid"]) and st["marked_by"]):  # DN3: only when somebody did it for them
            st["marked_by"] = st["marked_at"] = None
        key = (int(st["from_member_id"]), int(st["to_member_id"]))
        st["claim"] = None if int(st["is_paid"]) else reports.get(key)
        st["unmarked"] = None if int(st["is_paid"]) else taken_back.get(key)
        # Làm tròn tiền chuyển: the amount before rounding up (None when it was not rounded).
        # A paid transfer kept after the costs changed (A13) was rounded back then, not now.
        st["exact"] = None if orphaned and int(st["is_paid"]) else exact_amounts.get(key)
        st["promise"] = None if int(st["is_paid"]) or key not in promised else promises.describe(promised[key], today)

    # GM1–GM5: who gathers and how far the money has come. It can be changed only while nobody
    # has sent anything: a person who already paid Tú must not be asked to pay Hoàng.
    session["gather_open"] = not (money_moved or locked or bool(session.get("fund_applied_at")))
    session["gather"] = None
    if gatherer:
        name = next((m["name"] for m in summary["member_summaries"] if int(m["member_id"]) == gatherer), "")
        session["gather"] = {"member_id": gatherer, "name": name, **gathering.progress(settlements, gatherer)}

    # Attach computed total to each expense for UI convenience
    computed_map = summary.get("expense_computed_totals", {})
    meta_map = summary.get("expense_meta", {})
    for exp in expenses:
        meta = meta_map.get(exp["id"], {})
        exp["computed_total"] = computed_map.get(exp["id"], exp["total_amount"])
        exp["invoice_total"] = meta.get("invoice_total", exp["computed_total"])
        exp["parking_deducted"] = meta.get("parking_deducted", 0)
        exp["parking_unfunded"] = meta.get("parking_unfunded", 0)
        exp["parking_unmatched"] = meta.get("parking_unmatched", 0)

    desired_status = "settled" if session_is_settled(summary["member_summaries"], settlements) else "open"
    if session.get("status") != desired_status:
        cur.execute("UPDATE sessions SET status = ? WHERE id = ?", (desired_status, session_id))
        session["status"] = desired_status

    log_money(cur, session, group_id, actor, passes_here, shuttle_counts)
    session["locked"] = locked
    session["lock_days"] = LOCK_DAYS

    return {
        "session": session,
        "participants": participants,
        "expenses": expenses,
        "summary": {
            "total_spent": summary["total_spent"],
            "total_paid": summary["total_paid"],
            "category_totals": summary["category_totals"],
            "member_summaries": summary["member_summaries"],
            "warnings": summary["warnings"],
            "guest_fee": summary["guest_fee"],
        },
        "shuttle_matches": shuttle_counts,
        "checkins": _session_checkins(cur, session_id),
        "settlements": settlements,
        "prepayments": prepayments,
        "pass_uses": summary["pass_uses"],
        "pass_skips": _pass_skips(cur, session_id),
    }


def _pass_skips(cur, session_id: int) -> List[Dict[str, Any]]:
    """Passes the host chose not to charge this evening (so the app can undo it)."""
    cur.execute(
        """
        SELECT k.pass_id, p.member_id, m.name AS from_name
        FROM session_pass_skips k
        JOIN session_passes p ON p.id = k.pass_id
        JOIN members m ON m.id = p.member_id
        WHERE k.session_id = ?
        """,
        (session_id,),
    )
    return [dict(r) for r in cur.fetchall()]


def session_pass_uses(cur, group_id: int, session_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
    """Thẻ 10 buổi / gói tháng used on these evenings: {session_id: [{pass_id, member_id,
    to_member_id, kind, turn, total, from_name, to_name}]} (amounts come from the calculator)."""
    out: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in session_ids}
    if not session_ids:
        return out
    passes, covered, attendance, names = pass_allocation(cur, group_id)
    by_id = {p["id"]: p for p in passes}
    wanted = set(session_ids)
    for pid, sids in covered.items():
        p = by_id[pid]
        for turn, sid in enumerate(sids, start=1):
            if sid in wanted:
                out[sid].append(
                    {
                        "pass_id": pid,
                        "member_id": p["member_id"],
                        "to_member_id": p["to_member_id"],
                        "kind": p["kind"],
                        "turn": turn,
                        "total": p["uses"] if p["kind"] == "count" else None,
                        "from_name": names.get(p["member_id"], ""),
                        "to_name": names.get(p["to_member_id"], ""),
                    }
                )
    return out


def pass_allocation(cur, group_id: int):
    """All of a group's passes, the evenings each covered, attendance and names."""
    cur.execute("SELECT * FROM session_passes WHERE group_id = ? ORDER BY id", (group_id,))
    passes = [dict(r) for r in cur.fetchall()]
    if not passes:
        return [], {}, {}, {}
    holders = sorted({p["member_id"] for p in passes})
    marks = ",".join("?" * len(holders))
    cur.execute(
        f"""
        SELECT sp.session_id, sp.member_id, s.played_at, s.fund_applied_at, m.name
        FROM session_participants sp
        JOIN sessions s ON s.id = sp.session_id
        JOIN members m ON m.id = sp.member_id
        WHERE s.group_id = ? AND sp.session_id IN (
            SELECT session_id FROM session_participants WHERE member_id IN ({marks})
        )
        """,
        (group_id, *holders),
    )
    attendance: Dict[int, Dict[str, Any]] = {}
    names: Dict[int, str] = {}
    for r in cur.fetchall():
        ev = attendance.setdefault(
            r["session_id"],
            {
                "day": str(r["played_at"])[:10],
                "order": (str(r["played_at"]), r["session_id"]),
                "people": set(),
                "locked_at": to_utc(r["fund_applied_at"]),
            },
        )
        ev["people"].add(r["member_id"])
        names[r["member_id"]] = r["name"]
    if attendance:
        # When each evening was first settled (a transfer ticked paid): a pass sold later skips it.
        cur.execute(
            f"SELECT session_id, paid_at FROM settlements WHERE is_paid = 1 AND session_id IN ({','.join('?' * len(attendance))})",
            list(attendance),
        )
        for r in cur.fetchall():
            ev = attendance[r["session_id"]]
            when = to_utc(r["paid_at"]) or EARLIEST
            ev["locked_at"] = when if ev["locked_at"] is None else min(ev["locked_at"], when)
    pass_ids = [p["id"] for p in passes]
    cur.execute(
        f"SELECT pass_id, session_id FROM session_pass_skips WHERE pass_id IN ({','.join('?' * len(pass_ids))})",
        pass_ids,
    )
    skips = [(r["pass_id"], r["session_id"]) for r in cur.fetchall()]
    return passes, allocate_passes(passes, attendance, skips), attendance, names


def session_prepayments(cur, session_ids: List[int]) -> Dict[int, List[Dict[str, Any]]]:
    """Cọc giữ chỗ already handed over for these sessions, with names, per session."""
    buckets: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in session_ids}
    if not session_ids:
        return buckets
    placeholders = ",".join("?" for _ in session_ids)
    cur.execute(
        f"""
        SELECT p.id, p.session_id, p.from_member_id, p.to_member_id, p.amount, p.note,
               mf.name AS from_name, mt.name AS to_name
        FROM session_prepayments p
        JOIN members mf ON mf.id = p.from_member_id
        JOIN members mt ON mt.id = p.to_member_id
        WHERE p.session_id IN ({placeholders})
        ORDER BY p.id ASC
        """,
        list(session_ids),
    )
    for row in cur.fetchall():
        buckets.setdefault(int(row["session_id"]), []).append(dict(row))
    return buckets


def _rows_by(cur, query: str, ids: List[int], key: str) -> Dict[int, List[Dict[str, Any]]]:
    buckets: Dict[int, List[Dict[str, Any]]] = {item_id: [] for item_id in ids}
    if not ids:
        return buckets
    cur.execute(query, ids)
    for row in cur.fetchall():
        buckets[row[key]].append(dict(row))
    return buckets


def _history_cards(cur, group_id: int) -> List[Dict[str, Any]]:
    """Score every session for the history list without one full reload per buổi."""
    cur.execute(
        "SELECT * FROM sessions WHERE group_id = ? ORDER BY played_at DESC, id DESC",
        (group_id,),
    )
    sessions = [dict(row) for row in cur.fetchall()]
    for session in sessions:
        session.pop("checkin_secret", None)
        session.pop("chot_sig", None)
        session.pop("chot_changed", None)
        session["price_plan"] = _price_plan(session.get("price_plan"))
    if not sessions:
        return []
    ids = [session["id"] for session in sessions]
    placeholders = ",".join("?" for _ in ids)
    participants = _rows_by(
        cur,
        f"""
        SELECT m.*, sp.session_id, sp.payer_member_id, sp.is_guest, mp.name AS payer_member_name
        FROM session_participants sp
        JOIN members m ON m.id = sp.member_id
        LEFT JOIN members mp ON mp.id = sp.payer_member_id
        WHERE sp.session_id IN ({placeholders})
        """,
        ids,
        "session_id",
    )
    expenses = _rows_by(
        cur,
        f"""
        SELECT e.*, m.name AS payer_name
        FROM expenses e
        LEFT JOIN members m ON m.id = e.payer_id
        WHERE e.session_id IN ({placeholders})
        ORDER BY e.id ASC
        """,
        ids,
        "session_id",
    )
    expense_ids = [exp["id"] for rows in expenses.values() for exp in rows]
    participants_by_expense: Dict[int, List[int]] = {}
    items_by_expense: Dict[int, List[Dict[str, Any]]] = {}
    if expense_ids:
        exp_placeholders = ",".join("?" for _ in expense_ids)
        cur.execute(
            f"SELECT expense_id, member_id FROM expense_participants WHERE expense_id IN ({exp_placeholders}) ORDER BY member_id ASC",
            expense_ids,
        )
        for row in cur.fetchall():
            participants_by_expense.setdefault(row["expense_id"], []).append(row["member_id"])
        cur.execute(
            f"SELECT * FROM expense_items WHERE expense_id IN ({exp_placeholders}) ORDER BY id ASC",
            expense_ids,
        )
        items = [dict(row) for row in cur.fetchall()]
        item_ids = [item["id"] for item in items]
        item_participants: Dict[int, List[int]] = {}
        if item_ids:
            item_placeholders = ",".join("?" for _ in item_ids)
            cur.execute(
                f"SELECT item_id, member_id FROM expense_item_participants WHERE item_id IN ({item_placeholders}) ORDER BY member_id ASC",
                item_ids,
            )
            for row in cur.fetchall():
                item_participants.setdefault(row["item_id"], []).append(row["member_id"])
        for item in items:
            item["participant_ids"] = item_participants.get(item["id"], [])
            items_by_expense.setdefault(item["expense_id"], []).append(item)
    prepaid = session_prepayments(cur, ids)
    passes_by_session = session_pass_uses(cur, group_id, ids)
    cur.execute(
        f"SELECT * FROM settlements WHERE session_id IN ({placeholders})",
        ids,
    )
    paid_by_session: Dict[int, Dict[tuple, int]] = {}
    paid_rows_by_session: Dict[int, List[Dict[str, int]]] = {}
    moved = set()
    for row in cur.fetchall():
        paid_by_session.setdefault(row["session_id"], {})[
            (row["from_member_id"], row["to_member_id"], row["amount"])
        ] = row["is_paid"]
        if int(row["is_paid"]):
            moved.add(int(row["session_id"]))
            paid_rows_by_session.setdefault(int(row["session_id"]), []).append(
                {"from_member_id": int(row["from_member_id"]), "to_member_id": int(row["to_member_id"]), "amount": int(row["amount"])}
            )
    cur.execute(f"SELECT DISTINCT session_id FROM settlement_claims WHERE status = 'pending' AND session_id IN ({placeholders})", ids)
    moved.update(int(row["session_id"]) for row in cur.fetchall())
    group_round = group_rounds(cur, group_id)

    shuttle_counts = session_match_counts(cur, group_id, sessions)
    frozen_by_session = frozen_states(cur, sessions)
    cards = []
    for session in sessions:
        session_id = session["id"]
        session_expenses = []
        for exp in expenses.get(session_id, []):
            exp["participant_ids"] = participants_by_expense.get(exp["id"], [])
            exp["items"] = items_by_expense.get(exp["id"], [])
            session_expenses.append(exp)
        company_in = company_cover.company_input(cur, group_id, session, participants.get(session_id, []), session_expenses)
        summary = calculate_session_summary(
            participants.get(session_id, []),
            session_expenses,
            guest_fee=session.get("guest_fee") or 0,
            prepayments=prepaid.get(session_id, []),
            guest_fee_female=session.get("guest_fee_female") or 0,
            guest_exact=int(session.get("guest_exact") or 0),
            pass_uses=frozen_by_session[session_id].get("pass_uses") or []
            if session_id in frozen_by_session
            else passes_by_session.get(session_id, []),
            shuttle_matches=frozen_matches(frozen_by_session[session_id])
            if session_id in frozen_by_session
            else shuttle_counts.get(session_id),
            company=company_in,
        )
        company_cover.pin(
            cur, session, summary.get("company"), session_id in moved or is_locked(session) or bool(session.get("closed_at")) or bool(session.get("fund_applied_at"))
        )
        rounds = session_rounding(cur, session, group_round, session_id in moved, is_locked(session))
        gatherer = _gather(session, summary)
        round_transfers(summary["transfers"], rounds, gatherer)
        session["rounds"] = rounds
        paid_map = paid_by_session.get(session_id, {})
        transfers = summary["transfers"]
        settlement_view = [
            {"is_paid": paid_map.get((tr["from_member_id"], tr["to_member_id"], tr["amount"]), 0)}
            for tr in transfers
        ]
        # Same rule as _load_session_full (A13): a paid transfer the new costs no longer
        # contain stays paid, and only what is left becomes new transfers.
        paid_rows = paid_rows_by_session.get(session_id, [])
        left = Counter((tr["from_member_id"], tr["to_member_id"], tr["amount"]) for tr in transfers)
        orphaned = False
        for row in paid_rows:
            key = (row["from_member_id"], row["to_member_id"], row["amount"])
            if left[key] > 0:
                left[key] -= 1
            else:
                orphaned = True
        if orphaned:
            rest = calculate_session_summary(
                participants.get(session_id, []),
                session_expenses,
                guest_fee=session.get("guest_fee") or 0,
                prepayments=list(prepaid.get(session_id, [])) + paid_rows,
                guest_fee_female=session.get("guest_fee_female") or 0,
                guest_exact=int(session.get("guest_exact") or 0),
                pass_uses=frozen_by_session[session_id].get("pass_uses") or []
                if session_id in frozen_by_session
                else passes_by_session.get(session_id, []),
                shuttle_matches=frozen_matches(frozen_by_session[session_id])
                if session_id in frozen_by_session
                else shuttle_counts.get(session_id),
                company=company_in,
            )
            rest["transfers"], _ = _rest_transfers(rest["member_summaries"], paid_rows, rounds, gatherer)
            transfers = paid_rows + rest["transfers"]
            settlement_view = [{"is_paid": 1} for _ in paid_rows] + [{"is_paid": 0} for _ in rest["transfers"]]
        status = "settled" if session_is_settled(summary["member_summaries"], settlement_view) else "open"
        if session.get("status") != status:
            cur.execute("UPDATE sessions SET status = ? WHERE id = ?", (status, session_id))
            session["status"] = status
        session["participant_count"] = len(participants.get(session_id, []))
        session["total_spent"] = summary["total_spent"]
        session["total_transfers"] = len(transfers)
        session["paid_transfers"] = sum(1 for item in settlement_view if item["is_paid"])
        # People rather than transfers for the ring on the list (one person may owe two).
        # The person who gathers only passes money on: `gather_left` = how many are still to
        # be paid back, not one more person who owes.
        owing: Dict[int, bool] = {}
        session["gather_left"] = 0
        for tr, item in zip(transfers, settlement_view):
            who = int(tr["from_member_id"])
            if who == gatherer:
                session["gather_left"] += 0 if item["is_paid"] else 1
                continue
            owing[who] = owing.get(who, True) and bool(item["is_paid"])
        session["debtors"] = len(owing)
        session["paid_debtors"] = sum(1 for done in owing.values() if done)
        cards.append(session)
    return cards


def _copy_session_expenses(cur, source_id: int, dest_id: int, participant_ids: set) -> None:
    """Copy the expense form, including amounts, onto a new session.

    People who are not coming this time are dropped from each split. A fixed
    invoice stays the same amount and is split among whoever remains.
    """
    allowed = set(participant_ids) & _session_participant_ids(cur, source_id)
    # Shuttles taken from the stock (kho cầu) belong to that evening only: copying the
    # expense would charge the new session without taking anything from the stock.
    cur.execute("SELECT DISTINCT expense_id FROM shuttle_usage WHERE session_id = ?", (source_id,))
    from_stock = {row["expense_id"] for row in cur.fetchall()}
    cur.execute("SELECT DISTINCT expense_id FROM ball_usage WHERE session_id = ?", (source_id,))
    from_stock |= {row["expense_id"] for row in cur.fetchall()}  # đợt 3: balls lost that evening only
    cur.execute("SELECT * FROM expenses WHERE session_id = ? ORDER BY id ASC", (source_id,))
    expenses = [dict(row) for row in cur.fetchall()]
    for exp in expenses:
        if exp["id"] in from_stock:
            continue
        # A personal item from the pay link belongs to that evening only.
        if str(exp.get("added_via") or "") == "self":
            continue
        cur.execute(
            "SELECT member_id FROM expense_participants WHERE expense_id = ? ORDER BY member_id ASC",
            (exp["id"],),
        )
        kept_ids = [row["member_id"] for row in cur.fetchall() if row["member_id"] in allowed]

        cur.execute("SELECT * FROM expense_items WHERE expense_id = ? ORDER BY id ASC", (exp["id"],))
        copied_items = []
        for item in cur.fetchall():
            item = dict(item)
            cur.execute(
                "SELECT member_id FROM expense_item_participants WHERE item_id = ? ORDER BY member_id ASC",
                (item["id"],),
            )
            item_ids = [row["member_id"] for row in cur.fetchall() if row["member_id"] in allowed]
            if item_ids:
                copied_items.append((item, item_ids))

        if exp["split_type"] in ("equal_split", "parking") and not kept_ids:
            continue
        if exp["split_type"] == "itemized" and not copied_items:
            continue

        if exp["split_type"] == "parking":
            stored_total = int(exp["unit_fee"] or 0) * len(kept_ids)
        elif exp["split_type"] == "itemized":
            stored_total = 0
            for item, item_ids in copied_items:
                if item["pricing_mode"] == "per_person":
                    stored_total += int(item["amount"] or 0) * len(item_ids)
                else:
                    stored_total += int(item["amount"] or 0)
        else:
            stored_total = int(exp["total_amount"] or 0)

        cur.execute(
            """
            INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount, parking_mode, unit_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dest_id,
                exp["category"],
                exp["title"],
                exp["split_type"],
                exp["payer_id"],
                stored_total,
                exp["parking_mode"],
                exp["unit_fee"],
            ),
        )
        new_expense_id = cur.lastrowid
        if exp["split_type"] in ("equal_split", "parking"):
            for mid in kept_ids:
                cur.execute(
                    "INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)",
                    (new_expense_id, mid),
                )
        else:
            for item, item_ids in copied_items:
                cur.execute(
                    """
                    INSERT INTO expense_items (expense_id, item_name, amount, pricing_mode)
                    VALUES (?, ?, ?, ?)
                    """,
                    (new_expense_id, item["item_name"], item["amount"], item["pricing_mode"]),
                )
                new_item_id = cur.lastrowid
                for mid in item_ids:
                    cur.execute(
                        "INSERT OR IGNORE INTO expense_item_participants (item_id, member_id) VALUES (?, ?)",
                        (new_item_id, mid),
                    )


def _write_expense_children(cur, expense_id: int, payload: ExpenseIn, allowed_pids: set) -> None:
    cur.execute("DELETE FROM expense_participants WHERE expense_id = ?", (expense_id,))
    cur.execute("DELETE FROM expense_items WHERE expense_id = ?", (expense_id,))

    if payload.split_type in ("equal_split", "parking"):
        for mid in set(payload.participant_ids) & allowed_pids:
            cur.execute(
                "INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)",
                (expense_id, mid),
            )
    elif payload.split_type == "itemized":
        for item in payload.items:
            cur.execute(
                """
                INSERT INTO expense_items (expense_id, item_name, amount, pricing_mode)
                VALUES (?, ?, ?, ?)
                """,
                (expense_id, item.item_name.strip(), item.amount, item.pricing_mode),
            )
            item_id = cur.lastrowid
            for mid in set(item.participant_ids) & allowed_pids:
                cur.execute(
                    "INSERT OR IGNORE INTO expense_item_participants (item_id, member_id) VALUES (?, ?)",
                    (item_id, mid),
                )


def _compute_stored_total(payload: ExpenseIn, allowed_pids: set) -> int:
    if payload.split_type == "equal_split":
        return payload.total_amount
    if payload.split_type == "parking":
        return payload.unit_fee * len(set(payload.participant_ids) & allowed_pids)
    if payload.split_type == "itemized":
        total = 0
        for item in payload.items:
            cnt = len(set(item.participant_ids) & allowed_pids)
            if cnt == 0:
                continue
            if item.pricing_mode == "per_person":
                total += item.amount * cnt
            else:
                total += item.amount
        return total
    return payload.total_amount


def _outstanding_debts(fulls: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Unpaid transfers of several sessions grouped per (who pays, who receives).

    Pairs are kept one-way (A→B and B→A stay separate so each can be marked paid on its
    own); `reverse_total` tells how much the receiver owes back, for an optional offset.
    """
    pairs: Dict[tuple, Dict[str, Any]] = {}
    sessions_with_debt = set()
    for full in fulls:
        session = full["session"]
        gather = session.get("gather") or {}
        passing = {b["id"]: b["missing"] for b in gather.get("back") or []}
        for st in full["settlements"]:
            if st.get("is_paid") or passing.get(int(st["id"])):
                continue  # money to pass on that has not reached the gatherer is not their debt
            key = (int(st["from_member_id"]), int(st["to_member_id"]))
            pair = pairs.get(key)
            if pair is None:
                pair = pairs[key] = {
                    "from_member_id": key[0],
                    "from_name": st.get("from_name") or "",
                    "to_member_id": key[1],
                    "to_name": st.get("to_name") or "",
                    "to_bank_id": st.get("to_bank_id") or "",
                    "to_account_no": st.get("to_account_no") or "",
                    "to_account_name": st.get("to_account_name") or "",
                    "total": 0,
                    "items": [],
                }
            pair["total"] += int(st["amount"])
            pair["items"].append(
                {
                    "settlement_id": int(st["id"]),
                    "session_id": int(session["id"]),
                    "session_title": session.get("title") or "",
                    "played_at": session.get("played_at") or "",
                    "amount": int(st["amount"]),
                    "promise": st.get("promise"),
                    "gather": int(st["id"]) in passing,  # gathered, now to be passed on
                }
            )
            sessions_with_debt.add(int(session["id"]))
    out = []
    for (frm, to), pair in pairs.items():
        pair["items"].sort(key=lambda item: (item["played_at"], item["session_id"]))
        pair["reverse_total"] = pairs[(to, frm)]["total"] if (to, frm) in pairs else 0
        pair["promise"] = promises.latest(pair["items"], today_vn())
        out.append(pair)
    out.sort(key=lambda p: (-p["total"], p["from_name"].lower(), p["to_name"].lower()))
    return {
        "pairs": out,
        "total_unpaid": sum(p["total"] for p in out),
        "people_owing": len({p["from_member_id"] for p in out}),
        "sessions": len(sessions_with_debt),
    }
