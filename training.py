"""Training corner (Góc tập luyện) for the player profile. Pure functions.

Two parts:
- FOCUS: what to work on (serve, footwork, smash…), each with two concrete drills. Every
  drill names its technique (Vietnamese + the English term coaches use) and carries three
  chosen TikTok videos (tiktok_videos.json) plus ready searches for more: "Cách làm", "Lỗi
  hay gặp" and an English one. A beginner does not know what the technique is called, so the
  app searches the right name for them. The owner may still pin a video per drill in
  /quan-tri ("training"); it comes first.
- coach_notes(): what the saved matches actually say about one player. Every sentence
  carries a number from the data (no slogans), good news first, and each weak spot comes
  with a question for the player and the focus areas that train it.
"""

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence
from urllib.parse import quote

BASE_RATING = 1000
RECENT_MATCHES = 20  # set-level notes look at the player's latest matches only
PROGRESS_DAYS = 30
CLOSE_GAP = 3  # a game lost by 3 points or fewer
HEAVY_GAP = 10  # a game lost by 10 points or more
STRONGER_GAP = 30  # opponents rated this much higher on average
MAX_NOTES = 4

# The Video tab: TikTok's plain /search page often answers "Đã xảy ra lỗi" on a computer. On a phone
# no TikTok search link works (24/12/2026), so app.js uses the YouTube one there.
TIKTOK_SEARCH = "https://www.tiktok.com/search/video?q="
YOUTUBE_SEARCH = "https://www.youtube.com/results?search_query="
YOUTUBE_SHORT_FILTER = "&sp=EgIYAQ%253D%253D"  # YouTube's "under 4 minutes" filter

FOCUS: List[Dict[str, Any]] = [
    {
        "id": "serve",
        "name": "Giao cầu & đỡ giao cầu",
        "why": "Điểm đầu tiên của mỗi pha. Giao hỏng hoặc đỡ giao bị ép là mất điểm mà chưa kịp đánh.",
        "drills": [
            {
                "id": "serve-short",
                "title": "Giao cầu ngắn trái tay 30 quả",
                "how": "Đặt vỏ ống cầu sát vạch giao cầu ngắn bên kia. Cầm vợt ngắn, đẩy cầu bằng ngón cái, không vung tay. Đếm số quả qua sát lưới và rơi trong ô.",
                "term": "Giao cầu thấp trái tay",
                "term_en": "backhand low serve",
                "searches": [
                    ("Cách làm", "cách giao cầu thấp trái tay cầu lông"),
                    ("Lỗi hay gặp", "lỗi giao cầu thấp trái tay cầu lông"),
                    ("Video quốc tế", "badminton backhand low serve tutorial"),
                ],
            },
            {
                "id": "serve-return",
                "title": "Đỡ giao cầu: vợt cao, bước lên sớm",
                "how": "Đứng cách vạch giao cầu ngắn một bước, vợt giơ cao trước mặt. Bạn tập giao 20 quả ngắn, bạn bước lên đẩy cầu xuống giữa sân hoặc bỏ nhỏ sát lưới.",
                "term": "Đỡ giao cầu (trả giao cầu)",
                "term_en": "return of serve",
                "searches": [
                    ("Cách làm", "cách đỡ giao cầu đánh đôi cầu lông"),
                    ("Lỗi hay gặp", "lỗi đỡ giao cầu cầu lông"),
                    ("Video quốc tế", "badminton doubles return of serve tutorial"),
                ],
            },
        ],
    },
    {
        "id": "footwork",
        "name": "Di chuyển / bộ chân",
        "why": "Tới cầu sớm thì cú đánh nào cũng dễ hơn. Đánh đơn càng cần.",
        "drills": [
            {
                "id": "footwork-6",
                "title": "Di chuyển 6 góc sân không cầu",
                "how": "Đứng giữa sân, bạn tập chỉ ngẫu nhiên 1 trong 6 góc; bước tới, làm động tác đánh, lùi về giữa. 30 giây làm – 30 giây nghỉ, 6 hiệp.",
                "term": "Di chuyển 6 điểm (bộ chân 6 góc)",
                "term_en": "6-corner shadow footwork",
                "searches": [
                    ("Cách làm", "di chuyển 6 điểm cầu lông cho người mới"),
                    ("Lỗi hay gặp", "lỗi di chuyển bộ chân cầu lông"),
                    ("Video quốc tế", "badminton 6 corner shadow footwork"),
                ],
            },
            {
                "id": "footwork-split",
                "title": "Bước đệm mỗi khi đối thủ chạm cầu",
                "how": "Đúng lúc đối thủ chạm cầu, bật nhẹ hai chân rộng bằng vai rồi mới bước. Đánh chậm 5 phút với bạn tập, chỉ để ý mỗi bước đệm.",
                "term": "Bước đệm",
                "term_en": "split step",
                "searches": [
                    ("Cách làm", "bước đệm split step cầu lông"),
                    ("Lỗi hay gặp", "lỗi bước đệm cầu lông"),
                    ("Video quốc tế", "badminton split step tutorial"),
                ],
            },
        ],
    },
    {
        "id": "smash",
        "name": "Đập cầu",
        "why": "Lực đập đến từ xoay hông và vai, không phải từ gồng tay.",
        "drills": [
            {
                "id": "smash-throw",
                "title": "Vung tay đúng: hông – vai – khuỷu – cổ tay",
                "how": "Ném quả cầu (hoặc bóng tennis) thật xa bằng động tác vung tay cao, rồi làm lại đúng động tác đó với vợt không cầu 20 lần.",
                "term": "Đập cầu thuận tay (động tác ném)",
                "term_en": "smash · throwing action",
                "searches": [
                    ("Cách làm", "kỹ thuật đập cầu thuận tay cho người mới"),
                    ("Lỗi hay gặp", "lỗi đập cầu người mới hay mắc cầu lông"),
                    ("Video quốc tế", "badminton smash technique throwing action"),
                ],
            },
            {
                "id": "smash-steep",
                "title": "Đập dốc vào nửa sân trước",
                "how": "Bạn tập phát cầu cao 15 quả, bạn đập với điểm chạm cao trước đầu, nhắm nửa sân trước. Cầu cắm xuống quan trọng hơn lực.",
                "term": "Đập dốc (đập cắm)",
                "term_en": "steep smash",
                "searches": [
                    ("Cách làm", "đập cầu dốc cắm cầu lông"),
                    ("Lỗi hay gặp", "đập cầu không có lực nguyên nhân cầu lông"),
                    ("Video quốc tế", "badminton steep smash tutorial"),
                ],
            },
        ],
    },
    {
        "id": "defense",
        "name": "Phòng thủ đỡ đập",
        "why": "Đỡ được 2–3 cú đập là đối thủ thường tự đánh hỏng hoặc phải đổi cách đánh.",
        "drills": [
            {
                "id": "defense-stance",
                "title": "Thế thủ thấp, vợt trước mặt",
                "how": "Hạ trọng tâm, chân rộng hơn vai, vợt ngang trước ngực, cầm vợt kiểu trái tay. Bạn tập đứng gần lưới ném hoặc đập nhẹ 20 quả vào người, bạn đỡ đẩy về.",
                "term": "Thế thủ đỡ đập",
                "term_en": "defensive stance",
                "searches": [
                    ("Cách làm", "tư thế phòng thủ đỡ đập cầu lông"),
                    ("Lỗi hay gặp", "lỗi phòng thủ đỡ đập cầu lông"),
                    ("Video quốc tế", "badminton smash defence stance"),
                ],
            },
            {
                "id": "defense-drive",
                "title": "Đỡ đập đẩy ngang thay vì đánh bổng",
                "how": "Đỡ cú đập bằng cú đẩy ngang thấp về sân đối phương để lấy lại thế chủ động. 3 lượt × 15 quả.",
                "term": "Đỡ đập tạt ngang",
                "term_en": "drive return · block",
                "searches": [
                    ("Cách làm", "đỡ đập tạt ngang cầu lông"),
                    ("Lỗi hay gặp", "lỗi phòng thủ trái tay cầu lông"),
                    ("Video quốc tế", "badminton defence drive return smash"),
                ],
            },
        ],
    },
    {
        "id": "net",
        "name": "Bỏ nhỏ & đánh lưới",
        "why": "Cầu sát lưới buộc đối thủ đánh lên, mở đường cho đồng đội đập.",
        "drills": [
            {
                "id": "net-early",
                "title": "Chạm cầu sớm ở điểm cao",
                "how": "Bạn tập tung cầu sát lưới, bạn bước chân thuận lên trước, chạm cầu càng gần mép lưới càng tốt, cầm vợt lỏng. 3 × 20 quả.",
                "term": "Bỏ nhỏ sát lưới",
                "term_en": "net shot",
                "searches": [
                    ("Cách làm", "kỹ thuật bỏ nhỏ sát lưới cầu lông"),
                    ("Lỗi hay gặp", "lỗi bỏ nhỏ cầu lông"),
                    ("Video quốc tế", "badminton net shot tutorial"),
                ],
            },
            {
                "id": "net-rally",
                "title": "Đấu lưới với bạn tập",
                "how": "Hai người đứng hai bên lưới chỉ đánh qua lại sát lưới; ai để cầu bổng lên là mất điểm. Chơi tới 11.",
                "term": "Đấu lưới · xoáy lưới",
                "term_en": "net play · spinning net shot",
                "searches": [
                    ("Cách làm", "bài tập đánh lưới xoáy lưới cầu lông"),
                    ("Lỗi hay gặp", "lỗi đánh cầu sát lưới cầu lông"),
                    ("Video quốc tế", "badminton net play drill"),
                ],
            },
        ],
    },
    {
        "id": "clear",
        "name": "Cầu cao sâu (phông cầu)",
        "why": "Cầu sâu tới cuối sân đẩy đối thủ lùi xa, mua thêm thời gian cho mình.",
        "drills": [
            {
                "id": "clear-deep",
                "title": "Phông cầu hết sân",
                "how": "Đánh cầu cao sâu qua lại với bạn tập, mục tiêu cầu rơi trong 1 m cuối sân. Đếm số quả sâu trong 20 quả, lần sau cố hơn lần trước.",
                "term": "Phông cầu (cầu cao sâu)",
                "term_en": "overhead clear",
                "searches": [
                    ("Cách làm", "cách phông cầu cao sâu cầu lông"),
                    ("Lỗi hay gặp", "phông cầu không tới cuối sân"),
                    ("Video quốc tế", "badminton overhead clear tutorial"),
                ],
            },
            {
                "id": "clear-backhand",
                "title": "Trái tay cuối sân",
                "how": "Xoay lưng về lưới, đặt ngón cái lên mặt cán, đánh bằng xoay cẳng tay chứ không vung cả người. 3 × 10 quả.",
                "term": "Phông cầu trái tay",
                "term_en": "backhand clear",
                "searches": [
                    ("Cách làm", "cách phông cầu trái tay cầu lông"),
                    ("Lỗi hay gặp", "lỗi đánh cầu trái tay cuối sân cầu lông"),
                    ("Video quốc tế", "badminton backhand clear tutorial"),
                ],
            },
        ],
    },
    {
        "id": "stamina",
        "name": "Thể lực cuối trận",
        "why": "Ván 2, ván 3 thường thua vì hụt hơi trước khi thua vì kỹ thuật.",
        "drills": [
            {
                "id": "stamina-rope",
                "title": "Nhảy dây 3 phút × 5 hiệp",
                "how": "Nghỉ 1 phút giữa hiệp, 3 buổi mỗi tuần. Sau 2 tuần tăng lên 6 hiệp.",
                "term": "Nhảy dây thể lực",
                "term_en": "skipping rope workout",
                "searches": [
                    ("Cách làm", "bài tập nhảy dây cho người chơi cầu lông"),
                    ("Khởi động", "khởi động trước khi đánh cầu lông"),
                    ("Video quốc tế", "badminton skipping rope workout"),
                ],
            },
            {
                "id": "stamina-court",
                "title": "Chạy biến tốc trên sân",
                "how": "Chạy nhanh từ vạch cuối lên lưới, đi bộ về; 10 lượt là 1 hiệp, làm 3 hiệp trước giờ đánh.",
                "term": "Chạy biến tốc trên sân",
                "term_en": "on-court conditioning",
                "searches": [
                    ("Cách làm", "bài tập thể lực cầu lông trên sân"),
                    ("Hồi sức", "cách thở hồi sức khi đánh cầu lông"),
                    ("Video quốc tế", "badminton on court conditioning drills"),
                ],
            },
        ],
    },
    {
        "id": "endgame",
        "name": "Điểm quyết định cuối ván",
        "why": "Ván sát nút thường được quyết định bởi vài pha cuối, khi cả hai đều căng.",
        "drills": [
            {
                "id": "endgame-1717",
                "title": "Đánh ván bắt đầu từ 17–17",
                "how": "Thay vì từ 0–0, chơi nhiều ván ngắn bắt đầu 17–17 (ván 15 điểm thì từ 12–12) để quen áp lực điểm cuối.",
                "term": "Tâm lý điểm quyết định",
                "term_en": "playing pressure points",
                "searches": [
                    ("Cách làm", "tâm lý thi đấu cầu lông điểm quyết định"),
                    ("Giữ bình tĩnh", "cách giữ bình tĩnh khi thi đấu cầu lông"),
                    ("Video quốc tế", "badminton how to win close games"),
                ],
            },
            {
                "id": "endgame-safe",
                "title": "Pha an toàn khi điểm sát",
                "how": "Khi điểm sát, ưu tiên cầu cao sâu và đẩy vào giữa hai người hơn là đập liều hay bỏ nhỏ quá sát.",
                "term": "Đánh an toàn khi điểm sát",
                "term_en": "safe shots at deuce",
                "searches": [
                    ("Cách làm", "chiến thuật cầu lông khi điểm sát"),
                    ("Lỗi hay gặp", "sửa lỗi tự đánh hỏng cầu lông"),
                    ("Video quốc tế", "badminton tactics at deuce"),
                ],
            },
        ],
    },
    {
        "id": "doubles",
        "name": "Phối hợp đánh đôi",
        "why": "Đánh đôi thắng nhờ đứng đúng chỗ: tấn công trước – sau, phòng thủ dàn ngang.",
        "drills": [
            {
                "id": "doubles-shape",
                "title": "Tấn công trước – sau, phòng thủ ngang",
                "how": "Khi mình đánh cầu xuống: một người lên lưới, một người lùi sau. Khi phải đánh cầu lên: hai người dàn ngang. Đánh chậm 10 phút chỉ để tập đứng đúng chỗ.",
                "term": "Đội hình trước – sau, phòng thủ ngang",
                "term_en": "front-back attack · side-by-side defence",
                "searches": [
                    ("Cách làm", "đội hình tấn công trước sau phòng thủ ngang đánh đôi cầu lông"),
                    ("Lỗi hay gặp", "lỗi đứng sai vị trí đánh đôi cầu lông"),
                    ("Video quốc tế", "badminton doubles front back side by side"),
                ],
            },
            {
                "id": "doubles-rotate",
                "title": "Xoay vòng sau khi đập",
                "how": "Người đập tiếp tục theo cầu lên; đồng đội dạt sang lấp chỗ trống phía sau. Hai người gọi nhau to tiếng để khỏi tranh cầu.",
                "term": "Xoay vòng đánh đôi",
                "term_en": "doubles rotation",
                "searches": [
                    ("Cách làm", "xoay vòng đánh đôi cầu lông"),
                    ("Lỗi hay gặp", "tranh cầu đánh đôi cầu lông cách tránh"),
                    ("Video quốc tế", "badminton doubles rotation tutorial"),
                ],
            },
        ],
    },
]

FOCUS_IDS = [f["id"] for f in FOCUS]
DRILL_IDS = [d["id"] for f in FOCUS for d in f["drills"]]


def _load_videos() -> Dict[str, List[List[str]]]:
    path = Path(__file__).resolve().parent / "tiktok_videos.json"
    return json.loads(path.read_text(encoding="utf-8"))["videos"]


TIKTOK_VIDEOS = _load_videos()


def videos_for(item_id: str) -> List[Dict[str, str]]:
    """The chosen TikTok videos of a drill or a recycling idea, the main one first. A link to one
    video is the only TikTok link that opens on every phone (24/12/2026)."""
    return [
        {"url": f"https://www.tiktok.com/@{channel}/video/{video}", "label": label, "channel": channel}
        for channel, video, label in TIKTOK_VIDEOS.get(item_id, [])
    ]


def search_links(query: str, youtube_query: str = "") -> Dict[str, str]:
    return {"tiktok": TIKTOK_SEARCH + quote(query), "youtube": YOUTUBE_SEARCH + quote(youtube_query or query) + YOUTUBE_SHORT_FILTER}


def catalog(overrides: Optional[Dict[str, Dict[str, str]]] = None) -> List[Dict[str, Any]]:
    """FOCUS with ready links: a chosen video when the owner pasted one, else a search."""
    overrides = overrides or {}
    out = []
    for focus in FOCUS:
        drills = []
        for drill in focus["drills"]:
            chosen = overrides.get(drill["id"]) or {}
            searches = [{"label": label, "query": q, **search_links(q)} for label, q in drill["searches"]]
            search = searches[0]
            drills.append(
                {
                    "id": drill["id"],
                    "title": drill["title"],
                    "how": drill["how"],
                    "term": drill["term"],
                    "term_en": drill["term_en"],
                    "searches": searches,
                    "videos": videos_for(drill["id"]),
                    "tiktok": chosen.get("tiktok") or search["tiktok"],
                    "tiktok_chosen": bool(chosen.get("tiktok")),
                    "youtube": chosen.get("youtube") or search["youtube"],
                    "youtube_chosen": bool(chosen.get("youtube")),
                    "tiktok_search": search["tiktok"],
                    "youtube_search": search["youtube"],
                }
            )
        out.append({"id": focus["id"], "name": focus["name"], "why": focus["why"], "drills": drills})
    return out


# ---------- What the matches say ----------


def _sides(match: Dict[str, Any], member_id: int):
    a = [int(x) for x in match["side_a"]]
    b = [int(x) for x in match["side_b"]]
    if member_id in a:
        return "a", a, b
    if member_id in b:
        return "b", b, a
    return None, a, b


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def player_matches(matches: Iterable[Dict[str, Any]], deltas: Dict[Any, Dict[str, Any]], member_id: int) -> List[Dict[str, Any]]:
    """The player's matches in play order, each with: won, points (Elo change), games
    [(mine, theirs)], partner count and the average rating of both sides before it."""
    member_id = int(member_id)
    ratings: Dict[int, int] = {}
    rows: List[Dict[str, Any]] = []
    for match in matches:
        d = deltas.get(match.get("id")) or {"a": 0, "b": 0}
        key, mine, theirs = _sides(match, member_id)
        if key:
            sets = []
            for pair in match.get("set_scores") or []:
                try:
                    x, y = int(pair[0]), int(pair[1])
                except (TypeError, ValueError, IndexError):
                    continue
                sets.append((x, y) if key == "a" else (y, x))
            rows.append(
                {
                    "played_at": str(match.get("played_at") or ""),
                    "won": str(match.get("winner") or "").upper() == key.upper(),
                    "points": int(d.get(key) or 0),
                    "games": sets,
                    "doubles": len(mine) == 2,
                    "mine_rating": _mean([ratings.get(p, BASE_RATING) for p in mine]),
                    "their_rating": _mean([ratings.get(p, BASE_RATING) for p in theirs]),
                }
            )
        for p in match["side_a"]:
            ratings[int(p)] = ratings.get(int(p), BASE_RATING) + int(d.get("a") or 0)
        for p in match["side_b"]:
            ratings[int(p)] = ratings.get(int(p), BASE_RATING) + int(d.get("b") or 0)
    return rows


def coach_notes(
    matches: Iterable[Dict[str, Any]],
    deltas: Dict[Any, Dict[str, Any]],
    member_id: int,
    name: str,
    since: str,
) -> Dict[str, Any]:
    """Notes for one player from their saved matches. `since` = start of the progress
    window ("YYYY-MM-DD HH:MM:SS", 30 days ago in VN time)."""
    rows = player_matches(matches, deltas, member_id)
    window = [r for r in rows if r["played_at"] >= since]
    progress = {
        "days": PROGRESS_DAYS,
        "change": sum(r["points"] for r in window),
        "matches": len(window),
        "wins": sum(1 for r in window if r["won"]),
    }
    good: List[Dict[str, Any]] = []
    focus: List[Dict[str, Any]] = []
    info: List[Dict[str, Any]] = []
    if not rows:
        return {"notes": [], "suggested": [], "progress": progress}

    if len(rows) < 5:
        info.append({"tone": "info", "text": f"{name} mới có {len(rows)} trận được lưu — điểm còn dao động nhiều. Thêm vài trận nữa thì nhận xét mới chính xác.", "focus": []})

    if progress["matches"] >= 2:
        if progress["change"] > 0:
            good.append({"tone": "good", "text": f"30 ngày qua {name} +{progress['change']} điểm sau {progress['matches']} trận (thắng {progress['wins']}).", "focus": []})
        elif progress["wins"]:
            info.append({"tone": "info", "text": f"30 ngày qua {name} đánh {progress['matches']} trận, thắng {progress['wins']}.", "focus": []})

    recent = rows[-RECENT_MATCHES:]
    last5, prev5 = rows[-5:], rows[-10:-5]
    if len(prev5) == 5:
        w_now, w_before = sum(r["won"] for r in last5), sum(r["won"] for r in prev5)
        if w_now - w_before >= 2:
            good.append({"tone": "good", "text": f"5 trận gần nhất {name} thắng {w_now}, 5 trận trước đó chỉ thắng {w_before}. Đang lên tay thật.", "focus": []})

    underdog = [r for r in recent if r["won"] and r["their_rating"] - r["mine_rating"] >= STRONGER_GAP]
    if underdog:
        gap = round(_mean([r["their_rating"] - r["mine_rating"] for r in underdog]))
        good.append({"tone": "good", "text": f"{name} đã thắng {len(underdog)} trận trước đội có điểm cao hơn mình (trung bình hơn {gap} điểm).", "focus": []})

    losses = [r for r in rows[-10:] if not r["won"]]
    if len(losses) >= 3:
        gaps = [r["their_rating"] - r["mine_rating"] for r in losses]
        if _mean(gaps) >= STRONGER_GAP:
            info.append(
                {
                    "tone": "info",
                    "text": f"{len(losses)} trận thua gần đây phần lớn gặp đội mạnh hơn (điểm trung bình cao hơn ~{round(_mean(gaps))}). Thua đội mạnh hơn thì bị trừ ít điểm — vẫn là trận đáng đánh.",
                    "focus": [],
                }
            )

    lost_games = [(m, t) for r in recent for (m, t) in r["games"] if m < t]
    close = [g for g in lost_games if g[1] - g[0] <= CLOSE_GAP]
    heavy = [g for g in lost_games if g[1] - g[0] >= HEAVY_GAP]
    if len(close) >= 2:
        focus.append(
            {
                "tone": "focus",
                "text": f"{len(close)} ván thua gần đây chỉ cách 2–3 điểm. Khoảng cách nhỏ hơn {name} nghĩ: thường là vài pha cuối ván.",
                "question": "Cuối ván hay mất điểm vì đánh vội, hay vì hụt hơi?",
                "focus": ["endgame", "stamina"],
            }
        )
    if len(heavy) >= 2:
        focus.append(
            {
                "tone": "focus",
                "text": f"{len(heavy)} ván thua cách từ {HEAVY_GAP} điểm trở lên. Ván thua đậm thường bắt đầu từ giao cầu hỏng hoặc đỡ giao cầu bị ép.",
                "question": "Có hay mất điểm ngay ở pha giao cầu hoặc đỡ giao cầu không?",
                "focus": ["serve", "defense"],
            }
        )
    turned = [r for r in recent if not r["won"] and len(r["games"]) >= 2 and r["games"][0][0] > r["games"][0][1]]
    if len(turned) >= 2:
        focus.append(
            {
                "tone": "focus",
                "text": f"{len(turned)} lần thắng ván đầu rồi thua cả trận.",
                "question": "Sang ván sau thấy hụt hơi, hay đối thủ đổi cách đánh?",
                "focus": ["stamina", "endgame"],
            }
        )

    singles = [r for r in rows if not r["doubles"]]
    doubles = [r for r in rows if r["doubles"]]
    if len(singles) >= 3 and len(doubles) >= 3:
        rs = round(100 * sum(r["won"] for r in singles) / len(singles))
        rd = round(100 * sum(r["won"] for r in doubles) / len(doubles))
        if rd - rs >= 25:
            focus.append(
                {
                    "tone": "focus",
                    "text": f"Đánh đôi {name} thắng {rd}%, đánh đơn {rs}%. Đánh đơn phải tự phủ cả sân.",
                    "question": "Đánh đơn thường bị đối thủ kéo chạy góc nào nhất?",
                    "focus": ["footwork", "stamina", "clear"],
                }
            )
        elif rs - rd >= 25:
            focus.append(
                {
                    "tone": "focus",
                    "text": f"Đánh đơn {name} thắng {rs}%, đánh đôi {rd}%. Đánh đôi cần đứng đúng chỗ với đồng đội.",
                    "question": "Khi đánh đôi có hay tranh cầu hoặc để trống giữa hai người không?",
                    "focus": ["doubles", "net"],
                }
            )

    notes = (good + focus + info)[:MAX_NOTES]
    suggested: List[str] = []
    for note in focus:
        for fid in note["focus"]:
            if fid not in suggested:
                suggested.append(fid)
    return {"notes": notes, "suggested": suggested, "progress": progress}


def progress_board(
    matches: Iterable[Dict[str, Any]], deltas: Dict[Any, Dict[str, Any]], since: str, players: Iterable[int]
) -> List[Dict[str, Any]]:
    """Points gained in the window for each player who played in it, most gained first
    (ties: more matches first). Everyone starts the window at 0, whatever their level."""
    allowed = {int(p) for p in players}
    board: Dict[int, Dict[str, int]] = {}
    for match in matches:
        if str(match.get("played_at") or "") < since:
            continue
        d = deltas.get(match.get("id")) or {"a": 0, "b": 0}
        for key in ("a", "b"):
            won = str(match.get("winner") or "").upper() == key.upper()
            for p in match["side_" + key]:
                p = int(p)
                if p not in allowed:
                    continue
                rec = board.setdefault(p, {"member_id": p, "change": 0, "matches": 0, "wins": 0})
                rec["change"] += int(d.get(key) or 0)
                rec["matches"] += 1
                rec["wins"] += int(won)
    rows = sorted(board.values(), key=lambda r: (-r["change"], -r["matches"], r["member_id"]))
    for i, row in enumerate(rows):
        row["rank"] = i + 1
    return rows
