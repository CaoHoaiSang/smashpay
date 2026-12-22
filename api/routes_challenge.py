"""Thử thách tháng có nhà tài trợ (đợt 2, 19/12/2026, owner approved mockups C1–C5). Pure part: challenge.py.

Players (login needed to take part; reading is open to any phone of a group):
- GET /api/challenge — this month's open challenge, the logged-in person's progress (evenings with
  why each counts or not) and any gift code they received in the last 90 days.
- POST /api/challenge/{id}/join · /leave — cookie + X-SmashPay-App. Joining = consenting to count
  their own QR check-ins of that month for this challenge; the sponsor gets nothing about them.

Site owner (/quan-tri):
- GET /api/admin/challenges, PUT /api/admin/challenges (create / edit one month),
  POST /api/admin/challenges/{id}/codes {codes}, POST /api/admin/challenges/{id}/status {status},
  POST /api/admin/challenges/entries/{id}/{give|decline}.

A challenge can only open with the sponsor's paperwork recorded (contract date, the sales-promotion
notice number, codes, terms). Reaching the goal with every check passed gives a code at once;
otherwise the entry waits for the owner ("Chưa phát được mã lần này, SmashPay sẽ liên hệ").
"""

import json
from datetime import date, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

import challenge as chl
import evidence as ev
from api import evidence_data
from api.deps import login_account_id, require_admin, require_admin_write
from api.money_log import now_vn_text
from database import db_cursor
from monetization import _safe_http_url, feature_on, record_monetization_event, today_vn

SWITCH = "challenge"  # rà 20/12/2026: a prize promotion; off until the owner has a real sponsor
PAPERS = ("contract", "notice", "terms")

router = APIRouter()

APP_HEADER = "x-smashpay-app"
CODE_DAYS = 90  # a code stays visible for challenges of the last ~3 months


class ChallengeIn(BaseModel):
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    title: str = Field("", max_length=80)
    goal: int = Field(chl.DEFAULT_GOAL, ge=1, le=chl.MAX_GOAL)
    sponsor: str = Field("", max_length=60)
    prize: str = Field("", max_length=120)
    use_at: str = Field("", max_length=120)
    valid_until: str = Field("", max_length=10)
    sponsor_url: str = Field("", max_length=300)
    terms_url: str = Field("", max_length=300)
    notice_no: str = Field("", max_length=60)
    contract_on: str = Field("", max_length=10)


class CodesIn(BaseModel):
    codes: str = Field("", max_length=200_000)


class StatusIn(BaseModel):
    status: Literal["draft", "open", "closed"]


def _login(request: Request, write: bool) -> Optional[int]:
    if write and request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if write and not account_id:
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới tham gia được.")
    return int(account_id) if account_id else None


def _month_start(month: str) -> date:
    return date.fromisoformat(f"{month}-01")


def _codes_left(cur, challenge_id: int) -> Dict[str, int]:
    cur.execute(
        "SELECT COUNT(*) AS n, SUM(CASE WHEN entry_id IS NULL THEN 1 ELSE 0 END) AS free FROM challenge_codes WHERE challenge_id = ?",
        (challenge_id,),
    )
    r = cur.fetchone()
    return {"total": int(r["n"] or 0), "left": int(r["free"] or 0)}


def _public(cur, ch) -> Dict[str, Any]:
    codes = _codes_left(cur, int(ch["id"]))
    today = today_vn()
    start = _month_start(ch["month"])
    end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return {
        "id": int(ch["id"]),
        "month": ch["month"],
        "month_no": start.month,
        "title": ch["title"] or f"Đi đủ {int(ch['goal'])} buổi",
        "goal": int(ch["goal"]),
        "sponsor": ch["sponsor"],
        "prize": ch["prize"],
        "use_at": ch["use_at"],
        "valid_until": ch["valid_until"],
        "sponsor_url": ch["sponsor_url"],
        "terms_url": ch["terms_url"],
        "notice_no": ch["notice_no"],
        "status": ch["status"],
        "codes": codes["total"],
        "codes_left": codes["left"],
        "starts": start.isoformat(),
        "ends": end.isoformat(),
        "days_left": max(0, (end - today).days + 1) if start <= today else 0,
        "min_checkins": ev.MIN_CHECKINS,
        "min_prior": chl.MIN_PRIOR_SESSIONS,
        "max_groups": chl.MAX_GROUPS,
    }


def _homes(cur, account_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        "SELECT c.group_id, c.member_id, g.name FROM name_claims c JOIN groups g ON g.id = c.group_id WHERE c.account_id = ? AND c.status = 'approved'",
        (int(account_id),),
    )
    return [{"group_id": int(r["group_id"]), "member_id": int(r["member_id"]), "group": r["name"] or ""} for r in cur.fetchall()]


def _prior(cur, member_ids: List[int], before: date) -> int:
    if not member_ids:
        return 0
    marks = ",".join("?" * len(member_ids))
    # Rà 20/12/2026 (F06): a name added by hand proves nothing — only the player's own QR check-in.
    cur.execute(
        f"""
        SELECT COUNT(DISTINCT s.id) AS n FROM session_checkins ck JOIN sessions s ON s.id = ck.session_id
        WHERE ck.member_id IN ({marks}) AND COALESCE(s.is_template, 0) = 0 AND substr(s.played_at, 1, 10) < ?
          AND COALESCE(ck.flag, '') = ''
        """,
        (*member_ids, before.isoformat()),
    )
    return int(cur.fetchone()["n"] or 0)


def progress(cur, ch, account_id: int) -> Dict[str, Any]:
    homes = _homes(cur, account_id)
    member_ids = [h["member_id"] for h in homes]
    names = {h["group_id"]: h["group"] for h in homes}
    month = ch["month"]
    out = {"count": 0, "goal": int(ch["goal"]), "sessions": [], "prior": _prior(cur, member_ids, _month_start(month)), "devices": [], "names": len(homes)}
    if not member_ids:
        return out
    marks = ",".join("?" * len(member_ids))
    cur.execute(
        f"""
        SELECT DISTINCT s.id, s.group_id, s.played_at FROM session_participants sp JOIN sessions s ON s.id = sp.session_id
        WHERE sp.member_id IN ({marks}) AND COALESCE(s.is_template, 0) = 0 AND substr(s.played_at, 1, 7) = ?
        """,
        (*member_ids, month),
    )
    played = [dict(r) for r in cur.fetchall()]
    mine_rows = evidence_data._valid(cur, evidence_data._by_ids(cur, "c.member_id", member_ids, " AND substr(s.played_at, 1, 7) = ?", (month,)))
    mine = {r["session_id"] for r in mine_rows}
    my_devices = sorted({r["device"] for r in mine_rows})
    devices = evidence_data.session_devices(cur, [int(p["id"]) for p in played])
    rows = [
        {
            "session_id": int(p["id"]),
            "group_id": int(p["group_id"]),
            "day": date.fromisoformat(str(p["played_at"])[:10]),
            "mine": int(p["id"]) in mine,
            "devices": devices.get(int(p["id"]), set()),
        }
        for p in played
    ]
    counted = chl.count(rows)
    out["count"] = counted["count"]
    out["repeated"] = chl.repeated_sets(counted["sessions"])
    out["devices"] = my_devices
    out["sessions"] = [
        {"session_id": s["session_id"], "date": s["day"].isoformat(), "group": names.get(s["group_id"], ""), "devices": s["devices"], "status": s["status"]}
        for s in sorted(counted["sessions"], key=lambda x: (x["day"], x["session_id"]), reverse=True)
    ]
    return out


def _given_devices(cur, challenge_id: int, but: int) -> set:
    cur.execute("SELECT devices FROM challenge_entries WHERE challenge_id = ? AND id != ? AND status = 'given'", (challenge_id, but))
    out = set()
    for r in cur.fetchall():
        try:
            out |= set(json.loads(r["devices"] or "[]"))
        except ValueError:
            pass
    return out


def _account_since(cur, account_id: int) -> str:
    cur.execute("SELECT substr(created_at, 1, 10) AS d FROM accounts WHERE id = ?", (int(account_id),))
    r = cur.fetchone()
    return r["d"] if r and r["d"] else ""


def entry_checks(cur, ch, entry, prog: Dict[str, Any]) -> List[Dict[str, Any]]:
    shared = set(prog.get("devices") or []) & _given_devices(cur, int(ch["id"]), int(entry["id"]))
    since = _account_since(cur, int(entry["account_id"]))
    return chl.checks(
        {
            "count": prog["count"],
            "goal": int(ch["goal"]),
            "prior": prog["prior"],
            "since": f"{since[8:10]}/{since[5:7]}/{since[:4]}" if since else "",
            "repeated": prog.get("repeated", 0),
            "shared_devices": len(shared),
        }
    )


def _give(cur, ch, entry_id: int) -> bool:
    """Hand the next free code to the entry. False when the codes ran out."""
    cur.execute(
        """
        UPDATE challenge_codes SET entry_id = ?, given_at = ?
        WHERE id = (SELECT id FROM challenge_codes WHERE challenge_id = ? AND entry_id IS NULL ORDER BY id LIMIT 1)
        """,
        (entry_id, now_vn_text(), int(ch["id"])),
    )
    if cur.rowcount != 1:
        return False
    cur.execute("UPDATE challenge_entries SET status = 'given', decided_at = ? WHERE id = ?", (now_vn_text(), entry_id))
    return True


def _settle(cur, ch, entry, prog: Dict[str, Any]) -> str:
    """Reaching the goal: a code at once when every check passes, else the owner looks first."""
    if entry["status"] != "joined" or prog["count"] < int(ch["goal"]) or ch["status"] != "open":
        return entry["status"]
    cur.execute(
        "UPDATE challenge_entries SET reached_at = COALESCE(reached_at, ?), devices = ? WHERE id = ?",
        (now_vn_text(), json.dumps(prog.get("devices") or []), int(entry["id"])),
    )
    found = entry_checks(cur, ch, entry, prog)
    if chl.ready(found):
        if _give(cur, ch, int(entry["id"])):
            record_monetization_event(cur, "challenge", "given_auto", None)
            return "given"
        cur.execute("UPDATE challenge_entries SET status = 'no_codes' WHERE id = ?", (int(entry["id"]),))
        return "no_codes"
    cur.execute("UPDATE challenge_entries SET status = 'review' WHERE id = ?", (int(entry["id"]),))
    record_monetization_event(cur, "challenge", "review", None)
    return "review"


def _entry(cur, challenge_id: int, account_id: int):
    cur.execute("SELECT * FROM challenge_entries WHERE challenge_id = ? AND account_id = ?", (challenge_id, account_id))
    return cur.fetchone()


def _my_codes(cur, account_id: int) -> List[Dict[str, Any]]:
    since = (today_vn() - timedelta(days=CODE_DAYS)).strftime("%Y-%m")
    cur.execute(
        """
        SELECT k.code, k.given_at, k.reported_at, c.id AS challenge_id, c.month, c.sponsor, c.prize, c.use_at, c.valid_until, c.sponsor_url
        FROM challenge_codes k JOIN challenge_entries e ON e.id = k.entry_id JOIN challenges c ON c.id = k.challenge_id
        WHERE e.account_id = ? AND c.month >= ? ORDER BY k.given_at DESC
        """,
        (account_id, since),
    )
    return [dict(r) for r in cur.fetchall()]


def _current(cur):
    """The open challenge of this month — only while the switch is on and its papers are still
    filled in (F07: deleting the notice number after opening must not keep it running)."""
    if not feature_on(SWITCH):
        return None
    cur.execute("SELECT * FROM challenges WHERE month = ? AND status = 'open'", (today_vn().strftime("%Y-%m"),))
    ch = cur.fetchone()
    if not ch:
        return None
    checks = {c["key"]: c["ok"] for c in chl.open_checks(dict(ch), 1, today_vn())}
    return ch if all(checks.get(k) for k in PAPERS) else None


@router.get("/api/challenge")
def current_challenge(request: Request):
    account_id = _login(request, write=False)
    with db_cursor() as cur:
        ch = _current(cur)
        out: Dict[str, Any] = {"challenge": _public(cur, ch) if ch else None, "logged_in": bool(account_id), "entry": None, "codes": []}
        if not account_id:
            return out
        out["codes"] = _my_codes(cur, account_id)
        if not ch:
            return out
        entry = _entry(cur, int(ch["id"]), account_id)
        prog = progress(cur, ch, account_id)
        out["eligible"] = {"ok": prog["prior"] >= chl.MIN_PRIOR_SESSIONS and prog["names"] > 0, "prior": prog["prior"], "names": prog["names"]}
        if entry and entry["status"] != "left":
            status = _settle(cur, ch, entry, prog)
            out["entry"] = {"status": status, "joined_at": entry["joined_at"], "count": prog["count"], "goal": prog["goal"], "sessions": prog["sessions"][:20]}
            out["codes"] = _my_codes(cur, account_id)
            out["challenge"]["codes_left"] = _codes_left(cur, int(ch["id"]))["left"]
        return out


@router.post("/api/challenge/{challenge_id}/join")
def join_challenge(challenge_id: int, request: Request):
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        ch = _current(cur)
        if not ch or int(ch["id"]) != challenge_id:
            raise HTTPException(status_code=409, detail="Thử thách này chưa mở hoặc đã kết thúc.")
        if _codes_left(cur, challenge_id)["left"] <= 0:
            raise HTTPException(status_code=409, detail="Đã hết suất quà của tháng này.")
        prog = progress(cur, ch, account_id)
        if not prog["names"]:
            raise HTTPException(status_code=403, detail="Cần nhận tên của bạn trong nhóm trước (Nhóm → Thành viên), để app biết buổi nào là của bạn.")
        if prog["prior"] < chl.MIN_PRIOR_SESSIONS:
            raise HTTPException(
                status_code=403,
                detail=f"Cần đã đi ít nhất {chl.MIN_PRIOR_SESSIONS} buổi trước tháng này (bạn có {prog['prior']}). Tháng sau thử lại nhé.",
            )
        entry = _entry(cur, challenge_id, account_id)
        if entry and entry["status"] not in ("left",):
            return current_challenge(request)
        if entry:
            cur.execute("UPDATE challenge_entries SET status = 'joined', joined_at = ? WHERE id = ?", (now_vn_text(), int(entry["id"])))
        else:
            cur.execute(
                "INSERT INTO challenge_entries (challenge_id, account_id, status, joined_at) VALUES (?, ?, 'joined', ?)",
                (challenge_id, account_id, now_vn_text()),
            )
        record_monetization_event(cur, "challenge", "join", None)
    return current_challenge(request)


@router.post("/api/challenge/{challenge_id}/leave")
def leave_challenge(challenge_id: int, request: Request):
    account_id = _login(request, write=True)
    with db_cursor() as cur:
        entry = _entry(cur, challenge_id, account_id)
        if not entry:
            raise HTTPException(status_code=404, detail="Bạn chưa tham gia thử thách này.")
        if entry["status"] == "given":
            raise HTTPException(status_code=409, detail="Bạn đã nhận mã rồi.")
        cur.execute("UPDATE challenge_entries SET status = 'left', devices = '' WHERE id = ?", (int(entry["id"]),))
        record_monetization_event(cur, "challenge", "leave", None)
    return current_challenge(request)


# ---------- Site owner ----------


def _admin_view(cur, ch) -> Dict[str, Any]:
    cid = int(ch["id"])
    codes = _codes_left(cur, cid)
    cur.execute("SELECT status, COUNT(*) AS n FROM challenge_entries WHERE challenge_id = ? GROUP BY status", (cid,))
    counts = {r["status"]: int(r["n"]) for r in cur.fetchall()}
    review = []
    cur.execute("SELECT * FROM challenge_entries WHERE challenge_id = ? AND status IN ('review', 'no_codes') ORDER BY reached_at", (cid,))
    for e in cur.fetchall():
        prog = progress(cur, ch, int(e["account_id"]))
        review.append(
            {
                "id": int(e["id"]),
                "label": chl.label(int(e["id"])),
                "count": prog["count"],
                "goal": int(ch["goal"]),
                "reached_at": e["reached_at"],
                "status": e["status"],
                "checks": entry_checks(cur, ch, e, prog),
            }
        )
    return {
        **_public(cur, ch),
        "contract_on": ch["contract_on"],
        "created_at": ch["created_at"],
        "joined": sum(n for s, n in counts.items() if s != "left"),
        "given": counts.get("given", 0),
        "waiting": counts.get("review", 0),
        "declined": counts.get("declined", 0),
        "no_codes": counts.get("no_codes", 0),
        "open_checks": chl.open_checks(dict(ch), codes["left"], today_vn()),
        "review": review,
    }


@router.get("/api/admin/challenges")
def admin_challenges(_key: str = Depends(require_admin)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM challenges ORDER BY month DESC LIMIT 12")
        return {"challenges": [_admin_view(cur, ch) for ch in cur.fetchall()]}


@router.put("/api/admin/challenges")
def admin_save_challenge(body: ChallengeIn, _key: str = Depends(require_admin_write)):
    fields = body.model_dump()
    for key in ("sponsor_url", "terms_url"):
        raw = fields[key].strip()
        fields[key] = _safe_http_url(raw) if raw else ""
        if raw and not fields[key]:
            raise HTTPException(status_code=400, detail="Link phải bắt đầu bằng http:// hoặc https://")
    for key in ("valid_until", "contract_on"):
        if fields[key]:
            try:
                date.fromisoformat(fields[key])
            except ValueError:
                raise HTTPException(status_code=400, detail="Ngày phải có dạng YYYY-MM-DD.")
    now = now_vn_text()
    with db_cursor() as cur:
        cur.execute("SELECT id FROM challenges WHERE month = ?", (body.month,))
        row = cur.fetchone()
        cols = ("title", "goal", "sponsor", "prize", "use_at", "valid_until", "sponsor_url", "terms_url", "notice_no", "contract_on")
        if row:
            cur.execute(
                f"UPDATE challenges SET {', '.join(f'{c} = ?' for c in cols)}, updated_at = ? WHERE id = ?",
                (*[fields[c] for c in cols], now, int(row["id"])),
            )
            cid = int(row["id"])
        else:
            cur.execute(
                f"INSERT INTO challenges (month, {', '.join(cols)}, created_at, updated_at) VALUES (?, {', '.join('?' for _ in cols)}, ?, ?)",
                (body.month, *[fields[c] for c in cols], now, now),
            )
            cid = int(cur.lastrowid)
        cur.execute("SELECT * FROM challenges WHERE id = ?", (cid,))
        return _admin_view(cur, cur.fetchone())


@router.post("/api/admin/challenges/{challenge_id}/codes")
def admin_add_codes(challenge_id: int, body: CodesIn, _key: str = Depends(require_admin_write)):
    codes = chl.clean_codes(body.codes)
    if not codes:
        raise HTTPException(status_code=400, detail="Không đọc được mã nào (mỗi dòng một mã, 4–40 chữ / số).")
    with db_cursor() as cur:
        cur.execute("SELECT * FROM challenges WHERE id = ?", (challenge_id,))
        ch = cur.fetchone()
        if not ch:
            raise HTTPException(status_code=404, detail="Không thấy thử thách.")
        before = _codes_left(cur, challenge_id)["total"]
        cur.executemany("INSERT OR IGNORE INTO challenge_codes (challenge_id, code) VALUES (?, ?)", [(challenge_id, c) for c in codes])
        added = _codes_left(cur, challenge_id)["total"] - before
        view = _admin_view(cur, ch)
    return {**view, "added": added}


@router.post("/api/admin/challenges/{challenge_id}/status")
def admin_challenge_status(challenge_id: int, body: StatusIn, _key: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM challenges WHERE id = ?", (challenge_id,))
        ch = cur.fetchone()
        if not ch:
            raise HTTPException(status_code=404, detail="Không thấy thử thách.")
        if body.status == "open":
            if not feature_on(SWITCH):
                raise HTTPException(status_code=409, detail="Công tắc “Thử thách tháng” đang tắt — bật ở Cài đặt → Công tắc trước.")
            missing = [c["text"] for c in chl.open_checks(dict(ch), _codes_left(cur, challenge_id)["left"], today_vn()) if not c["ok"]]
            if missing:
                raise HTTPException(status_code=409, detail="Chưa mở được: " + "; ".join(missing))
        cur.execute("UPDATE challenges SET status = ?, updated_at = ? WHERE id = ?", (body.status, now_vn_text(), challenge_id))
        cur.execute("SELECT * FROM challenges WHERE id = ?", (challenge_id,))
        return _admin_view(cur, cur.fetchone())


@router.post("/api/admin/challenges/entries/{entry_id}/{action}")
def admin_challenge_entry(entry_id: int, action: Literal["give", "decline"], _key: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM challenge_entries WHERE id = ?", (entry_id,))
        entry = cur.fetchone()
        if not entry or entry["status"] not in ("review", "no_codes"):
            raise HTTPException(status_code=404, detail="Không thấy người chờ duyệt này.")
        cur.execute("SELECT * FROM challenges WHERE id = ?", (int(entry["challenge_id"]),))
        ch = cur.fetchone()
        if action == "give":
            if not _give(cur, ch, entry_id):
                raise HTTPException(status_code=409, detail="Hết mã quà rồi — dán thêm mã trước.")
        else:
            cur.execute("UPDATE challenge_entries SET status = 'declined', decided_at = ? WHERE id = ?", (now_vn_text(), entry_id))
        record_monetization_event(cur, "challenge", f"admin_{action}", None)
        return _admin_view(cur, ch)
