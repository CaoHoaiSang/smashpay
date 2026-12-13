"""Khuyến mãi PRO và đối tác (Đợt 5.8): notices for the owner only. Pure functions.

Rules from the handoff doc: owner only; never next to a VietQR code or inside a paying
flow (the phone already hides notices there, noticeContextBlocked); partner offers say
"Đối tác" and never reach PRO groups; no cash rewards.
"""

from datetime import date
from typing import Any, Dict, List, Optional, Sequence

import notices
from milestones import _notice

PRO_SUGGEST_SESSIONS = 25
PRO_SUGGEST_DAYS = 10  # on show for 10 days after the 25th evening
NOSHOW_RUN = 3  # sheets in a row with a late cancel / no-show
WELCOME_DAYS = 7


def _vn_day(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.day}/{d.month}"


def promo_notice(promo: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not promo:
        return None
    return _notice(
        f"uu-dai-pro-{promo['starts_on']}",
        "promo",
        f"{promo['title']}: PRO giảm {promo['percent']}% ⭐",
        f"Tới hết {_vn_day(promo['ends_on'])}. Báo cáo tháng, cọc giữ chỗ, không quảng cáo cho cả nhóm.",
        {"label": "Xem gói PRO", "action": "pro"},
        icon="gift",
        max_views=3,
        badge="Ưu đãi",
    )


def sessions_suggestion(created_days: Sequence[str], today: date) -> Optional[Dict[str, Any]]:
    """The 25th evening was reached in the last 10 days."""
    days = sorted(d for d in created_days if d)
    if len(days) < PRO_SUGGEST_SESSIONS:
        return None
    try:
        reached = date.fromisoformat(days[PRO_SUGGEST_SESSIONS - 1][:10])
    except ValueError:
        return None
    if not 0 <= (today - reached).days < PRO_SUGGEST_DAYS:
        return None
    return _notice(
        "goi-y-pro-25-buoi",
        "promo",
        "25 buổi rồi — nhóm đều thật! 🏸",
        "Nhóm đều đặn vậy, PRO giúp bạn đỡ việc: báo cáo tháng gửi nhóm, cọc giữ chỗ, ẩn quảng cáo cho mọi người.",
        {"label": "Xem gói PRO", "action": "pro"},
        icon="cup",
        max_views=2,
    )


def noshow_suggestion(recent_sheets: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """recent_sheets: the group's last past sign-up sheets, newest first, each with
    {"id", "flaked": bool (a late cancel / no-show mark kept), "deposit": đ}."""
    run = list(recent_sheets)[:NOSHOW_RUN]
    if len(run) < NOSHOW_RUN or not all(s.get("flaked") for s in run):
        return None
    if any(int(s.get("deposit") or 0) > 0 for s in run):
        return None  # already asks for a deposit
    return _notice(
        f"goi-y-pro-bung-keo-{run[0]['id']}",
        "promo",
        f"{NOSHOW_RUN} buổi liền có người bùng kèo 😕",
        "Thử cọc giữ chỗ (PRO): ai có chỗ chuyển cọc vào tài khoản bạn, cọc trừ thẳng vào tiền buổi — không ai bị phạt.",
        {"label": "Xem gói PRO", "action": "pro"},
        icon="ticket",
        max_views=2,
    )


def partner_notice(offer: Dict[str, Any]) -> Dict[str, Any]:
    body = offer.get("body") or ""
    if offer.get("code"):
        body = f"{body} Mã: {offer['code']}".strip()
    return _notice(
        f"doi-tac-{offer['id']}-{offer.get('starts_on') or 'luon'}",
        "promo",
        f"{offer['name']}: {offer['title']}",
        body,
        {"label": "Xem ưu đãi", "action": "link", "arg": offer["url"]},
        icon="gift",
        max_views=2,
        badge="Đối tác",
        partner=offer["id"],
        priority=notices.PRIORITY_PROMO + 5,
    )


def referral_welcome(new_groups: Sequence[Dict[str, Any]], today: date, gift: Dict[str, int]) -> List[Dict[str, Any]]:
    """A thank-you to the owner when a new group starts from their ?ref= link (no name:
    the other group never agreed to be named)."""
    out = []
    for g in new_groups:
        try:
            created = date.fromisoformat(str(g.get("created_at") or "")[:10])
        except ValueError:
            continue
        if not 0 <= (today - created).days < WELCOME_DAYS:
            continue
        body = (
            f"Khi nhóm đó chơi đủ {gift['need']} buổi, cả 2 nhóm được {gift['days']} ngày PRO."
            if gift.get("need") and gift.get("days")
            else "Cảm ơn bạn đã chia sẻ SmashPay!"
        )
        out.append(
            _notice(
                f"nhom-moi-nho-ban-{g['id']}",
                "moment",
                "Có nhóm mới dùng SmashPay nhờ bạn giới thiệu 🎉",
                body,
                None,
                icon="gift",
            )
        )
    return out
