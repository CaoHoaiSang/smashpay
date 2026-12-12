# SmashPay — Tài liệu bàn giao & Lộ trình phát triển cho AI / Dev

> Tài liệu này tổng hợp kiến trúc hiện tại, trạng thái triển khai tính năng kiếm tiền, các quy tắc kỹ thuật quan trọng và danh sách việc cần làm tiếp theo để bất kỳ AI hoặc lập trình viên nào tiếp quản dự án đều có thể làm tiếp ngay.

---

## 1. Tổng quan hệ thống & Bản đồ mã nguồn

Ứng dụng web chia tiền cầu lông **SmashPay** (FastAPI + SQLite + Vanilla JS/CSS PWA), chạy thực tế tại `https://smashpay.bot-keep.xyz` (repo `CaoHoaiSang/smashpay`, nhánh `main`).

| Tệp | Vai trò | Ghi chú quan trọng |
|---|---|---|
| `main.py` | **Entrypoint** (giữ `uvicorn main:app` cho Botkeep/Docker): tạo app, middleware, `lifespan` startup, gắn các router, phục vụ `static/` + SPA fallback | Startup: `load_dotenv()`, `init_db()`, `_prune_all_orphaned_expense_participants()`, `backup_db_daily()`. Route `/{full_path:path}` **phải đăng ký sau cùng**. Không viết endpoint mới ở đây. |
| `api/schemas.py` | Toàn bộ Pydantic model (request body) | |
| `api/deps.py` | Dependency xác thực: `require_access` (token nhóm, kèm `plan`/`pro_until` của nhóm), `require_owner`, `require_pro_owner` (chủ nhóm PRO còn hạn, nếu không → **402**), `require_admin`, `require_admin_write` (key ≥ 12 ký tự); `_client_ip`; các limiter theo IP | `reset_limiters()` dùng trong test. |
| `api/ledger.py` | Helper sổ sách dùng chung: `_load_session_full` (tính tiền + đồng bộ settlements/status), `_history_cards`, `_copy_session_expenses`, prune/validate thành viên | `_load_session_full` **có ghi DB** (settlements/status) dù được gọi từ GET. |
| `api/routes_members.py` | `/api/members*` | |
| `api/routes_sessions.py` | `/api/sessions*`, `/api/expenses*`, `/api/settlements*`, `GET /api/debts` (công nợ chưa trả qua nhiều buổi, gộp theo cặp người), `POST /api/settlements/mark-paid` (đánh dấu nhiều khoản đã trả) | Mọi sửa đổi kiểm tra `base_updated_at` (409 khi máy khác vừa sửa). |
| `api/routes_groups.py` | `/api/groups*` (tạo, tra mã, vào nhóm, yêu cầu vào), `/api/group*` (duyệt, thiết bị, mã mời, backup) | Giới hạn theo IP: tạo nhóm 20/giờ, gửi yêu cầu vào nhóm 20/giờ, tra/nhập sai mã 30 lần/10 phút → 429. |
| `api/routes_pro.py` | Gói PRO theo nhóm: `/api/group/pro` (thẻ PRO của chủ nhóm, kèm `trial`), `POST /api/group/pro-trial` (dùng thử 1 lần/nhóm), `/api/group/pro-requests` (tạo yêu cầu + VietQR), `/api/group/report.csv?month=YYYY-MM` (báo cáo tháng, chỉ chủ nhóm PRO), `/api/admin/pro`, `/api/admin/pro/activate`, `/api/admin/pro-requests/{id}` | Tạo yêu cầu: chỉ chủ nhóm, 10 yêu cầu mới/giờ/IP, bấm lại cùng gói trong 7 ngày trả về yêu cầu cũ. Kích hoạt/sửa cần `require_admin_write`. |
| `api/routes_monetization.py` | `/api/monetization/*` (public: config, events, `ad-requests`) và `/api/admin/*` (stats, cấu hình, `ad-requests`) | `POST /api/monetization/ad-requests` giới hạn 5/giờ/IP + ô honeypot `website`. |
| `api/routes_matches.py` | `/api/matches` (GET bảng xếp hạng + lịch sử trận, POST lưu trận — mọi máy trong nhóm, `played_on` để nhập trận ngày cũ), `GET /api/matches/players/{id}` (hồ sơ người chơi), `POST /api/matches/pairing` (chia cặp cân sức theo Elo), `DELETE /api/matches/{id}` (chủ nhóm xóa mọi trận; máy đã lưu trận được hoàn tác trong `UNDO_WINDOW_SECONDS` = 10 phút) | Điểm Elo **không lưu trong DB**: mỗi lần GET dựng lại từ toàn bộ trận của nhóm (xóa trận = tự tính lại). Cờ `FULL_MATCH_HISTORY_FREE` (đang `True`) — đặt `False` thì lịch sử trận cũ hơn 30 ngày chỉ hiện cho nhóm PRO (điểm vẫn tính đủ). Lưu trùng cùng người + cùng tỷ số trong 120 giây trả về trận cũ (`duplicate: true`). |
| `api/routes_voice.py` | `/api/voice/transcribe`, `/api/health` | |
| `api/routes_advisor.py` | `/api/advisor/racket`, `/api/advisor/gear` (Tư vấn cầu lông, **public**, không cần nhóm) | 240 lượt/10 phút/IP; 403 khi chủ web tắt mục tư vấn. Link shop bọc qua `advisor.link_template` (chỉ ở server). |
| `api/routes_tournaments.py` + `tournament.py` | Giải mini: `GET/POST /api/tournaments`, `PUT/DELETE /api/tournaments/{id}/matches/{no}` (nhập / xóa tỷ số), `POST .../finish`, `DELETE /api/tournaments/{id}`. `tournament.py` thuần: `make_teams` (đôi: mạnh nhất + yếu nhất), `round_robin` (xoay vòng), `standings` (thắng → hiệu số → điểm ghi), `sync_final`, `champion`; loại trực tiếp: `seed_order`, `build_knockout` (miễn vòng đầu cho hạt giống cao), `sync_knockout`, `blocking_matches`, `knockout_placements`, `round_name` | 1 giải đang mở/nhóm (409); vòng tròn 3–10 đội, loại trực tiếp 3–16 đội (`data.format`); giải cũ không có `format` = vòng tròn; đội + trận lưu JSON trong `tournaments.data`; trận tính Elo giữ `elo_match_id` để sửa/xóa không bị nhân đôi. |
| `api/routes_seo.py` + `seo_pages.py` | Trang cho Google (HTML dựng sẵn ở server, không cần JS): `/vot-cau-long` (bảng vợt theo trình độ + cước + cầu, lấy từ `advisor_catalog.json`), `/luat-cau-long-3x15`, `/robots.txt`, `/sitemap.xml` | Đăng ký **trước** SPA fallback. Link chuẩn (canonical) dùng `SMASHPAY_PUBLIC_URL` (mặc định `https://smashpay.bot-keep.xyz`), **không** đọc header Host. Link shop bọc `advisor.link_template`, gắn `rel="sponsored nofollow"`. |
| `api/routes_fund.py` + `fund_outlook.py` | Quỹ nhóm: `GET /api/fund` (tiền quỹ, số dư từng người, lịch sử, `outlook` dự báo quỹ đủ mấy buổi + `status`/`suggest` từng người), `PUT /api/fund/settings` (thủ quỹ, mức nộp gợi ý), `POST/DELETE /api/fund/entries` (nộp / rút), `GET/POST/DELETE /api/sessions/{id}/fund` (xem trước / trừ quỹ cho buổi / hoàn tác) | Ghi cần PRO khi chủ web bật `pro.fund_pro_only` (402); đọc và hoàn tác luôn được. |
| `api/routes_shuttles.py` + `shuttle_stock.py` | Kho cầu: `/api/shuttles*` (thẻ kho, ghi lần mua, đánh dấu hết, xóa) và `GET/PUT /api/sessions/{id}/shuttles` (số quả buổi đã dùng → khoản chi cầu trả cho người mua ống). `shuttle_stock.py` thuần: `allocate` (ống cũ trước), `usage_amount` (giá theo số quả lũy kế), `estimate` (đủ mấy buổi, sắp hết) | Khoản chi tạo ra là `equal_split` bình thường; bảng `shuttle_usage` nối với khoản chi đó (xóa khoản chi = trả cầu về kho). Buổi tạo từ mẫu không chép khoản này. |
| `api/routes_recap.py` + `recap.py` | Nhìn lại tháng / năm: `GET /api/group/recap?period=YYYY-MM` hoặc `YYYY` (mọi máy trong nhóm). `recap.py` thuần: `parse_period`, `money_recap` (số buổi, tổng chi, chi theo mục, chăm đi nhất, ứng tiền nhiều nhất, ngày hay đánh, tháng sôi động), `match_recap` (thắng nhiều, tiến bộ Elo trong kỳ, cặp ăn ý ≥ 3 trận, chuỗi thắng ≥ 3, trận kịch tính nhất = ván cách 2 điểm dài nhất) | Tiền lấy từ `_load_session_full` (giống báo cáo CSV), Elo phát lại toàn bộ trận rồi chỉ cộng phần trong kỳ. Tối đa 400 buổi/kỳ. Tháng / năm tương lai → 400. |
| `api/routes_signups.py` | Đăng ký buổi tới: `/api/signups*` (nhóm: tạo, đóng/mở, thêm/xóa tên, xóa lịch, `POST /api/signups/{id}/session` tạo buổi) và `/api/public/signups/{token}*` (link công khai `/?dk=<token>`: xem, ghi tên, tự hủy bằng `device_key`; `GET /api/public/signups/{token}/calendar.ics` file lịch) | Ghi tên công khai 20 lần/giờ/IP; token 10 ký tự **khác** mã mời; tối đa 10 lịch đang mở/nhóm, 200 tên/lịch. |
| `database.py` | Kết nối SQLite (WAL, `synchronous=NORMAL`, `foreign_keys=ON`, timeout 15s), schema, migrations, index, backup hằng ngày | Lưu DB tại `data/badminton.db` (hoặc `DATA_DIR` env). Bảng `app_settings` giữ cấu hình chủ web. `groups.plan` (`free`/`pro`) + `groups.pro_until` (ngày cuối, giờ VN) thêm bằng `_ensure_group_plan_columns` (idempotent); bảng `pro_requests`. Bảng `matches` (`_ensure_match_tables`): `group_id`, `played_at` (giờ VN), `a1_id/a2_id/b1_id/b2_id` (a2/b2 NULL khi đánh đơn), `sets_a/sets_b`, `set_scores` (JSON), `winner`, `saved_by` (device_key máy đã lưu) + `saved_at` (giờ VN) để hoàn tác — NULL với trận cũ và trận do Giải mini ghi. `sessions.guest_fee` + `session_participants.is_guest` (`_ensure_guest_fee_columns`, chụp trạng thái khách lúc vào buổi). `groups.pro_trial_until` + `groups.referral_rewarded`. Bảng `signups` (+ `repeat_weekly`, `next_id`) + `signup_entries` (`_ensure_signup_tables`). Bảng `fund_entries` (số tiền có dấu) + `fund_settings`, cột `sessions.fund_applied_at` / `fund_marked_ids` (`_ensure_fund_tables`). Bảng `tournaments` (`_ensure_tournament_tables`). Bảng `shuttle_batches` + `shuttle_usage` (`_ensure_shuttle_tables`). |
| `rating.py` | Elo thuần (pure functions) cho Xếp hạng nhóm: `expected_score`, `match_points`, `summarize_sets` (kiểm tỷ số ván), `compute_ratings` (phát lại các trận theo thứ tự), `leaderboard`, `player_profile` (đường điểm, đồng đội, đối thủ, chuỗi thắng) | Mọi người bắt đầu 1000, K = 24, điểm nguyên, đội thắng +d / đội thua −d (tổng không đổi). Đánh đôi dùng điểm trung bình của cặp, 2 người cùng lên/xuống như nhau. < 5 trận = "Mới". |
| `calculator.py` | Logic tính tiền thuần (pure functions) | Chia đều, gửi xe (`included_in_court` / `separate_payer`), chia theo món (`per_person` / `split_total`), chuỗi trả chung (phát hiện vòng lặp), tối ưu công nợ. **Giá khách vãng lai** `calculate_session_summary(..., guest_fee)`: khách trả đúng giá (chỉ trên tiền sân + cầu `GUEST_FEE_CATEGORIES`), thành viên cố định chia phần còn lại theo tỷ lệ. |
| `advisor.py` + `advisor_catalog.json` | Tư vấn cầu lông thuần (pure functions): `recommend` (vợt + cước + độ căng), `recommend_gear` (giày / cước / quả cầu), `validate_catalog` | Catalog đã kiểm chứng 2026-12-12: 31 vợt, 10 cước, 8 giày, 6 loại cầu; giá là **khoảng tham khảo**. Sửa catalog xong chạy `test_advisor.py` (có kiểm tra `validate_catalog`). |
| `pairing.py` | Chia cặp cân sức thuần: `plan_round` (ưu tiên người vừa ngồi chờ, tránh lặp đồng đội), `best_doubles_split` | Người chưa có điểm tính 1000. Phạt lặp đồng đội 60, `seed` để "Xếp lại" ra phương án khác. |
| `monetization.py` | Nạp `.env`, đọc/lưu cấu hình kiếm tiền (gồm mục `pro`: giá tháng/năm), ghi nhận sự kiện & thống kê admin; `pro_is_active`, `group_pro_status`, `extend_pro_until` | Thứ tự ưu tiên: **cấu hình đã lưu trong bảng `app_settings`** → biến môi trường `SMASHPAY_*` → `monetization.json`. Chặn URL không phải `http/https`. |
| `referrals.py` | Mã giới thiệu nhóm `?ref=` (`ensure_ref_code`, `resolve_referrer`, `collect_referral_stats`) | Mã giới thiệu tách riêng khỏi mã mời/mã chủ. |
| `rate_limit.py` | Bộ giới hạn tần suất trong bộ nhớ (sliding window) | Chỉ đúng khi chạy **1 tiến trình** (1 worker uvicorn). |
| `monetization.json` | Cấu hình mặc định cho Tip VietQR, Tài trợ (có `active_until`), `bank_offer` (link mở tài khoản ngân hàng), Affiliate, `advertise` (gói bán quảng cáo), `social` (TikTok/Facebook/YouTube) và `pro` (gói PRO nhóm: 29.000đ/tháng, 249.000đ/năm) | Giá trị rỗng / URL rỗng sẽ tự động ẩn trên giao diện. |
| `static/index.html` | Giao diện HTML SPA + các modal | **Luôn tăng query version `?v=...`** ở `styles.css` và `app.js` mỗi khi sửa frontend (hiện tại `v=5.19`). `admin.js` tự dùng cùng version với `app.js`. |
| `static/styles.css` | Stylesheet toàn cục (desktop, mobile portrait, mobile landscape, fullscreen) | Giữ quy tắc z-index và media query cho điện thoại xoay ngang. |
| `static/app.js` | Logic frontend (quản lý nhóm, buổi chơi, hóa đơn, VietQR, bảng điểm giọng nói, tip/affiliate shelf) | Kiểm tra cú pháp bằng `node -c static/app.js`. |
| `static/admin.js` | Trang quản trị `/#admin-stats` (thống kê + trình sửa cấu hình kiếm tiền) | **Chỉ tải khi mở `#admin-stats`** (`loadAdminScript()` trong app.js). Dùng biến/hàm toàn cục của app.js; bọc trong IIFE, xuất `window.SmashAdmin.open()`. Kiểm tra bằng `node -c static/admin.js`. |
| `test_calculator.py` | Unit test cho `calculator.py` (12 tests) | Chạy qua `unittest` hoặc `pytest`. |
| `test_rating.py` | Unit test cho `rating.py` (11 tests: công thức Elo, đánh đôi, tổng không đổi, phong độ, kiểm tỷ số ván) | Chạy qua `unittest` hoặc `pytest`. |
| `test_matches.py` | Integration test `/api/matches`: tách nhóm, chặn id thành viên nhóm khác, kiểm dữ liệu, chống lưu trùng, chỉ chủ nhóm xóa + tính lại điểm, cờ lịch sử 30 ngày | Dùng `TestClient(app)`. |
| `test_groups.py` | Integration test phân tách nhóm, backup, mẫu buổi, lọc thành viên & migration cột PRO | Dùng `TestClient(app)` với `DATA_DIR` tạm. |
| `test_monetization.py` | Integration test config kiếm tiền, chặn XSS URL, `.env`, tracking, `#admin-stats`, gói PRO (yêu cầu, kích hoạt, hết hạn, báo cáo CSV 401/402/403, dùng thử, thưởng giới thiệu) | Chạy qua `pytest`. |
| `static/advisor.js` | Popup Tư vấn cầu lông (3 tab: Chọn vợt · Giày/Cước/Cầu · Luật cầu lông) | **Chỉ tải khi mở lần đầu** (`openAdvisor()` trong app.js). Mở thẳng bằng `/#tu-van`, `/#tu-van-vot`, `/#luat`, `/#luat-cau-long`. Câu trả lời lưu `localStorage["smashpay.advisor"]`. Kiểm tra `node -c static/advisor.js`. |
| `test_advisor.py`, `test_pairing.py`, `test_guest_fee.py`, `test_debts.py`, `test_signups.py`, `test_fund.py`, `test_fund_outlook.py`, `test_tournament.py`, `test_tournaments_api.py`, `test_seo.py`, `test_shuttle_stock.py`, `test_shuttles.py`, `test_recap.py`, `test_recap_api.py` | Test cho tư vấn, chia cặp, giá khách vãng lai, công nợ, đăng ký buổi, quỹ nhóm (tiền quỹ luôn bằng tổng số dư), giải mini, trang SEO, kho cầu (dùng hết ống = đúng giá ống, ống cũ trước, buổi mẫu không chép, xóa khoản chi trả cầu về kho), nhìn lại tháng / năm (chỉ tính trong kỳ, tách nhóm) | `test_pairing.py`, `test_tournament.py`, `test_shuttle_stock.py`, `test_fund_outlook.py`, `test_recap.py` chạy được cả bằng `unittest`. |

---

## 2. Trạng thái hiện tại của hệ thống Kiếm tiền (đang chạy: `commit 8a89bf6`, deploy 2026-12-12 — gồm PRO, Elo, thẻ sản phẩm có hình, link Cake, bộ icon, tiêu đề mới, nhãn PRO chỉ cho nhóm PRO; `v=5.18`)

> **Đêm 2026-12-12 (nhánh `feat/night-upgrades`, `v=5.19`, CHƯA deploy — chờ chủ web đồng ý):** mục 12–25 bên dưới (và phần Nhập trận / Hồ sơ người chơi trong mục 8).

### Đã hoàn thành & đang chạy thực tế
1. **Nút & Popup "Mời tác giả ly cà phê ☕" (VietQR — ĐÃ KIẾM TIỀN THẬT NGAY)**
   - Cấu hình trong `monetization.json`:
     - `bank_id`: `"CAKE"` (Cake by VPBank)
     - `account_no`: `"0366866248"`
     - `account_name`: `"CAO HOAI SANG"`
     - Mức gợi ý: `[15000, 30000, 50000]` + ô nhập số tiền tùy chọn (`note_prefix`: `"Ung ho SmashPay"`).
   - Ảnh VietQR sinh qua `buildVietQrUrl(...)` (`https://img.vietqr.io/image/...-compact2.svg`), có nút Copy STK kèm hiệu ứng dấu tích.
   - Ghi nhận các sự kiện `tip_open`, `tip_amount`, `tip_copy_stk` vào bảng `monetization_events`.

2. **Khu vực "Góc cầu lông & Ưu đãi" (`#monetization-shelf`)**
   - Hỗ trợ **Banner Tài trợ (`sponsor`)** (có nút bấm copy `promo_code` và link CTA) và **dải thẻ sản phẩm Affiliate (`affiliates`)**.
   - Thẻ affiliate (từ 2026-12-12): có **hình** + nhãn sàn/nhãn phụ + giá nằm trên hình, nút CTA dưới. Hình lấy từ `image_url` (link `https://` ảnh sản phẩm, hoặc file có sẵn `/static/img/...`); để trống → app tự chọn hình minh họa pastel trong `static/img/aff/*.svg` theo tên/nhóm (`affiliateIllustration()` trong app.js: shuttle, grip, string, drink, racket, shoe, bag, socks, gift). Ảnh `https://` lỗi → tự về hình minh họa. Admin: ô "Link hình sản phẩm" + ảnh xem trước. Server chỉ nhận `http(s)` hoặc `/static/img/<tên>.svg|png|jpg|webp` (chặn `javascript:`, `data:`, `..`).
   - Dải thẻ là **carousel ngang** (`#aff-carousel` > `#monetization-affiliates-grid.affiliate-track`, scroll-snap, vuốt được): desktop ~4 thẻ, ≤900px 3, ≤640px ~2, ≤420px ~1,5 thẻ (thẻ sau ló ra). **Tự chạy mỗi 4,2 giây**, hết thì quay về đầu; dừng khi rê chuột, vừa chạm/bấm (8 giây), tab ẩn, khu vực không nằm trên màn hình, hoặc máy bật "giảm chuyển động". Nút ‹ › chỉ hiện trên máy có chuột; chấm tròn bên dưới. Hình minh họa mới nên giữ phong cách của `static/img/aff/` (viewBox 160×120, nền blob pastel, mặt cười kawaii má hồng, lấp lánh vàng).
   - **Bộ icon dễ thương** `static/img/icons/*.svg` (bank, coffee, gift, megaphone, picture; viewBox 64×64, cùng phong cách) thay emoji ở ô chọn ngân hàng, thẻ mở tài khoản, chân trang, nút/popup Mời cà phê, popup + ô Quảng cáo, nút "Ảnh gửi nhóm". Dùng `iconImg(name, cls)` trong app.js (admin.js dùng chung); CSS `.ico` / `.ico-lg` / `.ico-title`. Icon mới nên vẽ cùng phong cách (nét bo tròn, màu pastel, mặt cười má hồng, lấp lánh vàng) thay vì dùng emoji.
   - Quy tắc hiển thị: Tự động **ẩn** từng mục nếu thiếu URL `http/https`; tự ẩn cả khu vực khi nằm trên màn hình khóa nhóm (`group-locked`, `gate-open`), trên tab **Bảng điểm** (`on-scoreboard`) hoặc chế độ toàn màn hình (`in-fullscreen`).
   - Ghi nhận click qua `sponsor_click`, `affiliate_click`.
   - **LƯU Ý QUAN TRỌNG VỀ 8 LINK HIỆN TẠI:** 8 thẻ sản phẩm trong `monetization.json` (`shuttle`, `grip`, `string`, `drink`, `racket`, `shoe`, `bag`, `socks`) hiện đang trỏ tới trang tìm kiếm thường `https://shopee.vn/search?keyword=...` để người dùng không gặp lỗi 404. **Các link này CHƯA gắn mã Affiliate cá nhân của chủ web nên chưa tạo hoa hồng.** Cần thay bằng link Affiliate chính chủ (`https://s.shopee.vn/...`, TikTok Shop Affiliate, hoặc ACCESSTRADE) mới kiếm được hoa hồng.

3. **Đo lường sử dụng & Trang thống kê quản trị (`/#admin-stats`)**
   - Bảng `monetization_events` lưu `event_type`, `target_id`, `group_id`, `created_at`.
   - Endpoint `GET /api/admin/stats` yêu cầu header `X-Admin-Key` khớp với `SMASHPAY_ADMIN_KEY` (đọc từ biến môi trường hoặc file `.env` trên server).
   - Trả về: số nhóm tổng / hoạt động 7 ngày & 30 ngày, thiết bị đang dùng, thành viên, buổi chơi, tổng giao dịch & tổng VND đã tất toán qua app, cùng bảng tổng hợp sự kiện kiếm tiền và lượt bắt đầu bảng điểm (`scoreboard_start`).
   - **Ghi chú bảo mật:** Tuyệt đối **KHÔNG** ghi giá trị `SMASHPAY_ADMIN_KEY` thật hay mã chủ nhóm vào mã nguồn GitHub. Hiện biến này được lưu trong phần **Environment** (`.env`) trên Botkeep.

4. **Bán vị trí quảng cáo trực tiếp cho sân / shop (`advertise`, thêm 2026-12-11)**
   - Khi không có banner tài trợ đang chạy, `#monetization-shelf` hiện ô **"Vị trí còn trống"** + link "📣 Quảng cáo sân/shop" ở chân trang → popup `#modal-advertise` (chọn gói, điền tên sân/shop + SĐT/Zalo).
   - Gửi form → bảng `ad_requests` (không lưu IP) → trả về `transfer_note` = `"<note_prefix> <id>"` và hiện VietQR đúng giá gói vào **tài khoản Tip** (`advertise.payment` lấy từ `tip.bank_id/account_no`, kể cả khi tắt nút cà phê).
   - Chủ web xem ở tab **"📣 Khách đặt QC"** trong `/#admin-stats` (đổi trạng thái new/contacted/done/rejected, có link Zalo/Gọi). Khách trả tiền xong → tab Cấu hình → Banner Tài trợ → bấm **+7/+30/+90 ngày** (`sponsor.active_until`, tính theo giờ Việt Nam, hết hạn tự ẩn và ô "còn trống" hiện lại).
   - Gói mặc định: 50k/7 ngày, 150k/30 ngày, 400k/90 ngày (sửa được, tối đa 4 gói). `contact_url` mặc định để trống (không công khai SĐT chủ web trên GitHub).
   - Sự kiện: `ads_open`, `ads_package`, `ads_contact`, `ads_request` (chỉ server ghi).

5. **TikTok / mạng xã hội & nhãn sàn**
   - Mỗi thẻ affiliate có `platform` (shopee/tiktok/lazada/tiki/other) suy ra từ URL → nhãn "Shopee"/"TikTok Shop"... trên thẻ. Link `vt.tiktok.com`/`vm.tiktok.com` được admin coi là link TikTok Shop Affiliate ✅.
   - `social.tiktok_url/facebook_url/youtube_url` hiện ở chân trang ("Mẹo & video cầu lông") để kéo người theo dõi kênh của chủ web (điều kiện mở TikTok Shop Affiliate cho nhà sáng tạo, nhận booking nhãn hàng qua các nền tảng như Tiktoday). Sự kiện `social_click`.

6. **Lời nhắc mời cà phê sau khi buổi chơi trả đủ (`#tip-nudge`)**
   - Khi bấm "đã trả" làm buổi chuyển sang `settled` → hiện thẻ nhỏ (không phải modal) mời cà phê, tự ẩn sau 15 giây; mỗi máy tối đa 1 lần/14 ngày và không hiện nếu máy đó đã mở popup cà phê trong 30 ngày (`localStorage`). Sự kiện `tip_nudge_show`, `tip_nudge_open`.

7. **Gói PRO theo nhóm (thêm 2026-12-12, đã deploy `01eaf92`)**
   - Chủ nhóm thấy thẻ **"⭐ Nâng cấp PRO"** cuối thẻ Nhóm ở tab **Thành viên** (`#group-pro-card`, chỉ chủ nhóm) → popup `#modal-pro` chọn gói tháng/năm (+ SĐT/Zalo tùy chọn) → `POST /api/group/pro-requests` lưu bảng `pro_requests` và hiện VietQR vào **tài khoản Tip** với nội dung `PRO <mã mời nhóm>` (tiền tố sửa được, mã mời được chụp lại trong yêu cầu vì chủ nhóm có thể đổi mã mời).
   - Chủ web: tab **"⭐ Nhóm PRO"** trong `/#admin-stats` → thấy yêu cầu, bấm **"✅ Đã nhận tiền · bật +30/+365 ngày"** (đánh dấu yêu cầu `done`), hoặc nhập mã mời để bật tay; danh sách nhóm PRO có +30/+365/Tắt PRO. Hạn cộng nối tiếp nếu còn hạn, nếu hết hạn thì tính hôm nay là ngày 1 (giống Banner Tài trợ). Hết ngày `pro_until` (giờ VN) thì tự về miễn phí.
   - Giá: tab Cấu hình → mục "⭐ Gói PRO cho nhóm" (`pro.price_month` / `pro.price_year`, 0 = ẩn gói đó; số ngày cố định 30/365). Tắt "Bật bán" thì không nhận yêu cầu mới nhưng nhóm đang PRO vẫn giữ quyền lợi.
   - Quyền lợi PRO hiện có: (a) ẩn `#monetization-shelf` (affiliate + tài trợ + ô "Vị trí còn trống") và lời nhắc cà phê sau khi trả đủ cho **mọi máy** trong nhóm (`body.is-pro-group`); chân trang Mời cà phê/Quảng cáo vẫn giữ; (b) **Báo cáo tháng CSV** (UTF-8 BOM, mở bằng Excel): buổi chơi, khoản chi, chuyển khoản (lượt trả bằng quỹ ghi "Trừ quỹ nhóm"), tổng kết từng thành viên (đã ứng, phần phải chịu, còn phải chuyển, còn chờ nhận), và nếu nhóm có quỹ: **sổ quỹ tháng** (tiền quỹ đầu/cuối tháng, nộp/rút, trừ quỹ theo buổi, số dư từng người đầu → cuối tháng; `api/fund_report.py`, tách riêng để tránh import vòng với `routes_fund`). Nhóm miễn phí thấy nút "🔒 Tải báo cáo" mở popup nâng cấp; API trả **402** cho nhóm miễn phí/hết hạn, **403** cho máy không phải chủ nhóm.
   - `/api/group` và phản hồi vào nhóm có thêm `is_pro`, `pro_until`. Sự kiện: `pro_open`, `pro_plan` (trình duyệt), `pro_request`, `pro_export` (chỉ server ghi). Thống kê admin: `pro_requests_new`, `pro_groups_active`, `config_status.pro_active`.

8. **Xếp hạng nhóm (Elo) từ Bảng điểm (thêm 2026-12-12, đã deploy `01eaf92` — miễn phí cho mọi nhóm)**
   - Bảng điểm giờ nhớ tỷ số từng ván (`scoreState.setScores`, hoàn tác vẫn đúng). Kết thúc trận → overlay chiến thắng có nút **"💾 Lưu kết quả cho nhóm"**; sau mỗi ván có thêm **"💾 Dừng trận & lưu kết quả"** (nhóm chỉ đánh 1 ván; lưu xong bảng điểm về 0-0). Chỉ hiện khi máy đã vào nhóm.
   - Popup `#modal-save-match`: chọn Đánh đơn/Đánh đôi rồi chọn thành viên cho từng đội (nhớ đội hình lần trước theo nhóm trong `localStorage` `smashpay.matchLineup`) → `POST /api/matches`. Toast hiện điểm cộng/trừ của từng người.
   - Thẻ **"🏆 Xếp hạng nhóm"** (`#ranking-card`) nằm dưới bảng điểm ở tab **Bảng điểm**: huy chương top 3, điểm Elo, số trận, % thắng, chấm phong độ 5 trận gần nhất, nhãn "Mới" (< 5 trận); mục "📜 Lịch sử trận" có điểm ± từng trận và nút **Xóa** (chỉ chủ nhóm). Thành viên đã ẩn vẫn tính vào điểm người khác nhưng không hiện trong bảng. Chưa vào nhóm thì thẻ mời vào/tạo nhóm.
   - **Nhập trận bằng tay** (2026-12-12): nút "Nhập trận" ở thẻ Xếp hạng mở cùng popup `#modal-save-match` ở chế độ `saveContext = "manual"` — ngày đánh (tối đa 30 ngày trước, không ở tương lai), điểm tối đa 3 ván (ván trống bỏ qua), báo ngay ván hòa / thắng số ván bằng nhau, chọn người như thường. Gửi `played_on` → trận ngày cũ lưu lúc `21:00:00` hôm đó (`BACKDATE_TIME`), Elo tự phát lại theo thứ tự `played_at`; trùng người + tỷ số + cùng ngày → `duplicate: true`. Không đụng tới Bảng điểm.
   - **Hồ sơ người chơi** (2026-12-12): bấm 1 dòng trong bảng xếp hạng → `#modal-player` (`openPlayerProfile` trong app.js) gọi `GET /api/matches/players/{id}` (chỉ thành viên trong nhóm, 404 nếu khác nhóm). Hiện điểm / hạng / thay đổi từ đầu / cao nhất, chuỗi thắng-thua hiện tại, **biểu đồ điểm** SVG vẽ theo đúng bề rộng khung (`playerChartSvg`), thành tích đánh đôi / đánh đơn, thẻ **Đồng đội hợp nhất**, **Đối thủ khó chơi** (thắng < 50%), **Hay thắng nhất** (> 50%) — mỗi cặp cần ≥ `MIN_PAIR_MATCHES` (2) trận, bấm thẻ để sang hồ sơ người đó — bảng Đánh cùng / Đối đầu (tối đa 8) và 10 trận gần đây. Logic thuần ở `rating.player_profile` (test trong `test_rating.py`). Khi `FULL_MATCH_HISTORY_FREE = False`, nhóm miễn phí chỉ thấy biểu đồ 30 ngày (ứng viên quyền lợi PRO). Sự kiện `player_profile_open`.
   - **Hoàn tác trận lưu nhầm** (2026-12-12): máy vừa lưu trận (chọn nhầm người, nhầm tỷ số) tự xóa được trận đó trong **10 phút** mà không cần chủ nhóm (`matches.saved_by` = `device_key` của máy, `saved_at`). Ngay sau khi lưu hiện thanh `#match-undo-bar` "✅ Đã lưu! … ↩ Hoàn tác" (12 giây, có vạch đếm lùi); thẻ Xếp hạng có dải `.ranking-undo` và dòng trận có nút "↩ Hoàn tác N′" (tự hết khi hết giờ). Hoàn tác trận vừa thắng trên Bảng điểm → nút "Lưu kết quả cho nhóm" hiện lại để lưu đúng người. Máy khác / quá 10 phút → 403 (chỉ chủ nhóm xóa). Trận do Giải mini ghi không hoàn tác kiểu này. API trả `undo_seconds` cho từng trận (chỉ với máy đã lưu) và `undo_window_seconds`; không lộ `device_key` của máy khác. Sự kiện `match_undo` (server).
   - Sự kiện `match_save` (server ghi, `target_id` = `singles`/`doubles`) để đo mức dùng ở `/#admin-stats`.
   - Để biến thành quyền lợi PRO sau này: đặt `FULL_MATCH_HISTORY_FREE = False` trong `api/routes_matches.py` → nhóm miễn phí chỉ thấy lịch sử 30 ngày (giao diện tự hiện dòng "🔒 … trận cũ hơn 30 ngày chỉ hiện với nhóm PRO" + nút xem gói PRO cho chủ nhóm); nhóm PRO còn hạn thấy đủ. Nhớ cập nhật quyền lợi PRO trong `monetization.json`/popup PRO nếu bật.

9. **Giới thiệu mở tài khoản ngân hàng (`bank_offer`, thêm 2026-12-12)** — kênh CPA: ngân hàng/mạng tiếp thị trả thưởng mỗi tài khoản mở qua link (VD VPBank NEO trên Ecomobi ~64k/tài khoản eKYC; chương trình "Mời bạn bè" trong app ngân hàng).
   - Chỉ hiện cho người **chưa có STK**: trong popup thêm/sửa thành viên (`#bank-offer-member`, ẩn khi ô số tài khoản có chữ) và trong popup QR khi người nhận chưa có STK (`bankOfferHtml("qr")`).
   - Cấu hình `bank_offer` {enabled, bank_name, title, description, bonus_text, ref_code, cta_text, url} sửa ở tab Cấu hình; `url` rỗng = ẩn. `ref_code` (mã giới thiệu người mở phải nhập) hiện thành nút bấm-để-copy. Sự kiện `bank_offer_click` (target `member`/`qr`/`copy_code`).
   - Mặc định trong `monetization.json`: link giới thiệu **Cake by VPBank** của chủ web + mã `0366866248` (cũng là STK nhận Tip, vốn đã công khai).
   - Cấu hình đã lưu trong DB mà **thiếu cả một mục** (VD lưu trước khi có `bank_offer`/`pro`) thì mục đó lấy từ file/env (`_effective_editable`); mục nào chủ web đã lưu thì giá trị lưu thắng.

10. **Link giới thiệu nhóm `?ref=` (thêm 2026-12-12)** — đo lan truyền giữa các CLB.
   - Cột `groups.ref_code` (6 ký tự, tạo lười qua `GET /api/group/referral`, **khác** mã mời/mã chủ nên chia sẻ không lộ quyền vào nhóm) và `groups.referred_by`. Logic ở `referrals.py`.
   - Mở `/?ref=CODE` → lưu `localStorage["smashpay.ref"]` 60 ngày, xóa khỏi URL; khi tạo nhóm gửi `ref` trong `POST /api/groups` (mã sai bị bỏ qua, không lỗi).
   - Nút "🎁 Giới thiệu cho nhóm khác" ở chân trang (Web Share hoặc copy). `/#admin-stats` → khối "Giới thiệu nhóm mới": tổng, 30 ngày, top nhóm giới thiệu (chỉ hiện `Nhóm #id`, không hiện tên). Sự kiện `referral_share`.
   - Gợi ý về sau: thưởng nhóm giới thiệu bằng ngày PRO miễn phí.

11. **Ảnh tổng kết buổi chơi gửi Zalo (thêm 2026-12-12)** — vòng lan truyền miễn phí: mỗi ảnh có chân "Chia tiền cầu lông trong 1 phút · miễn phí" + link `?ref=` của nhóm.
   - Nút "🖼️ Ảnh gửi nhóm" cạnh "Copy gửi Zalo" → vẽ canvas 1080px (`drawSessionSummary` trong app.js: tổng chi, chi theo mục, tối đa 12 lượt chuyển + STK) → popup `#modal-share-image` với "Chia sẻ ảnh" (Web Share files, chỉ hiện khi máy hỗ trợ) và "Tải ảnh". Sự kiện `share_image` (`open`/`native`/`download`).

12. **Thanh cuộn "kẹo bạc hà" (2026-12-12)** — `::-webkit-scrollbar*` + `scrollbar-color` cuối `styles.css` (trước khối tiêu đề): viên thuốc gradient mint→teal có chấm trắng, không mũi tên. Dải cuộn cố ý ẩn (`scrollbar-width: none`: carousel affiliate, hàng chip) vẫn ẩn.

13. **Tư vấn cầu lông `/#tu-van` (2026-12-12, miễn phí, public)** — `static/advisor.js` + `advisor.py` + `/api/advisor/*`.
   - **Chọn vợt:** trình độ, lối đánh, đánh đơn/đôi, sức tay, ngân sách, hãng ưa thích, đau tay/khuỷu → hồ sơ (điểm cân bằng / độ cứng / trọng lượng) → 4 vợt hợp nhất (ưu tiên đúng hãng, đa dạng hãng), lý do bằng lời, nhãn "nâng cấp"/"rẻ hơn", + cước & độ căng gợi ý. Cập nhật ngay mỗi lần chạm.
   - **Giày · Cước · Cầu:** giày (bàn chân thường/bè/mu cao, ưu tiên bám/êm/nhẹ, ngân sách — có bản Wide), cước (cảm giác, trình độ, hay đứt, đau tay → độ căng), quả cầu (tập/phong trào/thi đấu, ngân sách).
   - **Luật cầu lông:** hỏi-đáp tìm kiếm được (giao cầu, sân, lỗi, let, ứng xử), sơ đồ ô giao cầu, so sánh **3×21 và 3×15**. Nguồn: BWF thông qua thể thức 3×15 tại AGM 25/4/2026, áp dụng từ **4/1/2027** (15 điểm, 14-14 phải hơn 2, chạm 21 thắng, nghỉ giữa ván ở 8).
   - Link shop: `shop_search_url` → bọc `advisor.link_template` (VD deep link ACCESSTRADE `https://go.isclix.com/deep_link/<id>?url={url}`) nếu chủ web điền ở tab Cấu hình → mục "Tư vấn". Sự kiện `advisor_open`, `advisor_click`. Lối vào: nút ở màn hình vào nhóm, thẻ trong `#monetization-shelf`, chân trang.
   - **Bảng điểm:** ván 15 điểm chạm trần 21 (`GAME_CAPS`), nhắc nghỉ giữa ván/đổi sân ở điểm 8 (`GAME_INTERVALS`).

14. **Giá khách vãng lai cố định (2026-12-12)** — ô "Giá khách vãng lai" khi tạo/sửa buổi (`sessions.guest_fee`). Khách (thành viên `is_regular = 0`, chụp vào `session_participants.is_guest` lúc thêm vào buổi) trả đúng giá đó cho phần sân + cầu; thành viên cố định chia phần còn lại theo tỷ lệ, nước/bánh/gửi xe vẫn tính riêng. Giá vượt tổng → chặn ở tổng + cảnh báo. Nhãn "khách" trong bảng, ghi chú `#session-guest-note`, dòng trong tin nhắn Zalo.

15. **Chia cặp cân sức theo Elo (2026-12-12, miễn phí)** — nút "Chia cặp" ở thẻ Xếp hạng (`#modal-pairing`): chọn người có mặt, đánh đôi/đơn, số sân (≤ 8) → `POST /api/matches/pairing` xếp sân chênh lệch điểm ít nhất, cho người ngồi chờ vào trước, tránh lặp đồng đội trong tối. "Chốt lượt này" → lượt tiếp theo; "Đánh trận này trên Bảng điểm" đặt tên đội + đội hình vào Bảng điểm; "Copy" gửi Zalo. Trạng thái tối nay lưu `localStorage["smashpay.pairing"]` (tự xóa qua ngày mới). Sự kiện `pairing_open`, `pairing_plan` (server).

16. **Gói PRO: dùng thử + thưởng giới thiệu + ghi rõ quảng cáo (2026-12-12)**
   - Dùng thử `pro.trial_days` (mặc định 14, 0 = tắt) — chủ nhóm bấm 1 lần/nhóm (chưa từng có `pro_until`) → `POST /api/group/pro-trial` (403 khi tắt, 409 khi đã dùng). Admin thấy nhãn "🎁 Dùng thử".
   - Thưởng giới thiệu `pro.referral_days` (mặc định 30): khi chủ web kích hoạt PRO **trả tiền** (≥ 30 ngày) lần đầu cho nhóm được giới thiệu (`?ref=`), nhóm giới thiệu được cộng ngày PRO 1 lần (`groups.referral_rewarded`). Thẻ PRO có nút "Gửi link" giới thiệu.
   - Dòng "Liên kết tiếp thị" (`#aff-disclosure`) dưới thẻ affiliate (minh bạch quảng cáo theo luật).

17. **Công nợ chưa trả qua nhiều buổi (2026-12-12)** — thẻ `#debts-card` đầu tab **Lịch sử**: tổng còn nợ, mỗi cặp "A → B: số tiền (n buổi)" (4 dòng đầu + "Xem thêm"), bấm để xem từng buổi, gợi ý bù trừ khi B cũng nợ A. Nút **Nhắc qua Zalo** (copy lời nhắc + STK + link ảnh VietQR `.png` đúng tổng), **Mã QR** (popup QR dùng chung `renderQrModal`), **Đã trả hết** (`POST /api/settlements/mark-paid`, buổi đủ tiền tự chuyển `settled`). Chỉ quét tối đa 60 buổi chưa xong gần nhất (`MAX_DEBT_SESSIONS`).

18. **Đăng ký buổi tới (2026-12-12, miễn phí — kéo người mới vào app)** — thẻ `#signups-card` đầu tab **Buổi chơi**: "+ Tạo lịch" (tên, ngày, giờ, sân, số chỗ, giá khách, ghi chú) → copy/chia sẻ lời mời Zalo kèm `/?dk=<token>`. Người nhận link (không cần vào nhóm) thấy giờ/sân/ai đi, gõ tên để giữ chỗ; hết chỗ vào **danh sách chờ**, tự hủy được trên chính máy đó (`localStorage["smashpay.signupDevice"]`). Trưởng nhóm thêm/xóa tên, đóng/mở, xóa lịch, và **"Tạo buổi chơi từ danh sách"** (khớp tên với thành viên không dấu/không hoa thường, tên mới thêm vào nhóm dạng khách vãng lai, mang theo giá khách). Trang công khai có chân "Chia tiền sân, cầu … bằng SmashPay". Sự kiện `signup_create` (server), `signup_share`, `signup_view`.
   - **Báo có chỗ cho người chờ (thêm 2026-12-12):** có người hủy / trưởng nhóm xóa tên / tăng số chỗ → tên đầu danh sách chờ tự lên và được đánh dấu `signup_entries.promoted_at` (`_promote` trong `routes_signups.py`; cột thêm bằng `_ensure_signup_tables`, idempotent). Trang công khai hiện nhãn "vừa có chỗ" + băng "🎉 … đã có chỗ" cho chính máy đã đăng ký tên đó. Trưởng nhóm thấy "N vừa có chỗ" trên thẻ và hộp **"Báo trong Zalo"** (copy lời báo kèm link; máy đã báo thì không nhắc lại — `localStorage["smashpay.signupNotified"]`). Không gửi tin tự động (chưa có Zalo OA).
   - **Thêm vào lịch điện thoại:** máy đã ghi tên thấy "Lịch Google" (link `calendar.google.com/calendar/render`, giờ VN = UTC+7) và "iPhone / khác" (`calendar.ics`: sự kiện 2 tiếng, nhắc trước 2 tiếng; không có giờ thì cả ngày; dòng gập ≤ 75 byte theo RFC 5545). Sự kiện `signup_notify`, `signup_calendar` (`google`/`ics`).
   - **Lặp lại hằng tuần** (`signups.repeat_weekly`, `signups.next_id`): qua ngày đánh (hoặc khi "Tạo buổi chơi từ danh sách") app tự mở lịch tuần sau cùng thứ/giờ/sân/số chỗ/giá, ngày trong tiêu đề tự đổi, lịch cũ tự đóng. **Link cũ đi theo chuỗi `next_id`** tới buổi gần nhất chưa qua (`_roll_weekly` trong `_public_signup`), nên nhóm chỉ ghim 1 link trong Zalo. Nút "+ Tạo lịch tuần sau" (`POST /api/signups/{id}/next`, gọi lại trả về đúng bản đã tạo) dùng được cho cả lịch một lần; bật/tắt lặp trong popup quản lý.

19. **Quỹ nhóm (2026-12-12)** — thẻ `#fund-card` ở tab **Thành viên** + hộp `#session-fund-box` trên danh sách chuyển khoản của buổi.
   - Sổ quỹ là các dòng số tiền có dấu (`fund_entries`): **nộp** (+) / **rút** (−) đổi số dư người đó và tiền quỹ; **trừ quỹ cho buổi** ghi cho mỗi người `net` của buổi (đã ứng − phần phải chịu, sau ghép trả chung). **Thủ quỹ** được coi là trả bằng tiền quỹ: khoản thủ quỹ ứng không cộng cho họ mà ghi 1 dòng tiền quỹ giảm (`session_cash`, `member_id` NULL). Nhờ vậy **tiền quỹ luôn = tổng số dư** (test kiểm tra). Không chọn thủ quỹ thì ai ứng tiền được cộng vào số dư, tiền quỹ không đổi.
   - Trừ quỹ: đánh dấu mọi lượt chuyển của buổi là đã trả (nhớ id trong `fund_marked_ids`, dòng chuyển khoản hiện "Đã trừ quỹ nhóm"); bấm lại sau khi sửa chi phí = trừ lại theo số mới (hộp báo "Chi phí đã đổi"); **Hoàn tác** xóa các dòng quỹ của buổi và mở lại đúng những lượt đã đánh dấu. Xóa buổi thì các dòng quỹ của buổi tự mất (FK cascade). Buổi số tiền chưa cân → từ chối (400). Buổi đã tự đánh dấu trả hết → không gợi ý trừ quỹ.
   - Thẻ quỹ: tiền quỹ đang giữ, thủ quỹ + mức nộp, số dư từng người (âm lên đầu, đỏ), "+ Nộp" từng người, "Nhắc nộp quỹ" (copy Zalo: ai âm bao nhiêu, STK thủ quỹ, link ảnh VietQR mức nộp), "Lịch sử quỹ" (nộp/rút xóa được; buổi bấm để mở). Nhóm chưa có quỹ: thẻ giới thiệu 3 bước; trong buổi có dòng gợi ý "Nhóm có quỹ chung?…".
   - **Quỹ sắp cạn (2026-12-12):** `fund_outlook.py` (thuần) ước tính **mỗi buổi tốn bao nhiêu** từ các dòng quỹ của tối đa 6 buổi trừ quỹ gần nhất (thay đổi âm = phần phải chịu; người tự ứng tiền không phải thủ quỹ thì buổi đó không tính) → `outlook` {`avg_session_cost`, `sessions_left`, `low` (quỹ < 2 buổi)} và cho từng người `status` (`owing` âm quỹ / `low` còn tiền nhưng không đủ buổi tới / `ok`), `need`, `suggest` (số nên nộp: ít nhất đủ buổi tới, bằng mức nộp gợi ý nếu có, không thì đủ ~4 buổi; làm tròn 10.000đ). Thẻ quỹ: dòng "Mỗi buổi ~X · quỹ đủ khoảng N buổi nữa", khung cam **"Quỹ sắp cạn"** + nút "Kêu gọi nộp quỹ", dòng người "sắp hết · nên nộp X", nút "+ Nộp" điền sẵn số gợi ý. Sau khi trừ quỹ cho buổi mà quỹ sắp cạn, hộp trong buổi hiện "Quỹ còn X — chưa đủ 1 buổi" + "Nhắc nộp quỹ". Lời nhắc Zalo có số buổi còn đủ và số nên nộp của từng người. Sự kiện `fund_remind` (target `copy` / `low` / `session`).
   - **Ứng viên quyền lợi PRO:** công tắc `pro.fund_pro_only` (tab Cấu hình → Gói PRO, mặc định tắt). Bật thì nhóm miễn phí chỉ xem, ghi cần PRO (dùng thử tính); popup PRO tự thêm dòng "💰 Quỹ nhóm". Chỉ có hiệu lực khi đang bật bán PRO.
   - Sự kiện `fund_open`, `fund_remind` (trình duyệt), `fund_entry`, `fund_session` (server).

20. **Giải mini trong nhóm (2026-12-12, miễn phí)** — nút "Giải mini" ở thẻ Xếp hạng (tab Bảng điểm) → `#modal-tournament`.
   - Tạo: tên, đánh đôi/đơn, 11/15/21 điểm, chọn người (mặc định người có mặt ở Chia cặp hôm nay, không thì thành viên cố định), "Có trận chung kết", "Tính vào Elo". Xem trước "6 người → 3 đội, 3 trận…" và báo lỗi số người lẻ / < 3 đội / > 10 đội.
   - Đang diễn ra: thanh tiến độ, bảng xếp hạng (Tr/T/B/HS), lịch theo lượt, ô nhập tỷ số từng trận (Enter để lưu, "Sửa", "Xóa tỷ số"); xong vòng tròn thì trận **Chung kết** (nhất – nhì) tự hiện, chưa đánh thì tự đổi theo bảng. Có nhà vô địch → khung cúp. "Copy kết quả gửi Zalo", "Kết thúc giải" (khóa tỷ số), "Xóa giải" (trận đã tính Elo vẫn giữ).
   - **Đánh trên Bảng điểm:** mỗi trận chưa có tỷ số có nút này → Bảng điểm đặt tên 2 đội, số điểm của giải, 1 ván (`scoreState.tournamentLink`, nhớ cài đặt cũ trong `prev`), dải `#sb-tour-banner` ("Xem giải" / "Bỏ liên kết"). Thắng ván → nút "💾 Lưu vào giải mini" (`PUT` tỷ số vào giải; **không** đi qua popup lưu Elo thường để khỏi tính 2 lần). "Làm mới trận đấu" sau khi lưu trả lại tên đội + cài đặt cũ; đổi nhóm thì tự bỏ liên kết.
   - **Ảnh kết quả giải** (nút "Ảnh gửi nhóm"): canvas 1080px — vô địch, bảng xếp hạng, tối đa 12 kết quả, chân có link `?ref=` của nhóm. Dùng chung popup `#modal-share-image` với ảnh tổng kết buổi qua `presentShareImage(canvas, {fileName, text, title, hint, source})`; popup này có `z-index` cao hơn để nổi trên popup Giải mini. Sự kiện `share_image` target `tournament`.
   - **Thể thức loại trực tiếp** (2026-12-12): ô chọn "Vòng tròn" / "Loại trực tiếp" khi tạo giải (`format`, lưu trong `tournaments.data` nên không cần migration). 3–16 đội, xếp hạt giống theo Elo đội (`seed_order`: hạt giống 1 và 2 chỉ gặp nhau ở chung kết), số đội không phải lũy thừa 2 thì **các đội mạnh nhất được miễn vòng đầu** (không tạo trận, đội vào thẳng vòng 2). Tùy chọn **tranh hạng ba** (`third_place`, cần ≥ 4 đội). Giao diện: **nhánh đấu** dạng cột theo vòng (Vòng 1/8 → Tứ kết → Bán kết → Chung kết, cuộn ngang trên điện thoại, ô "miễn vòng đầu"), trận chưa đủ đội ghi "Thắng trận N"; bấm 1 trận để mở ô nhập tỷ số bên dưới (mặc định trận tiếp theo có đủ 2 đội; lưu xong tự sang trận kế). Đội thắng tự vào vòng sau (`sync_knockout`); sửa / xóa tỷ số một trận mà trận sau nó đã có tỷ số → 409 "Xóa tỷ số trận 9 và 10 trước". Có thứ hạng Vô địch / Á quân / Hạng ba / Hạng tư (hoặc Đồng hạng ba), lời nhắn Zalo theo vòng, ảnh kết quả có mục "Thứ hạng" và nhãn vòng (TK/BK/CK/H3). "Đánh trên Bảng điểm" dùng được như vòng tròn. Sự kiện `tournament_create` target `doubles_ko` / `singles_ko`.
   - Sự kiện `tournament_open`, `tournament_share` (trình duyệt), `tournament_create` (server).

21. **Trang đăng ký công khai mời người lạ** dùng app: khung cuối trang có "Tạo nhóm của bạn" (mở màn hình vào nhóm) và "Tư vấn chọn vợt" (sự kiện `signup_view` với `cta_group` / `cta_advisor`).

22. **Trang tìm kiếm Google (2026-12-12)** — `/vot-cau-long` ("Chọn vợt cầu lông theo trình độ và ngân sách": cách đọc thông số, 4 bảng vợt theo trình độ có giá tham khảo, cước, quả cầu, nút sang Tư vấn tương tác `/#tu-van-vot`) và `/luat-cau-long-3x15` (bảng so sánh 3×21 / 3×15, luật giữ nguyên, câu hỏi thường gặp, nguồn BWF). Có `robots.txt` + `sitemap.xml`, `<meta name="description">` cho trang chủ, link 2 trang ở chân trang app. Sau khi deploy: chủ web nên khai báo sitemap trong Google Search Console.

23. **Icon mới cùng phong cách** `static/img/icons/`: `racket`, `rulebook`, `shoe`, `ticket`, `pairs`, `calendar`, `piggy`, `cup`, `scorecard`, `chart`, `tube`, `recap` (cuốn sổ kỷ niệm có ngôi sao).

24. **Kho cầu (2026-12-12, miễn phí)** — nhóm mua cầu theo ống, mỗi buổi dùng vài quả. Thẻ `#shuttle-card` ở tab **Thành viên** (dưới Quỹ nhóm) + hộp `#session-shuttle-box` dưới danh sách chi phí của buổi.
   - **Ghi lần mua** (`#modal-shuttle-batch`): loại cầu (gợi ý sẵn), số ống, quả/ống (12), giá mỗi ống, **ai bỏ tiền**, ngày mua → bảng `shuttle_batches`. Máy nhớ người trả lần trước (`localStorage["smashpay.shuttlePayer"]`), mặc định thủ quỹ.
   - **Trong buổi:** chọn số quả đã dùng (nút −/+ hoặc gõ; gợi ý = trung bình các buổi gần đây; gõ quá kho thì báo và khóa nút) → `PUT /api/sessions/{id}/shuttles` lấy cầu **ống cũ trước** (`shuttle_stock.allocate`) và tạo khoản chi `shuttle` "Cầu trong kho · N quả (loại)" chia đều cho người trong buổi, **người trả = người mua ống** (mua nhiều lần khác người → mỗi người 1 khoản), nên họ được hoàn qua các lượt chuyển khoản. Tiền tính theo số quả lũy kế của từng ống (`usage_amount`) nên dùng hết ống thì tổng các buổi = đúng giá ống. Sửa số quả = thay thế (không cộng dồn); "Bỏ" (count 0) trả cầu về kho. Xóa khoản chi đó bằng tay hoặc xóa buổi cũng trả cầu về kho (`shuttle_usage.expense_id` ON DELETE CASCADE). **Tạo buổi từ mẫu không chép khoản cầu kho** (`_copy_session_expenses` bỏ qua) để không tính tiền cầu 2 lần.
   - **Thẻ Kho cầu:** số quả còn (≈ ống), mỗi buổi ~N quả · đủ khoảng X buổi, từng lần mua (thanh còn lại, ~giá/quả, "Đã hết" = bỏ phần hỏng/thất lạc khỏi kho, "Mở lại", "Xóa" chỉ khi chưa dùng — đã dùng thì 409), "Các buổi đã dùng". **Sắp hết** (≤ max(6, trung bình/buổi)) → khung cam với nút **mua cầu qua link affiliate `shuttle`** trong cấu hình kiếm tiền (sự kiện `affiliate_click` target `shuttle`) và "Nên mua cầu nào?" (mở Tư vấn tab Giày · Cước · Cầu) — **kênh kiếm tiền đúng lúc người dùng cần mua**.
   - API: `GET /api/shuttles`, `POST /api/shuttles/batches`, `POST /api/shuttles/batches/{id}/close`, `DELETE /api/shuttles/batches/{id}`, `GET/PUT /api/sessions/{id}/shuttles` (`api/routes_shuttles.py`, logic thuần `shuttle_stock.py`). Tối đa 30 lần mua chưa hết/nhóm. Sự kiện `shuttle_batch`, `shuttle_use` (server).

25. **Nhìn lại tháng / năm (2026-12-12, miễn phí — vòng lan truyền cuối năm)** — thẻ `#recap-card` ở tab **Lịch sử** (dưới Công nợ, chỉ hiện khi nhóm đã có buổi chơi): "Tháng này" / "Năm 2026". Tháng 12 và tháng 1 thẻ đổi thành **"Tổng kết năm … của nhóm"** (tháng 1 xem lại năm vừa qua).
   - Popup `#modal-recap`: ô chọn tháng / năm (các tháng có buổi hoặc trận, tối đa 24), ô số lớn (buổi chơi, tổng chi + trung bình/buổi, trận đã lưu, quả cầu trong kho), **Chăm đi nhất** (top 3, x/y buổi), **Điểm nhấn** (ứng tiền nhiều nhất, thắng nhiều nhất, tiến bộ nhất +Elo, cặp đôi ăn ý, chuỗi thắng dài nhất, trận kịch tính nhất, vô địch giải mini trong kỳ, tháng sôi động nhất, ngày hay đánh), **Tiền bạc** theo mục + bảng từng người (buổi, phần chịu, TB/buổi).
   - **Ảnh gửi nhóm** (canvas 1080px, `drawRecapImage`, tiền rút gọn "1,02 triệu", chân có link `?ref=`) và **Copy gửi Zalo**. Chủ nhóm xem tháng có nút "Báo cáo Excel" (PRO; nhóm miễn phí thấy 🔒 mở popup PRO) dùng lại `downloadMonthReport(month)`.
   - **Kiếm tiền:** nếu kỳ đó có tiền cầu và cấu hình có thẻ affiliate `shuttle`, mục Tiền bạc hiện "Tiền cầu …: X. Mua theo ống / thùng thường rẻ hơn" + nút mua (sự kiện `affiliate_click` target `shuttle`).
   - Sự kiện `recap_open` (target `month` / `year`), `recap_share` (`image` / `copy`).

---

## 3. Lộ trình việc cần làm tiếp (Cho AI kế tiếp thực hiện)

Xếp theo thứ tự ưu tiên từ cao xuống thấp:

### ✅ ĐÃ XONG — Việc 1: Chủ web tự sửa Link Affiliate, Banner Tài trợ & tài khoản Tip trên `/#admin-stats`
- Bảng `app_settings` (key `monetization_config`) trong `data/badminton.db` → sync Botkeep "Merge files" không ghi đè.
- API: `GET/PUT/DELETE /api/admin/monetization` (dependency `require_admin` dùng chung với `/api/admin/stats`). `DELETE` = quay về `monetization.json`.
- **Ghi (PUT/DELETE) yêu cầu `SMASHPAY_ADMIN_KEY` dài ≥ 12 ký tự** (vì có thể đổi STK nhận tiền); key ngắn hơn chỉ xem được thống kê.
- Mỗi affiliate có cờ `enabled`; tối đa 12 thẻ; `id` tự slug & chống trùng; URL không phải http(s) → 400.
- UI: tab "⚙️ Cấu hình kiếm tiền" trong `#modal-admin-stats`, có nhận diện link (s.shopee.vn ✅ / shopee.vn/search ⚠️ chưa hoa hồng), lượt bấm theo từng thẻ, sắp xếp ↑↓, xác nhận khi đổi STK nhận tiền.
- Test: `test_monetization.py` (403/503, lưu DB ghi đè file+env, chặn `javascript:`/`data:`, key ngắn, chống dò key, chống spam sự kiện).

### Ghi chú khả năng mở rộng (đã đánh giá 2026-12-11)
- Kiến trúc FastAPI 1 tiến trình + SQLite WAL, cô lập dữ liệu theo `group_id`, đủ cho vài nghìn nhóm trên 1 slot. Đã thêm index theo `group_id`/`session_id` (`_ensure_scale_indexes`).
- Khi nào cần tái cấu trúc: chạy nhiều worker/instance (rate limit in-memory sẽ không còn đúng → cần Redis; SQLite nên chuyển Postgres), hoặc khi ghi đồng thời nhiều gây lỗi `database is locked`. Lưu ý `_load_session_full` có ghi DB ngay trong request GET (đồng bộ settlements/status).
- Đã tái cấu trúc (2026-12-11): `main.py` 1.600 dòng → gói `api/` theo miền; startup dùng `lifespan`; admin frontend tách `static/admin.js` tải lười; thêm giới hạn tạo nhóm / yêu cầu vào nhóm / dò mã nhóm.
- Thêm endpoint mới: viết trong router `api/routes_*.py` phù hợp (hoặc file router mới rồi thêm vào vòng `include_router` trong `main.py`), model vào `api/schemas.py`.

### (Lưu trữ) Mô tả gốc của Việc 1
- **Vấn đề hiện tại:** Muốn thay link `s.shopee.vn/...`, bật Banner Tài trợ hay đổi thông tin nhận cà phê đều phải sửa file `monetization.json` rồi push Git và đồng bộ Botkeep. Chủ web cần thao tác hoàn toàn bằng điện thoại.
- **Hướng triển khai đề xuất:**
  1. Thêm bảng `app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT)` vào `database.py` (nằm trong `data/badminton.db` nên không bị ghi đè khi sync Botkeep).
  2. Cập nhật `load_monetization_config()` trong `monetization.py`: ưu tiên đọc JSON từ `app_settings` (nếu đã lưu), nếu chưa có mới fallback về `monetization.json`, sau cùng là biến môi trường `SMASHPAY_*`.
  3. Thêm API `GET /api/admin/monetization` và `PUT /api/admin/monetization` (bảo vệ bằng `X-Admin-Key` dùng chung logic kiểm tra với `/api/admin/stats`) để đọc/lưu cấu hình `tip`, `sponsor`, `affiliates` (nhớ giữ kiểm tra `_safe_http_url` cho mọi URL và validate kiểu dữ liệu bằng Pydantic).
  4. Bổ sung UI form chỉnh sửa gọn gàng bên trong `#modal-admin-stats` (`static/index.html`, `static/app.js`, `static/styles.css`):
     - Tab hoặc khối **"Thống kê"** và khối **"Cấu hình kiếm tiền"**:
       - Sửa nhanh URL + tiêu đề + giá gợi ý cho các thẻ Affiliate (hoặc thêm/xóa/tạm tắt từng thẻ).
       - Bật/tắt & điền Banner Tài trợ (Tên sân/shop, mô tả, mã giảm giá, link).
       - Sửa thông tin Cake Bank / ngân hàng nhận Tip VietQR.
     - Nút **Lưu cấu hình** -> gọi `loadMonetizationConfig()` để cập nhật giao diện ngay lập tức.
  5. Viết test trong `test_monetization.py` kiểm tra từ chối 403/503 khi sai/thiếu key, lưu cấu hình vào DB, override `monetization.json`, và chặn URL `javascript:`.

### Việc tiếp theo đề xuất (từ nghiên cứu nhu cầu đêm 2026-12-12)
- ✅ **Quỹ nhóm** — đã xong (mục 2.19), có sổ quỹ trong CSV tháng của PRO, và cảnh báo **quỹ sắp cạn** + số nên nộp từng người.
- ✅ **Giải đấu mini** — đã xong (mục 2.20, kể cả đánh trên Bảng điểm, ảnh kết quả và thể thức loại trực tiếp có nhánh đấu). Có thể thêm: vòng bảng + loại trực tiếp (chia bảng rồi đánh knock-out).
- ✅ **Đăng ký buổi định kỳ** — đã xong (mục 2.18). ✅ Báo có chỗ cho người chờ + thêm vào lịch (copy Zalo, `.ics`). Còn: gửi tin tự động qua Zalo OA / Web Push.
- ✅ **Kho cầu** — đã xong (mục 2.24), có nút mua cầu qua link affiliate khi kho sắp hết. Chủ web nên thay link affiliate thẻ `shuttle` bằng link hoa hồng thật.
- **Kiếm tiền:** chủ web điền `advisor.link_template` (ACCESSTRADE/Shopee deep link) để mọi link trong Tư vấn có hoa hồng; đăng ký CPA mở tài khoản ngân hàng qua mạng tiếp thị (VD Ecomobi); bán quảng cáo theo khu vực sân; đa môn (pickleball).

### Việc 2: Thay 4 link search Shopee bằng Link Affiliate thật (cần phối hợp với chủ web)
- Chủ web cần đăng ký bằng tài khoản chính chủ tại `https://affiliate.shopee.vn` (hoặc trên app Shopee: *Tôi → Shopee Tiếp Thị Liên Kết*), `https://accesstrade.vn`, hoặc TikTok Shop Affiliate, rồi **tự dán link rút gọn (`https://s.shopee.vn/...`) vào tab "Cấu hình kiếm tiền" trên `/#admin-stats`** (Việc 1 đã xong). Trong lúc chờ duyệt có thể bỏ tick "Hiển thị" từng thẻ.
- Nếu chủ web muốn tránh hiển thị các link search không sinh lời trong thời gian chờ Shopee duyệt (1–5 ngày làm việc), có thể thêm cờ `"enabled": true/false` cho từng affiliate item hoặc tạm xóa `url` trong config.

### Việc 3: Mở rộng kênh thu tiền trực tiếp không phụ thuộc sàn (tùy chọn với chủ web)
- ✅ ĐÃ XONG (2026-12-11): **Bán vị trí quảng cáo cho sân / shop** — xem mục 2.4 ở trên.
- Còn lại: chủ web tự đi mời 3–5 sân/tiệm đan vợt quen (gửi link app + ảnh ô "Vị trí còn trống"); điền `advertise.contact_url` (Zalo) trong trang quản trị nếu muốn khách nhắn trực tiếp.
- **Tính năng Gói PRO thu phí từ các Trưởng nhóm / CLB khác** (nếu chủ web muốn thương mại hóa app như một SaaS):
  - **Quỹ CLB theo tháng:** Thành viên nộp quỹ đầu tháng, app tự trừ tiền mỗi buổi đi đánh thay vì chuyển khoản từng buổi.
  - **Xuất báo cáo tổng kết tháng (CSV / Excel / Ảnh thẻ chia tiền đẹp gửi Zalo).**
  - ✅ **Chia cặp / Xoay tua sân đánh công bằng** theo Elo — đã xong (mục 2.15). ✅ Lưu lịch sử Bảng điểm + Elo nhóm đã xong (mục 2.8). ✅ Nhập kết quả tay và hồ sơ người chơi (biểu đồ điểm, đồng đội hợp nhất, đối thủ khó chơi) đã xong. ✅ Hoàn tác cho máy vừa lưu nhầm (10 phút) đã xong.
  - **Đa môn thể thao:** Thêm lựa chọn môn khi tạo nhóm (**Pickleball**, **Tennis**, **Bóng đá phủi**) để nhân rộng tệp người dùng.
  - ✅ ĐÃ XONG (2026-12-12, đã deploy): **Cổng mở khóa PRO theo nhóm** (`plan` / `pro_until`, VietQR + duyệt kích hoạt từ `/#admin-stats`) với 2 quyền lợi đầu: ẩn khu vực quảng cáo + báo cáo tháng CSV — xem mục 2.7. Các ý tưởng ở trên (quỹ CLB, Elo, đa môn) có thể gắn sau `require_pro_owner` / `groupIsPro()`.
  - ✅ ĐÃ XONG (2026-12-12, chủ web chọn): nhãn "PRO" cạnh logo đầu trang (`#brand-pro-badge`) **chỉ hiện khi nhóm đang có PRO** (`body:not(.is-pro-group) .brand-badge-pro { display: none }`); màn hình vào nhóm không còn nhãn PRO.

---

## 4. Quy trình kiểm thử & Triển khai chuẩn (BẮT BUỘC TUÂN THỦ)

### Kiểm thử trước khi commit
```bash
node -c static/app.js
node -c static/admin.js
python -m pytest -v
python -m unittest -v test_calculator.py
python -m unittest -v test_rating.py
python -m unittest -v test_pairing.py
python -m unittest -v test_tournament.py
python -m unittest -v test_shuttle_stock.py
python -m unittest -v test_fund_outlook.py
python -m unittest -v test_recap.py
node -c static/advisor.js
```

### Triển khai lên Botkeep (`https://smashpay.bot-keep.xyz`)
- Botkeep bot ID: `656d37d2-f83b-4e4b-a1e7-1085d4338df1`
- Bảng điều khiển: `https://botkeep.cloud/app/bots/656d37d2-f83b-4e4b-a1e7-1085d4338df1/github` (chủ web tự đăng nhập; AI không nhập mật khẩu/OAuth). `git push` **không** tự deploy.
- Trình tự đã kiểm chứng: tab **GitHub** → bấm **Check repository** (nút Sync mới mở khóa, hiện commit sẽ kéo về) → xác nhận radio **Merge files** → **Sync repository** → gõ `SmashPay` → Confirm (để tick "Start the server after the import"). Mất khoảng 1 phút; bấm Refresh tới khi thấy commit mới + Running.
- Kiểm tra sau deploy: `fetch('/', {cache:'no-store'})` phải chứa `app.js?v=<bản mới>`; `index.html` được phục vụ với `Cache-Control: no-cache` nên điện thoại nhận bản mới ngay.
- **QUY TẮC SỐNG CÒN:** Khi bấm **Synchronize** trên tab **GitHub** của Botkeep, **BẮT BUỘC chọn chế độ `"Merge files"`** (tuyệt đối KHÔNG chọn Overwrite/Delete) để không làm mất cơ sở dữ liệu thật `data/badminton.db` và file `.env` đang nằm trên server. Nhập xác nhận `"SmashPay"` nếu có hộp thoại hỏi.
- Nếu Botkeep trả về HTTP 503 ("service is busy") khi đồng bộ lúc bot đang chạy: sang tab **Overview** bấm **Stop** chờ chuyển Offline, thực hiện sync **Merge files**, rồi bấm **Start** lại.
- Biến môi trường cấu hình trên Botkeep tab **Environment** được ghi ra file `.env` trong container; ứng dụng đọc bằng `load_dotenv()` trong `monetization.py`.

---

## 5. Các quy tắc kỹ thuật đã xử lý (Không làm hỏng lại)

1. **Thanh điều hướng mobile ở chế độ xoay ngang (Landscape):** Dùng `@media (max-width: 768px), ((orientation: landscape) and (max-height: 550px))` để giữ `.nav-tabs-mobile` (`z-index: 99999`) luôn hiện khi điện thoại xoay ngang; `.topbar` ở `z-index: 96000`; `.group-gate` ở `95000`; tất cả modal ở `100010`.
2. **Đồng bộ danh sách người tham gia khi sửa khoản chi:** Backend (`_prune_all_orphaned_expense_participants` + lọc trong `_load_session_full`, `_copy_session_expenses`, `_write_expense_children`) và frontend (`sessionParticipantIdSet`, `filterToSessionParticipants`, `openEditExpense`) luôn cắt bỏ thành viên đã bị gỡ khỏi buổi để tránh lệch số lượng giữa popup sửa và thẻ hiển thị ngoài.
3. **Ẩn khu vực kiếm tiền đúng ngữ cảnh:** `#monetization-shelf` và `#app-support-footer` bị ẩn bằng CSS khi có `body.group-locked`, `body.gate-open`, `body.on-scoreboard` hoặc `body.in-fullscreen` (và chỉ hiện trên tab Buổi chơi / Lịch sử / Thành viên sau khi đã vào nhóm).
4. **Không lộ mật khẩu/bí mật lên Git:** `.gitignore` đã chặn `data/*.db` và `.env`. Mật khẩu quản trị `SMASHPAY_ADMIN_KEY` luôn đặt ở môi trường Botkeep, không hardcode trong code.
5. **Khoảng trống dưới tab ngắn (sửa 2026-12-12):** đừng đặt `min-height` theo chiều cao màn hình cho `.tab-panel.active` — tab ngắn (Lịch sử ít buổi) sẽ đẩy `#monetization-shelf` xuống tạo khoảng trắng lớn. Chiều cao tối thiểu đặt ở `.container` (thanh dưới không nhảy), riêng `#tab-scoreboard` giữ `min-height` của nó.
6. **Tiêu đề dễ thương (2026-12-12):** `.section-head h2/h3`, `.monetization-title-wrap h3`, `.session-title` = chữ xanh đậm `#065f46` + vệt dạ quang pastel (`::after`, `z-index: -1`) + sao hồng nhỏ (ảnh nền). Khối CSS này để **cuối** `styles.css`; đừng đổi sang chữ gradient (`background-clip: text`) vì vệt màu sẽ đè lên chữ. Modal & empty-state chỉ đổi màu chữ.
7. **Gộp CSS giữa các nhánh:** khi hai nhánh cùng thêm CSS ở cuối `styles.css`, git có thể cắt xen hai khối làm thiếu `}` (toàn bộ CSS phía sau hỏng: icon phóng to, mất kiểu). Sau khi gộp phải kiểm tra cân bằng ngoặc và ghép nguyên từng khối.
8. **`cur.lastrowid` sau `record_monetization_event`:** hàm ghi sự kiện cũng INSERT, nên `lastrowid` khi đó là id của sự kiện. Luôn lưu id vừa tạo vào biến **trước** khi ghi sự kiện (lỗi này chỉ lộ khi chạy cả bộ test vì id tình cờ trùng khi chạy riêng).
9. **pytest dùng chung một `DATA_DIR`** cho mọi file test (biến môi trường đặt ở file nạp đầu tiên). Test nào cần DB trống (VD nhận sổ cũ trong `test_groups.py`) phải tự xóa dữ liệu (`_wipe_db`); test mới nên tạo nhóm riêng thay vì giả định DB rỗng.
10. **Toast (`#toast`) và thanh hoàn tác (`.undo-bar`):** `width: max-content` + `max-width` (nếu không, `left: 50%` ép toast còn nửa màn hình), `z-index: 100020` (trên popup và thanh tab điện thoại), trên điện thoại đặt `bottom: calc(78px + safe-area)` để không bị thanh tab dưới che (lỗi cũ: toast bị che mất nửa trên điện thoại).
11. **Popup dùng chung:** `renderQrModal(s, addInfo, subtitle)` phục vụ cả 1 khoản chuyển của buổi lẫn tổng công nợ nhiều buổi (`state.qrTarget.debtIds`); nút "Đánh dấu đã chuyển" rẽ nhánh theo `debtIds`.
