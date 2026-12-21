"""Báo cáo thị trường ẩn danh (đợt 2, 19/12/2026, owner approved mockups I1–I2). Pure part: market_report.py.

Site owner only:
- GET /api/admin/market-report?month=YYYY-MM — the month's numbers (hidden cells carry no number).
- GET /api/admin/market-report.csv?month= — the same, Excel-ready (UTF-8 BOM, shown cells only).
- GET /api/admin/market-report/print?month= — a printable page to save as PDF for a brand.

Only groups with "Góp số liệu ẩn danh" on (Nhóm dùng những gì → share_data, off until the group
turned it off) are read; the report never names a group or a person.
"""

import html
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, Response

import evidence as ev
import market_report as mr
from api import evidence_data
from api.deps import require_admin
from api.routes_features import shares_data
from database import db_cursor
from monetization import feature_on, record_monetization_event, today_vn

router = APIRouter()
SWITCH = "market_report"  # off until a lawyer has read the report and the consent wording
OFF_DETAIL = "Báo cáo thị trường đang tắt — bật ở Cài đặt → Công tắc."


def _month(month: Optional[str]) -> str:
    text = (month or "").strip()
    if not text:
        first = today_vn().replace(day=1)
        return (first - timedelta(days=1)).strftime("%Y-%m")  # last full month
    try:
        date.fromisoformat(f"{text}-01")
    except ValueError:
        raise HTTPException(status_code=400, detail="Tháng phải có dạng YYYY-MM.")
    return text


def report(cur, month: str) -> Dict[str, Any]:
    cur.execute("SELECT id, features FROM groups")
    sharing = [int(r["id"]) for r in cur.fetchall() if shares_data(r["features"])]
    if not sharing:
        return mr.build(month, [], [], [], 0)
    start = date.fromisoformat(f"{month}-01")
    roots = ev.clusters(evidence_data.group_devices(cur, sharing, start - timedelta(days=ev.LOOKBACK_DAYS)))
    marks = ",".join("?" * len(sharing))
    cur.execute(
        f"""
        SELECT group_id, brand, price_per_tube FROM shuttle_batches
        WHERE group_id IN ({marks}) AND substr(bought_on, 1, 7) = ? AND price_per_tube > 0 AND TRIM(brand) != ''
        """,
        (*sharing, month),
    )
    prices = [
        {"cluster": roots.get(int(r["group_id"]), int(r["group_id"])), "brand_key": ev.norm_name(r["brand"]), "brand": " ".join(r["brand"].split()), "price": int(r["price_per_tube"])}
        for r in cur.fetchall()
    ]
    cur.execute(
        f"""
        SELECT DISTINCT u.group_id, b.brand FROM shuttle_usage u JOIN sessions s ON s.id = u.session_id JOIN shuttle_batches b ON b.id = u.batch_id
        WHERE u.group_id IN ({marks}) AND substr(s.played_at, 1, 7) = ? AND TRIM(b.brand) != ''
        """,
        (*sharing, month),
    )
    uses = [{"cluster": roots.get(int(r["group_id"]), int(r["group_id"])), "brand_key": ev.norm_name(r["brand"]), "brand": " ".join(r["brand"].split())} for r in cur.fetchall()]
    cur.execute(
        f"""
        SELECT s.id, s.group_id,
               (SELECT COUNT(*) FROM session_participants p WHERE p.session_id = s.id) AS people,
               (SELECT SUM(u.count) FROM shuttle_usage u WHERE u.session_id = s.id) AS shuttles
        FROM sessions s WHERE s.group_id IN ({marks}) AND substr(s.played_at, 1, 7) = ? AND COALESCE(s.is_template, 0) = 0
        """,
        (*sharing, month),
    )
    sessions = [
        {"cluster": roots.get(int(r["group_id"]), int(r["group_id"])), "people": int(r["people"] or 0), "shuttles": int(r["shuttles"]) if r["shuttles"] else None}
        for r in cur.fetchall()
        if int(r["people"] or 0) >= 2
    ]
    contributing = {r["cluster"] for r in prices} | {r["cluster"] for r in uses} | {r["cluster"] for r in sessions}
    return mr.build(month, prices, uses, sessions, len(contributing))


@router.get("/api/admin/market-report")
def admin_market_report(month: Optional[str] = Query(None), _key: str = Depends(require_admin)):
    m = _month(month)
    if not feature_on(SWITCH):
        out = {"off": True, "month": m}
    else:
        with db_cursor() as cur:
            out = report(cur, m)
    first = today_vn().replace(day=1)
    months = []
    for _ in range(7):
        months.append(first.strftime("%Y-%m"))
        first = (first - timedelta(days=1)).replace(day=1)
    out["months"] = months
    return out


@router.get("/api/admin/market-report.csv")
def admin_market_report_csv(month: Optional[str] = Query(None), _key: str = Depends(require_admin)):
    if not feature_on(SWITCH):
        raise HTTPException(status_code=409, detail=OFF_DETAIL)
    m = _month(month)
    with db_cursor() as cur:
        text = mr.to_csv(report(cur, m))
        record_monetization_event(cur, "market_report", "csv", None)
    return Response(
        content="\ufeff" + text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="smashpay-thi-truong-{m}.csv"'},
    )


def _vnd(n: int) -> str:
    return f"{int(n):,}".replace(",", ".") + "đ"


@router.get("/api/admin/market-report/print", response_class=HTMLResponse)
def admin_market_report_print(month: Optional[str] = Query(None), _key: str = Depends(require_admin)):
    if not feature_on(SWITCH):
        raise HTTPException(status_code=409, detail=OFF_DETAIL)
    m = _month(month)
    with db_cursor() as cur:
        rep = report(cur, m)
        record_monetization_event(cur, "market_report", "print", None)
    e = html.escape
    rows_p = "".join(
        f"<tr><td>{e(p['brand'])}</td><td>{p['groups']}</td><td>{_vnd(p['median'])}</td><td>{_vnd(p['low'])} – {_vnd(p['high'])}</td></tr>"
        for p in rep["prices"]
        if not p["hidden"]
    ) or '<tr><td colspan="4">Chưa đủ nhóm để hiện.</td></tr>'
    rows_s = "".join(f"<tr><td>{e(b['brand'])}</td><td>{b['groups']}</td><td>{b['pct']}%</td></tr>" for b in rep["share"]["brands"]) or '<tr><td colspan="3">Chưa đủ nhóm để hiện.</td></tr>'
    rows_o = "".join(
        f"<tr><td>{label}</td><td>{rep[k]['median']}</td><td>{rep[k]['low']} – {rep[k]['high']}</td><td>{rep[k]['groups']}</td></tr>"
        for k, label in (("shuttles", "Số quả mỗi buổi"), ("people", "Người mỗi buổi"))
        if not rep[k]["hidden"]
    ) or '<tr><td colspan="4">Chưa đủ nhóm để hiện.</td></tr>'
    page = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Báo cáo thị trường cầu lông {e(m)} · SmashPay</title>
<style>body{{font-family:system-ui,Segoe UI,Arial,sans-serif;color:#0f2b25;margin:32px;max-width:760px}}h1{{font-size:26px;margin:0}}
p.sub{{color:#5b6f69;margin:6px 0 22px}}h2{{font-size:16px;margin:26px 0 8px;text-transform:uppercase;letter-spacing:.04em;color:#3d5a52}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #dbe5e1;padding:8px 6px;text-align:left;font-size:14px}}th{{color:#5b6f69;font-weight:600}}
.foot{{margin-top:28px;font-size:12px;color:#5b6f69;line-height:1.5}}@media print{{body{{margin:12mm}}}}</style></head><body>
<h1>Báo cáo thị trường cầu lông · tháng {e(m[5:7])}/{e(m[:4])}</h1>
<p class="sub">Từ {rep['groups']} nhóm chơi dùng SmashPay góp số liệu ẩn danh · ô dưới {rep['min_groups']} nhóm không hiện</p>
<h2>Giá ống cầu nhóm trả</h2><table><tr><th>Loại cầu</th><th>Số nhóm</th><th>Trung vị / ống</th><th>Phần lớn nhóm</th></tr>{rows_p}</table>
<h2>Loại cầu các nhóm dùng</h2><table><tr><th>Loại cầu</th><th>Số nhóm</th><th>% số nhóm</th></tr>{rows_s}</table>
<h2>Một buổi</h2><table><tr><th></th><th>Trung vị</th><th>Phần lớn nhóm</th><th>Số nhóm</th></tr>{rows_o}</table>
<p class="foot">Mỗi nhóm được tính một lần (lấy số giữa của chính nhóm đó), các nhóm dùng chung phần lớn máy tính là một.
Không có tên nhóm, tên người hay một buổi riêng lẻ nào. Nhóm nào tắt “Góp số liệu ẩn danh” thì không được tính. SmashPay · smashpay.bot-keep.xyz</p>
</body></html>"""
    return HTMLResponse(page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})
