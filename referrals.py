"""Group-to-group referral links (?ref=CODE).

Each group gets a public referral code that is separate from its invite/owner codes, so
sharing it never lets anyone into the group. A new group created from a ?ref= link stores
the referring group's id in groups.referred_by; the site owner sees the totals in
/#admin-stats (by group id only, no names).
"""

from typing import Any, Dict, Optional

from database import make_code

REF_CODE_LENGTH = 6


def normalize_ref(raw: Any) -> str:
    code = "".join(ch for ch in str(raw or "").upper() if ch.isalnum())
    return code if 4 <= len(code) <= 12 else ""


def ensure_ref_code(cur, group_id: int) -> str:
    """Return the group's referral code, creating it on first use."""
    cur.execute("SELECT ref_code FROM groups WHERE id = ?", (group_id,))
    row = cur.fetchone()
    if not row:
        return ""
    if row["ref_code"]:
        return row["ref_code"]
    for _ in range(8):
        code = make_code(REF_CODE_LENGTH)
        cur.execute("SELECT 1 FROM groups WHERE ref_code = ?", (code,))
        if cur.fetchone():
            continue
        cur.execute("UPDATE groups SET ref_code = ? WHERE id = ? AND ref_code IS NULL", (code, group_id))
        cur.execute("SELECT ref_code FROM groups WHERE id = ?", (group_id,))
        return cur.fetchone()["ref_code"] or ""
    return ""


def resolve_referrer(cur, raw: Any) -> Optional[int]:
    code = normalize_ref(raw)
    if not code:
        return None
    cur.execute("SELECT id FROM groups WHERE ref_code = ?", (code,))
    row = cur.fetchone()
    return int(row["id"]) if row else None


def referral_summary(cur, group_id: int) -> Dict[str, Any]:
    code = ensure_ref_code(cur, group_id)
    cur.execute("SELECT COUNT(*) FROM groups WHERE referred_by = ?", (group_id,))
    return {"ref_code": code, "referred_groups": int(cur.fetchone()[0] or 0)}


def collect_referral_stats(cur) -> Dict[str, Any]:
    def scalar(query: str) -> int:
        cur.execute(query)
        row = cur.fetchone()
        return int(row[0] or 0) if row else 0

    cur.execute(
        """
        SELECT g.referred_by AS group_id,
               COUNT(*) AS total,
               SUM(CASE WHEN EXISTS (SELECT 1 FROM sessions s WHERE s.group_id = g.id) THEN 1 ELSE 0 END) AS active
        FROM groups g
        WHERE g.referred_by IS NOT NULL
        GROUP BY g.referred_by
        ORDER BY total DESC, group_id ASC
        LIMIT 10
        """
    )
    top = [
        {"group_id": int(row["group_id"]), "total": int(row["total"] or 0), "active": int(row["active"] or 0)}
        for row in cur.fetchall()
    ]
    # Where the ?ref= link was opened: the pay page after paying, the saved QR picture,
    # the recap cards… ("" = an older link or the "Giới thiệu" button).
    cur.execute(
        "SELECT COALESCE(ref_source, '') AS src, COUNT(*) AS n FROM groups WHERE referred_by IS NOT NULL GROUP BY COALESCE(ref_source, '') ORDER BY n DESC"
    )
    by_source = [{"source": row["src"], "groups": int(row["n"] or 0)} for row in cur.fetchall()]
    cur.execute(
        "SELECT target_id AS src, COUNT(*) AS n FROM monetization_events WHERE event_type = 'ref_open' GROUP BY target_id ORDER BY n DESC LIMIT 12"
    )
    opens = {row["src"] or "": int(row["n"] or 0) for row in cur.fetchall()}
    for row in by_source:
        row["opens"] = opens.pop(row["source"], 0)
    by_source.extend({"source": src, "groups": 0, "opens": n} for src, n in opens.items())
    return {
        "by_source": by_source,
        "groups_referred": scalar("SELECT COUNT(*) FROM groups WHERE referred_by IS NOT NULL"),
        "groups_referred_30d": scalar(
            """
            SELECT COUNT(*) FROM groups
            WHERE referred_by IS NOT NULL AND created_at >= datetime('now', 'localtime', '-30 days')
            """
        ),
        "groups_with_ref_link": scalar("SELECT COUNT(*) FROM groups WHERE ref_code IS NOT NULL"),
        "top_referrers": top,
    }
