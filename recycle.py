"""Khám phá → Tái chế (19/12/2026, chủ web duyệt mẫu T1–T2). Pure data and helpers.

Ideas for a broken racket, old shuttles, empty tubes and snapped strings, each with what it
needs, three short steps, a safety line where it matters (Bông says it on the page) and chosen
TikTok videos plus a search (the same links as Góc tập luyện). Nothing is sold here: no shop
link, no affiliate. `short` + `tint` are the picture card (25/12/2026, mẫu TC1–TC2).

25/12/2026 (the owner opened the videos: some had nothing from badminton in them): an idea is
here only when somebody really made it from badminton things and we LOOKED at the video, frame
by frame; the three steps say what the first video does. No such video = no idea (the plant pot,
the plant hanger and the plain braided bracelet went away for that).
"""

from datetime import date
from typing import Any, Dict, List

from training import search_links, videos_for

MATERIALS = [
    ("all", "Tất cả"),
    ("racket", "Vợt gãy"),
    ("shuttle", "Quả cầu cũ"),
    ("tube", "Ống cầu"),
    ("string", "Cước đứt"),
]
MATERIAL_NAMES = dict(MATERIALS)

# searches: (label, words for TikTok on a computer, words for YouTube on a phone). Only words whose
# results are about reusing badminton things; an idea without such words has no search button.
# youtube: one exact video, when TikTok has too few.
CARBON = "Khung vợt là sợi carbon: cưa ngoài trời, đeo khẩu trang và găng tay, lau sạch bụi nha. Các bé đừng tự cưa."

IDEAS: List[Dict[str, Any]] = [
    {
        "id": "tree",
        "short": "Cây thông từ quả cầu cũ",
        "tint": "leaf",
        "material": "shuttle",
        "icon": "recycle-tree",
        "title": "Cây thông Noel từ quả cầu cũ",
        "time": "1 giờ",
        "needs": "8–10 quả cầu, súng bắn keo, hoa hoặc nơ nhỏ, đèn LED pin",
        "season": ((11, 15), (12, 31)),
        "steps": [
            "Cắt dọc một quả cầu rồi trải lông ra như cái quạt.",
            "Quấn từng dải quanh một quả cầu còn nguyên, dán keo, xếp thành nhiều tầng từ dưới lên.",
            "Đính hoa, nơ nhỏ hay dây đèn LED cho ra cây thông.",
        ],
        "safety": "Keo nóng lắm nha, bé nào làm thì rủ người lớn theo. Chỉ dùng đèn LED, lông cầu dễ cháy.",
        "searches": [("Tìm thêm", "cây thông noel từ quả cầu lông cũ", "shuttlecock christmas tree diy")],
    },
    {
        "id": "keychain",
        "short": "Móc khoá vợt gãy",
        "tint": "peach",
        "material": "racket",
        "icon": "recycle-keychain",
        "title": "Móc khoá từ khung vợt gãy",
        "time": "30 phút",
        "needs": "cưa sắt, giấy nhám, khoen móc khoá",
        "steps": [
            "Cắt bỏ cước, cưa khung thành đoạn mình thích. Khớp chữ T là đẹp nhất.",
            "Mài nhẵn hai đầu bằng giấy nhám.",
            "Xỏ khoen vào lỗ cước có sẵn trên khung.",
        ],
        "safety": CARBON,
        "searches": [("Tìm thêm", "tái chế vợt cầu lông gãy móc khoá", "tái chế vợt cầu lông gãy móc khóa")],
    },
    {
        "id": "frame",
        "short": "Tranh từ vợt gãy",
        "tint": "leaf",
        "material": "racket",
        "icon": "recycle-frame",
        "title": "Tranh kỷ niệm từ vợt gãy",
        "time": "1 giờ",
        "needs": "khung tranh sâu, cưa sắt, keo dán, đèn LED pin",
        "steps": [
            "Cưa khung vợt thành từng đoạn, giữ lại khớp chữ T và đoạn có tên vợt.",
            "Xếp các đoạn vào khung tranh, thêm vài cọng lông cầu, vừa ý rồi mới dán.",
            "Gắn đèn LED quanh mép, ghi ngày vợt gãy hay tên giải.",
        ],
        "safety": CARBON,
        "searches": [("Tìm thêm", "làm tranh từ vợt cầu lông gãy", "old badminton racket diy craft")],
    },
    {
        "id": "crochet",
        "short": "Quả cầu mặc áo len",
        "tint": "lilac",
        "material": "shuttle",
        "icon": "recycle-yarn",
        "title": "Móc khoá len trên quả cầu cũ",
        "time": "1 giờ",
        "needs": "len, kim móc, kéo, khoen móc khoá",
        "steps": [
            "Cắt hết lông, chỉ giữ đế cầu và các cọng lông.",
            "Kéo len qua từng lỗ giữa các cọng, móc một vòng quanh miệng cầu.",
            "Đổi màu len cho từng vòng, xong thì gắn khoen.",
        ],
        "searches": [("Tìm thêm", "móc khoá từ quả cầu lông bỏ đi", "broken shuttlecock keychain diy")],
    },
    {
        "id": "lights",
        "short": "Đèn lồng quả cầu",
        "tint": "sun",
        "material": "shuttle",
        "icon": "recycle-lamp",
        "title": "Đèn lồng từ quả cầu cũ",
        "time": "45 phút",
        "needs": "4–5 quả cầu, súng bắn keo, đèn LED pin, dây treo",
        "steps": [
            "Rút lông của vài quả cầu hỏng, cắt lấy phần cánh.",
            "Dán từng cánh quanh một quả cầu còn nguyên, lớp này xen lớp kia như cánh hoa.",
            "Luồn đèn LED vào trong, buộc dây treo, thêm tua cho đẹp.",
        ],
        "safety": "Chỉ dùng đèn LED không nóng thôi nha, lông cầu dễ cháy lắm.",
        "searches": [("Tìm thêm", "làm đèn từ quả cầu lông", "đèn làm từ quả cầu lông")],
    },
    {
        "id": "cork",
        "short": "Tranh từ đế cầu",
        "tint": "peach",
        "material": "shuttle",
        "icon": "recycle-cork",
        "title": "Tranh ghép từ đế cầu cũ",
        "time": "2–3 giờ",
        "needs": "50–100 quả cầu, khung ảnh hoặc tấm ván, kéo, keo dán",
        "steps": [
            "Cắt hết lông, giữ lại đế cầu. Lông để dành làm hoa.",
            "Dán đế sát nhau cho kín khung, mặt có tem màu quay lên.",
            "Thêm hoa bằng lông cầu, hay gắn luôn cây vợt gãy ở giữa.",
        ],
        "searches": [("Tìm thêm", "làm gì với quả cầu lông cũ", "used shuttlecock craft wall hanging")],
    },
    {
        "id": "rack",
        "short": "Giá để vợt từ ống cầu",
        "tint": "sky",
        "material": "tube",
        "icon": "recycle-rack",
        "title": "Giá để vợt từ ống cầu",
        "time": "45 phút",
        "needs": "6–7 ống cầu, cưa nhỏ hoặc dao rọc, súng bắn keo",
        "steps": [
            "Kẻ vạch cách nhau 2 cm trên hai ống, cưa rãnh vừa cho thân vợt lọt vào.",
            "Dựng hai ống làm chân, gác một ống có rãnh ở trên, một ống ở dưới.",
            "Đặt thử vợt vào cho thẳng rồi mới bắn keo các chỗ nối.",
        ],
        "searches": [("Tìm thêm", "giá để vợt làm từ ống cầu lông", "badminton shuttle box reuse ideas")],
    },
    {
        "id": "feeder",
        "short": "Máng thả cầu để tập",
        "tint": "mint",
        "material": "tube",
        "icon": "recycle-feeder",
        "title": "Máng thả cầu để tập từ ống cầu",
        "time": "15 phút",
        "needs": "2 ống cầu, băng keo, kéo",
        "steps": [
            "Nối hai ống lại cho dài, quấn băng keo cho chắc.",
            "Khoét nửa thành ống ở đầu dưới, vừa đủ thò tay rút một quả.",
            "Xếp đầy cầu vào. Người thả rút từng quả ném cho bạn tập, khỏi cúi nhặt.",
        ],
        "youtube": "https://www.youtube.com/watch?v=UUvhB12lvu4",
        "searches": [],
    },
    {
        "id": "bracelet",
        "short": "Vòng tay cước và hạt",
        "tint": "pink",
        "material": "string",
        "icon": "recycle-bracelet",
        "title": "Vòng tay xỏ hạt từ cước đứt",
        "time": "20 phút",
        "needs": "cước đứt, hạt cườm, kéo",
        "steps": [
            "Gỡ cước khỏi vợt, cắt một đoạn dài gấp đôi vòng cổ tay.",
            "Xỏ hạt cườm vào, chừa hai đầu để thắt.",
            "Cước trơn nên thắt nút hai ba lần thật chặt, rồi cắt đầu thừa.",
        ],
        "searches": [],
    },
    {
        "id": "scrap",
        "short": "Cước vụn đan vợt",
        "tint": "lilac",
        "material": "string",
        "icon": "recycle-scrap",
        "title": "Gom cước vụn đan một mặt vợt",
        "time": "Gom dần",
        "needs": "khoảng 10 cuộn cước vụn, thợ đan quen",
        "steps": [
            "Mỗi lần đan vợt, xin lại đoạn cước thừa rồi cuộn thành cuộn nhỏ.",
            "Đủ khoảng 10 cuộn thì nhờ thợ đan ghép thành một mặt lưới, chỗ nối thắt nút.",
            "Vợt này để tập hay cho người mới mượn, đừng đem đánh giải.",
        ],
        "searches": [],
    },
    {
        "id": "give",
        "short": "Còn đánh được thì tặng",
        "tint": "lilac",
        "material": "",
        "icon": "recycle-heart",
        "kicker": "Còn đánh được",
        "title": "Tặng vợt cũ cho người mới, CLB trẻ em",
        "needs": "",
        "line": "Trước khi cưa, hỏi nhóm có ai cần không",
        "steps": [
            "Vợt còn nguyên khung: thay quấn cán, đan lại cước rẻ là đánh tốt.",
            "Hỏi trong nhóm Zalo, CLB trẻ em hay trường học gần sân.",
            "Vợt đã nứt khung thì đừng tặng — dễ gãy khi đánh; làm đồ kỷ niệm thay.",
        ],
        "searches": [],
    },
]
IDEA_IDS = [i["id"] for i in IDEAS]


def in_season(idea: Dict[str, Any], today: date) -> bool:
    window = idea.get("season")
    if not window:
        return False
    (m1, d1), (m2, d2) = window
    return (m1, d1) <= (today.month, today.day) <= (m2, d2)


def ideas(today: date) -> List[Dict[str, Any]]:
    """Ideas for the page: an idea in season comes first, out of season near the end; 'give' last."""
    out = []
    for idea in IDEAS:
        season = in_season(idea, today)
        material = idea["material"]
        parts = []
        if season:
            parts.append("Mùa này")
        if material:
            parts.append(MATERIAL_NAMES[material])
        if idea.get("time"):
            parts.append(idea["time"])
        out.append(
            {
                "id": idea["id"],
                "material": material,
                "icon": idea["icon"],
                "kicker": idea.get("kicker") or " · ".join(parts),
                "title": idea["title"],
                "short": idea["short"],
                "tint": idea["tint"],
                "time": idea.get("time", ""),
                "needs": [n.strip()[:1].upper() + n.strip()[1:] for n in idea.get("needs", "").split(",") if n.strip()],
                "line": idea.get("line") or (f"Cần: {idea['needs']}" if idea.get("needs") else ""),
                "steps": list(idea["steps"]),
                "safety": idea.get("safety", ""),
                "season": season,
                "videos": videos_for(idea["id"]),
                "searches": [{"label": label, "query": q, **search_links(q, yt)} for label, q, yt in idea["searches"]],
                "youtube": idea.get("youtube", ""),
                "youtube_chosen": bool(idea.get("youtube")),
            }
        )
    seasonal = {i["id"] for i in IDEAS if i.get("season")}
    # In season first; out of season (a Christmas tree in June) near the end; "give" last.
    out.sort(key=lambda i: 0 if i["season"] else 3 if i["id"] == "give" else 2 if i["id"] in seasonal else 1)
    return out


def materials() -> List[Dict[str, str]]:
    return [{"id": k, "name": v} for k, v in MATERIALS]
