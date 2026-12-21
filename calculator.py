"""Pure calculation engine for badminton session expense splitting and debt simplification."""

from typing import Any, Dict, List, Optional, Tuple


def _split_integer_evenly(total: int, count: int) -> List[int]:
    """Split an integer VND amount across `count` people so the sum equals `total` exactly."""
    if count <= 0:
        return []
    base = total // count
    remainder = total % count
    return [base + (1 if idx < remainder else 0) for idx in range(count)]


def _split_integer_by_weights(total: int, weights: List[int]) -> List[int]:
    """Split `total` in proportion to `weights` (largest remainders get the leftover đồng),
    so the sum equals `total` exactly and a weight of 0 pays 0."""
    weight_sum = sum(max(0, int(w)) for w in weights)
    if weight_sum <= 0:
        return [0 for _ in weights]
    raw = [total * max(0, int(w)) for w in weights]
    shares = [r // weight_sum for r in raw]
    left = total - sum(shares)
    order = sorted(range(len(weights)), key=lambda i: (-(raw[i] % weight_sum), i))
    for i in order[:left]:
        shares[i] += 1
    return shares


def _format_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _unit_fee(exp: Dict[str, Any]) -> int:
    """5.000đ only when the fee is missing. An explicit 0 stays 0."""
    raw = exp.get("unit_fee")
    if raw is None or raw == "":
        return 5000
    return max(0, int(raw))


def _session_ids(raw_ids: Any, member_map: Dict[int, Dict[str, Any]]) -> List[int]:
    """People still in the session, in the stored order, without duplicates."""
    seen = set()
    picked: List[int] = []
    for pid in raw_ids or []:
        pid = int(pid)
        if pid in member_map and pid not in seen:
            seen.add(pid)
            picked.append(pid)
    return picked


def _allocate_by_weights(total: int, weights: List[int]) -> List[int]:
    """Split `total` in proportion to `weights` so the parts sum to `total` exactly."""
    count = len(weights)
    if count == 0:
        return []
    if total <= 0:
        return [0] * count
    weight_sum = sum(max(0, int(w)) for w in weights)
    if weight_sum <= 0:
        return _split_integer_evenly(total, count)
    safe_weights = [max(0, int(w)) for w in weights]
    if total >= weight_sum:
        return safe_weights
    base = [(total * w) // weight_sum for w in safe_weights]
    leftover = total - sum(base)
    order = sorted(
        range(count),
        key=lambda idx: (-(total * safe_weights[idx] % weight_sum), idx),
    )
    for idx in order[:leftover]:
        base[idx] += 1
    return base


# A drop-in price covers the court and the shuttles; drinks, food and parking stay as usual.
GUEST_FEE_CATEGORIES = ("court", "shuttle")


def _proportional(total: int, weights: List[int]) -> List[int]:
    """Split a non-negative `total` in proportion to `weights` (largest remainder).

    Unlike _allocate_by_weights, the parts may exceed the weights; they always sum to `total`.
    """
    count = len(weights)
    if count == 0:
        return []
    if total <= 0:
        return [0] * count
    safe = [max(0, int(w)) for w in weights]
    weight_sum = sum(safe)
    if weight_sum == 0:
        return _split_integer_evenly(total, count)
    base = [total * w // weight_sum for w in safe]
    leftover = total - sum(base)
    order = sorted(range(count), key=lambda idx: (-(total * safe[idx] % weight_sum), idx))
    for idx in order[:leftover]:
        base[idx] += 1
    return base


def _reshape(member: Dict[str, Any], cats: Dict[str, int], new_total: int) -> int:
    """Move a member's shared (equal-split) cost to `new_total`, keeping its category mix."""
    keys = list(cats.keys())
    old = [cats[k] for k in keys]
    new = _proportional(new_total, old)
    for key, before, after in zip(keys, old, new):
        member["breakdown"][key] += after - before
    delta = new_total - sum(old)
    member["consumed"] += delta
    return delta


def _signed_split(total: int, weights: List[int]) -> List[int]:
    """_proportional for a total that may be negative (a refund spreads like a cost)."""
    if total >= 0:
        return _proportional(total, weights)
    return [-part for part in _proportional(-total, weights)]


def _add_spread(member: Dict[str, Any], weights: Dict[str, int], delta: int) -> None:
    """Add `delta` (any sign) to a member's consumption, spread over `weights`' categories."""
    keys = list(weights.keys()) or ["court"]
    parts = _signed_split(delta, [weights.get(k, 0) for k in keys])
    for key, part in zip(keys, parts):
        member["breakdown"][key] += part
    member["consumed"] += delta


def _apply_guest_fee(
    member_map: Dict[int, Dict[str, Any]],
    shared: Dict[int, Dict[str, int]],
    guest_ids: set,
    guest_fee: int,
    warnings: List[str],
    guest_fee_female: int = 0,
    genders: Optional[Dict[int, str]] = None,
    exact: bool = False,
    shared_paid: Optional[Dict[int, Dict[str, int]]] = None,
    even: bool = False,
) -> Dict[str, Any]:
    """Drop-in players pay a fixed amount for the court and shuttles split evenly;
    regular members share what is left. Drinks, food and parking are not touched.

    guest_fee is the price for everyone; guest_fee_female (> 0) replaces it for guests
    marked female. A guest whose price is 0 splits evenly like a regular. Old sessions
    only have guest_fee, so they stay exactly as before.

    Old sessions (exact=False): the guests' total is capped at the whole shared pool so
    regulars never go below zero, and a session of guests only is split evenly.

    Sessions made since the guest prices for men and women (exact=True, sessions.guest_exact):
    every guest pays exactly their price. What is left of the court and shuttle cost, which
    may be negative when guests pay more, goes to the regular players in proportion to their
    share; with no regular player it goes to whoever paid the court and shuttles (a host
    running an evening for drop-in players keeps the difference or covers the gap).

    even (guest_exact = 2, sessions made since 21/12/2026): regulars whose shares differ only by
    the odd đồng of splitting pay the same. Older sessions keep the numbers people were told.
    """
    fee = max(0, int(guest_fee or 0))
    fee_f = max(0, int(guest_fee_female or 0))
    genders = genders or {}
    info: Dict[str, Any] = {
        "fee": fee,
        "fee_female": fee_f,
        "per_guest": 0,
        "guest_ids": [],
        "applied": False,
    }

    def price(pid: int) -> int:
        return fee_f if fee_f > 0 and genders.get(pid) == "f" else fee

    if fee <= 0 and fee_f <= 0:
        return info
    guests = sorted(
        pid for pid, cats in shared.items() if pid in guest_ids and sum(cats.values()) > 0 and price(pid) > 0
    )
    regulars = sorted(pid for pid, cats in shared.items() if pid not in guests and sum(cats.values()) > 0)
    if not guests:
        return info
    info["guest_ids"] = guests
    pool = sum(sum(cats.values()) for cats in shared.values())
    if exact:
        payers = {pid: cats for pid, cats in (shared_paid or {}).items() if sum(cats.values()) > 0}
        if regulars or payers:
            return _apply_exact_guest_prices(member_map, shared, guests, regulars, payers, price, info, even)
    if not regulars:
        warnings.append("Buổi này chỉ có khách vãng lai nên vẫn chia đều, chưa áp giá cố định cho khách.")
        return info

    wanted = [price(pid) for pid in guests]
    if sum(wanted) > pool:
        guest_totals = _proportional(pool, wanted)
        warnings.append(
            "Giá khách vãng lai vượt tổng tiền sân + cầu của buổi — "
            f"mỗi khách chỉ tính tối đa {_format_vnd(max(guest_totals))}."
        )
    else:
        guest_totals = wanted

    guest_delta = 0
    for pid, total in zip(guests, guest_totals):
        guest_delta += _reshape(member_map[pid], shared[pid], total)

    regular_old = [sum(shared[pid].values()) for pid in regulars]
    regular_new = _proportional(sum(regular_old) - guest_delta, regular_old)
    for pid, total in zip(regulars, regular_new):
        _reshape(member_map[pid], shared[pid], total)

    info["per_guest"] = max(guest_totals)
    info["prices"] = {str(pid): total for pid, total in zip(guests, guest_totals)}
    info["applied"] = True
    return info


ROUNDING_GAP = 10  # đồng: shares this close come from splitting the same bills


def _apply_exact_guest_prices(
    member_map: Dict[int, Dict[str, Any]],
    shared: Dict[int, Dict[str, int]],
    guests: List[int],
    regulars: List[int],
    payers: Dict[int, Dict[str, int]],
    price,
    info: Dict[str, Any],
    even: bool = False,
) -> Dict[str, Any]:
    guest_delta = 0
    prices = {}
    for pid in guests:
        prices[str(pid)] = price(pid)
        guest_delta += _reshape(member_map[pid], shared[pid], price(pid))
    if regulars:
        old = [sum(shared[pid].values()) for pid in regulars]
        # Regulars who shared the same bills differ by the odd đồng only: split evenly, or 620.000đ
        # for five came out as 123.999 / 124.000 / 124.001 (and 124.001 rounds up to 125.000).
        same = even and max(old) - min(old) <= ROUNDING_GAP
        new = _signed_split(sum(old) - guest_delta, [1] * len(old) if same else old)
        for pid, before, after in zip(regulars, old, new):
            _add_spread(member_map[pid], shared[pid], after - before)
        info["absorbed_by"] = regulars
    else:
        ids = sorted(payers)
        parts = _signed_split(-guest_delta, [sum(payers[pid].values()) for pid in ids])
        for pid, part in zip(ids, parts):
            _add_spread(member_map[pid], payers[pid], part)
        info["absorbed_by"] = ids
    info["per_guest"] = max(prices.values())
    info["prices"] = prices
    # > 0: guests paid more than an even share (the regulars or the host keep it); < 0: they cover it.
    info["margin"] = guest_delta
    info["exact"] = True
    info["applied"] = True
    return info


def _find_cycles(links: Dict[int, int]) -> set:
    cyclic = set()
    for start in links:
        seen: List[int] = []
        index: Dict[int, int] = {}
        cur = start
        while cur in links and cur not in cyclic and cur not in index:
            index[cur] = len(seen)
            seen.append(cur)
            cur = links[cur]
        if cur in index:
            cyclic.update(seen[index[cur] :])
    return cyclic


def _resolve_joint_payments(member_map: Dict[int, Dict[str, Any]]) -> List[str]:
    """Roll balances along payer chains. A cycle keeps each person's own balance."""
    links: Dict[int, int] = {}
    for mid, info in member_map.items():
        payer_id = info.get("payer_member_id")
        if payer_id is None:
            continue
        payer_id = int(payer_id)
        if payer_id in member_map and payer_id != mid:
            links[mid] = payer_id

    cyclic = _find_cycles(links)
    warnings: List[str] = []
    if cyclic:
        names = [member_map[mid]["name"] for mid in sorted(cyclic)]
        warnings.append(
            "Ghép trả chung bị vòng giữa "
            + ", ".join(names)
            + ". Những người trong vòng tự giữ số dư của mình."
        )

    active: Dict[int, int] = {}
    for mid, payer_id in links.items():
        if mid in cyclic or payer_id in cyclic:
            member_map[mid]["couple_cycle"] = True
            continue
        active[mid] = payer_id

    def root_of(mid: int) -> int:
        seen = set()
        cur = mid
        while cur in active and cur not in seen:
            seen.add(cur)
            cur = active[cur]
        return cur

    original_net = {mid: int(info["net"]) for mid, info in member_map.items()}
    grouped: Dict[int, List[int]] = {}
    for mid in active:
        root = root_of(mid)
        if root == mid:
            continue
        grouped.setdefault(root, []).append(mid)

    for root, deps in grouped.items():
        root_info = member_map[root]
        ordered = sorted(deps, key=lambda mid: (member_map[mid]["name"].casefold(), mid))
        for mid in ordered:
            info = member_map[mid]
            info["paid_by_name"] = root_info["name"]
            info["net"] = 0
            root_info["paid_for_names"].append(info["name"])
            root_info["net"] += original_net[mid]
    return warnings


def session_is_settled(member_summaries: List[Dict[str, Any]], settlements: List[Dict[str, Any]]) -> bool:
    """Settled when every transfer is paid and the transfers cover every balance.

    `net` is the balance before transfers. A normal debtor still has a negative
    net while their transfer is what clears it. A session is not finished when
    some balance has no matching transfer, so the nets must sum to zero.
    """
    if not settlements:
        return False
    if any(not int(item.get("is_paid") or 0) for item in settlements):
        return False
    return sum(int(item["net"]) for item in member_summaries) == 0


def _apply_passes(
    member_map: Dict[int, Dict[str, Any]],
    pass_uses: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Thẻ 10 buổi / gói tháng (Đợt 5.4): the holder's court + shuttle share is already
    paid to the receiver, so it moves from the holder's balance to the receiver's.
    Drinks, parking and anything else the holder had are still theirs to pay."""
    for info in member_map.values():
        info["pass_covered"] = 0
        info["pass_received"] = 0
    applied: List[Dict[str, Any]] = []
    for use in pass_uses or []:
        holder, receiver = int(use["member_id"]), int(use["to_member_id"])
        if holder == receiver or holder not in member_map or receiver not in member_map:
            continue
        amount = sum(int(member_map[holder]["breakdown"].get(cat, 0)) for cat in GUEST_FEE_CATEGORIES)
        if amount <= 0:
            continue
        member_map[holder]["net"] += amount
        member_map[holder]["pass_covered"] += amount
        member_map[receiver]["net"] -= amount
        member_map[receiver]["pass_received"] += amount
        applied.append({**use, "amount": amount})
    return applied


def _apply_company(
    member_map: Dict[int, Dict[str, Any]],
    company: Optional[Dict[str, Any]],
    warnings: List[str],
) -> Optional[Dict[str, Any]]:
    """Gói doanh nghiệp (đợt 3, DN3): the company pays part of each employee's court share. That
    part leaves the employee's balance and is owed to `to` by the company (end of month, outside
    the app), so nobody transfers it this evening. `fixed` = the parts pinned when the evening
    was closed; otherwise they come from the mode, the court shares here and what is left of the
    monthly cap. An employee whose court a pass already covers gets nothing more."""
    import company_plan as cp

    for info in member_map.values():
        info["company_paid"] = 0
        info["company_in"] = 0
    if not company:
        return None
    to = int(company.get("to") or 0)
    if to not in member_map:
        warnings.append("Phần công ty trả chưa được trừ vì người nhận tiền công ty không có trong buổi.")
        return None
    if company.get("fixed") is not None:
        covers = {int(k): int(v) for k, v in (company.get("fixed") or {}).items() if int(k) in member_map and int(v) > 0}
    else:
        covers = {}
        for mid in company.get("employees") or []:
            mid = int(mid)
            if mid not in member_map or member_map[mid].get("pass_covered"):
                continue
            part = cp.cover_for(company.get("mode") or "half_court", int(company.get("amount") or 0), int(member_map[mid]["breakdown"].get("court", 0)))
            if part > 0:
                covers[mid] = part
        covers = cp.cap(covers, company.get("left"))
    for mid, part in covers.items():
        member_map[mid]["net"] += part
        member_map[mid]["company_paid"] += part
        member_map[to]["net"] -= part
        member_map[to]["company_in"] += part
    return {"to": to, "covers": covers, "total": sum(covers.values())}


def _apply_prepayments(
    member_map: Dict[int, Dict[str, Any]],
    prepayments: List[Dict[str, Any]],
    warnings: List[str],
) -> None:
    """Money a player handed someone before the session (cọc giữ chỗ) counts toward what
    they owe: it moves both balances but not paid / consumed or the session totals.
    Applied after pay chains, so a player whose share someone else covers gets it back."""
    for info in member_map.values():
        info["prepaid_out"] = 0
        info["prepaid_in"] = 0
    for item in prepayments or []:
        src, dst = int(item["from_member_id"]), int(item["to_member_id"])
        amount = int(item.get("amount") or 0)
        if amount <= 0 or src == dst:
            continue
        if src not in member_map or dst not in member_map:
            who = member_map.get(src, member_map.get(dst, {})).get("name") or "Một người"
            warnings.append(f"Khoản cọc {amount:,}đ của {who} chưa được trừ vì người gửi hoặc người nhận cọc không có trong buổi.".replace(",", "."))
            continue
        member_map[src]["net"] += amount
        member_map[src]["prepaid_out"] += amount
        member_map[dst]["net"] -= amount
        member_map[dst]["prepaid_in"] += amount


def calculate_session_summary(
    participants: List[Dict[str, Any]],
    expenses: List[Dict[str, Any]],
    guest_fee: int = 0,
    prepayments: Optional[List[Dict[str, Any]]] = None,
    guest_fee_female: int = 0,
    guest_exact: int = 0,
    pass_uses: Optional[List[Dict[str, Any]]] = None,
    shuttle_matches: Optional[Dict[int, int]] = None,
    company: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Calculate per-member breakdown, net balances, and minimum transfers.

    `shuttle_matches` (Đợt 8.3, optional): {member_id: matches played this session}. When
    given, equal-split shuttle expenses are shared by match count instead of per head:
    someone who played no match pays no shuttles; court and the rest stay per head. If
    nobody in an expense played a saved match, it falls back to per head with a warning.

    Supported expense structures:
    - split_type == 'equal_split':
        Divides `total_amount` equally among session members in `participant_ids`.
        Parking with `parking_mode == 'included_in_court'` is peeled out of court
        invoices in creation order before the court remainder is split. The court
        payer is still credited with the full invoice. The amount shown for the
        court line is the remainder after that peel.
    - split_type == 'parking':
        Each session member in `participant_ids` consumes `unit_fee` (5.000 when missing, 0 when set to 0).
        `separate_payer` credits `payer_id` with the sum of those fees.
        `included_in_court` does not credit a separate payer. Only the portion that
        fits in the court invoices is charged, except when the session has no court
        invoice at all: then the full fee stays as unmatched debt.
    - split_type == 'itemized':
        Contains `items`: each item has `amount`, `pricing_mode` ('per_person' | 'split_total'),
        and `participant_ids`.
        - 'per_person': each selected member pays `amount`; subtotal = `amount * len(participant_ids)`.
        - 'split_total': `amount` is split evenly among selected members; subtotal = `amount`.
        `payer_id` is credited with the sum of all item subtotals.

    People no longer in the session are ignored. A fixed invoice (equal split or
    split-total) is re-split among whoever remains. A per-person price or a
    separate parking fee drops the removed person's share.
    Couple links roll the whole balance to the final payer. A cycle is not rolled.

    guest_fee > 0: drop-in players (is_regular falsy) pay exactly that amount for the
    court and shuttle costs split evenly; regular members share the rest (see _apply_guest_fee).
    guest_fee_female > 0: the price for guests whose member gender is "f".
    guest_exact: guests pay exactly their price, uncapped (sessions made since Đợt 3.3).
    """
    member_map: Dict[int, Dict[str, Any]] = {}
    guest_ids = set()
    genders: Dict[int, str] = {}
    for m in participants:
        mid = int(m["id"])
        genders[mid] = str(m.get("gender") or "")
        # A session snapshot (is_guest) wins over the member's current label.
        is_guest = bool(m["is_guest"]) if "is_guest" in m and m["is_guest"] is not None else not m.get("is_regular", 1)
        if is_guest:
            guest_ids.add(mid)
        member_map[mid] = {
            "member_id": mid,
            "name": m["name"],
            "bank_id": m.get("bank_id", ""),
            "account_no": m.get("account_no", ""),
            "account_name": m.get("account_name", ""),
            "payer_member_id": m.get("payer_member_id"),
            "couple_cycle": False,
            "paid": 0,
            "consumed": 0,
            "net": 0,
            "breakdown": {
                "court": 0,
                "shuttle": 0,
                "parking": 0,
                "snack": 0,
                "drink": 0,
                "other": 0,
            },
        }

    # Ensure any payer who might not be in participants is still tracked safely
    def ensure_member(mid: int, fallback_name: str = "") -> None:
        if mid not in member_map:
            member_map[mid] = {
                "member_id": mid,
                "name": fallback_name or f"TV #{mid}",
                "bank_id": "",
                "account_no": "",
                "account_name": "",
                "payer_member_id": None,
                "couple_cycle": False,
                "paid": 0,
                "consumed": 0,
                "net": 0,
                "breakdown": {
                    "court": 0,
                    "shuttle": 0,
                    "parking": 0,
                    "snack": 0,
                    "drink": 0,
                    "other": 0,
                },
            }

    category_totals = {
        "court": 0,
        "shuttle": 0,
        "parking": 0,
        "snack": 0,
        "drink": 0,
        "other": 0,
    }
    warnings: List[str] = []
    shared: Dict[int, Dict[str, int]] = {}
    shared_paid: Dict[int, Dict[str, int]] = {}  # who paid the court / shuttles, by category
    expense_computed_totals: Dict[int, int] = {}
    expense_meta: Dict[int, Dict[str, int]] = {}

    def blank_meta(invoice_total: int = 0) -> Dict[str, int]:
        return {
            "invoice_total": invoice_total,
            "parking_deducted": 0,
            "parking_unfunded": 0,
            "parking_unmatched": 0,
        }

    # 1. Parking included in court invoices, counted only for people still in the session.
    included_slots: List[Tuple[int, int, int]] = []
    court_sum = 0
    court_count = 0
    for exp in expenses:
        split_type = exp.get("split_type", "equal_split")
        cat = exp.get("category", "other")
        if cat not in category_totals:
            cat = "other"
        if split_type == "equal_split" and cat == "court":
            court_count += 1
            court_sum += max(0, int(exp.get("total_amount") or 0))
        elif split_type == "parking" and (exp.get("parking_mode") or "") == "included_in_court":
            fee = _unit_fee(exp)
            exp_id = int(exp.get("id", 0))
            for pid in _session_ids(exp.get("participant_ids"), member_map):
                included_slots.append((exp_id, pid, fee))

    requested_parking = sum(fee for _, _, fee in included_slots)
    parking_unmatched = False
    if requested_parking > 0 and court_count == 0:
        parking_unmatched = True
        funded_parking = requested_parking
        peel_budget = 0
        warnings.append(
            "Đã chọn gửi xe gộp vào hóa đơn sân nhưng buổi chưa có khoản Tiền sân. "
            "Tiền xe vẫn được ghi nợ cho từng người và chưa có người nhận."
        )
    elif requested_parking > court_sum:
        funded_parking = court_sum
        peel_budget = court_sum
        warnings.append(
            f"Tổng tiền gửi xe ({_format_vnd(requested_parking)}) lớn hơn tổng hóa đơn sân "
            f"({_format_vnd(court_sum)}). Chỉ tách {_format_vnd(court_sum)}, phần vượt không ghi nợ."
        )
    else:
        funded_parking = requested_parking
        peel_budget = requested_parking

    slot_amounts = (
        [fee for _, _, fee in included_slots]
        if parking_unmatched
        else _allocate_by_weights(funded_parking, [fee for _, _, fee in included_slots])
    )
    included_charges: Dict[int, Dict[int, int]] = {}
    for (exp_id, pid, _), amount in zip(included_slots, slot_amounts):
        bucket = included_charges.setdefault(exp_id, {})
        bucket[pid] = bucket.get(pid, 0) + amount

    # 2. Process every expense
    for exp in expenses:
        exp_id = int(exp.get("id", 0))
        cat = exp.get("category", "other")
        if cat not in category_totals:
            cat = "other"
        split_type = exp.get("split_type", "equal_split")
        payer_id = exp.get("payer_id")

        if split_type == "equal_split":
            raw_total = max(0, int(exp.get("total_amount") or 0))
            p_ids = _session_ids(exp.get("participant_ids"), member_map)

            if payer_id is not None:
                payer_id = int(payer_id)
                ensure_member(payer_id, exp.get("payer_name", ""))
                member_map[payer_id]["paid"] += raw_total

            deducted = 0
            if cat == "court" and peel_budget > 0:
                deducted = min(raw_total, peel_budget)
                peel_budget -= deducted
            splittable_amount = raw_total - deducted

            shares = _split_integer_evenly(splittable_amount, len(p_ids))
            if cat == "shuttle" and shuttle_matches is not None and p_ids:
                weights = [int(shuttle_matches.get(pid, 0)) for pid in p_ids]
                if sum(weights) > 0:
                    shares = _split_integer_by_weights(splittable_amount, weights)
                elif splittable_amount > 0:
                    warnings.append("Chưa có trận nào được lưu cho buổi này nên tiền cầu vẫn chia đều.")
            for pid, share in zip(p_ids, shares):
                member_map[pid]["consumed"] += share
                member_map[pid]["breakdown"][cat] += share
                if cat in GUEST_FEE_CATEGORIES:
                    bucket = shared.setdefault(pid, {})
                    bucket[cat] = bucket.get(cat, 0) + share
            if cat in GUEST_FEE_CATEGORIES and payer_id is not None and splittable_amount > 0:
                paid_bucket = shared_paid.setdefault(payer_id, {})
                paid_bucket[cat] = paid_bucket.get(cat, 0) + splittable_amount

            category_totals[cat] += splittable_amount
            expense_computed_totals[exp_id] = splittable_amount
            meta = blank_meta(raw_total)
            meta["parking_deducted"] = deducted
            expense_meta[exp_id] = meta

        elif split_type == "parking":
            unit_fee = _unit_fee(exp)
            p_ids = _session_ids(exp.get("participant_ids"), member_map)
            parking_mode = exp.get("parking_mode") or "separate_payer"

            if parking_mode == "included_in_court":
                charge_map = included_charges.get(exp_id, {})
                charged_total = sum(charge_map.get(pid, 0) for pid in p_ids)
                requested_total = unit_fee * len(p_ids)
                for pid in p_ids:
                    amount = charge_map.get(pid, 0)
                    member_map[pid]["consumed"] += amount
                    member_map[pid]["breakdown"]["parking"] += amount
                category_totals["parking"] += charged_total
                expense_computed_totals[exp_id] = charged_total
                meta = blank_meta(requested_total)
                meta["parking_unfunded"] = 0 if parking_unmatched else max(0, requested_total - charged_total)
                meta["parking_unmatched"] = 1 if parking_unmatched else 0
                expense_meta[exp_id] = meta
            else:
                parking_total = unit_fee * len(p_ids)
                if payer_id is not None:
                    payer_id = int(payer_id)
                    ensure_member(payer_id, exp.get("payer_name", ""))
                    member_map[payer_id]["paid"] += parking_total
                for pid in p_ids:
                    member_map[pid]["consumed"] += unit_fee
                    member_map[pid]["breakdown"]["parking"] += unit_fee
                category_totals["parking"] += parking_total
                expense_computed_totals[exp_id] = parking_total
                expense_meta[exp_id] = blank_meta(parking_total)

        elif split_type == "itemized":
            items = exp.get("items", [])
            invoice_total = 0

            for item in items:
                amount = max(0, int(item.get("amount") or 0))
                pricing_mode = item.get("pricing_mode") or "per_person"
                item_pids = _session_ids(item.get("participant_ids"), member_map)

                if not item_pids or amount == 0:
                    continue

                if pricing_mode == "per_person":
                    subtotal = amount * len(item_pids)
                    for pid in item_pids:
                        member_map[pid]["consumed"] += amount
                        member_map[pid]["breakdown"][cat] += amount
                    invoice_total += subtotal
                else:
                    shares = _split_integer_evenly(amount, len(item_pids))
                    for pid, share in zip(item_pids, shares):
                        member_map[pid]["consumed"] += share
                        member_map[pid]["breakdown"][cat] += share
                    invoice_total += amount

            if payer_id is not None:
                payer_id = int(payer_id)
                ensure_member(payer_id, exp.get("payer_name", ""))
                member_map[payer_id]["paid"] += invoice_total

            category_totals[cat] += invoice_total
            expense_computed_totals[exp_id] = invoice_total
            expense_meta[exp_id] = blank_meta(invoice_total)

    # 2b. Fixed price for drop-in players
    guest_info = _apply_guest_fee(
        member_map, shared, guest_ids, guest_fee, warnings, guest_fee_female, genders, bool(guest_exact), shared_paid, int(guest_exact) >= 2
    )
    for mid, info in member_map.items():
        info["is_guest"] = mid in guest_ids

    # 3. Net balances, then roll couple chains onto the final payer
    for info in member_map.values():
        info["raw_net"] = info["paid"] - info["consumed"]
        info["net"] = info["raw_net"]
        info["paid_by_name"] = ""
        info["paid_for_names"] = []

    warnings.extend(_resolve_joint_payments(member_map))
    _apply_prepayments(member_map, prepayments or [], warnings)
    applied_passes = _apply_passes(member_map, pass_uses or [])
    company_part = _apply_company(member_map, company, warnings)

    member_summaries: List[Dict[str, Any]] = list(member_map.values())

    # 4. Simplify debts (greedy matching: largest debtor -> largest creditor)
    transfers = simplify_debts(member_summaries)

    total_spent = sum(category_totals.values())
    total_paid = sum(m["paid"] for m in member_summaries)

    return {
        "total_spent": total_spent,
        "total_paid": total_paid,
        "category_totals": category_totals,
        "member_summaries": member_summaries,
        "transfers": transfers,
        "warnings": warnings,
        "expense_computed_totals": expense_computed_totals,
        "expense_meta": expense_meta,
        "guest_fee": guest_info,
        "pass_uses": applied_passes,
        "company": company_part,
    }


def simplify_debts(member_summaries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Greedy debt simplification minimizing the number of transfers.
    Returns list of dicts: {from_member_id, to_member_id, amount}.
    """
    creditors: List[Tuple[int, int]] = []  # (amount_to_receive, member_id)
    debtors: List[Tuple[int, int]] = []    # (amount_to_pay, member_id)

    for m in member_summaries:
        net = int(m["net"])
        mid = int(m["member_id"])
        if net > 0:
            creditors.append([net, mid])
        elif net < 0:
            debtors.append([-net, mid])

    # Sort descending by amount so largest pairs clear first
    creditors.sort(key=lambda x: (-x[0], x[1]))
    debtors.sort(key=lambda x: (-x[0], x[1]))

    transfers: List[Dict[str, Any]] = []
    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        debt_amt, debtor_id = debtors[i]
        cred_amt, creditor_id = creditors[j]
        transfer_amt = min(debt_amt, cred_amt)

        if transfer_amt > 0:
            transfers.append(
                {
                    "from_member_id": debtor_id,
                    "to_member_id": creditor_id,
                    "amount": transfer_amt,
                }
            )

        debtors[i][0] -= transfer_amt
        creditors[j][0] -= transfer_amt

        if debtors[i][0] == 0:
            i += 1
        if creditors[j][0] == 0:
            j += 1

    return transfers
