"""Avatars and "Hồ sơ của tôi" — helpers shared by routes_profile, routes_members, routes_keo,
routes_auth and name_claims (no routes here, so none of them import each other).

- A character avatar is a code "<kind>.<bg>" (static/img/avatars/<kind>.svg on one of
  AVATAR_BGS pastel discs). Anyone in a group may pick one for a name nobody holds.
- A profile belongs to a login (account): its own avatar or photo, what the person says about
  their game, and whether hosts of a Tìm kèo they ask to join may see the facts the app keeps
  (sessions played, groups, on-time rate). A name the person holds in a group (name_claims,
  approved) shows the profile avatar there; only that person changes it.
- The photo is a small square JPEG the phone cut and drew itself (no location data); the
  server still strips metadata and keeps it outside the database under DATA_DIR/avatars/.
  It is never served at a public address.
- The cover (ảnh bìa, owner approved mockups d1–d5) is one of COVER_KINDS drawn covers anyone
  may pick, or the person's own 16:9 photo, kept like the avatar photo. Only the person and
  the host of a Tìm kèo they asked to join (with the profile attached) see it.
"""

import json
import re
import shutil
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from api.name_claims import name_key
from database import DATA_DIR
from monetization import today_vn

AVATAR_KINDS = ("meo", "gau", "tho", "cun", "cao", "canhcut", "ga", "heo", "ech", "cau", "vot", "khunglong")
AVATAR_BGS = 7
AVATARS_DIR = DATA_DIR / "avatars"
LEVELS = ("Y", "TBY", "TB", "TB+", "TBK", "K")
PLAYS = ("d", "s", "x")  # đôi, đơn, đôi nam nữ — with GENDERS the app writes Đôi nam / Đơn nữ...
GENDERS = ("m", "f")  # optional (owner, 17/12/2026 mockup E4): '' = "Không nói"
DAYS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
PARTS = ("sang", "chieu", "toi")
RECENT_DAYS = 180  # on-time rate looks at the last six months only
PHOTO_REPORTS_TO_REMOVE = 3  # hosts of different groups
COVER_KINDS = ("keo", "dem", "hoanghon", "la", "keongot", "san")  # static/img/covers/<kind>.svg

_AVATAR_RE = re.compile(r"^([a-z]+)\.([0-9])$")


def clean_avatar(code: Any) -> str:
    """A valid character code, or '' (initials)."""
    m = _AVATAR_RE.match(str(code or "").strip())
    if not m or m.group(1) not in AVATAR_KINDS or int(m.group(2)) >= AVATAR_BGS:
        return ""
    return f"{m.group(1)}.{m.group(2)}"


def clean_cover(code: Any) -> str:
    code = str(code or "").strip()
    return code if code in COVER_KINDS else ""


def clean_plays(values: Iterable[Any]) -> str:
    seen = [v for v in PLAYS if v in {str(x) for x in values or []}]
    return ",".join(seen)


def clean_gender(value: Any) -> str:
    value = str(value or "").strip()
    return value if value in GENDERS else ""


def free_slots(data: Any) -> List[str]:
    """Free time as day × part cells ("T6:sang"), in a fixed order (owner, 17/12/2026 mockup E4:
    "thứ 6 rảnh sáng, thứ 7 rảnh chiều"). The first version kept days and parts apart
    ({"days": [...], "parts": [...]}); that reads as every chosen part on every chosen day, days
    alone as the whole day, parts alone as that part on every day — what it showed before."""
    data = data if isinstance(data, dict) else {}
    if "slots" in data:
        wanted = {str(x) for x in data.get("slots") or []}
    else:
        days = [d for d in DAYS if d in {str(x) for x in data.get("days") or []}]
        parts = [p for p in PARTS if p in {str(x) for x in data.get("parts") or []}]
        if not days and not parts:
            return []
        wanted = {f"{d}:{p}" for d in (days or DAYS) for p in (parts or PARTS)}
    return [f"{d}:{p}" for d in DAYS for p in PARTS if f"{d}:{p}" in wanted]


def clean_free_time(value: Any) -> str:
    """{"slots": ["T3:toi", ...]} (or the old {"days", "parts"}) → stored JSON, '' when empty."""
    slots = free_slots(value)
    return json.dumps({"slots": slots}, separators=(",", ":")) if slots else ""


def free_time_fields(raw: Any) -> Dict[str, List[str]]:
    """What the app gets: the cells, plus days / parts for a phone still on the older app."""
    try:
        data = json.loads(raw or "{}") or {}
    except (TypeError, ValueError):
        data = {}
    slots = free_slots(data)
    return {
        "slots": slots,
        "days": [d for d in DAYS if any(s.startswith(d + ":") for s in slots)],
        "parts": [p for p in PARTS if any(s.endswith(":" + p) for s in slots)],
    }


def one_line(text: Any, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def photo_path(account_id: int, name: str) -> Path:
    return AVATARS_DIR / str(int(account_id)) / name


def remove_photo(account_id: int, name: str) -> None:
    if name:
        try:
            photo_path(account_id, name).unlink(missing_ok=True)
        except OSError:
            pass


def ensure_profile(cur, account_id: int) -> Dict[str, Any]:
    cur.execute("INSERT OR IGNORE INTO account_profiles (account_id) VALUES (?)", (int(account_id),))
    cur.execute("SELECT * FROM account_profiles WHERE account_id = ?", (int(account_id),))
    return dict(cur.fetchone())


def profile_row(cur, account_id: Optional[int]) -> Optional[Dict[str, Any]]:
    if not account_id:
        return None
    cur.execute("SELECT * FROM account_profiles WHERE account_id = ?", (int(account_id),))
    row = cur.fetchone()
    return dict(row) if row else None


def photo_version(profile: Optional[Dict[str, Any]], key: str = "photo") -> str:
    """Changes whenever the photo changes, so a phone fetches it again; '' = no photo."""
    if not profile or not profile.get(key):
        return ""
    return str(profile[key]).split(".", 1)[0][:12]


def public_fields(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    p = profile or {}
    return {
        "avatar": clean_avatar(p.get("avatar")),
        "photo_v": photo_version(p),
        "cover": clean_cover(p.get("cover")),
        "cover_v": photo_version(p, "cover_photo"),
        "level": p.get("level") if p.get("level") in LEVELS else "",
        "plays": [v for v in str(p.get("plays") or "").split(",") if v in PLAYS],
        "gender": clean_gender(p.get("gender")),
        "area": p.get("area") or "",
        "free_time": free_time_fields(p.get("free_time")),
        "intro": p.get("intro") or "",
        "share_stats": bool(p.get("share_stats", 1)) if profile else True,
    }


def _claimed(cur, account_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT c.group_id, c.member_id, m.name FROM name_claims c JOIN members m ON m.id = c.member_id
        WHERE c.account_id = ? AND c.status = 'approved'
        """,
        (int(account_id),),
    )
    return [dict(r) for r in cur.fetchall()]


def facts(cur, account_id: int) -> Dict[str, Any]:
    """What the app itself recorded for the names this person holds — counts only, never a
    group name or a date of a single evening."""
    from api.routes_levels import crowd_levels  # late: routes_levels imports deps → db

    names = _claimed(cur, account_id)
    member_ids = [int(n["member_id"]) for n in names]
    cur.execute("SELECT substr(created_at, 1, 7) AS m FROM accounts WHERE id = ?", (int(account_id),))
    row = cur.fetchone()
    since = row["m"] if row and row["m"] else ""
    out: Dict[str, Any] = {"since": since, "sessions": 0, "groups": 0, "recent": 0, "late": 0, "no_show": 0, "crowd_level": "", "crowd_votes": 0}
    if not member_ids:
        return out
    marks = ",".join("?" * len(member_ids))
    cutoff = (today_vn() - timedelta(days=RECENT_DAYS)).isoformat()
    cur.execute(
        f"""
        SELECT COUNT(*) AS n, COUNT(DISTINCT s.group_id) AS g, MIN(substr(s.played_at, 1, 7)) AS first,
               SUM(CASE WHEN substr(s.played_at, 1, 10) >= ? THEN 1 ELSE 0 END) AS recent
        FROM session_participants sp JOIN sessions s ON s.id = sp.session_id
        WHERE sp.member_id IN ({marks}) AND COALESCE(s.is_template, 0) = 0
        """,
        (cutoff, *member_ids),
    )
    r = cur.fetchone()
    out["sessions"] = int(r["n"] or 0)
    out["groups"] = int(r["g"] or 0)
    out["recent"] = int(r["recent"] or 0)
    if r["first"] and (not since or r["first"] < since):
        out["since"] = r["first"]
    for n in names:
        cur.execute(
            """
            SELECT kind, COUNT(*) AS n FROM reliability_marks
            WHERE group_id = ? AND name_key = ? AND removed_at IS NULL AND substr(created_at, 1, 10) >= ?
            GROUP BY kind
            """,
            (n["group_id"], name_key(n["name"]), cutoff),
        )
        for m in cur.fetchall():
            if m["kind"] == "late_cancel":
                out["late"] += int(m["n"])
            elif m["kind"] == "no_show":
                out["no_show"] += int(m["n"])
        crowd = crowd_levels(cur, int(n["group_id"]), [int(n["member_id"])]).get(int(n["member_id"]))
        if crowd and int(crowd.get("votes") or 0) > out["crowd_votes"]:
            out["crowd_level"] = crowd.get("level") or ""
            out["crowd_votes"] = int(crowd.get("votes") or 0)
    return out


def member_faces(cur, group_id: int) -> Dict[int, Dict[str, Any]]:
    """{member_id: {avatar, photo_v, locked}} for names a logged-in person holds in the group;
    the profile avatar wins over the group's pick, a photo the host took off stays off."""
    cur.execute(
        """
        SELECT c.member_id, c.account_id, m.avatar AS m_avatar, m.photo_hidden,
               p.avatar AS p_avatar, p.photo AS p_photo,
               (SELECT 1 FROM profile_photo_reports r WHERE r.account_id = c.account_id AND r.group_id = c.group_id) AS reported
        FROM name_claims c JOIN members m ON m.id = c.member_id
        LEFT JOIN account_profiles p ON p.account_id = c.account_id
        WHERE c.group_id = ? AND c.status = 'approved'
        """,
        (int(group_id),),
    )
    out = {}
    for r in cur.fetchall():
        photo = "" if (r["photo_hidden"] or r["reported"]) else photo_version({"photo": r["p_photo"]})
        out[int(r["member_id"])] = {
            "avatar": clean_avatar(r["p_avatar"]) or clean_avatar(r["m_avatar"]),
            "photo_v": photo,
            "locked": True,
        }
    return out


def dress_members(cur, group_id: int, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    faces = member_faces(cur, group_id)
    for row in rows:
        face = faces.get(int(row["id"]))
        if face:
            row.update({"avatar": face["avatar"], "photo_v": face["photo_v"], "avatar_locked": True})
        else:
            row.update({"avatar": clean_avatar(row.get("avatar")), "photo_v": "", "avatar_locked": False})
    return rows


def member_photo_file(cur, group_id: int, member_id: int) -> Optional[Path]:
    cur.execute(
        """
        SELECT c.account_id, p.photo, m.photo_hidden,
               (SELECT 1 FROM profile_photo_reports r WHERE r.account_id = c.account_id AND r.group_id = c.group_id) AS reported
        FROM name_claims c JOIN members m ON m.id = c.member_id
        JOIN account_profiles p ON p.account_id = c.account_id
        WHERE c.group_id = ? AND c.member_id = ? AND c.status = 'approved'
        """,
        (int(group_id), int(member_id)),
    )
    r = cur.fetchone()
    if not r or not r["photo"] or r["photo_hidden"] or r["reported"]:
        return None
    path = photo_path(int(r["account_id"]), r["photo"])
    return path if path.exists() else None


def keo_card(cur, account_id: Optional[int], group_id: int, full: bool = False) -> Optional[Dict[str, Any]]:
    """What the host of a Tìm kèo sees of a person who attached their profile."""
    if not account_id:
        return None
    profile = profile_row(cur, account_id)
    if profile is None:
        return None
    fields = public_fields(profile)
    cur.execute("SELECT 1 FROM profile_photo_reports WHERE account_id = ? AND group_id = ?", (int(account_id), int(group_id)))
    if cur.fetchone():
        fields["photo_v"] = ""
        fields["cover_v"] = ""
    card = {k: fields[k] for k in ("avatar", "photo_v", "cover", "cover_v", "level", "plays", "gender", "area")}
    if full:
        card.update({"free_time": fields["free_time"], "intro": fields["intro"]})
    card["facts"] = facts(cur, account_id) if fields["share_stats"] else None
    return card


def account_deleted(cur, account_id: int) -> None:
    cur.execute("DELETE FROM account_profiles WHERE account_id = ?", (int(account_id),))
    _move_pins(cur, None, account_id)
    cur.execute("DELETE FROM profile_photo_reports WHERE account_id = ?", (int(account_id),))
    cur.execute("UPDATE keo_requests SET account_id = NULL WHERE account_id = ?", (int(account_id),))
    shutil.rmtree(AVATARS_DIR / str(int(account_id)), ignore_errors=True)


def account_merged(cur, keep: int, gone: int) -> None:
    """Two logins are one person: the kept account keeps its own profile if it has one."""
    mine = profile_row(cur, keep)
    theirs = profile_row(cur, gone)
    if theirs and not mine:
        cur.execute("UPDATE account_profiles SET account_id = ? WHERE account_id = ?", (int(keep), int(gone)))
        for col in ("photo", "cover_photo"):
            if not theirs.get(col):
                continue
            src = photo_path(gone, theirs[col])
            dst = photo_path(keep, theirs[col])
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                if src.exists():
                    shutil.move(str(src), str(dst))
            except OSError:
                cur.execute(f"UPDATE account_profiles SET {col} = '' WHERE account_id = ?", (int(keep),))
    else:
        cur.execute("DELETE FROM account_profiles WHERE account_id = ?", (int(gone),))
    cur.execute("UPDATE OR IGNORE profile_photo_reports SET account_id = ? WHERE account_id = ?", (int(keep), int(gone)))
    cur.execute("DELETE FROM profile_photo_reports WHERE account_id = ?", (int(gone),))
    cur.execute("UPDATE keo_requests SET account_id = ? WHERE account_id = ?", (int(keep), int(gone)))
    _move_pins(cur, keep, gone)
    shutil.rmtree(AVATARS_DIR / str(int(gone)), ignore_errors=True)


# ---------- "Tin của bạn" on the profile (owner approved mockup d1) ----------
MAX_PINS = 3  # like TikTok


def _move_pins(cur, keep: Optional[int], gone: int) -> None:
    """Pinned stories follow a merged login; a deleted login's pins expire like any story."""
    try:
        if keep:
            cur.execute("UPDATE group_stories SET pinned_account = ? WHERE pinned_account = ?", (int(keep), int(gone)))
        else:
            cur.execute("UPDATE group_stories SET pinned_at = NULL, pinned_account = NULL WHERE pinned_account = ?", (int(gone),))
    except Exception:  # the stories table is made on first use
        pass


def own_stories(cur, account_id: int, now: str) -> List[Dict[str, Any]]:
    """Stories posted under a name this person holds, after the host confirmed them: the live
    ones and the ones they pinned (kept past the 24 hours, on this profile only)."""
    cur.execute(
        """
        SELECT s.id, s.group_id, s.member_id, s.caption, s.photo, s.created_at, s.expires_at, s.pinned_at,
               g.name AS group_name,
               (SELECT COUNT(*) FROM story_views v WHERE v.story_id = s.id AND v.device_hash != s.device_hash) AS views
        FROM group_stories s
        JOIN name_claims c ON c.member_id = s.member_id AND c.group_id = s.group_id
             AND c.account_id = ? AND c.status = 'approved'
        JOIN groups g ON g.id = s.group_id
        WHERE s.created_at >= COALESCE(c.decided_at, '')
          AND (s.expires_at > ? OR (s.pinned_at IS NOT NULL AND s.pinned_account = ?))
        ORDER BY CASE WHEN s.pinned_at IS NOT NULL AND s.pinned_account = ? THEN 0 ELSE 1 END,
                 s.pinned_at DESC, s.created_at DESC, s.id DESC
        """,
        (int(account_id), now, int(account_id), int(account_id)),
    )
    out = []
    for r in cur.fetchall():
        out.append(dict(r))
    return out
