"""Nhận tên trong nhóm sau khi đăng nhập (15/12/2026) — routes. Rules in `name_claims.py`.

- `GET /api/claims`: the picker (every name, which are taken), this login's own claim, and
  for a host the people waiting with what the phone they used has done under that name.
- `GET /api/claims/names/{id}`: the facts shown before "Đúng, là tôi".
- `POST /api/claims {member_id}`: take a name. It waits for a yes, except on the Trưởng nhóm's
  own phone. A name someone else holds can still be asked for: the Trưởng nhóm picks one.
- `POST /api/claims/{id}/approve | decline`: Trưởng nhóm, or a Phó nhóm for an ordinary member
  asking for a free name. Nobody answers their own request (22/12/2026: a Phó nhóm could make
  themself any person in the group, and with that the account that person is paid on).
- `POST /api/claims/{id}/remove`: Trưởng nhóm only, for the same reason.
- `POST /api/claims/mine/release`: "Không phải tôi".

A member device never learns who holds a name, only that it is taken.
"""

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from api import name_claims as nc
from api.deps import _client_ip, _name_claim_limiter, login_account_id, require_access, require_leader, require_owner
from api.money_log import actor_of, add_log, now_vn_text
from database import db_cursor
from monetization import record_monetization_event

router = APIRouter()

APP_HEADER = "x-smashpay-app"  # a cross-site form cannot send a custom header
MAX_CLAIMS_30_DAYS = 6  # per login per group: enough to fix a slip, not to pester a host
NEW_DEVICE_HOURS = 24


class ClaimIn(BaseModel):
    member_id: int = Field(..., ge=1)


def _login(request: Request) -> int:
    if request.headers.get(APP_HEADER) != "1":
        raise HTTPException(status_code=403, detail="Yêu cầu không đến từ SmashPay.")
    account_id = login_account_id(request)
    if not account_id:
        # 403, not 401: a 401 makes the app forget the group on this phone.
        raise HTTPException(status_code=403, detail="Đăng nhập rồi mới nhận tên được.")
    return int(account_id)


def _optional_login(request: Request) -> Optional[int]:
    return login_account_id(request) if request.headers.get(APP_HEADER) == "1" else None


def _member(cur, group_id: int, member_id: int) -> Dict[str, Any]:
    cur.execute(
        "SELECT id, name, is_regular, is_active, created_at FROM members WHERE id = ? AND group_id = ?",
        (member_id, group_id),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thấy tên này trong nhóm.")
    return dict(row)


def _play_counts(cur, group_id: int) -> Dict[int, Dict[str, Any]]:
    cur.execute(
        """
        SELECT sp.member_id, COUNT(*) AS n, MAX(s.played_at) AS last_played
        FROM session_participants sp
        JOIN sessions s ON s.id = sp.session_id
        WHERE s.group_id = ? AND s.is_template = 0
        GROUP BY sp.member_id
        """,
        (group_id,),
    )
    return {int(r["member_id"]): {"sessions": int(r["n"]), "last_played": str(r["last_played"] or "")[:10]} for r in cur.fetchall()}


def _names(cur, group_id: int, account_id: Optional[int]) -> List[Dict[str, Any]]:
    played = _play_counts(cur, group_id)
    cur.execute(
        """
        SELECT m.id, m.name, m.is_regular, c.account_id AS holder
        FROM members m
        LEFT JOIN name_claims c ON c.member_id = m.id AND c.group_id = m.group_id AND c.status = 'approved'
        WHERE m.group_id = ? AND m.is_active = 1
        ORDER BY m.is_regular DESC, m.name COLLATE NOCASE ASC
        """,
        (group_id,),
    )
    out = []
    for row in cur.fetchall():
        mine = played.get(int(row["id"]), {})
        out.append(
            {
                "id": int(row["id"]),
                "name": row["name"],
                "is_regular": bool(row["is_regular"]),
                "sessions": mine.get("sessions", 0),
                "last_played": mine.get("last_played", ""),
                "taken": row["holder"] is not None and row["holder"] != account_id,
            }
        )
    return out


def _device_use(cur, group_id: int, device: str) -> Dict[int, Dict[str, Any]]:
    """What this phone has done under which name: check-ins, "Mình đã chuyển" from the pay
    link, turn / stock notices, the fund link. Name → first day and number of check-ins."""
    use: Dict[int, Dict[str, Any]] = {}
    if not device:
        return use

    def note(member_id: Any, day: Any, checkin: bool = False) -> None:
        if not member_id:
            return
        slot = use.setdefault(int(member_id), {"since": "", "checkins": 0})
        text = str(day or "")[:10]
        if text and (not slot["since"] or text < slot["since"]):
            slot["since"] = text
        if checkin:
            slot["checkins"] += 1

    cur.execute(
        """
        SELECT c.member_id, c.checked_at FROM session_checkins c
        JOIN sessions s ON s.id = c.session_id
        WHERE s.group_id = ? AND c.device_hash = ?
        """,
        (group_id, device),
    )
    for row in cur.fetchall():
        note(row["member_id"], row["checked_at"], True)
    cur.execute(
        "SELECT from_member_id, created_at FROM settlement_claims WHERE group_id = ? AND device_hash = ?",
        (group_id, device),
    )
    for row in cur.fetchall():
        note(row["from_member_id"], row["created_at"])
    cur.execute("SELECT member_id, created_at FROM push_subscriptions WHERE group_id = ? AND device_hash = ?", (group_id, device))
    for row in cur.fetchall():
        note(row["member_id"], row["created_at"])
    cur.execute("SELECT member_id, device_key, claimed_at FROM fund_viewers WHERE group_id = ?", (group_id,))
    for row in cur.fetchall():
        if nc.device_hash(row["device_key"]) == device:
            note(row["member_id"], row["claimed_at"])
    return use


def _day(text: Any) -> str:
    raw = str(text or "")[:10]
    return f"{raw[8:10]}/{raw[5:7]}" if len(raw) == 10 else ""


def _joined_ago(hours: float) -> str:
    if hours < 1:
        return f"{max(1, int(hours * 60))} phút"
    return f"{int(hours)} giờ"


def _evidence(cur, claim: Dict[str, Any], member: Dict[str, Any], who: Dict[str, str], names: Dict[int, str]) -> Dict[str, Any]:
    """What a host can check before saying yes. Green lines come from what this phone already
    did in the group under the name; none of it can be typed in by the person asking."""
    lines: List[Dict[str, Any]] = []
    use = _device_use(cur, int(claim["group_id"]), claim["device_hash"])
    here = use.get(int(member["id"]))
    if here:
        since = _day(here["since"])
        lines.append({"ok": True, "text": f"Máy này đã dùng tên {member['name']}" + (f" từ {since}" if since else "")})
        if here["checkins"]:
            lines.append({"ok": True, "text": f"Đã điểm danh {here['checkins']} buổi bằng tên này, cùng máy"})
    else:
        lines.append({"ok": False, "text": f"Chưa thấy máy này dùng tên {member['name']}"})
    others = [names[mid] for mid in use if mid != int(member["id"]) and mid in names]
    if others:
        lines.append({"ok": False, "text": "Máy này từng dùng tên khác: " + ", ".join(sorted(others)[:3])})
    label = f"Tên {who['provider']}" if who.get("provider") else "Tên đăng nhập"
    alike = nc.names_alike(who["name"], member["name"])
    lines.append({"ok": alike, "text": f"{label} gần giống tên trong nhóm" if alike else f"{label} khác tên trong nhóm"})
    cur.execute(
        "SELECT (julianday('now', 'localtime') - julianday(?)) * 24.0 AS hours",
        (claim["device_joined_at"] or None,),
    )
    hours = cur.fetchone()["hours"]
    if hours is not None and 0 <= float(hours) < NEW_DEVICE_HOURS:
        lines.append({"ok": False, "text": f"Máy này mới vào nhóm {_joined_ago(float(hours))} trước"})
    doubts = sum(1 for line in lines if not line["ok"])
    return {"lines": lines, "warn": bool(others) or doubts >= 2}


def _cannot_answer(cur, access: Dict[str, Any], account_id: Optional[int], claim: Dict[str, Any], held: bool) -> str:
    """'' when this phone may answer the request, else who has to: 'self' (somebody else, it is
    their own) or 'leader'."""
    asker = int(claim["account_id"])
    if asker in {int(a) for a in (account_id, access.get("account_id")) if a}:
        return "self"
    if access.get("is_leader"):
        return ""
    if held:
        return "leader"
    cur.execute(
        "SELECT 1 FROM access_tokens WHERE group_id = ? AND account_id = ? AND role = 'owner' AND status = 'active' LIMIT 1",
        (int(access["group_id"]), asker),
    )
    return "leader" if cur.fetchone() else ""


CANNOT_ANSWER = {
    "self": "Đây là yêu cầu của chính bạn, phải người khác duyệt mới được.",
    "leader": "Yêu cầu này chỉ Trưởng nhóm trả lời được.",
}


def _host_view(cur, access: Dict[str, Any], account_id: Optional[int]) -> Dict[str, Any]:
    group_id = int(access["group_id"])
    cur.execute(
        """
        SELECT c.*, m.name AS member_name, m.is_regular, m.is_active
        FROM name_claims c JOIN members m ON m.id = c.member_id
        WHERE c.group_id = ? AND c.status IN ('pending', 'approved')
        ORDER BY c.created_at ASC, c.id ASC
        """,
        (group_id,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT id, name FROM members WHERE group_id = ?", (group_id,))
    names = {int(r["id"]): r["name"] for r in cur.fetchall()}
    played = _play_counts(cur, group_id)
    holders = {int(r["member_id"]): r for r in rows if r["status"] == "approved"}
    pending, claimed = [], []
    for row in rows:
        who = nc.person(cur, row["account_id"])
        base = {
            "id": int(row["id"]),
            "member_id": int(row["member_id"]),
            "member_name": row["member_name"],
            "is_regular": bool(row["is_regular"]),
            "sessions": played.get(int(row["member_id"]), {}).get("sessions", 0),
            "person": who,
        }
        if row["status"] == "approved":
            claimed.append({**base, "since": str(row["decided_at"] or "")[:10], "bank_self": bool(row["bank_self"])})
            continue
        member = {"id": row["member_id"], "name": row["member_name"]}
        holder = holders.get(int(row["member_id"]))
        pending.append(
            {
                **base,
                "created_at": row["created_at"],
                "wait_for": _cannot_answer(cur, access, account_id, row, holder is not None),
                **_evidence(cur, row, member, who, names),
                "holder": (
                    {
                        "claim_id": int(holder["id"]),
                        "person": nc.person(cur, holder["account_id"]),
                        "since": str(holder["decided_at"] or "")[:10],
                        "bank_self": bool(holder["bank_self"]),
                    }
                    if holder
                    else None
                ),
            }
        )
    return {"pending": pending, "claimed": claimed}


def _view(cur, access: Dict[str, Any], account_id: Optional[int]) -> Dict[str, Any]:
    group_id = int(access["group_id"])
    mine = None
    if account_id:
        claim = nc.open_for_account(cur, group_id, account_id)
        if claim:
            cur.execute("SELECT name FROM members WHERE id = ?", (claim["member_id"],))
            name_row = cur.fetchone()
            mine = {
                "id": int(claim["id"]),
                "member_id": int(claim["member_id"]),
                "member_name": name_row["name"] if name_row else "",
                "status": claim["status"],
                "created_at": claim["created_at"],
                "decided_at": claim["decided_at"],
                "bank_self": bool(claim["bank_self"]),
            }
    body: Dict[str, Any] = {
        "logged_in": bool(account_id),
        "person": nc.person(cur, account_id) if account_id else None,
        "mine": mine,
        "names": _names(cur, group_id, account_id),
    }
    if access["role"] == "owner":
        body.update(_host_view(cur, access, account_id))
    return body


@router.get("/api/claims")
def get_claims(request: Request, access: Dict[str, Any] = Depends(require_access)):
    account_id = _optional_login(request)
    with db_cursor() as cur:
        return _view(cur, access, account_id)


@router.get("/api/claims/names/{member_id}")
def name_facts(member_id: int, access: Dict[str, Any] = Depends(require_access)):
    """The box a person reads before "Đúng, là tôi". Nothing here that the group's own
    screens do not already show to every phone in the group."""
    group_id = int(access["group_id"])
    with db_cursor() as cur:
        member = _member(cur, group_id, member_id)
        mine = _play_counts(cur, group_id).get(member_id, {})
        cur.execute(
            """
            SELECT m.name, COUNT(*) AS n
            FROM session_participants a
            JOIN session_participants b ON b.session_id = a.session_id AND b.member_id != a.member_id
            JOIN sessions s ON s.id = a.session_id
            JOIN members m ON m.id = b.member_id
            WHERE a.member_id = ? AND s.group_id = ? AND s.is_template = 0 AND m.is_active = 1
            GROUP BY b.member_id
            ORDER BY n DESC, m.name COLLATE NOCASE ASC
            LIMIT 3
            """,
            (member_id, group_id),
        )
        mates = [r["name"] for r in cur.fetchall()]
        return {
            "id": member_id,
            "name": member["name"],
            "is_regular": bool(member["is_regular"]),
            "since": str(member["created_at"] or "")[:7],
            "sessions": mine.get("sessions", 0),
            "last_played": mine.get("last_played", ""),
            "with": mates,
        }


@router.post("/api/claims", status_code=201)
def take_name(
    payload: ClaimIn,
    request: Request,
    access: Dict[str, Any] = Depends(require_access),
    x_device_key: Optional[str] = Header(default=None),
):
    account_id = _login(request)
    if not _name_claim_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Bạn nhận tên nhiều lần quá. Chờ một lúc rồi thử lại nhé.")
    group_id = int(access["group_id"])
    now = now_vn_text()
    with db_cursor() as cur:
        member = _member(cur, group_id, payload.member_id)
        if not member["is_active"]:
            raise HTTPException(status_code=404, detail="Tên này đang ẩn. Nhờ host hiện lại trước nhé.")
        mine = nc.open_for_account(cur, group_id, account_id)
        if mine and mine["status"] == "approved":
            if int(mine["member_id"]) == payload.member_id:
                return _view(cur, access, account_id)
            raise HTTPException(status_code=409, detail='Bạn đang giữ một tên khác trong nhóm. Bấm "Không phải tôi" trước rồi chọn lại nhé.')
        cur.execute(
            "SELECT COUNT(*) AS n FROM name_claims WHERE group_id = ? AND account_id = ? AND created_at >= date(?, '-30 days')",
            (group_id, account_id, now[:10]),
        )
        if int(cur.fetchone()["n"]) >= MAX_CLAIMS_30_DAYS:
            raise HTTPException(status_code=429, detail="Bạn đã đổi tên nhiều lần trong tháng này. Nhờ host xem giúp nhé.")
        holder = nc.approved_for_member(cur, group_id, payload.member_id)
        cur.execute("SELECT created_at FROM access_tokens WHERE token = ?", (access["token"],))
        joined = cur.fetchone()
        # So that taking this phone out of the group also ends the claim (accounts.device_removed).
        cur.execute("UPDATE access_tokens SET account_id = ? WHERE token = ? AND account_id IS NULL", (account_id, access["token"]))
        if mine:
            nc.close_claim(cur, mine, "Người đăng nhập", "Chọn lại tên")
        cur.execute(
            """
            INSERT INTO name_claims (group_id, account_id, member_id, status, device_hash, device_joined_at, created_at)
            VALUES (?, ?, ?, 'pending', ?, ?, ?)
            """,
            (group_id, account_id, payload.member_id, nc.device_hash(x_device_key), joined["created_at"] if joined else None, now),
        )
        claim_id = int(cur.lastrowid)
        # The Trưởng nhóm is the one who would say yes anyway. Never over someone else's claim.
        # A Phó nhóm waits like everybody: the name decides whose bank account gets the money.
        own = bool(access.get("is_leader")) and not holder
        if own:
            _approve(cur, group_id, claim_id, actor_of(access), own=True)
        record_monetization_event(cur, "name_claim", "dispute" if holder else ("host" if own else "ask"), group_id)
        return _view(cur, access, account_id)


def _claim(cur, group_id: int, claim_id: int, status: str) -> Dict[str, Any]:
    cur.execute("SELECT * FROM name_claims WHERE id = ? AND group_id = ? AND status = ?", (claim_id, group_id, status))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Yêu cầu này không còn. Tải lại để xem mới nhất.")
    return dict(row)


def _approve(cur, group_id: int, claim_id: int, actor: str, own: bool = False) -> None:
    claim = _claim(cur, group_id, claim_id, "pending")
    member_id = int(claim["member_id"])
    holder = nc.approved_for_member(cur, group_id, member_id)
    if holder:
        nc.close_claim(cur, holder, actor, "Host chọn người khác cho tên này")
    now = now_vn_text()
    cur.execute(
        "UPDATE name_claims SET status = 'approved', decided_at = ?, decided_by = ?, prev_bank = ? WHERE id = ?",
        (now, actor, json.dumps(nc.bank_snapshot(cur, member_id), ensure_ascii=False), claim_id),
    )
    cur.execute("SELECT name FROM members WHERE id = ?", (member_id,))
    name = cur.fetchone()["name"]
    who = nc.person_text(nc.person(cur, claim["account_id"]))
    line = f"{who} tự nhận là {name} (máy Trưởng nhóm)" if own else f"{who} là {name}: đã được duyệt"
    add_log(cur, group_id, None, nc.LOG_TITLE, now[:10], actor, [line, f"Từ giờ chỉ người này đổi được tài khoản nhận tiền của {name}"])
    # The phone's remembered name follows, so a new phone opens as the same person.
    cur.execute(
        "UPDATE account_links SET member_id = ? WHERE account_id = ? AND group_id = ?",
        (member_id, claim["account_id"], group_id),
    )


def _ensure_may_answer(cur, request: Request, access: Dict[str, Any], claim: Dict[str, Any]) -> None:
    held = nc.approved_for_member(cur, int(access["group_id"]), int(claim["member_id"])) is not None
    why = _cannot_answer(cur, access, login_account_id(request), claim, held)
    if why:
        raise HTTPException(status_code=403, detail=CANNOT_ANSWER[why])


@router.post("/api/claims/{claim_id}/approve")
def approve_claim(claim_id: int, request: Request, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        _ensure_may_answer(cur, request, access, _claim(cur, int(access["group_id"]), claim_id, "pending"))
        _approve(cur, int(access["group_id"]), claim_id, actor_of(access))
        record_monetization_event(cur, "name_claim", "approve")
        return _view(cur, access, _optional_login(request))


@router.post("/api/claims/{claim_id}/decline")
def decline_claim(claim_id: int, request: Request, access: Dict[str, Any] = Depends(require_owner)):
    with db_cursor() as cur:
        claim = _claim(cur, int(access["group_id"]), claim_id, "pending")
        _ensure_may_answer(cur, request, access, claim)
        nc.close_claim(cur, claim, actor_of(access), "Host từ chối", status="declined")
        record_monetization_event(cur, "name_claim", "decline")
        return _view(cur, access, _optional_login(request))


@router.post("/api/claims/{claim_id}/remove")
def remove_claim(claim_id: int, request: Request, access: Dict[str, Any] = Depends(require_leader)):
    """"Gỡ": undoes a yes given to the wrong person. Trưởng nhóm only: a free name's bank
    account can be typed by a host, so taking a name away is as good as taking its money."""
    with db_cursor() as cur:
        claim = _claim(cur, int(access["group_id"]), claim_id, "approved")
        done = nc.close_claim(cur, claim, actor_of(access), "Host gỡ")
        record_monetization_event(cur, "name_claim", "remove")
        return {**_view(cur, access, _optional_login(request)), **done}


@router.post("/api/claims/mine/release")
def release_mine(request: Request, access: Dict[str, Any] = Depends(require_access)):
    """"Không phải tôi": the person gives the name up, waiting or confirmed."""
    account_id = _login(request)
    with db_cursor() as cur:
        claim = nc.open_for_account(cur, int(access["group_id"]), account_id)
        if not claim:
            return _view(cur, access, account_id)
        done = nc.close_claim(cur, claim, "Người đăng nhập", "Tự bỏ tên")
        record_monetization_event(cur, "name_claim", "release")
        return {**_view(cur, access, account_id), **done}
