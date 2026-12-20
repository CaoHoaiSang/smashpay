"""Gói doanh nghiệp — công ty hỗ trợ tiền sân (đợt 3, mẫu DN1–DN5). Pure rules, no I/O.

A company pays part of the court for the employees who said so themselves (DN2). The part is
taken off each employee's share and owed by the company to one club member (the receiver) at the
end of the month (DN3). SmashPay never holds it: HR transfers it straight to the receiver (DN4).
"""

from typing import Dict, Optional

MODES = ("half_court", "per_session", "full_court")
PLAN_PRICE = 490_000  # đ / tháng / CLB, the company pays SmashPay (needs an invoice — DN5)
TRIAL_DAYS = 30
MAX_CAP = 200_000_000


def cover_for(mode: str, amount: int, court_share: int) -> int:
    """What the company pays of one employee's court share this evening."""
    court_share = max(0, int(court_share or 0))
    if mode == "full_court":
        return court_share
    if mode == "per_session":
        return min(max(0, int(amount or 0)), court_share)
    return court_share // 2  # half_court


def cap(covers: Dict[int, int], left: Optional[int]) -> Dict[int, int]:
    """Keep the evening inside what is left of the monthly cap: everyone's part shrinks by the
    same ratio (largest remainder, so the parts add up to exactly what is left)."""
    covers = {int(k): int(v) for k, v in covers.items() if int(v) > 0}
    if left is None:
        return covers
    left = max(0, int(left))
    total = sum(covers.values())
    if total <= left:
        return covers
    if left == 0 or total == 0:
        return {}
    ids = sorted(covers)
    raw = [covers[i] * left / total for i in ids]
    base = [int(x) for x in raw]
    rest = left - sum(base)
    order = sorted(range(len(ids)), key=lambda k: (-(raw[k] - base[k]), ids[k]))
    for k in order[:rest]:
        base[k] += 1
    return {i: v for i, v in zip(ids, base) if v > 0}


def mode_text(mode: str, amount: int) -> str:
    if mode == "full_court":
        return "cả tiền sân"
    if mode == "per_session":
        return f"{int(amount or 0):,}đ / buổi".replace(",", ".")
    return "50% tiền sân"
