"""Payment codes "SP" + 8 digits for transfer notes, only where the receiving member has
linked their bank through SePay (bank_hooks). Groups that do not use it see no change.

kind / ref:
- "set"  "<session_id>:<from>:<to>"  one transfer of one session (stable when amounts change)
- "debt" "<from>:<to>"               everything A still owes B across sessions
- "fund" "<member_id>"               a deposit into the group fund (receiver = fund holder)
- "dep"  "<entry_id>"                a sign-up deposit (receiver = the sheet's deposit receiver)
- "lp"   "<entry_id>"                an open tournament entry fee (receiver = the tournament's receiver)
"""

import sqlite3
from datetime import datetime
from typing import Any, Dict, Iterable, List

from autopay import new_code
from monetization import VN_TZ


def now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def hooked_members(cur, group_id: int) -> Dict[int, int]:
    """member_id -> hook id for the group's receiving members linked through SePay."""
    cur.execute("SELECT id, member_id FROM bank_hooks WHERE group_id = ?", (group_id,))
    return {int(r["member_id"]): int(r["id"]) for r in cur.fetchall()}


def pay_code(cur, group_id: int, kind: str, ref: str) -> str:
    cur.execute("SELECT code FROM pay_codes WHERE group_id = ? AND kind = ? AND ref = ?", (group_id, kind, ref))
    row = cur.fetchone()
    if row:
        return row["code"]
    for _ in range(8):
        code = new_code()
        try:
            cur.execute(
                "INSERT INTO pay_codes (code, group_id, kind, ref, created_at) VALUES (?, ?, ?, ?, ?)",
                (code, group_id, kind, ref, now_vn()),
            )
            return code
        except sqlite3.IntegrityError:
            continue  # the same 8 digits already belong to another code: draw again
    raise RuntimeError("could not draw a free payment code")


def attach_settlement_codes(cur, group_id: int, session_id: int, settlements: List[Dict[str, Any]]) -> None:
    hooked = hooked_members(cur, group_id)
    if not hooked:
        return
    for st in settlements:
        if not st.get("is_paid") and int(st["to_member_id"]) in hooked:
            st["pay_code"] = pay_code(cur, group_id, "set", f"{session_id}:{int(st['from_member_id'])}:{int(st['to_member_id'])}")


def attach_debt_codes(cur, group_id: int, pairs: Iterable[Dict[str, Any]]) -> None:
    hooked = hooked_members(cur, group_id)
    if not hooked:
        return
    for pair in pairs:
        if int(pair["to_member_id"]) in hooked:
            pair["pay_code"] = pay_code(cur, group_id, "debt", f"{int(pair['from_member_id'])}:{int(pair['to_member_id'])}")


def fund_codes(cur, group_id: int, holder_id: Any, member_ids: Iterable[int]) -> Dict[int, str]:
    """Codes for fund deposits, only when the fund holder's bank is linked."""
    if not holder_id or int(holder_id) not in hooked_members(cur, group_id):
        return {}
    return {int(mid): pay_code(cur, group_id, "fund", str(int(mid))) for mid in member_ids}


def deposit_codes(cur, group_id: int, receiver_id: Any, entry_ids: Iterable[int]) -> Dict[int, str]:
    if not receiver_id or int(receiver_id) not in hooked_members(cur, group_id):
        return {}
    return {int(eid): pay_code(cur, group_id, "dep", str(int(eid))) for eid in entry_ids}


def entry_fee_codes(cur, group_id: int, receiver_id: Any, entry_ids: Iterable[int]) -> Dict[int, str]:
    """Codes for open tournament fees (Giải mở), only when the receiver's bank is linked."""
    if not receiver_id or int(receiver_id) not in hooked_members(cur, group_id):
        return {}
    return {int(eid): pay_code(cur, group_id, "lp", str(int(eid))) for eid in entry_ids}
