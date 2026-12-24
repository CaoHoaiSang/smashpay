"""Dữ liệu của người chơi (mẫu DL1–DL7, 22/12/2026): what is asked, what was agreed, how long an
answer may take. Pure functions and texts, no database.

Law behind it: Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 (consent per purpose, never pre-ticked,
the keeper of the data must be able to prove it; children through a parent or guardian) and
NĐ 356/2025 Đ5–6 (answer within 2 working days; see / correct 10 days, withdraw / object 15,
delete 20; one extension with a reason). A child is a person under 16 (Luật Trẻ em 2016, Đ1).
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

# Changes when the text a person agrees to changes: every phone is asked again. app.js carries
# the same string (CONSENT_VERSION); test_data_rights.py keeps the two together.
VERSION = "2026-12-22"

CHILD_AGE = 16
ADULT, CHILD = "adult", "child"

# What the screen said when "Tôi đồng ý" was ticked. An old version stays here, so a row of the
# consent book always leads back to the exact words.
TEXTS: Dict[str, Dict[str, str]] = {
    "2026-12-22": {
        "core": "Tôi đồng ý cho SmashPay lưu các mục trên: tên bạn trong nhóm; buổi bạn đi, tiền bạn trả; "
        "số tài khoản, nếu bạn nhận tiền. Chỉ để chia tiền. Rút lại lúc nào cũng được.",
        "guardian": "Tôi là ba, mẹ hoặc người giám hộ và đồng ý cho con dùng SmashPay để chia tiền sân.",
        "push": "Thông báo trên máy này: bật ở trang Thông báo và cho phép trong hộp hỏi của điện thoại.",
        # GD1–GD5 (25/12/2026). The core text above is unchanged, so nobody is asked again.
        "terms": "Bấm nút ở màn hình lần đầu là đồng ý Điều khoản sử dụng.",
        "gear": "Lưu tủ đồ vào tài khoản: tên vợt, cước, giày và ngày thay. Chỉ bạn thấy.",
        "taste": "Lưu lối đánh vào tài khoản: lối đánh, trình độ, hãng, ngân sách, để gợi ý vợt, cước. Chỉ bạn thấy.",
        "level": "Gửi trình độ kèm tên khi ghi tên ở nhóm khác: nhóm đó thấy trình, số trận, số phiếu.",
    }
}

PURPOSES = {
    "core": "Lưu tên và tiền để chia tiền",
    "push": "Thông báo trên máy",
    "terms": "Điều khoản sử dụng",
    "gear": "Tủ đồ đi theo tài khoản",
    "taste": "Lối đánh đi theo tài khoản",
    "level": "Gửi trình độ khi ghi tên nhóm khác",
}
PLACES = {"create", "join", "signup", "tour", "keo", "settings"}

REQUEST_KINDS: Dict[str, Dict[str, Any]] = {
    "view": {"label": "Xem dữ liệu", "days": 10},
    "fix": {"label": "Sửa dữ liệu", "days": 10},
    "object": {"label": "Phản đối", "days": 15},
    "erase": {"label": "Xoá dữ liệu", "days": 20},
}
FIRST_ANSWER_WORKDAYS = 2
KEEP_DAYS = 730  # answered requests and withdrawn consents: the proof is kept two years

GONE_NAME = "Thành viên đã rời"

REPORT_REASONS = {
    "me": "Có ảnh của tôi mà tôi không đồng ý",
    "bad": "Ảnh xấu, xúc phạm người khác",
    "scam": "Lừa đảo, quảng cáo",
    "other": "Lý do khác",
}


def add_workdays(day: date, count: int) -> date:
    """Saturdays and Sundays do not count. Public holidays are left out on purpose: the date shown
    is then never later than the law's."""
    while count > 0:
        day += timedelta(days=1)
        if day.weekday() < 5:
            count -= 1
    return day


def deadlines(kind: str, sent: date) -> Dict[str, str]:
    return {
        "first": add_workdays(sent, FIRST_ANSWER_WORKDAYS).isoformat(),
        "due": (sent + timedelta(days=REQUEST_KINDS[kind]["days"])).isoformat(),
    }


def extended(kind: str, due: str) -> str:
    """One extension, as long as the first term."""
    return (date.fromisoformat(due) + timedelta(days=REQUEST_KINDS[kind]["days"])).isoformat()


def days_left(until: str, today: date) -> int:
    return (date.fromisoformat(until) - today).days


def clean_name(text: Any, limit: int = 60) -> str:
    return " ".join(str(text or "").split())[:limit]


def gone_name(taken: List[str]) -> str:
    """"Thành viên đã rời", then "Thành viên đã rời 2"…: two people who left stay two people."""
    used = set(taken)
    if GONE_NAME not in used:
        return GONE_NAME
    n = 2
    while f"{GONE_NAME} {n}" in used:
        n += 1
    return f"{GONE_NAME} {n}"


def typed_by(actor: Optional[str]) -> str:
    """"Máy Hoàng (host)" → "Máy Hoàng"; a phone without a label is the Trưởng nhóm's."""
    text = str(actor or "").replace(" (host)", "").replace(" (thành viên)", "").strip()
    return "Trưởng nhóm" if text in ("", "Máy host") else text


def vn_day(text: Any) -> str:
    raw = str(text or "")[:10]
    try:
        return datetime.strptime(raw, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return ""
