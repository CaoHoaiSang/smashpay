"""Bằng chứng cho quà (Tích cầu, Thi đua, quà giới thiệu): pure helpers, no database.

The gifts are real things (a tube of shuttles, a month of PRO), so they only count what one
person cannot easily make up alone. Everything a host types (names, dates, "đã trả") is
easy to invent; a QR check-in is not: the code changes every 30 seconds and each phone
scans it for its own name, during the session.

- Layer 1, a person: one QR check-in counts when it is not flagged as "checked in for
  someone else", is not a name created at the door, and the phone did not check in under
  another name in the same week anywhere in SmashPay (then every check-in of that phone that
  week is dropped). Names are compared without accents or case, so a player in two groups
  (one member in each, same name) is one person, not a conflict.
- Layer 2, a session: at least MIN_CHECKINS valid check-ins from different phones.
- Layer 3, money: a transfer counts as proven when the payer said "Mình đã chuyển" from their
  phone, or the money came in through SePay. A host's own tick proves nothing.
- Layer 4, a cluster: two groups that share more than half of the smaller group's phones are
  one cluster (one board place, no referral gift between them).
- Layer 5, waiting: a session's shuttles wait VEST_DAYS days before they can be swapped, so a
  made-up streak can be looked at before anything is shipped.

Nobody is accused: a group that lacks proof only sees what is missing ("cần thêm 2 người
điểm danh QR"), which is also the nudge to use the check-in.
"""

import hashlib
import re
import unicodedata
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

MIN_CHECKINS = 4
VEST_DAYS = 14
CLUSTER_SHARE = 0.5
CLUSTER_MIN_SHARED = 3  # fewer shared phones than this never make a cluster
LOOKBACK_DAYS = 60
REPEAT_DAYS = 30  # one tube per phone number / address in this many days
FRESH_DEVICES = 4  # a referred group needs this many phones never seen in the referrer group
LEAGUE_MIN_AGE_DAYS = 60
LEAGUE_MIN_DEVICES = 6
REVIEW_WEEKS = 8


def week_of(day: date) -> Tuple[int, int]:
    y, w, _ = day.isocalendar()
    return (y, w)


def device_conflicts(rows: Iterable[Dict[str, Any]]) -> Set[Tuple[str, Tuple[int, int]]]:
    """rows: {device, who, day} -> the (device, week) pairs used for more than one name."""
    seen: Dict[Tuple[str, Tuple[int, int]], set] = {}
    for r in rows:
        if not r.get("device") or not r.get("day"):
            continue
        seen.setdefault((r["device"], week_of(r["day"])), set()).add(r["who"])
    return {key for key, who in seen.items() if len(who) > 1}


def checkin_ok(row: Dict[str, Any], conflicts: Set[Tuple[str, Tuple[int, int]]]) -> bool:
    device = row.get("device")
    if not device or not row.get("day") or row.get("flag") or row.get("new_name"):
        return False
    return (device, week_of(row["day"])) not in conflicts


def session_devices(rows: Iterable[Dict[str, Any]], conflicts) -> Dict[int, Set[str]]:
    """rows: {session_id, device, day, flag, new_name} -> session id -> phones that count."""
    out: Dict[int, Set[str]] = {}
    for r in rows:
        if checkin_ok(r, conflicts):
            out.setdefault(int(r["session_id"]), set()).add(r["device"])
    return out


def available_on(day: date) -> date:
    return day + timedelta(days=VEST_DAYS)


def vested(day: date, today: date) -> bool:
    return today >= available_on(day)


def clusters(devices_by_group: Dict[int, Set[str]]) -> Dict[int, int]:
    """Groups that share more than half of the smaller one's phones -> one cluster (its lowest id)."""
    parent = {g: g for g in devices_by_group}

    def find(g: int) -> int:
        while parent[g] != g:
            parent[g] = parent[parent[g]]
            g = parent[g]
        return g

    owners: Dict[str, List[int]] = {}
    for gid, devices in devices_by_group.items():
        for d in devices:
            owners.setdefault(d, []).append(gid)
    pairs: Dict[Tuple[int, int], int] = {}
    for gids in owners.values():
        gids = sorted(set(gids))
        for i, a in enumerate(gids):
            for b in gids[i + 1:]:
                pairs[(a, b)] = pairs.get((a, b), 0) + 1
    for (a, b), shared in pairs.items():
        small = min(len(devices_by_group[a]), len(devices_by_group[b]))
        if shared >= CLUSTER_MIN_SHARED and shared > CLUSTER_SHARE * small:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    return {g: find(g) for g in devices_by_group}


def shared_with(devices_by_group: Dict[int, Set[str]], group_id: int) -> List[Dict[str, int]]:
    """Other groups in the same cluster as group_id, with how many phones they share."""
    roots = clusters(devices_by_group)
    mine = devices_by_group.get(group_id, set())
    out = []
    for gid, devices in devices_by_group.items():
        if gid != group_id and roots.get(gid) == roots.get(group_id):
            out.append({"group_id": gid, "shared": len(mine & devices), "of": min(len(mine), len(devices))})
    return sorted(out, key=lambda x: (-x["shared"], x["group_id"]))


def fresh(devices: Set[str], other: Set[str]) -> int:
    return len(set(devices) - set(other))


def norm_name(text: str) -> str:
    plain = unicodedata.normalize("NFD", str(text or "").lower().replace("đ", "d"))
    plain = "".join(ch for ch in plain if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]", "", plain)


def norm_phone(text: str) -> str:
    digits = re.sub(r"\D", "", str(text or ""))
    if digits.startswith("84") and len(digits) >= 11:
        digits = "0" + digits[2:]
    return digits


def norm_address(text: str) -> str:
    return norm_name(text)


def fingerprint(kind: str, text: str) -> str:
    """A one-way key to compare phone numbers / addresses after the details are wiped."""
    norm = norm_phone(text) if kind == "phone" else norm_address(text)
    if not norm:
        return ""
    return hashlib.sha256(f"smashpay-redeem:{kind}:{norm}".encode("utf-8")).hexdigest()[:24]


def session_status(s: Dict[str, Any], today: date, start: Optional[date] = None) -> str:
    """Why a session does (not) earn a shuttle, for the group's own list (never an accusation).

    s: {day, settled, devices, counted (bool, after the week cap)}.
    """
    if start and s["day"] < start:
        return "before_start"
    if int(s.get("devices") or 0) < MIN_CHECKINS:
        return "need_checkins"
    if not s.get("settled"):
        return "unpaid"
    if not s.get("counted"):
        return "week_full"
    return "counted" if vested(s["day"], today) else "waiting"


def redemption_checks(info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The checks shown to the site owner for one tube order. ok: True / False / None (look)."""
    checks = []
    n, lo, hi = info.get("sessions", 0), info.get("min_devices", 0), info.get("max_devices", 0)
    spread = f"{lo}–{hi}" if lo != hi else f"{lo}"
    checks.append({
        "key": "sessions",
        "ok": n >= 2,
        "text": f"{n} buổi được tính trong {REVIEW_WEEKS} tuần" + (f", mỗi buổi {spread} máy điểm danh QR" if n else ""),
    })
    devices, conflicts = info.get("devices", 0), info.get("conflicts", 0)
    checks.append({
        "key": "devices",
        "ok": devices >= MIN_CHECKINS and not conflicts,
        "text": f"{devices} máy khác nhau"
        + (", không máy nào điểm danh 2 tên" if not conflicts else f", {conflicts} máy điểm danh nhiều tên (đã bỏ)"),
    })
    who = info.get("recipient") or {}
    checks.append({
        "key": "recipient",
        "ok": bool(who.get("name")),
        "text": f"Người gửi đã đăng nhập, nhận tên “{who['name']}”" + (f" từ {who['since']}" if who.get("since") else "")
        if who.get("name")
        else "Người gửi chưa đăng nhập hoặc chưa nhận tên trong nhóm",
    })
    for kind, label in (("phone", "Số điện thoại"), ("address", "Địa chỉ")):
        hit = info.get(f"repeat_{kind}")
        checks.append({
            "key": kind,
            "ok": not hit,
            "text": f"{label} này đã nhận 1 ống ngày {hit['day']} (nhóm #{hit['group_id']})" if hit else f"{label} chưa nhận ống nào trong {REPEAT_DAYS} ngày",
        })
    for other in info.get("cluster", [])[:2]:
        checks.append({
            "key": "cluster",
            "ok": None,
            "text": f"Nhóm #{other['group_id']} chung {other['shared']}/{other['of']} máy với nhóm này — tính là một cụm",
        })
    return checks


def ready(checks: List[Dict[str, Any]]) -> bool:
    return all(c["ok"] is True for c in checks)
