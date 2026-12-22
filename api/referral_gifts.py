"""Grant the mutual referral gift (Đợt 5.6): both groups get pro.referral_days of PRO once
the referred group has played pro.referral_gift_sessions real evenings. Checked lazily when
a phone of the referred group opens the app (GET /api/group) or its owner opens the PRO card.
"""

from datetime import date, timedelta
from typing import Any, Dict, Optional

import evidence as ev
from api import evidence_data as evd

from monetization import extend_pro_until, feature_on, pro_plans, pro_settings, record_monetization_event, today_vn
from referral_gift import DEFAULT_GIFT_SESSIONS, MAX_REFERRER_GIFTS_PER_YEAR, progress


def gift_settings() -> Dict[str, int]:
    pro = pro_settings()
    # Rà 20/12/2026 (F05): a free PRO month that four fresh browsers can earn — off until the owner turns it on.
    if not feature_on("referral_gift"):
        return {"need": 0, "days": 0}
    selling = bool(pro.get("enabled")) and bool(pro_plans(pro))
    need = int(pro.get("referral_gift_sessions", DEFAULT_GIFT_SESSIONS) or 0)
    days = int(pro.get("referral_days") or 0)
    if not selling or need <= 0 or days <= 0:
        return {"need": 0, "days": 0}
    return {"need": need, "days": days}


def _sessions(cur, group_id: int):
    """The group's evenings with `devices` = QR check-in phones never seen in the referring group."""
    cur.execute(
        """
        SELECT s.id, substr(s.created_at, 1, 10) AS created, substr(s.played_at, 1, 10) AS played,
               (SELECT COUNT(*) FROM session_participants sp WHERE sp.session_id = s.id) AS people,
               COALESCE((SELECT SUM(e.total_amount) FROM expenses e WHERE e.session_id = s.id), 0) AS total
        FROM sessions s WHERE s.group_id = ? AND COALESCE(s.is_template, 0) = 0
        """,
        (group_id,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT referred_by FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    referrer = int(row["referred_by"]) if row and row["referred_by"] else 0
    theirs = evd.group_devices(cur, [referrer], date(2000, 1, 1)).get(referrer, set()) if referrer else set()
    phones = evd.session_devices(cur, [r["id"] for r in rows])
    for r in rows:
        r["devices"] = ev.fresh(phones.get(int(r["id"]), set()), theirs)
    return rows


def _gifted(cur, group_id: int) -> bool:
    cur.execute("SELECT 1 FROM referral_gifts WHERE referred_group_id = ?", (group_id,))
    return bool(cur.fetchone())


def _since(cur) -> str:
    cur.execute("SELECT value FROM app_settings WHERE key = 'referral_gift_since'")
    row = cur.fetchone()
    return row["value"] if row else ""


def gift_progress(cur, group_id: int) -> Optional[Dict[str, Any]]:
    """For the referred group's owner: who invited us and how many real evenings are left."""
    cfg = gift_settings()
    if not cfg["need"]:
        return None
    cur.execute(
        """
        SELECT g.referred_by, g.created_at, r.name AS referrer_name
        FROM groups g LEFT JOIN groups r ON r.id = g.referred_by WHERE g.id = ?
        """,
        (group_id,),
    )
    row = cur.fetchone()
    if not row or not row["referred_by"] or not row["referrer_name"]:
        return None
    if str(row["created_at"] or "") < _since(cur) and not _gifted(cur, group_id):
        return None
    return {
        "from_name": row["referrer_name"],
        "days": cfg["days"],
        "rewarded": _gifted(cur, group_id),
        **progress(_sessions(cur, group_id), cfg["need"], today_vn()),
    }


def maybe_grant(cur, group_id: int) -> Optional[Dict[str, Any]]:
    """Give the gift if this group is a referred group that just became real. Once per group.

    The invited group always gets its month. The referrer gets one too unless it was
    already thanked for this group when the group paid for PRO (groups.referral_rewarded),
    and at most MAX_REFERRER_GIFTS_PER_YEAR times a year."""
    cur.execute("SELECT * FROM groups WHERE id = ?", (group_id,))
    group = cur.fetchone()
    if not group or not group["referred_by"] or int(group["referred_by"]) == int(group_id):
        return None
    if str(group["created_at"] or "") < _since(cur):
        return None
    cfg = gift_settings()
    if not cfg["need"]:
        return None
    cur.execute("SELECT 1 FROM referral_gifts WHERE referred_group_id = ?", (group_id,))
    if cur.fetchone():
        return None
    if not progress(_sessions(cur, group_id), cfg["need"], today_vn())["ready"]:
        return None
    # Claim the row first, so two phones opening the app at once cannot both give the gift.
    cur.execute(
        "INSERT OR IGNORE INTO referral_gifts (referred_group_id, referrer_group_id, days, granted_at) VALUES (?, ?, ?, ?)",
        (group_id, group["referred_by"], cfg["days"], today_vn().isoformat()),
    )
    if cur.rowcount != 1:
        return None
    cur.execute("SELECT * FROM groups WHERE id = ?", (group["referred_by"],))
    referrer = cur.fetchone()
    days = cfg["days"]
    mine_until = extend_pro_until(group["pro_until"] if group["plan"] == "pro" else None, days)
    cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", (mine_until, group_id))
    their_until = ""
    thanked_before = bool(int(group["referral_rewarded"] or 0))
    cur.execute("UPDATE groups SET referral_rewarded = 1 WHERE id = ?", (group_id,))
    if referrer and not thanked_before:
        since = (today_vn() - timedelta(days=365)).isoformat()
        cur.execute(
            "SELECT COUNT(*) AS n FROM referral_gifts WHERE referrer_group_id = ? AND referrer_until != '' AND granted_at >= ?",
            (referrer["id"], since),
        )
        if int(cur.fetchone()["n"]) < MAX_REFERRER_GIFTS_PER_YEAR:
            their_until = extend_pro_until(referrer["pro_until"] if referrer["plan"] == "pro" else None, days)
            cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", (their_until, referrer["id"]))
    cur.execute(
        "UPDATE referral_gifts SET referred_until = ?, referrer_until = ? WHERE referred_group_id = ?",
        (mine_until, their_until, group_id),
    )
    record_monetization_event(cur, "pro_referral_gift", "referred", group_id=group_id)
    if their_until:
        record_monetization_event(cur, "pro_referral_gift", "referrer", group_id=int(referrer["id"]))
    return {"days": days, "pro_until": mine_until, "referrer_until": their_until}


def recent_gifts(cur, group_id: int, days: int = 10):
    """Gifts this group received in the last `days` days (for the thank-you notice)."""
    since = (today_vn() - timedelta(days=days)).isoformat()
    cur.execute(
        """
        SELECT rg.*, a.name AS referred_name, b.name AS referrer_name
        FROM referral_gifts rg
        LEFT JOIN groups a ON a.id = rg.referred_group_id
        LEFT JOIN groups b ON b.id = rg.referrer_group_id
        WHERE (rg.referred_group_id = ? OR (rg.referrer_group_id = ? AND rg.referrer_until != '')) AND rg.granted_at >= ?
        ORDER BY rg.granted_at DESC
        """,
        (group_id, group_id, since),
    )
    return [dict(r) for r in cur.fetchall()]
