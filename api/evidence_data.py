"""Database side of evidence.py: QR check-ins that count, phones per group, proven transfers.

Reads only. A check-in row stores sha256(device key)[:16] (never the key), so comparing
phones across groups needs nothing new.
"""

from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import evidence as ev

CHUNK = 400


def _day(text: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(text or "")[:10])
    except ValueError:
        return None


def _marks(n: int) -> str:
    return ",".join("?" for _ in range(n))


def _rows(cur, where: str, args: Tuple) -> List[Dict[str, Any]]:
    cur.execute(
        f"""
        SELECT c.session_id, c.member_id, c.device_hash, COALESCE(c.flag, '') AS flag, COALESCE(c.new_name, 0) AS new_name,
               s.group_id, s.played_at, COALESCE(m.name, '') AS name
        FROM session_checkins c JOIN sessions s ON s.id = c.session_id LEFT JOIN members m ON m.id = c.member_id
        WHERE COALESCE(s.is_template, 0) = 0 AND {where}
        """,
        args,
    )
    return [
        {
            "session_id": int(r["session_id"]),
            "member_id": int(r["member_id"]),
            "group_id": int(r["group_id"]),
            "device": str(r["device_hash"] or ""),
            # The same name in two groups is one person (a player in two groups), not a conflict.
            "who": ev.norm_name(r["name"]) or f"#{int(r['member_id'])}",
            "day": _day(r["played_at"]),
            "flag": str(r["flag"] or ""),
            "new_name": int(r["new_name"] or 0),
        }
        for r in cur.fetchall()
    ]


def _by_ids(cur, column: str, values: Iterable[Any], extra: str = "", extra_args: Tuple = ()) -> List[Dict[str, Any]]:
    values = sorted(set(values))
    out: List[Dict[str, Any]] = []
    for i in range(0, len(values), CHUNK):
        chunk = values[i : i + CHUNK]
        out += _rows(cur, f"{column} IN ({_marks(len(chunk))}){extra}", tuple(chunk) + extra_args)
    return out


def _conflicts(cur, rows: List[Dict[str, Any]]):
    """Phones that checked in under two names in one week, anywhere in SmashPay."""
    devices = {r["device"] for r in rows if r["device"]}
    if not devices:
        return set()
    return ev.device_conflicts(_by_ids(cur, "c.device_hash", devices))


def _valid(cur, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    conflicts = _conflicts(cur, rows)
    return [r for r in rows if ev.checkin_ok(r, conflicts)]


def session_devices(cur, session_ids: Iterable[int]) -> Dict[int, Set[str]]:
    """session id -> the phones whose QR check-in counts."""
    out: Dict[int, Set[str]] = {}
    for r in _valid(cur, _by_ids(cur, "c.session_id", [int(s) for s in session_ids])):
        out.setdefault(r["session_id"], set()).add(r["device"])
    return out


def session_members(cur, session_ids: Iterable[int]) -> Dict[int, Set[int]]:
    """session id -> members whose own QR check-in counts (for "Đi đều")."""
    out: Dict[int, Set[int]] = {}
    for r in _valid(cur, _by_ids(cur, "c.session_id", [int(s) for s in session_ids])):
        out.setdefault(r["session_id"], set()).add(r["member_id"])
    return out


def conflict_count(cur, group_id: int, since: date) -> int:
    rows = _rows(cur, "s.group_id = ? AND substr(s.played_at, 1, 10) >= ?", (group_id, since.isoformat()))
    if not rows:
        return 0
    conflicts = _conflicts(cur, rows)
    return len({r["device"] for r in rows if r["device"] and r["day"] and (r["device"], ev.week_of(r["day"])) in conflicts})


def group_devices(cur, group_ids: Iterable[int], since: date) -> Dict[int, Set[str]]:
    ids = sorted({int(g) for g in group_ids})
    out: Dict[int, Set[str]] = {g: set() for g in ids}
    rows = _by_ids(cur, "s.group_id", ids, " AND substr(s.played_at, 1, 10) >= ?", (since.isoformat(),))
    for r in _valid(cur, rows):
        out.setdefault(r["group_id"], set()).add(r["device"])
    return out


def neighbours(cur, group_id: int, since: date) -> Dict[int, Set[str]]:
    """This group's phones and those of every group that shares at least one of them."""
    mine = group_devices(cur, [group_id], since).get(group_id, set())
    others: Set[int] = set()
    if mine:
        for r in _by_ids(cur, "c.device_hash", mine, " AND substr(s.played_at, 1, 10) >= ?", (since.isoformat(),)):
            others.add(r["group_id"])
    others.discard(group_id)
    found = group_devices(cur, others, since) if others else {}
    found[group_id] = mine
    return found


def proven_transfers(cur, session_ids: Iterable[int]) -> Set[Tuple[int, int, int]]:
    """(session, from, to) paid with proof: the payer's report confirmed by the receiver's own
    login (not the Trưởng / Phó nhóm on their behalf — rà 20/12/2026, F12), or SePay matched it."""
    ids = sorted({int(s) for s in session_ids})
    out: Set[Tuple[int, int, int]] = set()
    for i in range(0, len(ids), CHUNK):
        chunk = ids[i : i + CHUNK]
        cur.execute(
            f"SELECT session_id, from_member_id, to_member_id FROM settlement_claims WHERE status = 'done' AND by_receiver = 1 AND session_id IN ({_marks(len(chunk))})",
            tuple(chunk),
        )
        out |= {(int(r[0]), int(r[1]), int(r[2])) for r in cur.fetchall()}
    if ids:
        wanted = set(ids)
        cur.execute(
            """
            SELECT p.ref FROM bank_events b JOIN pay_codes p ON p.code = b.code AND p.group_id = b.group_id
            WHERE b.result = 'matched' AND p.kind = 'set'
            """
        )
        for r in cur.fetchall():
            try:
                sid, frm, to = (int(x) for x in str(r["ref"]).split(":"))
            except ValueError:
                continue
            if sid in wanted:
                out.add((sid, frm, to))
    return out
