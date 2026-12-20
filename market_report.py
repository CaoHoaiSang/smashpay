"""Báo cáo thị trường ẩn danh (đợt 2, 19/12/2026, owner approved mockups I1–I2) — pure functions.

Monthly numbers for shuttle brands, made only from groups that keep "Góp số liệu ẩn danh" on.
Groups that share most of their phones count as one (evidence.clusters); each group first gets
its own median, then the report takes the median across groups, so one big group cannot set a
price. A cell with fewer than MIN_GROUPS groups is hidden and left out of every download.
No group name, person or single evening ever appears.
"""

import csv
import io
from typing import Any, Dict, Iterable, List, Optional, Tuple

MIN_GROUPS = 10
OTHER = "Các loại khác"


def _pick(sorted_vals: List[float], q: float) -> float:
    if not sorted_vals:
        return 0
    i = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[i]


def spread(values: Iterable[float]) -> Tuple[float, float, float]:
    """(p10, median, p90) — "phần lớn nhóm" is the p10–p90 band."""
    vals = sorted(float(v) for v in values)
    if not vals:
        return (0, 0, 0)
    n = len(vals)
    mid = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
    return (_pick(vals, 0.1), mid, _pick(vals, 0.9))


def _per_cluster(rows: Iterable[Dict[str, Any]], value: str, key: Optional[str] = None) -> Dict[Any, Dict[int, List[float]]]:
    out: Dict[Any, Dict[int, List[float]]] = {}
    for r in rows:
        bucket = out.setdefault(r[key] if key else "", {})
        bucket.setdefault(int(r["cluster"]), []).append(float(r[value]))
    return out


def _round_k(v: float) -> int:
    return int(round(v / 1000.0)) * 1000


def brand_prices(rows: Iterable[Dict[str, Any]], min_groups: int = MIN_GROUPS) -> List[Dict[str, Any]]:
    """rows: {cluster, brand_key, brand, price} -> per brand: groups, median, low, high, hidden."""
    rows = list(rows)
    names: Dict[str, Dict[str, int]] = {}
    for r in rows:
        names.setdefault(r["brand_key"], {}).setdefault(r["brand"], 0)
        names[r["brand_key"]][r["brand"]] += 1
    out = []
    for key, by_cluster in _per_cluster(rows, "price", "brand_key").items():
        medians = [spread(v)[1] for v in by_cluster.values()]
        name = max(names[key].items(), key=lambda kv: (kv[1], kv[0]))[0]
        item = {"brand": name, "groups": len(medians), "hidden": len(medians) < min_groups}
        if not item["hidden"]:
            low, mid, high = spread(medians)
            item.update({"median": _round_k(mid), "low": _round_k(low), "high": _round_k(high)})
        out.append(item)
    return sorted(out, key=lambda x: (x["hidden"], -x["groups"], x["brand"]))


def brand_share(rows: Iterable[Dict[str, Any]], min_groups: int = MIN_GROUPS) -> Dict[str, Any]:
    """rows: {cluster, brand_key, brand} (a brand a group used that month) -> share of groups."""
    rows = list(rows)
    clusters = {int(r["cluster"]) for r in rows}
    total = len(clusters)
    by_brand: Dict[str, set] = {}
    names: Dict[str, str] = {}
    for r in rows:
        by_brand.setdefault(r["brand_key"], set()).add(int(r["cluster"]))
        names.setdefault(r["brand_key"], r["brand"])
    if total < min_groups:
        return {"groups": total, "hidden": True, "brands": []}
    shown, other = [], set()
    for key, groups in by_brand.items():
        if len(groups) >= min_groups:
            shown.append({"brand": names[key], "groups": len(groups), "pct": round(100 * len(groups) / total)})
        else:
            other |= groups
    shown.sort(key=lambda x: (-x["groups"], x["brand"]))
    if other:
        shown.append({"brand": OTHER, "groups": len(other), "pct": round(100 * len(other) / total)})
    return {"groups": total, "hidden": False, "brands": shown}


def per_session(rows: Iterable[Dict[str, Any]], field: str, min_groups: int = MIN_GROUPS) -> Dict[str, Any]:
    """rows: {cluster, <field>} one per evening -> median over groups' own medians, p10–p90."""
    by = _per_cluster([r for r in rows if r.get(field) is not None], field).get("", {})
    medians = [spread(v)[1] for v in by.values()]
    if len(medians) < min_groups:
        return {"groups": len(medians), "hidden": True}
    low, mid, high = spread(medians)
    return {"groups": len(medians), "hidden": False, "median": round(mid), "low": round(low), "high": round(high)}


def build(month: str, prices: List[Dict[str, Any]], uses: List[Dict[str, Any]], sessions: List[Dict[str, Any]], groups: int, min_groups: int = MIN_GROUPS) -> Dict[str, Any]:
    return {
        "month": month,
        "groups": groups,
        "min_groups": min_groups,
        "prices": brand_prices(prices, min_groups),
        "share": brand_share(uses, min_groups),
        "shuttles": per_session(sessions, "shuttles", min_groups),
        "people": per_session(sessions, "people", min_groups),
    }


def _cell(value: Any) -> Any:
    """E9: a shuttle name typed by a group must never run as a formula when Excel opens the file."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class _SafeWriter:
    def __init__(self, buf):
        self._w = csv.writer(buf)

    def writerow(self, row):
        self._w.writerow([_cell(v) for v in row])


def to_csv(report: Dict[str, Any]) -> str:
    """Only cells that are shown on screen: hidden ones are not in the file either."""
    buf = io.StringIO()
    w = _SafeWriter(buf)
    w.writerow(["Báo cáo thị trường SmashPay", report["month"], f"{report['groups']} nhóm góp số liệu", f"ô dưới {report['min_groups']} nhóm không có"])
    w.writerow([])
    w.writerow(["Giá ống cầu nhóm trả", "Số nhóm", "Trung vị (đ/ống)", "Phần lớn nhóm từ", "đến"])
    for p in report["prices"]:
        if not p["hidden"]:
            w.writerow([p["brand"], p["groups"], p["median"], p["low"], p["high"]])
    w.writerow([])
    w.writerow(["Loại cầu các nhóm dùng", "Số nhóm", "% số nhóm"])
    for b in report["share"]["brands"]:
        w.writerow([b["brand"], b["groups"], b["pct"]])
    w.writerow([])
    w.writerow(["Một buổi", "Trung vị", "Phần lớn nhóm từ", "đến", "Số nhóm"])
    for key, label in (("shuttles", "Số quả mỗi buổi"), ("people", "Người mỗi buổi")):
        cell = report[key]
        if not cell["hidden"]:
            w.writerow([label, cell["median"], cell["low"], cell["high"], cell["groups"]])
    return buf.getvalue()
