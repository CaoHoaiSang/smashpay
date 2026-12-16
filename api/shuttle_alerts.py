"""Kho cầu, nhắc mua đúng lúc (15/12/2026): the "sắp hết cầu" pushes.

Who is told: only phones that tapped "Bật nhắc" in the Kho cầu card (push_subscriptions.stock).
When: shuttle_habits.due_stage (right after the stock runs short, then 2 days and 1 day
before the next evening; never at night, once a day at most).
The table shuttle_alerts keeps one row per group while its stock is short, so a reminder
is not sent twice; the row goes when the stock is fine again.

routes_shuttles imports nothing from here at module level (it calls in from its handlers),
so this module may import its helpers.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import push_notify
import shuttle_habits
from api.routes_push import _after_send
from database import db_cursor
from monetization import VN_TZ, record_monetization_event

log = logging.getLogger("smashpay.shuttle_alerts")

TICK_SECONDS = 600
FIRST_TICK_SECONDS = 90


def now_vn() -> datetime:
    return datetime.now(VN_TZ).replace(tzinfo=None)


def alert_row(cur, group_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM shuttle_alerts WHERE group_id = ?", (group_id,))
    row = cur.fetchone()
    return dict(row) if row else {}


def snooze(cur, group_id: int, today) -> str:
    """ "Nhắc lại ngày mai": no push for this group until tomorrow."""
    until = (today + timedelta(days=shuttle_habits.SNOOZE_DAYS)).isoformat()
    cur.execute(
        """
        INSERT INTO shuttle_alerts (group_id, low_since, snooze_until) VALUES (?, datetime('now', 'localtime'), ?)
        ON CONFLICT(group_id) DO UPDATE SET snooze_until = excluded.snooze_until
        """,
        (group_id, until),
    )
    return until


def _subscribers(cur, group_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM push_subscriptions WHERE group_id = ? AND stock = 1", (group_id,))
    return [dict(r) for r in cur.fetchall()]


def process_group(group_id: int, now: Optional[datetime] = None, writer_device: str = "") -> Optional[str]:
    """Send the reminder that is due for one group, if any. Returns the stage sent
    ("first", "d2", "d1") or None. `writer_device` (hash) is the phone that just recorded
    the evening's shuttles: it already shows the pop-up, so the first push skips it."""
    from api.routes_shuttles import stock_info  # late: routes_shuttles calls into this module

    if not push_notify.enabled():
        return None
    now = now or now_vn()
    today = now.date()
    with db_cursor() as cur:
        subs = _subscribers(cur, group_id)
        info = stock_info(cur, group_id, today)
        row = alert_row(cur, group_id)
        if not info["alert"]:
            if row:
                cur.execute("DELETE FROM shuttle_alerts WHERE group_id = ?", (group_id,))
            return None
        if not subs:
            return None
        if not row:
            cur.execute(
                "INSERT OR IGNORE INTO shuttle_alerts (group_id, low_since) VALUES (?, ?)",
                (group_id, now.strftime("%Y-%m-%d %H:%M:%S")),
            )
            row = alert_row(cur, group_id)
        next_on = shuttle_habits._as_date(info.get("next_play"))
        stage = shuttle_habits.due_stage(now, info.get("days_to_play"), next_on, row)
        if not stage:
            return None
        cur.execute("SELECT name FROM groups WHERE id = ?", (group_id,))
        group = cur.fetchone()
        # Marked before sending: a slow push service must not make the next tick send it again.
        # The date test makes two passes at the same moment (the tick and a save) send once.
        reminded = "" if stage == "first" or next_on is None else shuttle_habits.stage_key(next_on, int(info["days_to_play"]))
        cur.execute(
            """
            UPDATE shuttle_alerts SET pushes = pushes + 1, last_push_on = ?,
                first_sent_at = COALESCE(first_sent_at, ?),
                reminded_for = CASE WHEN ? != '' THEN ? ELSE reminded_for END
            WHERE group_id = ? AND COALESCE(last_push_on, '') != ?
            """,
            (today.isoformat(), now.strftime("%Y-%m-%d %H:%M:%S"), reminded, reminded, group_id, today.isoformat()),
        )
        if cur.rowcount != 1:
            return None
    message = shuttle_habits.stock_message(info, group["name"] if group else "", group_id)
    sent = 0
    for sub in subs:
        if stage == "first" and writer_device and sub["device_hash"] == writer_device:
            continue
        result = push_notify.send(sub, message, ttl=push_notify.STOCK_TTL_SECONDS, urgency="normal")
        _after_send(sub, result, None)
        sent += result == "ok"
    if sent:
        with db_cursor() as cur:
            record_monetization_event(cur, "push", f"stock_{stage}", group_id=group_id)
    return stage


def run_due(now: Optional[datetime] = None) -> int:
    """One pass over every group with a phone that asked for stock reminders."""
    if not push_notify.enabled():
        return 0
    with db_cursor() as cur:
        cur.execute("SELECT DISTINCT group_id FROM push_subscriptions WHERE stock = 1")
        groups = [int(r["group_id"]) for r in cur.fetchall()]
    sent = 0
    for group_id in groups:
        try:
            sent += process_group(group_id, now) is not None
        except Exception:  # one group's bad data must not stop the others
            log.exception("stock reminder failed for group %s", group_id)
    return sent


async def reminder_loop() -> None:
    """Started by main.lifespan when push is on. One process only (like rate_limit)."""
    await asyncio.sleep(FIRST_TICK_SECONDS)
    while True:
        try:
            await asyncio.to_thread(run_due)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("stock reminder pass failed")
        await asyncio.sleep(TICK_SECONDS)
