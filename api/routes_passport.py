"""Hộ chiếu trình độ (đợt 2, 19/12/2026, owner approved mockups P1–P3). Pure part: level_passport.py.

- GET /api/profile/passport — the logged-in person's own level, where it comes from, and the
  "Gửi kèm khi ghi tên nhóm khác" switch (off by default: sending it is their choice, Luật 91/2025).
- PUT /api/profile/passport {share} — that switch (cookie + X-SmashPay-App).
- GET /api/signups/{id}/entries/{entry_id}/passport — the host of the group a passport was sent
  to: level, counts and tonight's pairing seed. Never which groups the person plays in.

A passport travels only when its owner ticked it on that sign-up (signup_entries.passport_account),
and stops showing the moment they turn sharing off. The guest member a sign-up creates keeps the
account (never returned) so the votes of that group count toward the passport, and keeps the
level seen that night for pairing (members.passport_level).
"""

from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

import evidence as ev
import level_passport as lp
from api import consents, evidence_data
from api.deps import login_account_id, require_owner
from database import db_cursor
from guest_levels import CROWD_DAYS, LEVEL_SCALE, level_from_elo
from monetization import feature_on, record_monetization_event, today_vn

SWITCH = "passport"  # rà 20/12/2026: off until the owner has watched it once
from rating import compute_ratings

router = APIRouter()

APP_HEADER = "x-smashpay-app"


class PassportShareIn(BaseModel):
    share: bool = False


def _login(request: Request, write: bool) -> int:
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới có hộ chiếu trình độ.")
    return int(account_id)


def _homes(cur, account_id: int) -> List[Tuple[int, int]]:
    """(group, member) of the names this account holds (host approved)."""
    cur.execute("SELECT group_id, member_id FROM name_claims WHERE account_id = ? AND status = 'approved'", (int(account_id),))
    return [(int(r["group_id"]), int(r["member_id"])) for r in cur.fetchall()]


def _visits(cur, account_id: int) -> List[Tuple[int, int]]:
    """(group, member) of the guests created from sign-ups that carried this passport."""
    cur.execute("SELECT group_id, id FROM members WHERE passport_account = ?", (int(account_id),))
    return [(int(r["group_id"]), int(r["id"])) for r in cur.fetchall()]


def _elo(cur, homes: List[Tuple[int, int]]) -> Optional[Dict[str, Any]]:
    from api.routes_levels import group_anchor  # late: routes_levels imports deps → db
    from api.routes_matches import _load_matches

    best, groups = None, 0
    for gid, mid in homes:
        stats = compute_ratings(_load_matches(cur, gid))["players"].get(mid)
        if not stats or int(stats["matches"]) < lp.MIN_MATCHES:
            continue
        groups += 1
        if best is None or int(stats["matches"]) > best["matches"]:
            best = {"group_id": gid, "matches": int(stats["matches"]), "rating": int(stats["rating"])}
    if not best:
        return None
    anchor = group_anchor(cur, best["group_id"])["level"]
    return {"level": level_from_elo(best["rating"], anchor), "matches": best["matches"], "rating": best["rating"], "groups": groups}


def _crowd(cur, homes: List[Tuple[int, int]], visits: List[Tuple[int, int]]) -> Dict[str, Any]:
    """Votes from groups the person visited. The groups they hold a name in, and any group sharing
    most of its phones with one of those (evidence.clusters), do not count: friends vouching."""
    members = sorted({m for _, m in homes} | {m for _, m in visits})
    out = {"level": "", "votes": 0, "agree": 0, "groups": 0}
    if not members:
        return out
    since = (today_vn() - timedelta(days=CROWD_DAYS)).isoformat()
    marks = ",".join("?" * len(members))
    cur.execute(
        f"""
        SELECT v.implied, s.group_id FROM level_votes v JOIN sessions s ON s.id = v.session_id
        WHERE v.guest_member_id IN ({marks}) AND substr(s.played_at, 1, 10) >= ?
        """,
        (*members, since),
    )
    rows = [(r["implied"], int(r["group_id"])) for r in cur.fetchall() if r["implied"] in LEVEL_SCALE]
    if not rows:
        return out
    look = today_vn() - timedelta(days=ev.LOOKBACK_DAYS * 3)
    home_ids = {g for g, _ in homes}
    excluded = set(home_ids)
    for gid in home_ids:
        found = evidence_data.neighbours(cur, gid, look)
        roots = ev.clusters(found)
        excluded |= {g for g, root in roots.items() if root == roots.get(gid)}
    rows = [(lv, g) for lv, g in rows if g not in excluded]
    if not rows:
        return out
    vote_groups = {g for _, g in rows}
    roots = ev.clusters(evidence_data.group_devices(cur, vote_groups, look))
    out["votes"] = len(rows)
    out["groups"] = len({roots.get(g, g) for g in vote_groups})
    found = lp.crowd(lv for lv, _ in rows)
    if found:
        out["level"], out["agree"] = found["level"], int(found["agree"])
    return out


def passport(cur, account_id: int) -> Dict[str, Any]:
    cur.execute("SELECT level, passport_share FROM account_profiles WHERE account_id = ?", (int(account_id),))
    row = cur.fetchone()
    self_level = (row["level"] if row else "") or ""
    homes = _homes(cur, account_id)
    elo = _elo(cur, homes)
    crowd = _crowd(cur, homes, _visits(cur, account_id))
    combined = lp.combine(elo["level"] if elo else "", crowd if crowd["level"] else None, self_level)
    return {
        **combined,
        "self": self_level if self_level in LEVEL_SCALE else "",
        "elo": {"level": elo["level"], "matches": elo["matches"], "rating": elo["rating"], "groups": elo["groups"]} if elo else None,
        "crowd": crowd,
        "share": bool(row and int(row["passport_share"] or 0)),
        "min_matches": lp.MIN_MATCHES,
        "min_votes": lp.MIN_VOTES,
    }


def shared_summary(cur, account_id: Optional[int]) -> Optional[Dict[str, Any]]:
    """What a host may see, or None (no account, sharing off, switch off, or nothing recorded yet)."""
    if not account_id or not feature_on(SWITCH):
        return None
    p = passport(cur, int(account_id))
    if not p["share"] or not p["label"]:
        return None
    return {
        "label": p["label"],
        "level": p["level"],
        "low": p["low"],
        "high": p["high"],
        "sure": p["sure"],
        "matches": p["elo"]["matches"] if p["elo"] else 0,
        "votes": p["crowd"]["votes"],
        "vote_groups": p["crowd"]["groups"],
        "vote_agree": p["crowd"]["agree"],
        "self": p["self"],
    }


@router.get("/api/profile/passport")
def my_passport(request: Request):
    if not feature_on(SWITCH):
        return {"enabled": False}
    account_id = _login(request, write=False)
    with db_cursor() as cur:
        return {**passport(cur, account_id), "enabled": True}


@router.put("/api/profile/passport")
def set_passport_share(body: PassportShareIn, request: Request):
    if not feature_on(SWITCH):
        raise HTTPException(status_code=403, detail="Hộ chiếu trình độ đang tắt.")
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        cur.execute("INSERT OR IGNORE INTO account_profiles (account_id) VALUES (?)", (account_id,))
        cur.execute("UPDATE account_profiles SET passport_share = ? WHERE account_id = ?", (1 if body.share else 0, account_id))
        record_monetization_event(cur, "passport", "share_on" if body.share else "share_off", None)
        consents.note_switch(cur, request, "level", body.share)
        return {**passport(cur, account_id), "enabled": True}


@router.get("/api/signups/{signup_id}/entries/{entry_id}/passport")
def entry_passport(signup_id: int, entry_id: int, access: Dict[str, Any] = Depends(require_owner)):
    from api.routes_levels import group_anchor

    group_id = int(access["group_id"])
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT e.name, e.passport_account, e.created_at, s.starts_at AS signup_date FROM signup_entries e JOIN signups s ON s.id = e.signup_id
            WHERE e.id = ? AND s.id = ? AND s.group_id = ?
            """,
            (entry_id, signup_id, group_id),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không thấy tên này trong lịch.")
        summary = shared_summary(cur, row["passport_account"])
        if not summary:
            raise HTTPException(status_code=404, detail="Người này không gửi kèm trình độ, hoặc đã tắt.")
        anchor = group_anchor(cur, group_id)["level"]
        record_monetization_event(cur, "passport", "host_view", group_id)
    seed_level = summary["level"] or summary["low"]
    return {**summary, "name": row["name"], "signed_at": row["created_at"], "for_date": row["signup_date"], "anchor": anchor, "seed": lp.seed_rating(seed_level, anchor), "seed_level": seed_level}


def attach_to_guest(cur, member_id: int, is_regular: bool, account_id: Optional[int]) -> None:
    """A sign-up that carried a passport became a member of this group: guests remember the
    account (their votes then count toward it) and tonight's level (the pairing seed)."""
    if not account_id or is_regular:
        return
    summary = shared_summary(cur, account_id)
    if not summary:
        return
    cur.execute(
        "UPDATE members SET passport_account = ?, passport_level = ? WHERE id = ?",
        (int(account_id), summary["level"] or summary["low"], int(member_id)),
    )
