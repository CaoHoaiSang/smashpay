"""Cả nhóm chuyển hết cho một người (mockups GM1–GM5, owner approved 21/12/2026).

Normally everyone pays whoever fronted the money, with as few transfers as possible
(calculator.simplify_debts): with several people fronting, some have to send twice. With a
"người gom" each person sends once, all to that person, who then pays the other fronters back.
The app never holds the money, and the number of transfers of the evening stays about the
same: the second ones move from several people onto one.

Pure functions only: who may gather, the transfers, the rounding, how far the money has come.
"""
from typing import Any, Dict, Iterable, List, Mapping, Tuple


def _nets(member_summaries: Iterable[Mapping[str, Any]]) -> Dict[int, int]:
    return {int(m["member_id"]): int(m["net"]) for m in member_summaries}


def applies(member_summaries: List[Mapping[str, Any]], gatherer: int) -> bool:
    """Whether gathering makes sense this evening: the person came, somebody else owes money,
    and at least two people are owed. One fronter alone → everybody sends once already, so
    passing the money through a third person would only add a transfer."""
    nets = _nets(member_summaries)
    if not gatherer or int(gatherer) not in nets:
        return False
    owed = [mid for mid, net in nets.items() if net > 0]
    owing = [mid for mid, net in nets.items() if net < 0 and mid != int(gatherer)]
    return len(owed) >= 2 and bool(owing)


def transfers(member_summaries: List[Mapping[str, Any]], gatherer: int) -> List[Dict[str, int]]:
    """Everyone who owes → the gatherer, the gatherer → everyone who is owed (largest first)."""
    g = int(gatherer)
    nets = _nets(member_summaries)
    owing = sorted(((-net, mid) for mid, net in nets.items() if net < 0 and mid != g), key=lambda x: (-x[0], x[1]))
    owed = sorted(((net, mid) for mid, net in nets.items() if net > 0 and mid != g), key=lambda x: (-x[0], x[1]))
    # What has to come in: everything owed to others, and to the gatherer (or minus their own
    # part). The same as all the debts, except when a few đồng of rounding are left over.
    need = sum(amount for amount, _ in owed) + nets.get(g, 0)
    rows = []
    for amount, mid in owing:
        amount = min(amount, need)
        if amount <= 0:
            break
        need -= amount
        rows.append({"from_member_id": mid, "to_member_id": g, "amount": amount})
    return rows + [{"from_member_id": g, "to_member_id": mid, "amount": amount} for amount, mid in owed]


def round_up(rows: List[Dict[str, Any]], gatherer: int, unit: int) -> Dict[Tuple[int, int], int]:
    """"Làm tròn lên nghìn" when one person gathers: what comes in is rounded up as usual; what
    goes back out is rounded up only while the extra that came in pays for it, so the gatherer
    never loses a đồng by helping. Changes the rows, returns the exact amounts that changed."""
    g = int(gatherer)
    exact: Dict[Tuple[int, int], int] = {}
    extra = 0

    def put(row: Dict[str, Any], amount: int) -> None:
        exact[(int(row["from_member_id"]), int(row["to_member_id"]))] = int(row["amount"])
        row["amount"] = amount

    for row in rows:
        amount = int(row["amount"])
        rounded = -(-amount // unit) * unit
        if int(row["from_member_id"]) != g and rounded != amount:
            extra += rounded - amount
            put(row, rounded)
    for row in rows:
        amount = int(row["amount"])
        rounded = -(-amount // unit) * unit
        if int(row["from_member_id"]) == g and rounded != amount and rounded - amount <= extra:
            extra -= rounded - amount
            put(row, rounded)
    return exact


def twice(rows: Iterable[Mapping[str, Any]]) -> List[Dict[str, int]]:
    """People who would have to send two times or more: [{member_id, times}]."""
    times: Dict[int, int] = {}
    for row in rows:
        who = int(row["from_member_id"])
        times[who] = times.get(who, 0) + 1
    return [{"member_id": mid, "times": n} for mid, n in times.items() if n >= 2]


def candidates(member_summaries: List[Mapping[str, Any]]) -> List[Mapping[str, Any]]:
    """Who can be the gatherer, best first: whoever fronted the most. Someone whose share is
    paid by another person, or a guest who fronted nothing, is left out."""
    able = [
        m
        for m in member_summaries
        if not m.get("paid_by_name") and (int(m.get("paid") or 0) > 0 or not m.get("is_guest"))
    ]
    return sorted(able, key=lambda m: (-int(m.get("paid") or 0), str(m.get("name") or "").lower(), int(m["member_id"])))


def progress(settlements: Iterable[Mapping[str, Any]], gatherer: int) -> Dict[str, Any]:
    """How far the money has come (GM3, GM5): what reached the gatherer, and for each person
    to pay back whether enough is there (`missing` = 0) or how much still has to arrive.
    The largest debt is covered first; the gatherer's own part always comes last."""
    g = int(gatherer)
    rows = list(settlements)
    ins = [s for s in rows if int(s["to_member_id"]) == g and int(s["from_member_id"]) != g]
    outs = [s for s in rows if int(s["from_member_id"]) == g and int(s["to_member_id"]) != g]
    amount = lambda s: int(s["amount"] or 0)  # noqa: E731
    paid = lambda s: bool(int(s.get("is_paid") or 0))  # noqa: E731
    in_total, out_total = sum(map(amount, ins)), sum(map(amount, outs))
    in_paid = sum(amount(s) for s in ins if paid(s))
    waiting = {int(s["from_member_id"]) for s in ins if not paid(s)}
    people = {int(s["from_member_id"]) for s in ins}
    # What the gatherer owes for the evening is already in their pocket.
    have = in_paid + max(0, out_total - in_total) - sum(amount(s) for s in outs if paid(s))
    back = []
    for s in sorted(outs, key=lambda s: (paid(s), -amount(s), int(s["to_member_id"]))):
        missing = 0
        if not paid(s):
            missing = max(0, amount(s) - max(0, have))
            have = max(0, have - amount(s))
        back.append(
            {
                "id": int(s.get("id") or 0),
                "to_member_id": int(s["to_member_id"]),
                "to_name": s.get("to_name") or "",
                "amount": amount(s),
                "is_paid": paid(s),
                "missing": missing,
            }
        )
    return {
        "in_total": in_total,
        "in_paid": in_paid,
        "people": len(people),
        "people_paid": len(people - waiting),
        "back": back,
        "keep": in_total - out_total,  # > 0: what the gatherer fronted; < 0: what they add
    }
