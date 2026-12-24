"""Khám phá → Tái chế (19/12/2026, chủ web duyệt mẫu T1–T2). Pure data and helpers.

Ideas for a broken racket, old shuttles, empty tubes and snapped strings, each with what it
needs, three short steps, a safety line where it matters (Bông says it on the page) and chosen
TikTok videos plus a search (the same links as Góc tập luyện). Nothing is sold here: no shop
link, no affiliate. `short` + `tint` are the picture card (25/12/2026, mẫu TC1–TC2).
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

# searches: (label, words) or (label, words for TikTok, words for YouTube) — YouTube finds nothing
# useful for some of the Vietnamese words, so those have their own.
IDEAS: List[Dict[str, Any]] = [
    {
        "id": "tree",
        "short": "Cây thông từ quả cầu cũ",
        "tint": "leaf",
        "material": "shuttle",
        "icon": "recycle-tree",
        "title": "Cây thông Noel từ quả cầu cũ",
        "time": "1 giờ",
        "needs": "30–40 quả cầu, súng bắn keo, nơ, đèn LED nhỏ",
        "season": ((11, 15), (12, 31)),
        "steps": [
            "Xếp một vòng quả cầu, đầu cầu quay vào trong, dán keo thành tầng dưới cùng.",
            "Mỗi tầng trên ít hơn 2–3 quả, dán chồng lên tầng dưới thành hình nón.",
            "Gắn nơ, dây đèn LED nhỏ; ngôi sao giấy trên đỉnh.",
        ],
        "safety": "Keo nóng lắm nha, bé nào làm thì rủ người lớn theo. Chỉ dùng đèn LED, lông cầu dễ cháy.",
        "searches": [
            ("Cách làm", "cây thông noel từ quả cầu lông"),
            ("Ý tưởng khác", "đồ handmade từ quả cầu lông cũ"),
            ("Video quốc tế", "shuttlecock christmas tree diy"),
        ],
    },
    {
        "id": "keychain",
        "short": "Móc khoá vợt gãy",
        "tint": "peach",
        "material": "racket",
        "icon": "recycle-keychain",
        "title": "Móc khoá từ thân vợt gãy",
        "time": "30 phút",
        "needs": "cưa sắt, giấy nhám, khoen móc khoá",
        "steps": [
            "Cưa một đoạn cán hoặc thân vợt dài 8–10 cm.",
            "Mài nhẵn hai đầu bằng giấy nhám, quấn lại bằng quấn cán cũ.",
            "Khoan lỗ nhỏ, gắn khoen; viết tên nhóm hay ngày giải lên đó.",
        ],
        "safety": "Khung vợt là sợi carbon: cưa ngoài trời, đeo khẩu trang và găng tay, lau sạch bụi nha. Các bé đừng tự cưa.",
        "searches": [
            ("Cách làm", "làm móc khoá từ vợt cầu lông gãy"),
            ("Ý tưởng khác", "tái chế vợt cầu lông gãy"),
            ("Video quốc tế", "broken badminton racket diy keychain"),
        ],
    },
    {
        "id": "frame",
        "short": "Khung vợt kỷ niệm",
        "tint": "leaf",
        "material": "racket",
        "icon": "recycle-frame",
        "title": "Đóng khung vợt kỷ niệm treo tường",
        "time": "1 giờ",
        "needs": "khung gỗ sâu (khung hộp), ảnh của nhóm",
        "steps": [
            "Lau sạch vợt, quấn cán mới cho đẹp.",
            "Đặt vợt chéo trong khung hộp, giữ bằng dây cước trong hoặc keo.",
            "Thêm ảnh nhóm, ngày giải hay chữ ký của đồng đội.",
        ],
        "searches": [
            ("Cách làm", "đóng khung vợt cầu lông treo tường", "diy badminton racket display frame"),
            ("Ý tưởng khác", "trang trí phòng bằng vợt cầu lông cũ", "old racket home decor diy"),
            ("Video quốc tế", "badminton racket shadow box frame", "racket shadow box diy"),
        ],
    },
    {
        "id": "crochet",
        "short": "Quả cầu mặc áo len",
        "tint": "lilac",
        "material": "shuttle",
        "icon": "recycle-yarn",
        "title": "Móc len bọc quả cầu làm móc khoá",
        "time": "1 giờ",
        "needs": "len cotton, kim móc 2 mm",
        "steps": [
            "Tỉa lông gãy, giữ đế cầu và vài lông còn đẹp.",
            "Móc len bọc kín đế cầu (mũi đơn, móc tròn), thêm mắt và má hồng.",
            "Gắn dây và khoen móc khoá ở đầu.",
        ],
        "searches": [
            ("Cách làm", "móc len quả cầu lông móc khoá"),
            ("Ý tưởng khác", "móc khoá handmade quả cầu lông"),
            ("Video quốc tế", "crochet shuttlecock keychain"),
        ],
    },
    {
        "id": "lights",
        "short": "Dây đèn quả cầu",
        "tint": "sun",
        "material": "shuttle",
        "icon": "recycle-lights",
        "title": "Dây đèn trang trí từ quả cầu cũ",
        "time": "45 phút",
        "needs": "dây đèn LED chạy pin, 10–20 quả cầu",
        "steps": [
            "Chọn quả cầu còn đủ lông, phủi bụi cho sạch.",
            "Lồng mỗi bóng LED vào trong một quả cầu, giữ bằng chút keo ở đế.",
            "Treo dọc rèm hoặc kệ sách.",
        ],
        "safety": "Chỉ dùng đèn LED không nóng thôi nha, lông cầu dễ cháy lắm.",
        "searches": [
            ("Cách làm", "đèn trang trí từ quả cầu lông"),
            ("Ý tưởng khác", "decor từ quả cầu lông cũ"),
            ("Video quốc tế", "shuttlecock fairy lights diy"),
        ],
    },
    {
        "id": "pot",
        "short": "Ống cầu thành chậu",
        "tint": "sky",
        "material": "tube",
        "icon": "recycle-pot",
        "title": "Ống cầu thành chậu cây, hộp bút",
        "time": "20 phút",
        "needs": "kéo, sơn, đất trồng",
        "steps": [
            "Cắt ống cầu theo chiều cao muốn dùng; dùng nắp ống làm đáy.",
            "Khoét vài lỗ thoát nước ở đáy nếu trồng cây.",
            "Sơn hoặc quấn dây thừng bên ngoài cho đẹp.",
        ],
        "searches": [
            ("Cách làm", "tái chế ống cầu lông làm chậu cây"),
            ("Ý tưởng khác", "tái chế ống đựng cầu lông", "tái chế ống giấy làm hộp đựng bút"),
            ("Video quốc tế", "shuttlecock tube recycle ideas", "reuse shuttlecock tube diy"),
        ],
    },
    {
        "id": "bracelet",
        "short": "Vòng tay từ cước",
        "tint": "pink",
        "material": "string",
        "icon": "recycle-bracelet",
        "title": "Vòng tay tết từ cước đứt",
        "time": "20 phút",
        "needs": "cước cũ 2–3 màu, bật lửa",
        "steps": [
            "Gỡ cước khỏi vợt, cắt các đoạn dài 40–50 cm.",
            "Tết 3 hoặc 4 sợi kiểu bím, thắt nút hai đầu.",
            "Hơ nhẹ đầu sợi cho khỏi tưa.",
        ],
        "safety": "Hơ lửa thì để người lớn làm, tránh xa đồ dễ cháy nha.",
        "searches": [
            ("Cách làm", "làm vòng tay từ dây cước cầu lông", "cách thắt vòng tay dây đơn giản"),
            ("Ý tưởng khác", "tái chế dây cước vợt cầu lông", "4 kiểu thắt vòng tay handmade đơn giản"),
            ("Video quốc tế", "badminton string bracelet diy"),
        ],
    },
    {
        "id": "hanger",
        "short": "Dây treo chậu cây",
        "tint": "mint",
        "material": "string",
        "icon": "recycle-hanger",
        "title": "Dây treo chậu cây từ cước cũ",
        "time": "30 phút",
        "needs": "cước cũ, một vòng gỗ hoặc khoen",
        "steps": [
            "Cắt 6–8 đoạn cước dài bằng nhau, buộc chung vào một vòng.",
            "Thắt nút từng cặp sợi thành lưới giữ chậu (kiểu macrame).",
            "Buộc túm đáy, đặt chậu vào rồi treo.",
        ],
        "searches": [
            ("Cách làm", "làm dây treo chậu cây macrame đơn giản"),
            ("Ý tưởng khác", "tái chế dây cước vợt cầu lông", "macrame móc treo chậu cây"),
            ("Video quốc tế", "macrame plant hanger easy"),
        ],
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
                "searches": [{"label": label, "query": q, **search_links(q, *more)} for label, q, *more in idea["searches"]],
            }
        )
    seasonal = {i["id"] for i in IDEAS if i.get("season")}
    # In season first; out of season (a Christmas tree in June) near the end; "give" last.
    out.sort(key=lambda i: 0 if i["season"] else 3 if i["id"] == "give" else 2 if i["id"] in seasonal else 1)
    return out


def materials() -> List[Dict[str, str]]:
    return [{"id": k, "name": v} for k, v in MATERIALS]
