"""Gói doanh nghiệp — công ty hỗ trợ tiền sân (đợt 3, mẫu DN1–DN5). Behind features.company_plan (off):
SmashPay billing a company needs an invoice, i.e. a registered household business or company
(AGENTS.md §0, 3) — until then only trials. Pure rules: company_plan.py; the money: api/company_cover.py.

Group:
- GET  /api/group/company                     DN1 (Trưởng nhóm sees settings) / DN2 (everyone: my answer)
- PUT  /api/group/company                     DN1: Trưởng nhóm only; the first save asks SmashPay for a quote
- POST /api/group/company/rotate              new HR link, the old one stops at once
- POST /api/group/company/me {answer}         DN2: "Mình là nhân viên" / "Mình là khách" — login + an
                                              approved name in the group (only then a name reaches HR)
HR (read only, no login): GET /api/public/company/{token}?month=YYYY-MM (DN4), …/report.csv
Site owner: GET /api/admin/company-plans (DN5), POST /api/admin/company-plans/{group_id}/{trial|active|off}

HR never sees bank accounts of employees, debts, matches or Tin; the company pays the club member
straight (SmashPay never holds it).
"""

import csv
import io
import json
import os
import secrets
from datetime import date, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import company_plan as cp
from api import company_cover, name_claims, pay_marks
from api.deps import _client_ip, ensure_leader, login_account_id, require_access, require_admin, require_admin_write
from api.money_log import now_vn_text
from database import db_cursor
from monetization import feature_on, record_monetization_event, today_vn
from rate_limit import SlidingWindowLimiter

router = APIRouter()
SWITCH = "company_plan"
APP_HEADER = "x-smashpay-app"
_report_limiter = SlidingWindowLimiter(limit=120, window_seconds=600)


def reset_limiters() -> None:
    _report_limiter.clear()


def _gate() -> None:
    if not feature_on(SWITCH):
        raise HTTPException(status_code=403, detail="Gói doanh nghiệp chưa mở.")


def invoice_ready() -> bool:
    """SmashPay can issue an invoice (registered business): only then a paid plan."""
    return os.environ.get("SMASHPAY_COMPANY_INVOICE", "").lower() == "on"


class CompanyIn(BaseModel):
    company: str = Field(..., min_length=2, max_length=80)
    mode: Literal["half_court", "per_session", "full_court"] = "half_court"
    amount: int = Field(0, ge=0, le=5_000_000)
    month_cap: int = Field(0, ge=0, le=cp.MAX_CAP)
    receiver_member_id: Optional[int] = None
    enabled: bool = True


class AnswerIn(BaseModel):
    answer: Literal["employee", "guest"]


def _regulars(cur, group_id: int) -> int:
    cur.execute("SELECT COUNT(*) AS n FROM members WHERE group_id = ? AND is_active = 1 AND is_regular = 1", (group_id,))
    return int(cur.fetchone()["n"] or 0)


def _employees(cur, group_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        "SELECT cm.*, m.name AS member_name FROM company_members cm JOIN members m ON m.id = cm.member_id WHERE cm.group_id = ? AND cm.answer = 'employee'",
        (group_id,),
    )
    return [dict(r) for r in cur.fetchall()]


def _plan_view(cur, p: Dict[str, Any], leader: bool) -> Dict[str, Any]:
    gid = int(p["group_id"])
    out = {
        "company": p["company"],
        "mode": p["mode"],
        "mode_text": cp.mode_text(p["mode"], p["amount"]),
        "amount": int(p["amount"]),
        "month_cap": int(p["month_cap"]),
        "enabled": bool(p["enabled"]),
        "status": p["status"],
        "trial_until": p["trial_until"],
        "price": cp.PLAN_PRICE,
        "on": company_cover.plan_on(p, today_vn().isoformat()),
    }
    if leader:
        cur.execute("SELECT name FROM members WHERE id = ?", (int(p["receiver_member_id"] or 0),))
        r = cur.fetchone()
        out.update(
            {
                "receiver_member_id": p["receiver_member_id"],
                "receiver_name": r["name"] if r else "",
                "employees": len(_employees(cur, gid)),
                "regulars": _regulars(cur, gid),
                "hr_token": p["hr_token"],
            }
        )
    return out


def _mine(cur, group_id: int, request: Request) -> Dict[str, Any]:
    account_id = login_account_id(request)
    member_id = pay_marks.verified_member(cur, group_id, account_id)
    answer = None
    if member_id:
        cur.execute("SELECT answer FROM company_members WHERE group_id = ? AND member_id = ?", (group_id, member_id))
        r = cur.fetchone()
        answer = r["answer"] if r else None
    name = name_claims.person(cur, account_id)["name"] if account_id else ""
    return {"logged_in": bool(account_id), "member_id": member_id, "answer": answer, "login_name": name}


@router.get("/api/group/company")
def group_company(request: Request, access: Dict[str, Any] = Depends(require_access)):
    if not feature_on(SWITCH):
        return {"enabled": False}
    gid = int(access["group_id"])
    with db_cursor() as cur:
        p = company_cover.plan(cur, gid)
        return {
            "enabled": True,
            "can_edit": bool(access.get("is_leader")),
            "plan": _plan_view(cur, p, bool(access.get("is_leader"))) if p else None,
            "me": _mine(cur, gid, request),
        }


@router.put("/api/group/company")
def save_company(body: CompanyIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    _gate()
    ensure_leader(access, "Chỉ Trưởng nhóm sửa “Công ty hỗ trợ” được.")
    gid = int(access["group_id"])
    if body.mode == "per_session" and body.amount < 1000:
        raise HTTPException(status_code=400, detail="Ghi số tiền công ty trả mỗi buổi cho một nhân viên.")
    with db_cursor() as cur:
        if body.receiver_member_id:
            cur.execute("SELECT 1 FROM members WHERE id = ? AND group_id = ?", (body.receiver_member_id, gid))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Không thấy người nhận tiền công ty trong nhóm.")
        now = now_vn_text()
        p = company_cover.plan(cur, gid)
        vals = (body.company.strip(), body.mode, body.amount if body.mode == "per_session" else 0, body.month_cap, body.receiver_member_id, int(body.enabled))
        if p:
            cur.execute(
                "UPDATE company_plans SET company = ?, mode = ?, amount = ?, month_cap = ?, receiver_member_id = ?, enabled = ?, updated_at = ? WHERE group_id = ?",
                (*vals, now, gid),
            )
        else:
            cur.execute(
                """INSERT INTO company_plans (company, mode, amount, month_cap, receiver_member_id, enabled, group_id, hr_token, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'asked', ?, ?)""",
                (*vals, gid, secrets.token_urlsafe(12), now, now),
            )
            record_monetization_event(cur, "company_plan", "ask", gid)
    return group_company(request, access)


@router.post("/api/group/company/rotate")
def rotate_company_link(request: Request, access: Dict[str, Any] = Depends(require_access)):
    _gate()
    ensure_leader(access, "Chỉ Trưởng nhóm đổi link báo cáo được.")
    gid = int(access["group_id"])
    with db_cursor() as cur:
        cur.execute("UPDATE company_plans SET hr_token = ?, updated_at = ? WHERE group_id = ?", (secrets.token_urlsafe(12), now_vn_text(), gid))
        if cur.rowcount != 1:
            raise HTTPException(status_code=404, detail="Nhóm chưa có “Công ty hỗ trợ”.")
    return group_company(request, access)


@router.post("/api/group/company/me")
def answer_company(body: AnswerIn, request: Request, access: Dict[str, Any] = Depends(require_access)):
    """DN2: only the person themself says "Mình là nhân viên" — their login name then reaches HR."""
    _gate()
    if request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập trước nhé — phòng nhân sự cần biết đúng là bạn.")
    gid = int(access["group_id"])
    with db_cursor() as cur:
        if not company_cover.plan(cur, gid):
            raise HTTPException(status_code=404, detail="Nhóm chưa có “Công ty hỗ trợ”.")
        member_id = pay_marks.verified_member(cur, gid, account_id)
        if not member_id:
            raise HTTPException(status_code=409, detail="Nhận tên của bạn trong nhóm trước (Trưởng nhóm duyệt) rồi trả lời nhé.")
        cur.execute(
            """INSERT INTO company_members (group_id, member_id, account_id, answer, answered_at) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(group_id, member_id) DO UPDATE SET account_id = excluded.account_id, answer = excluded.answer, answered_at = excluded.answered_at""",
            (gid, member_id, int(account_id), body.answer, now_vn_text()),
        )
        record_monetization_event(cur, "company_plan", f"answer_{body.answer}", gid)
    return group_company(request, access)


# ---------- HR report (DN4) ----------

def _month(text: str) -> str:
    try:
        d = date.fromisoformat(f"{text}-01")
    except ValueError:
        return today_vn().strftime("%Y-%m")
    return d.strftime("%Y-%m")


def _report(cur, p: Dict[str, Any], month: str) -> Dict[str, Any]:
    from api.ledger import _load_session_full

    gid = int(p["group_id"])
    cur.execute("SELECT name FROM groups WHERE id = ?", (gid,))
    group_name = (cur.fetchone() or {"name": ""})["name"]
    cur.execute("SELECT id FROM sessions WHERE group_id = ? AND substr(played_at, 1, 7) = ? ORDER BY played_at, id", (gid, month))
    ids = [int(r["id"]) for r in cur.fetchall()]
    emp = {e["member_id"]: e for e in _employees(cur, gid)}
    people: Dict[int, Dict[str, Any]] = {}
    to_totals: Dict[int, int] = {}
    court_total, total, sessions, weekdays = 0, 0, 0, {}
    for sid in ids:
        data = _load_session_full(cur, sid, gid)
        comp = data["session"].get("company")
        if not comp:
            continue
        sessions += 1
        court_total += int((data.get("summary") or {}).get("category_totals", {}).get("court", 0))
        total += int(comp["total"])
        to_totals[int(comp["to"])] = to_totals.get(int(comp["to"]), 0) + int(comp["total"])
        wd = date.fromisoformat(str(data["session"]["played_at"])[:10]).weekday()
        weekdays[wd] = weekdays.get(wd, 0) + 1
        cur.execute("SELECT member_id FROM session_checkins WHERE session_id = ? AND (flag = '' OR flag IS NULL)", (sid,))
        qr = {int(r["member_id"]) for r in cur.fetchall()}
        for mid, part in comp["covers"].items():
            mid = int(mid)
            if mid not in emp:
                continue  # said "khách" later: the name leaves the report
            row = people.setdefault(mid, {"sessions": 0, "qr": 0, "amount": 0, "account_id": emp[mid]["account_id"]})
            row["sessions"] += 1
            row["qr"] += 1 if mid in qr else 0
            row["amount"] += int(part)
    rows = []
    for mid, r in people.items():
        rows.append({"name": name_claims.person(cur, r["account_id"])["name"] or "Nhân viên", "sessions": r["sessions"], "qr": r["qr"], "amount": r["amount"]})
    rows.sort(key=lambda r: (-r["amount"], r["name"]))
    pays = []
    for mid, amount in to_totals.items():
        cur.execute("SELECT name, bank_id, account_no, account_name FROM members WHERE id = ?", (mid,))
        m = cur.fetchone()
        if not m:
            continue
        pays.append(
            {
                "name": m["name"],
                "account_name": m["account_name"],
                "bank_id": m["bank_id"],
                "account_no": m["account_no"],
                "amount": amount,
                "note": f"CLB {p['company']} T{int(month[5:7])}"[:25],
            }
        )
    names = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "CN"]
    usual = [names[d] for d, n in sorted(weekdays.items()) if n >= 2]
    return {
        "company": p["company"],
        "group": group_name,
        "month": month,
        "mode_text": cp.mode_text(p["mode"], p["amount"]),
        "sessions": sessions,
        "usual_days": usual,
        "employees": len(rows),
        "court_total": court_total,
        "total": total,
        "month_cap": int(p["month_cap"]),
        "pay_to": pays,
        "people": rows,
    }


def _by_hr_token(cur, token: str) -> Dict[str, Any]:
    cur.execute("SELECT * FROM company_plans WHERE hr_token = ?", (str(token or "")[:40],))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link báo cáo không còn dùng được — hỏi Trưởng nhóm CLB link mới.")
    return dict(row)


@router.get("/api/public/company/{token}")
def company_report(token: str, request: Request, month: str = ""):
    _gate()
    if not _report_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        p = _by_hr_token(cur, token)
        return _report(cur, p, _month(month))


def _cell(value: Any) -> str:
    text = str(value if value is not None else "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/api/public/company/{token}/report.csv")
def company_report_csv(token: str, request: Request, month: str = ""):
    _gate()
    if not _report_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thử lại sau ít phút nhé.")
    with db_cursor() as cur:
        p = _by_hr_token(cur, token)
        r = _report(cur, p, _month(month))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([_cell(x) for x in [f"Báo cáo CLB {r['group']} · {r['company']} · tháng {r['month']}"]])
    w.writerow(["Nhân viên", "Số buổi", "Có điểm danh QR", "Công ty trả (đ)"])
    for row in r["people"]:
        w.writerow([_cell(row["name"]), row["sessions"], row["qr"], row["amount"]])
    w.writerow(["Tổng", r["sessions"], "", r["total"]])
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="clb-{r["month"]}.csv"', "Cache-Control": "no-store"},
    )


# ---------- site owner (DN5) ----------

@router.get("/api/admin/company-plans")
def admin_company_plans(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute("SELECT c.*, g.name AS group_name FROM company_plans c JOIN groups g ON g.id = c.group_id ORDER BY c.updated_at DESC")
        plans = [dict(r) for r in cur.fetchall()]
        out = []
        for p in plans:
            emp = len(_employees(cur, int(p["group_id"])))
            out.append(
                {
                    "group_id": int(p["group_id"]),
                    "company": p["company"],
                    "group": p["group_name"],
                    "employees": emp,
                    "regulars": _regulars(cur, int(p["group_id"])),
                    "mode_text": cp.mode_text(p["mode"], p["amount"]),
                    "month_cap": int(p["month_cap"]),
                    "status": p["status"],
                    "trial_until": p["trial_until"],
                    "enabled": bool(p["enabled"]),
                }
            )
        using = [x for x in out if x["status"] in ("trial", "active")]
        return {
            "enabled": feature_on(SWITCH),
            "price": cp.PLAN_PRICE,
            "invoice_ready": invoice_ready(),
            "using": len(using),
            "trials": sum(1 for x in using if x["status"] == "trial"),
            "paid": sum(1 for x in using if x["status"] == "active"),
            "employees": sum(x["employees"] for x in using),
            "plans": out,
        }


@router.post("/api/admin/company-plans/{group_id}/{action}")
def admin_company_action(group_id: int, action: Literal["trial", "active", "off"], _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        p = company_cover.plan(cur, group_id)
        if not p:
            raise HTTPException(status_code=404, detail="Nhóm này chưa hỏi gói doanh nghiệp.")
        today = today_vn()
        if action == "trial":
            if not feature_on(SWITCH):
                raise HTTPException(status_code=409, detail="Công tắc “Gói doanh nghiệp” đang tắt — bật ở Cài đặt → Công tắc trước.")
            until = (today + timedelta(days=cp.TRIAL_DAYS - 1)).isoformat()
            cur.execute(
                "UPDATE company_plans SET status = 'trial', trial_until = ?, starts_on = CASE WHEN starts_on = '' THEN ? ELSE starts_on END, updated_at = ? WHERE group_id = ?",
                (until, today.isoformat(), now_vn_text(), group_id),
            )
        elif action == "active":
            if not invoice_ready():
                raise HTTPException(status_code=409, detail="Chưa xuất được hoá đơn cho công ty — cần hộ kinh doanh hoặc công ty trước. Tạm thời chỉ cho dùng thử.")
            cur.execute(
                "UPDATE company_plans SET status = 'active', starts_on = CASE WHEN starts_on = '' THEN ? ELSE starts_on END, updated_at = ? WHERE group_id = ?",
                (today.isoformat(), now_vn_text(), group_id),
            )
        else:
            cur.execute("UPDATE company_plans SET status = 'off', updated_at = ? WHERE group_id = ?", (now_vn_text(), group_id))
        record_monetization_event(cur, "company_plan", f"admin_{action}", group_id)
    return admin_company_plans()
