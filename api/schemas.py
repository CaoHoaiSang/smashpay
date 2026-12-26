"""Request bodies validated by Pydantic."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from monetization import MAX_AD_PACKAGES, MAX_AFFILIATES

# Trình độ theo thang các nhóm hay dùng khi tuyển vãng lai, từ yếu tới khá.
LEVEL_SCALE = ("Y", "TBY", "TB", "TB+", "TBK", "K")
LevelCode = Literal["", "Y", "TBY", "TB", "TB+", "TBK", "K"]
# Soát 22/12/2026 (A57): no court evening costs more; a zero too many is refused, not shared out.
MAX_COST = 100_000_000
Gender = Literal["", "m", "f"]


class MemberIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    bank_id: str = Field(default="", max_length=30)
    account_no: str = Field(default="", max_length=30)
    account_name: str = Field(default="", max_length=80)
    is_regular: bool = True
    default_payer_id: Optional[int] = None
    gender: Optional[Gender] = None  # None = keep what is saved (older apps do not send it)
    # DL3 (22/12/2026): a new account number is the typer's own ("self") or the person said yes to
    # it ("given", the box "… đã đồng ý cho ghi số này"). Kept in the group's money log.
    bank_ok: Literal["", "self", "given"] = ""


class SessionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    played_at: str = Field(..., min_length=4, max_length=30)
    parking_fee: int = Field(default=5000, ge=0, le=MAX_COST)
    guest_fee: int = Field(default=0, ge=0, le=10_000_000)
    guest_fee_female: int = Field(default=0, ge=0, le=10_000_000)  # 0 = same price as guest_fee
    notes: str = Field(default="", max_length=500)
    start_time: str = Field(default="", max_length=5)  # "19:30" or '' (Đợt 8.6)
    end_time: str = Field(default="", max_length=5)
    participant_ids: List[int] = Field(default_factory=list)
    participant_payers: Dict[int, Optional[int]] = Field(default_factory=dict)
    template_session_id: Optional[int] = None
    # 18/12/2026: this evening's own prices where they differ from Bảng giá của nhóm
    # (price_book.clean_plan keeps only known keys and valid values).
    price_plan: Dict[str, Any] = Field(default_factory=dict)


class TemplateFlag(BaseModel):
    is_template: bool


class SessionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    played_at: Optional[str] = Field(default=None, min_length=4, max_length=30)
    parking_fee: Optional[int] = Field(default=None, ge=0, le=MAX_COST)
    guest_fee: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    guest_fee_female: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    notes: Optional[str] = Field(default=None, max_length=500)
    status: Optional[str] = Field(default=None, pattern="^(open|settled)$")
    start_time: Optional[str] = Field(default=None, max_length=5)  # '' clears
    end_time: Optional[str] = Field(default=None, max_length=5)
    participant_ids: Optional[List[int]] = None
    participant_payers: Optional[Dict[int, Optional[int]]] = None
    # "Ai đi" sheet: people added also join the "chia đều" costs that covered everybody before.
    join_full_splits: bool = False
    base_updated_at: Optional[str] = None


class ParticipantPayerUpdate(BaseModel):
    payer_member_id: Optional[int] = None
    base_updated_at: Optional[str] = None


class ExpenseItemIn(BaseModel):
    item_name: str = Field(default="", max_length=120)
    amount: int = Field(default=0, ge=0, le=MAX_COST)
    pricing_mode: str = Field(default="per_person", pattern="^(per_person|split_total)$")
    participant_ids: List[int] = Field(default_factory=list)


class ExpenseIn(BaseModel):
    category: str = Field(..., pattern="^(court|shuttle|parking|snack|drink|other)$")
    title: str = Field(..., min_length=1, max_length=120)
    split_type: str = Field(..., pattern="^(equal_split|parking|itemized)$")
    payer_id: Optional[int] = None
    total_amount: int = Field(default=0, ge=0, le=MAX_COST)
    parking_mode: Optional[str] = Field(default=None, pattern="^(separate_payer|included_in_court)$")
    unit_fee: int = Field(default=5000, ge=0, le=MAX_COST)
    participant_ids: List[int] = Field(default_factory=list)
    items: List[ExpenseItemIn] = Field(default_factory=list)
    base_updated_at: Optional[str] = None


class SettlementToggle(BaseModel):
    is_paid: bool
    paid_at: Optional[str] = None  # older apps send it; the server's own clock is what is kept (A56)
    # 8.1: what the fund holder actually received, when it differs from the amount.
    received: Optional[int] = Field(default=None, ge=0, le=100_000_000)
    # 19/12/2026 (R3): taking a mark back says why: not_arrived / wrong_person / other (+ note).
    reason: Optional[str] = Field(default=None, max_length=20)
    note: Optional[str] = Field(default=None, max_length=120)
    # 21/12/2026 (DN2): the phone that marked it a moment ago takes it back, no reason needed.
    undo: bool = False


class SettlementsPaidIn(BaseModel):
    """Mark several unpaid transfers (one person to one person, across sessions) as paid."""

    settlement_ids: List[int] = Field(..., min_length=1, max_length=200)


class GroupCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    # Đợt 3 (PB1): the sport the group mostly plays; ignored while multi_sport is off.
    sport: Literal["badminton", "pickleball"] = "badminton"
    # Referral code from a ?ref= link shared by another group (optional, never required).
    ref: Optional[str] = Field(default=None, max_length=16)
    # Where that ?ref= link was opened from (pay page, QR picture, recap cards…), for the stats.
    ref_src: Optional[str] = Field(default=None, max_length=16)
    # Tiềm năng (20/12/2026): how the maker reached the app, remembered on the phone — "owner" =
    # the site owner's invite link (/?moi=<invite>), "page" = a public page of another group.
    came: Optional[Literal["owner", "page"]] = None
    invite: Optional[str] = Field(default=None, max_length=16)


class GroupJoin(BaseModel):
    code: str = Field(..., min_length=4, max_length=20)


class DeviceRoleIn(BaseModel):
    """Đồng host (Đợt 5.3): give an approved device the owner's rights, or take them back.
    Promoting makes a Phó nhóm, not the Trưởng nhóm."""

    role: Literal["owner", "member"]


class MemberCostsIn(BaseModel):
    """L4: may member phones write and edit the costs of an evening (before "Chốt")."""

    on: bool


class LeaderOfferIn(BaseModel):
    """Mẫu V6: offer Trưởng nhóm to one phone; `after` = what the giver becomes once it is taken."""

    device_key: str = Field(..., min_length=4, max_length=40)
    after: Literal["owner", "member", "leave"] = "owner"


class LeaderTransferIn(BaseModel):
    """Hand Trưởng nhóm to another owner device of this group. The owner code changes."""

    device_key: str = Field(..., min_length=4, max_length=40)


class GroupRequestIn(BaseModel):
    code: str = Field(..., min_length=4, max_length=20)
    display_name: str = Field(..., min_length=1, max_length=40)


class MonetizationEventIn(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=40)
    target_id: str = Field(default="", max_length=80)


class TipConfigIn(BaseModel):
    enabled: bool = True
    bank_id: str = Field(default="", max_length=20)
    account_no: str = Field(default="", max_length=30)
    account_name: str = Field(default="", max_length=80)
    title: str = Field(default="", max_length=80)
    subtitle: str = Field(default="", max_length=300)
    amounts: List[int] = Field(default_factory=list, max_length=6)
    note_prefix: str = Field(default="", max_length=50)


class SponsorConfigIn(BaseModel):
    enabled: bool = True
    badge: str = Field(default="", max_length=24)
    title: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=200)
    cta_text: str = Field(default="", max_length=30)
    url: str = Field(default="", max_length=500)
    promo_code: str = Field(default="", max_length=30)
    active_until: str = Field(default="", max_length=10)


class AdPackageIn(BaseModel):
    id: str = Field(default="", max_length=40)
    name: str = Field(default="", max_length=40)
    price: int = Field(default=0, ge=0, le=100_000_000)
    days: int = Field(default=30, ge=0, le=366)
    description: str = Field(default="", max_length=100)


class AdvertiseConfigIn(BaseModel):
    enabled: bool = True
    title: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=300)
    contact_url: str = Field(default="", max_length=500)
    contact_label: str = Field(default="", max_length=30)
    note_prefix: str = Field(default="", max_length=30)
    packages: List[AdPackageIn] = Field(default_factory=list, max_length=MAX_AD_PACKAGES)


class ProPromoIn(BaseModel):
    """A PRO discount for an occasion (Đợt 5.8)."""

    title: str = Field(default="", max_length=60)
    percent: int = Field(default=0, ge=0, le=90)
    starts_on: str = Field(default="", max_length=10)
    ends_on: str = Field(default="", max_length=10)


class PartnerOfferIn(BaseModel):
    """A partner's offer, shown to owners of free groups as a notice labelled "Đối tác"."""

    id: str = Field(default="", max_length=40)
    enabled: bool = True
    name: str = Field(default="", max_length=40)
    title: str = Field(default="", max_length=80)
    body: str = Field(default="", max_length=160)
    url: str = Field(default="", max_length=500)
    code: str = Field(default="", max_length=30)
    starts_on: str = Field(default="", max_length=10)
    ends_on: str = Field(default="", max_length=10)


class ProConfigIn(BaseModel):
    enabled: bool = True
    title: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=300)
    price_month: int = Field(default=0, ge=0, le=100_000_000)
    price_year: int = Field(default=0, ge=0, le=100_000_000)
    note_prefix: str = Field(default="", max_length=20)
    trial_days: int = Field(default=14, ge=0, le=60)
    referral_days: int = Field(default=30, ge=0, le=365)
    # Đợt 5.6: both groups get referral_days of PRO once the invited group plays this many
    # real evenings (≥ 4 players, money spent, entered on different days). 0 = off.
    referral_gift_sessions: int = Field(default=3, ge=0, le=20)
    fund_pro_only: bool = False
    deposit_pro_only: bool = True
    autopay_pro_only: bool = False
    # Giải mở có lệ phí: free registrations per tournament (0 = no limit) and the one-off
    # unlock price. Missing here before, so every admin save reset them to the defaults.
    tour_free_entries: int = Field(default=24, ge=0, le=512)
    tour_price: int = Field(default=199_000, ge=0, le=100_000_000)
    promos: List[ProPromoIn] = Field(default_factory=list, max_length=6)
    # Owner-only PRO suggestions at 25 evenings / after 3 sheets in a row with a no-show.
    nudges: bool = True


class ProRequestIn(BaseModel):
    plan_id: Literal["month", "year"]
    contact: str = Field(default="", max_length=80)


class ProActivateIn(BaseModel):
    # Which group: from a PRO request card (group_id) or typed by the admin (invite_code).
    group_id: Optional[int] = None
    invite_code: str = Field(default="", max_length=20)
    # Days to add (30 / 365 ...); 0 turns PRO off for the group.
    days: int = Field(..., ge=0, le=800)
    # When activating from a request card, that request is marked done.
    request_id: Optional[int] = None


class SocialConfigIn(BaseModel):
    tiktok_url: str = Field(default="", max_length=500)
    facebook_url: str = Field(default="", max_length=500)
    youtube_url: str = Field(default="", max_length=500)


class AdvisorConfigIn(BaseModel):
    enabled: bool = True
    link_template: str = Field(default="", max_length=400)


class AutopayHookIn(BaseModel):
    """Link a receiving member's bank (through SePay) for automatic paid marks."""

    member_id: int = Field(..., ge=1)


class SiteConfigIn(BaseModel):
    """google_verification: the <meta> tag (or its content) from Search Console's HTML-tag method."""

    google_verification: str = Field(default="", max_length=400)


class TrainingVideoIn(BaseModel):
    tiktok: str = Field(default="", max_length=500)
    youtube: str = Field(default="", max_length=500)


class TrainingConfigIn(BaseModel):
    """Góc tập luyện: on/off and the owner's chosen video per drill id (empty = a search link)."""

    enabled: bool = True
    videos: Dict[str, TrainingVideoIn] = Field(default_factory=dict, max_length=60)


class AdvisorRacketIn(BaseModel):
    """Answers from the racket advisor; unknown values fall back to sensible defaults."""

    level: str = Field(default="", max_length=20)
    style: str = Field(default="", max_length=20)
    format: str = Field(default="", max_length=20)
    budget: str = Field(default="", max_length=20)
    strength: str = Field(default="", max_length=20)
    pain: bool = False
    brand: str = Field(default="", max_length=20)


class AdvisorGearIn(BaseModel):
    """Answers for the shoes / strings / shuttles advisor; unknown values use defaults."""

    kind: Literal["shoes", "strings", "shuttles"]
    foot: str = Field(default="", max_length=20)
    priority: str = Field(default="", max_length=20)
    budget: str = Field(default="", max_length=20)
    feel: str = Field(default="", max_length=20)
    level: str = Field(default="", max_length=20)
    breaks: bool = False
    pain: bool = False
    use: str = Field(default="", max_length=20)
    brand: str = Field(default="", max_length=20)


class AdvisorProductReviewIn(BaseModel):
    """/quan-tri → Tư vấn: approve / reject / retire / send back a proposed product, with edits."""

    action: Literal["approve", "reject", "retire", "wait"]
    edits: Optional[Dict[str, Any]] = None


class AdvisorFeedSettingsIn(BaseModel):
    auto: Optional[bool] = None
    pages: Optional[List[Dict[str, Any]]] = None
    trusted: Optional[List[str]] = None


class AdvisorImageRemoveIn(BaseModel):
    """/quan-tri → Tư vấn → Ảnh sản phẩm: take one photo down (back = put it back)."""

    pkey: str = Field(min_length=3, max_length=200)
    back: bool = False


class AdvisorTikTokLinkIn(BaseModel):
    """/quan-tri → Tư vấn → Link TikTok Shop: one product's link ('' = remove) and the day it
    was made in ACCESSTRADE (empty = today; links stop working 100 days later)."""

    pkey: str = Field(min_length=1, max_length=200)
    url: str = Field(default="", max_length=700)
    made_on: Optional[str] = Field(default=None, max_length=10)


class AdvisorTikTokDecisionIn(BaseModel):
    """/quan-tri → Link TikTok Shop → hàng chờ: the site owner's one tap on a listing the app found."""

    action: Literal["approve", "reject", "keep"]
    trust_shop: bool = False


class AdvisorTikTokShopIn(BaseModel):
    """/quan-tri → Link TikTok Shop (mẫu HT1): one answer for a whole TikTok shop."""

    shop: str = Field(min_length=1, max_length=120)
    action: Literal["trust", "block", "undo"]


class AdvisorTikTokSettingsIn(BaseModel):
    search: Optional[bool] = None
    trusted_shops: Optional[List[str]] = Field(default=None, max_length=100)


class AdvisorImageBrandIn(BaseModel):
    """A brand asks us to stop using its photos (off) / allows them again."""

    brand: str = Field(min_length=1, max_length=40)
    off: bool = True


class BankOfferConfigIn(BaseModel):
    enabled: bool = True
    bank_name: str = Field(default="", max_length=40)
    title: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=200)
    bonus_text: str = Field(default="", max_length=60)
    ref_code: str = Field(default="", max_length=30)
    cta_text: str = Field(default="", max_length=30)
    url: str = Field(default="", max_length=500)


class AdRequestIn(BaseModel):
    shop_name: str = Field(..., min_length=2, max_length=80)
    contact: str = Field(..., min_length=6, max_length=80)
    package_id: str = Field(default="", max_length=40)
    message: str = Field(default="", max_length=300)
    website: str = Field(default="", max_length=200)  # honeypot: humans never see this field


class AdRequestStatusIn(BaseModel):
    status: Literal["new", "contacted", "done", "rejected"]
    # Last day of the banner switched on from this order (Đợt 6.4: "Đang chạy" while it lasts).
    sponsor_until: Optional[str] = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")


class AffiliateItemIn(BaseModel):
    id: str = Field(default="", max_length=40)
    enabled: bool = True
    category_tag: str = Field(default="", max_length=40)
    title: str = Field(default="", max_length=80)
    subtitle: str = Field(default="", max_length=120)
    badge: str = Field(default="", max_length=24)
    price_hint: str = Field(default="", max_length=30)
    cta_text: str = Field(default="", max_length=30)
    url: str = Field(default="", max_length=500)
    image_url: str = Field(default="", max_length=500)


class MonetizationConfigIn(BaseModel):
    # Every section is optional: the admin page saves one section at a time (Đợt 6.3) and a
    # section left out keeps its stored value.
    tip: Optional[TipConfigIn] = None
    sponsor: Optional[SponsorConfigIn] = None
    affiliates: Optional[List[AffiliateItemIn]] = Field(default=None, max_length=MAX_AFFILIATES)
    advertise: Optional[AdvertiseConfigIn] = None
    social: Optional[SocialConfigIn] = None
    bank_offer: Optional[BankOfferConfigIn] = None
    pro: Optional[ProConfigIn] = None
    advisor: Optional[AdvisorConfigIn] = None
    training: Optional[TrainingConfigIn] = None
    site: Optional[SiteConfigIn] = None
    features: Optional["FeaturesConfigIn"] = None
    partners: Optional[List[PartnerOfferIn]] = Field(default=None, max_length=6)


class PushKeysIn(BaseModel):
    p256dh: str = Field(..., min_length=20, max_length=200)
    auth: str = Field(..., min_length=8, max_length=100)


class PushSubscribeIn(BaseModel):
    """Đợt 8.5: this phone wants "Đến lượt bạn" pushed for member_id (the name it chose).
    topic "stock" (15/12/2026): it wants the "kho cầu sắp hết" reminders instead / as well."""

    member_id: int
    endpoint: str = Field(..., min_length=10, max_length=1000)
    keys: PushKeysIn
    topic: Literal["turn", "stock", "fund", "all"] = "turn"


class OpenTourPushIn(BaseModel):
    """A player of an open tournament wants "Mời bạn vào sân" / "Sắp tới trận" pushed."""

    endpoint: str = Field(..., min_length=10, max_length=1000)
    keys: PushKeysIn


class PushEndpointIn(BaseModel):
    endpoint: str = Field(default="", max_length=1000)
    topic: Literal["turn", "stock", "fund", "all"] = "turn"


class LeagueJoinIn(BaseModel):
    """Đợt 9: the host puts the group on (or takes it off) the public board between groups."""

    on: bool


class FeaturesConfigIn(BaseModel):
    """Built but off until the owner has checked them (each defaults to off)."""

    bank_deeplink: bool = False
    prize_draw: bool = False
    shuttle_redeem_orders: bool = False
    open_discovery: bool = False
    host_login: bool = False
    autopay: bool = False
    tiktok_shop: bool = False  # 19/12/2026: "Xem trên TikTok Shop" (api/tiktok_links.py)
    group_buy: bool = False  # Đợt 2 (19/12/2026): Mua chung cầu theo thùng (api/routes_group_buy.py)
    open_tour_fees: bool = False  # Soát tiền 20/12/2026 (D17): giải mở thu lệ phí qua app, chờ luật sư
    advisor_feed: bool = False  # rà 20/12/2026: Tư vấn tự cập nhật (đọc trang, Gemini) chưa chạy thật
    advisor_images: bool = False  # ảnh sản phẩm chép từ trang hãng (bản quyền của hãng)
    market_report: bool = False  # báo cáo thị trường ẩn danh, chờ luật sư
    passport: bool = False  # Hộ chiếu trình độ
    challenge: bool = False  # Thử thách tháng (khuyến mại có thưởng)
    referral_gift: bool = False  # quà PRO khi mời nhóm khác
    shuttle_points: bool = False  # thẻ Tích cầu
    khai_xuan_pro: bool = False  # tháng PRO tặng mùa Khai xuân
    court_partners: bool = False  # đợt 3: sân đối tác đăng giờ trống, chờ đăng ký sàn TMĐT
    multi_sport: bool = False  # đợt 3: pickleball
    shop_partners: bool = False  # đợt 3: shop đối tác + KiotViet
    partner_pages: bool = False  # đợt 3: trang nhà phân phối / nhà tài trợ
    company_plan: bool = False  # đợt 3: gói doanh nghiệp, chờ xuất hoá đơn
    support_chat: bool = False  # Hỏi Bông (22/12/2026)
    bong_pet: bool = False  # Bông dạo chơi (22/12/2026)
    voice_server: bool = False  # nhập điểm bằng giọng nói qua máy chủ (22/12/2026)
    deeplink_template: str = Field(default="", max_length=300)


MonetizationConfigIn.model_rebuild()


class MatchIn(BaseModel):
    """A finished match from the scoreboard: 1 or 2 group members per side and every game's score."""

    side_a: List[int] = Field(..., min_length=1, max_length=2)
    side_b: List[int] = Field(..., min_length=1, max_length=2)
    set_scores: List[List[int]] = Field(..., min_length=1, max_length=5)
    # Typed in by hand after the evening: the day it was played (empty = now).
    played_on: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    # Points per game on the scoreboard (11 / 15 / 21; 0 = unknown). Not stored: it only
    # tells a game "tied at the last point" apart from a normal close finish (Đợt 5.7).
    points: int = Field(default=0, ge=0, le=40)
    # Giao hữu: kept in the history, never moves anyone's Elo, wins or streaks.
    friendly: bool = False
    # Đợt 3 (PB3): which sport; pickleball needs the multi_sport switch and the group to play it.
    sport: Literal["badminton", "pickleball"] = "badminton"


class PairingIn(BaseModel):
    """Plan the next round of an evening: who is here, how many courts, what already happened."""

    player_ids: List[int] = Field(..., min_length=2, max_length=40)
    courts: int = Field(default=1, ge=1, le=8)
    mode: Literal["doubles", "singles"] = "doubles"
    sat_out: Dict[int, int] = Field(default_factory=dict, max_length=60)
    played: Dict[int, int] = Field(default_factory=dict, max_length=60)
    partners: List[List[int]] = Field(default_factory=list, max_length=400)
    seed: Optional[int] = Field(default=None, ge=0, le=2_147_483_647)
    sport: Literal["badminton", "pickleball"] = "badminton"


class SignupIn(BaseModel):
    """An upcoming session people can sign up for through a public link."""

    title: str = Field(..., min_length=1, max_length=120)
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")
    end_time: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")  # needs `time`; past midnight is fine
    venue: str = Field(default="", max_length=120)
    slots: int = Field(default=0, ge=0, le=200)
    guest_fee: int = Field(default=0, ge=0, le=10_000_000)
    note: str = Field(default="", max_length=300)
    repeat_weekly: bool = False
    # Cọc giữ chỗ (PRO): amount per place, paid by VietQR to deposit_member_id.
    deposit: int = Field(default=0, ge=0, le=5_000_000)
    deposit_member_id: Optional[int] = None
    # Không khí nhóm: helps newcomers dare to come (level + a few known tags).
    level: Literal["", "any", "new", "mid", "good"] = ""
    tags: List[str] = Field(default_factory=list, max_length=8)
    # Tuyển vãng lai: giá nam (guest_fee) / nữ, trình cần tuyển, số sân, tiền gồm gì, loại cầu.
    fee_female: int = Field(default=0, ge=0, le=10_000_000)  # 0 = same as guest_fee
    level_min: LevelCode = ""
    level_max: LevelCode = ""
    courts: int = Field(default=0, ge=0, le=20)
    # Hạn báo bận (Đợt 4.1): hours before the start; giving the place up later counts as late.
    cancel_hours: int = Field(default=6, ge=1, le=72)
    # "Bùng 2 lần thì phải cọc" (Đợt 4.2): 0 = everyone pays the deposit (as before);
    # N = only players with N or more late cancels / no-shows in 90 days.
    deposit_strikes: int = Field(default=0, ge=0, le=5)
    includes: str = Field(default="", max_length=80)
    shuttle: str = Field(default="", max_length=60)
    # Đợt 8.10: the calculator inputs when the price came from "Tính giá mỗi người".
    price_plan: Optional[Dict[str, float]] = None
    # Đợt 3 (SS1): the partner court picked under "Sân / địa chỉ" (court_partners on).
    partner_id: Optional[int] = Field(default=None, ge=1)


class SignupUpdate(BaseModel):
    status: Optional[Literal["open", "closed"]] = None
    slots: Optional[int] = Field(default=None, ge=0, le=200)
    repeat_weekly: Optional[bool] = None
    deposit: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    deposit_member_id: Optional[int] = None
    level: Optional[Literal["", "any", "new", "mid", "good"]] = None
    tags: Optional[List[str]] = Field(default=None, max_length=8)
    guest_fee: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    fee_female: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    level_min: Optional[LevelCode] = None
    level_max: Optional[LevelCode] = None
    courts: Optional[int] = Field(default=None, ge=0, le=20)
    includes: Optional[str] = Field(default=None, max_length=80)
    shuttle: Optional[str] = Field(default=None, max_length=60)
    cancel_hours: Optional[int] = Field(default=None, ge=1, le=72)
    deposit_strikes: Optional[int] = Field(default=None, ge=0, le=5)
    partner_id: Optional[int] = Field(default=None, ge=0)  # 0 = not linked to a partner court


class SignupPaidIn(BaseModel):
    paid: bool = True


class SignupEntryIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    # Random id the browser keeps, so the same phone can cancel its own entry.
    device_key: str = Field(default="", max_length=64)
    # Chosen by the player: shown to the organiser only (who is off the wanted level).
    gender: Gender = ""
    level: LevelCode = ""
    # Đợt 8.10: friends coming along (names may be blank: "Bạn của <tên>"). One seat each.
    companions: List[str] = Field(default_factory=list, max_length=3)
    # Đợt 2: send the logged-in player's Hộ chiếu trình độ to this group's host (their choice).
    passport: bool = False


class SignupCancelIn(BaseModel):
    device_key: str = Field(..., min_length=8, max_length=64)


class SignupMineIn(BaseModel):
    device_key: str = Field(default="", max_length=64)


class SignupNoShowIn(BaseModel):
    no_show: bool = True


class MarkRemoveIn(BaseModel):
    note: str = Field(default="", max_length=120)


class FundEntryIn(BaseModel):
    member_id: int
    kind: Literal["deposit", "withdraw"] = "deposit"
    amount: int = Field(..., gt=0, le=100_000_000)
    entry_date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    note: str = Field(default="", max_length=120)


class FundShareIn(BaseModel):
    reset: bool = False  # a new link: the old one stops working and everyone picks again


class FundPickIn(BaseModel):
    member_id: int
    device_key: str = Field(..., min_length=16, max_length=64)


class FundPaidIn(BaseModel):
    device_key: str = Field(..., min_length=16, max_length=64)
    amount: int = Field(..., ge=1_000, le=50_000_000)


class PayClaimIn(BaseModel):
    from_member_id: int
    to_member_id: int
    device_key: str = Field(..., min_length=16, max_length=64)


class PayPromiseIn(BaseModel):
    from_member_id: int
    to_member_id: int
    due_on: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    device_key: str = Field(..., min_length=16, max_length=64)


class PayReportIn(BaseModel):
    # wrong_account: the account is not the person's; unknown: "I am not in this group";
    # scam: looks like a scam; other.
    reason: Literal["wrong_account", "unknown", "scam", "other"] = "other"


class FundDeviceIn(BaseModel):
    device_key: str = Field(..., min_length=16, max_length=64)


class FundClaimConfirmIn(BaseModel):
    amount: Optional[int] = Field(default=None, ge=1_000, le=50_000_000)


class FundDisputeIn(BaseModel):
    """18/12/2026 (mẫu Q3): "Không đúng" — what the person really sent (0 = not yet) and a note."""

    amount: int = Field(..., ge=0, le=100_000_000)
    note: str = Field(default="", max_length=160)


class FundPublicDisputeIn(FundDisputeIn):
    device_key: str = Field(..., min_length=16, max_length=64)


class FundFixIn(BaseModel):
    """Mẫu Q1 "Sửa thành …": the amount the person said (omitted = theirs); 0 removes the entry."""

    amount: Optional[int] = Field(default=None, ge=0, le=100_000_000)


class FundReplyIn(BaseModel):
    note: str = Field(..., min_length=1, max_length=160)


class ShuttleBatchIn(BaseModel):
    """Tubes of shuttles bought for the group; payer_id is paid back per shuttle used."""

    bought_on: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    brand: str = Field(default="", max_length=60)
    tubes: int = Field(..., ge=1, le=100)
    per_tube: int = Field(default=12, ge=1, le=50)
    price_per_tube: int = Field(..., ge=0, le=5_000_000)
    payer_id: int
    # 18/12/2026: shuttles already taken from these tubes before they were recorded.
    # With used_session_id they are charged to that evening (paid back to payer_id);
    # without, they leave the stock uncharged (practice, lent, broken).
    used_before: int = Field(default=0, ge=0, le=5000)
    used_session_id: Optional[int] = None


class ShuttleCloseIn(BaseModel):
    closed: bool = True


class ShuttlePickIn(BaseModel):
    """Shuttles taken for a session: one kind (`brand`, oldest tube of that kind first)
    or one tube (`batch_id`). A pick may set either; both may appear in one request."""

    brand: str = Field(default="", max_length=60)
    batch_id: Optional[int] = None
    count: int = Field(..., ge=0, le=300)


class SessionShuttlesIn(BaseModel):
    """Shuttles from the stock this session used (0 = none). Without `picks` the oldest tube
    goes first; with `picks` each pick is one kind or one tube and `count` must be their sum."""

    count: int = Field(..., ge=0, le=300)
    picks: Optional[List[ShuttlePickIn]] = Field(default=None, max_length=12)
    base_updated_at: Optional[str] = None


class ShuttleBatchEditIn(BaseModel):
    """Change one purchase. None leaves the stored value alone. Who paid, how many tubes
    and the price are the host's; the name, the date and how many are left are any phone."""

    brand: Optional[str] = Field(default=None, max_length=60)
    bought_on: Optional[str] = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    payer_id: Optional[int] = None
    tubes: Optional[int] = Field(default=None, ge=1, le=100)
    per_tube: Optional[int] = Field(default=None, ge=1, le=50)
    price_per_tube: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    remaining: Optional[int] = Field(default=None, ge=0, le=5000)


class FundSettingsIn(BaseModel):
    holder_member_id: Optional[int] = None
    monthly_amount: int = Field(default=0, ge=0, le=100_000_000)


class TournamentIn(BaseModel):
    title: str = Field(default="", max_length=80)
    mode: Literal["doubles", "singles"] = "doubles"
    member_ids: List[int] = Field(..., min_length=3, max_length=32)
    # Optional hand-made teams (lists of member ids); otherwise balanced from the Elo.
    teams: Optional[List[List[int]]] = Field(default=None, max_length=16)
    points: Literal[11, 15, 21] = 21
    with_final: bool = True  # round-robin: final between the top two
    save_elo: bool = True
    format: Literal["round_robin", "knockout"] = "round_robin"
    third_place: bool = False  # knockout: semi-final losers play for third


class TournamentScoreIn(BaseModel):
    score_a: int = Field(..., ge=0, le=60)
    score_b: int = Field(..., ge=0, le=60)


# ---------- Giải mở có lệ phí ----------


class OpenTourEventIn(BaseModel):
    id: Optional[int] = None  # set when editing an existing event
    name: str = Field(..., min_length=1, max_length=40)
    kind: Literal["doubles", "singles"] = "doubles"
    fee: int = Field(default=0, ge=0, le=10_000_000)
    max_entries: int = Field(default=0, ge=0, le=64)


class OpenTourSponsorIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    url: str = Field(default="", max_length=300)
    note: str = Field(default="", max_length=80)


class OpenTourIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(default="", pattern=r"^(\d{2}:\d{2})?$")
    venue: str = Field(default="", max_length=120)
    reg_deadline: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    note: str = Field(default="", max_length=500)
    receiver_member_id: Optional[int] = None
    points: Literal[11, 15, 21] = 21
    third_place: bool = False
    events: List[OpenTourEventIn] = Field(..., min_length=1, max_length=8)
    courts: int = Field(default=0, ge=0, le=20)  # 0 = no court schedule
    match_minutes: int = Field(default=20, ge=5, le=90)
    sponsors: List[OpenTourSponsorIn] = Field(default_factory=list, max_length=6)


class OpenTourUpdate(BaseModel):
    status: Optional[Literal["open", "closed", "finished"]] = None
    courts: Optional[int] = Field(default=None, ge=0, le=20)
    match_minutes: Optional[int] = Field(default=None, ge=5, le=90)


class OpenTourEntryIn(BaseModel):
    """A registration from the public link (device_key lets that phone withdraw it)."""

    event_id: int
    player1: str = Field(..., min_length=1, max_length=40)
    player2: str = Field(default="", max_length=40)
    club: str = Field(default="", max_length=40)
    contact: str = Field(default="", max_length=40)
    device_key: str = Field(default="", max_length=64)


class OpenTourEntryEdit(BaseModel):
    player1: Optional[str] = Field(default=None, min_length=1, max_length=40)
    player2: Optional[str] = Field(default=None, max_length=40)
    club: Optional[str] = Field(default=None, max_length=40)
    contact: Optional[str] = Field(default=None, max_length=40)
    seed: Optional[int] = Field(default=None, ge=0, le=64)  # 0 clears the seed


class OpenTourDrawIn(BaseModel):
    only_paid: bool = True
    format: Literal["knockout", "groups"] = "knockout"
    groups: int = Field(default=0, ge=0, le=16)  # 0 = about 4 teams a group
    advance: int = Field(default=2, ge=1, le=2)  # teams out of each group into the knockout


class OpenTourRefLinkIn(BaseModel):
    rotate: bool = False  # a new link: the old one stops working


class OpenTourCallIn(BaseModel):
    court: int = Field(..., ge=1, le=20)
    referee: str = Field(default="", max_length=60)
    device_key: str = Field(..., min_length=8, max_length=64)
    move: bool = False  # the match is already on a court: move it (else 409, two referees called it)


class OpenTourUncallIn(BaseModel):
    device_key: str = Field(..., min_length=8, max_length=64)


class OpenTourRefScoreIn(BaseModel):
    score_a: int = Field(..., ge=0, le=60)
    score_b: int = Field(..., ge=0, le=60)
    referee: str = Field(default="", max_length=60)
    device_key: str = Field(..., min_length=8, max_length=64)


class OpenTourUnlockIn(BaseModel):
    unlocked: bool = True
    request_id: Optional[int] = None


class GroupDeleteIn(BaseModel):
    confirm_name: str
