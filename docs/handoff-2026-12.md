# Bản giao việc 13/12/2026: báo cáo của phiên code

Theo tài liệu "SmashPay: bản giao việc cho phiên code" (Claude Doc, 13/12/2026). Nhánh làm việc: `feature/handoff-2026-12`. **Chưa deploy**: duyệt tính năng chưa phải là đồng ý deploy.

## Đợt 0: code đang có gì

| Câu hỏi | Trả lời từ code (commit `57af1a7`) |
|---|---|
| Stack, dữ liệu lưu ở đâu | **Không dùng React.** FastAPI (Python) + SQLite (`data/badminton.db`, WAL) + JavaScript thuần (`static/app.js` ~650 KB, `admin.js`, `advisor.js`). Chạy 1 tiến trình uvicorn trên Botkeep. Mã server chia theo miền trong `api/routes_*.py`; logic thuần ở `calculator.py`, `recap.py`, `rating.py`… |
| Ngày tạo nhóm, thời điểm tạo buổi, lúc đánh dấu đã chuyển | Có cả ba: `groups.created_at`, `sessions.created_at` + `sessions.played_at` (ngày đánh người dùng chọn), `settlements.paid_at` (giờ UTC dạng ISO, lấy từ máy bấm). **Không lưu ai bấm** "đã chuyển". `created_at` ghi theo giờ máy chủ (`datetime('now','localtime')`), nên so ngày phải dùng `played_at` hoặc `paid_at`. |
| Máy nào là chủ nhóm, máy nào gắn với thành viên nào | Biết máy chủ nhóm (`access_tokens.role = owner`). **Không biết máy ↔ thành viên**: bước duyệt máy chỉ lưu tên máy (`label`). Ngoại lệ: Sổ quỹ 1 link (`fund_viewers`) gắn máy công khai với 1 tên. → Mốc cá nhân chỉ làm khi người dùng tự chọn "Bạn là ai" trên máy (lưu trên máy), không đoán. |
| Nhìn lại tháng / năm tính gì, có lưu số quả cầu mỗi buổi không | `recap.py` + `GET /api/group/recap`: số buổi, tổng chi và theo mục, từng người (số buổi có mặt, đã ứng, phần chịu), chăm nhất (top 3), ứng tiền nhiều nhất, ngày hay đánh, tháng sôi động; trận: thắng nhiều, tiến bộ Elo, cặp ăn ý, chuỗi thắng, trận kịch tính; vô địch giải mini. Số quả cầu: **chỉ khi nhóm dùng Kho cầu** (`shuttle_usage.count`); nhóm chỉ nhập tiền cầu thì không có số quả. |
| Tin Zalo và ảnh tổng kết tạo ở đâu | Trên máy người dùng (`app.js`: `copyZaloSummary`, canvas `drawSessionSummary`, `drawRecapImage`; chia sẻ qua `presentShareImage` = Web Share kèm tệp, dự phòng tải về). |
| Manifest, service worker, apple-touch-icon | `static/manifest.json` có (icon 192/512 ghi chung `"any maskable"`, chưa có bản maskable riêng). `static/apple-touch-icon.png` 180px có, **nhưng thẻ `<link rel="apple-touch-icon">` đang trỏ `favicon.svg`** (iPhone không nhận SVG). **Chưa có service worker.** |
| Màn VietQR ở đâu, ảnh QR cùng tên miền không | `renderQrModal` trong `app.js` (popup `#modal-qr`). Ảnh lấy từ `img.vietqr.io` (**khác tên miền**), nên "Lưu mã QR" phải vẽ lại QR trên máy hoặc tải qua máy chủ, không fetch thẳng được nếu dịch vụ không cho CORS. |
| Đăng ký buổi tới, danh sách chờ, giá vãng lai, cọc PRO, SePay | Đều đang chạy (AGENTS.md mục 2.14, 2.18, 2.30): link `/?dk=`, danh sách chờ tự lên (`_promote`), "Nhường chỗ" với mốc 6 tiếng (`GIVE_UP_NOTICE_HOURS`, không phạt), cọc giữ chỗ (PRO, VietQR thẳng vào TK người nhận), tự đánh dấu khi tiền về qua SePay (mã `SP` + 8 số). |
| Đồng host, nhắc tự động, trường trình, ảnh đại diện | Đồng host: **chưa** có quyền riêng; ai có mã chủ đều thành máy chủ nhóm. Nhắc tự động: **chưa** (chỉ chép tin Zalo; chưa có Zalo OA / Web Push). Trình: có ở **phiếu đăng ký** (`signups.level`: mọi trình độ / mới / trung bình / khá), chưa có trình theo người. Ảnh đại diện: **chưa** (vòng tròn chữ cái đầu tô màu). |
| Quản trị "cấu hình kiếm tiền" thêm được mục "Thông báo theo dịp" không | Được: cấu hình là một JSON trong `app_settings` (`monetization.py`), trang `/#admin-stats` (`static/admin.js`) đã có nhiều mục. |
| Khóa quản trị đang giữ ở đâu (Đợt 6) | `sessionStorage["smashpay.adminKey"]` giữ **khóa gốc** (JavaScript đọc được), gửi kèm header `X-Admin-Key` mỗi lần gọi API. Máy chủ chặn 10 lần sai / 10 phút / IP (bộ nhớ, `api/deps.py`). **Chưa có phiên đăng nhập.** |

## Tính năng đã có, không làm lại

| Tính năng trong bản giao | Đã có ở đâu | Phần còn thiếu sẽ làm |
|---|---|---|
| 1.1 Chế độ "Cả năm" của Nhìn lại | `#recap-card`, `#modal-recap`, `drawRecapImage` | Banner theo hạn, bộ thẻ dọc, danh hiệu, người trả nhanh nhất, người chơi cùng bạn nhiều nhất |
| 2.1 Link `?ref=` đo nhóm mới | `referrals.py`, `?ref=` lưu 60 ngày, khối "Giới thiệu nhóm mới" ở trang quản trị | Lời mời sau khi trả xong, góc chữ trên ảnh QR, đo "mở link rồi tạo nhóm" |
| 2.2 Tin tóm tắt gửi Zalo | `copyZaloSummary` (có "Tối nay có gì", lượt chuyển, mã SePay) | Mẫu ngắn không nêu tên người chưa trả, nút "Đã chép" 2 giây, dòng chúc theo dịp |
| 2.3 "Mình đã chuyển" | Có ở Sổ quỹ 1 link (`fund_claims`); trong buổi chỉ có "Đánh dấu đã chuyển" (đánh dấu luôn) | Xem đề xuất ở mục 2.3 |
| 4.1 Người chờ tự lên, báo trong Zalo | `_promote`, hộp "Báo trong Zalo", "Nhường chỗ" 6 tiếng | Hạn hủy do host đặt, tin nhắc "vẫn đi / xin hủy", ghi hủy trước / sau hạn |
| 4.2 Cọc giữ chỗ | Cọc PRO (`signups.deposit`) | Sổ độ tin cậy, luật "bùng 2 lần thì phải cọc" |
| 4.8 Manifest, icon | `manifest.json`, `icon-192/512.png`, `apple-touch-icon.png` | Sửa thẻ apple-touch-icon, bản maskable riêng, `/sw.js`, mời cài đúng lúc |
| 5.2 Chia cặp theo Elo, người ngồi chờ được ưu tiên | `pairing.py`, `#modal-pairing` | Hàng chờ lên sân, đếm số trận mỗi người |
| 5.6 Thưởng giới thiệu | `pro.referral_days`: nhóm giới thiệu được ngày PRO khi nhóm mới **trả tiền** PRO | Cả hai bên được 1 tháng, điều kiện vài buổi thật |
| 6.2 "Việc nên làm" | Khối "📝 Việc nên làm" trong tab Cấu hình | Tab riêng có số đỏ, gộp đơn |

## Tiến độ theo đợt

### Đợt 1.1 Thẻ "Nhìn lại 2026": xong (chưa deploy)

- **Banner** đầu tab Buổi chơi `#notice-banner`, từ 00:00 20/12 tới hết 10/1 **theo giờ Việt Nam** do máy chủ tính (`notices.py`, `GET /api/notices`), chỉ cho nhóm có buổi trong năm đó. Máy tự đếm: tối đa 3 lần tải trang, bấm × hoặc bấm nút là tắt hẳn (`localStorage["smashpay.notices"]`). Không hiện khi đang mở VietQR, ở tab Bảng điểm hay toàn màn hình chấm điểm, và không tính lượt xem lúc đó. Nút "Nhìn lại cả năm" mở chế độ Cả năm đã có.
- **Bộ thẻ dọc 1080×1920** (`#modal-recap-story`, nút "Bộ thẻ Nhìn lại 2026" trong popup Nhìn lại): bìa, số buổi (+ ngày hay đánh, tháng sôi động), số quả cầu (chỉ khi nhóm dùng Kho cầu), người đi đều nhất, người trả nhanh nhất, người chơi cùng bạn nhiều nhất (người xem tự chọn "Bạn là ai", máy nhớ, vì app không biết máy nào là ai), danh hiệu hiếm, thẻ kết. Mỗi thẻ có link `?ref=` của nhóm ở góc. Vuốt / ‹ › / chấm; "Lưu thẻ này", "Lưu cả bộ" (Web Share kèm tệp, máy không hỗ trợ thì tải về).
- **Danh hiệu (chỉ khen)** `recap.story_titles`: Chiến thần chuyên cần (> 90% số buổi, nhóm có ≥ 6 buổi), Thần tốc chuyển khoản, Người giữ lửa (ứng tiền nhiều nhất, không ghi số tiền), Cỗ máy chiến thắng, Ngôi sao tiến bộ, Chuỗi thắng rực lửa. Không có thẻ chê.
- **Người trả nhanh nhất** `recap.fastest_payer`: từ `settlements.paid_at` đổi sang ngày Việt Nam, "nhanh" = trả trong ngày đánh hoặc hôm sau; cần ≥ 3 lần chuyển và ≥ 50% nhanh, không tính lượt trừ quỹ nhóm.
- Thử: `test_notices.py` (23:59 19/12 chưa hiện, 00:00 20/12 hiện, hết 10/1 ẩn, giờ máy chủ UTC), `test_recap.py` `StoryTests`, `test_recap_api.py` (banner theo lịch, nhóm không có buổi thì không hiện, bộ thẻ có người trả nhanh + người đi cùng). Trình duyệt (máy chủ thử, DB tạm): banner đếm 3 lần rồi thôi, × tắt hẳn, mở VietQR / sang Bảng điểm thì ẩn, khổ 375px không tràn, console không lỗi.
- **Chưa thử:** lưu ảnh trên iPhone Safari và Android Chrome thật (cần máy thật).

## Từ chối và lý do

(Ghi khi gặp; bản sao ở cuối Claude Doc.)
