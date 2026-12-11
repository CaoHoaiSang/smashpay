"""Public, search-engine friendly pages (server-rendered HTML, no JavaScript needed).

/vot-cau-long          racket / string / shuttle guide built from advisor_catalog.json
/luat-cau-long-3x15    BWF's 3x15 scoring (approved 25 Apr 2026, in force 4 Jan 2027)

They bring players in from Google and send them to the interactive advisor and the app.
Shop links go through the owner's affiliate template, marked rel="sponsored nofollow".
"""

from html import escape
from typing import Any, Dict, List, Sequence

from advisor import BALANCE_LABEL, FLEX_LABEL, shop_search_url, wrap_link

SITE_NAME = "SmashPay"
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
.buy{white-space:nowrap;font-size:.82rem}.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
.card{padding:12px 14px;border-radius:16px;background:#fff;border:1px solid #e2e8f0}.card strong{color:#065f46}
.faq dt{font-weight:700;margin-top:12px}.faq dd{margin:4px 0 0}footer{padding:28px 16px 40px;color:#64748b;font-size:.85rem}
.compare td:first-child{font-weight:700}.new{color:#be185d;font-weight:800}
"""


def _vnd(value: int) -> str:
    return f"{int(value):,}".replace(",", ".") + "đ"


def _price(pair: Sequence[int]) -> str:
    low, high = int(pair[0]), int(pair[-1])
    return _vnd(low) if low == high else f"{_vnd(low)} – {_vnd(high)}"


def _page(base_url: str, path: str, title: str, description: str, body: str) -> str:
    canonical = base_url.rstrip("/") + path
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}" />
<link rel="canonical" href="{escape(canonical)}" />
<meta property="og:type" content="article" />
<meta property="og:title" content="{escape(title)}" />
<meta property="og:description" content="{escape(description)}" />
<meta property="og:url" content="{escape(canonical)}" />
<meta property="og:site_name" content="{SITE_NAME}" />
<link rel="icon" type="image/svg+xml" href="/static/favicon.svg" />
<style>{PAGE_CSS}</style>
</head>
<body>
<header>
  <a class="brand" href="/"><img src="/static/favicon.svg" alt="" />{SITE_NAME}</a>
  <a class="cta-top" href="/">Chia tiền cầu lông miễn phí</a>
</header>
<main>
{body}
</main>
<footer>
  <p>{SITE_NAME} — chia tiền sân, cầu sau mỗi buổi trong 1 phút bằng VietQR, xếp hạng Elo và giải mini cho nhóm cầu lông. Miễn phí.</p>
  <p><a href="/vot-cau-long">Chọn vợt cầu lông</a> · <a href="/luat-cau-long-3x15">Luật cầu lông 3×15</a> · <a href="/">Mở ứng dụng</a></p>
</footer>
</body>
</html>"""


def _shop_link(words: Sequence[str], link_template: str) -> str:
    url = wrap_link(shop_search_url(*words), link_template)
    return f'<a class="buy" href="{escape(url)}" rel="sponsored nofollow noopener" target="_blank">Xem giá shop</a>'


def racket_guide(catalog: Dict[str, Any], base_url: str, link_template: str = "") -> str:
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
<td>{_shop_link(('vợt', r['brand'], r['model'], 'chính hãng'), link_template)}</td>
</tr>"""
            for r in rows
        )
        sections.append(
            f"""<h2 id="{level}">{escape(LEVEL_TITLE[level])}</h2>
<p class="tip">{escape(LEVEL_TIP[level])}</p>
<div class="table-wrap"><table>
<thead><tr><th>Vợt</th><th>Giá tham khảo</th><th>Trọng lượng</th><th>Cân bằng · thân</th><th></th></tr></thead>
<tbody>{body_rows}</tbody></table></div>"""
        )
    strings = "".join(
        f"""<div class="card"><strong>{escape(s['brand'])} {escape(s['model'])}</strong>
<div class="price">{_price(s['price_vnd_per_set'])} / bộ</div><p class="muted">{escape(s.get('note_vi', ''))}</p>
{_shop_link(('cước', s['brand'], s['model'], 'chính hãng'), link_template)}</div>"""
        for s in catalog.get("strings", [])
    )
    shuttles = "".join(
        f"""<div class="card"><strong>{escape(c['model'])}</strong> <small class="muted">· {escape(GRADE_TITLE.get(c.get('grade', ''), ''))}</small>
<div class="price">{_price(c['price_vnd_per_tube'])} / ống</div><p class="muted">{escape(c.get('note_vi', ''))}</p>
{_shop_link(('ống cầu lông', c.get('brand', ''), c['model']), link_template)}</div>"""
        for c in catalog.get("shuttles", [])
    )
    count = len(rackets)
    body = f"""
<h1>Chọn vợt cầu lông theo trình độ và ngân sách</h1>
<p class="lead">{count} mẫu vợt Yonex, Li-Ning, Victor và hãng giá tốt được xếp theo trình độ người chơi, kèm trọng lượng, độ cân bằng, độ cứng thân và giá bán tham khảo. Muốn gợi ý đúng tay mình (lối đánh, đánh đơn/đôi, sức tay, đau khuỷu)? Dùng mục tư vấn tương tác — trả lời vài câu là có 4 cây hợp nhất kèm cước và độ căng.</p>
<div class="cta"><a class="btn btn-main" href="/#tu-van-vot">Tư vấn chọn vợt cho riêng bạn</a><a class="btn btn-soft" href="/luat-cau-long-3x15">Luật tính điểm 3×15 mới</a></div>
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
<p class="muted">{escape(meta.get('price_basis', ''))} Giá có thể thay đổi theo shop và thời điểm. Một số liên kết “Xem giá shop” là liên kết tiếp thị: bạn mua qua đó, SmashPay có thể nhận hoa hồng nhỏ mà không làm bạn tốn thêm tiền.</p>
<div class="cta"><a class="btn btn-main" href="/#tu-van-vot">Mở tư vấn tương tác</a><a class="btn btn-soft" href="/">Chia tiền sân cầu cho nhóm</a></div>
"""
    return _page(
        base_url,
        "/vot-cau-long",
        "Chọn vợt cầu lông 2026 theo trình độ & ngân sách — Yonex, Li-Ning, Victor | SmashPay",
        f"So sánh {count} vợt cầu lông cho người mới, phong trào, khá và thi đấu: trọng lượng, cân bằng, độ cứng, giá tham khảo. Kèm gợi ý cước, độ căng và quả cầu.",
        body,
    )


def rules_3x15(base_url: str) -> str:
    body = """
<h1>Luật cầu lông 3×15: cách tính điểm mới của BWF từ 4/1/2027</h1>
<p class="lead">Ngày 25/4/2026, đại hội thường niên của Liên đoàn Cầu lông Thế giới (BWF) thông qua thể thức <strong>3 ván 15 điểm</strong> thay cho 3 ván 21 điểm. Thể thức mới áp dụng cho giải đấu từ <strong>ngày 4/1/2027</strong>. Dưới đây là những gì thay đổi và những gì giữ nguyên.</p>
<div class="cta"><a class="btn btn-main" href="/#luat">Tra luật cầu lông đầy đủ</a><a class="btn btn-soft" href="/">Bảng điểm có sẵn chế độ 15 điểm</a></div>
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
<div class="cta"><a class="btn btn-main" href="/">Dùng Bảng điểm & chia tiền miễn phí</a><a class="btn btn-soft" href="/vot-cau-long">Chọn vợt cầu lông</a></div>
"""
    return _page(
        base_url,
        "/luat-cau-long-3x15",
        "Luật cầu lông 3×15 mới của BWF (từ 4/1/2027): 15 điểm, nghỉ ở điểm 8, trần 21 | SmashPay",
        "BWF thông qua thể thức 3 ván 15 điểm từ 4/1/2027: 14–14 phải hơn 2 điểm, trần 21, nghỉ giữa ván và đổi sân ở điểm 8. So sánh với 3×21 và câu hỏi thường gặp.",
        body,
    )


def robots_txt(base_url: str) -> str:
    return f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {base_url.rstrip('/')}/sitemap.xml\n"


def sitemap_xml(base_url: str, lastmod: str) -> str:
    root = base_url.rstrip("/")
    urls = "".join(
        f"<url><loc>{escape(root + path)}</loc><lastmod>{escape(lastmod)}</lastmod></url>"
        for path in ("/", "/vot-cau-long", "/luat-cau-long-3x15")
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
