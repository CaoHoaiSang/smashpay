"""PRO plan per group: owner upgrade requests, the PRO monthly CSV report, and admin activation."""

import csv
import io
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from api.referral_gifts import gift_progress, gift_settings, maybe_grant
from api.deps import (
    _client_ip,
    _pro_request_limiter,
    require_admin,
    require_admin_write,
    require_leader,
    require_owner,
    require_pro_owner,
)
from api.ledger import _load_session_full
from api.fund_report import fund_month_summary
from api.schemas import AdRequestStatusIn, ProActivateIn, ProRequestIn
from database import db_cursor
from monetization import (
    AD_REQUEST_STATUSES,
    VN_TZ,
    ascii_note,
    extend_pro_until,
    group_pro_status,
    load_monetization_config,
    pro_is_active,
    pro_plans,
    pro_settings,
    record_monetization_event,
    today_vn,
)

router = APIRouter()

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
CATEGORY_LABELS = {
    "court": "Tiền sân",
    "shuttle": "Tiền cầu",
    "parking": "Gửi xe",
    "snack": "Đồ ăn",
    "drink": "Nước uống",
    "other": "Khác",
}


def _row_dict(row) -> Dict[str, Any]:
    return {key: row[key] for key in row.keys()}


def _open_request(cur, group_id: int) -> Optional[Dict[str, Any]]:
    """The group's latest unhandled upgrade request (shown again on the owner's card)."""
    cur.execute(
        """
        SELECT * FROM pro_requests
        WHERE group_id = ? AND status IN ('new', 'contacted') AND plan_id NOT LIKE 'tour:%'
          AND created_at >= datetime('now', 'localtime', '-30 days')
        ORDER BY id DESC LIMIT 1
        """,
        (group_id,),
    )
    row = cur.fetchone()
    return _row_dict(row) if row else None


# ---------- Owner side ----------


def _selling(pro: Dict[str, Any]) -> bool:
    return bool(pro.get("enabled")) and bool(pro_plans(pro))


def _trial_info(group, pro: Dict[str, Any]) -> Dict[str, Any]:
    """One free trial per group that never had PRO; 'active' while the trial is what runs."""
    days = int(pro.get("trial_days") or 0) if _selling(pro) else 0
    is_pro = pro_is_active(group["plan"], group["pro_until"])
    trial_until = group["pro_trial_until"] or ""
    return {
        "days": days,
        "available": days > 0 and not trial_until and not group["pro_until"],
        "active": bool(is_pro and trial_until and group["pro_until"] == trial_until),
    }


@router.get("/api/group/pro")
def get_group_pro(access: Dict[str, Any] = Depends(require_owner)):
    pro = pro_settings()
    with db_cursor() as cur:
        if maybe_grant(cur, access["group_id"]):
            cur.execute("SELECT plan, pro_until FROM groups WHERE id = ?", (access["group_id"],))
            fresh = cur.fetchone()
            access = {**access, "plan": fresh["plan"], "pro_until": fresh["pro_until"]}
        pending = _open_request(cur, access["group_id"])
        cur.execute("SELECT plan, pro_until, pro_trial_until FROM groups WHERE id = ?", (access["group_id"],))
        group = cur.fetchone()
        gift = gift_settings()
        cur.execute("SELECT COUNT(*) AS n FROM groups WHERE referred_by = ?", (access["group_id"],))
        invited = int(cur.fetchone()["n"] or 0)
        cur.execute(
            "SELECT COUNT(*) AS n FROM referral_gifts WHERE referrer_group_id = ? AND referrer_until != ''",
            (access["group_id"],),
        )
        thanked = int(cur.fetchone()["n"] or 0)
        referral = {
            "gift_sessions": gift["need"],
            "gift_days": gift["days"],
            "invited": invited,
            "gifts": thanked,
            "mine": gift_progress(cur, access["group_id"]),
        }
    return {
        **group_pro_status(access.get("plan"), access.get("pro_until")),
        "today": today_vn().isoformat(),
        "pending": pending,
        "trial": _trial_info(group, pro),
        "referral_days": int(pro.get("referral_days") or 0) if _selling(pro) else 0,
        "referral": referral,
    }


@router.post("/api/group/pro-trial")
def start_pro_trial(access: Dict[str, Any] = Depends(require_leader)):
    """Owner starts the group's one free PRO trial (today counts as day 1)."""
    pro = pro_settings()
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute("SELECT plan, pro_until, pro_trial_until FROM groups WHERE id = ?", (group_id,))
        group = cur.fetchone()
        trial = _trial_info(group, pro)
        if trial["days"] <= 0:
            raise HTTPException(status_code=403, detail="Hiện chưa mở dùng thử PRO.")
        if not trial["available"]:
            raise HTTPException(status_code=409, detail="Nhóm đã dùng thử hoặc đã từng có PRO, nên không dùng thử lại được.")
        until = extend_pro_until(None, trial["days"])
        cur.execute(
            "UPDATE groups SET plan = 'pro', pro_until = ?, pro_trial_until = ? WHERE id = ?",
            (until, until, group_id),
        )
        record_monetization_event(cur, "pro_trial", str(trial["days"]), group_id=group_id)
    return {"ok": True, "is_pro": True, "pro_until": until, "trial_days": trial["days"], "today": today_vn().isoformat()}


def _reward_referrer(cur, group) -> Optional[Dict[str, Any]]:
    """First paid PRO of a referred group: give the referring group free PRO days, once.
    The referrer is thanked once per invited group: by this or by the mutual gift (Đợt 5.6),
    whichever comes first (both use groups.referral_rewarded)."""
    days = int(pro_settings().get("referral_days") or 0)
    ref_id = group["referred_by"]
    if days <= 0 or not ref_id or int(group["referral_rewarded"] or 0) or int(ref_id) == int(group["id"]):
        return None
    cur.execute("SELECT * FROM groups WHERE id = ?", (ref_id,))
    referrer = cur.fetchone()
    if not referrer:
        return None
    running = referrer["pro_until"] if referrer["plan"] == "pro" else None
    until = extend_pro_until(running, days)
    cur.execute("UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?", (until, referrer["id"]))
    cur.execute("UPDATE groups SET referral_rewarded = 1 WHERE id = ?", (group["id"],))
    record_monetization_event(cur, "pro_referral_reward", str(group["id"]), group_id=referrer["id"])
    return {"group_id": int(referrer["id"]), "name": referrer["name"], "days": days, "pro_until": until}


@router.post("/api/group/pro-requests")
def create_pro_request(
    payload: ProRequestIn,
    request: Request,
    access: Dict[str, Any] = Depends(require_leader),
):
    pro = load_monetization_config().get("pro")
    if not pro:
        raise HTTPException(status_code=403, detail="Hiện chưa mở bán gói PRO.")
    plan = next((p for p in pro["plans"] if p["id"] == payload.plan_id), None)
    if not plan:
        raise HTTPException(status_code=400, detail="Gói PRO này hiện không bán.")
    group_id = access["group_id"]
    contact = payload.contact.strip()[:80]
    with db_cursor() as cur:
        # Pressing "pay" twice for the same plan shows the same request instead of a new one.
        cur.execute(
            """
            SELECT id, contact FROM pro_requests
            WHERE group_id = ? AND plan_id = ? AND price = ? AND status = 'new'
              AND created_at >= datetime('now', 'localtime', '-7 days')
            ORDER BY id DESC LIMIT 1
            """,
            (group_id, plan["id"], plan["price"]),
        )
        existing = cur.fetchone()
        if existing:
            request_id = int(existing["id"])
            if contact and contact != existing["contact"]:
                cur.execute(
                    "UPDATE pro_requests SET contact = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                    (contact, request_id),
                )
        else:
            if not _pro_request_limiter.hit(_client_ip(request)):
                raise HTTPException(
                    status_code=429,
                    detail="Máy này đã tạo nhiều yêu cầu PRO trong 1 giờ. Thử lại sau.",
                )
            note = ascii_note(f"{pro.get('note_prefix') or 'PRO'} {access['invite_code']}", 50)
            cur.execute(
                """
                INSERT INTO pro_requests
                    (group_id, group_name, plan_id, plan_label, price, days, contact, transfer_note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    group_id,
                    str(access["name"] or "")[:80],
                    plan["id"],
                    f"{plan['name']} ({plan['days']} ngày)",
                    int(plan["price"]),
                    int(plan["days"]),
                    contact,
                    note,
                ),
            )
            request_id = int(cur.lastrowid)
            record_monetization_event(cur, "pro_request", plan["id"], group_id=group_id)
        cur.execute("SELECT * FROM pro_requests WHERE id = ?", (request_id,))
        created = _row_dict(cur.fetchone())
    return {"ok": True, "request": created, "plan": plan, "payment": pro.get("payment")}


def _csv_text(value: Any) -> str:
    """Names/titles are user text: stop Excel from running them as formulas."""
    text = str(value if value is not None else "")
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def build_month_report_csv(
    group_name: str, month: str, fulls: List[Dict[str, Any]], fund: Optional[Dict[str, Any]] = None
) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    year, mon = month.split("-")
    w.writerow([f"Báo cáo chi tiêu tháng {mon}/{year}", _csv_text(group_name)])
    w.writerow(["Xuất từ SmashPay lúc", datetime.now(VN_TZ).strftime("%d/%m/%Y %H:%M")])
    w.writerow(["Số tiền tính bằng đồng (đ)"])

    w.writerow([])
    w.writerow(["BUỔI CHƠI"])
    w.writerow(["Ngày", "Tên buổi", "Số người", "Tổng chi", "Trạng thái", "Ghi chú"])
    month_total = 0
    for full in fulls:
        sess = full["session"]
        spent = int(full["summary"]["total_spent"] or 0)
        month_total += spent
        w.writerow(
            [
                sess["played_at"],
                _csv_text(sess["title"]),
                len(full["participants"]),
                spent,
                "Đã trả đủ" if sess.get("status") == "settled" else "Chưa trả xong",
                _csv_text(sess.get("notes") or ""),
            ]
        )
    w.writerow(["Tổng cộng", f"{len(fulls)} buổi", "", month_total, "", ""])

    w.writerow([])
    w.writerow(["KHOẢN CHI"])
    w.writerow(["Ngày", "Buổi", "Loại", "Nội dung", "Người ứng tiền", "Số tiền"])
    for full in fulls:
        sess = full["session"]
        for exp in full["expenses"]:
            w.writerow(
                [
                    sess["played_at"],
                    _csv_text(sess["title"]),
                    CATEGORY_LABELS.get(exp["category"], exp["category"]),
                    _csv_text(exp["title"]),
                    _csv_text(exp.get("payer_name") or ""),
                    int(exp.get("computed_total") or 0),
                ]
            )

    w.writerow([])
    w.writerow(["CHUYỂN KHOẢN"])
    w.writerow(["Ngày", "Buổi", "Người chuyển", "Người nhận", "Số tiền", "Đã trả", "Lúc trả"])
    for full in fulls:
        sess = full["session"]
        try:
            via_fund = {int(i) for i in json.loads(sess.get("fund_marked_ids") or "[]")}
        except (TypeError, ValueError):
            via_fund = set()
        for st in full["settlements"]:
            paid = ("Trừ quỹ nhóm" if int(st["id"]) in via_fund else "Đã trả") if st["is_paid"] else "Chưa"
            w.writerow(
                [
                    sess["played_at"],
                    _csv_text(sess["title"]),
                    _csv_text(st["from_name"]),
                    _csv_text(st["to_name"]),
                    int(st["amount"] or 0),
                    paid,
                    st.get("paid_at") or "",
                ]
            )

    # Per member over the month: what they fronted, their own share, and what is still open.
    people: Dict[int, Dict[str, Any]] = {}

    def person(member_id: int, name: str) -> Dict[str, Any]:
        if member_id not in people:
            people[member_id] = {"name": name, "sessions": 0, "paid": 0, "consumed": 0, "owe": 0, "receive": 0}
        return people[member_id]

    for full in fulls:
        participant_ids = {p["id"] for p in full["participants"]}
        for ms in full["summary"]["member_summaries"]:
            row = person(int(ms["member_id"]), ms["name"])
            row["paid"] += int(ms.get("paid") or 0)
            row["consumed"] += int(ms.get("consumed") or 0)
            if ms["member_id"] in participant_ids:
                row["sessions"] += 1
        for st in full["settlements"]:
            if st["is_paid"]:
                continue
            person(int(st["from_member_id"]), st["from_name"])["owe"] += int(st["amount"] or 0)
            person(int(st["to_member_id"]), st["to_name"])["receive"] += int(st["amount"] or 0)

    w.writerow([])
    w.writerow(["TỔNG KẾT THEO THÀNH VIÊN"])
    w.writerow(["Thành viên", "Số buổi", "Đã ứng trước", "Phần phải chịu", "Còn phải chuyển", "Còn chờ nhận"])
    for row in sorted(people.values(), key=lambda r: (-r["consumed"], r["name"].lower())):
        w.writerow(
            [_csv_text(row["name"]), row["sessions"], row["paid"], row["consumed"], row["owe"], row["receive"]]
        )

    if fund:
        w.writerow([])
        w.writerow(["QUỸ NHÓM"])
        w.writerow(["Tiền quỹ đầu tháng", fund["opening_cash"]])
        w.writerow(["Tiền quỹ cuối tháng", fund["closing_cash"]])
        w.writerow([])
        w.writerow(["NỘP / RÚT QUỸ"])
        w.writerow(["Ngày", "Thành viên", "Loại", "Số tiền", "Ghi chú"])
        for move in fund["moves"]:
            w.writerow(
                [
                    move["date"],
                    _csv_text(move["name"]),
                    "Nộp quỹ" if move["kind"] == "deposit" else "Rút quỹ",
                    move["amount"],
                    _csv_text(move["note"]),
                ]
            )
        w.writerow([])
        w.writerow(["TRỪ QUỸ THEO BUỔI"])
        w.writerow(["Ngày", "Buổi", "Tiền quỹ chi ra", "Trừ vào số dư thành viên"])
        for sess in fund["sessions"]:
            w.writerow([sess["date"], _csv_text(sess["title"]), -sess["cash_change"], sess["charged"]])
        w.writerow([])
        w.writerow(["SỐ DƯ QUỸ THEO THÀNH VIÊN (âm = còn phải nộp)"])
        w.writerow(["Thành viên", "Đầu tháng", "Nộp trong tháng", "Rút trong tháng", "Cộng/trừ theo buổi", "Cuối tháng"])
        for p in fund["members"]:
            w.writerow(
                [_csv_text(p["name"]), p["opening"], p["deposits"], p["withdrawals"], p["sessions"], p["closing"]]
            )
    return out.getvalue()


@router.get("/api/group/report.csv")
def download_month_report(
    month: str = Query(default="", max_length=7),
    access: Dict[str, Any] = Depends(require_pro_owner),
):
    month = month.strip() or today_vn().strftime("%Y-%m")
    if not MONTH_RE.match(month):
        raise HTTPException(status_code=400, detail="Tháng không hợp lệ (định dạng YYYY-MM).")
    group_id = access["group_id"]
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id FROM sessions
            WHERE group_id = ? AND substr(played_at, 1, 7) = ?
            ORDER BY played_at ASC, id ASC
            """,
            (group_id, month),
        )
        session_ids = [int(row["id"]) for row in cur.fetchall()]
        fulls = [_load_session_full(cur, sid, group_id) for sid in session_ids]
        fund = fund_month_summary(cur, group_id, month)
        record_monetization_event(cur, "pro_export", month, group_id=group_id)
    body = build_month_report_csv(access["name"], month, fulls, fund)
    slug = "-".join(ascii_note(access["name"], 40).lower().split())
    slug = "".join(ch for ch in slug if ch.isalnum() or ch == "-")[:40] or "nhom"
    return Response(
        # BOM so Excel opens Vietnamese text as UTF-8.
        content=("﻿" + body).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="smashpay-{slug}-{month}.csv"',
            "Cache-Control": "no-store",
        },
    )


# ---------- Admin side (/#admin-stats → ⭐ PRO) ----------


def _admin_group(row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "invite_code": row["invite_code"],
        "plan": row["plan"],
        "pro_until": row["pro_until"] or "",
        "is_pro": pro_is_active(row["plan"], row["pro_until"]),
        "is_trial": bool(row["pro_trial_until"]) and row["pro_until"] == row["pro_trial_until"],
        "created_at": row["created_at"],
    }


def _request_tour(cur, item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """A "Mở khóa giải lớn" request (plan_id tour:<id>): the tournament it unlocks."""
    plan = str(item.get("plan_id") or "")
    if not plan.startswith("tour:") or not plan[5:].isdigit():
        return None
    cur.execute(
        """
        SELECT id, title, token, starts_on, unlocked,
               (SELECT COUNT(*) FROM open_tour_entries e WHERE e.tour_id = open_tours.id) AS entries
        FROM open_tours WHERE id = ? AND group_id = ?
        """,
        (int(plan[5:]), item.get("group_id")),
    )
    row = cur.fetchone()
    if not row:
        return {"id": int(plan[5:]), "missing": True, "unlocked": False}
    return {**dict(row), "unlocked": bool(row["unlocked"]), "entries": int(row["entries"])}


@router.get("/api/admin/pro")
def admin_pro_overview(_: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT r.*, g.invite_code AS current_invite_code, g.plan AS group_plan, g.pro_until AS group_pro_until
            FROM pro_requests r
            LEFT JOIN groups g ON g.id = r.group_id
            ORDER BY r.id DESC
            LIMIT 100
            """
        )
        requests = []
        for row in cur.fetchall():
            item = _row_dict(row)
            item["group_is_pro"] = pro_is_active(item.pop("group_plan"), item.get("group_pro_until"))
            item["group_pro_until"] = item.get("group_pro_until") or ""
            item["tour"] = _request_tour(cur, item)
            requests.append(item)
        cur.execute("SELECT status, COUNT(*) AS n FROM pro_requests GROUP BY status")
        counts = {status: 0 for status in AD_REQUEST_STATUSES}
        for row in cur.fetchall():
            counts[row["status"]] = int(row["n"] or 0)
        cur.execute(
            """
            SELECT id, name, invite_code, plan, pro_until, pro_trial_until, created_at FROM groups
            WHERE plan = 'pro'
            ORDER BY pro_until DESC, id DESC
            LIMIT 200
            """
        )
        groups = [_admin_group(row) for row in cur.fetchall()]
    return {"today": today_vn().isoformat(), "requests": requests, "counts": counts, "groups": groups}


@router.post("/api/admin/pro/activate")
def admin_activate_pro(payload: ProActivateIn, _: str = Depends(require_admin_write)):
    code = "".join(ch for ch in payload.invite_code.upper() if ch.isalnum())
    with db_cursor() as cur:
        if payload.group_id:
            cur.execute("SELECT * FROM groups WHERE id = ?", (payload.group_id,))
        elif code:
            cur.execute("SELECT * FROM groups WHERE invite_code = ?", (code,))
        else:
            raise HTTPException(status_code=400, detail="Nhập mã mời của nhóm cần kích hoạt.")
        group = cur.fetchone()
        if not group:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhóm với mã này.")
        if payload.request_id:
            cur.execute(
                "SELECT 1 FROM pro_requests WHERE id = ? AND group_id = ?",
                (payload.request_id, group["id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Yêu cầu PRO không khớp với nhóm này.")
        reward = None
        if payload.days == 0:
            cur.execute("UPDATE groups SET plan = 'free', pro_until = NULL WHERE id = ?", (group["id"],))
        else:
            running = group["pro_until"] if group["plan"] == "pro" else None
            cur.execute(
                "UPDATE groups SET plan = 'pro', pro_until = ? WHERE id = ?",
                (extend_pro_until(running, payload.days), group["id"]),
            )
            if payload.request_id:
                cur.execute(
                    "UPDATE pro_requests SET status = 'done', updated_at = datetime('now', 'localtime') WHERE id = ?",
                    (payload.request_id,),
                )
            # Paid PRO (a month or more): thank the group whose ?ref= link brought this one.
            if payload.days >= 30:
                reward = _reward_referrer(cur, group)
        if not payload.request_id:
            # A tap in the admin page leaves no PRO request: keep a line for the group's history.
            record_monetization_event(cur, "pro_admin", "off" if payload.days == 0 else f"+{payload.days}", group_id=group["id"])
        cur.execute("SELECT * FROM groups WHERE id = ?", (group["id"],))
        updated = _admin_group(cur.fetchone())
    return {"ok": True, "group": updated, "today": today_vn().isoformat(), "referral_reward": reward}


@router.patch("/api/admin/pro-requests/{request_id}")
def patch_pro_request(request_id: int, payload: AdRequestStatusIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute(
            "UPDATE pro_requests SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (payload.status, request_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu PRO.")
        cur.execute("SELECT * FROM pro_requests WHERE id = ?", (request_id,))
        return _row_dict(cur.fetchone())
