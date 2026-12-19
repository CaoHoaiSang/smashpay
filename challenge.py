"""Thử thách tháng có nhà tài trợ (đợt 2, 19/12/2026, owner approved mockups C1–C5) — pure functions.

A player who joined counts an evening when they checked in by QR on their own phone (the check-in
counts under evidence.py) and at least MIN_CHECKINS phones counted that evening. One evening a day,
evenings in at most MAX_GROUPS groups. Reaching the goal gives a gift code at once when every check
passes; otherwise the site owner looks first. No draw, no purchase, everyone who reaches it gets one
until the codes run out.
"""

from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Set

import evidence as ev

DEFAULT_GOAL = 8
MIN_PRIOR_SESSIONS = 4  # evenings before the month starts: no account made just for the gift
MAX_GROUPS = 2
SAME_SET_LIMIT = 3  # this many counted evenings with exactly the same MIN_CHECKINS phones → review
MAX_GOAL = 31


def count(rows: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """rows: {session_id, group_id, day (date), mine (own counted QR check-in), devices (set)}.

    Returns {count, sessions: [{...row, status}], groups}. Status: counted · no_checkin (you did not
    check in yourself) · need_checkins (fewer than MIN_CHECKINS phones) · same_day · other_group.
    """
    out: List[Dict[str, Any]] = []
    days: Set[date] = set()
    groups: List[int] = []
    for r in sorted(rows, key=lambda x: (x["day"], x["session_id"])):
        item = dict(r)
        devices = set(r.get("devices") or ())
        item["devices"] = len(devices)
        item["device_set"] = frozenset(devices)
        if not r.get("mine"):
            item["status"] = "no_checkin"
        elif len(devices) < ev.MIN_CHECKINS:
            item["status"] = "need_checkins"
        elif r["day"] in days:
            item["status"] = "same_day"
        elif r["group_id"] not in groups and len(groups) >= MAX_GROUPS:
            item["status"] = "other_group"
        else:
            item["status"] = "counted"
            days.add(r["day"])
            if r["group_id"] not in groups:
                groups.append(r["group_id"])
        out.append(item)
    return {"count": sum(1 for x in out if x["status"] == "counted"), "sessions": out, "groups": groups}


def repeated_sets(sessions: Iterable[Dict[str, Any]]) -> int:
    """How many counted evenings share one identical set of exactly MIN_CHECKINS phones (the most)."""
    seen: Dict[frozenset, int] = {}
    for s in sessions:
        if s.get("status") == "counted" and len(s.get("device_set") or ()) == ev.MIN_CHECKINS:
            seen[s["device_set"]] = seen.get(s["device_set"], 0) + 1
    return max(seen.values(), default=0)


def checks(info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """info: {count, goal, prior, since (account month 'YYYY-MM' or ''), repeated, shared_devices}."""
    out = [
        {
            "key": "goal",
            "ok": info["count"] >= info["goal"],
            "text": f"{info['count']}/{info['goal']} buổi, mỗi buổi ≥ {ev.MIN_CHECKINS} máy điểm danh QR, mỗi ngày 1 buổi",
        },
        {
            "key": "prior",
            "ok": info["prior"] >= MIN_PRIOR_SESSIONS,
            "text": f"Đã đi {info['prior']} buổi trước tháng này" + (f" · đăng nhập từ {info['since']}" if info.get("since") else ""),
        },
    ]
    rep = int(info.get("repeated") or 0)
    out.append(
        {
            "key": "same_phones",
            "ok": rep < SAME_SET_LIMIT,
            "text": f"{rep} buổi chỉ có đúng {ev.MIN_CHECKINS} máy, cùng {ev.MIN_CHECKINS} máy đó cả {rep} lần"
            if rep >= SAME_SET_LIMIT
            else "Các buổi có những máy khác nhau điểm danh",
        }
    )
    shared = int(info.get("shared_devices") or 0)
    out.append(
        {
            "key": "one_phone",
            "ok": shared == 0,
            "text": "Máy điểm danh của người này đã nhận mã cho người khác" if shared else "Máy điểm danh chưa nhận mã cho ai khác",
        }
    )
    return out


def ready(found: List[Dict[str, Any]]) -> bool:
    return all(c["ok"] for c in found)


def _dm(iso: str) -> str:
    parts = str(iso or "").split("-")
    return f"{int(parts[2])}/{int(parts[1])}" if len(parts) == 3 and all(p.isdigit() for p in parts) else str(iso or "")


def open_checks(ch: Dict[str, Any], codes_left: int, today: date) -> List[Dict[str, Any]]:
    """What must be true before the site owner can open a challenge (the sponsor's paperwork)."""
    month = str(ch.get("month") or "")
    m = int(month[5:7]) if len(month) == 7 and month[5:7].isdigit() else 0
    last = 31
    if m:
        nxt = date(int(month[:4]) + (m == 12), m % 12 + 1, 1)
        last = (nxt - timedelta(days=1)).day
    return [
        {"key": "contract", "ok": bool(ch.get("contract_on")), "text": f"Hợp đồng với nhà tài trợ — bạn đánh dấu ngày {_dm(ch['contract_on'])}" if ch.get("contract_on") else "Chưa ghi ngày ký hợp đồng với nhà tài trợ"},
        {"key": "notice", "ok": bool(ch.get("notice_no")), "text": f"Số thông báo khuyến mại của hãng: {ch['notice_no']}" if ch.get("notice_no") else "Chưa có số thông báo khuyến mại của hãng"},
        {"key": "codes", "ok": codes_left > 0, "text": f"{codes_left} mã quà đã dán" if codes_left else "Chưa dán mã quà"},
        {"key": "terms", "ok": bool(ch.get("terms_url")), "text": "Thể lệ đã đăng" if ch.get("terms_url") else "Chưa có link thể lệ"},
        {"key": "month", "ok": month >= today.strftime("%Y-%m"), "text": f"Ngày mở: 1/{m} · tự đóng {last}/{m} hoặc khi hết mã" if month >= today.strftime("%Y-%m") else f"Tháng {m} đã qua"},
    ]


def clean_codes(text: str, limit: int = 5000) -> List[str]:
    out, seen = [], set()
    for raw in str(text or "").replace(",", "\n").splitlines():
        code = raw.strip()
        if 4 <= len(code) <= 40 and all(c.isalnum() or c in "-_" for c in code) and code not in seen:
            seen.add(code)
            out.append(code)
        if len(out) >= limit:
            break
    return out


def label(entry_id: int) -> str:
    return f"#A{int(entry_id)}"


def month_of(text: Optional[str]) -> str:
    return str(text or "")[:7]
