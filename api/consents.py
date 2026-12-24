"""Sổ đồng ý (mẫu DL1, DL2, DL6): who agreed to what, when, to which text — on the server, because
the keeper of the data has to prove it. One row per answer, never edited; the newest row of a
phone and purpose is what holds now. A phone is sha256(device key)[:16], the same as everywhere.

`require` stands in front of what stores a person's name for the first time (create / join a
group, sign up for an evening or a tournament). Opening a pay link or a fund link asks nothing.
"""

from typing import Any, Dict, Optional

from fastapi import HTTPException, Request

import data_rights as dr
from api.money_log import now_vn_text
from api.name_claims import device_hash

# The tests that are not about consent switch this off (conftest.py).
ENFORCE = True

NEEDED = "Bạn cần đồng ý cách SmashPay lưu tên và tiền trước đã. Tải lại trang rồi thử lại nhé."
CHILD_OFF = "Máy này của bạn dưới 16 tuổi nên phần này đang tắt. Đủ 16 tuổi thì đổi ở Cài đặt của bạn → Dữ liệu của bạn."


def phone(request: Optional[Request], fallback: Any = "") -> str:
    key = (request.headers.get("x-device-key") if request is not None else "") or fallback
    return device_hash(key)


def latest(cur, device: str, purpose: str = "core") -> Optional[Dict[str, Any]]:
    if not device:
        return None
    cur.execute("SELECT * FROM consents WHERE device_hash = ? AND purpose = ? ORDER BY id DESC LIMIT 1", (device, purpose))
    row = cur.fetchone()
    return dict(row) if row else None


def note(cur, device: str, purpose: str, action: str, place: str = "", age: str = "", guardian: str = "", version: str = "") -> None:
    if not device:
        return
    cur.execute(
        """INSERT INTO consents (device_hash, purpose, action, age, guardian, version, place, at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (device, purpose, action, age, guardian, version or dr.VERSION, place, now_vn_text()),
    )


def note_switch(cur, request: Request, purpose: str, on: bool) -> None:
    """One of the optional things (GD4) went on or off on this phone; nothing new = no row."""
    device = phone(request)
    before = latest(cur, device, purpose)
    was = bool(before) and before["action"] == "give"
    if device and was != on:
        note(cur, device, purpose, "give" if on else "withdraw", "settings")


def given(cur, device: str) -> Optional[Dict[str, Any]]:
    row = latest(cur, device)
    return row if row and row["action"] == "give" and row["version"] == dr.VERSION else None


def is_child(cur, device: str) -> bool:
    row = latest(cur, device)
    return bool(row and row["action"] == "give" and row["age"] == dr.CHILD)


def require(cur, request: Request, fallback_key: Any = "") -> None:
    if ENFORCE and not given(cur, phone(request, fallback_key)):
        raise HTTPException(status_code=428, detail=NEEDED)


def ensure_adult(cur, request: Request, fallback_key: Any = "") -> None:
    if is_child(cur, phone(request, fallback_key)):
        raise HTTPException(status_code=403, detail=CHILD_OFF)


def view(cur, device: str) -> Dict[str, Any]:
    core, push = latest(cur, device), latest(cur, device, "push")
    on = bool(core and core["action"] == "give")
    return {
        "version": dr.VERSION,
        "given": bool(on and core["version"] == dr.VERSION),
        "age": core["age"] if on else "",
        "guardian": core["guardian"] if on else "",
        "at": core["at"][:10] if on else "",
        "push_at": push["at"][:10] if push and push["action"] == "give" else "",
    }
