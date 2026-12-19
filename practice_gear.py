"""Đồ tập (Tư vấn → Đồ tập, 19/12/2026, chủ web duyệt mẫu B1–B4). Pure data and helpers.

Small training gear matched to the part of the game a player works on, with the same focus
areas as Góc tập luyện (training.FOCUS), plus a few problems that come from the gear itself
(slippery grip, thin grip, sore elbow, blisters, a racket that scrapes the floor).

These do not need to be a brand's original: no brand, no photo, a price range SmashPay wrote
itself (never read from a marketplace — AGENTS.md 4.6), and a shop search for the item's
common name. Every item says how to use it, what to look for and its limits; nothing here
claims to treat pain.
"""

from typing import Any, Dict, List, Optional

# The parts of Góc tập luyện that some gear helps; serve, end-of-game and doubles have none.
FOCUS_WITH_GEAR = ["footwork", "smash", "defense", "net", "clear", "stamina"]

PROBLEMS: List[Dict[str, str]] = [
    {"id": "sweat", "name": "Trơn tay", "why": "Tay ra mồ hôi thì cán trơn, cầm chặt quá lại mất lực cổ tay."},
    {"id": "thin", "name": "Cán nhỏ", "why": "Cán nhỏ so với bàn tay thì phải bóp chặt, đánh lâu mỏi cẳng tay."},
    {"id": "pain", "name": "Đau khuỷu / cổ tay", "why": "Đồ dưới đây chỉ đỡ tạm. Đau kéo dài thì nghỉ và đi khám."},
    {"id": "blister", "name": "Phồng chân", "why": "Chân trượt trong giày là hay phồng. Tất dày và giày vừa chân đỡ nhiều nhất."},
    {"id": "scrape", "name": "Vợt quẹt sàn", "why": "Cứu cầu sát sàn làm mòn sơn, nứt đầu vợt. Một lớp băng dán giữ khung lâu hơn."},
]
PROBLEM_IDS = [p["id"] for p in PROBLEMS]

# fits: {focus or problem id: {"drill": index of the training drill it goes with, or None;
#                               "why": the reason shown on the row}}
GEAR: List[Dict[str, Any]] = [
    {
        "id": "wrist-ball",
        "name": "Bóng tập cổ tay",
        "icon": "gear-wristball",
        "kicker": "Tập lực · cổ tay",
        "price": [60_000, 150_000],
        "search": "bóng tập cổ tay con quay",
        "how": "Quay 2–3 phút mỗi tay, 4–5 buổi mỗi tuần.",
        "choose": "Vỏ chắc, vừa lòng bàn tay; loại có đèn chỉ để vui.",
        "note": "Bóng giúp cổ tay khoẻ, không sửa được cách vung tay — tập kèm bài tập bên dưới. Đau cổ tay thì dừng.",
        "fits": {
            "smash": {"drill": 0, "why": "cổ tay, cẳng tay khoẻ thì cú đập có lực"},
            "clear": {"drill": 1, "why": "cẳng tay khoẻ thì phông trái tay mới tới cuối sân"},
        },
    },
    {
        "id": "gripper",
        "name": "Kìm bóp tập cơ tay",
        "short": "Kìm bóp tay",
        "icon": "gear-gripper",
        "kicker": "Tập lực · bàn tay",
        "price": [30_000, 80_000],
        "search": "kìm bóp tay tập cơ tay",
        "how": "Bóp chậm 15 lần mỗi tay, 3 hiệp, nghỉ 1 phút giữa hiệp.",
        "choose": "Loại chỉnh được lực; bắt đầu nhẹ (10–20 kg).",
        "note": "Bóp tới mỏi là đủ, đừng bóp tới đau.",
        "fits": {
            "smash": {"drill": 0, "why": "nắm cán chắc lúc đập, đỡ văng vợt"},
            "net": {"drill": 0, "why": "ngón tay khoẻ thì chạm cầu ở lưới nhẹ và chắc hơn"},
        },
    },
    {
        "id": "band",
        "name": "Dây kháng lực mini",
        "short": "Dây kháng lực",
        "icon": "gear-band",
        "kicker": "Khởi động · vai",
        "price": [40_000, 120_000],
        "search": "dây kháng lực mini tập vai",
        "how": "Trước giờ đánh: kéo dây xoay vai ra – vào 15 lần mỗi bên, 2 hiệp.",
        "choose": "Bộ 3–5 dây nhiều mức nặng, dây vải đỡ cuộn hơn dây cao su.",
        "note": "Dùng mức nhẹ để khởi động; mức nặng chỉ khi đã quen.",
        "fits": {
            "smash": {"drill": 1, "why": "khởi động vai trước khi đập, đỡ đau vai"},
            "defense": {"drill": 0, "why": "vai và hông khởi động kỹ thì thế thủ thấp giữ được lâu"},
            "clear": {"drill": 0, "why": "vai khởi động kỹ thì phông cầu hết sân đỡ đau"},
        },
    },
    {
        "id": "heavy-racket",
        "name": "Vợt tập nặng",
        "icon": "racket",
        "kicker": "Tập lực · vung tay",
        "price": [150_000, 400_000],
        "search": "vợt tập nặng cầu lông",
        "how": "Chỉ vung không cầu: 2–3 hiệp × 15 lần, rồi vung lại bằng vợt thường.",
        "choose": "Nặng hơn vợt thường 30–60 g là đủ, đừng chọn quá nặng.",
        "note": "Không đánh cầu bằng vợt này. Đau vai thì dừng.",
        "fits": {"clear": {"drill": 0, "why": "vung đủ lực từ cuối sân tới cuối sân bên kia"}},
    },
    {
        "id": "ladder",
        "name": "Thang dây tập bước chân",
        "icon": "gear-ladder",
        "kicker": "Bộ chân · nhanh",
        "price": [60_000, 150_000],
        "search": "thang dây tập bước chân",
        "how": "Trải dây trên sàn, bước nhỏ qua từng ô: 2 chân mỗi ô, rồi bước ngang. 4–5 lượt, nghỉ giữa lượt.",
        "choose": "Dài 4–6 m, bậc nhựa phẳng, dây không xoắn.",
        "note": "Tập trên sàn khô, đi giày, không đi tất trơn.",
        "fits": {"footwork": {"drill": 1, "why": "bước nhỏ, nhanh thì bước đệm đúng nhịp hơn"}},
    },
    {
        "id": "cones",
        "name": "Nấm đánh dấu (cọc nhựa)",
        "icon": "gear-cones",
        "kicker": "Bộ chân · thể lực",
        "price": [30_000, 80_000],
        "search": "nấm đánh dấu tập thể thao",
        "how": "Đặt 6 nấm ở 6 góc sân; bạn tập chỉ nấm nào thì chạm nấm đó rồi về giữa.",
        "choose": "Bộ 10–20 cái, nhựa dẻo, đạp lên không vỡ.",
        "note": "Đặt ngoài đường chạy của sân bên cạnh.",
        "fits": {
            "footwork": {"drill": 0, "why": "có mốc thật để chạm khi tập 6 góc sân"},
            "stamina": {"drill": 1, "why": "đánh dấu quãng chạy biến tốc"},
        },
    },
    {
        "id": "reaction-ball",
        "name": "Bóng phản xạ 6 cạnh",
        "icon": "gear-reactball",
        "kicker": "Phản xạ",
        "price": [50_000, 120_000],
        "search": "bóng phản xạ 6 cạnh",
        "how": "Thả bóng xuống sàn, bắt bằng một tay khi nó nảy lệch. 2 phút mỗi tay.",
        "choose": "Cao su đặc, nảy tốt; cỡ 7 cm là vừa.",
        "note": "Tập ở chỗ rộng, xa đồ dễ vỡ.",
        "fits": {"defense": {"drill": 1, "why": "phản xạ nhanh thì đỡ được cú đập bất ngờ"}},
    },
    {
        "id": "practice-shuttles",
        "name": "Cầu tập giá rẻ",
        "icon": "tube",
        "kicker": "Tập nhiều quả",
        "price": [100_000, 180_000],
        "search": "cầu lông tập giá rẻ ống 12 quả",
        "how": "Gom một ống để tập lưới hoặc phát cầu nhiều quả liền, đỡ phải nhặt.",
        "choose": "Cầu bay ổn là được, không cần cầu thi đấu; cầu cũ còn bay được cũng dùng tốt.",
        "note": "Giữ cầu tập riêng với cầu đánh của nhóm.",
        "fits": {"net": {"drill": 1, "why": "có đủ cầu để đấu lưới liền mạch"}},
    },
    {
        "id": "rope",
        "name": "Dây nhảy",
        "icon": "gear-rope",
        "kicker": "Thể lực",
        "price": [40_000, 120_000],
        "search": "dây nhảy thể dục lõi thép",
        "how": "Nhảy 3 phút, nghỉ 1 phút, 5 hiệp; đáp nhẹ bằng mũi chân.",
        "choose": "Dây chỉnh được độ dài, tay cầm có bi xoay.",
        "note": "Nhảy trên sàn gỗ hoặc thảm, đỡ đau gối hơn sàn xi măng.",
        "fits": {"stamina": {"drill": 0, "why": "đúng bài nhảy dây 3 phút × 5 hiệp"}},
    },
    {
        "id": "roller",
        "name": "Con lăn giãn cơ",
        "icon": "gear-roller",
        "kicker": "Phục hồi",
        "price": [80_000, 250_000],
        "search": "con lăn giãn cơ foam roller",
        "how": "Sau buổi đánh: lăn bắp chân, đùi trước, đùi sau mỗi chỗ 1 phút.",
        "choose": "Mút cứng vừa, dài 30–45 cm.",
        "note": "Lăn chậm, tránh lăn thẳng lên khớp gối.",
        "fits": {"stamina": {"drill": 1, "why": "chân đỡ mỏi để buổi sau vẫn chạy được"}},
    },
    {
        "id": "overgrip",
        "name": "Quấn cán mới",
        "icon": "gear-overgrip",
        "kicker": "Cán vợt",
        "price": [10_000, 25_000],
        "unit": "/cái",
        "search": "quấn cán vợt cầu lông",
        "how": "Quấn từ đuôi cán lên, chồng mép khoảng 3 mm, chặn đầu bằng băng keo.",
        "choose": "Loại thấm hút (mặt hơi nhám) cho tay hay ra mồ hôi.",
        "note": "Thay khi thấy bóng, trơn — đánh nhiều thì 2–4 tuần một lần.",
        "fits": {
            "sweat": {"drill": None, "why": "quấn cán thấm hút giữ tay không trượt"},
        },
    },
    {
        "id": "cushion",
        "name": "Cuộn mút đệm cán",
        "icon": "gear-cushion",
        "kicker": "Cán vợt",
        "price": [30_000, 80_000],
        "search": "cuộn mút đệm cán vợt cầu lông",
        "how": "Quấn dưới lớp quấn cán để cán to và êm hơn.",
        "choose": "Mỏng 1–2 mm; một lớp thường là đủ.",
        "note": "Cán to hơn thì vợt hơi nặng tay hơn một chút.",
        "fits": {
            "thin": {"drill": None, "why": "làm cán to hơn mà không phải đổi vợt"},
            "pain": {"drill": None, "why": "cán êm hơn thì đỡ rung lên khuỷu"},
        },
    },
    {
        "id": "shrink",
        "name": "Nilon co nhiệt bọc cán",
        "icon": "gear-shrink",
        "kicker": "Cán vợt",
        "price": [20_000, 50_000],
        "search": "nilon co nhiệt bọc cán vợt cầu lông",
        "how": "Lồng vào cán, hơ máy sấy cho co sát, rồi quấn cán lên trên.",
        "choose": "Đúng cỡ cán vợt cầu lông; loại có vân đỡ trượt.",
        "note": "Hơ vừa đủ nóng, tránh làm chảy lớp sơn cán.",
        "fits": {"thin": {"drill": None, "why": "cán tròn đều, to hơn một chút, giữ quấn cán chắc"}},
    },
    {
        "id": "grip-powder",
        "name": "Bột chống trơn tay",
        "icon": "gear-powder",
        "kicker": "Mồ hôi",
        "price": [30_000, 80_000],
        "search": "bột chống trơn tay thể thao",
        "how": "Chấm một chút vào lòng bàn tay trước trận, không rắc lên sàn.",
        "choose": "Hộp nhỏ có nắp kín.",
        "note": "Rơi bột ra sàn làm người khác trượt — dùng ở ghế ngồi.",
        "fits": {"sweat": {"drill": None, "why": "giữ tay khô trong những pha dài"}},
    },
    {
        "id": "wristband",
        "name": "Băng chặn mồ hôi cổ tay",
        "icon": "gear-wristband",
        "kicker": "Mồ hôi",
        "price": [20_000, 60_000],
        "search": "băng chặn mồ hôi cổ tay thể thao",
        "how": "Đeo ở cổ tay cầm vợt, lau tay vào băng giữa các pha.",
        "choose": "Vải bông dày, giặt được.",
        "note": "Giặt sau mỗi buổi.",
        "fits": {
            "sweat": {"drill": None, "why": "chặn mồ hôi chảy xuống cán"},
            "pain": {"drill": None, "why": "giữ ấm cổ tay, không thay được nghỉ ngơi"},
        },
    },
    {
        "id": "headband",
        "name": "Băng đô thể thao",
        "icon": "gear-headband",
        "kicker": "Mồ hôi",
        "price": [20_000, 60_000],
        "search": "băng đô thể thao thấm mồ hôi",
        "how": "Đeo trên trán, giữ mồ hôi không chảy vào mắt.",
        "choose": "Thun co giãn vừa, không bó đầu.",
        "note": "Giặt sau mỗi buổi.",
        "fits": {"sweat": {"drill": None, "why": "mồ hôi không chảy vào mắt khi nhìn cầu"}},
    },
    {
        "id": "elbow-strap",
        "name": "Đai đỡ khuỷu tay",
        "icon": "gear-elbow",
        "kicker": "Bảo vệ",
        "price": [50_000, 150_000],
        "search": "đai bảo vệ khuỷu tay tennis elbow",
        "how": "Đeo dưới khuỷu 2–3 cm, chỉ chặt vừa đủ.",
        "choose": "Loại có đệm nén và khoá dán chỉnh được.",
        "note": "Chỉ đỡ tạm. Đau kéo dài thì nghỉ và đi khám; thử căng cước thấp hơn 1–2 lbs.",
        "fits": {"pain": {"drill": None, "why": "giảm lực dồn lên khuỷu khi đánh"}},
    },
    {
        "id": "thick-socks",
        "name": "Tất cầu lông dày",
        "icon": "socks",
        "kicker": "Chân",
        "price": [40_000, 100_000],
        "unit": "/đôi",
        "search": "tất cầu lông dày cổ cao",
        "how": "Đi tất dày khi đánh, thay đôi khô nếu đánh lâu.",
        "choose": "Đệm dày ở gót và mũi, cổ cao hơn cổ giày.",
        "note": "Giày rộng quá thì tất dày cũng không đủ — chọn giày vừa chân.",
        "fits": {"blister": {"drill": None, "why": "đệm dày, chân không trượt trong giày"}},
    },
    {
        "id": "insole",
        "name": "Lót giày êm",
        "icon": "gear-insole",
        "kicker": "Chân",
        "price": [80_000, 200_000],
        "search": "lót giày thể thao êm",
        "how": "Thay lót cũ của giày, cắt theo cỡ nếu cần.",
        "choose": "Có đệm gót, không quá dày làm chật giày.",
        "note": "Phồng mãi một chỗ thì xem lại cỡ giày.",
        "fits": {"blister": {"drill": None, "why": "giày ôm chân hơn, đỡ cọ"}},
    },
    {
        "id": "frame-tape",
        "name": "Băng dán bảo vệ khung vợt",
        "icon": "gear-frametape",
        "kicker": "Bảo vệ vợt",
        "price": [20_000, 60_000],
        "search": "băng dán bảo vệ khung vợt cầu lông",
        "how": "Dán một lớp mỏng quanh đầu vợt, chỗ hay chạm sàn.",
        "choose": "Loại mỏng, dán vừa một vòng đầu vợt.",
        "note": "Dán dày quá làm vợt nặng đầu.",
        "fits": {"scrape": {"drill": None, "why": "đỡ mòn sơn, đỡ nứt đầu vợt"}},
    },
]
GEAR_IDS = [g["id"] for g in GEAR]
ICON_NAMES = sorted({g["icon"] for g in GEAR})


def shop_words(item: Dict[str, Any]) -> str:
    return item["search"]


def items_for(target: str, drills: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The gear for one focus or problem, in list order, each with its row kicker and reason.
    drills: that focus's drills (training.catalog), to name the drill an item goes with."""
    out = []
    for item in GEAR:
        fit = item["fits"].get(target)
        if not fit:
            continue
        drill = fit.get("drill")
        kicker = item["kicker"]
        if drill is not None and drills and 0 <= drill < len(drills):
            # "Vung tay đúng: hông – vai – khuỷu – cổ tay" → "Vung tay đúng" (mẫu B1).
            kicker = f"Hợp với bài {drill + 1} · {drills[drill]['title'].split(':')[0].strip()}"
        out.append({"id": item["id"], "kicker": kicker, "why": fit["why"], "drill": drill})
    return out


def names_by_focus() -> Dict[str, Dict[str, Any]]:
    """Góc tập luyện / Hợp với bạn: the gear names for each focus and the first one's icon,
    for the row "Đồ tập hỗ trợ phần này" (no links there)."""
    by_id = {g["id"]: g for g in GEAR}
    out = {}
    for fid in FOCUS_WITH_GEAR:
        ids = [x["id"] for x in items_for(fid)]
        out[fid] = {"names": [by_id[i].get("short") or by_id[i]["name"] for i in ids], "icon": by_id[ids[0]]["icon"]}
    return out


def catalog(training_focus: List[Dict[str, Any]], shop_url, wrap, drills: bool = True) -> Dict[str, Any]:
    """The whole Đồ tập tab: focus areas (with their drills), problems, and the items with a
    shop search link. training_focus = training.catalog(videos the owner pinned);
    drills=False when the owner switched Góc tập luyện off (the names stay, the drills go).
    shop_url(*words) / wrap(url) come from advisor.py, so the owner's affiliate template
    (only on the server) applies here too."""
    by_id = {f["id"]: f for f in training_focus}
    focus = []
    for fid in FOCUS_WITH_GEAR:
        f = by_id.get(fid)
        if not f:
            continue
        focus.append(
            {
                "id": fid,
                "name": f["name"],
                "why": f["why"],
                "drills": f["drills"] if drills else [],
                "gear": items_for(fid, f["drills"] if drills else None),
            }
        )
    problems = [{**p, "gear": items_for(p["id"])} for p in PROBLEMS]
    items = {
        g["id"]: {
            "id": g["id"],
            "name": g["name"],
            "icon": g["icon"],
            "price_vnd": list(g["price"]),
            "unit": g.get("unit", ""),
            "how": g["how"],
            "choose": g["choose"],
            "note": g["note"],
            "buy_url": wrap(shop_url(shop_words(g))),
        }
        for g in GEAR
    }
    return {"focus": focus, "problems": problems, "items": items}
