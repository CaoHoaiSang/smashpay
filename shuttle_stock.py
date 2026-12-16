"""Shuttle stock (kho cầu): tubes bought ahead, a few shuttles used each session.

Pure functions, no database. Stock is used first-in first-out (the oldest tube first).
What a session pays for N shuttles from a tube is worked out on the running count, so
when a tube is used up its sessions together paid exactly what the tube cost.
"""

import math
from typing import Any, Dict, Iterable, List, Optional

DEFAULT_PER_TUBE = 12


def quantity(batch: Dict[str, Any]) -> int:
    return int(batch["tubes"]) * int(batch["per_tube"])


def cost_of_first(count: int, price_per_tube: int, per_tube: int) -> int:
    """What the first `count` shuttles of a tube cost, rounded half up to a whole đồng."""
    if count <= 0 or per_tube <= 0:
        return 0
    return (2 * count * int(price_per_tube) + int(per_tube)) // (2 * int(per_tube))


def usage_amount(used_before: int, count: int, price_per_tube: int, per_tube: int) -> int:
    """Price of shuttles number used_before+1 … used_before+count of one batch."""
    return cost_of_first(used_before + count, price_per_tube, per_tube) - cost_of_first(used_before, price_per_tube, per_tube)


def allocate(available: Iterable[Dict[str, Any]], count: int) -> List[Dict[str, Any]]:
    """Take `count` shuttles from batches in the order given (oldest first).

    Each available batch: {"id", "remaining", "used_before", "price_per_tube", "per_tube",
    "payer_id"}; `used_before` counts shuttles of that batch other sessions already took.
    Returns [{"batch_id", "count", "amount", "payer_id"}]. Raises ValueError (Vietnamese
    message) when the stock is short.
    """
    count = int(count)
    if count < 0:
        raise ValueError("Số quả không hợp lệ.")
    lines: List[Dict[str, Any]] = []
    left = count
    for batch in available:
        if left <= 0:
            break
        take = min(left, max(0, int(batch["remaining"])))
        if take <= 0:
            continue
        lines.append(
            {
                "batch_id": batch["id"],
                "count": take,
                "amount": usage_amount(int(batch.get("used_before", 0)), take, batch["price_per_tube"], batch["per_tube"]),
                "payer_id": batch.get("payer_id"),
            }
        )
        left -= take
    if left > 0:
        raise ValueError(f"Kho chỉ còn {count - left} quả, không đủ {count} quả.")
    return lines


NO_HISTORY_THRESHOLD = 6  # nothing used yet: "low" under half a tube


def estimate(stock: int, recent_counts: Iterable[int]) -> Dict[str, Any]:
    """How long the stock lasts, from the shuttles used in recent sessions (newest first).

    `need` is what one evening usually takes (the average of the last 8 evenings that used
    the stock, rounded up). The stock is "low" when it no longer covers one such evening."""
    counts = [int(c) for c in recent_counts if int(c) > 0][:8]
    avg: Optional[float] = round(sum(counts) / len(counts), 1) if counts else None
    need: Optional[int] = max(1, math.ceil(sum(counts) / len(counts))) if counts else None
    sessions_left = int(stock // avg) if avg else None
    threshold = need if need else NO_HISTORY_THRESHOLD
    return {
        "avg_per_session": avg,
        "need": need,
        "sessions_left": sessions_left,
        "low": stock < threshold,
        "low_threshold": threshold,
    }
