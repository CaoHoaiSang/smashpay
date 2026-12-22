"""Play sessions, their expenses and settlements."""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional

import price_book

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel

import api.cost_lock as cost_lock
import api.pay_marks as pay_marks
from api import fund_confirm
from api.deps import ensure_host, login_account_id, require_access, require_owner
from api.ledger import (
    _assert_members_in_group,
    _compute_stored_total,
    _copy_session_expenses,
    _expense_member_ids,
    _guard_fresh,
    _history_cards,
    _load_session_full,
    _money_moved,
    _outstanding_debts,
    _prune_all_orphaned_expense_participants,
    _session_participant_ids,
    _write_expense_children,
)
from api.schemas import (
    ExpenseIn,
    ParticipantPayerUpdate,
    SessionCreate,
    SessionUpdate,
    SettlementsPaidIn,
    SettlementToggle,
    TemplateFlag,
)
from api.paycodes import attach_debt_codes
from api.money_log import actor_of, add_log, guard_session, now_vn_text
from database import db_cursor
from monetization import record_monetization_event, today_vn

router = APIRouter()

# Open sessions looked at for the "still owed" list (newest first); older ones are rare.
MAX_DEBT_SESSIONS = 60


@router.get("/api/sessions")
def list_sessions(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _history_cards(cur, access["group_id"])


def _clock(value):
    from api.routes_checkin import clean_clock

    return clean_clock(value)


def _guest_ids(cur, member_ids) -> set:
    """Members marked "Vãng lai" right now; copied onto the session when they join it."""
    ids = [int(mid) for mid in member_ids]
    if not ids:
        return set()
    marks = ",".join("?" for _ in ids)
    cur.execute(f"SELECT id FROM members WHERE id IN ({marks}) AND is_regular = 0", ids)
    return {row["id"] for row in cur.fetchall()}


def _plan_text(raw: Dict[str, Any]) -> str:
    """This evening's own prices as stored (price_book.clean_plan); '' = the group's prices."""
    plan = price_book.clean_plan(raw)
    return json.dumps(plan) if plan else ""


@router.post("/api/sessions", status_code=201)
def create_session(payload: SessionCreate, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cost_lock.ensure_new_session_writer(cur, access)
        pids = set(payload.participant_ids)
        _assert_members_in_group(cur, list(pids), access["group_id"])
        cur.execute(
            """
            INSERT INTO sessions (title, played_at, parking_fee, guest_fee, guest_fee_female, notes, group_id,
                                  guest_exact, start_time, end_time, price_plan, gather_member_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, 2, ?, ?, ?, COALESCE((SELECT gather_member_id FROM groups WHERE id = ?), 0))
            """,
            (
                payload.title.strip(),
                _play_day(payload.played_at),
                payload.parking_fee,
                payload.guest_fee,
                payload.guest_fee_female,
                payload.notes.strip(),
                access["group_id"],
                _clock(payload.start_time) or "",
                _clock(payload.end_time) or "",
                _plan_text(payload.price_plan),
                access["group_id"],
            ),
        )
        session_id = cur.lastrowid
        guests = _guest_ids(cur, pids)
        for mid in pids:
            payer = payload.participant_payers.get(mid)
            if payer is None:
                cur.execute("SELECT default_payer_id FROM members WHERE id = ?", (mid,))
                d_row = cur.fetchone()
                if d_row and d_row["default_payer_id"] and d_row["default_payer_id"] in pids:
                    payer = d_row["default_payer_id"]
            if payer == mid or (payer and payer not in pids):
                payer = None
            cur.execute(
                "INSERT OR IGNORE INTO session_participants (session_id, member_id, payer_member_id, is_guest) VALUES (?, ?, ?, ?)",
                (session_id, mid, payer, 1 if mid in guests else 0),
            )
        if payload.template_session_id:
            cur.execute(
                "SELECT id FROM sessions WHERE id = ? AND group_id = ?",
                (payload.template_session_id, access["group_id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Không tìm thấy buổi dùng làm mẫu.")
            _copy_session_expenses(cur, payload.template_session_id, session_id, pids)
        return _load_session_full(cur, session_id, access["group_id"])


def _play_day(text: str) -> str:
    """Soát 22/12/2026 (A17): the day an evening was played, or 400. Free text used to be saved as
    it was, and the 7-day lock and the shuttles by matches read it as a date."""
    day = str(text or "").strip()
    try:
        when = date.fromisoformat(day[:10])
    except ValueError:
        when = None
    if when is None or not date(2000, 1, 1) <= when <= today_vn() + timedelta(days=366):
        raise HTTPException(status_code=400, detail="Ngày đánh chưa đúng. Chọn lại ngày của buổi.")
    return day


def _guard_new_day(cur, access: Dict[str, Any], row, new_day: str) -> None:
    """Moving an evening to another day: after "Chốt" only the hosts (A21), and an evening that is
    closed or partly paid is over, so it does not move into the future (A16)."""
    if new_day[:10] == str(row["played_at"] or "")[:10]:
        return
    cost_lock.ensure_people_writer(cur, access, row["id"])
    if new_day[:10] > today_vn().isoformat():
        cur.execute("SELECT 1 FROM settlements WHERE session_id = ? AND is_paid = 1 LIMIT 1", (row["id"],))
        if row["closed_at"] or cur.fetchone():
            raise HTTPException(status_code=409, detail="Buổi đã chốt hoặc đã có người trả, nên không dời sang ngày sau hôm nay được.")


@router.put("/api/sessions/{session_id}/template")
def set_session_template(session_id: int, payload: TemplateFlag, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        cur.execute("SELECT id FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        if payload.is_template:
            cur.execute("UPDATE sessions SET is_template = 0 WHERE group_id = ?", (access["group_id"],))
            cur.execute(
                "UPDATE sessions SET is_template = 1 WHERE id = ? AND group_id = ?",
                (session_id, access["group_id"]),
            )
        else:
            cur.execute(
                "UPDATE sessions SET is_template = 0 WHERE id = ? AND group_id = ?",
                (session_id, access["group_id"]),
            )
        return _load_session_full(cur, session_id, access["group_id"])


@router.get("/api/sessions/{session_id}")
def get_session(session_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _load_session_full(cur, session_id, access["group_id"])


@router.put("/api/sessions/{session_id}")
def update_session(session_id: int, payload: SessionUpdate, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        # L4–L5: prices of the evening and who pays for whom are costs; who came is "Ai đi".
        changes_money = any(
            new is not None and int(new or 0) != int(row[key] or 0)
            for new, key in ((payload.parking_fee, "parking_fee"), (payload.guest_fee, "guest_fee"), (payload.guest_fee_female, "guest_fee_female"))
        )
        cur.execute("SELECT member_id, payer_member_id FROM session_participants WHERE session_id = ?", (session_id,))
        now_payers = {int(r["member_id"]): r["payer_member_id"] for r in cur.fetchall()}
        if payload.participant_payers:
            changes_money = changes_money or any(
                now_payers.get(int(mid)) != (payer if payer and payer != mid else None)
                for mid, payer in payload.participant_payers.items()
                if int(mid) in now_payers
            )
        if changes_money:
            cost_lock.ensure_cost_writer(cur, access, session_id)
        if payload.participant_ids is not None and set(now_payers) != {int(m) for m in payload.participant_ids}:
            cost_lock.ensure_people_writer(cur, access, session_id)

        title = payload.title.strip() if payload.title is not None else row["title"]
        played_at = row["played_at"]
        if payload.played_at is not None and payload.played_at.strip() != str(row["played_at"] or ""):
            played_at = _play_day(payload.played_at)
            _guard_new_day(cur, access, row, played_at)
        parking_fee = payload.parking_fee if payload.parking_fee is not None else row["parking_fee"]
        guest_fee = payload.guest_fee if payload.guest_fee is not None else row["guest_fee"]
        guest_fee_female = (
            payload.guest_fee_female if payload.guest_fee_female is not None else row["guest_fee_female"]
        )
        notes = payload.notes.strip() if payload.notes is not None else row["notes"]
        status = payload.status if payload.status is not None else row["status"]
        start_time = _clock(payload.start_time)
        end_time = _clock(payload.end_time)
        cur.execute(
            "UPDATE sessions SET start_time = ?, end_time = ? WHERE id = ?",
            (
                row["start_time"] if start_time is None else start_time,
                row["end_time"] if end_time is None else end_time,
                session_id,
            ),
        )

        cur.execute(
            """
            UPDATE sessions
            SET title = ?, played_at = ?, parking_fee = ?, guest_fee = ?, guest_fee_female = ?, notes = ?,
                status = ?, updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime')
            WHERE id = ? AND group_id = ?
            """,
            (title, played_at, parking_fee, guest_fee, guest_fee_female, notes, status, session_id, access["group_id"]),
        )

        if payload.participant_ids is not None:
            pids = set(payload.participant_ids)
            _assert_members_in_group(cur, list(pids), access["group_id"])
            if payload.participant_payers:
                _assert_members_in_group(
                    cur,
                    [pid for pid in payload.participant_payers.values() if pid],
                    access["group_id"],
                )
            cur.execute("SELECT member_id, payer_member_id, is_guest FROM session_participants WHERE session_id = ?", (session_id,))
            existing_rows = cur.fetchall()
            existing_payers = {r["member_id"]: r["payer_member_id"] for r in existing_rows}
            existing_guest = {r["member_id"]: r["is_guest"] for r in existing_rows}
            new_guests = _guest_ids(cur, pids - set(existing_guest))
            # "Ai đi" (18/12/2026): the "chia đều" costs that cover everybody now, before any change.
            full_splits = []
            if payload.join_full_splits and existing_guest:
                cur.execute("SELECT id FROM expenses WHERE session_id = ? AND split_type = 'equal_split'", (session_id,))
                for expense in cur.fetchall():
                    cur.execute("SELECT member_id FROM expense_participants WHERE expense_id = ?", (expense["id"],))
                    if set(existing_guest) <= {int(r["member_id"]) for r in cur.fetchall()}:
                        full_splits.append(int(expense["id"]))

            # GM1–GM5: the person holding the group's money cannot leave the evening — the app
            # would no longer know where what people already sent has gone.
            gatherer = int(row["gather_member_id"] or 0)
            if gatherer and gatherer in set(existing_guest) - pids and _money_moved(cur, session_id):
                raise HTTPException(
                    status_code=409, detail="Người này đang gom tiền cho cả nhóm và đã có bạn chuyển, nên chưa bỏ khỏi buổi được."
                )

            cur.execute("DELETE FROM session_participants WHERE session_id = ?", (session_id,))
            # Someone the host took out is no longer "checked in"; scanning again puts them back.
            removed = set(existing_guest) - pids
            if removed:
                marks = ",".join("?" for _ in removed)
                cur.execute(f"DELETE FROM session_checkins WHERE session_id = ? AND member_id IN ({marks})", (session_id, *removed))
            for mid in pids:
                if payload.participant_payers is not None and mid in payload.participant_payers:
                    payer = payload.participant_payers[mid]
                else:
                    payer = existing_payers.get(mid)
                    if payer is None:
                        cur.execute("SELECT default_payer_id FROM members WHERE id = ?", (mid,))
                        d_row = cur.fetchone()
                        if d_row and d_row["default_payer_id"] and d_row["default_payer_id"] in pids:
                            payer = d_row["default_payer_id"]
                if payer == mid or (payer and payer not in pids):
                    payer = None
                is_guest = existing_guest[mid] if mid in existing_guest else (1 if mid in new_guests else 0)
                cur.execute(
                    "INSERT OR IGNORE INTO session_participants (session_id, member_id, payer_member_id, is_guest) VALUES (?, ?, ?, ?)",
                    (session_id, mid, payer, is_guest),
                )
            _prune_all_orphaned_expense_participants(cur, session_id=session_id)
            added = pids - set(existing_guest)
            if added and full_splits:
                # someone added after the costs were written shares them, as a QR check-in does
                cur.executemany(
                    "INSERT OR IGNORE INTO expense_participants (expense_id, member_id) VALUES (?, ?)",
                    [(eid, mid) for eid in full_splits for mid in sorted(added)],
                )

        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


@router.put("/api/sessions/{session_id}/participants/{member_id}/payer")
def set_participant_payer(session_id: int, member_id: int, payload: ParticipantPayerUpdate, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT s.updated_at
            FROM session_participants sp
            JOIN sessions s ON s.id = sp.session_id
            WHERE sp.session_id = ? AND sp.member_id = ? AND s.group_id = ?
            """,
            (session_id, member_id, access["group_id"]),
        )
        found = cur.fetchone()
        if not found:
            raise HTTPException(status_code=404, detail="Thành viên không nằm trong buổi đánh.")
        _guard_fresh(found["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)

        payer = payload.payer_member_id
        if payer == member_id:
            payer = None
        if payer is not None:
            cur.execute("SELECT 1 FROM session_participants WHERE session_id = ? AND member_id = ?", (session_id, payer))
            if not cur.fetchone():
                raise HTTPException(status_code=400, detail="Người trả thay phải cùng tham gia buổi đánh này.")

        cur.execute(
            "UPDATE session_participants SET payer_member_id = ? WHERE session_id = ? AND member_id = ?",
            (payer, session_id, member_id),
        )
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ? AND group_id = ?",
            (session_id, access["group_id"]),
        )
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


class ShuttleSplitIn(BaseModel):
    by_matches: bool


@router.put("/api/sessions/{session_id}/shuttle-split")
def set_shuttle_split(session_id: int, payload: ShuttleSplitIn, access: Dict[str, Any] = Depends(require_access)):
    """Đợt 8.3: share this session's shuttles by matches played (court stays per head)."""
    with db_cursor() as cur:
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        cur.execute(
            "UPDATE sessions SET shuttle_by_matches = ?, updated_at = datetime('now', 'localtime') WHERE id = ? AND group_id = ?",
            (1 if payload.by_matches else 0, session_id, access["group_id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


class SessionCloseIn(BaseModel):
    closed: bool = True
    base_updated_at: Optional[str] = None


@router.post("/api/sessions/{session_id}/close")
def close_session(session_id: int, payload: SessionCloseIn, access: Dict[str, Any] = Depends(require_access)):
    """18/12/2026 (mockup H2/H3): "Chốt" — the costs of this evening are done, the page moves
    on to collecting. No money changes here (the costs were written before), so a locked old
    evening is not refused; closed=false opens the costs again."""
    with db_cursor() as cur:
        cur.execute("SELECT updated_at, closed_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        if bool(payload.closed) != bool(row["closed_at"]):
            # L4–L5: "Mở lại chi phí" is the Trưởng / Phó nhóm's; a member phone "Chốt" only
            # where it may write the costs itself.
            if payload.closed:
                cost_lock.ensure_cost_writer(cur, access, session_id)
            else:
                ensure_host(access, "Chỉ Trưởng nhóm, Phó nhóm mở lại chi phí đã chốt.")
        if payload.closed and not row["closed_at"]:
            cur.execute("SELECT COUNT(*) AS n FROM expenses WHERE session_id = ?", (session_id,))
            if not int(cur.fetchone()["n"]):
                raise HTTPException(status_code=400, detail="Buổi chưa có khoản chi nào để chốt.")
        # closed_at: a time = "Chốt"; '' = opened again on purpose; NULL = never closed. An evening
        # from before "Chốt" existed (NULL, treated as done by the page) can be opened again too.
        reopening = not payload.closed and row["closed_at"] is None
        if reopening:
            ensure_host(access, "Chỉ Trưởng nhóm, Phó nhóm mở lại chi phí đã chốt.")
        if reopening or bool(payload.closed) != bool(row["closed_at"]):
            when = now_vn_text()
            cur.execute(
                "UPDATE sessions SET closed_at = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (when if payload.closed else "", session_id),
            )
            record_monetization_event(cur, "session_close", "close" if payload.closed else "reopen", group_id=access["group_id"])
            if payload.closed:
                full = _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))
                cost_lock.note_chot(cur, session_id, full, when)
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


@router.delete("/api/sessions/{session_id}")
def delete_session(session_id: int, base_updated_at: Optional[str] = None, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute("SELECT updated_at FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(row["updated_at"], base_updated_at)
        guard_session(cur, session_id)
        # Deleting an evening takes its paid marks with it: the Trưởng / Phó nhóm only.
        ensure_host(access, "Chỉ Trưởng nhóm, Phó nhóm xoá buổi.")
        full = _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))
        people = len(full["participants"])
        # The treasurer's surplus / shortfall rows hang on this evening's transfers (no cascade).
        cur.execute(
            "DELETE FROM fund_entries WHERE group_id = ? AND settlement_id IN (SELECT id FROM settlements WHERE session_id = ?)",
            (access["group_id"], session_id),
        )
        add_log(
            cur,
            access["group_id"],
            None,
            full["session"]["title"],
            full["session"]["played_at"],
            actor_of(access),
            [f"Xóa buổi (tổng chi {full['summary']['total_spent']:,}đ".replace(",", ".") + f", {people} người)"],
        )
        cur.execute("DELETE FROM sessions WHERE id = ? AND group_id = ?", (session_id, access["group_id"]))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        return {"ok": True}


@router.post("/api/sessions/{session_id}/expenses", status_code=201)
def create_expense(session_id: int, payload: ExpenseIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            "SELECT updated_at FROM sessions WHERE id = ? AND group_id = ?",
            (session_id, access["group_id"]),
        )
        session_row = cur.fetchone()
        if not session_row:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi đánh cầu.")
        _guard_fresh(session_row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        _assert_members_in_group(cur, _expense_member_ids(payload), access["group_id"])

        allowed_pids = _session_participant_ids(cur, session_id)
        stored_total = _compute_stored_total(payload, allowed_pids)
        cur.execute(
            """
            INSERT INTO expenses (session_id, category, title, split_type, payer_id, total_amount, parking_mode, unit_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                payload.category,
                payload.title.strip(),
                payload.split_type,
                payload.payer_id,
                stored_total,
                payload.parking_mode,
                payload.unit_fee,
            ),
        )
        expense_id = cur.lastrowid
        _write_expense_children(cur, expense_id, payload, allowed_pids)
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


@router.put("/api/expenses/{expense_id}")
def update_expense(expense_id: int, payload: ExpenseIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT e.session_id, s.updated_at
            FROM expenses e
            JOIN sessions s ON s.id = e.session_id
            WHERE e.id = ? AND s.group_id = ?
            """,
            (expense_id, access["group_id"]),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy khoản chi.")
        session_id = row["session_id"]
        _guard_fresh(row["updated_at"], payload.base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        _assert_members_in_group(cur, _expense_member_ids(payload), access["group_id"])

        allowed_pids = _session_participant_ids(cur, session_id)
        stored_total = _compute_stored_total(payload, allowed_pids)
        cur.execute(
            """
            UPDATE expenses
            SET category = ?, title = ?, split_type = ?, payer_id = ?,
                total_amount = ?, parking_mode = ?, unit_fee = ?
            WHERE id = ?
            """,
            (
                payload.category,
                payload.title.strip(),
                payload.split_type,
                payload.payer_id,
                stored_total,
                payload.parking_mode,
                payload.unit_fee,
                expense_id,
            ),
        )
        _write_expense_children(cur, expense_id, payload, allowed_pids)
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


@router.delete("/api/expenses/{expense_id}")
def delete_expense(expense_id: int, base_updated_at: Optional[str] = None, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT e.session_id, s.updated_at
            FROM expenses e
            JOIN sessions s ON s.id = e.session_id
            WHERE e.id = ? AND s.group_id = ?
            """,
            (expense_id, access["group_id"]),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy khoản chi.")
        session_id = row["session_id"]
        _guard_fresh(row["updated_at"], base_updated_at)
        guard_session(cur, session_id)
        cost_lock.ensure_cost_writer(cur, access, session_id)
        cur.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        cur.execute(
            "UPDATE sessions SET updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


@router.get("/api/debts")
def outstanding_debts(access: Dict[str, Any] = Depends(require_access)):
    """Everything still owed in the group, across sessions, one line per payer → receiver."""
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id FROM sessions
            WHERE group_id = ? AND status = 'open'
            ORDER BY played_at DESC, id DESC
            LIMIT ?
            """,
            (group_id, MAX_DEBT_SESSIONS),
        )
        session_ids = [int(row["id"]) for row in cur.fetchall()]
        # Loading a session also re-syncs its transfers and status, so amounts are current.
        fulls = [_load_session_full(cur, sid, group_id) for sid in session_ids]
        result = _outstanding_debts(fulls)
        attach_debt_codes(cur, group_id, result["pairs"])
    return result


@router.post("/api/settlements/mark-paid")
def mark_settlements_paid(payload: SettlementsPaidIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """Mark the given unpaid transfers of this group as paid (stale or foreign ids are skipped).
    R1–R4: only the person who receives them, the Trưởng nhóm or the Phó nhóm."""
    group_id = access["group_id"]
    ids = list(dict.fromkeys(int(i) for i in payload.settlement_ids))
    marks = ",".join("?" for _ in ids)
    paid_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    account_id = login_account_id(request)
    with db_cursor() as cur:
        cur.execute(
            f"""
            SELECT st.id, st.session_id, st.from_member_id, st.to_member_id, mt.name AS to_name
            FROM settlements st
            JOIN sessions s ON s.id = st.session_id
            JOIN members mt ON mt.id = st.to_member_id
            WHERE st.id IN ({marks}) AND s.group_id = ? AND st.is_paid = 0
            """,
            (*ids, group_id),
        )
        rows = cur.fetchall()
        says_me = request.headers.get("x-smashpay-me") or ""
        helpers = {}
        for to_id, to_name in {int(row["to_member_id"]): row["to_name"] for row in rows}.items():
            role = pay_marks.ensure_can_mark(cur, access, account_id, to_id, to_name)
            helpers[to_id] = pay_marks.helper_name(cur, access, account_id, role, to_id, says_me)
        found = [int(row["id"]) for row in rows]
        for row in rows:
            pay_marks.clear_unmark(cur, int(row["session_id"]), int(row["from_member_id"]), int(row["to_member_id"]))
            pay_marks.stamp(cur, int(row["id"]), access, helpers[int(row["to_member_id"])])
        if found:
            cur.execute(
                f"UPDATE settlements SET is_paid = 1, paid_at = ? WHERE id IN ({','.join('?' for _ in found)})",
                (paid_at, *found),
            )
        for session_id in sorted({int(row["session_id"]) for row in rows}):
            _load_session_full(cur, session_id, group_id, actor=actor_of(access))  # flips the session to "settled" when done
    return {"updated": len(found), "requested": len(ids)}


@router.patch("/api/settlements/{settlement_id}")
def toggle_settlement(
    settlement_id: int,
    payload: SettlementToggle,
    request: Request,
    background: BackgroundTasks,
    access: Dict[str, Any] = Depends(require_access),
):
    group_id = access["group_id"]
    account_id = login_account_id(request)
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT st.id, st.session_id, st.from_member_id, st.to_member_id, st.amount, st.is_paid, st.paid_at,
                   st.marked_key, st.marked_at, mf.name AS from_name, mt.name AS to_name, s.title, s.played_at, s.fund_marked_ids
            FROM settlements st
            JOIN sessions s ON s.id = st.session_id
            JOIN members mf ON mf.id = st.from_member_id
            JOIN members mt ON mt.id = st.to_member_id
            WHERE st.id = ? AND s.group_id = ?
            """,
            (settlement_id, group_id),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy giao dịch.")
        session_id = row["session_id"]
        frm, to = int(row["from_member_id"]), int(row["to_member_id"])
        role = pay_marks.ensure_can_mark(cur, access, account_id, to, row["to_name"])
        if payload.is_paid and int(row["is_paid"]) and payload.received is None:
            # Already paid, nothing new: keep the time and the surplus / shortfall row.
            return _load_session_full(cur, session_id, group_id, actor=actor_of(access))
        if not payload.is_paid and int(row["is_paid"]):
            via_fund = {int(i) for i in json.loads(row["fund_marked_ids"] or "[]")}
            if settlement_id in via_fund:
                raise HTTPException(
                    status_code=409,
                    detail="Lượt này đã trừ quỹ nhóm. Hoàn tác “Trừ quỹ” của buổi trước rồi mới bỏ đánh dấu.",
                )
            if payload.undo:
                pay_marks.undo(cur, row, access)
                _fund_difference(cur, settlement_id, group_id, None)
                return _load_session_full(cur, session_id, group_id, actor=actor_of(access))
        if payload.is_paid and payload.received is not None:
            amount = int(row["amount"])
            if int(payload.received) < 1000:
                raise HTTPException(status_code=400, detail="Số tiền đã nhận phải từ 1.000đ. Chưa nhận gì thì đừng đánh dấu đã trả.")
            if int(payload.received) > amount + 5_000_000:
                raise HTTPException(status_code=400, detail="Số tiền nhận lớn hơn nhiều so với phần phải trả — phần nộp thêm ghi ở Quỹ nhóm.")
        if payload.is_paid:
            pay_marks.clear_unmark(cur, session_id, frm, to)
        elif int(row["is_paid"]):
            # R3: taking a mark back says why; the payer sees who, when, and the money log keeps it.
            key, note = pay_marks.clean_reason(payload.reason, payload.note)
            by = pay_marks.actor_name(cur, group_id, role, account_id)
            pay_marks.record_unmark(cur, group_id, session_id, frm, to, int(row["amount"]), by, key, note)
            add_log(
                cur,
                group_id,
                session_id,
                row["title"],
                row["played_at"],
                actor_of(access),
                [f"{by} bỏ đánh dấu {row['from_name']} → {row['to_name']} {int(row['amount']):,}đ".replace(",", ".")
                 + f" · {pay_marks.reason_text(key, note)}"],
            )
        if payload.is_paid:
            paid_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            paid_at = None
        cur.execute(
            "UPDATE settlements SET is_paid = ?, paid_at = ?, marked_key = '', marked_at = '', marked_by = '' WHERE id = ?",
            (1 if payload.is_paid else 0, paid_at, settlement_id),
        )
        if payload.is_paid:
            says_me = request.headers.get("x-smashpay-me") or ""
            pay_marks.stamp(cur, settlement_id, access, pay_marks.helper_name(cur, access, account_id, role, to, says_me))
        entry_id = _fund_difference(cur, settlement_id, access["group_id"], payload.received if payload.is_paid else None)
        if entry_id:
            # Typed in by the treasurer (or a host): it waits for the payer like every fund row
            # written by hand (Q2) and counts at once.
            by = pay_marks.actor_name(cur, group_id, role, account_id)
            cur.execute(
                """
                UPDATE fund_entries SET confirm = 'pending', confirm_by = 'member', source = 'manual', added_by = ?,
                    added_role = ?, added_device = ?, asked_at = ?
                WHERE id = ?
                """,
                (by, "holder" if role == "receiver" else "leader" if access.get("is_leader") else "deputy",
                 fund_confirm.device_hash(request.headers.get("x-device-key") or ""), now_vn_text(), entry_id),
            )
            background.add_task(fund_confirm.notify, int(group_id), int(entry_id), "ask")

        return _load_session_full(cur, session_id, access["group_id"], actor=actor_of(access))


def _fund_difference(cur, settlement_id: int, group_id: int, received: Optional[int]) -> Optional[int]:
    """8.1: paid more or less than asked to the fund holder → the difference stays on the
    payer's fund balance (credit for next time, or a negative balance) instead of
    sending small change back and forth. Un-marking takes the row away again."""
    cur.execute("DELETE FROM fund_entries WHERE settlement_id = ? AND group_id = ?", (settlement_id, group_id))
    if received is None:
        return None
    cur.execute(
        """
        SELECT st.amount, st.from_member_id, st.to_member_id, s.title, s.played_at
        FROM settlements st JOIN sessions s ON s.id = st.session_id
        WHERE st.id = ? AND s.group_id = ?
        """,
        (settlement_id, group_id),
    )
    st = cur.fetchone()
    diff = int(received) - int(st["amount"])
    if diff == 0:
        return None
    cur.execute("SELECT holder_member_id FROM fund_settings WHERE group_id = ?", (group_id,))
    row = cur.fetchone()
    if not row or row["holder_member_id"] is None or int(row["holder_member_id"]) != int(st["to_member_id"]):
        raise HTTPException(
            status_code=400,
            detail="Phần chuyển dư / thiếu chỉ ghi được vào quỹ khi người nhận là thủ quỹ. Nhóm chưa có quỹ thì đánh dấu đã trả như thường.",
        )
    when = str(st["played_at"] or "")[:10]
    label = f"{st['title']} {when[8:10]}/{when[5:7]}" if len(when) == 10 else str(st["title"])
    cur.execute(
        """
        INSERT INTO fund_entries (group_id, member_id, kind, amount, note, entry_date, settlement_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            group_id,
            int(st["from_member_id"]),
            "deposit" if diff > 0 else "withdraw",
            diff,
            f"{'Chuyển dư' if diff > 0 else 'Chuyển thiếu'} · {label}"[:120],
            today_vn(),
            settlement_id,
        ),
    )
    return cur.lastrowid
