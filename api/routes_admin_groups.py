"""Site-owner directory. Explicit projections keep group/member credentials private."""

from collections import Counter
from datetime import date, timedelta
from typing import Literal
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query

from api.deps import require_admin
from database import db_cursor
from monetization import pro_is_active, today_vn
from potential import source_of

router = APIRouter(dependencies=[Depends(require_admin)])


def _fold(value):
    return "".join(c for c in unicodedata.normalize("NFD", value.strip().casefold().replace("đ", "d"))
                   if unicodedata.category(c) != "Mn")


def _day(value):
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def _directory(cur):
    """A bounded number of grouped scans, independent of the number of groups."""
    today = today_vn()
    cur.execute("SELECT id, name, created_at, plan, pro_until, pro_trial_until FROM groups")
    rows = [dict(r) for r in cur.fetchall()]
    duplicates = Counter(r["name"].strip().casefold() for r in rows)
    cur.execute("SELECT group_id, COUNT(*) AS n, MAX(played_at) AS last_played FROM sessions GROUP BY group_id")
    sessions = {r["group_id"]: dict(r) for r in cur.fetchall()}
    cur.execute("SELECT group_id, COUNT(*) AS n FROM members WHERE is_active = 1 GROUP BY group_id")
    members = {r["group_id"]: r["n"] for r in cur.fetchall()}
    cur.execute("SELECT group_id, COUNT(*) AS n FROM access_tokens GROUP BY group_id")
    devices = {r["group_id"]: r["n"] for r in cur.fetchall()}
    cur.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'account_links'")
    logins = {}
    if cur.fetchone():
        cur.execute("SELECT group_id, COUNT(DISTINCT account_id) AS n FROM account_links GROUP BY group_id")
        logins = {r["group_id"]: r["n"] for r in cur.fetchall()}
    items = []
    for r in rows:
        gid = r["id"]
        until = r["pro_until"] or ""
        active = pro_is_active(r["plan"], until, today)
        state = ("trial" if r["pro_trial_until"] and until == r["pro_trial_until"] else "pro") if active else (
            "expired" if _day(until) and _day(until) < today else "free")
        items.append({
            "id": gid, "name": r["name"], "created_at": r["created_at"],
            "last_played": sessions.get(gid, {}).get("last_played"),
            "sessions": sessions.get(gid, {}).get("n", 0), "members": members.get(gid, 0),
            "devices": devices.get(gid, 0), "logins": logins.get(gid, 0),
            "plan": {"state": state, "until": until or None},
            "dup_name": duplicates[r["name"].strip().casefold()] - 1,
            "created_days": (today - (_day(r["created_at"]) or today)).days,
        })
    return items


def _matches_filter(item, name, today):
    last = _day(item["last_played"])
    if name == "pro":
        return item["plan"]["state"] == "pro"
    if name == "trial":
        return item["plan"]["state"] == "trial"
    if name == "new":
        return 0 <= item["created_days"] < 7
    if name == "sleeping":
        return item["created_days"] > 30 and (last is None or last < today - timedelta(days=29))
    return True


def _groups_by_transfer(query):
    """Groups a bank transfer note points at: "PRO XTR3WD" holds the invite code (current, or the
    one on an earlier PRO request). Matched here only; the codes never leave the server."""
    words = {w.upper() for w in re.findall(r"[A-Za-z0-9]{4,}", query)}
    hits = set()
    with db_cursor() as cur:
        if words:
            marks = ",".join("?" * len(words))
            cur.execute(f"SELECT id FROM groups WHERE UPPER(invite_code) IN ({marks})", tuple(words))
            hits |= {r["id"] for r in cur.fetchall()}
        if len(query) >= 4:
            cur.execute("SELECT DISTINCT group_id FROM pro_requests WHERE group_id IS NOT NULL AND INSTR(UPPER(transfer_note), ?) > 0",
                        (query.upper(),))
            hits |= {r["group_id"] for r in cur.fetchall()}
    return hits


@router.get("/api/admin/groups")
def list_admin_groups(
    q: str = Query("", max_length=200),
    filter: Literal["all", "pro", "trial", "new", "sleeping"] = "all",
    sort: Literal["active", "created", "members", "sessions", "name"] = "active",
    offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
):
    today = today_vn()
    with db_cursor() as cur:
        items = _directory(cur)
        cur.execute("SELECT COUNT(DISTINCT group_id) AS n FROM sessions WHERE substr(played_at, 1, 10) BETWEEN ? AND ?",
                    ((today - timedelta(days=6)).isoformat(), today.isoformat()))
        active = cur.fetchone()["n"]
    counts = {f: sum(_matches_filter(i, f, today) for i in items) for f in ("all", "pro", "trial", "new", "sleeping")}
    query = q.strip()
    if query:
        if re.fullmatch(r"#?\d+", query):
            items = [i for i in items if i["id"] == int(query.lstrip("#"))]
        else:
            paid = _groups_by_transfer(query)
            items = [i for i in items if i["id"] in paid or _fold(query) in _fold(i["name"])]
    items = [i for i in items if _matches_filter(i, filter, today)]
    if sort == "name":
        items.sort(key=lambda i: (_fold(i["name"]), -i["id"]))
    else:
        field = {"active": "last_played", "created": "created_at", "members": "members", "sessions": "sessions"}[sort]
        items.sort(key=lambda i: (i[field] or "", i["id"]) if sort in ("active", "created") else (i[field], i["id"]), reverse=True)
    return {"total": len(items), "counts": counts, "active_7d": active, "items": items[offset:offset + limit]}


@router.get("/api/admin/groups/{group_id}")
def admin_group_detail(group_id: int):
    with db_cursor() as cur:
        item = next((i for i in _directory(cur) if i["id"] == group_id), None)
        if item is None:
            raise HTTPException(404, "Không tìm thấy nhóm.")
        cur.execute("SELECT referred_by, pro_trial_until, invite_code, owner_code, ref_code, came_from, owner_invited FROM groups WHERE id = ?", (group_id,))
        group = dict(cur.fetchone())
        # Tiềm năng (mẫu TN5): where the group came from + the owner's switch "Nhóm bạn mời".
        item["owner_invited"] = bool(group["owner_invited"])
        item["came_from"] = group["came_from"] or ("ref" if group["referred_by"] else "")
        item["source"] = source_of(group["owner_invited"], group["came_from"], group["referred_by"])
        cur.execute("SELECT id, name FROM groups WHERE id = ?", (group["referred_by"],))
        ref = cur.fetchone()
        item["referred_by"] = dict(ref) if ref else None
        cur.execute("SELECT COUNT(*) AS n FROM groups WHERE referred_by = ?", (group_id,))
        item["referrals"] = cur.fetchone()["n"]
        item["trial_until"] = group["pro_trial_until"] or None
        cur.execute("""SELECT id, created_at, plan_id, plan_label, days, price, status, transfer_note
                       FROM pro_requests WHERE group_id = ?
                       ORDER BY id DESC LIMIT 20""", (group_id,))
        history = [dict(r) for r in cur.fetchall()]
        # Legacy payment notes contain the invite code. Preserve the useful note but redact
        # credentials, even in free-text fields; this directory must never expose them.
        secrets = [group[k] for k in ("invite_code", "owner_code", "ref_code") if group[k]]
        for row in history:
            for field in ("transfer_note", "plan_id", "plan_label"):
                for secret in secrets:
                    row[field] = re.sub(re.escape(secret), "[đã ẩn]", row[field], flags=re.IGNORECASE)
        item["pro_history"] = history
        # Admin taps (+30 / +365 / gift / off), trials and referral rewards: no request row for these.
        cur.execute("""SELECT created_at, event_type, target_id FROM monetization_events
                       WHERE group_id = ? AND event_type IN ('pro_admin', 'pro_trial', 'pro_referral_reward')
                       ORDER BY id DESC LIMIT 20""", (group_id,))
        item["pro_events"] = [{"at": r["created_at"], "kind": r["event_type"],
                               "value": r["target_id"] if r["event_type"] != "pro_referral_reward" else ""}
                              for r in cur.fetchall()]
    return item


@router.get("/api/admin/overview")
def admin_overview():
    today = today_vn()
    month = today.strftime("%Y-%m")
    with db_cursor() as cur:
        cur.execute("""SELECT COUNT(DISTINCT CASE WHEN substr(played_at, 1, 10) BETWEEN ? AND ? THEN group_id END) AS current,
                       COUNT(DISTINCT CASE WHEN substr(played_at, 1, 10) BETWEEN ? AND ? THEN group_id END) AS previous
                       FROM sessions""", ((today - timedelta(days=6)).isoformat(), today.isoformat(),
                                           (today - timedelta(days=13)).isoformat(), (today - timedelta(days=7)).isoformat()))
        active = dict(cur.fetchone())
        cur.execute("""SELECT COUNT(*) AS n, COUNT(referred_by) AS referrals FROM groups
                       WHERE substr(created_at, 1, 7) = ?""", (month,))
        new = dict(cur.fetchone())
        # updated_at records the latest status change, not an immutable payment date.
        # It is the available completion timestamp; no separate received_at exists.
        cur.execute("SELECT COALESCE(SUM(price), 0) AS n FROM pro_requests WHERE status = 'done' AND substr(updated_at, 1, 7) = ?", (month,))
        received = cur.fetchone()["n"]
        cur.execute("SELECT plan, pro_until FROM groups")
        pro = sum(pro_is_active(r["plan"], r["pro_until"], today) for r in cur.fetchall())
        cur.execute("""SELECT CASE WHEN event_type = 'advisor_click' THEN 'advisor'
                       WHEN target_id = 'shuttle' THEN 'shuttle' ELSE 'affiliate' END AS source, COUNT(*) AS n
                       FROM monetization_events WHERE event_type IN ('affiliate_click', 'advisor_click')
                       AND substr(created_at, 1, 7) = ? GROUP BY source ORDER BY n DESC, source LIMIT 2""", (month,))
        sources = [{"source": r["source"], "count": r["n"]} for r in cur.fetchall()]
        cur.execute("SELECT COUNT(*) AS n FROM monetization_events WHERE event_type IN ('affiliate_click', 'advisor_click') AND substr(created_at, 1, 7) = ?", (month,))
        clicks = cur.fetchone()["n"]
    return {"month": month, "active_groups_7d": active["current"], "active_groups_previous_7d": active["previous"],
            "new_groups_month": new["n"], "new_groups_referred_month": new["referrals"],
            "pro_received_month": received, "pro_groups_active": pro,
            "affiliate_clicks_month": clicks, "affiliate_sources": sources}
