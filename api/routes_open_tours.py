"""Giải mở có lệ phí: open tournaments any player can register for at /?giai=<token>.

The organising group creates the tournament with its events (Đôi nam, Đơn nữ...), the fee
of each and who receives it (a member with a bank account: the money goes straight there,
the app never holds it). Players register from the public link; the organiser ticks who
paid (or SePay does, through a payment code "lp"), seeds the strong pairs and draws each
event into a knockout bracket (or groups first, then a knockout), then enters the scores.
With a number of courts the app also plans when and where each match is played. The
public page shows the lists, then the groups, brackets, court schedule and the winners,
and the organiser's sponsors (always labelled "Tài trợ").

On the day, a second link /?trongtai=<ref_token> (never shown to players) lets the
referee of each court call the next match to their court and enter its score; players
see "Sân 2 · đang đánh" on the public page. A referee may fix a score they entered
for REF_EDIT_SECONDS, after that only the organiser can.

A tournament takes pro.tour_free_entries registrations for free; past that the organiser
asks to unlock it (a pro_requests row with plan_id "tour:<id>"), pays the site owner by
VietQR and the owner unlocks it from /#admin-stats.
"""

import csv
import hashlib
import io
import json
import re
import secrets
import string
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Set

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Header, Query, Request
from fastapi.responses import Response

from api import consents
from api.deps import (
    _client_ip,
    _open_tour_entry_limiter,
    _open_tour_ref_limiter,
    _pro_request_limiter,
    ensure_host,
    ensure_leader,
    login_account_id,
    require_access,
    require_admin_write,
)
import api.pay_marks as pay_marks
from api.money_log import actor_of, add_log
from api.paycodes import entry_fee_codes
from api.routes_tournaments import _match_view
from api.schemas import (
    OpenTourCallIn,
    OpenTourDrawIn,
    OpenTourEntryEdit,
    OpenTourEntryIn,
    OpenTourIn,
    OpenTourRefLinkIn,
    OpenTourRefScoreIn,
    OpenTourUncallIn,
    OpenTourUnlockIn,
    OpenTourUpdate,
    SignupCancelIn,
    SignupPaidIn,
    TournamentScoreIn,
)
from database import db_cursor
from monetization import VN_TZ, _safe_http_url, ascii_note, feature_on, load_monetization_config, pro_settings, record_monetization_event, today_vn
from open_tour import (
    GROUPS_FORMAT,
    MAX_ENTRIES,
    all_matches,
    cap_state,
    entry_key,
    entry_name,
    group_letter,
    group_lock,
    group_tables,
    make_bracket,
    make_group_bracket,
    name_key,
    plan_schedule,
    qualifier_label,
    slot_time,
    split_entries,
    sync_bracket,
)
from rating import summarize_sets
from tournament import (
    KNOCKOUT,
    blocking_matches,
    is_scored,
    knockout_champion,
    knockout_placements,
    knockout_sources,
)

router = APIRouter()

TOKEN_ALPHABET = string.ascii_uppercase + string.digits
TOKEN_RE = re.compile(r"^[A-Z0-9]{6,16}$")
MAX_ACTIVE = 5  # tournaments not finished yet, per group
LIST_LIMIT = 20
STATUSES = ("open", "closed", "finished")
SPONSORS_FREE = 1  # a locked (free) tournament shows one sponsor
SPONSORS_MAX = 6  # unlocked, or when the site owner does not sell unlocks
REF_EDIT_SECONDS = 600  # a referee may fix a score they entered for 10 minutes
REF_MAX_COURTS = 20  # courts a referee may call to when the organiser gave none


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _clean(text: Any, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def _new_token(cur) -> str:
    for _ in range(20):
        token = "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(10))
        cur.execute("SELECT 1 FROM open_tours WHERE token = ? OR ref_token = ?", (token, token))
        if not cur.fetchone():
            return token
    raise HTTPException(status_code=500, detail="Không tạo được link giải. Thử lại.")


def _receiver(cur, group_id: int, member_id: Any) -> Optional[Dict[str, Any]]:
    if not member_id:
        return None
    cur.execute(
        "SELECT id, name, bank_id, account_no, account_name FROM members WHERE id = ? AND group_id = ?",
        (member_id, group_id),
    )
    row = cur.fetchone()
    if not row or not str(row["account_no"] or "").strip():
        return None
    return {
        "member_id": int(row["id"]),
        "name": row["name"],
        "bank_id": row["bank_id"] or "",
        "account_no": row["account_no"],
        "account_name": row["account_name"] or "",
    }


def _events(cur, tour_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM open_tour_events WHERE tour_id = ? ORDER BY position, id", (tour_id,))
    return [dict(r) for r in cur.fetchall()]


def _entries(cur, tour_id: int) -> List[Dict[str, Any]]:
    cur.execute("SELECT * FROM open_tour_entries WHERE tour_id = ? ORDER BY created_at, id", (tour_id,))
    return [dict(r) for r in cur.fetchall()]


def _cap(cur, tour) -> Dict[str, Any]:
    pro = pro_settings()
    cur.execute("SELECT COUNT(*) AS n FROM open_tour_entries WHERE tour_id = ?", (tour["id"],))
    count = int(cur.fetchone()["n"])
    # Unlocking is one of the paid things "Bật bán" (pro.enabled) switches: off = no limit at all.
    price = int(pro.get("tour_price") or 0) if pro.get("enabled") else 0
    state = cap_state(count, int(pro.get("tour_free_entries") or 0), price, bool(tour["unlocked"]))
    return {**state, "count": count, "price": price, "free_entries": int(pro.get("tour_free_entries") or 0)}


def _reg_open(tour) -> bool:
    today = today_vn().isoformat()
    if tour["status"] != "open" or today > tour["starts_on"]:
        return False
    return not tour["reg_deadline"] or today <= tour["reg_deadline"]


def _bracket(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(event.get("bracket") or "")
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("matches") else None


def _with_slot(view: Dict[str, Any], slot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if slot:
        view.update(court=slot["court"], time=slot["time"], order=slot["order"], turn=slot["turn"])
    return view


def _ready(m: Dict[str, Any]) -> bool:
    return m.get("a") is not None and m.get("b") is not None


def _live_call(m: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The court a match was called to, while it still stands (both teams known, no score)."""
    call = m.get("call")
    return call if isinstance(call, dict) and _ready(m) and not is_scored(m) else None


def _tidy_calls(data: Dict[str, Any]) -> None:
    for m in all_matches(data):
        if m.get("call") and not _live_call(m):
            m.pop("call", None)


def _live_fields(view: Dict[str, Any], m: Dict[str, Any], private: bool) -> Dict[str, Any]:
    call = _live_call(m)
    if call:
        view["called_court"] = int(call["court"])
        view["called_at"] = str(call.get("at") or "")[11:16]
        if private:
            view["called_by"] = call.get("by") or ""
    rec = m.get("rec")
    if private and is_scored(m) and isinstance(rec, dict):
        view["scored_by"] = rec.get("by") or ("Ban tổ chức" if rec.get("via") == "btc" else "")
    return view


def _dev_tag(device_key: str) -> str:
    """Remembers which phone entered a score without storing the phone's key."""
    return hashlib.sha256(str(device_key or "").encode("utf-8")).hexdigest()[:16]


def _bracket_view(
    data: Dict[str, Any], names: Dict[int, str], slots: Optional[Dict[int, Dict[str, Any]]] = None, private: bool = False
) -> Dict[str, Any]:
    slots = slots or {}
    matches = data["matches"]
    rounds = max((int(m["round"]) for m in matches), default=1)
    sources = knockout_sources(matches)
    winner = knockout_champion(matches)
    ko_views = []
    for m in matches:
        view = _match_view(m, names, rounds, KNOCKOUT, sources)
        for side in ("a", "b"):
            code = m.get(f"{side}_src")
            if code:
                view[f"{side}_src"] = code
                if view[side] is None:
                    view[f"{side}_hint"] = qualifier_label(code)
        ko_views.append(_live_fields(_with_slot(view, slots.get(int(m["no"]))), m, private))
    everything = all_matches(data)
    out = {
        "format": data.get("format") or KNOCKOUT,
        "rounds": rounds,
        "teams": len(data.get("teams", [])),
        "matches": ko_views,
        "placements": [{**p, "name": names.get(p["team_id"], "")} for p in knockout_placements(data.get("teams", []), matches)],
        "champion": {"team_id": winner, "name": names.get(winner, "")} if winner else None,
        "progress": {"done": sum(1 for m in everything if is_scored(m)), "total": len(everything)},
    }
    if data.get("format") == GROUPS_FORMAT:
        advance = int(data.get("advance") or 1)
        out["advance"] = advance
        out["groups"] = []
        for table in group_tables(data):
            out["groups"].append(
                {
                    "name": table["name"],
                    "done": table["done"],
                    "locked_by": group_lock(data, table["index"]),
                    "rows": [
                        {
                            **row,
                            "name": names.get(int(row["team_id"]), ""),
                            "qualified": table["done"] and row["rank"] <= advance,
                        }
                        for row in table["rows"]
                    ],
                    "matches": [
                        _live_fields(
                            _with_slot(
                                {
                                "no": int(m["no"]),
                                "round": int(m["round"]),
                                "stage": "group",
                                "group": table["name"],
                                "round_name": f"Bảng {table['name']} · Lượt {int(m['round'])}",
                                "a": int(m["a"]),
                                "b": int(m["b"]),
                                "a_name": names.get(int(m["a"]), ""),
                                "b_name": names.get(int(m["b"]), ""),
                                "score_a": m.get("score_a"),
                                "score_b": m.get("score_b"),
                                },
                                slots.get(int(m["no"])),
                            ),
                            m,
                            private,
                        )
                        for m in table["matches"]
                    ],
                }
            )
    return out


def _schedule(tour, drawn: List[Dict[str, Any]], entries: List[Dict[str, Any]]) -> Dict[int, Dict[int, Dict[str, Any]]]:
    """{event id: {match no: {court, time, order}}} for every drawn match, when the
    organiser gave a number of courts. The plan does not move as results come in: a side
    still to be decided counts every player who could arrive there."""
    courts = int(tour["courts"] or 0)
    if courts <= 0 or not drawn:
        return {}
    people: Dict[int, Set[str]] = {}
    for e in entries:
        people[int(e["id"])] = {k for k in (name_key(e["player1"]), name_key(e["player2"] or "")) if k}
    jobs = []
    for pos, (ev, data) in enumerate(drawn):
        ev_id = int(ev["id"])
        offset = 0
        group_people: Dict[str, Set[str]] = {}
        group_keys: Dict[str, List[Any]] = {}
        for m in data.get("group_matches") or []:
            letter = group_letter(int(m["group"]))
            who = people.get(int(m["a"]), set()) | people.get(int(m["b"]), set())
            group_people.setdefault(letter, set()).update(who)
            group_keys.setdefault(letter, []).append((ev_id, int(m["no"])))
            jobs.append(
                {"key": (ev_id, int(m["no"])), "deps": [], "people": frozenset(who), "prio": (int(m["round"]), pos, int(m["group"]), int(m["no"])), "lane": None}
            )
            offset = max(offset, int(m["round"]))
        sources = knockout_sources(data["matches"])
        possible: Dict[int, Set[str]] = {}
        for m in sorted(data["matches"], key=lambda x: (int(x["round"]), int(x["no"]))):
            no = int(m["no"])
            deps: List[Any] = []
            who: Set[str] = set()
            for side in ("a", "b"):
                code = m.get(f"{side}_src")
                feeder = sources.get((no, side))
                if code:
                    who |= group_people.get(code[0], set())
                    deps += group_keys.get(code[0], [])
                elif feeder:
                    who |= possible.get(feeder[0], set())
                    deps.append((ev_id, feeder[0]))
                elif m.get(side) is not None:
                    who |= people.get(int(m[side]), set())
            possible[no] = who
            lane = (ev_id, int(m["round"])) if m["stage"] == "ko" else None
            jobs.append({"key": (ev_id, no), "deps": deps, "people": frozenset(who), "prio": (offset + int(m["round"]), pos, 0, no), "lane": lane})
    placed = plan_schedule(jobs, courts)
    order = sorted(placed.items(), key=lambda kv: kv[1])
    out: Dict[int, Dict[int, Dict[str, Any]]] = {}
    for index, ((ev_id, no), (slot, court)) in enumerate(order, start=1):
        out.setdefault(ev_id, {})[no] = {
            "court": court + 1,
            "turn": slot,  # time slot from 0 ("slot" is the bracket position)
            "time": slot_time(tour["start_time"], slot, int(tour["match_minutes"] or 20)),
            "order": index,
        }
    return out


def _sponsors(tour) -> List[Dict[str, str]]:
    try:
        data = json.loads(tour["sponsors"] or "[]")
    except (ValueError, TypeError, IndexError, KeyError):
        return []
    return [
        {"name": str(x.get("name") or ""), "url": _safe_http_url(x.get("url")), "note": str(x.get("note") or "")}
        for x in data
        if isinstance(x, dict) and x.get("name")
    ]


def _view(cur, tour, private: bool) -> Dict[str, Any]:
    tour = dict(tour)
    group_id = int(tour["group_id"])
    receiver = _receiver(cur, group_id, tour["receiver_member_id"])
    events = _events(cur, tour["id"])
    entries = _entries(cur, tour["id"])
    names = {int(e["id"]): entry_name(e) for e in entries}
    finished = tour["status"] == "finished"
    unpaid_in: List[int] = []
    event_views = []
    for ev in events:
        mine = [e for e in entries if int(e["event_id"]) == int(ev["id"])]
        going, waiting = split_entries(mine, int(ev["max_entries"] or 0))
        if int(ev["fee"] or 0) and not finished:
            unpaid_in += [int(e["id"]) for e in going if not int(e["paid_amount"] or 0)]
        event_views.append((ev, going, waiting))
    codes = entry_fee_codes(cur, group_id, receiver["member_id"] if receiver else None, unpaid_in) if unpaid_in else {}

    def entry_view(e: Dict[str, Any], waiting: bool) -> Dict[str, Any]:
        view = {
            "id": int(e["id"]),
            "name": names[int(e["id"])],
            "player1": e["player1"],
            "player2": e["player2"],
            "club": e["club"],
            "fee": int(e["fee"] or 0),
            "paid": int(e["paid_amount"] or 0) > 0,
            "waiting": waiting,
        }
        if int(e["id"]) in codes:
            view["pay_code"] = codes[int(e["id"])]
        if private:
            view.update(
                contact=e["contact"],
                seed=int(e["seed"]) if e["seed"] else None,
                paid_amount=int(e["paid_amount"] or 0),
                paid_at=e["paid_at"],
                created_at=e["created_at"],
            )
        return view

    drawn = [(ev, data) for ev, data in ((ev, _bracket(ev)) for ev, _g, _w in event_views) if data]
    plan = _schedule(tour, drawn, entries)
    out_events = []
    for ev, going, waiting in event_views:
        data = _bracket(ev)
        out_events.append(
            {
                "id": int(ev["id"]),
                "name": ev["name"],
                "kind": ev["kind"],
                "fee": int(ev["fee"] or 0),
                "max_entries": int(ev["max_entries"] or 0),
                "entries": [entry_view(e, False) for e in going] + [entry_view(e, True) for e in waiting],
                "count": len(going),
                "waiting": len(waiting),
                "paid": sum(1 for e in going if int(e["paid_amount"] or 0) > 0),
                "drawn": bool(data),
                "bracket": _bracket_view(data, names, plan.get(int(ev["id"])), private) if data else None,
            }
        )
    cur.execute("SELECT name FROM groups WHERE id = ?", (group_id,))
    group = cur.fetchone()
    cap = _cap(cur, tour)
    view = {
        "token": tour["token"],
        "title": tour["title"],
        "starts_on": tour["starts_on"],
        "start_time": tour["start_time"],
        "venue": tour["venue"],
        "reg_deadline": tour["reg_deadline"],
        "note": tour["note"],
        "points": int(tour["points"]),
        "third_place": bool(tour["third_place"]),
        "status": tour["status"],
        "reg_open": _reg_open(tour) and not cap["blocked"],
        "full": cap["blocked"],
        "group_name": group["name"] if group else "",
        "receiver": receiver,
        "events": out_events,
        "total_entries": len(entries),
        "courts": int(tour["courts"] or 0),
        "match_minutes": int(tour["match_minutes"] or 20),
        "schedule": _schedule_rows(out_events),
        "sponsors": _sponsors(tour) if private else _sponsors(tour)[: _sponsor_limit(tour, cap)],
    }
    if private:
        view.update(
            id=int(tour["id"]),
            receiver_member_id=tour["receiver_member_id"],
            unlocked=bool(tour["unlocked"]),
            cap=cap,
            unlock=_unlock_info(cur, tour) if cap["selling"] else None,
            sponsor_limit=_sponsor_limit(tour, cap),
            created_at=tour["created_at"],
            ref_token=tour.get("ref_token") or "",
            ref_edit_seconds=REF_EDIT_SECONDS,
        )
    return view


def _schedule_rows(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Every planned match in playing order, for the "Lịch thi đấu" tab."""
    rows = []
    for ev in events:
        b = ev.get("bracket")
        if not b:
            continue
        for m in [x for g in b.get("groups") or [] for x in g["matches"]] + b["matches"]:
            if "order" not in m:
                continue
            rows.append(
                {
                    key: m.get(key)
                    for key in ("no", "order", "turn", "court", "time", "round_name", "a", "b", "a_name", "b_name", "a_hint", "b_hint", "score_a", "score_b")
                }
                | {key: m[key] for key in ("called_court", "called_at", "called_by", "scored_by") if key in m}
                | {"event_id": ev["id"], "event_name": ev["name"]}
            )
    return sorted(rows, key=lambda r: r["order"])


def _unlock_info(cur, tour) -> Dict[str, Any]:
    cur.execute(
        """
        SELECT * FROM pro_requests WHERE plan_id = ? AND group_id = ? AND status IN ('new', 'contacted')
        ORDER BY id DESC LIMIT 1
        """,
        (f"tour:{int(tour['id'])}", tour["group_id"]),
    )
    row = cur.fetchone()
    pro = load_monetization_config().get("pro") or {}
    return {
        "request": {key: row[key] for key in ("id", "price", "transfer_note", "status", "created_at")} if row else None,
        "payment": pro.get("payment") or _tip_payment(),
        "note": _unlock_note(tour),
    }


def _tip_payment() -> Optional[Dict[str, Any]]:
    tip = load_monetization_config().get("tip") or {}
    if tip.get("bank_id") and tip.get("account_no"):
        return {key: tip.get(key, "") for key in ("bank_id", "account_no", "account_name")}
    return None


def _unlock_note(tour) -> str:
    return ascii_note(f"GIAI {tour['token']}", 50)


def _tour(cur, tour_id: int, group_id: int):
    cur.execute("SELECT * FROM open_tours WHERE id = ? AND group_id = ?", (tour_id, group_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy giải này.")
    return row


def _event(cur, tour, event_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM open_tour_events WHERE id = ? AND tour_id = ?", (event_id, tour["id"]))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy nội dung thi đấu này.")
    return dict(row)


def _entry(cur, tour, entry_id: int) -> Dict[str, Any]:
    cur.execute("SELECT * FROM open_tour_entries WHERE id = ? AND tour_id = ?", (entry_id, tour["id"]))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy đăng ký này.")
    return dict(row)


def _touch(cur, tour) -> None:
    cur.execute("UPDATE open_tours SET updated_at = datetime('now', 'localtime') WHERE id = ?", (tour["id"],))


def _check_events(payload: OpenTourIn) -> None:
    seen = set()
    for ev in payload.events:
        key = " ".join(ev.name.lower().split())
        if not key:
            raise HTTPException(status_code=400, detail="Đặt tên cho mỗi nội dung (VD Đôi nam).")
        if key in seen:
            raise HTTPException(status_code=400, detail=f"Nội dung “{ev.name.strip()}” bị trùng tên.")
        seen.add(key)


FEE_HOST_ONLY = "Chỉ Trưởng nhóm đặt hoặc đổi người nhận lệ phí của giải."
FEES_PAUSED = (
    "Giải thu lệ phí qua app đang tạm dừng: SmashPay đang hỏi luật sư về luật thương mại điện tử. "
    "Giải không lệ phí vẫn tạo được — lệ phí (nếu có) ban tổ chức tự thu ngoài app."
)


def _ensure_fees_allowed(payload: OpenTourIn, current: Optional[Dict[int, Dict[str, Any]]] = None) -> None:
    """D17: while features.open_tour_fees is off, no new fee: a new tour or a new event with a
    fee, or a higher fee on an event. A tour that already took fees keeps its fee (people paid)."""
    if feature_on("open_tour_fees"):
        return
    for ev in payload.events:
        before = int((current or {}).get(int(ev.id), {}).get("fee") or 0) if ev.id else 0
        if int(ev.fee or 0) > before:
            raise HTTPException(status_code=403, detail=FEES_PAUSED)


def _paid_fees(cur, tour_id: int) -> int:
    cur.execute("SELECT COUNT(*) AS n FROM open_tour_entries WHERE tour_id = ? AND paid_amount > 0", (tour_id,))
    return int(cur.fetchone()["n"])


def _check_receiver(cur, group_id: int, payload: OpenTourIn) -> Optional[int]:
    if not any(ev.fee > 0 for ev in payload.events):
        return payload.receiver_member_id if _receiver(cur, group_id, payload.receiver_member_id) else None
    if not payload.receiver_member_id:
        raise HTTPException(status_code=400, detail="Chọn người nhận lệ phí (thành viên có số tài khoản).")
    if not _receiver(cur, group_id, payload.receiver_member_id):
        raise HTTPException(
            status_code=400,
            detail="Người nhận lệ phí phải là thành viên nhóm và đã có số tài khoản (thêm STK ở tab Thành viên).",
        )
    return int(payload.receiver_member_id)


def _sponsor_limit(tour, cap: Dict[str, Any]) -> int:
    return SPONSORS_MAX if (tour and tour["unlocked"]) or not cap["selling"] else SPONSORS_FREE


def _clean_sponsors(payload: OpenTourIn, limit: int) -> str:
    out = []
    for sp in payload.sponsors:
        name = _clean(sp.name, 60)
        if not name:
            continue
        url = str(sp.url or "").strip()
        if url and not _safe_http_url(url):
            raise HTTPException(status_code=400, detail=f"Link của nhà tài trợ {name} phải bắt đầu bằng https://")
        out.append({"name": name, "url": _safe_http_url(url), "note": _clean(sp.note, 80)})
    if len(out) > limit:
        raise HTTPException(
            status_code=402,
            detail=f"Giải chưa mở khóa hiện {SPONSORS_FREE} nhà tài trợ — mở khóa giải lớn để hiện tới {SPONSORS_MAX}.",
        )
    return json.dumps(out, ensure_ascii=False)


def _add_entry(cur, tour, payload: OpenTourEntryIn, device_key: str, public: bool) -> Dict[str, Any]:
    event = _event(cur, tour, payload.event_id)
    if _bracket(event):
        raise HTTPException(status_code=409, detail=f"Nội dung {event['name']} đã bốc thăm, không nhận thêm đăng ký.")
    p1 = _clean(payload.player1, 40)
    p2 = _clean(payload.player2, 40) if event["kind"] == "doubles" else ""
    if not p1:
        raise HTTPException(status_code=400, detail="Nhập tên vận động viên.")
    if event["kind"] == "doubles" and not p2:
        raise HTTPException(status_code=400, detail=f"{event['name']} là đánh đôi — nhập tên cả 2 vận động viên.")
    key = entry_key(event["kind"], p1, p2)
    cur.execute("SELECT id FROM open_tour_entries WHERE event_id = ? AND entry_key = ?", (event["id"], key))
    existing = cur.fetchone()
    if existing:
        return {"entry_id": int(existing["id"]), "duplicate": True}
    cap = _cap(cur, tour)
    if cap["blocked"]:
        if public:
            raise HTTPException(
                status_code=409,
                detail=f"Giải đã nhận đủ {cap['limit']} đăng ký của bản miễn phí — nhắn ban tổ chức mở thêm chỗ nhé.",
            )
        raise HTTPException(
            status_code=402,
            detail=f"Đã đủ {cap['limit']} đăng ký miễn phí. Bấm “Mở khóa giải lớn” để nhận thêm.",
        )
    if cap["count"] >= MAX_ENTRIES:
        raise HTTPException(status_code=409, detail="Giải đã quá nhiều đăng ký.")
    cur.execute(
        """
        INSERT INTO open_tour_entries (tour_id, event_id, player1, player2, club, contact, entry_key, device_key, fee)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tour["id"],
            event["id"],
            p1,
            p2,
            _clean(payload.club, 40),
            _clean(payload.contact, 40),
            key,
            str(device_key or "")[:64],
            int(event["fee"] or 0),
        ),
    )
    entry_id = int(cur.lastrowid)  # before the event row below takes lastrowid
    record_monetization_event(cur, "open_tour_entry", "public" if public else "manual", group_id=int(tour["group_id"]))
    _touch(cur, tour)
    return {"entry_id": entry_id, "duplicate": False}


# ---------- Organiser (any device of the group) ----------


@router.get("/api/open-tours")
def list_open_tours(access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT t.id, t.token, t.title, t.starts_on, t.start_time, t.venue, t.status, t.unlocked,
                   (SELECT COUNT(*) FROM open_tour_events v WHERE v.tour_id = t.id) AS events,
                   (SELECT COUNT(*) FROM open_tour_entries e WHERE e.tour_id = t.id) AS entries,
                   (SELECT COUNT(*) FROM open_tour_entries e WHERE e.tour_id = t.id AND e.paid_amount > 0) AS paid
            FROM open_tours t WHERE t.group_id = ?
            ORDER BY CASE WHEN t.status = 'finished' THEN 1 ELSE 0 END, t.starts_on DESC, t.id DESC
            LIMIT ?
            """,
            (access["group_id"], LIST_LIMIT),
        )
        return [
            {**dict(r), "events": int(r["events"]), "entries": int(r["entries"]), "paid": int(r["paid"]), "unlocked": bool(r["unlocked"])}
            for r in cur.fetchall()
        ]


@router.post("/api/open-tours", status_code=201)
def create_open_tour(payload: OpenTourIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    if payload.date < today_vn().isoformat():
        raise HTTPException(status_code=400, detail="Ngày thi đấu đã qua — chọn ngày từ hôm nay trở đi.")
    if payload.reg_deadline and payload.reg_deadline > payload.date:
        raise HTTPException(status_code=400, detail="Hạn đăng ký phải trước hoặc đúng ngày thi đấu.")
    _check_events(payload)
    _ensure_fees_allowed(payload)
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM open_tours WHERE group_id = ? AND status != 'finished'", (group_id,))
        if int(cur.fetchone()["n"]) >= MAX_ACTIVE:
            raise HTTPException(status_code=409, detail=f"Nhóm đang có {MAX_ACTIVE} giải chưa kết thúc — kết thúc hoặc xóa bớt giải cũ.")
        receiver = _check_receiver(cur, group_id, payload)
        if receiver:
            # Entry fees ask strangers to send money to a named account.
            ensure_leader(access, FEE_HOST_ONLY)
        pro = pro_settings()
        selling = cap_state(0, int(pro.get("tour_free_entries") or 0), int(pro.get("tour_price") or 0) if pro.get("enabled") else 0, False)
        sponsors = _clean_sponsors(payload, _sponsor_limit(None, selling))
        cur.execute(
            """
            INSERT INTO open_tours (group_id, token, title, starts_on, start_time, venue, reg_deadline, note,
                                    receiver_member_id, points, third_place, courts, match_minutes, sponsors)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group_id,
                _new_token(cur),
                _clean(payload.title, 120),
                payload.date,
                payload.time,
                _clean(payload.venue, 120),
                payload.reg_deadline,
                str(payload.note or "").strip()[:500],
                receiver,
                payload.points,
                1 if payload.third_place else 0,
                payload.courts,
                payload.match_minutes,
                sponsors,
            ),
        )
        tour_id = int(cur.lastrowid)
        for position, ev in enumerate(payload.events):
            cur.execute(
                "INSERT INTO open_tour_events (tour_id, position, name, kind, fee, max_entries) VALUES (?, ?, ?, ?, ?, ?)",
                (tour_id, position, _clean(ev.name, 40), ev.kind, ev.fee, ev.max_entries),
            )
        record_monetization_event(cur, "open_tour_create", "paid" if receiver else "free", group_id=group_id)
        return _view(cur, _tour(cur, tour_id, group_id), private=True)


@router.get("/api/open-tours/{tour_id}")
def get_open_tour(tour_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        return _view(cur, _tour(cur, tour_id, access["group_id"]), private=True)


def _cell(value: Any) -> str:
    """CSV cell that Excel will not run as a formula (names come from a public form)."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _export_csv(view: Dict[str, Any], what: str) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    if what == "schedule":
        w.writerow(["Thứ tự", "Giờ", "Sân", "Nội dung", "Vòng", "Trận", "Đội A", "Đội B", "Tỷ số"])
        for r in view["schedule"]:
            score = f"{r['score_a']}-{r['score_b']}" if r.get("score_a") is not None and r.get("score_b") is not None else ""
            w.writerow(
                [
                    r["order"],
                    r.get("time") or f"Lượt {int(r.get('turn') or 0) + 1}",
                    r["court"],
                    _cell(r["event_name"]),
                    r.get("round_name") or "",
                    r["no"],
                    _cell(r.get("a_name") or r.get("a_hint") or ""),
                    _cell(r.get("b_name") or r.get("b_hint") or ""),
                    score,
                ]
            )
        return out.getvalue()
    w.writerow(["Nội dung", "STT", "VĐV 1", "VĐV 2", "CLB", "Zalo / SĐT", "Lệ phí", "Đã đóng", "Ngày đóng", "Hạt giống", "Trạng thái", "Đăng ký lúc"])
    for ev in view["events"]:
        for index, e in enumerate(ev["entries"], start=1):
            w.writerow(
                [
                    _cell(ev["name"]),
                    index,
                    _cell(e["player1"]),
                    _cell(e["player2"]),
                    _cell(e["club"]),
                    _cell(e.get("contact") or ""),
                    e["fee"],
                    e.get("paid_amount") or 0,
                    e.get("paid_at") or "",
                    e.get("seed") or "",
                    "Danh sách chờ" if e["waiting"] else "Có suất",
                    e.get("created_at") or "",
                ]
            )
    return out.getvalue()


@router.get("/api/open-tours/{tour_id}/export.csv")
def export_open_tour(
    tour_id: int,
    what: str = Query(default="entries", pattern="^(entries|schedule)$"),
    access: Dict[str, Any] = Depends(require_access),
):
    """Danh sách VĐV (with Zalo/SĐT, only for the organising group) or the court schedule,
    for Excel. Free: basic data export never sits behind a paywall."""
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        view = _view(cur, tour, private=True)
        record_monetization_event(cur, "open_tour_export", what, group_id=access["group_id"])
    slug = "-".join(ascii_note(view["title"], 40).lower().split())
    slug = "".join(ch for ch in slug if ch.isalnum() or ch == "-")[:40] or "giai"
    name = "lich-thi-dau" if what == "schedule" else "danh-sach-vdv"
    return Response(
        content=("\ufeff" + _export_csv(view, what)).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}-{slug}.csv"', "Cache-Control": "no-store"},
    )


@router.put("/api/open-tours/{tour_id}")
def edit_open_tour(tour_id: int, payload: OpenTourIn, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    if payload.reg_deadline and payload.reg_deadline > payload.date:
        raise HTTPException(status_code=400, detail="Hạn đăng ký phải trước hoặc đúng ngày thi đấu.")
    _check_events(payload)
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, group_id)  # 404 for another group's tournament
        receiver = _check_receiver(cur, group_id, payload)
        if receiver != tour["receiver_member_id"]:
            ensure_leader(access, FEE_HOST_ONLY)
            paid = _paid_fees(cur, tour["id"])
            if paid:
                raise HTTPException(
                    status_code=409,
                    detail=f"Đã có {paid} đăng ký đóng lệ phí cho người nhận hiện tại. Không đổi người nhận lệ phí khi đã thu tiền.",
                )
        sponsors = _clean_sponsors(payload, _sponsor_limit(tour, _cap(cur, tour)))
        current ={int(ev["id"]): ev for ev in _events(cur, tour_id)}
        _ensure_fees_allowed(payload, current)
        cur.execute("SELECT event_id, COUNT(*) AS n FROM open_tour_entries WHERE tour_id = ? GROUP BY event_id", (tour_id,))
        counts = {int(r["event_id"]): int(r["n"]) for r in cur.fetchall()}
        kept = {int(ev.id) for ev in payload.events if ev.id}
        unknown = kept - set(current)
        if unknown:
            raise HTTPException(status_code=400, detail="Nội dung thi đấu không thuộc giải này.")
        for event_id, ev in current.items():
            if event_id not in kept and (counts.get(event_id) or _bracket(ev)):
                raise HTTPException(
                    status_code=409,
                    detail=f"Nội dung {ev['name']} đã có {counts.get(event_id, 0)} đăng ký — xóa các đăng ký trước rồi mới bỏ nội dung.",
                )
        for event_id in set(current) - kept:
            cur.execute("DELETE FROM open_tour_events WHERE id = ?", (event_id,))
        for position, ev in enumerate(payload.events):
            if ev.id:
                old = current[int(ev.id)]
                if ev.kind != old["kind"] and counts.get(int(ev.id)):
                    raise HTTPException(status_code=409, detail=f"Nội dung {old['name']} đã có đăng ký — không đổi đơn/đôi được nữa.")
                cur.execute(
                    "UPDATE open_tour_events SET position = ?, name = ?, kind = ?, fee = ?, max_entries = ? WHERE id = ?",
                    (position, _clean(ev.name, 40), ev.kind, ev.fee, ev.max_entries, ev.id),
                )
                # People who have not paid yet pay the new fee; paid ones keep theirs.
                cur.execute(
                    "UPDATE open_tour_entries SET fee = ? WHERE event_id = ? AND paid_amount = 0",
                    (ev.fee, ev.id),
                )
            else:
                cur.execute(
                    "INSERT INTO open_tour_events (tour_id, position, name, kind, fee, max_entries) VALUES (?, ?, ?, ?, ?, ?)",
                    (tour_id, position, _clean(ev.name, 40), ev.kind, ev.fee, ev.max_entries),
                )
        cur.execute(
            """
            UPDATE open_tours SET title = ?, starts_on = ?, start_time = ?, venue = ?, reg_deadline = ?, note = ?,
                   receiver_member_id = ?, points = ?, third_place = ?, courts = ?, match_minutes = ?, sponsors = ?,
                   updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (
                _clean(payload.title, 120),
                payload.date,
                payload.time,
                _clean(payload.venue, 120),
                payload.reg_deadline,
                str(payload.note or "").strip()[:500],
                receiver,
                payload.points,
                1 if payload.third_place else 0,
                payload.courts,
                payload.match_minutes,
                sponsors,
                tour_id,
            ),
        )
        return _view(cur, _tour(cur, tour_id, group_id), private=True)


@router.patch("/api/open-tours/{tour_id}")
def update_open_tour(tour_id: int, payload: OpenTourUpdate, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if payload.status:
            cur.execute(
                "UPDATE open_tours SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (payload.status, tour_id),
            )
        if payload.courts is not None:
            cur.execute("UPDATE open_tours SET courts = ? WHERE id = ?", (payload.courts, tour_id))
        if payload.match_minutes is not None:
            cur.execute("UPDATE open_tours SET match_minutes = ? WHERE id = ?", (payload.match_minutes, tour_id))
        return _view(cur, _tour(cur, tour["id"], access["group_id"]), private=True)


@router.delete("/api/open-tours/{tour_id}")
def delete_open_tour(tour_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        paid = _paid_fees(cur, tour["id"])
        if paid and tour["status"] != "finished":
            # Deleting would wipe who paid and make the public page 404 before the games.
            ensure_host(access, "Chỉ chủ nhóm (host) xóa được giải đã thu lệ phí.")
            raise HTTPException(
                status_code=409,
                detail=f"Giải có {paid} đăng ký đã đóng lệ phí. Kết thúc giải, hoặc hoàn lệ phí rồi bỏ đánh dấu “Đã đóng”, trước khi xóa.",
            )
        cur.execute("DELETE FROM open_tours WHERE id = ?", (tour["id"],))
    return {"ok": True}


@router.post("/api/open-tours/{tour_id}/entries", status_code=201)
def add_open_tour_entry(tour_id: int, payload: OpenTourEntryIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if tour["status"] == "finished":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc.")
        result = _add_entry(cur, tour, payload, "", public=False)
        return {**_view(cur, tour, private=True), **result}


@router.put("/api/open-tours/{tour_id}/entries/{entry_id}")
def edit_open_tour_entry(tour_id: int, entry_id: int, payload: OpenTourEntryEdit, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        entry = _entry(cur, tour, entry_id)
        event = _event(cur, tour, int(entry["event_id"]))
        changes: Dict[str, Any] = {}
        if payload.player1 is not None:
            changes["player1"] = _clean(payload.player1, 40)
            if not changes["player1"]:
                raise HTTPException(status_code=400, detail="Nhập tên vận động viên.")
        if payload.player2 is not None and event["kind"] == "doubles":
            changes["player2"] = _clean(payload.player2, 40)
            if not changes["player2"]:
                raise HTTPException(status_code=400, detail="Đánh đôi cần tên cả 2 vận động viên.")
        if payload.club is not None:
            changes["club"] = _clean(payload.club, 40)
        if payload.contact is not None:
            changes["contact"] = _clean(payload.contact, 40)
        if payload.seed is not None:
            if _bracket(event):
                raise HTTPException(status_code=409, detail="Đã bốc thăm — hủy nhánh đấu rồi mới đổi hạt giống.")
            changes["seed"] = payload.seed or None
        if "player1" in changes or "player2" in changes:
            key = entry_key(event["kind"], changes.get("player1", entry["player1"]), changes.get("player2", entry["player2"]))
            cur.execute(
                "SELECT 1 FROM open_tour_entries WHERE event_id = ? AND entry_key = ? AND id != ?",
                (event["id"], key, entry_id),
            )
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Đã có đăng ký trùng tên trong nội dung này.")
            changes["entry_key"] = key
        if changes:
            cur.execute(
                f"UPDATE open_tour_entries SET {', '.join(f'{k} = ?' for k in changes)} WHERE id = ?",
                (*changes.values(), entry_id),
            )
            _touch(cur, tour)
        return _view(cur, tour, private=True)


def _ensure_fee_marker(cur, access: Dict[str, Any], account_id, tour: Dict[str, Any]) -> None:
    """Soát tiền 20/12/2026 (B48): who may say a fee arrived, or take that back — the same people
    as for a transfer of a session (R1–R4): the receiver of the fees, the Trưởng nhóm, the Phó nhóm."""
    to_id = int(tour["receiver_member_id"] or 0)
    name = ""
    if to_id:
        cur.execute("SELECT name FROM members WHERE id = ?", (to_id,))
        row = cur.fetchone()
        name = row["name"] if row else ""
    pay_marks.ensure_can_mark(cur, access, account_id, to_id, name)


@router.delete("/api/open-tours/{tour_id}/entries/{entry_id}")
def delete_open_tour_entry(tour_id: int, entry_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        entry = _entry(cur, tour, entry_id)
        if _bracket(_event(cur, tour, int(entry["event_id"]))):
            raise HTTPException(status_code=409, detail="Nội dung này đã bốc thăm — hủy nhánh đấu trước rồi mới xóa đăng ký.")
        if int(entry.get("paid_amount") or 0) > 0:
            # B49: the fee is in the receiver's account; the entry is the only trace of it.
            raise HTTPException(
                status_code=409,
                detail="Đăng ký này đã đóng lệ phí. Hoàn lệ phí cho người đó rồi bỏ đánh dấu “Đã đóng” trước khi xoá.",
            )
        cur.execute("DELETE FROM open_tour_entries WHERE id = ?", (entry_id,))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.post("/api/open-tours/{tour_id}/entries/{entry_id}/paid")
def mark_open_tour_paid(
    tour_id: int, entry_id: int, payload: SignupPaidIn, request: Request, access: Dict[str, Any] = Depends(require_access)
):
    account_id = login_account_id(request)
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        entry = _entry(cur, tour, entry_id)
        _ensure_fee_marker(cur, access, account_id, tour)
        if payload.paid:
            event = _event(cur, tour, int(entry["event_id"]))
            amount = int(entry["fee"] or 0) or int(event["fee"] or 0)
            cur.execute(
                "UPDATE open_tour_entries SET paid_amount = ?, paid_at = ? WHERE id = ?",
                (max(1, amount), _now_vn(), entry_id),
            )
        else:
            cur.execute("UPDATE open_tour_entries SET paid_amount = 0, paid_at = NULL WHERE id = ?", (entry_id,))
        who = " / ".join(n for n in (str(entry.get("player1") or "").strip(), str(entry.get("player2") or "").strip()) if n)
        add_log(
            cur,
            access["group_id"],
            None,
            "Lệ phí giải",
            _now_vn()[:10],
            actor_of(access),
            [("Đánh dấu đã đóng lệ phí: " if payload.paid else "Bỏ đánh dấu đã đóng lệ phí: ") + f"{who or '?'} · giải “{tour['title']}”"],
        )
        _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.post("/api/open-tours/{tour_id}/events/{event_id}/draw")
def draw_open_tour_event(tour_id: int, event_id: int, payload: OpenTourDrawIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if tour["status"] == "finished":
            raise HTTPException(status_code=409, detail="Giải đã kết thúc.")
        event = _event(cur, tour, event_id)
        if _bracket(event):
            raise HTTPException(status_code=409, detail="Nội dung này đã bốc thăm rồi.")
        cur.execute("SELECT * FROM open_tour_entries WHERE event_id = ? ORDER BY created_at, id", (event_id,))
        entries = [dict(r) for r in cur.fetchall()]
        if payload.only_paid and int(event["fee"] or 0):
            entries = [e for e in entries if int(e["paid_amount"] or 0) > 0]
        players, _waiting = split_entries(entries, int(event["max_entries"] or 0))
        try:
            if payload.format == GROUPS_FORMAT:
                data = make_group_bracket(players, payload.groups, payload.advance, bool(tour["third_place"]))
            else:
                data = make_bracket(players, bool(tour["third_place"]))
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        cur.execute("UPDATE open_tour_events SET bracket = ? WHERE id = ?", (json.dumps(data, separators=(",", ":")), event_id))
        record_monetization_event(cur, "open_tour_draw", f"{payload.format}:{len(players)}", group_id=int(tour["group_id"]))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


@router.delete("/api/open-tours/{tour_id}/events/{event_id}/draw")
def undo_open_tour_draw(tour_id: int, event_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        event = _event(cur, tour, event_id)
        data = _bracket(event)
        if data and any(is_scored(m) for m in all_matches(data)):
            raise HTTPException(status_code=409, detail="Đã có tỷ số — xóa hết tỷ số của nội dung này rồi mới bốc thăm lại.")
        cur.execute("UPDATE open_tour_events SET bracket = '' WHERE id = ?", (event_id,))
        _touch(cur, tour)
        return _view(cur, tour, private=True)


def _score_target(cur, tour, event_id: int, match_no: int):
    if tour["status"] == "finished":
        raise HTTPException(status_code=409, detail="Giải đã kết thúc, không sửa tỷ số được nữa.")
    event = _event(cur, tour, event_id)
    data = _bracket(event)
    if not data:
        raise HTTPException(status_code=409, detail="Nội dung này chưa bốc thăm.")
    match = next((m for m in all_matches(data) if int(m["no"]) == match_no), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy trận này.")
    if match.get("stage") == "group":
        locked = group_lock(data, int(match["group"]))
        if locked:
            nos = " và ".join(str(no) for no in locked)
            raise HTTPException(
                status_code=409,
                detail=f"Vòng loại trực tiếp đã có tỷ số trận {nos} (đội từ bảng {group_letter(int(match['group']))}). Xóa tỷ số trận {nos} trước rồi sửa vòng bảng.",
            )
        return event, data, match
    later = sorted(int(m["no"]) for m in blocking_matches(data["matches"], match))
    if later:
        nos = " và ".join(str(no) for no in later)
        raise HTTPException(status_code=409, detail=f"Trận {nos} đã có tỷ số và phụ thuộc trận này. Xóa tỷ số trận {nos} trước rồi sửa.")
    return event, data, match


def _check_score(tour, a: int, b: int) -> None:
    """Same rule as Giải mini and Nhập trận: a finished game of 11 / 15 / 21 points."""
    try:
        summarize_sets([[a, b]], int(tour["points"]))
    except ValueError as exc:
        text = str(exc).replace("Ván 1: tỷ số", "Tỷ số")
        raise HTTPException(status_code=400, detail=f"{text} Có đội bỏ cuộc thì ghi {int(tour['points'])}–0.") from exc


def _save_bracket(cur, tour, event, data) -> None:
    sync_bracket(data)
    _tidy_calls(data)
    cur.execute("UPDATE open_tour_events SET bracket = ? WHERE id = ?", (json.dumps(data, separators=(",", ":")), event["id"]))
    _touch(cur, tour)


@router.put("/api/open-tours/{tour_id}/events/{event_id}/matches/{match_no}")
def score_open_tour_match(
    tour_id: int,
    event_id: int,
    match_no: int,
    payload: TournamentScoreIn,
    background: BackgroundTasks,
    access: Dict[str, Any] = Depends(require_access),
):
    if payload.score_a == payload.score_b:
        raise HTTPException(status_code=400, detail="Một trận không thể hòa — nhập tỷ số có đội thắng.")
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        event, data, match = _score_target(cur, tour, event_id, match_no)
        _check_score(tour, payload.score_a, payload.score_b)
        if match.get("a") is None or match.get("b") is None:
            raise HTTPException(status_code=409, detail="Trận này chưa đủ 2 đội — chờ kết quả vòng trước.")
        match["score_a"], match["score_b"] = payload.score_a, payload.score_b
        match["rec"] = {"by": "", "via": "btc", "at": _now_vn(), "ts": int(time.time())}
        match.pop("call", None)
        _save_bracket(cur, tour, event, data)
        background.add_task(_notify_players, int(tour["id"]))
        return _view(cur, tour, private=True)


@router.delete("/api/open-tours/{tour_id}/events/{event_id}/matches/{match_no}")
def clear_open_tour_match(tour_id: int, event_id: int, match_no: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        event, data, match = _score_target(cur, tour, event_id, match_no)
        match["score_a"] = match["score_b"] = None
        match.pop("rec", None)
        _save_bracket(cur, tour, event, data)
        return _view(cur, tour, private=True)


@router.post("/api/open-tours/{tour_id}/unlock-request")
def request_open_tour_unlock(tour_id: int, request: Request, access: Dict[str, Any] = Depends(require_access)):
    group_id = access["group_id"]
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, group_id)
        cap = _cap(cur, tour)
        if not cap["selling"] or tour["unlocked"]:
            raise HTTPException(status_code=409, detail="Giải này không cần mở khóa.")
        info = _unlock_info(cur, tour)
        if not info["request"]:
            if not _pro_request_limiter.hit(_client_ip(request)):
                raise HTTPException(status_code=429, detail="Máy này đã tạo nhiều yêu cầu trong 1 giờ. Thử lại sau.")
            cur.execute(
                """
                INSERT INTO pro_requests (group_id, group_name, plan_id, plan_label, price, days, contact, transfer_note)
                VALUES (?, ?, ?, ?, ?, 0, '', ?)
                """,
                (
                    group_id,
                    str(access["name"] or "")[:80],
                    f"tour:{int(tour['id'])}",
                    f"Mở khóa giải: {tour['title']}"[:120],
                    cap["price"],
                    _unlock_note(tour),
                ),
            )
            record_monetization_event(cur, "open_tour_unlock", "request", group_id=group_id)
        return _view(cur, tour, private=True)


# ---------- Referee link /?trongtai=<ref_token> ----------


@router.post("/api/open-tours/{tour_id}/referee")
def make_referee_link(tour_id: int, payload: OpenTourRefLinkIn, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        tour = _tour(cur, tour_id, access["group_id"])
        if tour["ref_token"] and not payload.rotate:
            return _view(cur, tour, private=True)
        first = not tour["ref_token"]
        cur.execute("UPDATE open_tours SET ref_token = ? WHERE id = ?", (_new_token(cur), tour_id))
        if first:
            record_monetization_event(cur, "open_tour_ref", "link", group_id=access["group_id"])
        return _view(cur, _tour(cur, tour_id, access["group_id"]), private=True)


@router.delete("/api/open-tours/{tour_id}/referee")
def drop_referee_link(tour_id: int, access: Dict[str, Any] = Depends(require_access)):
    with db_cursor() as cur:
        _tour(cur, tour_id, access["group_id"])
        cur.execute("UPDATE open_tours SET ref_token = NULL WHERE id = ?", (tour_id,))
        return _view(cur, _tour(cur, tour_id, access["group_id"]), private=True)


def _notify_players(tour_id: int) -> None:
    """Push "Mời bạn vào sân" / "Sắp tới trận" to players who switched it on (12/2026)."""
    from api.routes_open_tour_push import notify_tour

    try:
        notify_tour(tour_id)
    except Exception:  # a push service or a stale row must never fail the referee's request
        import logging

        logging.getLogger("smashpay.open_tour_push").exception("open tour push failed")


def _ref_tour(cur, ref: str):
    code = str(ref or "").strip().upper()
    if TOKEN_RE.match(code):
        cur.execute("SELECT * FROM open_tours WHERE ref_token = ?", (code,))
        row = cur.fetchone()
        if row:
            return row
    raise HTTPException(status_code=404, detail="Link trọng tài không đúng, hoặc ban tổ chức đã đổi / tắt link.")


def _ref_write(request: Request, tour, referee: Optional[str] = None) -> str:
    if not _open_tour_ref_limiter.hit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Thao tác quá nhanh — chờ một chút rồi thử lại.")
    if tour["status"] == "finished":
        raise HTTPException(status_code=409, detail="Giải đã kết thúc — tỷ số đã khóa.")
    if referee is None:
        return ""
    name = _clean(referee, 30)
    if not name:
        raise HTTPException(status_code=400, detail="Nhập tên bạn trước — ban tổ chức cần biết ai gọi trận, ai ghi tỷ số.")
    return name


def _people(entries: List[Dict[str, Any]]) -> Dict[int, Dict[str, str]]:
    """{entry id: {name key: name as typed}} — one person in two events is the same key."""
    out: Dict[int, Dict[str, str]] = {}
    for e in entries:
        out[int(e["id"])] = {name_key(p): str(p).strip() for p in (e["player1"], e["player2"] or "") if name_key(p)}
    return out


def _match_people(m: Dict[str, Any], people: Dict[int, Dict[str, str]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for side in ("a", "b"):
        if m.get(side) is not None:
            out.update(people.get(int(m[side]), {}))
    return out


def _ref_match(cur, tour, event_id: int, match_no: int):
    event = _event(cur, tour, event_id)
    data = _bracket(event)
    if not data:
        raise HTTPException(status_code=409, detail="Nội dung này chưa bốc thăm.")
    match = next((m for m in all_matches(data) if int(m["no"]) == match_no), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy trận này.")
    return event, data, match


def _ref_view(cur, tour, device_key: str = "") -> Dict[str, Any]:
    """What a referee needs: every drawn match in playing order, with who is on which
    court now. No contacts and no device keys; `edit_seconds` only for this phone's scores."""
    pub = _view(cur, tour, private=False)
    raw = {int(ev["id"]): _bracket(ev) for ev in _events(cur, tour["id"])}
    people = _people(_entries(cur, tour["id"]))
    tag = _dev_tag(device_key) if device_key else ""
    now = int(time.time())
    rows: List[Dict[str, Any]] = []
    for pos, ev in enumerate(pub["events"]):
        b, data = ev.get("bracket"), raw.get(ev["id"])
        if not b or not data:
            continue
        by_no = {int(m["no"]): m for m in all_matches(data)}
        for v in [x for g in b.get("groups") or [] for x in g["matches"]] + b["matches"]:
            m = by_no.get(int(v["no"]))
            if m is None:
                continue
            row = {
                key: v.get(key)
                for key in ("no", "round", "round_name", "stage", "group", "a", "b", "a_name", "b_name", "a_hint", "b_hint",
                            "score_a", "score_b", "court", "time", "order", "turn", "called_court", "called_at")
            }
            row.update(event_id=ev["id"], event_name=ev["name"], event_pos=pos, ready=_ready(m), scored=is_scored(m))
            call = _live_call(m)
            if call:
                row["called_by"] = call.get("by") or ""
            rec = m.get("rec") if is_scored(m) else None
            if isinstance(rec, dict):
                row["scored_by"] = rec.get("by") or ("Ban tổ chức" if rec.get("via") == "btc" else "")
                row["scored_ts"] = int(rec.get("ts") or 0)
                left = REF_EDIT_SECONDS - (now - int(rec.get("ts") or 0))
                if tag and rec.get("via") == "ref" and rec.get("dev") == tag and left > 0:
                    row["edit_seconds"] = left
            row["_people"] = _match_people(m, people)
            rows.append(row)
    playing = [r for r in rows if r.get("called_court")]
    for r in rows:
        if r["ready"] and not r["scored"] and not r.get("called_court"):
            for other in playing:
                hit = [k for k in r["_people"] if k in other["_people"]]
                if hit:
                    r["busy"] = {"court": other["called_court"], "who": r["_people"][hit[0]]}
                    break
    for r in rows:
        r.pop("_people", None)
    # Planned order first; without courts: groups, then knockout rounds, event by event.
    rows.sort(
        key=lambda r: (
            r["order"] if r.get("order") is not None else 10**6,
            0 if r.get("stage") == "group" else 1,
            int(r.get("round") or 0),
            r["event_pos"],
            r["no"],
        )
    )
    return {
        "title": pub["title"],
        "starts_on": pub["starts_on"],
        "start_time": pub["start_time"],
        "venue": pub["venue"],
        "status": pub["status"],
        "points": pub["points"],
        "courts": pub["courts"],
        "match_minutes": pub["match_minutes"],
        "group_name": pub["group_name"],
        "events": [{"id": ev["id"], "name": ev["name"], "kind": ev["kind"], "drawn": ev["drawn"]} for ev in pub["events"]],
        "matches": rows,
        "edit_window": REF_EDIT_SECONDS,
    }


@router.get("/api/ref/open-tours/{ref}")
def referee_view(ref: str, x_device_key: Optional[str] = Header(default=None)):
    with db_cursor() as cur:
        return _ref_view(cur, _ref_tour(cur, ref), str(x_device_key or "")[:64])


@router.post("/api/ref/open-tours/{ref}/events/{event_id}/matches/{match_no}/call")
def referee_call(ref: str, event_id: int, match_no: int, payload: OpenTourCallIn, request: Request, background: BackgroundTasks):
    with db_cursor() as cur:
        tour = _ref_tour(cur, ref)
        name = _ref_write(request, tour, payload.referee)
        limit = int(tour["courts"] or 0) or REF_MAX_COURTS
        if payload.court > limit:
            raise HTTPException(status_code=400, detail=f"Giải này có {limit} sân.")
        event, data, match = _ref_match(cur, tour, event_id, match_no)
        if is_scored(match):
            raise HTTPException(status_code=409, detail="Trận này đã có tỷ số rồi.")
        if not _ready(match):
            raise HTTPException(status_code=409, detail="Trận này chưa đủ 2 đội — chờ kết quả trận trước.")
        now_on = _live_call(match)
        if now_on and int(now_on["court"]) != payload.court and not payload.move:
            who = f" ({now_on['by']})" if now_on.get("by") else ""
            raise HTTPException(status_code=409, detail=f"Trận này vừa được gọi vào sân {now_on['court']}{who}.")
        entries = _entries(cur, tour["id"])
        names = {int(e["id"]): entry_name(e) for e in entries}
        people = _people(entries)
        mine = _match_people(match, people)
        for ev in _events(cur, tour["id"]):
            other_data = data if int(ev["id"]) == int(event["id"]) else _bracket(ev)
            for m in all_matches(other_data or {}):
                call = _live_call(m)
                if m is match or not call:
                    continue
                if int(call["court"]) == payload.court:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Sân {payload.court} đang có trận {m['no']} ({names.get(int(m['a']), '')} – {names.get(int(m['b']), '')}). "
                        "Nhập tỷ số hoặc bỏ gọi trận đó trước.",
                    )
                hit = [k for k in mine if k in _match_people(m, people)]
                if hit:
                    raise HTTPException(status_code=409, detail=f"{mine[hit[0]]} đang đánh ở sân {call['court']} — chờ xong trận đó nhé.")
        match["call"] = {"court": payload.court, "by": name, "via": "ref", "at": _now_vn(), "ts": int(time.time())}
        _save_bracket(cur, tour, event, data)
        background.add_task(_notify_players, int(tour["id"]))
        return _ref_view(cur, tour, payload.device_key)


@router.post("/api/ref/open-tours/{ref}/events/{event_id}/matches/{match_no}/uncall")
def referee_uncall(ref: str, event_id: int, match_no: int, payload: OpenTourUncallIn, request: Request, background: BackgroundTasks):
    with db_cursor() as cur:
        tour = _ref_tour(cur, ref)
        _ref_write(request, tour)
        event, data, match = _ref_match(cur, tour, event_id, match_no)
        match.pop("call", None)
        _save_bracket(cur, tour, event, data)
        background.add_task(_notify_players, int(tour["id"]))
        return _ref_view(cur, tour, payload.device_key)


@router.put("/api/ref/open-tours/{ref}/events/{event_id}/matches/{match_no}")
def referee_score(ref: str, event_id: int, match_no: int, payload: OpenTourRefScoreIn, request: Request, background: BackgroundTasks):
    if payload.score_a == payload.score_b:
        raise HTTPException(status_code=400, detail="Một trận không thể hòa — nhập tỷ số có đội thắng.")
    with db_cursor() as cur:
        tour = _ref_tour(cur, ref)
        name = _ref_write(request, tour, payload.referee)
        event, data, match = _score_target(cur, tour, event_id, match_no)
        _check_score(tour, payload.score_a, payload.score_b)
        if not _ready(match):
            raise HTTPException(status_code=409, detail="Trận này chưa đủ 2 đội — chờ kết quả vòng trước.")
        tag = _dev_tag(payload.device_key)
        if is_scored(match):
            rec = match.get("rec") if isinstance(match.get("rec"), dict) else {}
            own = rec.get("via") == "ref" and rec.get("dev") == tag and time.time() - int(rec.get("ts") or 0) <= REF_EDIT_SECONDS
            if not own:
                raise HTTPException(
                    status_code=403,
                    detail=f"Trận này đã có tỷ số {match['score_a']}–{match['score_b']}. Nếu nhầm, nhờ ban tổ chức sửa.",
                )
        first = not is_scored(match)
        match["score_a"], match["score_b"] = payload.score_a, payload.score_b
        match["rec"] = {"by": name, "via": "ref", "at": _now_vn(), "ts": int(time.time()), "dev": tag}
        match.pop("call", None)
        _save_bracket(cur, tour, event, data)
        if first:
            record_monetization_event(cur, "open_tour_ref", "score", group_id=int(tour["group_id"]))
        background.add_task(_notify_players, int(tour["id"]))
        return _ref_view(cur, tour, payload.device_key)


# ---------- Public link /?giai=<token> ----------


def _public_tour(cur, token: str):
    code = str(token or "").strip().upper()
    if not TOKEN_RE.match(code):
        raise HTTPException(status_code=404, detail="Link giải không đúng hoặc giải đã bị xóa.")
    cur.execute("SELECT * FROM open_tours WHERE token = ?", (code,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Link giải không đúng hoặc giải đã bị xóa.")
    return row


@router.get("/api/public/open-tours/{token}")
def public_open_tour(token: str):
    with db_cursor() as cur:
        return _view(cur, _public_tour(cur, token), private=False)


@router.post("/api/public/open-tours/{token}/entries", status_code=201)
def public_register(token: str, payload: OpenTourEntryIn, request: Request):
    with db_cursor() as cur:
        tour = _public_tour(cur, token)
        if not _reg_open(tour):
            raise HTTPException(status_code=409, detail="Giải đã đóng đăng ký.")
        consents.require(cur, request, payload.device_key)
        if not _open_tour_entry_limiter.hit(_client_ip(request)):
            raise HTTPException(status_code=429, detail="Máy này đã đăng ký nhiều lần trong 1 giờ. Thử lại sau.")
        result = _add_entry(cur, tour, payload, payload.device_key, public=True)
        return {**_view(cur, tour, private=False), **result}


@router.post("/api/public/open-tours/{token}/entries/{entry_id}/cancel")
def public_withdraw(token: str, entry_id: int, payload: SignupCancelIn):
    with db_cursor() as cur:
        tour = _public_tour(cur, token)
        cur.execute(
            "SELECT device_key, paid_amount, event_id FROM open_tour_entries WHERE id = ? AND tour_id = ?",
            (entry_id, tour["id"]),
        )
        entry = cur.fetchone()
        if not entry or not entry["device_key"] or entry["device_key"] != payload.device_key:
            raise HTTPException(status_code=403, detail="Chỉ máy đã đăng ký mới rút tên được. Nhắn ban tổ chức nhé.")
        if int(entry["paid_amount"] or 0) > 0:
            raise HTTPException(status_code=409, detail="Bạn đã đóng lệ phí — nhắn ban tổ chức để rút tên và nhận lại tiền.")
        if _bracket(_event(cur, tour, int(entry["event_id"]))):
            raise HTTPException(status_code=409, detail="Nội dung đã bốc thăm — nhắn ban tổ chức nếu không đi được.")
        cur.execute("DELETE FROM open_tour_entries WHERE id = ?", (entry_id,))
        record_monetization_event(cur, "open_tour_entry", "withdraw", group_id=int(tour["group_id"]))
        _touch(cur, tour)
        return _view(cur, tour, private=False)


# ---------- Site owner: unlock a big tournament after the payment arrived ----------


@router.post("/api/admin/open-tours/{tour_id}/unlock")
def admin_unlock_open_tour(tour_id: int, payload: OpenTourUnlockIn, _: str = Depends(require_admin_write)):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM open_tours WHERE id = ?", (tour_id,))
        tour = cur.fetchone()
        if not tour:
            raise HTTPException(status_code=404, detail="Không tìm thấy giải.")
        cur.execute("UPDATE open_tours SET unlocked = ? WHERE id = ?", (1 if payload.unlocked else 0, tour_id))
        if payload.request_id:
            cur.execute(
                """
                UPDATE pro_requests SET status = 'done', updated_at = datetime('now', 'localtime')
                WHERE id = ? AND plan_id = ?
                """,
                (payload.request_id, f"tour:{tour_id}"),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Yêu cầu không khớp với giải này.")
        if payload.unlocked:
            record_monetization_event(cur, "open_tour_unlock", "admin", group_id=int(tour["group_id"]))
        return {"ok": True, "tour_id": tour_id, "unlocked": bool(payload.unlocked), "title": tour["title"]}
