"""Public, search-engine friendly pages (server-rendered HTML, no JavaScript needed).

/vot-cau-long          racket / string / shuttle guide built from advisor_catalog.json
/luat-cau-long-3x15    BWF's 3x15 scoring (approved 25 Apr 2026, in force 4 Jan 2027)

They bring players in from Google and send them to the interactive advisor and the app.
Shop links go through the owner's affiliate template, marked rel="sponsored nofollow".

The same pages are also built as static files for GitHub Pages (tools/build_pages.py):
Botkeep's proxy sends "X-Robots-Tag: noindex" on *.bot-keep.xyz, so Google cannot index the
server copies. The static copy gets absolute links (LINKS) and no shop links.
"""

from html import escape
from typing import Any, Dict, Iterable, List, Sequence

from advisor import BALANCE_LABEL, FLEX_LABEL, shop_search_url, wrap_link

SITE_NAME = "SmashPay"
# The picture Facebook and Zalo show for a link; the same full address is in static/index.html.
SHARE_IMAGE = "https://smashpay.bot-keep.xyz/static/img/chia-se.jpg"
LEVEL_ORDER = ("new", "casual", "intermediate", "advanced")
LEVEL_TITLE = {
    "new": "Vợt cho người mới chơi",
    "casual": "Vợt cho người chơi phong trào",
    "intermediate": "Vợt cho người chơi khá",
    "advanced": "Vợt cho người chơi thi đấu",
}
LEVEL_TIP = {
    "new": "Ưu tiên vợt nhẹ (4U–5U), thân dẻo, cân bằng hoặc hơi nhẹ đầu: dễ vung, ít đau tay, dễ học kỹ thuật.",
    "casual": "Chọn theo lối đánh: thích đập thì hơi nặng đầu, đánh đôi phản tạt thì nhẹ đầu, chưa rõ thì cân bằng. Thân dẻo đến trung bình là dễ chịu nhất.",
    "intermediate": "Đã có lực cổ tay ổn định thì có thể lên thân trung bình–cứng để cầu đi chính xác hơn; vẫn nên thử trước khi mua.",
    "advanced": "Vợt thân cứng, nặng đầu cho cú đập uy lực hoặc nhẹ đầu cho tốc độ — cần kỹ thuật và lực tay tốt, căng cước cao.",
}
GRADE_TITLE = {"training": "Tập luyện", "club": "Phong trào", "tournament": "Thi đấu"}

# Where each link points. The server pages use these relative paths; the static copy passes
# absolute ones (app on Botkeep, guides on GitHub Pages).
SERVER_LINKS = {
    "home": "/",
    "app": "/",
    "advisor": "/#tu-van-vot",
    "rules_app": "/#luat",
    "racket": "/vot-cau-long",
    "rules": "/luat-cau-long-3x15",
    "favicon": "/static/favicon.svg",
    "privacy": "/quyen-rieng-tu",
    "terms": "/dieu-khoan",
}

PAGE_CSS = """
*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;color:#0f172a;
background:linear-gradient(180deg,#f0fdf4 0%,#ffffff 40%);line-height:1.6}
a{color:#047857}header,main,footer{max-width:920px;margin:0 auto;padding:0 16px}
header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-top:14px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.2rem;color:#065f46;text-decoration:none}
.brand img{width:36px;height:36px}.cta-top{padding:8px 14px;border-radius:999px;background:#059669;color:#fff;
text-decoration:none;font-weight:700;font-size:.9rem;white-space:nowrap}
h1{font-size:1.75rem;line-height:1.25;color:#065f46;margin:22px 0 8px}h2{color:#065f46;margin:28px 0 8px;font-size:1.3rem}
h3{margin:18px 0 6px;font-size:1.05rem}.lead{font-size:1.02rem;color:#334155}.muted{color:#64748b;font-size:.88rem}
.tip{padding:10px 14px;border-radius:14px;background:#ecfdf5;border:1px solid #a7f3d0}
.cta{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}.btn{display:inline-flex;align-items:center;gap:6px;padding:10px 16px;
border-radius:14px;font-weight:700;text-decoration:none}.btn-main{background:#059669;color:#fff}.btn-soft{background:#fdf2f8;color:#9d174d;border:1px solid #fbcfe8}
.table-wrap{overflow-x:auto;border:1px solid #e2e8f0;border-radius:14px;background:#fff}
table{width:100%;border-collapse:collapse;font-size:.9rem}th,td{padding:8px 10px;text-align:left;border-bottom:1px solid #f1f5f9;vertical-align:top}
th{background:#f8fafc;color:#475569;font-size:.8rem}td small{color:#64748b}.price{white-space:nowrap;font-weight:700;color:#be185d}
.buy{white-space:nowrap;font-size:.82rem}.ad-tag{display:block;font-size:.7rem;color:#6b7280;margin-top:2px}.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
.card{padding:12px 14px;border-radius:16px;background:#fff;border:1px solid #e2e8f0}.card strong{color:#065f46}
.faq dt{font-weight:700;margin-top:12px}.faq dd{margin:4px 0 0}footer{padding:28px 16px 40px;color:#64748b;font-size:.85rem}
.compare td:first-child{font-weight:700}.new{color:#be185d;font-weight:800}
"""


def _vnd(value: int) -> str:
    return f"{int(value):,}".replace(",", ".") + "đ"


def _price(pair: Sequence[int]) -> str:
    low, high = int(pair[0]), int(pair[-1])
    return _vnd(low) if low == high else f"{_vnd(low)} – {_vnd(high)}"


def _page(base_url: str, path: str, title: str, description: str, body: str, links: Dict[str, str] = SERVER_LINKS, og_type: str = "article") -> str:
    canonical = base_url.rstrip("/") + path
    L = {k: escape(v) for k, v in links.items()}
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}" />
<link rel="canonical" href="{escape(canonical)}" />
<meta property="og:type" content="{escape(og_type)}" />
<meta property="og:title" content="{escape(title)}" />
<meta property="og:description" content="{escape(description)}" />
<meta property="og:url" content="{escape(canonical)}" />
<meta property="og:site_name" content="{SITE_NAME}" />
<meta property="og:image" content="{SHARE_IMAGE}" />
<link rel="icon" type="image/svg+xml" href="{L['favicon']}" />
<style>{PAGE_CSS}</style>
</head>
<body>
<header>
  <a class="brand" href="{L['home']}"><img src="{L['favicon']}" alt="" />{SITE_NAME}</a>
  <a class="cta-top" href="{L['app']}">Chia tiền cầu lông miễn phí</a>
</header>
<main>
{body}
</main>
<footer>
  <p>{SITE_NAME} — chia tiền sân, cầu sau mỗi buổi trong 1 phút bằng VietQR, xếp hạng Elo và giải mini cho nhóm cầu lông. Miễn phí.</p>
  <p><a href="{L['racket']}">Chọn vợt cầu lông</a> · <a href="{L['rules']}">Luật cầu lông 3×15</a> · <a href="{L['app']}">Mở ứng dụng</a></p>
  <p><a href="{escape(links.get('privacy', '/quyen-rieng-tu'))}">Quyền riêng tư</a> · <a href="{escape(links.get('terms', '/dieu-khoan'))}">Điều khoản</a></p>
</footer>
</body>
</html>"""


def _shop_link(words: Sequence[str], link_template: str, shop: bool = True) -> str:
    if not shop:
        return ""
    url = wrap_link(shop_search_url(*words), link_template)
    # Rà 20/12/2026 (E4, Luật Quảng cáo 75/2025): the label sits next to every money link.
    return (
        f'<a class="buy" href="{escape(url)}" rel="sponsored nofollow noopener" target="_blank">Xem giá shop</a>'
        '<small class="ad-tag">Link tiếp thị</small>'
    )


def racket_guide(
    catalog: Dict[str, Any],
    base_url: str,
    link_template: str = "",
    links: Dict[str, str] = SERVER_LINKS,
    shop: bool = True,
    path: str = "/vot-cau-long",
) -> str:
    """shop=False leaves out every shop link (the static copy on GitHub Pages sells nothing)."""
    L = {k: escape(v) for k, v in links.items()}
    meta = catalog.get("meta", {})
    rackets: List[Dict[str, Any]] = catalog.get("rackets", [])
    sections = []
    for level in LEVEL_ORDER:
        rows = sorted((r for r in rackets if level in r.get("levels", [])), key=lambda r: (int(r["price_vnd"][0]), r["brand"], r["model"]))
        if not rows:
            continue
        body_rows = "".join(
            f"""<tr>
<td><strong>{escape(r['brand'])} {escape(r['model'])}</strong><br><small>{escape(r.get('note_vi', ''))}</small></td>
<td class="price">{_price(r['price_vnd'])}</td>
<td>{escape(', '.join(r.get('weights', [])))}</td>
<td>{escape(BALANCE_LABEL.get(r.get('balance', ''), ''))}<br><small>{escape(FLEX_LABEL.get(r.get('flex', ''), ''))}</small></td>
{f"<td>{_shop_link(('vợt', r['brand'], r['model'], 'chính hãng'), link_template)}</td>" if shop else ""}
</tr>"""
            for r in rows
        )
        sections.append(
            f"""<h2 id="{level}">{escape(LEVEL_TITLE[level])}</h2>
<p class="tip">{escape(LEVEL_TIP[level])}</p>
<div class="table-wrap"><table>
<thead><tr><th>Vợt</th><th>Giá tham khảo</th><th>Trọng lượng</th><th>Cân bằng · thân</th>{"<th></th>" if shop else ""}</tr></thead>
<tbody>{body_rows}</tbody></table></div>"""
        )
    strings = "".join(
        f"""<div class="card"><strong>{escape(s['brand'])} {escape(s['model'])}</strong>
<div class="price">{_price(s['price_vnd_per_set'])} / bộ</div><p class="muted">{escape(s.get('note_vi', ''))}</p>
{_shop_link(('cước', s['brand'], s['model'], 'chính hãng'), link_template, shop)}</div>"""
        for s in catalog.get("strings", [])
    )
    shuttles = "".join(
        f"""<div class="card"><strong>{escape(c['model'])}</strong> <small class="muted">· {escape(GRADE_TITLE.get(c.get('grade', ''), ''))}</small>
<div class="price">{_price(c['price_vnd_per_tube'])} / ống</div><p class="muted">{escape(c.get('note_vi', ''))}</p>
{_shop_link(('ống cầu lông', c.get('brand', ''), c['model']), link_template, shop)}</div>"""
        for c in catalog.get("shuttles", [])
    )
    count = len(rackets)
    body = f"""
<h1>Chọn vợt cầu lông theo trình độ và ngân sách</h1>
<p class="lead">{count} mẫu vợt Yonex, Li-Ning, Victor và hãng giá tốt được xếp theo trình độ người chơi, kèm trọng lượng, độ cân bằng, độ cứng thân và giá bán tham khảo. Muốn gợi ý đúng tay mình (lối đánh, đánh đơn/đôi, sức tay, đau khuỷu)? Dùng mục tư vấn tương tác — trả lời vài câu là có 4 cây hợp nhất kèm cước và độ căng.</p>
<div class="cta"><a class="btn btn-main" href="{L['advisor']}">Tư vấn chọn vợt cho riêng bạn</a><a class="btn btn-soft" href="{L['rules']}">Luật tính điểm 3×15 mới</a></div>
<h2>Đọc thông số vợt trong 1 phút</h2>
<div class="cards">
<div class="card"><strong>Trọng lượng (U)</strong><p class="muted">Số U càng lớn vợt càng nhẹ: 3U ~85–89g, 4U ~80–84g, 5U ~75–79g. Người mới, nữ, đánh đôi nên chọn 4U–5U.</p></div>
<div class="card"><strong>Cân bằng</strong><p class="muted">Nặng đầu: đập mạnh, hợp đánh đơn/tấn công. Nhẹ đầu: phản tạt nhanh, hợp đánh đôi. Cân bằng: dễ dùng cho mọi lối.</p></div>
<div class="card"><strong>Độ cứng thân</strong><p class="muted">Thân dẻo trợ lực, đỡ đau tay, hợp người mới. Thân cứng cầu đi chính xác hơn nhưng cần lực cổ tay tốt.</p></div>
<div class="card"><strong>Độ căng cước</strong><p class="muted">Người mới 9–10kg (20–22 lbs), phong trào 10–11kg, khá trở lên 11–12kg+. Căng quá tay dễ đau và dễ đứt cước.</p></div>
</div>
{''.join(sections)}
<h2 id="cuoc">Cước (dây) cầu lông phổ biến</h2>
<div class="cards">{strings}</div>
<h2 id="cau">Quả cầu cho buổi đánh nhóm</h2>
<div class="cards">{shuttles}</div>
<p class="muted">{escape(meta.get('price_basis', ''))} Giá có thể thay đổi theo shop và thời điểm.{" Một số liên kết “Xem giá shop” là liên kết tiếp thị: bạn mua qua đó, SmashPay có thể nhận hoa hồng nhỏ mà không làm bạn tốn thêm tiền." if shop else ""}</p>
<div class="cta"><a class="btn btn-main" href="{L['advisor']}">Mở tư vấn tương tác</a><a class="btn btn-soft" href="{L['app']}">Chia tiền sân cầu cho nhóm</a></div>
"""
    return _page(
        base_url,
        path,
        "Chọn vợt cầu lông 2026 theo trình độ & ngân sách — Yonex, Li-Ning, Victor | SmashPay",
        f"So sánh {count} vợt cầu lông cho người mới, phong trào, khá và thi đấu: trọng lượng, cân bằng, độ cứng, giá tham khảo. Kèm gợi ý cước, độ căng và quả cầu.",
        body,
        links,
    )


def rules_3x15(base_url: str, links: Dict[str, str] = SERVER_LINKS, path: str = "/luat-cau-long-3x15") -> str:
    L = {k: escape(v) for k, v in links.items()}
    body = f"""
<h1>Luật cầu lông 3×15: cách tính điểm mới của BWF từ 4/1/2027</h1>
<p class="lead">Ngày 25/4/2026, đại hội thường niên của Liên đoàn Cầu lông Thế giới (BWF) thông qua thể thức <strong>3 ván 15 điểm</strong> thay cho 3 ván 21 điểm. Thể thức mới áp dụng cho giải đấu từ <strong>ngày 4/1/2027</strong>. Dưới đây là những gì thay đổi và những gì giữ nguyên.</p>
<div class="cta"><a class="btn btn-main" href="{L['rules_app']}">Tra luật cầu lông đầy đủ</a><a class="btn btn-soft" href="{L['app']}">Bảng điểm có sẵn chế độ 15 điểm</a></div>
<h2>So sánh 3×21 và 3×15</h2>
<div class="table-wrap"><table class="compare">
<thead><tr><th></th><th>3×21 (đến hết 2026)</th><th>3×15 (từ 4/1/2027)</th></tr></thead>
<tbody>
<tr><td>Điểm thắng một ván</td><td>21</td><td class="new">15</td></tr>
<tr><td>Hòa sát nút</td><td>20–20 phải hơn 2 điểm</td><td class="new">14–14 phải hơn 2 điểm</td></tr>
<tr><td>Điểm trần (ai chạm trước thắng)</td><td>30 (29–29 → điểm 30 quyết định)</td><td class="new">21 (20–20 → điểm 21 quyết định)</td></tr>
<tr><td>Nghỉ giữa ván</td><td>Khi một bên đạt 11</td><td class="new">Khi một bên đạt 8</td></tr>
<tr><td>Đổi sân ở ván quyết định</td><td>Khi một bên đạt 11</td><td class="new">Khi một bên đạt 8</td></tr>
<tr><td>Số ván</td><td>Thắng 2 trong 3 ván</td><td>Thắng 2 trong 3 ván</td></tr>
<tr><td>Cách tính điểm</td><td>Mỗi pha cầu đều tính điểm (rally point)</td><td>Giữ nguyên rally point</td></tr>
</tbody></table></div>
<h2>Những luật không đổi</h2>
<ul>
<li>Bên thắng pha cầu được 1 điểm và giành quyền giao cầu.</li>
<li>Điểm của bên giao là số chẵn thì giao từ ô bên phải, số lẻ thì từ ô bên trái.</li>
<li>Khi giao cầu, cả quả cầu phải thấp hơn 1,15m tính từ mặt sân tại thời điểm vợt chạm cầu.</li>
<li>Cầu chạm lưới mà vẫn qua và rơi đúng ô là hợp lệ, kể cả lúc giao cầu. Cầu mắc lại trên lưới: lúc giao cầu là lỗi của bên giao, còn khi đang đánh thì đánh lại (let).</li>
</ul>
<h2>Nhóm đánh phong trào có nên chuyển sang 15 điểm?</h2>
<p>Ván 15 điểm ngắn hơn ván 21 điểm, nên một buổi 2 tiếng sẽ có nhiều lượt người được vào sân hơn — rất hợp nhóm đông người phải ngồi chờ. Điểm 8 (nghỉ, đổi sân) và trần 21 là hai mốc dễ quên nhất; Bảng điểm của SmashPay đã tự nhắc hai mốc này khi chọn chế độ 15 điểm.</p>
<h2>Câu hỏi thường gặp</h2>
<dl class="faq">
<dt>3×15 áp dụng từ khi nào?</dt><dd>BWF thông qua ngày 25/4/2026, áp dụng cho thi đấu từ 4/1/2027. Giải phong trào trong nước có thể áp dụng theo lịch của ban tổ chức.</dd>
<dt>14–14 thì đánh tới bao nhiêu?</dt><dd>Phải hơn 2 điểm (16–14, 17–15...), nhưng không quá 21: nếu 20–20 thì ai được điểm 21 trước thắng ván.</dd>
<dt>Nghỉ giữa ván lúc nào?</dt><dd>Khi một bên đạt 8 điểm (trước đây là 11). Ở ván thứ 3, hai bên đổi sân cũng tại điểm 8.</dd>
<dt>Có thay đổi luật giao cầu không?</dt><dd>Không. Thay đổi chỉ nằm ở số điểm của ván, mốc nghỉ và điểm trần.</dd>
</dl>
<p class="muted">Nguồn: thông cáo của BWF (bwfbadminton.com) ngày 25/4/2026 và 26/4/2026 về việc thông qua và các thay đổi chính của thể thức 3×15.</p>
<div class="cta"><a class="btn btn-main" href="{L['app']}">Dùng Bảng điểm & chia tiền miễn phí</a><a class="btn btn-soft" href="{L['racket']}">Chọn vợt cầu lông</a></div>
"""
    return _page(
        base_url,
        path,
        "Luật cầu lông 3×15 mới của BWF (từ 4/1/2027): 15 điểm, nghỉ ở điểm 8, trần 21 | SmashPay",
        "BWF thông qua thể thức 3 ván 15 điểm từ 4/1/2027: 14–14 phải hơn 2 điểm, trần 21, nghỉ giữa ván và đổi sân ở điểm 8. So sánh với 3×21 và câu hỏi thường gặp.",
        body,
        links,
    )


def landing_page(base_url: str, links: Dict[str, str], racket_count: int, path: str = "/") -> str:
    """Front page of the static guide site: what SmashPay does, then the two guides."""
    L = {k: escape(v) for k, v in links.items()}
    features = (
        ("Chia tiền sân, cầu trong 1 phút", "Nhập tiền sân, cầu, nước; app tính mỗi người phải trả bao nhiêu, ai chuyển cho ai, kèm mã VietQR đúng số tiền."),
        ("Quỹ nhóm minh bạch", "Nộp quỹ, trừ quỹ theo buổi, báo khi quỹ sắp cạn. Mỗi người mở 1 link chung là xem được số dư của chính mình."),
        ("Ghi tên buổi tới", "Gửi 1 link vào nhóm Zalo: ai đi thì ghi tên, hết chỗ thì vào danh sách chờ, bận thì nhường chỗ."),
        ("Bảng điểm & xếp hạng nhóm", "Bảng điểm có chế độ 15 điểm mới, lưu trận, xếp hạng Elo, bảng tiến bộ 30 ngày và chia cặp cân sức."),
        ("Giải mini trong nhóm", "Vòng tròn hoặc loại trực tiếp, tự xếp lịch, nhập tỷ số, ra ảnh kết quả gửi nhóm."),
        ("Tư vấn chọn vợt, cước, cầu", f"Trả lời vài câu về trình độ, lối đánh, ngân sách là có gợi ý hợp tay trong {racket_count} mẫu vợt."),
    )
    cards = "".join(f'<div class="card"><strong>{escape(t)}</strong><p class="muted">{escape(d)}</p></div>' for t, d in features)
    body = f"""
<h1>SmashPay — chia tiền cầu lông cho nhóm, miễn phí</h1>
<p class="lead">Ứng dụng web cho nhóm đánh cầu lông phong trào: chia tiền sân và cầu sau mỗi buổi bằng VietQR, quỹ nhóm, ghi tên buổi tới, bảng điểm, xếp hạng và giải mini. Mở trên trình duyệt điện thoại, không cần cài đặt.</p>
<div class="cta"><a class="btn btn-main" href="{L['app']}">Mở SmashPay</a><a class="btn btn-soft" href="{L['advisor']}">Tư vấn chọn vợt</a></div>
<h2>Nhóm cầu lông dùng SmashPay để làm gì?</h2>
<div class="cards">{cards}</div>
<h2>Hướng dẫn cầu lông</h2>
<div class="cards">
<div class="card"><strong><a href="{L['racket']}">Chọn vợt cầu lông theo trình độ và ngân sách</a></strong><p class="muted">{racket_count} mẫu vợt Yonex, Li-Ning, Victor xếp theo trình độ, kèm trọng lượng, cân bằng, độ cứng, giá tham khảo, cước và quả cầu.</p></div>
<div class="card"><strong><a href="{L['rules']}">Luật cầu lông 3×15 mới của BWF</a></strong><p class="muted">15 điểm một ván từ 4/1/2027: 14–14 phải hơn 2 điểm, trần 21, nghỉ giữa ván ở điểm 8. So sánh với 3×21.</p></div>
</div>
<h2>Câu hỏi thường gặp</h2>
<dl class="faq">
<dt>SmashPay có mất phí không?</dt><dd>Miễn phí. Sau này nếu có gói trả phí thì app báo rõ giá trước, không tự trừ tiền.</dd>
<dt>Có phải cài ứng dụng không?</dt><dd>Không. Mở link trên trình duyệt điện thoại, có thể thêm vào màn hình chính để mở nhanh như app.</dd>
<dt>SmashPay có giữ tiền của nhóm không?</dt><dd>Không. Tiền chuyển thẳng từ tài khoản người trả sang tài khoản người nhận qua VietQR; app chỉ tính và ghi lại ai đã trả.</dd>
</dl>
<div class="cta"><a class="btn btn-main" href="{L['app']}">Bắt đầu chia tiền cho nhóm</a></div>
"""
    return _page(
        base_url,
        path,
        "SmashPay — chia tiền sân cầu lông, quỹ nhóm, bảng điểm & xếp hạng miễn phí",
        "Ứng dụng web miễn phí cho nhóm cầu lông: chia tiền sân, cầu bằng VietQR, quỹ nhóm, ghi tên buổi tới, bảng điểm 15 điểm, xếp hạng Elo, giải mini và tư vấn chọn vợt.",
        body,
        links,
        og_type="website",
    )


LEGAL_UPDATED = "25/12/2026"


def _contact_html(contact_email: str) -> str:
    email = (contact_email or "").strip()
    if email and "@" in email and " " not in email:
        return f'Gửi câu hỏi về quyền riêng tư tới <a href="mailto:{escape(email)}">{escape(email)}</a>.'
    return "Gửi câu hỏi về quyền riêng tư qua email hỗ trợ hiện trên màn hình đăng nhập Google của SmashPay."


def privacy_page(base_url: str, contact_email: str = "", links: Dict[str, str] = SERVER_LINKS, path: str = "/quyen-rieng-tu",
                 on: Iterable[str] = ()) -> str:
    """`on` = the switches that are on: a sentence about the voice recordings appears only while
    they really pass through the server (22/12/2026)."""
    voice = (
        "<li><strong>Google:</strong> khi bạn đọc điểm bằng giọng nói trong app đã cài ra màn hình chính của iPhone, đoạn ghi âm đi qua máy chủ SmashPay tới Google để đổi thành chữ. SmashPay không lưu đoạn ghi âm.</li>\n"
        if "voice_server" in set(on)
        else ""
    )
    body = f"""
<h1>Chính sách quyền riêng tư</h1>
<p class="lead">SmashPay là ứng dụng miễn phí giúp nhóm cầu lông chia tiền sân, cầu sau mỗi buổi. Trang này nói rõ SmashPay lưu gì, dùng để làm gì, ai xem được và cách xoá. Cập nhật {LEGAL_UPDATED}.</p>
<h2>SmashPay lưu những gì</h2>
<ul>
<li><strong>Dữ liệu nhóm do chủ nhóm và thành viên nhập:</strong> tên nhóm, tên thành viên, giới tính nếu được chọn, số tài khoản và tên chủ tài khoản ngân hàng (để tạo mã VietQR), buổi chơi, khoản chi, ai đã trả, quỹ nhóm, kho cầu, kết quả trận.</li>
<li><strong>Phiếu đăng ký, giải đấu, sổ khách:</strong> tên người ghi tên, trình độ và giới tính tự chọn. Số điện thoại hoặc Zalo chỉ lưu khi bạn tự điền, và chỉ chủ nhóm hoặc ban tổ chức thấy.</li>
<li><strong>Mã máy:</strong> một chuỗi ngẫu nhiên lưu trên điện thoại của bạn để nhận ra máy đã ghi tên, đã điểm danh, đã báo chuyển tiền. Nhiều nơi chỉ lưu bản băm của mã này.</li>
<li><strong>Đăng nhập (không bắt buộc):</strong> mã định danh tài khoản Zalo, Facebook hoặc Google và tên hiển thị. Với Google, SmashPay nhận địa chỉ email lúc bạn đăng nhập nhưng chỉ lưu dạng đã che (ví dụ h•••g@gmail.com), không lưu email đầy đủ. SmashPay không lấy số điện thoại, danh bạ hay bạn bè của bạn.</li>
<li><strong>Nhận tên trong nhóm (không bắt buộc, sau khi đăng nhập):</strong> khi bạn chọn tên của mình trong một nhóm, chủ nhóm thấy tên hiển thị và email đã che của bạn để xác nhận đúng người. App ghi việc nhận, duyệt và gỡ tên vào nhật ký tiền của nhóm, vì từ đó chỉ bạn sửa được số tài khoản nhận tiền của tên này.</li>
<li><strong>Ảnh đại diện và hồ sơ (không bắt buộc):</strong> ai trong nhóm cũng chọn được nhân vật vẽ sẵn cho một tên chưa có người giữ. Sau khi đăng nhập và nhận tên, bạn có thể đặt ảnh thật: bạn tự căn ảnh vào khung tròn, máy thu nhỏ còn 256×256 và bỏ thông tin vị trí chụp trước khi gửi lên. Bạn cũng có thể ghi trình độ, hay đánh nội dung nào, giới tính (chỉ để ghi đúng “Đôi nam” / “Đôi nữ”, có thể chọn “Không nói”), khu vực, giờ hay rảnh và một câu giới thiệu. Ảnh chỉ người trong nhóm của bạn xem được, không có đường link công khai, và chủ nhóm có thể ẩn ảnh trong nhóm. Bạn có thể chọn ảnh bìa vẽ sẵn hoặc ảnh bìa của mình (máy thu nhỏ còn 1280×720, bỏ vị trí chụp); ảnh bìa chỉ hiện trên hồ sơ của bạn. Tin bạn đăng trong nhóm vẫn chỉ người trong nhóm đó xem, và nhóm chỉ thấy trong 24 giờ; nếu bạn ghim Tin, app giữ Tin đó trên hồ sơ để chính bạn xem lại (tối đa 3 Tin), bỏ ghim hoặc xoá là mất. Khi bạn xin vào một kèo ở Tìm kèo, hồ sơ (kể cả ảnh bìa) chỉ gửi cho chủ kèo nếu bạn bật “Gửi kèm hồ sơ của tôi”, kèm số buổi đã đánh và số lần đúng hẹn mà app ghi nhận — bạn tắt được phần số liệu này. Xoá tài khoản đăng nhập là xoá luôn hồ sơ, ảnh và ảnh bìa.</li>
<li><strong>Sổ đồng ý:</strong> lần đầu bạn tạo nhóm, vào nhóm, ghi tên vào một buổi, một giải hoặc xin vào kèo, app hỏi bạn từ 16 tuổi hay dưới 16 tuổi và bạn có đồng ý cho lưu tên, buổi chơi, tiền không. App lưu câu trả lời, giờ trả lời, mã máy dạng băm và đúng câu chữ đã hiện trên màn hình, để chứng minh đã hỏi. Bạn dưới 16 tuổi thì lưu thêm tên ba, mẹ hoặc người giám hộ đã đồng ý. SmashPay không hỏi ngày sinh.</li>
<li><strong>Tin của nhóm (không bắt buộc):</strong> ảnh và một dòng chữ bạn tự đăng ở mục Thành tích. App vẽ lại ảnh trên máy trước khi gửi nên ảnh không mang theo vị trí chụp hay thông tin máy ảnh. Chỉ máy đã vào nhóm xem được; app ghi ai đã xem, ai thả biểu tượng; lời trả lời chỉ người đăng đọc được. Ai thấy ảnh có vấn đề thì bấm “Báo cáo”: ảnh ẩn trên máy người báo, và nếu là ảnh của họ mà họ không đồng ý thì ẩn với cả nhóm tới khi Trưởng nhóm xem; người đăng không được cho biết ai báo. Ảnh và mọi thứ đi kèm tự xoá sau 24 giờ.</li>
<li><strong>Tủ đồ của tôi (không bắt buộc):</strong> vợt, cước, quấn cán, giày bạn tự ghi và ngày thay, để app nhắc đan cước, thay quấn cán theo số buổi. Chưa đăng nhập thì chỉ nằm trên máy. Đã đăng nhập thì lưu theo tài khoản để đổi điện thoại vẫn còn; món ghi từ trước khi đăng nhập chỉ gửi lên khi bạn bấm “Lưu vào tài khoản”. Chỉ bạn xem được, không dùng để quảng cáo; xoá món nào là mất món đó, xoá tài khoản là xoá hết. Nhật ký “Theo dõi cơ thể” thì luôn chỉ nằm trên máy, không gửi đi đâu.</li>
<li><strong>Hộ chiếu trình độ (không bắt buộc, sau khi đăng nhập):</strong> app tính trình của bạn từ trận đã lưu ở nhóm bạn giữ tên và từ phiếu chấm trình của nhóm khác sau buổi bạn đi khách (phiếu của nhóm dùng chung máy với nhóm bạn không tính). Host một nhóm khác chỉ thấy khi bạn bật “Gửi kèm” trong hồ sơ và để bật lúc ghi tên; họ thấy trình, số trận, số phiếu, không thấy bạn chơi ở nhóm nào. Khi bạn vào buổi, app ghi trình đó cạnh tên khách để chia cặp.</li>
<li><strong>Thử thách tháng (không bắt buộc):</strong> khi bạn bấm Tham gia, app đếm các lần bạn tự điểm danh QR trong tháng để biết đã đủ buổi chưa, và giữ mã quà đã phát cho bạn. Nhà tài trợ không nhận tên, số điện thoại hay nhóm của bạn — chỉ biết đã phát bao nhiêu mã.</li>
<li><strong>Mua chung cầu (khi nhóm đặt):</strong> tên và số điện thoại người nhận, sân, ngày giao, số ống. Chỉ gửi cho nhà phân phối khi người đặt bật “Gửi tên + số điện thoại người nhận”, chỉ để giao cầu; số điện thoại tự xoá 30 ngày sau khi giao (hoặc ngay khi đơn huỷ).</li>
<li><strong>Ảnh sân (khi bạn trả lời “Sân có như ảnh không?”):</strong> chỉ câu trả lời Đúng / Khác và lý do bạn chọn. Chỉ hỏi máy đã điểm danh QR ở buổi đặt sân qua app, một lần. Sân chỉ thấy số lượt, không thấy ai trả lời; máy được lưu dạng băm như điểm danh.</li>
<li><strong>Đặt sân (khi host gửi yêu cầu đặt một sân đối tác):</strong> tên và số điện thoại người đặt, chỉ gửi cho sân đó khi người đặt bật “Gửi tên + số điện thoại cho sân”. Sân thấy đủ số khi yêu cầu còn chờ hoặc đã đặt; sau giờ chơi số bị che, và xoá hẳn sau 30 ngày. Sân không thấy tên nhóm nào đã xem tin.</li>
<li><strong>Giữ cầu ở shop (khi kho cầu của nhóm sắp hết):</strong> tên và số điện thoại người lấy, chỉ gửi cho shop đó khi người lấy bật “Gửi tên + số điện thoại cho shop”. Sau ngày lấy số bị xoá, lượt giữ xoá hẳn sau 30 ngày. Với shop nối KiotViet, SmashPay chỉ đọc tên món, giá bán và số tồn kho của shop — không đọc khách hàng, hoá đơn, công nợ hay nhân viên của shop.</li>
<li><strong>Công ty hỗ trợ tiền sân (gói doanh nghiệp):</strong> chỉ khi chính bạn bấm “Mình là nhân viên”, phòng nhân sự của công ty đó xem được tên đăng nhập của bạn, số buổi bạn đi trong tháng (buổi nào có điểm danh QR) và phần công ty trả cho bạn — qua một link chỉ xem do Trưởng nhóm gửi. Phòng nhân sự không thấy số tài khoản, công nợ, trận đấu, trình độ hay Tin của nhóm. Bấm “Mình là khách” thì từ buổi sau tên bạn không còn trong báo cáo.</li>
<li><strong>Hỏi Bông (trò chuyện hỗ trợ, không bắt buộc):</strong> câu bạn gõ được so với các câu trả lời soạn sẵn ngay trên máy bạn, chưa gửi đi đâu. Chỉ khi bạn bấm Gửi, người làm SmashPay mới nhận: chữ bạn viết, ảnh màn hình nếu bạn chọn kèm (máy vẽ lại ảnh nên không mang theo vị trí chụp), loại máy và bản app khi báo lỗi (tắt được), tên bạn đang chọn và số nhóm để trả lời đúng người. Không ai trong nhóm thấy. Bạn xoá được tin của mình bất cứ lúc nào.</li>
<li><strong>Thông báo:</strong> địa chỉ nhận thông báo do trình duyệt cấp, chỉ khi bạn bấm "Bật báo".</li>
<li><strong>Tự đánh dấu khi tiền về (SePay, nếu chủ nhóm tự kết nối):</strong> số tiền, thời gian và mã thanh toán của giao dịch tiền vào. Không lưu nội dung chuyển khoản, số dư hay tài khoản người gửi.</li>
<li><strong>Địa chỉ IP:</strong> giữ trong bộ nhớ máy chủ tối đa một giờ để chặn dò mã nhóm và gửi tin rác. Khi bạn báo cáo một trang trả tiền hay một tin tìm kèo, app lưu bản băm của IP (không đọc ngược ra IP được) để một người không báo cáo nhiều lần.</li>
<li><strong>Số đếm sử dụng:</strong> ví dụ số lần mở một tính năng. Chỉ là con số, không gắn với nhóm, người hay máy nào.</li>
<li><strong>Một câu hỏi cho Trưởng nhóm (không bắt buộc):</strong> khi nhóm đã dùng từ 2 tuần, app có thể hỏi Trưởng nhóm một lần “Nếu không thể dùng SmashPay nữa, bạn sẽ thấy thế nào?” và lợi ích chính SmashPay mang lại. Câu trả lời gắn với nhóm, không có tên người, không ai trong nhóm thấy; chỉ người làm SmashPay xem số tổng để biết nên giữ và sửa phần nào. App cũng ghi nhóm được tạo từ đâu (link giới thiệu của nhóm khác, trang của nhóm khác, link mời của người làm SmashPay) để đếm nhóm mới.</li>
</ul>
<p>SmashPay không giữ tiền, không hỏi mật khẩu ngân hàng, không lấy vị trí GPS. Camera chỉ mở khi bạn bấm dấu + để đăng tin, và tắt ngay khi chụp xong.</p>
<h2>Dùng để làm gì</h2>
<p>Chỉ để chạy các tính năng bạn thấy trong app: tính tiền, hiện số phải trả, tạo mã VietQR, nhắc trả, xếp lịch, xếp hạng. SmashPay <strong>không bán</strong> và <strong>không chuyển</strong> dữ liệu của bạn cho sân, shop hay nhà quảng cáo. Mọi việc khác ngoài chạy các tính năng đó đều tắt sẵn và chỉ bật khi bạn tự bấm, từng việc một: nhận thông báo, đăng nhập, Hồ sơ cầu lông để gợi ý hợp hơn, góp số liệu ẩn danh của nhóm, trả lời câu hỏi cho Trưởng nhóm. Báo cáo thị trường ở mục dưới chỉ có số tổng hợp của nhiều nhóm, không có dữ liệu của riêng ai.</p>
<h2 id="bao-cao-thi-truong">Số liệu ẩn danh cho báo cáo thị trường</h2>
<p>Chỉ nhóm tự bật “Góp số liệu ẩn danh” (tắt sẵn; Trưởng nhóm, Phó nhóm bật hoặc tắt ở <strong>Nhóm → Cài đặt → Nhóm dùng những gì</strong>) thì SmashPay dùng giá và loại cầu nhóm mua, số quả và số người mỗi buổi để làm báo cáo thị trường theo tháng, có thể gửi hoặc bán cho hãng cầu, nhà phân phối. Báo cáo chỉ có số tổng hợp: mỗi ô cộng gộp từ ít nhất 10 nhóm (các nhóm dùng chung máy tính là một), ô ít hơn không hiện; không có tên nhóm, tên người, khu vực hay số tài khoản. Tắt thì từ tháng đó nhóm không vào báo cáo.</p>
<h2>Ai xem được</h2>
<ul>
<li>Máy đã vào nhóm (có mã mời) xem được dữ liệu của nhóm đó. Một số thông tin chỉ chủ nhóm thấy, như số điện thoại khách và sổ hủy muộn.</li>
<li>Link công khai (ghi tên, trả tiền, giải đấu, sổ quỹ) chỉ hiện phần cần thiết, không có danh sách ai chưa trả. Ai có link trả tiền cũng chọn được một tên trong buổi để xem tên đó phải chuyển bao nhiêu và chuyển tới số tài khoản nào, nên chỉ gửi link trong nhóm của bạn. Ở sổ quỹ, mỗi tên chỉ mở được trên một máy.</li>
</ul>
<h2 id="duoi-16-tuoi">Bạn dưới 16 tuổi</h2>
<p>Cần ba, mẹ hoặc người giám hộ đồng ý ngay trên máy đó trước khi dùng. Sau đó máy vẫn chia tiền, xem buổi chơi, xếp hạng trong nhóm như thường, còn đăng Tin, ảnh đại diện thật, đăng nhập, hồ sơ công khai, xin vào kèo người lạ, link mua hàng và quảng cáo thì tắt.</p>
<h2>Dịch vụ bên ngoài SmashPay dùng</h2>
<ul>
<li><strong>Botkeep:</strong> máy chủ chạy SmashPay và lưu cơ sở dữ liệu.</li>
<li><strong>Mã VietQR</strong> do chính SmashPay vẽ trên máy bạn, không gửi số tài khoản đi đâu. Chỉ khi bạn bấm nút mở app ngân hàng, trang chuyển tiếp của VietQR (dl.vietqr.io, Công ty Casso) mới nhận ngân hàng, số tài khoản, số tiền và nội dung để mở đúng app. Logo các app ngân hàng tải từ cdn.vietqr.io.</li>
<li><strong>Zalo, Facebook, Google:</strong> chỉ khi bạn chọn đăng nhập bằng họ.</li>
<li><strong>Nhập điểm bằng giọng nói</strong> (chỉ khi bạn bấm micro trên Bảng điểm): trình duyệt của bạn tự đổi giọng nói thành chữ, thường bằng dịch vụ của Google (Chrome) hoặc Apple (Safari). SmashPay chỉ nhận chữ ngay trên máy bạn, không nhận và không lưu đoạn ghi âm.</li>
{voice}<li><strong>Dịch vụ thông báo của trình duyệt</strong> (Google, Mozilla, Apple, Microsoft): khi bạn bật báo.</li>
<li><strong>SePay:</strong> khi chủ nhóm tự kết nối tài khoản của mình. SePay thấy mọi giao dịch của tài khoản đã kết nối, nên app khuyên dùng một tài khoản riêng cho tiền nhóm.</li>
<li><strong>Google Gemini</strong> (khi chủ web bật): máy chủ SmashPay hỏi Gemini về sản phẩm cầu lông mới trên trang của các hãng, để mục Tư vấn có mẫu mới. Chỉ gửi nội dung trang sản phẩm, không bao giờ gửi dữ liệu của bạn, nhóm hay người chơi.</li>
<li><strong>Nhà phân phối mua chung cầu</strong> (khi chủ web mở một đợt, có nhãn “Đối tác”): nhận tên, số điện thoại người nhận, sân, ngày và số ống của đơn đã đồng ý gửi. Nhóm trả tiền thẳng cho nhà phân phối khi nhận cầu.</li>
<li><strong>Nhà tài trợ Thử thách tháng</strong> (có nhãn “Tài trợ”): cấp mã quà, không nhận dữ liệu người chơi.</li>
<li><strong>Link mua hàng</strong> (Shopee, TikTok Shop…) là link tiếp thị và luôn có nhãn. Shop biết bạn đến từ SmashPay; SmashPay không gửi tên hay dữ liệu nhóm.</li>
</ul>
<h2>Cookie và dữ liệu trên máy</h2>
<p>App lưu trên điện thoại của bạn: nhóm đã vào, tên đã chọn, cài đặt. Nếu bạn dùng mục Tư vấn, máy còn nhớ các lựa chọn của bạn ở đó (lối đánh, trình độ, ngân sách…) để gợi ý hợp hơn: phần này nằm trên máy, app chỉ dùng sau khi bạn bấm đồng ý. Đã đăng nhập và bấm “Lưu vào tài khoản” thì riêng lối đánh bạn đã lưu được giữ theo tài khoản để đổi điện thoại vẫn còn, chỉ bạn xem được; những lần bấm thử và mục “hay đau tay” không gửi đi đâu. Bạn sửa, xoá hoặc tắt được ở <strong>Khám phá → Tư vấn</strong> và ở <strong>Dữ liệu của bạn</strong>. Nếu đăng nhập, app dùng một cookie đăng nhập (180 ngày, trình duyệt không cho trang khác đọc). SmashPay không dùng cookie quảng cáo hay công cụ theo dõi của bên thứ ba.</p>
<h2>Lưu bao lâu, xoá thế nào</h2>
<ul>
<li>Dữ liệu nhóm còn tới khi chủ nhóm xoá. Chủ nhóm xoá hẳn nhóm ở <strong>Nhóm → Cài đặt → Vùng cẩn thận</strong>.</li>
<li>Xoá tài khoản đăng nhập ở thẻ <strong>Tài khoản → Xóa tài khoản</strong>; nhóm và tiền bạc của nhóm không bị xoá theo.</li>
<li>Ảnh Tin của nhóm tự xoá sau 24 giờ, hoặc ngay khi người đăng hay chủ nhóm gỡ; bản sao lưu nhóm không chứa tin.</li>
<li>Tin gửi qua Hỏi Bông và ảnh kèm theo tự xoá 90 ngày sau khi xong việc, hoặc ngay khi bạn bấm “Xoá tin này”; bản sao lưu nhóm không chứa các tin này.</li>
<li>Bản sao lưu hằng ngày được giữ 14 ngày rồi tự xoá.</li>
<li>Sổ đồng ý và các yêu cầu về dữ liệu được giữ 2 năm sau lần cuối bạn trả lời hoặc yêu cầu đã xong, vì luật yêu cầu chứng minh được là đã hỏi; sau đó tự xoá. Bản sao lưu nhóm không chứa sổ này.</li>
<li>Bấm “Xoá tôi khỏi nhóm này” thì tên bạn trong sổ cũ, kể cả nhật ký sửa tiền, đổi thành “Thành viên đã rời”; số tiền giữ nguyên vì là sổ sách của những người khác.</li>
</ul>
<h2 id="quyen-cua-ban">Quyền của bạn với dữ liệu của mình</h2>
<p>Theo Luật Bảo vệ dữ liệu cá nhân (Luật 91/2025/QH15), bạn có quyền biết SmashPay lưu gì về bạn, xem và nhận bản sao, sửa, xoá, hạn chế việc dùng, phản đối, và rút lại đồng ý đã cho (rút lại không làm sai những gì đã làm trước đó).</p>
<ul>
<li><strong>Tự làm ngay trong app</strong>, ở <strong>Cài đặt của bạn → Dữ liệu của bạn</strong> (nút tròn góc trên): xem nhóm đang lưu gì về bạn, ai đã ghi số tài khoản của bạn, tải bản sao, sửa tên, xoá số tài khoản, xoá mình khỏi nhóm, rút lại đồng ý, và bật tắt từng mục tự chọn (thông báo, gợi ý theo lối đánh, theo dõi cơ thể, tủ đồ, gửi trình độ) hoặc “Tắt hết”. Máy chỉ mới chọn tên mà chưa đăng nhập thì Trưởng nhóm duyệt trước, để không ai xoá hộ người khác; còn nợ hoặc còn quỹ thì xong khoản đó mới xoá tên được. Bạn cũng có thể tắt thông báo, tắt và xoá Hồ sơ cầu lông trong mục Tư vấn, xoá tài khoản đăng nhập, bỏ nhận tên trong nhóm; chủ nhóm sửa, xoá tên và số tài khoản của thành viên, tải bản sao lưu của nhóm, xoá hẳn nhóm.</li>
<li><strong>Gửi yêu cầu cho SmashPay:</strong> cũng ở trang đó, bấm “Gửi yêu cầu khác” (hoặc qua mục Liên hệ bên dưới) và ghi rõ bạn muốn gì. SmashPay trả lời trong 2 ngày làm việc kể từ khi nhận, rồi làm xong trong 10 ngày với yêu cầu xem hoặc sửa, 15 ngày với phản đối hoặc rút đồng ý, 20 ngày với yêu cầu xoá; cần thêm giờ thì nói rõ lý do và chỉ xin một lần. Để không ai mạo danh bạn, SmashPay có thể hỏi thêm một điều chỉ bạn biết (ví dụ ngày buổi chơi gần nhất) trước khi làm.</li>
<li>Dữ liệu tiền bạc của cả nhóm (ai trả ai, bao nhiêu) còn là sổ sách của những người khác trong nhóm: SmashPay xoá phần của riêng bạn được thì xoá, phần nào phải giữ cho người khác thì nói rõ lý do.</li>
</ul>
<h2>Liên hệ</h2>
<p>{_contact_html(contact_email)}</p>
"""
    return _page(base_url, path, "Chính sách quyền riêng tư | SmashPay",
                 "SmashPay lưu gì, dùng để làm gì, ai xem được và cách xoá dữ liệu nhóm hoặc tài khoản.", body, links, og_type="website")


def terms_page(base_url: str, contact_email: str = "", links: Dict[str, str] = SERVER_LINKS, path: str = "/dieu-khoan",
               on: Iterable[str] = ()) -> str:
    """`on` = what the owner has switched on (feature names + "pro"): terms about a paid or partner
    service appear only while that service is offered."""
    on = set(on)
    free = (
        "Các tính năng chính dùng miễn phí. Gói PRO của nhóm là tuỳ chọn, trả trước theo tháng hoặc năm và không tự gia hạn."
        if "pro" in on
        else "SmashPay đang dùng miễn phí. Sau này nếu có gói trả phí thì app báo rõ giá trước, không tự trừ tiền."
    )
    deals = (
        '<li><strong>Thử thách tháng và mua chung.</strong> Thử thách tháng là chương trình khuyến mại của nhà tài trợ ghi trên thẻ, theo thể lệ của họ; quà do nhà tài trợ cấp và chịu trách nhiệm. Mua chung cầu là đơn giữa nhóm và nhà phân phối có tên trên trang đặt: nhóm trả tiền thẳng cho nhà phân phối khi nhận cầu, đổi trả theo chính sách của bên bán; SmashPay chỉ giới thiệu và nhận phí giới thiệu từ nhà phân phối.</li>\n'
        if {"challenge", "group_buy"} & on
        else ""
    )
    courts = (
        '<li><strong>Đặt sân.</strong> Giờ trống trong mục "Thêm sân cho người chờ" là tin quảng cáo do sân đối tác trả phí đăng. Bên bán là sân (tên pháp lý và mã số thuế ghi trên tấm Đặt sân); việc đặt sân, tiền cọc, hoàn cọc là thoả thuận giữa bạn và sân. Ảnh sân do chủ sân chụp trong app, SmashPay xem trước khi hiện; bản quyền ảnh thuộc sân. Chủ sân cho SmashPay hiện ảnh trong app chừng nào sân còn đăng trên SmashPay và chưa gỡ ảnh; chủ sân tự gỡ ảnh bất cứ lúc nào trong trang của sân, hoặc nhờ SmashPay gỡ (gỡ trong 24 giờ). Ảnh có người, biển số xe hay chữ thì không được duyệt. Tiền chuyển thẳng vào tài khoản của sân, SmashPay không nhận, không giữ tiền. Tên và số điện thoại của người đặt chỉ gửi cho sân khi người đó đồng ý.</li>\n'
        if "court_partners" in on
        else ""
    )
    shops = (
        '<li><strong>Giữ cầu ở shop.</strong> Shop trong mục "Shop gần sân còn hàng" là tin quảng cáo do shop trả phí đăng. Bên bán là shop; bạn trả tiền thẳng cho shop khi lấy hàng, SmashPay không nhận, không giữ tiền. Số tồn kho lấy từ phần mềm bán hàng của shop và có thể đã đổi — shop xác nhận giữ thì mới chắc.</li>\n'
        if "shop_partners" in on
        else ""
    )
    body = f"""
<h1>Điều khoản sử dụng</h1>
<p class="lead">Cập nhật {LEGAL_UPDATED}. Khi dùng SmashPay, bạn đồng ý với các điểm dưới đây.</p>
<ul>
<li><strong>Miễn phí.</strong> {free}</li>
<li><strong>SmashPay không giữ tiền.</strong> Tiền chuyển thẳng giữa tài khoản của các thành viên qua ngân hàng. SmashPay không phải ví điện tử hay trung gian thanh toán, và không chịu trách nhiệm cho giao dịch giữa các thành viên.</li>
<li><strong>Số liệu do nhóm nhập.</strong> App tính theo số tiền và danh sách người mà nhóm nhập. Hãy kiểm tra trước khi chuyển tiền; sai sót thì sửa trong app hoặc nhờ chủ nhóm sửa.</li>
<li><strong>Không cá cược.</strong> Không dùng Elo, giải đấu hay bất kỳ tính năng nào để cá cược bằng tiền. Giải thưởng giải đấu do ban tổ chức hoặc nhà tài trợ trao.</li>
<li><strong>Quảng cáo và link tiếp thị</strong> luôn có nhãn "Tài trợ" hoặc "Link tiếp thị". SmashPay có thể nhận hoa hồng khi bạn mua qua link đó.</li>
{deals}{courts}{shops}<li><strong>Ảnh sản phẩm.</strong> Ảnh sản phẩm trong mục Tư vấn là ảnh của chính hãng, lấy từ trang của hãng, luôn ghi tên hãng kèm link về trang đó; bản quyền ảnh thuộc về hãng. Hãng muốn SmashPay gỡ ảnh thì liên hệ SmashPay, ảnh được gỡ ngay.</li>
<li><strong>Dùng đúng mục đích.</strong> Không dùng SmashPay để lừa đảo, quấy rối, đăng nội dung trái pháp luật hay dò mã nhóm của người khác. SmashPay có thể gỡ nội dung hoặc chặn truy cập khi có vi phạm.</li>
<li><strong>Dịch vụ như hiện có.</strong> SmashPay cố gắng chạy ổn định nhưng có lúc gián đoạn. Nên xuất báo cáo hoặc chụp lại khi cần giữ số liệu quan trọng.</li>
<li><strong>Thay đổi.</strong> Điều khoản có thể được cập nhật; ngày cập nhật ghi ở đầu trang.</li>
</ul>
<p>Xem thêm <a href="{escape(links.get('privacy', '/quyen-rieng-tu'))}">Chính sách quyền riêng tư</a>. {_contact_html(contact_email).replace('về quyền riêng tư ', '')}</p>
"""
    return _page(base_url, path, "Điều khoản sử dụng | SmashPay",
                 "Điều khoản sử dụng SmashPay: miễn phí, không giữ tiền, không cá cược, link tiếp thị có nhãn.", body, links, og_type="website")


def robots_txt(base_url: str) -> str:
    return f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {base_url.rstrip('/')}/sitemap.xml\n"


def sitemap_xml(base_url: str, lastmod: str, paths: Sequence[str] = ("/", "/vot-cau-long", "/luat-cau-long-3x15")) -> str:
    root = base_url.rstrip("/")
    urls = "".join(
        f"<url><loc>{escape(root + path)}</loc><lastmod>{escape(lastmod)}</lastmod></url>"
        for path in paths
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
