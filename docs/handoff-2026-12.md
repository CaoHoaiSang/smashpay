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

### Đợt 2.1–2.3 Trang trả tiền, tin Zalo ngắn, chuyển khoản nhanh: xong (chưa deploy)

- **Trang trả tiền 1 link cho cả buổi** `/?tra=<token>` (`api/routes_pay_link.py`, popup `#modal-pay-public`): ai trong nhóm Zalo cũng mở được, kể cả khách không vào app. Chọn tên mình → chỉ thấy **lượt chuyển của chính mình**: chuyển cho ai, bao nhiêu, mã VietQR, STK. Đầu trang chỉ ghi "👥 5 người · ~90.000đ/người · ✅ 1/5 bạn đã xong", **không có danh sách ai chưa trả**; chưa chọn tên thì không thấy số tài khoản hay số tiền ai. Máy nhớ tên đã chọn (`localStorage["smashpay.payMe"]`), có nút "Không phải bạn?".
- **3 nút chép**: "Chép STK", "Chép số tiền" (chỉ chữ số, VD `90000`), "Chép nội dung" (ngắn: `CL 1312 Minh` = ngày + tháng của buổi + tên; khi người nhận đã kết nối SePay thì có mã `SP…` đứng đầu). Bấm xong nút hiện "✓ Đã chép" 2 giây. Nội dung trong popup QR của app cũng đổi sang dạng ngắn này (trước là "Cau long 13/12 A chuyen B", dài, có ngân hàng cắt mất).
- **Lưu mã QR**: app tải ảnh VietQR, vẽ lại thành PNG có dòng tiêu đề (chuyển cho ai · bao nhiêu · nội dung) và góc "Chia tiền bằng SmashPay · <tên miền>". Có `navigator.share` kèm tệp thì mở bảng chia sẻ (lưu vào Ảnh), không thì tải về. Ảnh được vẽ sẵn trước khi bấm vì iPhone chỉ mở bảng chia sẻ khi bấm trực tiếp.
- **"Mình đã chuyển"** (câu hỏi mở trong tài liệu — chọn **chờ xác nhận**): trên trang công khai, bấm là gửi 1 lần báo (`settlement_claims`), **không tự đánh dấu đã trả** — người ngoài app không được tự xóa nợ. Trong app, dòng chuyển khoản hiện "📩 Minh báo đã chuyển 19:46 · Đã nhận / Chưa thấy"; "Đã nhận" đánh dấu đã trả **đúng giờ báo**. Máy đã báo tự hủy được (so mã băm của device key, không lưu key thô); tối đa 2 lần báo đang chờ / lượt; 30 lần / giờ / IP. Nút "Đánh dấu đã chuyển" trong app vẫn đánh dấu thẳng như cũ, SePay vẫn tự đánh dấu như cũ.
- **Lời mời sau khi trả xong (2.1)**: khung "Nhóm bạn cũng chơi cầu? Tạo buổi chơi và chia tiền miễn phí" + nút **"Tạo nhóm của bạn"** chỉ hiện **sau** khi đã báo chuyển hoặc đã trả xong, không hiện lúc đang chuyển. Nút mở thẳng ô tạo nhóm, nhớ `?ref=` của nhóm + nguồn `pay`.
- **Đo nguồn `?ref=`**: link có `&src=` (pay / qr / recap / fund / zalo) → sự kiện `ref_open`; nhóm mới tạo lưu `groups.ref_source`. `/#admin-stats` → "Giới thiệu nhóm mới" có bảng "Link mở từ đâu → thành nhóm mới" (lượt mở · số nhóm). Ảnh QR không có link bấm được nên chỉ ghi tên miền.
- **Tin "Gửi vào nhóm Zalo" (2.2)**: nút chính mới ở thẻ chuyển khoản, chép tin ngắn đúng mẫu: `🏸 <tên buổi> · 13/12` / `👥 5 người · 💸 90.000đ/người` / `✅ 1/5 bạn đã trả, còn 4 bạn nhé!` / `👉 <link trang trả tiền>`. Không có tên người chưa trả. Link trả tiền được lấy sẵn khi mở buổi (iPhone chặn chép sau khi chờ mạng). Ô "Kèm lời chúc" (chủ nhóm bỏ tick được) chờ dữ liệu ngày lễ ở 2.4. Tin dài cũ đổi tên "Tin chi tiết" (nút phụ) và cuối tin trỏ tới trang trả tiền.
- **Nút "Mở app ngân hàng" (2.3, đang TẮT)**: công tắc `features.bank_deeplink` trong trang quản trị, mục mới **"🧪 Tính năng đã làm, đang tắt chờ bạn kiểm tra"** (cùng 3 công tắc khác của tài liệu: rút thăm quà giá trị, đổi điểm lấy ống cầu thật, Tìm kèo cho người lạ — đều mặc định tắt). Bật thì có ô chọn app ngân hàng (máy nhớ) + nút mở link `https://dl.vietqr.io/pay?app=…&ba=<STK>@<ngân hàng>&am=<số tiền>&tn=<nội dung>`. **Định dạng này lấy theo thư viện VietQR.Deeplink bên thứ ba, chưa có tài liệu NAPAS**; chỉ vài app tự điền số tiền — thử với app thật rồi mới bật. Mẫu link sửa được (chỉ nhận `https://`).
- Thử: `test_pay_link.py` (trang chỉ có số đếm + phần của mình, chưa chọn tên không lộ STK, báo chuyển không tự trả, máy khác không hủy được báo của mình, tối đa 2 lần chờ, nhóm khác không xác nhận được, xác nhận ghi đúng giờ báo, nguồn `ref`), `test_monetization.py` (4 công tắc mặc định tắt, bật được từ quản trị, chặn mẫu link không phải https). Trình duyệt khổ 375px (máy chủ thử, DB tạm, STK giả): chọn tên → QR + nội dung `CL 1312 Minh`; 3 nút chép đúng giá trị, "Đã chép" 2 giây; ảnh QR 900×1221 có góc SmashPay; báo chuyển → lời mời hiện → nút mời mở ô tạo nhóm, nhớ nguồn `pay`; trong app "Đã nhận" đánh dấu đúng giờ báo; tin Zalo ngắn đúng mẫu; không tràn ngang.
- **Chưa thử:** chia sẻ / lưu ảnh và chép trên iPhone Safari, Android Chrome thật; nút mở app ngân hàng với app thật.

### Đợt 2.4 Ngày lễ và thông báo theo dịp: xong (chưa deploy)

- **`holidays.json`** ở gốc mã nguồn: mỗi dịp **một dòng** (ngày dương `solar [tháng, ngày]`, ngày âm `lunar [tháng, ngày]`, hoặc khoảng ngày `from`/`to`; số ngày hiện trước / sau; ai thấy; banner / modal; số lần tối đa; tiêu đề, nội dung, nút; dòng chúc Zalo; `enabled`). `{group}` = tên nhóm, `{year}` = năm của dịp. Thêm dịp mới = thêm một dòng, không sửa giao diện.
- **Âm lịch** `lunar.py`: thuật toán Hồ Ngọc Đức, múi giờ 7, không thư viện. Ngày tính ra khớp bảng của tài liệu: 2027 Tết 6/2, Rằm tháng Giêng 20/2, Giỗ Tổ 16/4, Trung thu 15/9; 2028: 26/1, 9/2, 4/4, 3/10. Tết 2007 ra 17/2 (múi giờ 8 ra 18/2, đúng như cảnh báo về lịch Trung Quốc). Có cả đổi dương → âm và tháng nhuận.
- **Chọn thông báo** (máy chủ `GET /api/notices`, theo ngày Việt Nam): trả các thông báo đủ điều kiện hôm nay, xếp theo ưu tiên: việc hệ thống 10 · quay lại 20 · mốc / khoảnh khắc 30 · tin luật 35 · lời chúc 40 · khuyến mãi 50 · cà phê 60. Máy điện thoại (`pickNotice`) chọn **tối đa 1 thông báo chủ động mỗi lần mở app**: thông báo đầu tiên giữ chỗ cả lần mở đó, bấm × xong thì không hiện cái khác.
- **Chống làm phiền:** banner tối đa 3 lần (lời chúc: 1 lần) hoặc tới khi bấm ×; modal tối đa 1 lần / 7 ngày / máy; không hiện khi đang mở mã VietQR, trang trả tiền / sổ quỹ công khai, popup cà phê, tab Bảng điểm hay chấm điểm toàn màn hình, và ngoài tab Buổi chơi; **10 phút đầu của máy mới vào nhóm** không hiện gì (máy chủ so giờ tạo phiên của máy). Lời mời cà phê sau khi trả đủ không hiện trong cùng lần mở với một lời chúc / mốc.
- **Công tắc "Lời chúc & kỷ niệm"** (chủ nhóm, tab Thành viên dưới thẻ nhóm, `PUT /api/group/notices`, cột `groups.notices_off`): tắt cho cả nhóm cả banner lẫn dòng chúc trong tin Zalo. Việc hệ thống (tiền nợ) không bị tắt.
- **Lời chúc đợt này:** Noel 22–25/12, Tết Dương lịch 30/12–2/1 (kèm dòng chúc trong tin "Gửi vào nhóm Zalo" và tin chi tiết; ô "Kèm lời chúc" bỏ tick được trước khi chép). Câu chúc lấy từ bản "thông báo và lời chúc theo dịp".
- **Banner luật 3×15** (28/12/2026–10/1/2027, nút "Xem luật mới" mở tab Luật của Tư vấn): đã kiểm tra với BWF — thông qua tại Đại hội thường niên 25/4/2026, áp dụng từ 4/1/2027 (https://bwfbadminton.com/news-single/2026/04/25/bwf-members-approve-3x15-scoring-system), nên đã bật.
- **Đo lường:** sự kiện `notice_show`, `notice_cta`, `notice_close` (đuôi `:fast` khi bấm × trong 2 giây đầu), `notice_switch` (on / off). **Nhóm đối chứng ~10%** (`notices.HOLDOUT_PERCENT`, chọn cố định theo id nhóm) không thấy lời chúc / mốc nào để so, như mục Đo lường của tài liệu.
- Thử: `test_notices.py` (bảng ngày âm 2027 / 2028, Tết 2007 múi 7 vs 8, tháng nhuận 2025, Noel 22–25/12, Tết Dương 30/12–2/1, banner luật 28/12–10/1, thêm 1 dòng = thêm 1 dịp, dòng tắt / ngày sai bị bỏ qua, thứ tự ưu tiên, nhóm đối chứng ~10% và cố định), `test_notices_api.py` (máy mới vào nhóm im lặng 10 phút, dòng chúc Zalo, công tắc chủ nhóm tắt cả nhóm, thành viên không đổi được, nhóm đối chứng không thấy gì). Trình duyệt (giả lập câu trả lời ngày 30/12): mỗi lần mở chỉ 1 banner, × xong không hiện cái khác, lần mở sau hiện cái kế tiếp; nút "Xem luật mới" mở đúng tab Luật; modal không mở lại sau khi đóng, modal thứ hai trong 7 ngày bị chặn; tin Zalo có / không dòng chúc theo ô tick; công tắc chủ nhóm đổi được.
- **Chưa làm ở đợt này (để đúng thứ tự):** các dịp Tết 2027 và còn lại của năm (Đợt 4.6), mốc / quay lại / chuỗi tuần (Đợt 4.7), lời chúc trên trang đăng ký công khai. Hệ thống trên đã sẵn chỗ cho chúng (thêm dòng vào `holidays.json`, kiểu `comeback` / `moment`).

### Đợt 3.1 Thanh 5 tab mới: xong (chưa deploy)

Làm theo bản thiết kế "SmashPay điều hướng mới" (chốt 13/12/2026), đúng 7 bước theo thứ tự trong tài liệu.

- **5 tab** Buổi chơi · Trên sân · Khám phá · Thành tích · Nhóm, cùng một bộ cho người chơi và chủ nhóm (chủ nhóm chỉ thấy thêm nút trong màn hình). Không có tab "Thêm". Trên máy tính, 5 tab nằm trên đầu trang như trước.
- **Buổi chơi gộp Lịch sử.** Trang chủ của tab: thẻ **"Việc của bạn"** trên cùng, lời chúc / thông báo theo dịp, Đăng ký buổi tới, Công nợ chưa trả, Lịch sử. Bấm một buổi thì mở màn hình buổi, có nút "‹ Buổi chơi" để quay lại; bấm lại tab Buổi chơi cũng về trang chủ. **Link Zalo `/?session=…` vẫn mở thẳng màn hình buổi.** "Tạo buổi" là nút nổi ở góc tab Buổi chơi (hiện cho mọi máy trong nhóm, vì hiện nay máy nào cũng tạo được buổi — ẩn với người chơi sẽ làm mất một việc đang làm được).
- **Thẻ "Việc của bạn":** chủ nhóm thấy "Buổi … : 3 bạn chưa trả · 270.000đ" + **Nhắc qua Zalo** (chép tin ngắn khi buổi và link trả tiền đã tải sẵn; chưa có thì mở buổi và chỉ nút, để iPhone không chặn chép) + Xem buổi. Người chơi chọn **"Bạn là ai trong nhóm?"** một lần (lưu trên máy, `localStorage["smashpay.me"]`, theo nhóm) rồi thấy "Bạn còn nợ 90.000đ · Lan 90.000đ" + **Trả ngay** (mở mã QR đúng tổng, nhiều người nhận thì hỏi trả ai trước), hoặc "bạn không nợ ai 🎉" + số đang chờ nhận. Chủ nhóm cũng chọn tên được nếu họ đánh. Chỉ máy đó thấy, không gửi đi đâu.
- **Chấm đỏ** trên tab Buổi chơi chỉ khi: bạn còn nợ, buổi gần nhất còn người chưa trả (chủ nhóm), hoặc lịch đăng ký còn 1–2 chỗ. Lời chúc / Nhìn lại không có chấm.
- **Đầu trang** chỉ còn tên nhóm (bấm để đổi nhóm), chuông và nút mời. Mời cà phê, PRO, đổi nhóm, rời nhóm, mã mời, thiết bị, sao lưu chuyển vào tab Nhóm. Chuông mở danh sách: máy xin vào nhóm, bạn báo đã chuyển tiền chờ xác nhận, thông báo theo dịp; số trên chuông màu xanh (không phải chấm đỏ).
- **Thanh hành động ở đáy màn hình buổi:** chủ nhóm "Thu tiền (3)" (Gửi vào nhóm Zalo · Tin chi tiết · Xem ai chưa trả) và "Thêm…" (Thêm khoản chi · Ảnh tổng kết · Sửa buổi · Tạo buổi giống buổi này); người chơi "Trả 90.000đ" (mở QR của chính mình; chưa chọn tên thì cuộn tới bảng chuyển khoản) và "Chia cặp". Dùng chung một bảng chọn trượt từ dưới lên (`openActionSheet`).
- **Trên sân:** mục con Trận đấu (Bảng điểm, Chia cặp, Nhập trận, hướng dẫn hô điểm) và Giải đấu (Giải mini, giải mở của nhóm + "Tổ chức giải mở có lệ phí", lối sang Khám phá → giải đã đăng ký). Hàng chờ lên sân để Đợt 5.2.
- **Thành tích:** Nhìn lại tháng / năm và Xếp hạng (Tiến bộ 30 ngày / Elo, bấm tên để xem hồ sơ + Góc tập luyện). Tích cầu, chuỗi tuần, huy hiệu chưa làm nên **chưa hiện** (không để nút chết).
- **Khám phá** (mục con ở trên, bấm hoặc vuốt ngang): **Giải đấu** (giải máy này đã đăng ký qua link — đọc từ danh sách đăng ký đã lưu trên máy; giải nhóm tổ chức; chủ nhóm có nút tạo giải), **Bản tin**, **Ưu đãi** (khu "Góc cầu lông & Ưu đãi" cũ chuyển hẳn vào đây, có dòng "Thẻ có nhãn Tài trợ hoặc Liên kết tiếp thị là của đối tác"; nhóm PRO không thấy mục này, giữ đúng quyền lợi "ẩn quảng cáo"). **Tìm kèo** chưa hiện: thuộc Đợt 5.5 và nằm sau công tắc chờ chủ dự án kiểm tra; khi chưa có Tìm kèo, tab mở vào Bản tin.
- **Nguồn Bản tin (câu hỏi mở của tài liệu — đã chốt):** `news.json` ở gốc mã nguồn, mỗi tin một dòng có ngày (giờ Việt Nam), loại `feature` (tính năng mới) / `tip` (mẹo từ Tư vấn) / `rules`; nút chỉ được mở chỗ trong app (Tư vấn, Nhìn lại, một tab), **không có link ngoài và không có quảng cáo**. Đọc qua `GET /api/news` (không cần nhóm). Thêm thẻ "Nhìn lại tháng / năm" của chính nhóm mình. Phần "thẻ Nhìn lại mà nhóm khác chọn chia sẻ" để sau — xem bảng Từ chối.
- **Tab Nhóm:** thẻ tên nhóm (số thành viên, vai trò, ⭐ PRO, Mời bạn, Đổi nhóm), danh sách thành viên, "Quỹ và kho cầu", "Mã mời, thiết bị và công cụ chủ nhóm" (mã mời, duyệt máy, mã chủ, sao lưu, công tắc Lời chúc, thẻ PRO, kết nối SePay), "Khác" (Tư vấn chọn vợt và luật, Mời tác giả ly cà phê) và chân trang cũ (Quảng cáo sân/shop, Giới thiệu cho nhóm khác, kênh mạng xã hội, bảng chọn vợt, luật 3×15).
- **Mã nguồn:** giữ nguyên id các khung cũ (`tab-scoreboard` = Trên sân, `tab-members` = Nhóm) để không phải sửa hàng trăm chỗ; `switchTab("history")` tự chuyển về Buổi chơi và cuộn tới Lịch sử. Khung mới `tab-discover`, `tab-stats`, `session-home` / `session-detail`. Sự kiện mới `discover_open` (`news:<id>`).
- Thử: `test_discover.py` (news.json hợp lệ, id không trùng; tin có ngày tương lai chờ tới ngày; dòng sai và link ngoài bị bỏ; endpoint theo ngày Việt Nam, không cần nhóm). Toàn bộ pytest 271 bài + các bộ unittest qua. Trình duyệt (dữ liệu thử, 360px và 375px): không tràn ngang ở cả 9 màn hình (trang chủ, một buổi, Trận đấu, Giải đấu, 3 mục Khám phá, Thành tích, Nhóm); mọi nút mới cao ≥ 44px; `/?session=24` mở thẳng buổi; Thu tiền → "Gửi vào nhóm Zalo" chép đúng tin ngắn; người chơi chọn tên → thẻ "bạn còn nợ 90.000đ" + chấm đỏ, thanh dưới "Trả 90.000đ" mở đúng QR; không có nhóm: Trên sân / Khám phá / Thành tích / Nhóm mở được, Buổi chơi mở màn hình vào nhóm; máy tính: 5 tab trên đầu trang.
- **Chưa thử:** máy thật (vuốt ngang Khám phá, nút nổi và thanh dưới trên iPhone có tai thỏ), thử 5 việc với 5 người như bản thiết kế gợi ý.

### Đợt 3.2–3.4 Tuyển vãng lai, giá nam / nữ, giá hòa vốn và dư / bù của host: xong (chưa deploy)

Ba mục dùng chung một bộ dữ liệu (giá nam / nữ, trình, số sân, tiền gồm gì, loại cầu) nên làm và commit cùng nhau.

- **3.3 Giá nam và nữ, trình cần tuyển.** Lịch đăng ký và buổi chơi có hai ô giá **Nam / Nữ** (trống ô nữ = như nam) thay cho một ô "giá vãng lai". Lịch có thêm ô **Số sân** và khung gập "Thông tin tuyển vãng lai": trình **từ … đến …** theo thang Y · TBY · TB · TB+ · TBK · K, "Giá gồm", "Loại cầu" (có gợi ý). Thành viên có thêm **Giới tính** (Không ghi / Nam / Nữ). Người ghi tên qua link tự chọn Nam / Nữ và trình (máy nhớ cho lần sau); khi lịch có giá nữ thì bắt buộc chọn Nam / Nữ. Trưởng nhóm thấy nhãn "Nữ · TB+" cạnh từng tên, tên **lệch trình** tô cam, và dòng "1 người ghi trình ngoài khoảng TB → TBK — xem trước khi chốt danh sách". Trang công khai **không** hiện trình / giới tính của từng người. "Tạo buổi chơi từ danh sách" mang theo cả hai giá, điền giới tính cho thành viên mới (thành viên cũ chỉ điền khi chưa có).
- **Chia tiền đúng giá từng người.** Buổi cũ giữ nguyên cách tính (giá khách bị chặn ở tổng tiền sân + cầu, buổi toàn khách chia đều) — cột `sessions.guest_exact = 0` cho mọi buổi có sẵn, nên **số tiền và trạng thái đã trả của buổi cũ không đổi**. Buổi tạo từ bây giờ (`guest_exact = 1`): khách trả **đúng** giá của mình, không bị chặn; phần còn lại (có thể âm khi khách trả cao) chia cho thành viên cố định theo tỷ lệ; buổi toàn khách thì phần đó về người trả tiền sân / cầu — đúng mô hình host đặt sân rồi thu tiền vãng lai. Khách chưa ghi giới tính tính giá nam (form buổi nhắc "N khách chưa ghi giới tính").
- **3.2 Ảnh tuyển vãng lai một chạm.** Trong popup lịch đăng ký có nút **"Tạo bài tuyển"** → ảnh 1080×1350 (phong cách pastel, icon có sẵn: lịch, sân, trình, giá, gồm, cầu, nhãn "Còn N chỗ") + đoạn chữ có link ghi tên. Khi còn 1–2 chỗ nút đổi thành **"Báo còn 2 chỗ"** (ảnh và chữ đổi tông hồng "CÒN 2 CHỖ!"). Số chỗ còn **luôn đếm từ danh sách đăng ký** lúc bấm. Popup ảnh có "Chia sẻ ảnh" (máy hỗ trợ), "Tải ảnh" và nút mới **"Sao chép chữ"** + lời dặn "Zalo trên iPhone hay bỏ chữ khi gửi kèm ảnh: gửi ảnh trước rồi dán chữ" — chữ dựng sẵn trên máy nên iPhone chép được. Link có mã nguồn `&src=tuyen` / `&src=conslot`; mở link ghi sự kiện `signup_view` `src_tuyen` / `src_conslot` để đo bài nào kéo người.
- **3.4 Giá hòa vốn và dư / bù của host (chỉ máy chủ nhóm).** Nút "Tính giá hòa vốn" ở form tạo lịch và trên thẻ host: số sân × số giờ × giá 1 giờ, số ống cầu × giá ống (lấy sẵn giá ống từ kho cầu nếu có), số người, chip dự phòng 0 / 5k / 10k / 15k, chip "nữ bớt" → chi phí, hòa vốn mỗi người, giá gợi ý làm tròn lên 5k, "đủ 12 người dư ~90k", "hòa vốn khi có từ 11 người", "chỉ 10 người bù 50k"; "Dùng giá này" điền vào hai ô giá. Thẻ **"Dư / bù của bạn"** ở tab Nhóm (owner-only): chọn tên mình một lần (dùng chung lựa chọn "Bạn là ai" của thẻ Việc của bạn), chọn tháng, thấy tổng dư / bù (tính cả tiền còn chờ thu), đã chi, đã thu, "bạn đang ứng X", từng buổi (bấm để mở). API `GET /api/host/pnl` chỉ trả cho máy chủ nhóm (403 với máy thành viên).
- **Tiêu chí:** buổi cũ chỉ có giá vãng lai vẫn tính như trước (test `test_old_sessions_keep_the_capped_split`, và test calculator cũ không đổi) ✓; chia tiền đúng giá từng người (nam 70k, nữ 60k, phần còn lại cho thành viên cố định / host) ✓; số chỗ còn lấy từ danh sách ✓; lưu ảnh + sao chép chữ ✓ (trình duyệt thử; chưa thử trên iPhone / Android thật); link có mã nguồn đo được ✓ (`src_conslot` đã ghi vào bảng sự kiện); số dư / bù khớp "tổng tiền đã đánh dấu thu − tổng chi phí" khi host trả hết chi phí (test `..._the_host_keeps_the_rest`: thu 220k − chi 300k = −80k, chờ 120k → dư 40k) ✓; chỉ host thấy ✓ (403 + owner-only).
- **Thử:** `test_recruit.py` (8 bài), `test_calculator.py` thêm 7 bài giá nam / nữ và chế độ đúng giá; pytest 286 bài + các bộ unittest qua. Trình duyệt 360–375px: form tạo lịch, máy tính hòa vốn (750k / 12 người → hòa vốn 62.500đ, gợi ý nam 70k · nữ 60k), tạo lịch, 6 người ghi tên (1 lệch trình), "Báo còn 2 chỗ" → ảnh + chữ, trang công khai qua link `src=conslot` có chip Nam/Nữ + trình, ghi tên → lưu `gender`/`level`, tạo buổi → nợ đúng giá từng người, thẻ dư / bù. Không tràn ngang, nút mới ≥ 44px.
- **Để chủ dự án xem lại:** (1) bản chi tiết dư / bù theo tháng đang **miễn phí** — tài liệu nói "có thể là quyền lợi PRO"; nếu muốn khóa, thêm công tắc kiểu `pro.fund_pro_only`. (2) Người ghi tên trùng tên một thành viên cố định thì vẫn là thành viên cố định (không trả giá khách) như trước. (3) Sự kiện mới `host_tool` (`breakeven_signup` / `breakeven_card`).

### Đợt 4.1–4.2 Hạn báo bận, "Mình vẫn đi", sổ tin cậy: xong (chưa deploy)

- **4.1 Hạn báo bận do host đặt.** Mỗi lịch có ô "Báo bận trước" 2 / 6 / 12 / 24 / 48 tiếng (mặc định 6, cột `signups.cancel_hours`, lịch tuần sau chép lại). Bấm "Nhường chỗ" trước hạn ghi là **báo sớm**, sau hạn là **hủy muộn** (bảng `reliability_marks`, theo tên không dấu, không lưu mã máy). Người chờ vẫn tự lên theo **thứ tự ghi tên** (chỗ tính từ thứ tự, nên 2 người bấm cùng lúc không lấy trùng 1 chỗ). Nút **"Nhắc xác nhận"** chép tin Zalo có link `&xn=1`: máy đã ghi tên mở ra thấy khung "Mình vẫn đi ✅" / "Mình xin hủy" (cột `signup_entries.confirmed_at`); cả nhóm chỉ thấy **số người đã xác nhận** ("✅ Đã xác nhận 5/8"), không có danh sách ai chưa.
- **4.2 Sổ tin cậy (chỉ máy chủ nhóm).** Trong popup quản lý lịch, cạnh từng tên: "đúng hẹn 7/8 · hủy muộn 1 · vắng 1" (90 ngày gần nhất); sau giờ chơi có nút **"Vắng?"** đánh dấu người không tới; mục **"Sổ tin cậy"** liệt kê từng lần ghi, có **"Bỏ ghi"** kèm lý do (ốm, nhầm…). Trang công khai và máy thành viên **không bao giờ** nhận dữ liệu này (test). Luật tùy chọn **"Chỉ thu cọc với người hủy muộn / vắng từ 2 lần"** (`signups.deposit_strikes`): người khác không cần cọc, danh sách công khai không còn ai "đã cọc / chưa cọc".
- **Tiêu chí:** hủy trước / sau hạn ghi khác nhau ✓; người chờ lên đúng thứ tự ✓; người ngoài không thấy sổ ✓; không có chữ "phạt", không công khai tên ai bùng ✓.
- **Thử:** `test_reliability.py` (6 bài); pytest 292 bài. Trình duyệt 375px: link `xn=1` → xác nhận → "Đã xác nhận 1/3"; popup chủ nhóm có hạn báo bận, sổ tin cậy, nút Vắng. Chưa thử máy thật.

### Đợt 4.3 Phí hủy muộn tự cộng vào công nợ: từ chối

Lý do và cách thay thế ở bảng "Từ chối và lý do" bên dưới.

### Đợt 4.4 Buổi Khai xuân: xong (chưa deploy)

- **Buổi nào là Buổi Khai xuân:** buổi **đầu tiên** của nhóm có ngày chơi từ mùng 1 tới Rằm tháng Giêng (2027: 6/2 – 20/2). Tạo buổi trong khoảng đó thì ô tên tự gợi ý "Buổi Khai xuân 2027". Chủ đề mỗi năm nằm trong `khai_xuan.json` (tên, huy hiệu, 10 lời chúc, 12 danh hiệu, câu quay may mắn, số tháng PRO tặng); năm không ghi ngày thì tự tính theo âm lịch Việt Nam (`lunar.py`) — **năm sau đổi chủ đề chỉ cần sửa file, không sửa code** (đã có sẵn dòng 2028, Mậu Thân, 26/1 – 9/2).
- **Lì xì:** mỗi người có mặt một bao — chạm để mở ra **danh hiệu** + **lời chúc**; không có tiền, không quay số, mở lại vẫn ra đúng bao cũ (chọn theo mã băm buổi + người). "Ảnh khung Tết" (1080×1350, khung vàng, hoa mai, tên, danh hiệu, lời chúc, huy hiệu, link `?ref=`) + "Copy lời chúc". App chưa có ảnh đại diện nên khung Tết bao **thẻ tên**.
- **Huy hiệu "Khai xuân 2027":** icon hoa mai cạnh tên người có mặt trong bảng xếp hạng, giữ tới Tết năm sau; thẻ ở tab Thành tích liệt kê người có huy hiệu.
- **PRO miễn phí 1 tháng:** cả nhóm được tặng **một lần** khi Buổi Khai xuân có từ 2 người và có khoản chi, trong mùa Khai xuân (bảng `group_gifts`, không tặng 2 lần). Đúng 1 tháng lịch: tặng ngày 8/2 thì PRO tới hết 7/3; nhóm đang PRO thì cộng nối 28 ngày vào cuối hạn.
- **Quay may mắn (chỉ chủ nhóm bật):** chọn ngẫu nhiên 1 người trong buổi "được cả nhóm bao nước". Chọn ở máy chủ (`secrets.choice`), lưu người + giờ + **số lần quay** (cả nhóm thấy "Đã quay 2 lần" — không quay lén tới khi ra người mình muốn). **Không đổi số tiền của ai** (test so sánh tổng kết + lượt chuyển trước / sau). Kết quả có "Copy gửi Zalo" và "Ảnh gửi nhóm" (cùng khung Tết).
- **Mã giảm giá đối tác qua Quay may mắn:** có chỗ điền (`lucky_prize` trong `khai_xuan.json`) nhưng **chỉ hiện khi chủ web bật công tắc "Rút thăm quà có giá trị"** (`features.prize_draw`, mặc định tắt) và điền đủ tên + mã; có nhãn "Tài trợ".
- **Tiêu chí:** quà PRO hết đúng 1 tháng ✓ (`test_gift_is_exactly_one_month`); quay không đổi tiền ✓; năm sau đổi chủ đề bằng cấu hình ✓ (2028 tự tính ngày âm lịch).
- **Sự kiện:** `khai_xuan` (`pro_gift`, `lucky` từ máy chủ; `lixi_open`, `lucky_ui`, `lucky_again`, `lucky_copy` từ trình duyệt), `share_image` target `khai_xuan`.

### Đợt 4.5 Tích cầu cho cả nhóm: xong, đổi ống cầu thật đang tắt (chưa deploy)

- **Cách tích:** buổi có **từ 4 người** và **cả nhóm đã trả đủ** (trạng thái `settled`) = +1 quả cho nhóm; **tối đa 2 buổi mỗi tuần** (thứ 2 – CN); Buổi Khai xuân ×2; nhóm nào cũng được **2 quả quà SmashPay** lúc đầu; mỗi nhóm vào qua link giới thiệu của mình và chơi buổi đầu đủ điều kiện +2 quả (tối đa 5 nhóm). Điểm **không lưu** mà tính lại từ buổi chơi mỗi lần xem (giống Elo), nên bỏ đánh dấu "đã trả" là tự mất quả.
- **Chỉ tính từ 1/1/2027** (đổi bằng biến môi trường `SMASHPAY_POINTS_FROM`): nếu tính cả lịch sử, nhóm dùng lâu sẽ mở thẻ ra là có sẵn vài chục quả và đòi được ống cầu thật ngay.
- **Ai góp bao nhiêu:** mỗi quả của một buổi chia đều cho người có mặt (tính tới phần nghìn để tổng luôn khớp): "Lan góp 4 quả", nhãn **"Góp nhiều nhất"** cho người dẫn đầu (không gắn khi bằng nhau), dòng "Bạn đã góp X quả". Tổng phần từng người + quà SmashPay = tổng nhóm (test).
- **Thẻ ở tab Thành tích:** số quả, thanh tiến độ tới ống tiếp theo ("Còn 2 quả nữa là đổi được ống 6"), tuần này đã tính mấy buổi.
- **Đổi ống:** 6 quả → ống 6, 11 quả → ống 12. Chủ nhóm điền người nhận, SĐT, địa chỉ → yêu cầu chờ giao (1 yêu cầu chờ / nhóm); máy thành viên không thấy SĐT / địa chỉ. Chủ web: `/#admin-stats` → tab ⭐ Nhóm PRO → mục "Đổi ống cầu từ điểm tích" → **"Đã giao"** (xóa tên / SĐT / địa chỉ, thêm 1 ống giá 0đ "Quà SmashPay · tích cầu" vào **Kho cầu** của nhóm) hoặc **"Hủy · trả điểm"**. Buổi dùng cầu từ ống quà có dòng chi phí 0đ riêng (sửa kèm: trước đây ống không có người trả làm báo lỗi).
- **Đang tắt:** gửi yêu cầu đổi thật cần công tắc **"Đổi điểm lấy ống cầu thật"** (`features.shuttle_redeem_orders`, mặc định tắt) — tắt thì thẻ ghi "Đổi ống cầu sắp mở — quả đã tích vẫn giữ nguyên", API trả 403. "Thỉnh thoảng được 2 quả" (ngẫu nhiên) là rút thăm có thưởng nên chỉ chạy khi bật công tắc `prize_draw`; mặc định cố định 1 quả.
- **Tiêu chí:** buổi chưa trả / dưới 4 người không có quả ✓; giới hạn tuần chặn buổi tạo giả ✓ (buổi không có khoản chi thì không bao giờ "trả đủ") ✓; tổng từng người = tổng nhóm ✓.
- **Thử:** `test_season.py` (9 bài, chạy được bằng unittest), `test_season_api.py` (4 bài); pytest 305 bài. Trình duyệt 375px (máy thử giả ngày 8/2/2027): tạo Buổi Khai xuân → tên tự gợi ý, PRO được tặng tới 7/3/2027; mở lì xì, ảnh khung Tết; Quay may mắn → lượt chuyển khoản không đổi; huy hiệu cạnh tên trong bảng xếp hạng; thẻ Tích cầu (Khai xuân ×2 = 0,4 quả × 5 người); đổi ống 6 → chờ giao → trang quản trị "Đã giao" → ống vào Kho cầu, thông tin liên hệ đã xóa.
- **Để chủ dự án xem lại:** (1) ai giao ống cầu và chi phí — công tắc đang tắt tới khi có shop đồng ý giao; (2) mốc bắt đầu tính quả 1/1/2027; (3) số quả quà nhóm mới / giới thiệu (2 quả). (4) Nhóm đã nhận PRO Khai xuân thì không còn "dùng thử 14 ngày" (dùng thử chỉ cho nhóm chưa từng có hạn PRO) — muốn cho cả hai thì sửa điều kiện dùng thử.
- **Deploy:** `app.js` đã lớn hơn — khi tải qua mục Files nên chia `python tools/split_app.py <thư mục> --parts 4`.

### Đợt 4.6 Lời chúc Tết và các dịp năm 2027: xong (chưa deploy)

- Thêm 14 dòng vào `holidays.json` (vẫn mỗi dịp một dòng): **Tất niên** (30/1 – 5/2, thẻ gợi ý trong form Tạo buổi + nút "Đặt tên “Tất niên 2027”"), **Nhóm nghỉ Tết mấy tuần?** (1/2 – 5/2, chỉ chủ nhóm **có lịch đăng ký lặp hằng tuần**, nút "Xem lịch đăng ký"), **Tết** (mùng 1 – mùng 9 = 6/2 – 14/2, có dòng chúc trong tin Zalo; tên năm âm lịch tự điền `{can_chi}` = Đinh Mùi / Mậu Thân…), **Valentine** 14/2 (nút "Xem cặp đôi" mở Nhìn lại; năm 2027 rơi vào mùng 9 Tết nên **chỉ hiện Tết** — khóa `skip_if_active`), **8/3**, **Giỗ Tổ** (gợi ý chủ nhóm 13 – 15/4/2027 "được nghỉ 3 ngày, rủ nhóm làm thêm một buổi?"), **30/4 – 1/5** (gợi ý chủ nhóm 27 – 29/4, chúc cả nhóm 30/4 – 1/5), **Quốc khánh** (gợi ý 30/8 – 1/9, chúc 2/9), **Trung thu** (âm lịch 15/8, chúc 13 – 15/9/2027 + thẻ trong form Tạo buổi "thêm khoản Bánh"), **20/10**, **20/11**. Noel, Năm mới, Nhìn lại năm, Luật 3×15 đã có từ Đợt 2.4.
- Gợi ý chủ nhóm có ngày nghỉ riêng của năm 2027 (thứ trong tuần khác mỗi năm) ghi bằng `from` / `to`; năm sau thêm dòng mới. Dịp âm lịch tự tính mỗi năm.
- **Buổi Khai xuân** dùng cùng thẻ trong form Tạo buổi ("Buổi Khai xuân của … 🌸", tên tự điền) — lấy từ Đợt 4.4.
- Thẻ trong form Tạo buổi **không chiếm suất "1 thông báo mỗi lần mở app"**, không hiện khi sửa buổi; API trả riêng `session_hints`. Đo: `notice_show` / `notice_cta` với id `hint:<dịp>`.
- **Thử:** `test_notices.py` thêm 4 bài (mùa Tết 2027, nghỉ Tết chỉ cho chủ nhóm có lịch lặp, Valentine trùng Tết, các dịp còn lại 2027), `test_notices_api.py` thêm 1 bài. Trình duyệt (máy thử giả ngày 2/2/2027): form Tạo buổi hiện thẻ Tất niên, bấm thì ô tên thành "Tất niên 2027".

### Đợt 4.7 Mốc sử dụng, chào quay lại, chuỗi tuần: xong (chưa deploy)

- **Mốc nhóm** (`milestones.py`, thuần): 10 / 25 / 50 / 100 / 200… buổi (50 trở lên: popup cho chủ nhóm, banner cho thành viên), tổng tiền đã chia 1 / 5 / 10 / 50 / 100 triệu (tổng cả nhóm, ai cũng xem được trong Lịch sử — không có số tiền từng người), **tròn N năm** (7 ngày từ ngày tạo nhóm, cần ≥ 3 buổi; nút "Nhìn lại cả năm"). Mỗi mốc chỉ hiện trong **10 ngày** sau khi đạt (máy mới vào nhóm 120 buổi không nhận "Buổi thứ 100!") và **một lần mỗi máy** (id cố định, `max_views` 1, sổ thông báo trên máy). Mốc cao hơn đạt sau thì thay mốc thấp.
- **Ngay khi trả đủ** (không qua server): buổi **đầu tiên** của nhóm trả đủ → chủ nhóm thấy thẻ "Buổi đầu tiên … đã trả đủ! Bấm "Đặt làm mẫu"…" có nút Đặt làm mẫu; cả nhóm trả đủ **trong 2 giờ** sau khi tạo buổi → "⚡ Cả nhóm trả đủ trong chưa tới 2 giờ. Quá gọn!" (tuổi buổi `age_minutes` tính bằng đồng hồ server trong `_load_session_full`). Lần đó **không** hiện lời mời cà phê.
- **Mốc cá nhân** buổi thứ 20 / 50 / 100 của bạn: chỉ khi máy đã chọn "Mình là …" (`smashpay.me`); server kiểm thành viên thuộc nhóm (`?me=`).
- **Chào quay lại:** máy nhớ ngày mở gần nhất theo từng nhóm (`localStorage["smashpay.lastOpen"]`, giờ VN; tải lại trong ngày vẫn giữ ngày cũ) và gửi `?since=`. ≥ 21 ngày: "Lâu rồi không gặp! 👋 Nhóm đã chơi N buổi từ lần cuối bạn ghé. Bạn đã trả hết các buổi trước 👍" hoặc "Bạn còn n buổi chưa đánh dấu chuyển khoản" (nút Xem các buổi) — giọng trung tính, không trách; ≥ 60 ngày: "Chào mừng trở lại! ✨ Từ lần trước có thêm: …" (tối đa 3 tin `feature` trong `news.json` mới hơn lần mở cuối); mở lần đầu trong **mùng 1 – Rằm tháng Giêng**: "Năm mới quay lại sân thôi! 🧧 Chúc bạn năm Đinh Mùi nhiều trận thắng." **Nhóm 14 ngày không có buổi mới** → chủ nhóm: "Nhóm nghỉ 2 tuần rồi 🏸 · Tạo lịch đăng ký" (không hiện khi đã có lịch đăng ký sắp tới, không hiện trong Tết).
- **Chuỗi tuần:** chip "Nhóm đã chơi N tuần liền" (icon ngọn lửa mới `flame.svg`) ở đầu Buổi chơi và Thành tích khi N ≥ 3; tuần này chưa xong không làm đứt chuỗi; **2 tuần Tết luôn được nghỉ** + **3 tuần nghỉ phép mỗi năm** (chip ghi "năm nay còn k tuần nghỉ phép, chuỗi vẫn giữ" — để người ta không áy náy). Mốc 8 / 12 / 26 / 52 tuần: banner cho cả nhóm. Từ **thứ 4** mà tuần này chưa có buổi và chưa có lịch đăng ký trong tuần: nhắc chủ nhóm **1 lần / tuần** (id theo tuần).
- Tôn trọng luật 2.4: công tắc "Lời chúc & kỷ niệm" tắt hết (kể cả chip chuỗi), nhóm đối chứng không thấy, máy mới vào < 10 phút không thấy, 1 thông báo mỗi lần mở; quay lại (ưu tiên 20) đứng trước mốc (30).
- **Thử:** `test_milestones.py` (14 bài, unittest), `test_notices_api.py` thêm bài chuỗi tuần + quay lại + `me` nhóm khác bị bỏ qua + công tắc tắt chip. Trình duyệt (375px): mốc 25 buổi, 10 triệu, "Buổi thứ 20 của bạn" lần lượt mỗi cái 1 lần; lời chào quay lại khi giả lần mở trước 10/11; chip ở 2 tab; thẻ "Đặt làm mẫu" nằm trên nút Tạo buổi nổi.
- Sửa kèm: `test_split_app.py` tự chọn số phần theo kích thước (`app.js` giờ ~809 KB → **4 phần**, khớp ghi chú deploy `--parts 4`).

### Đợt 4.8 Cài lên màn hình điện thoại (PWA): xong phần không cần thư viện mới (chưa deploy)

- **Manifest ở gốc** `/manifest.webmanifest` (`api/routes_pwa.py`, nội dung lấy từ `static/manifest.json`): `id`, `start_url` / `scope` = `/`, `display: standalone`, icon 192 + 512 (`any`) và **512 maskable mới** (`static/icon-maskable-512.png`, nền kín, quả cầu + ngôi sao nằm trong vùng an toàn — bản cũ ghi "any maskable" trên icon có góc trong suốt nên Android cắt méo).
- **iPhone:** thẻ `apple-touch-icon` trước đây trỏ vào **SVG** (iPhone không dùng được) → nay là `static/apple-touch-icon-180.png` (180px, không trong suốt; iPhone tô đen phần trong suốt). Thêm đường `/apple-touch-icon.png` ở gốc cho iPhone tự tìm. `apple-mobile-web-app-capable` đã có → mở toàn màn hình từ màn hình chính.
- **Service worker** `/sw.js` (ở gốc để điều khiển cả trang, `Cache-Control: no-cache`): **không lưu gì** — không trang, không API, không số tiền, không trạng thái "đã trả"; mọi yêu cầu đi mạng như cũ. Chỉ thêm trang "Mất kết nối mạng · Thử lại" khi tải trang không được. Chỉ đăng ký trên HTTPS hoặc localhost.
- **Mời cài đúng lúc:** Android/Chrome giữ sự kiện `beforeinstallprompt` (không để Chrome tự hiện thanh nhỏ lúc bất kỳ) → thẻ **"Cài SmashPay lên điện thoại"** ở tab Nhóm có nút **Cài lên màn hình**; **iPhone Safari**: dòng hướng dẫn "Chia sẻ ↑ → Thêm vào MH chính" (Chrome/Firefox trên iPhone không hiện); **trong Zalo / Facebook**: hướng dẫn "••• → Mở bằng trình duyệt" + nút Copy link. Sau khi **một buổi vừa trả đủ** và nhóm đã có ≥ 2 buổi trả đủ: thẻ mời cài nổi lên (thay lời mời cà phê lần đó), tối đa **2 lần / máy, cách nhau 14 ngày**. Đã cài (chạy toàn màn hình) thì không mời nữa.
- **Số trên biểu tượng app:** `navigator.setAppBadge(n)` = số khoản **chính máy này** (tên đã chọn) còn phải chuyển; chỉ khi đang chạy bản đã cài, máy hỗ trợ; 0 thì xóa số.
- **Không hỏi quyền thông báo** khi mở trang. Từ 14/12/2026 chỉ có 1 chỗ hỏi: nút "Bật báo" trong popup Chia cặp (test kiểm tra `requestPermission` chỉ nằm trong `enablePush`).
- Sự kiện `pwa` (`offer_<máy>`, `accepted_*` / `dismissed_*`, `installed`, `copy_link`).
- **Thông báo đẩy (Web Push) — đã làm cho "Đến lượt bạn" ngày 14/12/2026 (xem mục cuối). Ghi chú cũ:** cần cài **`pywebpush`** (gửi Web Push từ server theo chuẩn VAPID; kéo theo `py-vapid`, `http-ece`, `cryptography`, `requests`) và tạo **cặp khóa VAPID** đặt ở biến môi trường trên Botkeep (`SMASHPAY_VAPID_PUBLIC`, `SMASHPAY_VAPID_PRIVATE`, `SMASHPAY_VAPID_SUBJECT` = mailto của chủ web) — **không** ghi vào code. Khi được duyệt: bảng `push_subscriptions` (theo nhóm + thành viên), nút "Nhắc mình khi có buổi mới" (chỉ lúc bấm mới hỏi quyền), 3 công tắc riêng (lời chúc / nhắc đăng ký buổi tới / nhắc khoản chưa trả), `sw.js` thêm `push` + `notificationclick`. iPhone chỉ nhận Web Push khi đã cài ra màn hình chính (iOS 16.4+).
- **Thử:** `test_pwa.py` (manifest + icon đúng kích thước, maskable nền kín, icon iPhone 180 không trong suốt, `sw.js` ở gốc không dùng `caches` / `indexedDB`, không hỏi quyền thông báo). Trình duyệt: service worker đăng ký ở phạm vi `/`; giả lập sự kiện cài của Chrome → nút "Cài lên màn hình" gọi hộp cài 1 lần rồi ẩn; giả lập iPhone Safari → lời mời sau khi trả đủ hiện 1 lần, lần 2 bị chặn; giả lập Zalo → hướng dẫn mở bằng trình duyệt. **Chưa thử trên điện thoại thật** (Chrome Android "Cài đặt ứng dụng", iPhone "Thêm vào MH chính") — cần làm sau deploy.

### Đợt 5.1 Sổ khách vãng lai + "mời lại": xong (chưa deploy)

- **Code đã có:** thành viên "vãng lai" (`members.is_regular = 0`), số buổi đã đến (`session_participants`), lượt chuyển + giờ đánh dấu (`settlements.paid_at`), trình độ người chơi tự chọn trên phiếu (`signup_entries.level`), sổ tin cậy 90 ngày (`_trust_book`: hủy muộn / vắng). Thiếu: chỗ ghi Zalo / SĐT và trình của khách, một nơi gom các số này, và danh sách mời lại.
- **Đã làm:** `GET /api/guests`, `PUT /api/guests/{member_id} {contact, level}` (**chỉ chủ nhóm**, `api/routes_guests.py`). Bảng riêng `guest_book` (không thêm cột vào `members` vì bảng đó được đọc bằng `SELECT m.*` ở các trang mọi máy trong nhóm đều thấy — SĐT khách chỉ chủ nhóm thấy). Mỗi khách: số buổi, lần gần nhất, số khoản đã trả / trả đúng hẹn (trong 3 ngày sau buổi) / còn nợ, số lần hủy muộn + vắng (30 ngày), trình (chủ nhóm ghi, không thì lấy từ phiếu), link `zalo.me/<số>` khi liên hệ là số điện thoại VN. **"Mời lại được"** = đến trong 6 tháng, không còn khoản chưa trả, không hủy muộn / vắng gần đây.
- **Giao diện:** thẻ "Sổ khách vãng lai" ở tab Nhóm (chủ nhóm, khi có khách), popup 2 chip "Mời lại" / "Tất cả khách", mỗi khách: "Copy lời mời" (kèm link ghi tên của lịch **chưa bắt đầu** gần nhất còn chỗ, giá khách theo giới tính, `&src=moilai`), "Nhắn Zalo", "Sửa". Thẻ Đăng ký buổi tới có dòng **"Thiếu người? Mời lại khách quen →"** khi lịch sắp tới còn chỗ. Lời mời không có link quảng cáo. Sự kiện `guest_book` (`open`, `invite_copy`, `invite_copy_nolink`, `zalo`).
- **Thử:** `test_guests.py` (link Zalo chỉ cho số điện thoại; máy thành viên → 403; SĐT không có trong `/api/members` hay buổi chơi của bất kỳ máy nào; đếm buổi / trả đúng hẹn / còn nợ; nhóm khác → 404; danh sách mời lại + lịch đang mở). Trình duyệt: lưu SĐT → nút "Nhắn Zalo" hiện, lịch đã bắt đầu / đã đủ chỗ không được chọn.

### Đợt 5.2 Hàng chờ lên sân + số trận mỗi người: xong (chưa deploy)

- **Code đã có:** Chia cặp (mục 2.15) đã đếm cho tối nay số trận (`played`) và số lượt ngồi chờ (`sat_out`) của từng người, và `pairing.plan_round` đã ưu tiên người chờ lâu, đánh ít. Thiếu: không hiện ra đâu cả, và phải mở popup mới biết sân nào đang đánh.
- **Đã làm (chỉ giao diện):** thẻ **"Tối nay"** trong khung "Trước và sau trận" ở tab Trên sân (hiện khi tối nay đã xếp lượt): sân đang đánh (lượt đã chốt), **"Lên tiếp"** = đủ người cho 1 sân, theo đúng thứ tự app sẽ xếp (chờ nhiều lượt → đánh ít trận), kèm "(chờ 2 lượt)", và chip **số trận mỗi người** (người đang trên sân tô xanh; chênh ≥ 2 trận thì tô vàng người đánh ít + "lượt sau app ưu tiên người đánh ít"). Popup Chia cặp có thêm mục "Số trận tối nay". Dữ liệu vẫn ở máy (`localStorage["smashpay.pairing"]`, tự xóa qua ngày); hàng chờ chung giữa các máy là 8.5.
- **Thử:** trình duyệt, 7 người 1 sân, chốt 3 lượt → "Lên tiếp: Khoa (chờ 2 lượt), Ngọc (chờ 2 lượt), Lan (chờ 1 lượt)", số trận 2/1/2/2/1/2/2.

### Đợt 5.3 Đồng host: xong (chưa deploy)

- **Code đã có (Đợt 0):** mọi máy vào bằng **mã chủ** đều thành chủ nhóm (nhiều máy chủ cùng lúc được), danh sách máy + gỡ máy, không gỡ được máy chủ cuối cùng. Thiếu: cho một **máy đã duyệt** làm đồng host mà **không phải đưa mã chủ** (đưa mã chủ thì ai cầm mã cũng vào được, và muốn thu lại phải đổi mã cho cả nhóm), và hạ quyền.
- **Đã làm:** `POST /api/group/devices/{device_key}/role {role: owner|member}` (chỉ chủ nhóm). Popup "Máy đang vào nhóm": mỗi máy khác có nút **"Cho làm đồng host"** (hỏi lại: "có toàn quyền như chủ nhóm… chỉ chọn người bạn tin") / **"Bỏ quyền host"**; nhãn "Chủ nhóm / đồng host". Có hiệu lực ngay ở lần gọi tiếp theo của máy đó. Không tự đổi quyền chính máy mình (nhờ chủ khác), tối đa **6 máy chủ** (~ chủ nhóm + 2 đồng host, mỗi người 2 máy) → 409. Sự kiện `cohost` (`promote` / `demote`).
- **Lưu ý cho chủ dự án:** mọi máy chủ ngang quyền (không có "chủ gốc"), nên đồng host cũng gỡ được máy của chủ nhóm. Muốn phân cấp (đồng host không gỡ được chủ, không xem mã chủ) thì cần thêm cột vai trò riêng — báo nếu cần.
- **Thử:** `test_cohost.py` (nâng quyền có hiệu lực ngay, tự đổi quyền mình → 400, hạ quyền → mất quyền chủ, vai trò lạ → 422, máy nhóm khác → 404, giới hạn số máy chủ → 409). Trình duyệt: nâng "Máy của Minh" thành đồng host.

### Đợt 5.4 Thẻ 10 buổi / gói tháng: xong (chưa deploy)

- **Code đã có:** cọc giữ chỗ (`session_prepayments`) — tiền đã đưa trước được trừ vào lượt chuyển của buổi đó. Thiếu: trả trước **nhiều buổi** một lần và tự trừ dần.
- **Cách làm:** khách mua thẻ (5 / 10 / số buổi khác, hoặc **gói 1 tháng**), trả cho **người nhận tiền** (host, thủ quỹ…). Mỗi buổi **cả khách lẫn người nhận** cùng có mặt (từ ngày bắt đầu), app trừ 1 lượt: **phần sân + cầu** của khách trong buổi đó chuyển sang người nhận (người nhận đã cầm tiền rồi), nên khách không phải chuyển khoản; nước, gửi xe, món riêng vẫn tính như thường. Thẻ hết lượt / hết tháng / đóng thì thôi trừ. **Không lưu lượt đã dùng**: mỗi lần mở buổi app tính lại từ danh sách buổi (`session_passes.allocate`, giống Elo), nên sửa người trong buổi, nhập buổi ngày cũ hay xóa buổi đều tự đúng; chỉ lưu lựa chọn **"Không trừ thẻ buổi này"** (bảng `session_pass_skips`). Mỗi buổi chỉ trừ 1 thẻ của 1 người (thẻ cũ trước). Người nhận không có mặt → không trừ (không ai giữ tiền buổi đó). **Buổi đã có người bấm "đã trả" (hoặc đã trừ quỹ) trước lúc bán thẻ thì giữ nguyên số cũ** — bán thẻ với ngày bắt đầu lùi về trước không làm buổi đã xong mở lại. Tổng chi của buổi không đổi; tổng số dư vẫn bằng 0.
- **Máy chủ:** `GET/POST /api/passes`, `PATCH /api/passes/{id} {paid, closed}`, `DELETE /api/passes/{id}` (chỉ khi chưa dùng buổi nào, còn không → 409 "Đóng thẻ thay vì xóa"), `POST/DELETE /api/sessions/{id}/passes/{pass_id}/skip` — **chỉ chủ nhóm** (`api/routes_passes.py`). Buổi chơi trả thêm `pass_uses` (ai dùng lượt mấy, số tiền) và `pass_skips`. Bảng `session_passes`, `session_pass_skips`. Tính tiền: bước `_apply_passes` trong `calculator.py`, chạy sau chuỗi trả chung và cọc.
- **Giao diện:** thẻ **"Thẻ buổi · gói tháng"** ở tab Nhóm (chủ nhóm, khi nhóm có khách hoặc có thẻ): mỗi thẻ "còn 6/10 lượt" + thanh, "chưa nhận 800.000đ" → **Gửi QR** (copy tin + link ảnh VietQR đúng giá vào TK người nhận, nội dung `THE <TÊN>`) / **Đã nhận tiền**, **Nhắc gia hạn** khi còn ≤ 2 lượt (hoặc gói tháng còn ≤ 5 ngày — 8.9), Đóng thẻ / Mở lại / Xóa. Popup "Bán thẻ buổi": khách, loại thẻ, giá (gõ "800k" / "800.000" đều được, hiện "≈ 80.000đ mỗi buổi"), người nhận, ngày bắt đầu, "Đã nhận tiền". Trong buổi: hộp "Thẻ buổi — Khoa dùng lượt 1/10: sân + cầu 90.000đ do Lan đã nhận trước" + nút "Không trừ thẻ buổi này" / "Trừ lại"; dưới số dư từng người "Thẻ buổi đã trả 90.000đ sân + cầu" / "Đã nhận trước 90.000đ tiền thẻ buổi". **Máy thành viên** chỉ thấy "Khoa dùng thẻ buổi", không thấy số lượt còn lại. Sự kiện `session_pass` (`create_count` / `create_month` / `close` / `skip` server, `renew_copy` trình duyệt).
- **Tiêu chí:** khách có thẻ không có lượt chuyển cho phần sân + cầu ✅; host thấy số lượt còn lại ✅; nhắc gia hạn khi còn 2 lượt ✅.
- **Thử:** `test_session_passes.py` (5 test: chọn buổi theo ngày bắt đầu / người nhận vắng / bỏ qua buổi / 1 buổi 1 thẻ / gói tháng / đóng thẻ; tính tiền chỉ chuyển sân + cầu, nước vẫn tính; API hết lượt, xóa thẻ đã dùng → 409, nhóm khác → 404). Trình duyệt: bán thẻ 10 buổi cho Khoa 800k → buổi 13/12 Khoa không phải chuyển, Lan nhận ít hơn 90k; "Không trừ thẻ buổi này" rồi "Trừ lại".
- **Lưu ý cho chủ dự án:** thẻ chỉ **ghi sổ**, app không giữ tiền (khách chuyển thẳng cho người nhận). Thẻ không cần PRO; nếu muốn thành quyền lợi PRO thì thêm công tắc như `pro.fund_pro_only`.

### Đợt 5.5 Tìm kèo cho người ngoài nhóm: xong, **để tắt** (`features.open_discovery`)

- **Điều kiện của tài liệu:** sổ tin cậy (4.2) và cọc giữ chỗ đều đã có, nên làm bản mở cho người lạ. Công tắc nằm ở trang quản trị → Cấu hình → "Tìm kèo cho người lạ"; đang tắt thì mục "Tìm kèo" trong Khám phá ẩn và mọi API `/api/keo*` trả 403.
- **Chủ nhóm:** trong popup quản lý một lịch đăng ký có ô **"Đăng lên Tìm kèo"** (chỉ chủ nhóm, lịch đang mở, chưa tới giờ, phải có giờ và sân). Người xin vào hiện ngay trong popup: tên, giới tính / trình tự chọn, lời nhắn, Zalo/SĐT (chỉ chủ nhóm thấy, có nút "Zalo"), nút **Nhận** / **Không nhận** / **Chặn** (không nhận + máy đó không xin vào nhóm được nữa). Dòng lịch có nhãn "N xin vào". Nhận = tên vào danh sách như người ghi tên qua link (đủ chỗ thì vào danh sách chờ), **gắn với máy người xin** nên họ tự "Nhường chỗ" được như mọi người. Gỡ khỏi Tìm kèo thì yêu cầu đang chờ thành "không nhận".
- **Người lạ (Khám phá → Tìm kèo, không cần vào nhóm):** ô tìm theo khu vực / sân (không dấu), các lịch còn chỗ trong 14 ngày: giờ, sân, tên nhóm, giá nam / nữ, trình cần, không khí nhóm, cọc, và **"Đúng hẹn x/y buổi gần đây"** (lịch đăng ký 6 tháng qua của nhóm có thành buổi chơi thật — tạo buổi từ lịch, hoặc nhóm có buổi đúng ngày đó; nhóm chưa có lịch cũ ghi "Nhóm mới đăng lịch trên SmashPay") + "N buổi trong 3 tháng". **Không hiện tên người đi, SĐT, link đăng ký.** "Xin vào" → popup tên, giới tính, trình, lời nhắn, Zalo (không bắt buộc), nhắc "đã nhận là hứa với nhóm — bận thì Nhường chỗ trước N tiếng". Mục "Kèo bạn đã xin": Chờ duyệt (Hủy) / **Đã được nhận 🎉 → Xem kèo** (lúc này máy đó mới biết link lịch) / Lần này chưa nhận (lời nhẹ: "thường là đã đủ người quen").
- **Chống spam / tin xấu:** xin vào 10 lần/giờ/IP, mỗi máy tối đa 5 yêu cầu đang chờ, mỗi lịch 30; chặn theo máy (lưu sha256 của mã máy); nút **"Báo tin này"** (giả / lừa đảo, spam, khiếm nhã), tin bị **3 mạng khác nhau** báo trong 30 ngày tự ẩn; đọc danh sách 240 lần/10 phút/IP.
- **Máy chủ:** `api/routes_keo.py`, logic thuần `keo.py` (`host_record`, `fold` / `matches`, `seats_left`). Cột `signups.keo_token` (**khác** mã link đăng ký), bảng `keo_requests`, `keo_blocks`, `keo_reports`. Sự kiện `keo` (`list`, `request`, `approve`, `decline`, `block`, `report_*`, `ask_open`).
- **Thử:** `test_keo.py` (tắt → 403; tin không lộ tên / mã máy / link lịch; tìm không dấu; xin trùng trả yêu cầu cũ; máy thành viên không thấy SĐT người xin… chủ nhóm thấy; nhận → máy người xin có chỗ trên lịch và mới thấy link; đủ chỗ thì tin ẩn; chặn → xin lại 409; nhóm khác → 404; 3 mạng báo → ẩn; gỡ tin → yêu cầu chờ bị từ chối). Trình duyệt (máy dev, bật công tắc tạm): đăng lịch → người lạ xin vào → chủ nhóm thấy "1 xin vào" → Nhận → người xin thấy "Đã được nhận 🎉 · Xem kèo".
- **Trước khi bật (việc của chủ dự án):** quy định nội dung tin + cách xử lý báo xấu (hiện chỉ tự ẩn, chưa có màn xem báo cáo trong trang quản trị — sẽ đưa vào Đợt 6.2 "Việc cần làm"), và thử trên điện thoại thật.

### Đợt 5.6 Mời nhóm khác, cả hai được quà: xong (chưa deploy)

- **Đã có từ trước:** link `?ref=` riêng cho mỗi nhóm (không lộ mã mời), nút "Gửi link", và quà một phía: nhóm được mời **trả tiền** PRO lần đầu thì nhóm giới thiệu được `pro.referral_days` ngày.
- **Thêm:** nhóm mới tạo từ link mời chơi đủ **`pro.referral_gift_sessions` buổi thật** (mặc định 3) thì **cả 2 nhóm** được `pro.referral_days` ngày PRO (mặc định 30 ≈ 1 tháng). Không thưởng tiền mặt. Không cần ai trả tiền.
- **Chống nhóm ảo:** một buổi chỉ tính khi có **≥ 4 người** và **có chi tiền**, ngày chơi không ở tương lai, và các buổi phải **nhập ở các ngày khác nhau** (nhập 3 buổi trong 1 tối chỉ tính 1). Mỗi nhóm được mời chỉ nhận quà **1 lần** (bảng `referral_gifts`, khóa theo nhóm được mời — 2 máy mở cùng lúc cũng chỉ 1 lần). Nhóm giới thiệu nhận tối đa **6 lần / 365 ngày**; nếu nhóm đó đã được cảm ơn qua đường cũ (nhóm được mời trả PRO trước) thì không nhận thêm lần nữa cho cùng nhóm.
- **Chỉ nhóm mới:** nhóm tạo từ link mời **trước** ngày bản này chạy lần đầu (mốc `app_settings.referral_gift_since`, ghi lúc khởi động đầu tiên) không thuộc chương trình — tránh tặng PRO hàng loạt cho nhóm cũ khi deploy; các nhóm đó vẫn giữ quà cũ khi trả PRO.
- **Khi nào xét:** mỗi lần một máy của nhóm được mời mở app (`GET /api/group`) hoặc chủ nhóm mở thẻ PRO — không cần việc chạy nền.
- **Giao diện:** thẻ PRO (tab Nhóm, chủ nhóm) ghi "Mời nhóm khác dùng SmashPay: khi nhóm đó chơi đủ 3 buổi, cả 2 nhóm được 30 ngày PRO" + "Đã mời N nhóm · nhận quà M lần"; nhóm được mời thấy "Nhóm bạn đến từ lời mời của **X**… đã 1/3, còn 2 buổi" + thanh tiến độ. Nhận quà → chủ nhóm 2 bên thấy lời cảm ơn trong Thông báo ("Cảm ơn bạn đã giới thiệu SmashPay! 🎁" / "Quà chào nhóm mới") — chỉ chủ nhóm, không có tên người.
- **Cấu hình:** trang quản trị → Gói PRO → "Quà giới thiệu: số ngày PRO tặng" và "Nhóm được mời chơi đủ mấy buổi thật…" (0 = tắt quà 2 bên, quay về quà cũ khi trả PRO). Chỉ chạy khi đang bán PRO.
- **Thử:** `test_referral_gift.py` (buổi < 4 người / 0đ / tương lai / cùng ngày không tính; 2/3 chưa quà; đủ 3 → cả 2 nhóm PRO; buổi thứ 4 không cộng lại; lời cảm ơn 2 bên; nhóm cũ trước mốc không tham gia; nhóm không có người mời không có gì). Trình duyệt (máy dev): nhóm thử từ link mời thấy "đã 1/3, còn 2 buổi" + thanh tiến độ.

### Đợt 5.7 Khoảnh khắc cầu lông: xong (chưa deploy)

- **Đã có từ Đợt 4.7 (không làm lại):** mốc 10 / 25 / 50… buổi, mốc tổng tiền, tròn năm, mốc cá nhân, chuỗi tuần + nhắc giữa tuần, chào quay lại. Banner đã không hiện trên tab Trên sân / Bảng điểm / toàn màn hình / VietQR (`noticeContextBlocked`).
- **Thêm vào Thông báo (`milestones.py`, ghép trong `/api/notices`, cùng công tắc "Lời chúc & kỷ niệm" và nhóm đối chứng 10%):**
  - **Rủ lên kèo cuối tuần** — chủ nhóm, thứ 5 / thứ 6, nhóm có ≥ 60% trong 8 buổi gần nhất vào thứ 7 / CN (cần ≥ 4 buổi), chưa có lịch đăng ký cho thứ 7 / CN này, không trùng tuần với lời nhắc chuỗi tuần, không trong Tết. Nút "Tạo lịch đăng ký".
  - **Buổi đông kỷ lục** — buổi mới nhất (≤ 3 ngày) đông hơn mọi buổi trước (≥ 6 người, nhóm ≥ 5 buổi). Mọi người thấy; không có tên ai.
  - **Kho cầu dưới 1 ống** — chủ nhóm, nhóm có dùng Kho cầu trong 30 ngày, còn < 12 quả; mỗi tuần 1 lần. Nút "Xem kho cầu" mở thẻ Kho cầu (link mua cầu có nhãn nằm ở thẻ đó, **không** nằm trong thông báo).
  - **Tổng kết cuối tháng** — 3 ngày cuối tháng (và 3 ngày đầu tháng sau cho tháng vừa qua), tháng có ≥ 3 buổi. Nút "Nhìn lại tháng".
- **Toast sau khi lưu trận** (không bao giờ là banner lúc đang đánh): dòng thứ hai trong thanh "✅ Đã lưu!":
  - **Trận nghẹt thở** — có ván hòa ở điểm cuối (20-20 ván 21 điểm, 14-14 ván 15, 10-10 ván 11). App gửi số điểm mỗi ván của Bảng điểm (`points`, không lưu); trận nhập tay đoán theo điểm thắng (21-19 không tính, 22-20 / 30-29 tính).
  - **Lên mốc 1100 / 1200 / 1300** — người lần đầu vượt mốc (so với điểm cao nhất trước trận). Chỉ trận vừa đánh (trận nhập ngày cũ không báo).
  - Tắt theo công tắc "Lời chúc & kỷ niệm" và nhóm đối chứng. Sự kiện `match_moment`.
- **Thử:** `test_moments.py` (8 test: rủ kèo chỉ thứ 5–6 / chủ nhóm / nhóm hay chơi cuối tuần / chưa có lịch; kỷ lục mới mới báo, bằng kỷ lục không báo; kho cầu < 1 ống, không có link trong thông báo; cuối / đầu tháng; ván hòa điểm cuối theo 11 / 15 / 21 và nhập tay; mốc Elo chỉ lần đầu; API trả `moments` và tắt theo công tắc). Trình duyệt (máy dev): nhập trận 30-29 → thanh "Đã lưu" có dòng "🔥 Trận nghẹt thở: ván đấu hòa 20-20 rồi mới ngã ngũ 30-29!".

### Đợt 5.8 Khuyến mãi PRO và đối tác: xong (chưa deploy)

- **Đã có, giữ nguyên:** lời mời cà phê sau khi buổi trả đủ — đã tối đa 1 lần / 14 ngày / máy và không hiện cùng lần mở app với mốc hay lời chúc (`maybeShowTipNudge` + `noticeShownThisLoad`). Thông báo không bao giờ hiện cạnh VietQR, trang trả tiền, Sổ quỹ link, Bảng điểm (`noticeContextBlocked`).
- **Chỉ chủ nhóm** (máy thành viên không nhận gì), tất cả nằm trong `GET /api/notices` (`offers.py` thuần + `_owner_offers`), theo công tắc "Lời chúc & kỷ niệm" và nhóm đối chứng:
  - **Ưu đãi PRO theo dịp** — trang quản trị → Gói PRO → "🎁 Ưu đãi PRO theo dịp": tên đợt, giảm 5–90%, từ ngày – tới hết ngày (tối đa 3 tháng, tối đa 6 đợt). Trong đợt: giá gói giảm thật (làm tròn 1.000đ) ở thẻ PRO, popup PRO (giá cũ gạch ngang + tên đợt), yêu cầu nâng cấp và VietQR; chủ nhóm miễn phí / đang dùng thử thấy thông báo nhãn **"Ưu đãi"** "…: PRO giảm 30% ⭐ · Tới hết 15/2" (tối đa 3 lần). Nhóm đã trả PRO không thấy.
  - **Gợi ý PRO đúng lúc** (công tắc "Gợi ý PRO cho chủ nhóm đúng lúc", mặc định bật; chỉ khi đang bán PRO, nhóm chưa PRO): khi đạt **25 buổi** (trong 10 ngày sau mốc), và khi **3 lịch đăng ký liền** có người hủy muộn / vắng (sổ tin cậy 4.2) mà chưa dùng cọc → gợi ý cọc giữ chỗ ("không ai bị phạt"; chỉ khi cọc là quyền lợi PRO). Mỗi gợi ý tối đa 2 lần.
  - **Ưu đãi đối tác** — mục mới "🤝 Ưu đãi đối tác (cho chủ nhóm)": tên, ưu đãi, mô tả, link https, mã giảm giá, từ / tới ngày, tối đa 6. Hiện là thông báo nhãn **"Đối tác"** cho chủ nhóm **miễn phí** (nhóm PRO — kể cả đang dùng thử — không thấy), tối đa 2 lần; nút mở link trong tab mới (`noopener`), sự kiện `partner_click`. Không có trong tin gửi nhóm; không gửi SĐT / tên người chơi cho đối tác.
  - **Cảm ơn khi có nhóm mới nhờ giới thiệu** — trong 7 ngày sau khi một nhóm được tạo từ link `?ref=` của nhóm: "Có nhóm mới dùng SmashPay nhờ bạn giới thiệu 🎉 · Khi nhóm đó chơi đủ 3 buổi, cả 2 nhóm được 30 ngày PRO." **Không nêu tên nhóm kia** (lời cảm ơn khi nhận quà ở 5.6 cũng bỏ tên).
- **Sửa kèm (lỗi cũ):** lưu cấu hình trong trang quản trị làm mất "số đăng ký miễn phí mỗi giải" / "giá mở khóa giải" (luôn về 24 / 199.000đ) vì schema thiếu 2 trường — đã thêm, có test (commit riêng `f7d3aa3`).
- **Thử:** `test_offers.py` (giá giảm chỉ trong ngày; đợt sai bị từ chối khi lưu; link đối tác `javascript:` bị chặn; 25 buổi; 3 lịch liền bùng kèo, có cọc thì không gợi ý; lời cảm ơn không có tên nhóm; chủ nhóm miễn phí thấy ưu đãi + đối tác, máy thành viên không thấy, nhóm PRO trả phí không thấy). Trình duyệt (máy dev): thông báo "Ưu đãi" → "Xem gói PRO" → giá 29.000đ gạch ngang · 20.000đ; thông báo "Đối tác · Shop…: Giảm 10% đan cước · Mã: SMASH10"; sửa % trong trang quản trị và lưu được.

### Đợt 5.9 Nút "Mở app ngân hàng": đã có từ trước (bỏ qua)

- Đã làm ở Đợt 2.3 (xem phần đầu tài liệu này): công tắc `features.bank_deeplink` (**đang tắt**), ô chọn app + nút mở link theo mẫu `https://dl.vietqr.io/pay?…`, danh sách 7 app điền sẵn đủ thông tin theo thư viện bên thứ ba (BIDV, MB, OCB, TPBank, Cake, MoMo, ZaloPay). Đúng điều kiện của tài liệu: chỉ bật sau khi chủ dự án thử từng app trên iPhone và Android. Không làm thêm.

### Đợt 6.1 Trang quản trị riêng + màn khóa + phiên: xong (chưa deploy) — làm sớm theo lời dặn

- **Trước:** khóa gốc nằm ở ô nhập thường trong popup và ở `sessionStorage["smashpay.adminKey"]` (JavaScript đọc được), gửi kèm header `X-Admin-Key` mọi lần gọi; máy chủ chặn 10 lần sai / 10 phút; không có phiên.
- **Máy chủ (`api/routes_admin_session.py`, `api/deps.py`):** `POST /api/admin/session {key, remember}` đổi khóa lấy cookie **httpOnly** `smashpay_admin` (`Path=/api/admin`, `SameSite=Strict`, `Secure` khi https). Bảng `admin_sessions` chỉ lưu `sha256(khóa, token)` + giờ: không lưu khóa hay token thô, và **đổi khóa trên máy chủ thì mọi phiên cũ hết** (không cần làm gì thêm). Hết hạn khi 30 phút không có lời gọi (không tick "Nhớ máy này"; trần 12 giờ) hoặc sau 30 ngày (có tick). Sai khóa: báo "còn N lần thử"; **lần thứ 6 trong 1 phút → 429** có `retry_after`, chặn theo IP ở máy chủ, áp dụng cả khi gọi thẳng API bằng header `X-Admin-Key` (giữ cho script / test). Chưa dán → 400, không tính là sai. Lời gọi bằng cookie phải có header `X-SmashPay-Admin: 1` (form trang lạ không gửi được). `DELETE /api/admin/session` = Khóa; `POST /api/admin/sessions/revoke-all` = Đăng xuất mọi máy (nút sẽ nằm ở thẻ Phiên đăng nhập trong 6.3). Gọi không có khóa / phiên → 401 "đang khóa" (trước là 403 và bị tính là đoán sai).
- **Giao diện:** trang **`/quan-tri`** toàn màn hình (địa chỉ cũ `/#admin-stats` tự chuyển; `X-Robots-Tag: noindex`), menu trái trên máy tính, tab cuộn ngang trên điện thoại. Chưa mở khóa: cả màn chỉ có ô khóa dạng mật khẩu + 👁 + "Nhớ máy này 30 ngày" (tắt) + Enter để mở; đếm ngược khi bị chặn. Đã mở khóa: ô khóa biến mất, đầu trang "Đã mở khóa" + 🔒 Khóa + Về app. Trình duyệt ping phiên mỗi 5 phút khi đang thao tác, tự khóa sau 30 phút không thao tác; hết phiên giữa chừng → màn khóa che lên, **phần đang sửa giữ nguyên**, mở lại là làm tiếp. Esc không đóng trang quản trị.
- **Tiêu chí:** không còn khóa gốc trong localStorage / sessionStorage / cookie JS đọc được ✅ (kiểm trên trình duyệt: `sessionStorage`, `localStorage` trống, `document.cookie` không thấy phiên); tải lại trong 30 phút còn phiên ✅; quá 30 phút → màn khóa ✅; lần sai thứ 6 trong 1 phút bị máy chủ từ chối kể cả gọi API thẳng ✅; bấm Khóa thì cookie cũ dùng lại → 401 ✅.
- **Thử:** `test_admin_session.py` (cookie httpOnly không chứa khóa; thiếu header trang → 403; bảng không chứa khóa / token; 400 / 403 còn 4…0 / 429 lần 6; IP khác không bị ảnh hưởng; 29 phút còn, 31 phút hết; nhớ 30 ngày; Khóa; Đăng xuất mọi máy; đổi khóa; `/quan-tri` noindex). `test_monetization.py`: lần sai thứ 6 / phút → 429.

### Đợt 6.2–6.5 Trang quản trị 5 tab: xong (chưa deploy)

Trang `/quan-tri` giờ có 5 tab: **✅ Việc cần làm · 💰 Đơn và tiền · 🧩 Nội dung · ⚙️ Cài đặt · 📊 Số liệu** (trước: Thống kê · Cấu hình kiếm tiền · Khách đặt QC · Nhóm PRO). Dữ liệu và API cũ giữ nguyên; máy chủ chỉ thêm những phần nhỏ dưới đây.

- **6.2 Việc cần làm** (tab đầu, số đỏ): đơn PRO / quảng cáo / mở khóa giải đang **Mới** hoặc **Đã liên hệ**, ống cầu chờ giao (Tích cầu), tin Tìm kèo bị báo cáo trong 30 ngày, và cảnh báo "N thẻ sản phẩm chưa có hoa hồng". Mỗi việc có nút xử lý ngay tại chỗ (Đã nhận tiền, Đã liên hệ, Bỏ qua, Đã giao, Gỡ khỏi Tìm kèo, Tin ổn · bỏ qua báo cáo, Sửa ›); xử lý xong thì danh sách tải lại và việc đó biến mất, không cần tải lại trang. Số đỏ = đúng số việc trong danh sách. Phần "Việc nên làm" cũ (mẫu link Tư vấn, Google, TikTok, link mở tài khoản) nằm cuối tab dưới tiêu đề **"Khi rảnh"** và **không** tính vào số đỏ — đó là việc cài đặt một lần, không phải việc đang chờ.
  - Máy chủ: `GET /api/admin/keo-reports` (tin bị báo cáo: tên lịch, nhóm, giờ, sân, số người báo theo lý do, đang ẩn hay không — không có IP / máy / tên người xin vào), `POST /api/admin/keo-reports/{id}/dismiss` (xóa báo cáo, tin hiện lại), `POST /api/admin/keo-reports/{id}/unlist` (gỡ khỏi Tìm kèo, từ chối các yêu cầu đang chờ; nhóm vẫn giữ lịch và danh sách tên).
- **6.3 Nội dung / Cài đặt:** mỗi tab là một danh sách mục, mỗi dòng có tóm tắt (VD "8 thẻ đang hiện · ⚠️ 8 chưa có hoa hồng", "Chưa có nhà tài trợ (công tắc đang bật)", "CAKE · ••6248"); bấm vào là màn riêng của mục đó, có nút "‹ Nội dung / ‹ Cài đặt".
  - **Nội dung:** Sản phẩm gợi ý, Banner tài trợ, Bảng giá quảng cáo, Ưu đãi đối tác, Tư vấn chọn vợt, Video bài tập, Kênh mạng xã hội, Mở tài khoản ngân hàng.
  - **Cài đặt:** Gói PRO và công tắc, Giải đấu có lệ phí (tách khỏi mục PRO), Tài khoản nhận tiền, Google Search Console, Tính năng chờ kiểm tra, **Phiên đăng nhập** (Khóa ngay, Đăng xuất mọi máy), **Vùng cẩn thận**.
  - Mỗi mục có thanh dưới cùng **"● x thay đổi chưa lưu · Hủy · 💾 Lưu"**. Lưu **chỉ gửi mục đó** (`PUT /api/admin/monetization` với một khóa; máy chủ giữ nguyên mọi mục không gửi — trước đây thiếu Mời cà phê / Tài trợ / Sản phẩm thì bị ghi rỗng). Hai mục dùng chung dữ liệu PRO (Gói PRO / Giải đấu) gửi giá trị đã lưu cho phần của mục kia.
  - Rời mục khi chưa lưu (nút quay lại, đổi tab, nhảy từ Việc cần làm, Khóa) → hỏi "còn x thay đổi chưa lưu, bỏ?"; đóng / tải lại trang khi còn thay đổi → trình duyệt hỏi.
  - **Về mặc định** chỉ còn ở Vùng cẩn thận, nút chỉ mở khi gõ **"về mặc định"** (có dấu hay không đều được); không còn nút này cạnh nút Lưu.
- **6.4 Đơn và tiền:** một danh sách chung cho đơn PRO, quảng cáo, mở khóa giải; lọc theo loại (Tất cả / ⭐ PRO / 📣 Quảng cáo / 🏆 Mở khóa giải) và trạng thái (Đang chờ / ✅ Đã nhận tiền / 🟢 Đang chạy / ✖ Bỏ qua / Mọi trạng thái).
  - "Đang chạy" = PRO của nhóm còn hạn; giải đã mở khóa; banner mở từ đơn quảng cáo còn hạn.
  - Nút **"✅ Đã nhận tiền · mở banner +N ngày"** trên đơn quảng cáo mở thẳng Nội dung → Banner tài trợ với tên shop và hạn đúng số ngày của gói (giữ nguyên nội dung nếu cùng shop thì cộng nối hạn; banner đang chạy cho shop khác thì hỏi trước khi thay). Bấm Lưu → banner bật và đơn chuyển "Đang chạy" (cột mới `ad_requests.sponsor_until`).
  - Giữ: bật PRO tay theo mã mời, danh sách nhóm PRO (+30 / +365 / Tắt PRO), đổi ống cầu.
- **6.5 Số liệu:** 5 phễu theo nguồn thu — ⭐ Gói PRO (mở bảng giá → chọn gói → gửi yêu cầu → nhóm PRO đang chạy), 📣 Quảng cáo (mở bảng giá → chọn gói → gửi yêu cầu → đơn đã nhận tiền), ☕ Mời cà phê (mở QR → chọn mức → copy STK), 🛒 Sản phẩm gợi ý, 🌱 Lan tỏa (chia sẻ link → nhóm mới nhờ giới thiệu). Mỗi bước là **đúng bộ đếm cũ** (tổng · 7 ngày) kèm % so với bước trên; bảng sự kiện thô vẫn mở được (gập lại cuối tab). Mã kỹ thuật đổi sang chữ (shelf → kệ Ưu đãi, export → tải báo cáo, 15000 → 15.000đ…). Trạng thái tài trợ nói đúng lý do: "chưa có nhà tài trợ" (bật mà chưa có tên / link), "công tắc đang tắt", "hết hạn …", "đang chạy tới hết …" (`config_status.sponsor_state`).
- **Tiêu chí:**
  - số đỏ = số việc đang chờ; xử lý xong thì việc đó biến mất không cần tải lại ✅ (trình duyệt: 2 → 1 sau khi bật banner từ đơn);
  - lưu một mục không đổi mục khác ✅ (test + trình duyệt: lưu Giải đấu, mục PRO giữ nguyên);
  - rời mục khi chưa lưu thì được hỏi ✅;
  - không còn Về mặc định cạnh nút Lưu ✅;
  - đơn cũ hiện đúng trạng thái ✅ (`new` / `contacted` / `done` / `rejected` giữ nguyên ý nghĩa; `done` tách thành Đã nhận tiền / Đang chạy);
  - bật PRO hay banner từ đây ra cùng kết quả cách cũ ✅ (cùng API);
  - tổng từng phễu khớp bộ đếm cũ ✅ (cùng số `by_type`).
- **Thử:** `test_admin_pages.py`:
  - lý do trạng thái tài trợ;
  - lưu riêng mục Tài trợ không đổi Mời cà phê / Sản phẩm / PRO / Đối tác / công tắc;
  - đơn quảng cáo "Đang chạy" theo hạn banner, đổi trạng thái giữ hạn, ngày sai → 422;
  - tin Tìm kèo bị báo cáo (không lộ IP), bỏ qua, gỡ tin, 404.

  Trình duyệt máy dev (điện thoại 375 px + máy tính 1280 px): đơn thử → mở banner → điền link → Lưu → đơn "Đang chạy"; hỏi khi rời mục; Vùng cẩn thận chỉ mở nút khi gõ đủ chữ.

### Đợt 7 bước đầu: app đang nhận ra người chơi và chủ nhóm bằng gì (đọc code 13/12)

Hiện **không có tài khoản**. App nhận ra 4 thứ, mỗi thứ một cách:

| Thứ cần nhận ra | Cách hiện nay | Nằm ở đâu | Đổi máy / xóa dữ liệu trình duyệt thì |
|---|---|---|---|
| **Nhóm** | Mã mời `groups.invite_code` (phải chờ duyệt) và mã chủ `groups.owner_code` (ai có mã là vào thẳng làm chủ, không giới hạn số máy) | Máy chủ | Còn nguyên |
| **Máy trong nhóm** (quyền vào) | Mỗi lần vào nhóm máy chủ cấp 1 dòng `access_tokens`: `token` ngẫu nhiên (gửi `Authorization: Bearer`), `role` owner / member, `label` (tên gõ lúc xin vào), `device_key` (để chủ nhóm gỡ máy / đổi quyền), `status` active / revoked | Máy chủ + `localStorage` (`smashpay.groupToken`, `smashpay.savedGroups` tối đa 30 nhóm) | **Mất quyền vào**, phải nhập lại mã và chờ duyệt lại |
| **Chủ nhóm / đồng host** | Là **máy** có `role = owner`: máy vào bằng mã chủ, hoặc máy được "Cho làm đồng host" (≤ 6 máy chủ, 5.3). Không gắn với người | Máy chủ | Máy mới phải có mã chủ; ai cầm mã chủ đều là chủ |
| **Người chơi ("bạn là ai")** | Một dòng `members` của nhóm (tên, STK, giới tính, cố định / khách). **Máy chủ không biết máy nào là ai**: lựa chọn "Bạn là ai" chỉ nằm trên điện thoại `smashpay.me` = {nhóm: member id}, gửi kèm khi cần (`/api/notices?me=`, dư / bù host) | Điện thoại | Phải chọn lại tên; **tích cầu, Elo, thành tích, lịch sử không mất** vì tính theo member trong nhóm |
| **Người dùng trang công khai** (đăng ký buổi, giải mở, trọng tài, sổ quỹ link, trang trả tiền, Tìm kèo) | Một mã máy ngẫu nhiên khác `smashpay.signupDevice`, gửi trong body hoặc header `X-Device-Key` (không bao giờ trong URL). Lưu thô ở `signup_entries`, `open_tour_entries`, `fund_viewers`; lưu băm `sha256[:16]` ở `settlement_claims`, `keo_blocks`, tỷ số trọng tài | Máy chủ + điện thoại | Không tự hủy được tên đã ghi, không thấy lại "Đăng ký của bạn", sổ quỹ link phải nhờ thủ quỹ "Mở lại tên" |
| Hoàn tác trận 10 phút | `matches.saved_by` = `device_key` của máy đã lưu | Máy chủ | Hết hoàn tác (chỉ chủ nhóm xóa) |
| Chủ web | Khóa quản trị → cookie httpOnly (6.1) | Máy chủ | Dán khóa lại |

**Hệ quả cho cách gắn tài khoản vào dữ liệu cũ:** không phải đổi dữ liệu nào. Tài khoản gắn vào 2 thứ đã có: (1) **máy** (`access_tokens.account_id`) và (2) **tên trong nhóm** (bảng liên kết tài khoản – nhóm – member, lấy từ `smashpay.me` của máy lúc đăng nhập). Chủ nhóm hiện tại = máy có `role = owner` → đăng nhập từ máy đó thì nhóm gắn vào tài khoản. Mã chủ vẫn chạy (đường khôi phục khi mất tài khoản).

### Đợt 7 Đăng nhập nhanh Zalo / Facebook / Google: xong phần code, **chưa hiện gì** tới khi bạn đăng ký app (chưa deploy)

- **Nguyên tắc giữ nguyên:** vào buổi, xem số tiền, quét VietQR, "Mình đã chuyển", đăng ký buổi, trang giải… **không bao giờ cần đăng nhập**. Không có nhà cung cấp nào được cấu hình thì không có nút nào hiện ra, app chạy y như bây giờ.
- **Cách gắn vào dữ liệu cũ (theo báo cáo bước đầu ở trên):** đăng nhập xong, app gửi các "máy trong nhóm" đang có trên điện thoại + tên đã chọn ở "Bạn là ai" → máy chủ ghi `access_tokens.account_id` và bảng `account_links` (tài khoản – nhóm – vai trò – member). Không đổi dòng dữ liệu nào của nhóm. Máy chủ nhóm đăng nhập lần đầu = nhóm **gắn vào tài khoản đó** ("đã có chủ đăng nhập").
- **7.1 Host:**
  - Công tắc mới `features.host_login` (Cài đặt → Tính năng chờ kiểm tra, **mặc định tắt**).
  - Khi bật: tạo nhóm mới cần đăng nhập; nhóm nào host đã đăng nhập 1 lần thì mọi việc của host cần đăng nhập. Máy chủ nhóm chưa đăng nhập tạm được phục vụ như máy thành viên: không thấy mã chủ, sổ tin cậy, khóa SePay… vì mọi chỗ kiểm tra "chủ nhóm" đều đi qua `require_access`. Máy đó vẫn ở trong nhóm, thấy thanh vàng "Nhóm này cần host đăng nhập", bấm một việc của host thì hiện popup đăng nhập. Lỗi trả **403** kèm header `X-SmashPay-Login: host`, không phải 401, vì 401 làm app quên nhóm.
  - **Nhóm cũ không mất chủ:** nhóm chưa có host nào đăng nhập vẫn chạy như cũ dù công tắc bật. Mã chủ vẫn vào được và là đường khôi phục.
  - **Đồng host theo tài khoản:** "Cho làm đồng host" trên một máy đã đăng nhập thì người đó là host trên mọi máy của họ (máy thường của tài khoản host cũng được quyền host khi đang đăng nhập). "Bỏ quyền host" thì bỏ trên mọi máy của tài khoản đó. "Gỡ" máy cuối cùng của một tài khoản thì tài khoản đó rời nhóm (không "Mở lại" được nữa). Không đổi quyền được tài khoản của chính mình.
- **7.2 Người chơi (tùy chọn):**
  - Lời mời đặt ở chỗ có lý do rõ: tab **Thành tích** ("Đổi điện thoại vẫn giữ thành tích", có nút "Để sau" ẩn 30 ngày), thẻ **Tài khoản** ở tab Nhóm, và màn vào nhóm ("Đổi máy? Đăng nhập để mở lại các nhóm của bạn"). Không bao giờ chặn ngang lúc trả tiền: popup chỉ tự mở khi chính người dùng bấm một việc cần quyền host, không mở khi app tải ngầm.
  - Lần đầu đăng nhập: gộp tên đang chọn trên máy vào tài khoản. Máy mới đăng nhập → danh sách "Nhóm của bạn chưa mở trên máy này" → **Mở lại** (cấp máy mới đúng vai trò cũ, nhận lại tên → tích cầu, Elo, thành tích theo tên đó).
- **Hai cách đăng nhập của một người:** máy đã thuộc tài khoản A (hoặc đang đăng nhập A) mà đăng nhập bằng cách khác thì app **hỏi "Cùng một người?"**, không tự tạo tài khoản thứ hai. Có 2 trường hợp:
  - cách mới chưa có tài khoản → gộp vào A, hoặc tạo tài khoản mới;
  - cách đó đã là tài khoản B → gộp B vào A (chuyển cả nhóm, máy, phiên), hoặc giữ riêng.

  Chọn "không" thì nhóm của máy **không** tự gắn sang tài khoản kia (có thể là máy dùng chung). Đang đăng nhập có nút "+ Thêm cách đăng nhập". Giới hạn: 2 người dùng 2 cách khác nhau trên 2 máy chưa từng chung nhóm nào thì app không đoán được là một người; khi đó họ tự thêm cách đăng nhập.
- **7.3 Nút và trình duyệt trong app:** thứ tự Zalo → Facebook → Google; mở từ Messenger / Facebook thì Facebook lên đầu (nhận theo user agent: `Zalo`, `Messenger` / `Orca-Android` / `FB_IAB/MESSENGER`, `FBAN` / `FBAV` / `FB_IAB`). Đang trong Zalo / Messenger mà bấm Google: không mở màn Google, hiện hướng dẫn "••• → Mở bằng trình duyệt" + nút **Sao chép link trang**. Nút chỉ là chữ + màu, không dùng logo của hãng.
- **Bảo mật:** khóa bí mật chỉ ở biến môi trường máy chủ; trình duyệt chỉ nhận đường dẫn đăng nhập. OAuth có `state` dùng 1 lần trong 10 phút (lưu băm). Zalo và Google dùng thêm PKCE S256, Facebook gửi `appsecret_proof`. Phiên đăng nhập là cookie **httpOnly** `smashpay_login` (`Path=/api`, `SameSite=Lax` vì quay về từ trang của nhà cung cấp, `Secure` khi https), 180 ngày tính từ lần dùng cuối. Bảng chỉ lưu băm của cookie. Mọi lệnh ghi cần header `X-SmashPay-App: 1`, nên form trang lạ không gửi được. Đường quay về `next` chỉ nhận đường dẫn trong trang (chặn `//trang-khác`). Bắt đầu đăng nhập giới hạn 30 lần / 10 phút / IP. Chỉ lấy **mã tài khoản + tên** (Zalo `id,name`; Facebook `public_profile`; Google `openid profile`), không lấy email / SĐT / danh bạ. Có nút **Xóa tài khoản**: xóa tên + mã tài khoản đã lưu, giữ nguyên nhóm, tiền, trận.
- **Thư viện:** không thêm. Gọi Zalo / Facebook / Google bằng `urllib` có sẵn của Python.
- **Tiêu chí:**
  - người chưa đăng nhập vẫn trả được tiền như nay ✅ (test + trình duyệt: công tắc bật, máy thành viên và máy host chưa đăng nhập vẫn xem buổi, không bị đẩy khỏi nhóm, không tự hiện popup);
  - hai cách đăng nhập được hỏi gộp, không tự tạo 2 tài khoản ✅ (cùng máy; giới hạn ghi ở trên);
  - nhóm cũ không mất chủ ✅;
  - **thử đủ 3 nút trong Zalo, Messenger, Chrome Android, Safari iPhone: ❌ chưa làm được.** Cần app đã đăng ký và điện thoại thật. Đã thử trên máy dev với nhà cung cấp giả: thứ tự nút theo 6 user agent, hướng dẫn Google trong Zalo, đăng nhập → gắn 3 nhóm, "máy mới" mở lại nhóm đúng vai trò + tên, bật công tắc → host chưa đăng nhập thành máy thành viên → đăng nhập lại có quyền host, đăng xuất / đăng nhập Google → hỏi gộp → gộp.
- **Thử:** `test_auth.py` (9 test, nhà cung cấp giả, không gọi mạng):
  - chỉ hiện nút của nhà cung cấp đã cấu hình, không lộ khóa;
  - cookie httpOnly, bảng không có cookie thô, đăng xuất;
  - `state` sai / dùng lại / `next` trang lạ / mã sai;
  - nhóm cũ giữ chủ, host đăng nhập lần đầu nhận nhóm, công tắc bật / tắt;
  - người chơi đổi máy giữ nhóm + tên;
  - hỏi gộp: đồng ý thì 1 tài khoản 2 cách, từ chối thì 2 tài khoản;
  - đồng host / bỏ quyền / gỡ máy theo tài khoản;
  - xóa tài khoản giữ nhóm.

**Việc của bạn: đăng ký app (miễn phí cả 3).**

Trước hết đặt biến môi trường `SMASHPAY_PUBLIC_URL` = địa chỉ trang thật. Đường quay về luôn là `<địa chỉ>/api/auth/<zalo|facebook|google>/callback`, phải khớp từng ký tự với ô "Callback / Redirect URI" ở mỗi nơi.

1. **Zalo** (làm trước): vào developers.zalo.me → Tạo ứng dụng → thêm sản phẩm **Đăng nhập (Social API)**. Điền Callback URL như trên, lấy **App ID** + **Khóa bí mật (Secret key)**, rồi kích hoạt ứng dụng. Zalo có thể đòi xác thực tên miền (thẻ meta hoặc tệp); khi đó nhờ phiên code thêm, giống thẻ Google đã có. Biến môi trường: `SMASHPAY_ZALO_APP_ID`, `SMASHPAY_ZALO_APP_SECRET`.
2. **Facebook**: vào developers.facebook.com → Create App → loại "Xác thực người dùng bằng Facebook Login". Điền Valid OAuth Redirect URIs như trên, lấy **App ID** + **App Secret**. Muốn chuyển sang chế độ **Live** (người ngoài đăng nhập được), Meta đòi **link Chính sách quyền riêng tư** và **hướng dẫn xóa dữ liệu**. App chưa có 2 trang này: bạn duyệt nội dung thì phiên code dựng trang tĩnh. Chỉ xin quyền `public_profile` nên thường không cần App Review, nhưng Meta có thể đòi xác minh doanh nghiệp. Biến môi trường: `SMASHPAY_FACEBOOK_APP_ID`, `SMASHPAY_FACEBOOK_APP_SECRET`.
3. **Google**: vào console.cloud.google.com → tạo dự án → OAuth consent screen (External, tên app, email hỗ trợ, link chính sách quyền riêng tư, **Authorized domain**) → Credentials → OAuth client ID loại **Web application**, Authorized redirect URI như trên. Biến môi trường: `SMASHPAY_GOOGLE_CLIENT_ID`, `SMASHPAY_GOOGLE_CLIENT_SECRET`.
   - **Rủi ro:** Google đòi khai báo tên miền gốc (`bot-keep.xyz`), mà tên miền đó là của Botkeep, bạn không xác minh được. Rất có thể phải gắn **tên miền riêng** trước (việc này đã ghi ở mục 2.22 cho Search Console). Trước khi có tên miền, Google chỉ dùng được ở chế độ Testing (≤ 100 tài khoản thử).

Sau khi điền biến môi trường, bấm Restart. Nút tự hiện theo nhà cung cấp đã đủ ID + khóa.

**Đề xuất bật đăng nhập cho host (câu hỏi mở của tài liệu):**
- Để công tắc **tắt** tới khi Zalo chạy thật trên điện thoại.
- Khi bật thì **không ép nhóm cũ**: nhóm mới phải đăng nhập khi tạo. Nhóm cũ tự chuyển khi host của nhóm đó đăng nhập lần đầu (thẻ "Giữ quyền host khi đổi máy" mời họ).
- Theo dõi bộ đếm sự kiện `login` (`start_*`, `open_*`, `restore_group`, `merge`), vài tuần sau mới cân nhắc nhắc mạnh hơn.
- Ép nhóm cũ ngay có rủi ro: host chưa quen thì kẹt giữa buổi đánh, trong khi mã chủ đã đủ làm đường khôi phục.

**Chưa làm:**
- Trang đăng ký công khai (đăng ký buổi, giải mở, sổ quỹ link) vẫn nhận máy bằng `smashpay.signupDevice`, nên đổi máy thì chưa thấy lại "đăng ký của bạn".
- Trang Chính sách quyền riêng tư / hướng dẫn xóa dữ liệu (chờ bạn duyệt nội dung).
- Đăng nhập bằng số điện thoại / email.

### Đợt 8 bước đầu: quỹ chung và khoản chi riêng đang lưu ra sao (đọc code 13/12)

| Câu hỏi | Code hiện có |
|---|---|
| Quỹ chung lưu theo nhóm hay từng người? | **Đã theo từng người.** Mỗi dòng `fund_entries` là một số tiền có dấu, gắn `member_id`: nộp (+), rút (−), trừ quỹ cho buổi (mỗi người phần `net` của buổi). Dòng `member_id` NULL là tiền mặt thủ quỹ ứng ra. Tiền quỹ luôn bằng tổng số dư (đã có test). Đã có cảnh báo quỹ sắp cạn, số nên nộp từng người, nhắc nộp 2 tầng kèm VietQR đúng số, Sổ quỹ 1 link (mỗi máy chỉ thấy phần mình). |
| Khoản chi gắn được cho riêng một người chưa? | **Đã có.** Khoản chi loại "theo món" (`split_type = itemized`) có nhiều món (`expense_items`), mỗi món chọn người dùng riêng (`expense_item_participants`) và cách tính "mỗi người X" hoặc "chia tổng". Nước / bánh mặc định là theo món. Ngoài ra còn có "người trả hộ" (`session_participants.payer_member_id`) và giá khách vãng lai. |

Vì vậy 8.1 và 8.2 chỉ làm **phần còn thiếu**, không dựng lại sổ quỹ hay cách chia.

### Đợt 8.1 Số dư riêng trong quỹ chung: phần còn thiếu xong (chưa deploy)

- **Đã có, bỏ qua:** số dư từng người, nộp quỹ, trừ quỹ cuối buổi, nhắc nộp kèm VietQR đúng số thiếu, tổng số dư = tiền quỹ.
- **Mới — mỗi người chỉ thấy số dư của mình:** trước đây máy nào trong nhóm cũng thấy số dư của cả nhóm. Giờ chỉ **máy host** và **máy của thủ quỹ** thấy hết. Máy thành viên thấy tiền quỹ chung, và chọn tên 1 lần ("Bạn là ai trong nhóm?"). Từ đó máy chỉ thấy số dư, lịch sử, số nên nộp của mình, kèm nút "Nộp quỹ bằng mã QR" (mở Sổ quỹ link). Luật giống Sổ quỹ link: mỗi máy 1 tên, mỗi tên 1 máy, chọn nhầm thì thủ quỹ bấm "Mở lại". App và Sổ quỹ link dùng chung khóa máy, nên chọn ở đâu thì nơi kia cũng nhận ra.
- **Mới — chuyển dư / chuyển thiếu:** ở lượt chuyển khoản **cho thủ quỹ** có "Nhận số khác?". Nhập số thủ quỹ thật sự nhận, rồi bấm "Đã nhận":
  - dư thì phần dư thành số dư quỹ của người đó cho buổi sau (dòng "Chuyển dư · Cầu tối 11/12");
  - thiếu thì ghi âm quỹ (dòng "Chuyển thiếu …"), không bắt chuyển lại tiền lẻ;
  - bỏ đánh dấu thì dòng đó tự mất; sửa lại số thì dòng cũ được thay.

  Lượt chuyển cho người không phải thủ quỹ thì không ghi chênh (400), vì tiền không vào quỹ.
- **Tiêu chí:** tổng số dư luôn bằng tiền quỹ ✅ (test sau mỗi lần dư / thiếu / bỏ đánh dấu). Nhóm đang có quỹ không lệch số ✅ (không đổi dòng cũ, chỉ thêm cột `fund_entries.settlement_id`). Mỗi người chỉ thấy của mình, host thấy hết ✅.
- **Thử:** `test_fund_private.py` (2 test) và trình duyệt: máy thành viên thấy "Bạn là ai", chọn Khoa thì chỉ thấy "+50.000đ"; host vẫn thấy 10 người.
- **Chưa làm:** SePay báo tiền về **nhiều hơn** số cần trả thì vẫn chỉ đánh dấu, phần dư chưa tự vào quỹ (cần thử với tiền thật).

### Đợt 8.2 Món riêng từng người: phần còn thiếu xong (chưa deploy)

- **Đã có, bỏ qua:** khoản chi "theo món". Mỗi món chọn người dùng, tính "mỗi người X" (người uống loại mắc hơn thì món đó giá cao hơn) hoặc "chia tổng". Tiền sân và tiền cầu vẫn chia chung.
- **Mới — món hay dùng có giá lưu sẵn:**
  - Host điền 1 món rồi bấm ☆ là lưu giá. Lần sau mở khoản chi theo món thì có hàng chip "Món hay dùng: + Nước suối · 10k, + Revive · 15k, + Thuê vợt · 30k".
  - Chạm 1 chip, rồi chạm tên người dùng, là xong 1 món riêng. Chip điền vào dòng trống sẵn có, không thêm dòng thừa.
  - Host bỏ món bằng ×. Tối đa 20 món / nhóm. Mọi máy trong nhóm dùng được chip, chỉ host sửa danh sách.
  - Bảng mới `item_presets`, API `GET/PUT /api/item-presets` (`api/routes_items.py`). Giá chỉ là gợi ý điền sẵn, sửa được ngay trong dòng.
- **Tiêu chí:**
  - tổng tiền mọi người bằng tổng chi phí buổi ✅ (test: sân 200k chia 4 + nước 10k × 2 + Revive 17k + thuê vợt 30k → 60k / 60k / 67k / 80k, tổng 267k);
  - buổi không có món riêng chia như cũ ✅ (không đổi máy tính tiền).
- **Thử:** `test_item_presets.py`; trình duyệt 375px: chạm "Revive" rồi "Hà" ra "15.000đ/người × 1 người".

### Đợt 8.3 Chia tiền cầu theo số trận: xong (chưa deploy)

- **Cách làm:**
  - Trong buổi có tiền cầu, dưới hộp Kho cầu có công tắc **"Tiền cầu chia theo số trận"** (mặc định tắt, từng buổi). Bật thì mọi khoản chi loại cầu, kiểu chia đều, được chia theo số trận mỗi người đã đánh. Tiền sân, nước, gửi xe vẫn như cũ.
  - Số trận lấy từ các trận **đã lưu** của nhóm trong ngày của buổi (Bảng điểm, Nhập trận, Giải mini — đúng số liệu của 5.2). Không lưu riêng: tính lại mỗi lần mở buổi, nên lưu thêm trận hay hoàn tác trận là tiền tự đổi.
  - Hộp hiện "An 3 trận · Bình 3 trận · …". Chưa có trận nào thì vẫn chia đều, có ghi chú. Chia theo tỷ lệ số trận, phần lẻ đồng cho người có phần dư lớn nhất, nên tổng khớp từng đồng.
- **Cách hiểu "American split":** Qcourt không giải thích, nên bản này hiểu là "mỗi trận dùng cầu như nhau, ai đánh nhiều trận dùng nhiều cầu hơn". Một trận đánh đôi tính 1 trận cho cả 4 người. Nếu bạn muốn trận đơn tính nhẹ hơn (2 người dùng chung cầu), cần đổi trọng số.
- **Tiêu chí:**
  - tắt thì chia như cũ ✅;
  - người không đánh trận nào không trả tiền cầu ✅;
  - tổng tiền cầu chia ra khớp chi phí cầu ✅ (test: 100k cho An 3 · Bình 3 · Chi 2 · Dũng 2 · Em 0 → 30k / 30k / 20k / 20k / 0).
- **Thử:** `test_shuttle_split.py` (chạy được cả `unittest`); trình duyệt: bật trên buổi chưa lưu trận thì hiện ghi chú, tiền cầu vẫn chia đều.

### Đợt 8.4 Giữ cặp và tách người khi chia cặp: xong (chưa deploy)

- **Cách làm:** popup Chia cặp có mục gập **"Ghim cặp / tách người"**. Host chọn 2 người rồi bấm **Luôn chung đội** hoặc **Không chung đội**.
  - Luật lưu ở máy chủ theo nhóm, dùng mãi tới khi bỏ (×). Mọi máy trong nhóm xếp lượt đều theo luật, máy thành viên chỉ xem.
  - Bộ chia cặp (`pairing.plan_round`, thêm `together` / `apart`):
    - cặp ghim **cùng lên sân hoặc cùng chờ** (coi như 1 khối 2 người khi chọn ai đánh) và luôn là đồng đội;
    - cặp tách không bao giờ chung đội, vẫn có thể là đối thủ;
    - xếp sân theo điểm như cũ. Sân nào không tách được thì app đổi người đơn lẻ với sân khác.
  - Chỉ áp cho đánh đôi. Tối đa 30 luật. Một người chỉ ghim được với 1 người (ghim thêm → 409).
- **Tiêu chí:**
  - ràng buộc luôn được giữ ✅ (test 200 buổi ngẫu nhiên 4–20 người, mỗi buổi có ghim + tách, kèm xếp lại ngẫu nhiên);
  - không thỏa được thì app báo, không treo ✅. Dòng vàng dưới kết quả, VD "Sân 1 (…): không tách được hết các cặp “không chung đội”", hoặc "vừa ghim chung đội vừa tách — bỏ qua cả hai".
  - Khi hết cách thì **giữ cặp ghim trước**, chỉ báo phần tách. Thuật toán chỉ đổi 1 lượt mỗi sân, không vét cạn, nên luôn xong ngay.
- **Thử:** `test_pairing_rules.py` (chạy được cả `unittest`); trình duyệt: ghim Hà – Khoa → xếp 8 người 2 sân ra "Hà + Khoa vs Minh + Tuấn".

### Đợt 8.5 Hàng chờ chung trên mọi máy, "Đến lượt bạn": xong, kể cả thông báo đẩy khi tắt app (14/12/2026, chưa deploy)

- **Trước đây:** hàng chờ 5.2 (ai có mặt, lượt, số trận, sân đang đánh) chỉ nằm trên máy người bấm Chia cặp.
- **Giờ:**
  - Nhóm có 1 **bảng tối nay** ở máy chủ (`pairing_boards`, `GET/PUT /api/pairing-board`). Máy nào trong nhóm cũng chạy được lượt như trước; mỗi lần chốt / đổi, app gửi bảng kèm số phiên bản đã thấy. Hai máy đổi cùng lúc thì máy sau nhận 409 kèm bảng mới, tự vẽ lại và báo "Máy khác vừa đổi hàng chờ". Không ghi đè mù.
  - Máy đang mở tab Trên sân hoặc popup Chia cặp đọc lại 4 giây / lần; tab khác 20 giây / lần; máy ẩn (khóa màn hình) không đọc.
  - Bảng chỉ cho hôm nay theo giờ VN. Hôm sau đọc ra trống. Máy đã chạy lượt từ trước bản này thì tự đưa bảng của mình lên lần đầu.
- **"Đến lượt bạn":** khi lượt được chốt có tên mà máy đã chọn ở "Bạn là ai", máy đang mở app hiện "🏸 Đến lượt bạn lên Sân 2!" và rung nhẹ, mỗi lượt 1 lần.
- **Thông báo đẩy khi máy không mở app:** đã làm ngày 14/12/2026 sau khi chủ dự án duyệt `pywebpush` + khóa VAPID — xem mục "14/12/2026" cuối tài liệu.
- **Tiêu chí:**
  - hai máy thấy cùng thứ tự trong vài giây ✅ (trình duyệt: máy thứ hai chốt lượt 4, máy host thấy sau ~5 giây, có thông báo "Đến lượt bạn");
  - không gửi thông báo cho người chưa cho phép ✅ (chưa gửi thông báo đẩy nào; báo trong app chỉ hiện khi đang mở).
- **Thử:** `test_pairing_board.py` (2 máy, 409 + bảng mới, quá lớn → 413, tách nhóm, bảng hôm qua đọc ra trống).

### Đợt 8.6 Điểm danh bằng QR tại sân: xong (chưa deploy)

- **Host:** mở buổi → **Thêm… → Điểm danh QR tại sân** → mã QR to trên màn hình.
  - Popup có khung giờ mã dùng được, số người đã điểm danh + giờ quét (tự cập nhật 5 giây / lần), "Copy link" và "Đổi mã" (mã cũ chết ngay).
  - Form **Tạo / Sửa buổi** có thêm ô **Giờ bắt đầu / Giờ kết thúc** (tùy chọn). Buổi tạo từ phiếu đăng ký tự lấy giờ của phiếu.
- **Người chơi:** quét bằng camera điện thoại → trang `/?diemdanh=<mã>` (không cần vào nhóm):
  - chạm tên mình (người trong buổi lên trước, thành viên khác gập lại), hoặc gõ tên mới → thành khách vãng lai của nhóm (tối đa 20 tên mới / buổi);
  - xong hiện "Đã điểm danh: Lan · lúc 19:05".
- **Dùng cho:**
  - **chia tiền:** người điểm danh tự vào buổi và vào các khoản "chia đều" đang chia cho cả buổi, nên tổng tiền không đổi;
  - **sổ tin cậy (4.2):** phiếu đăng ký hiện "✓ điểm danh" cạnh tên, ẩn nút "Vắng?" cho người đó, API trả 409 nếu vẫn ghi vắng;
  - **tích cầu (4.5):** người điểm danh là người trong buổi nên tự tính vào luật ≥ 4 người. Không đổi luật tích cầu.
  - Đề xuất khi bật đổi điểm lấy cầu thật: có thể đòi ≥ 4 người **điểm danh QR** để chống khai khống. Chưa làm, chờ bạn quyết.
- **Host vẫn sửa tay:** bỏ ai khỏi buổi ở Sửa buổi thì điểm danh của người đó cũng mất; quét lại thì vào lại.
- **Mã QR:** app tự vẽ (`qr.py`, Python thuần, không thêm thư viện).
  - `test_qr.py` so từng ô với thư viện chuẩn `qrcode` (10 cỡ × 8 kiểu mặt nạ) và đọc ngược bằng ZXing.
  - Hai thư viện này chỉ dùng trong test, test tự bỏ qua nếu máy không có. Thử thêm bằng OpenCV: đọc đúng.
- **Tiêu chí:**
  - mã chỉ dùng được trong khung giờ buổi ✅. Có giờ: từ 1 tiếng trước giờ bắt đầu tới 1 tiếng sau giờ kết thúc (không ghi giờ kết thúc thì bắt đầu + 3 tiếng; qua nửa đêm vẫn đúng). Không ghi giờ: cả ngày chơi tới 02:00 hôm sau. Ngoài giờ → 403 và trang không hiện danh sách tên.
  - quét hai lần không tính hai lần ✅. Một máy chỉ điểm danh 1 tên / buổi (quét lại trả "đã điểm danh"); một tên chỉ 1 lần (máy khác chọn tên đó → 409).
- **Riêng tư:** trang quét chỉ có tên (không số tiền, không SĐT); mã máy lưu dạng băm `sha256(...)[:16]`. Giới hạn 120 lần / 10 phút / IP (cả sân chung wifi).
- **Rủi ro:** ai có ảnh mã QR có thể điểm danh từ xa trong khung giờ. Host thấy tên lạ trong danh sách thì bỏ ở Sửa buổi và bấm Đổi mã.
- **Thử:** `test_checkin.py` (khung giờ, quét trước giờ / trong giờ / sau giờ, quét 2 lần, tên mới, chia lại tiền sân, đổi mã, host bỏ người, tách nhóm, sổ tin cậy chặn ghi vắng), `test_qr.py`. Trình duyệt: mở mã, quét tên Minh → tiền sân 240k chia lại 4 × 60k, quét lại → "đã điểm danh".

### Đợt 8.7 Nhật ký sửa tiền và khóa buổi cũ: xong (chưa deploy)

- **Nhật ký:** mở buổi → **Thêm… → Nhật ký sửa tiền** (hoặc "Xem nhật ký" ở dải khóa). Hai chip: **Buổi này** / **Cả nhóm** (100 dòng mới nhất, kể cả buổi đã xóa và nộp / rút quỹ). Mọi máy trong nhóm đều xem được.
  - Mỗi dòng: **ai sửa** (tên máy + host / thành viên; tiền về qua SePay ghi "Tự động (SePay)"; điểm danh QR ghi "Lan (điểm danh QR)"), **lúc nào** (giờ VN), **từ bao nhiêu thành bao nhiêu**. VD "“Tiền sân”: 300.000đ → 360.000đ", "Thêm người: Chi", "✓ Đã trả: Bình → An 100.000đ", "Bình → An đã trả 100.000đ, nay số tiền thành 120.000đ — cần đánh dấu lại".
- **Cách chắc chắn không sót:** mỗi buổi lưu một "ảnh chụp" những gì quyết định tiền (khoản chi, người ứng, người trong buổi, giá khách, cọc, thẻ buổi, số trận chia cầu, lượt đã trả) trong bảng `money_snapshots`. Mỗi lần app tính lại buổi (sau mọi lệnh sửa **và** mỗi lần mở buổi), app so với ảnh chụp; khác thì ghi nhật ký rồi chụp lại.
  - Lệnh sửa nào quên ghi tên người sửa thì vẫn bị bắt ở lần mở buổi kế tiếp, ghi "Tự tính lại". Test sửa thẳng DB rồi mở buổi để kiểm.
  - Ảnh chụp đầu tiên của buổi (buổi cũ lần đầu mở sau khi deploy) chỉ làm mốc, không ghi dòng nào. Nhật ký bắt đầu từ lúc deploy, không dựng lại quá khứ.
  - Xóa buổi: ghi 1 dòng "Xóa buổi (tổng chi …, N người)" vẫn giữ sau khi buổi mất. Nộp / rút quỹ bằng tay và xóa khoản nộp / rút cũng ghi.
- **Khóa buổi cũ:** buổi khóa sau **7 ngày**, tính từ ngày muộn hơn giữa ngày đánh và ngày nhập (buổi nhập muộn vẫn có 7 ngày để điền).
  - Khóa thì API trả **423** cho: sửa buổi (tên, ngày, người, giá khách, giờ), người trả kèm, chia cầu theo trận, dùng cầu kho, thêm / sửa / xóa khoản chi, bỏ khoản cọc, trừ / không trừ thẻ buổi, **xóa buổi**.
  - **Vẫn cho:** đánh dấu đã trả / bỏ đánh dấu, trả qua link, SePay, trừ quỹ cho buổi. Nợ cũ hay được trả muộn; khóa chỗ này thì người ta không ghi nhận được tiền. Mọi thay đổi này đều vào nhật ký. Nếu bạn muốn khóa cả việc này thì nói, sửa 1 chỗ.
  - Khi khóa, số liệu app tự suy ra từ chỗ khác được đóng băng theo ảnh chụp: thẻ 10 buổi dùng ở buổi đó, số trận để chia cầu, giới tính khách (giá nữ). Nhờ vậy nhập thêm trận cho ngày cũ hay tạo thẻ lùi ngày không làm đổi tiền buổi đã khóa (có test).
  - **Mở khóa:** dải trên buổi "Buổi đã khóa…" → host bấm **Mở khóa để sửa** → ghi lý do (bắt buộc, cả nhóm thấy) → mở **24 giờ** (`POST /api/sessions/{id}/unlock`, `sessions.unlocked_until` / `unlock_reason`). Máy thành viên chỉ thấy dải khóa + "Xem nhật ký". Buổi chưa khóa mà bấm mở → 409.
  - Không dùng trigger SQLite: lúc khởi động app tự dọn người thừa trong khoản chi và mỗi lần mở buổi app đồng bộ lượt chuyển, trigger sẽ chặn nhầm các việc này.
- **Tiêu chí:**
  - không có cách sửa tiền nào bỏ qua nhật ký ✅ (ghi theo ảnh chụp ở chỗ tính tiền chung, cả đường sửa thẳng DB cũng bị ghi khi mở buổi);
  - buổi đã khóa không sửa được qua API ✅ (test gọi đủ 10 đường sửa → 423, tổng tiền giữ nguyên).
- **Thử:** `test_money_log.py` (4 test: ghi ai / từ → thành, thành viên xem được, sửa ngoài luồng vẫn bị ghi, mở lại không thêm dòng, xóa buổi giữ dòng, tách nhóm; khóa 10 đường sửa, đánh dấu đã trả vẫn được, mở khóa chỉ host + có lý do; buổi nhập muộn, trận nhập sau không đổi buổi đã khóa; nộp / xóa quỹ). Trình duyệt: buổi 4/12 hiện "Buổi đã khóa", thêm khoản chi → báo khóa, mở khóa với lý do → thêm "Nước" 40k → nhật ký hiện đủ dòng.

### Đợt 8.8 Trình khách theo số đông: xong (chưa deploy)

- **Người chơi:** mở buổi (từ ngày đánh tới 14 ngày sau) → hộp **"Trình của khách hôm nay"** dưới "Tối nay có gì". Chỉ hiện khi buổi có khách vãng lai.
  - Máy chưa chọn tên (hoặc tên không có trong buổi) → chọn tên mình trước (dùng chung "Bạn là ai" của máy, `smashpay.me`).
  - Mỗi khách: trình đang hiện + nguồn ("theo số đông · 5 lượt" / "host ghi" / "tự khai" / "chưa rõ") và 3 nút **Đúng trình / Cao hơn / Thấp hơn**. Khách chưa có trình thì chọn thẳng 1 mức (Y … K).
  - Bấm lại để đổi ý; vẫn chỉ tính 1 lượt.
- **Trình hiển thị lấy theo số đông:** mỗi lượt bấm được hiểu thành 1 mức (mức đang hiện, trên 1 bậc hoặc dưới 1 bậc). Đủ **3 lượt** trở lên (trong 365 ngày) thì trình hiện = mức được nhiều lượt nhất (hòa thì lấy mức gần lượt giữa nhất). Chưa đủ thì vẫn hiện trình host ghi / tự khai, có ghi rõ nguồn.
  - Dùng ở: hộp trong buổi, **Sổ khách** của host ("số đông · 3 lượt (tự khai TB)"), danh sách người ghi tên trên phiếu của nhóm (`level` = số đông, `self_level` = tự khai, nhãn "lệch trình" tính theo số đông).
- **Tin Tìm kèo hiện số buổi host tổ chức đúng hẹn:** đã có từ 5.5 ("Đúng hẹn x/y" = lịch 180 ngày qua thành buổi chơi). Không làm lại.
- **Tiêu chí:**
  - một người chỉ đánh giá một lần mỗi buổi ✅: khóa chính (buổi, khách, người chấm). Thêm: một máy chỉ chấm thay 1 người (409 "mỗi người một máy nhé"), tên đã chấm từ máy khác → 409. Chỉ người có trong buổi mới chấm, không tự chấm mình.
  - không hiện ai đánh giá ai ✅: API chỉ trả số lượt và câu trả lời của chính máy đó. Máy lưu dạng băm, không lưu mã máy thô. Không có màn nào liệt kê người chấm, kể cả host.
- **Thử:** `test_guest_levels.py` (2 unittest phép tính + 2 test API: 1 người 1 lượt, 1 máy 1 người, đổi ý vẫn 1 lượt, 2 lượt chưa đổi trình / 3 lượt đổi, sổ khách + phiếu đăng ký theo số đông, host không thấy ai chấm, tách nhóm, mở từ ngày đánh tới 14 ngày sau). Trình duyệt: buổi có 4 khách → chọn tên Hà → bấm "Cao hơn" cho Ngọc → "1 người đã đánh giá buổi này · bạn đã chọn".

### Đợt 8.9 Chỉnh nhỏ cho mục đã có: xong (chưa deploy)

- **Sổ độ tin cậy (4.2): hủy muộn tự hết hạn sau 30 ngày** ✅ (`LATE_CANCEL_DAYS = 30`).
  - ~~Vắng không báo vẫn tính 90 ngày~~ → từ 14/12/2026 (chủ dự án đồng ý) vắng không báo cũng tự hết sau 30 ngày. Hủy sớm vẫn 90 ngày.
  - Ảnh hưởng tới mọi nơi dùng sổ: nhãn trên phiếu, "Mời lại được" ở Sổ khách, luật "chỉ người hủy muộn / vắng từ N lần mới phải cọc". Chữ trên giao diện đã đổi theo.
- **Duyệt đăng ký: người quen tự vào, người lạ host duyệt** ✅. Áp dụng cho **Tìm kèo (5.5)**, nơi duy nhất có bước duyệt; phiếu đăng ký thường vẫn ghi tên thẳng như cũ.
  - Người quen = **cùng máy** đã từng ghi tên đó trên phiếu của nhóm + tên đó đã chơi **≥ 3 buổi** với nhóm + **không có** hủy muộn / vắng (30 ngày).
  - Chỉ gõ trùng tên từ máy khác thì vẫn chờ duyệt (test có).
  - Host thấy "tự nhận (người quen, không lỗi hẹn)" trong mục Đã trả lời. Người xin thấy "Nhóm biết bạn rồi — đã có chỗ luôn!".
- **Thẻ 10 buổi (5.4): nhắc gia hạn khi còn 2 lượt** — đã có từ lúc làm 5.4 (`RENEW_WHEN_LEFT = 2`, nút "Nhắc gia hạn"). Bỏ qua.
- **Tìm kèo (5.5): bộ lọc + giới hạn tin đăng** ✅
  - **Còn chỗ:** danh sách vốn đã ẩn tin hết chỗ. Thêm "Còn ≥ 2 chỗ" / "Còn ≥ 4 chỗ" cho ai đi cùng bạn.
  - **Ngày:** hôm nay … 7 ngày tới. **Giá:** ≤ 50k / 70k / 100k (giá khách).
  - **Gần tôi:** app **không có tọa độ sân** (sân chỉ là chữ), nên "Gần tôi" = khu vực bạn gõ 1 lần (VD "Thủ Đức"), lưu trên máy, so với tên sân / tiêu đề tin (không dấu). App không hỏi vị trí điện thoại.
    - Đề xuất về sau: host ghim sân trên bản đồ 1 lần, máy người xem tự tính khoảng cách, không gửi vị trí lên máy chủ.
  - **Giới hạn:** mỗi nhóm đăng tối đa **3 tin mới / ngày** (429). Cột `signups.keo_listed_at`.
- **Đăng nhập (Đợt 7): giữ phiên lâu + thử khôi phục** ✅. Có sửa **1 lỗi thật:**
  - Máy chủ tự gia hạn phiên 180 ngày mỗi lần dùng, nhưng cookie trên điện thoại vẫn hết hạn đúng 180 ngày sau lần đăng nhập đầu. Người dùng đều đặn vẫn bị đăng xuất.
  - Nay cookie được gửi lại với 180 ngày mới mỗi lần phiên được gia hạn (tối đa 1 lần / giờ; `refresh_login_cookie` + middleware trong `main.py`).
  - App không có mật khẩu / OTP: đăng nhập qua Zalo / Facebook / Google, nên không có bước "lấy lại mật khẩu" để hỏng. Khôi phục = đăng nhập lại cùng cách trên máy mới → mở lại nhóm (test sẵn có `test_player_keeps_name_and_groups_on_a_new_phone`).
  - Test mới: cookie được gia hạn khi dùng; phiên hết hạn thì đăng xuất gọn và đăng nhập lại ra đúng tài khoản cũ.
- **Thử:** `test_tweaks_89.py` (bộ lọc, hủy muộn 40 ngày không tính / vắng 40 ngày vẫn tính, người quen tự vào, người lạ / mượn tên / có lỗi hẹn phải chờ, bộ lọc qua API, 3 tin / ngày), `test_auth.py::test_using_the_app_keeps_the_phone_logged_in`. Trình duyệt: Khám phá → Tìm kèo → "Gần tôi" gõ "Phú Thọ" → chỉ còn tin ở sân Phú Thọ.

### Đợt 8.10 Bảy cải tiến ngày 13/12: xong (chưa deploy)

Đọc code trước: 3 mục đã có, bỏ qua — **Kho cầu tự trừ khi chốt buổi** (Kho cầu mục 2.24: nhập số quả của buổi → tự tạo khoản cầu, trừ ống cũ trước, dùng quá kho bị chặn 400 nên **tồn kho không âm**), **Xuất Excel giữ dấu tiếng Việt** (mọi CSV có BOM UTF-8 từ trước), và phần "nhắc gia hạn thẻ 10 buổi" ở 8.9.

- **Tự xác nhận đã trả qua SePay: để tắt sẵn** ✅ — công tắc mới `features.autopay` (trang quản trị → Cài đặt → Tính năng đang tắt), **mặc định tắt**.
  - Thực tế khác mô tả: SePay **không** chỉ dùng cho PRO. Mục 2.30 đã cho mọi nhóm tự kết nối từ 12/12 (công tắc `pro.autopay_pro_only` mặc định tắt). Nay thêm công tắc của chủ web đứng trước.
  - **Tắt:** thẻ "Tự đánh dấu khi tiền về" ẩn, nhóm mới không kết nối được (403), QR không có mã `SP…`, luồng trả tiền như cũ (bấm "Đã trả"). Nhóm **đã** kết nối trước đó vẫn chạy (không làm hỏng việc người ta đã cài).
  - **Một khoản tiền về chỉ đánh dấu một người:** mỗi mã `SP…` gắn với 1 lượt chuyển / 1 người; chống trùng theo (kết nối, mã giao dịch SePay) — có sẵn từ 2.30, test sẵn có.
  - **Chi phí:** SmashPay không trả gì (mỗi host dùng tài khoản SePay của chính họ, app chỉ nhận webhook). Phía host, theo trang bảng giá SePay (tra 13/12/2026): gói **Miễn phí 50 giao dịch / tháng** có webhook; các gói trả phí ghi khác nhau giữa các nguồn (khoảng 84.000–120.000đ / tháng cho ~180 giao dịch), gói rẻ không giới hạn thì **không có webhook** nên không dùng được — host nên xem thẳng sepay.vn/bang-gia.html. SePay có thể đếm **mọi** tiền vào tài khoản đã liên kết (không chỉ khoản có mã), nên khuyên dùng tài khoản riêng cho tiền cầu.
  - **Mỗi host tự nối (việc của host, app không làm hộ):** (1) mở tài khoản trên my.sepay.vn và tự chấp nhận điều khoản của SePay; (2) tự liên kết tài khoản ngân hàng nhận tiền trong SePay — app không bao giờ hỏi mật khẩu ngân hàng; (3) trong SePay: cấu hình mã thanh toán tiền tố `SP` + 8 số; WebHooks → sự kiện "Có tiền vào", bật "Bỏ qua nếu không có Code thanh toán", chứng thực **API Key**, kiểu JSON, dán link webhook + API Key app đưa ở thẻ "Tự đánh dấu khi tiền về"; (4) chuyển thử 2.000đ → thẻ hiện "Đã nhận tín hiệu".
- **Đăng ký kèm người đi cùng** ✅ — trang đăng ký có "Đi cùng bạn bè? − 0 +" (tối đa 3).
  - Mỗi bạn **1 chỗ**, xếp ngay sau người đăng ký (hết chỗ thì bạn vào hàng chờ); tên để trống = "Bạn của Hoa", trùng tên thì thêm số.
  - Danh sách ghi "Tuấn · đi cùng Hoa". Cùng máy nên tự rút được từng bạn; người đăng ký nhường chỗ thì bạn đi cùng cũng rời (hỏi trước).
  - **Tiền:** "Tạo buổi chơi từ danh sách" ghi bạn đi cùng là khách, **Hoa trả thay** (dùng chuỗi trả chung sẵn có): Hoa chuyển 1 lượt gồm phần mình + phần các bạn. Cọc của bạn đi cùng cũng tính vào Hoa.
  - Sổ tin cậy chỉ ghi người đăng ký (bạn đi cùng không có tên thật để ghi).
- **Nhãn trình cạnh Elo** ✅ — bảng Elo và hồ sơ hiện "~TB+" cạnh điểm, chỉ sau 5 trận (trước đó là "Mới").
  - **Mốc đề xuất:** Elo trong app là **tương đối trong nhóm** (ai cũng bắt đầu 1000), nên 1000 = **trình chuẩn của nhóm**, mỗi **100 điểm** lên / xuống 1 bậc (hơn 100 điểm ≈ thắng 64% số trận, gần với "hơn nửa trình"). Với trình chuẩn TB: Y < 850 · TBY 850–949 · TB 950–1049 · TB+ 1050–1149 · TBK 1150–1249 · K ≥ 1250.
  - Trình chuẩn: host chọn ở cuối bảng Elo; chưa chọn thì lấy giữa khoảng trình của phiếu đăng ký gần nhất; không có thì TB. Một con số Elo không thể ra trình tuyệt đối giữa các nhóm — đổi bước ở `guest_levels.LEVEL_STEP`.
- **Giá sân theo khung giờ** ✅ — trong "Tính giá mỗi người" có mục "Giá sân theo khung giờ" (host lưu 1 lần cho nhóm): giá giờ thường, giờ vàng, khung giờ vàng (qua nửa đêm được), "Thứ 7, Chủ nhật giờ vàng cả ngày".
  - Máy tính thêm ô Ngày + Bắt đầu lúc, tính sân **theo từng phút** trong mỗi khung ("1 giờ thường + 1 giờ vàng"); thiếu giờ bắt đầu thì dùng giá thường và ghi rõ, không đoán.
  - **Lịch lặp:** phiếu đã lấy giá từ máy tính giữ lại số liệu; tuần sau app tính lại giá theo giá sân đang lưu (VD sân tăng giá giờ vàng). Phiếu tự gõ giá thì giữ nguyên.
- **Tổng giờ chơi trong Nhìn lại** ✅ — ô "x giờ trên sân", mục "Giờ trên sân" theo tuần (Nhìn lại tháng) / theo tháng (Tổng kết năm), giờ của từng người trong "Chăm đi nhất", dòng ⏱️ trong tin Zalo.
  - **Chỉ** buổi có cả giờ bắt đầu và giờ kết thúc (15 phút – 8 giờ; kết thúc trước bắt đầu = qua nửa đêm). Buổi thiếu giờ ghi "N buổi chưa ghi giờ kết thúc nên chưa tính", không đoán.
  - Lưu ý: buổi tạo từ phiếu đăng ký chỉ có giờ bắt đầu (phiếu không có giờ kết thúc), nên host cần điền giờ kết thúc ở Sửa buổi.
- **Thử:** `test_improvements_810.py` (người đi cùng: chỗ, hàng chờ, tên tự đặt, rút từng bạn, nhường chỗ kéo theo bạn, không ghi sổ, Hoa trả thay 300.000đ; giờ vàng: tách khung, qua nửa đêm, cuối tuần, không giờ = giá thường; lịch lặp lấy giá mới, phiếu giá tay giữ nguyên; thành viên không sửa giá sân), `test_autopay_api.py::test_switch_off_blocks_new_links_but_connected_groups_keep_working`, `test_guest_levels.py` (mốc trình + trình chuẩn), `test_recap.py::test_play_hours_only_from_a_start_and_an_end`.

### Đợt 9 Thi đua giữa các nhóm: xong, **để tắt** cùng công tắc `features.open_discovery` (chưa deploy)

Đọc code trước: chưa có gì giống (Elo chỉ trong nhóm; Tìm kèo là tin lịch, không xếp hạng). Dùng lại: công tắc `open_discovery` của Tìm kèo, luật "buổi thật ≥ 4 người" của Tích cầu, luật "trả đúng hẹn = trong 3 ngày" của Sổ khách.

- **Chỗ:** Khám phá → mục **Thi đua**, ngay sau Giải đấu. Công tắc tắt thì mục này ẩn và mọi API trả 403.
- **Không so trình:** không dùng Elo ở đâu cả.
- **Cách cộng điểm (đề xuất, 100 điểm/tháng):**
  - **Buổi chơi 40:** buổi có từ 4 người và có chi tiền; mỗi ngày tính 1 buổi, tối đa 3 buổi/tuần, đủ 12 buổi là đủ điểm (40 × buổi / 12). Chặn trần để đánh dày hơn 3 buổi/tuần không lợi gì.
  - **Đi đều 30:** tỉ lệ thành viên cố định đi ít nhất nửa số buổi (tính từ ngày vào nhóm; người vào sau buổi cuối không tính).
  - **Trả đúng hạn 30:** tỉ lệ lượt chuyển khoản được đánh dấu đã trả trong 3 ngày sau buổi; lượt chưa trả của 2 ngày gần nhất chưa tính là tới hạn.
  - "Chia theo số thành viên": hai chỉ số sau là **tỉ lệ** nên nhóm 6 người và nhóm 30 người ngang nhau. Số buổi không phụ thuộc số người nên không chia.
  - Bằng điểm: xét tỉ lệ trả đúng hạn, rồi số buổi; vẫn bằng thì cùng hạng.
- **Thiếu dữ liệu thì không xếp:** dưới 2 buổi, dưới 4 thành viên cố định, hoặc dưới 3 lượt chuyển khoản tới hạn. Thẻ nhóm ghi rõ thiếu gì.
- **Nhóm tự bật:** chủ nhóm bấm "Cho nhóm lên bảng chung" (`PUT /api/league/join`), rời lúc nào cũng được. Bảng chung (`GET /api/league`, công khai) chỉ có **tên nhóm + số tổng** (số buổi, % đi đều, % trả đúng hạn, số thành viên cố định); không tên người, không id nhóm (mỗi dòng có mã băm để tô dòng của mình).
- **Nhóm không bật** vẫn thấy điểm của mình và "Nếu lên bảng: khoảng hạng 3/6", chỉ máy trong nhóm thấy (`GET /api/league/mine`).
- **Làm mới mỗi tháng** theo giờ Việt Nam; xem lại được 5 tháng trước.
- **Thưởng tích cầu (đề xuất):** hạng 1 / 2 / 3 được **6 / 4 / 2 quả** (6 quả ≈ nửa ống 12 quả; một nhóm đánh 2 buổi/tuần tự tích ~8 quả/tháng). Điều kiện:
  - bảng tháng đó có **từ 5 nhóm** được xếp;
  - nhóm đã tham gia **trước khi tháng kết thúc** (vào muộn để "nhặt" thưởng tháng trước thì không được);
  - chốt **ngày 4 tháng sau** (đợi lượt chuyển cuối tháng tới hạn), mỗi tháng chốt 1 lần, lưu ở bảng `league_awards`;
  - chỉ từ tháng Tích cầu bắt đầu (`SMASHPAY_POINTS_FROM`, mặc định 1/1/2027).
  - Quả thưởng vào thẻ Tích cầu (dòng "Thưởng thi đua giữa các nhóm"), không chia cho từng người. Đổi ống thật vẫn sau công tắc `shuttle_redeem_orders` và chủ web duyệt tay từng đơn.
- **Rủi ro còn lại:** nhóm có thể dựng buổi giả để lấy thưởng. Đã chặn bằng trần 3 buổi/tuần, ≥ 4 người, có chi tiền, ≥ 5 nhóm; chủ web vẫn hủy được đơn đổi ống đáng ngờ. **Chưa làm:** nút để chủ web gỡ một nhóm khỏi bảng (tên nhóm phản cảm) — hiện chỉ chủ nhóm tự rời.
- **Thử:** `test_league.py` (8 bài thuần: trần buổi, đi đều theo ngày vào nhóm, hạn trả 3 ngày, thiếu dữ liệu, 100 điểm, bằng điểm, ≥ 5 nhóm mới có thưởng, tháng; 3 bài API: tắt công tắc → 403, chỉ nhóm tham gia lên bảng + không lộ tên người / id / mã mời + nhóm không bật thấy hạng của mình + rời bảng, top 3 tháng trước nhận 6/4/2 quả đúng 1 lần + nhóm vào muộn không được + quả vào Tích cầu).
- **Tiêu chí:** không hiện tên người ✅; nhóm chưa bật không lên bảng chung ✅; chỉ dùng số liệu thật, thiếu thì không xếp ✅.

### 14/12/2026 — 4 việc chủ dự án đồng ý: xong trên nhánh `feature/push-and-trust-fixes` (`v=5.25`, chưa gộp main, chưa deploy)

1. **Web Push "Đến lượt bạn" khi tắt app (8.5).**
   - **Thư viện mới:** `pywebpush>=2.0.0` (đã thêm vào `requirements.txt`; kéo theo `py-vapid`, `http-ece`, `cryptography`, `requests`, `aiohttp`).
   - **Khóa:** chỉ 1 biến môi trường `SMASHPAY_VAPID_PRIVATE_KEY` (khóa công khai tự suy ra). Tùy chọn `SMASHPAY_VAPID_SUBJECT`, mặc định là `SMASHPAY_PUBLIC_URL`. Khóa riêng **không** nằm trong code, log, commit hay tài liệu. Tạo bằng `python tools/make_vapid_keys.py`: lệnh ghi ra tệp ngoài thư mục dự án và chỉ in khóa công khai. Chưa đặt khóa thì mọi thứ tắt, trong app không hiện gì.
   - **Người dùng:** popup Chia cặp có thẻ "Báo khi … tới lượt, kể cả khi đã tắt app":
     - chưa chọn tên → chọn tên;
     - đã chọn tên → **Bật báo**: lúc này mới hỏi quyền thông báo, không bao giờ hỏi khi mở trang;
     - đã bật → **Thử báo** / **Tắt báo**;
     - trình duyệt chặn thông báo → hướng dẫn mở lại;
     - iPhone chưa cài app → hướng dẫn "Thêm vào MH chính" (iOS 16.4+ chỉ nhận Web Push khi app đã cài).
   - **Máy chủ:** khi một máy chốt lượt có tên đã bật báo, máy chủ gửi "🏸 Đến lượt bạn! · Nhóm — Lên Sân 2 ngay nhé · cùng X · gặp A & B". Bấm thông báo mở tab Trên sân.
     - Máy vừa chốt lượt không bị báo.
     - Mỗi lượt chỉ báo 1 lần.
     - Thông báo sống 10 phút (quá giờ thì bỏ, không báo muộn).
     - Chỉ gửi tới máy chủ push của Google, Mozilla, Apple, Windows.
     - Máy đã thôi nhận (404/410) hoặc lỗi 5 lần liền thì bị xóa.
     - Một nhóm tối đa 300 máy.
   - **Thử:** `test_push.py` (API, bảng hàng chờ → gửi, bỏ máy vừa ghi, chống gửi lặp, xóa máy hỏng) và `test_push_send.py` (mã hóa + chữ ký VAPID thật, giải mã lại như trình duyệt; không gửi ra mạng). Trình duyệt thử trên máy (localhost, khóa thử riêng): các trạng thái của thẻ, link `/?luot=1` mở Trên sân, bảng gửi kèm mã máy. **Chưa thử trên điện thoại thật** (cần deploy và đặt khóa).
2. **Vắng không báo tự hết sau 30 ngày**, giống hủy muộn (`LATE_CANCEL_DAYS`). Hủy sớm vẫn tính 90 ngày.
   - Áp dụng ở mọi nơi dùng sổ tin cậy: nhãn trên phiếu, luật cọc theo số lần, "Mời lại được" ở Sổ khách, người quen ở Tìm kèo.
   - Thử: `test_reliability.py` (vắng 29 ngày còn tính, 31 ngày hết; hủy sớm 60 ngày vẫn tính).
3. **Buổi đã khóa (quá 7 ngày) vẫn đánh dấu đã trả, có nhật ký ai và lúc nào.** Code đã cho phép từ 8.7, nên không phải sửa app; chỉ thêm test `test_locked_paid.py` chứng minh:
   - thêm / sửa khoản chi → 423;
   - đánh dấu, bỏ đánh dấu, `mark-paid` nhiều khoản, xác nhận "Mình đã chuyển" từ link trả tiền → 200;
   - nhật ký tiền ghi đúng máy và giờ VN.
4. **Tích cầu không bắt điểm danh QR.** Code vốn không dùng điểm danh, nên không phải sửa app. Thêm test `test_points_no_checkin.py`: buổi 4 người đã trả đủ, không ai điểm danh, vẫn được 1 quả.

**Thêm theo yêu cầu cùng ngày:**
- **Đầu trang:** từ Đợt 3.1, khi đã vào nhóm thì chữ SmashPay bị thay bằng tên nhóm. Nay chữ **SmashPay** và hiệu ứng tráng gương luôn hiện. Nhãn **PRO** chỉ hiện khi nhóm đang có PRO (`body.is-pro-group`). Tên nhóm + mũi tên thành dòng phụ ngay dưới, bấm để đổi nhóm. Khi chưa vào nhóm, dòng phụ vẫn là "Chia tiền cầu lông · VietQR tức thì".
- **Cài trang quản trị ra màn hình chính:** trước đây `/quan-tri` dùng chung manifest với app người chơi (`start_url` `/`), nên cài từ trang quản trị lại ra trang người chơi.
  - Nay `/quan-tri` có manifest riêng `/quan-tri.webmanifest`, mở thẳng `/quan-tri`, tên "Quản trị SP", biểu tượng tím (`icon-admin-*.png`, `apple-touch-icon-admin-180.png`).
  - App người chơi không đổi.
  - Trên iPhone, app cài ra màn hình chính có kho cookie riêng, nên lần đầu mở phải dán khóa quản trị một lần. Bật "Nhớ máy này 30 ngày" để khỏi dán lại.
  - Thử: `test_pwa.py::test_admin_page_installs_as_its_own_app`.

**Để đưa lên bản thật (cần chủ dự án đồng ý từng bước):**
1. gộp nhánh vào main;
2. Botkeep đồng bộ GitHub (**Merge files**). Máy chủ phải có `pywebpush` (trong `requirements.txt`; `Dockerfile` tự cài). Nếu thiếu, app vẫn chạy, chỉ báo đẩy tự tắt;
3. Botkeep → Environment: thêm dòng `SMASHPAY_VAPID_PRIVATE_KEY=…` từ tệp khóa;
4. Stop / Start.

Kiểm tra: `GET /api/push/config` trả `enabled: true` và `public_key` khớp khóa công khai đã in lúc tạo.

### 15/12/2026 — Đợt 10 chia tiền nhanh + 5 lỗi trên điện thoại: đã gộp main (PR #4 `5a1648c`) và deploy 15/12 17:25 qua Merge files (`v=5.28`)

**Đợt 10 (đã có sẵn thì bỏ qua):**
1. **10.1 Tự điền từ cài đặt nhóm.** Buổi chưa có khoản chi hiện thẻ "Chia tiền nhanh" (`#quick-split`, `renderQuickSplit`):
   - nhóm đã lưu giá sân theo khung giờ → chọn số sân, giờ (lấy giờ của buổi nếu có) → app tính tiền sân bằng `courtCost` (cùng công thức `court_rates.py`);
   - nhóm có kho cầu → host chỉ gõ **số quả**, app lấy giá từ kho (ống cũ trước, người mua ống là người được hoàn);
   - chọn người ứng tiền sân (máy nhớ lần trước), bấm **"Chốt tiền"** → tạo khoản "Tiền sân · 2 sân 19:00–21:00" + "Cầu trong kho · N quả".
   - Buổi đã có khoản khác nhưng chưa có tiền sân → chỉ hiện nút "Thêm tiền sân X". Nhóm chưa lưu giá sân → host thấy link "Lưu giá sân…".
2. **10.2 Nhập một tổng.** Ô "Nhập một tổng" hiểu `450k`, `1tr2`, `1,5tr`, `450.000`, `450` (= 450.000) → Enter là chia đều cho người có mặt ("Tổng tiền buổi"). Tách từng khoản là tuỳ chọn (nút "Tách từng khoản ▾" mở lại các ô nhập nhanh cũ). Đồng lẻ vẫn tính như cũ (người ứng tiền).
3. **10.3 Mỗi người tự thêm món riêng** trên trang trả tiền `/?tra=`: khung "Món riêng của bạn" → Nước / Đồ ăn, tên, giá → chỉ phần của người đó tăng, trả cho đúng người họ đang chuyển tiền. Xoá được trên chính máy đã thêm. Host thấy nhãn hồng "Lan tự thêm · 19:42" và sửa / xoá như khoản chi thường tới khi buổi khóa (7 ngày). Nhật ký tiền ghi "Lan (tự thêm qua link)". Khi trừ quỹ cho buổi, món này đi vào số dư quỹ của chính người đó (vì nó nằm trong phần của họ). Phần máy chủ do Grok viết, tôi rà lại và sửa 1 chỗ: mã băm máy không còn trả về cho các máy trong nhóm.
4. **10.4 Chụp hoá đơn:** không làm (xem bảng "Từ chối và lý do"): hoá đơn quán chỉ có tên món, không ghi ai uống gì; phần khó (ai uống gì) đã có 10.3, phần tổng tiền gõ "450k" nhanh hơn chụp ảnh.

**5 lỗi thử trên khung điện thoại (`v=5.27`):**
1. **QR khi người nhận chưa có STK:** khung QR không còn ép thẻ Cake vào ô vuông, nút × luôn thấy; biểu tượng trong thẻ giữ cỡ nhỏ.
2. **Chia cặp đánh đôi 3 người:** trên máy thử, máy chủ đã báo đúng "Cần ít nhất 4 người…"; không tái hiện được "Có lỗi xảy ra". Đã thêm kiểm tra ngay trên máy trước khi gửi ("Đánh đôi cần ít nhất 4 người có mặt (đang chọn 3)…") và đổi mọi lỗi 422 của FastAPI thành câu đọc được.
3. **Nhập trận tỷ số vô lý (30–2):** chặn cả ở máy và máy chủ theo luật ván (21 điểm: thắng 21 khi đội kia ≤ 19, hoặc hơn 2 sau 20–20, chạm 30; 15 điểm chạm 21; 11 điểm chạm 15). Ô "Ván đến" 21/15/11 trong Nhập trận. Bảng điểm gửi `points` thật; giải mini kiểm theo số điểm của giải. Trận cũ đã lưu không bị đụng.
4. **Mã chủ nhóm dễ mất:** tạo nhóm xong mở popup "Giữ mã chủ nhóm" (mã to, Sao chép kèm lời dặn / Sao chép mã / "Mình đã lưu mã", nhắc đừng gửi vào nhóm Zalo). Nhóm chưa có buổi chỉ còn **1** nút tạo buổi (ẩn nút nổi và khung Lịch sử trống).
5. **"Đọc luật mới" lần đầu báo không tải được:** trên máy thử lần đầu vẫn mở được, không tái hiện. Đã cho tự thử lại 1 lần sau 0,7 giây và hiện nút "Thử lại" ngay trong popup.

**Thêm:** đổi nhóm khi đang mở một buổi thì trước đây vẫn hiện buổi của **nhóm cũ** dưới tên nhóm mới — đã sửa (`switchToGroup` bỏ buổi đang mở và `?session=`).

**C. Xoá nhóm thử "TEST Claude 14/12" trên bản thật:** bản đang chạy **không có** lệnh xoá nhóm (chỉ "Rời nhóm" trên máy, dữ liệu vẫn còn). Đã làm `DELETE /api/group` (chủ nhóm, gõ đúng tên) + giao diện Nhóm → Cài đặt → "Vùng cẩn thận" → "Xoá nhóm này…". Chỉ xoá được **sau khi deploy**, từ máy đang giữ quyền chủ của nhóm đó (trình duyệt trong app Claude không giữ nhóm này; Chrome có 2 máy đang nối, chưa kiểm tra). Không sửa thẳng DB trên máy chủ.

**Kiểm tra:** 478 test pytest + 15 bộ unittest trong AGENTS.md mục 4 qua; `node -c` 3 tệp JS; `tools/split_app.py --parts 4` chia được (app.js giờ ~1 MB, 3 phần thì quá 288 KB). Trình duyệt khung 375×812 trên máy: thẻ chia nhanh (600.000đ sân giờ vàng, 8 quả cầu 160.000đ, "1tr2"), món tự thêm (400k → 415k, nhãn phía host, nhật ký), xoá nhóm, popup mã chủ, QR không STK, tỷ số 30–2, màn nhóm trống.

**Đưa lên bản thật (15/12, chủ dự án đồng ý "làm tất cả các việc còn lại"):** trước khi deploy đã khởi động bản mới trên DB tạo bằng `66a5538` (migration chạy, 17 API chính 200, tiền buổi cũ giữ nguyên, khởi động lần hai không lỗi). Gộp PR #4 → Botkeep Merge files 41 tệp, ~1,5 phút. Bảng `expenses` thêm 4 cột (ALTER tự chạy).

**Trang Quyền riêng tư + Điều khoản (PR #5 `01f5876`, deploy 17:41):** `/quyen-rieng-tu`, `/dieu-khoan` (dựng ở máy chủ trong `seo_pages.py`), link ở chân app, chân các trang hướng dẫn và bản GitHub Pages. Nội dung khớp những gì app lưu (dữ liệu nhóm, mã máy, đăng nhập chỉ mã định danh + tên, SePay, sao lưu 14 ngày) và dịch vụ bên ngoài (Botkeep, VietQR, Google giọng nói, nhà cung cấp đăng nhập, dịch vụ thông báo, link tiếp thị). Email liên hệ tuỳ chọn `SMASHPAY_CONTACT_EMAIL` (chưa đặt).

**Đăng nhập Google:** Google Cloud → project mới "SmashPay Login" (tài khoản Google của chủ web) → Google Auth Platform: tên SmashPay, đối tượng External, email hỗ trợ / liên hệ = Gmail của chủ web (hiện trên màn chọn tài khoản Google), chủ dự án đồng ý chính sách dữ liệu người dùng của Google API; client loại Web "SmashPay web", redirect `https://smashpay.bot-keep.xyz/api/auth/google/callback`; trang chủ / quyền riêng tư / điều khoản đã điền; đã **chuyển sang công khai** (không cần Google duyệt vì chỉ xin `openid profile`, không có logo). `SMASHPAY_GOOGLE_CLIENT_ID` đã đặt ở Botkeep → Environment. Chủ dự án dán `SMASHPAY_GOOGLE_CLIENT_SECRET` (Treat as secret), Restart → `/api/auth/providers` trả `google`; `POST /api/auth/start` dẫn tới màn chọn tài khoản Google "Tiếp tục tới bot-keep.xyz" có link Quyền riêng tư / Điều khoản, không lỗi (chưa đăng nhập thử hết vòng — chủ nhóm tự bấm lần đầu ở Nhóm → Cài đặt). Cần mã bí mật mới thì vào Clients → SmashPay web → thêm mã bí mật.

**Web Push:** khoá tạo bằng `tools/make_vapid_keys.py`. Lần dán đầu, ô giá trị trên Botkeep chứa cả dòng `SMASHPAY_VAPID_PRIVATE_KEY=…` (lời dặn của tool cũ bảo dán cả dòng) nên máy chủ không đọc được khoá và push vẫn tắt. PR #7 (`5c53813`): `push_notify.private_key()` bỏ tên biến, dấu nháy, khoảng trắng thừa; sửa lời dặn của tool; 2 test mới. Deploy Merge files 10 tệp → `/api/push/config` trả `enabled: true`, khoá công khai 87 ký tự. Chủ dự án nên xoá tệp `smashpay-vapid.env` sau khi đã có bản lưu an toàn (mất khoá = mọi máy phải bật báo lại). AI không đọc tệp này.

**Nhóm thử "TEST Claude 14/12":** không máy nào còn giữ quyền chủ (không có trong Chrome Windows, Chrome Mac, trình duyệt của app Claude; phiên thử 14/12 không ghi lại mã chủ). PR #9 (`e645fe9`, `v=5.29`, deploy Merge files 15/12): `/quan-tri` → Cài đặt → Vùng cẩn thận → **"Xoá một nhóm"** — `GET /api/admin/groups/find?name=` (chỉ khớp đúng tên, không liệt kê được nhóm, không trả mã mời / mã chủ) + `DELETE /api/admin/groups/{id} {confirm_name}` (khoá quản trị ≥ 12 ký tự). Thử trên localhost được. Chủ web đã xoá nhóm này bằng chức năng trên (15/12; AI không nhập khoá quản trị nên không tự kiểm lại được). Đăng nhập Google: chủ dự án đã đăng nhập thử thành công.

**Tối 15/12 — PR #12 (`86c763c`, `v=5.32`, deploy Merge files 19:03, chủ dự án đồng ý "Gộp và deploy"):**
- **Trang đứng sau một lúc dùng** (chủ dự án báo: lướt được, bấm không ăn): `unlockAudio` gắn vào mọi `touchstart` / `touchend` / `pointerdown` / `click` — mỗi lần chạm 4 trình phát `<audio>` câm mới + 4 câu `speechSynthesis` xếp hàng. Giờ 1 lần mỗi lần mở trang (mở lại khi app quay về từ nền); thử 100 sự kiện chạm → 1 câu đọc, 1 trình phát. Chưa tái hiện được cảnh đứng trên điện thoại thật — nếu còn, hỏi máy / trình duyệt. Vòng hỏi Hàng chờ chung không chạy 2 vòng song song nữa.
- **"Quỳnh luôn chung đội với Hồ Minh" bị tách khi Xếp kiểu khác:** do đang chọn Đánh đơn (luật ghim chỉ cho đánh đôi; thuật toán đã thử 31 lượt đánh đôi + hàng nghìn lượt `plan_round`, không tách lần nào). Giờ mục ghim cặp báo rõ khi Đánh đơn, và dưới kết quả có dòng tình trạng từng luật.
- Giao diện: tab Khám phá kiểu app video + mục **Tư vấn** (chủ dự án đề xuất chuyển vào Khám phá), thanh Trận đấu · Giải đấu / 3 mục Nhóm viên thuốc pastel, 2 ô chọn luật ghim cặp ngang nhau (icon `together` / `apart`), thẻ luật trong Tư vấn có icon + số ý + nút mũi tên, thẻ Giải đấu / Bản tin / Thi đua có bìa pastel + hình (tự chọn theo loại tin, `news.json` không đổi).
- Sau deploy: `app.js` trên máy chủ khớp sha256 bản git; `/`, `/api/health`, `/quan-tri`, `/quyen-rieng-tu`, `/api/news` 200; push vẫn bật, đăng nhập Google vẫn có.
- **Chưa làm (đề xuất, cần chủ dự án đồng ý):** tác vụ chạy định kỳ trên cloud mỗi tuần soạn tin Bản tin từ tính năng mới đã gộp + kiểm tra luật BWF / VBF, mở PR để chủ dự án duyệt — không tự đăng.

**Tối 15/12 — PR #14 (`764a724`, `v=5.34`, deploy Merge files 19:38, chủ dự án đồng ý "Thêm đối đầu, deploy"):**
- Nút "Đánh trên Bảng điểm" (Giải mini ở Trên sân → Giải đấu) và "Đánh trận này trên Bảng điểm" (Chia cặp mở từ Buổi chơi) chỉ đóng popup, Bảng điểm vẫn ẩn → giờ `showScoreboardPane()` chuyển sang Trên sân → Trận đấu.
- Xếp hạng vòng tròn (Giải mini + vòng bảng giải mở) theo luật BWF 16.2 (`tournament.standings`): thắng → 2 đội bằng thì trận gặp nhau → 3 đội trở lên thì hiệu số ván, hiệu số điểm, còn 2 thì trận gặp nhau → vẫn bằng khi bảng xong thì app bốc thăm cố định. Trước đây: thắng → hiệu số → điểm ghi → đội tạo trước. Giải đang đánh dở có thể đổi thứ tự sau khi deploy (đúng luật hơn); chung kết chưa đánh tự đổi theo. Dưới bảng đã xong có dòng "X xếp trên Y vì thắng trận gặp nhau" (icon `scale.svg`).
- Sau deploy: `app.js`, `tournament.py`, `open_tour.py` trên máy chủ khớp bản git; push vẫn bật.
- **Gợi ý sau:** cho ban tổ chức tự bốc thăm tay thay app khi bằng hoàn toàn.

**Tối 15/12 — nhánh `feature/shuttle-low-reminders` (`v=5.35` → `v=5.37`, PR #16 — chủ dự án đồng ý 16/12/2026: đã gộp main `f0ec920` và deploy 11:15 cùng ngày qua Merge files):**
- Chủ dự án yêu cầu: thông báo đẩy khi sắp hết cầu, biết nhóm thường đánh mấy quả một buổi, popup ngay khi buổi vừa ghi cầu mà kho thiếu, nhắc trước ngày đánh 1–2 ngày, nút "Đã mua" để cập nhật kho + giá, và cách xử lý khi kho còn loại cầu khác với loại vừa mua.
- Đã làm (chi tiết ở AGENTS.md mục 1 dòng `api/shuttle_alerts.py` và mục 2.24): ngưỡng "sắp hết" = không đủ 1 buổi; app học thứ nhóm hay đánh; popup sau khi ghi cầu; push `first` → `d2` → `d1` cho máy đã bấm "Bật nhắc" (không gửi 21:00–08:00, 1 lần / ngày, tối đa 4 lần một đợt); nút "Đã mua rồi" trên thông báo và popup mở form mua điền sẵn, báo giá đổi; kho nhiều loại cầu thì **không gộp**, mỗi buổi chọn số quả từng loại.
- Kiểm tra: 509 test pytest + 16 bộ unittest qua; `node -c` 4 tệp JS; trên máy dev khung 375×812: thẻ Kho cầu (thói quen, công tắc nhắc 3 trạng thái), chọn 14 + 10 quả hai loại → tiền đúng giá từng loại → popup hiện, "Nhắc lại ngày mai", `/?kho=1&g=`, `/?kho=mua&g=`, form mua báo "đắt hơn 20.000đ", gõ tên loại cũ tự điền giá cũ.
- **Chưa thử được:** thông báo đẩy thật và nút trên thông báo trên điện thoại thật (trình duyệt trong app chặn thông báo; phần gửi có test với hàm gửi giả). iPhone không hiện nút trên thông báo — bấm thông báo mở popup.
- **Khi deploy:** migration tự chạy (2 cột mới ở `push_subscriptions`, bảng `shuttle_alerts`); máy đã bật "Đến lượt bạn" giữ nguyên, không ai tự nhận nhắc kho cầu cho tới khi bấm "Bật nhắc". Nhóm có kho từ 12 quả trở xuống nhưng vẫn đủ 1 buổi sẽ hết bị báo "sắp hết" (luật mới).
- **Thêm tối 15/12 trên cùng nhánh / cùng PR #16 (`v=5.36`):**
  - Sửa: bấm × trên popup PRO (mở từ nút "🔒 Thu cọc giữ chỗ" trong Tạo lịch) làm đóng luôn popup Tạo lịch và mất phần đã điền → popup PRO giờ mở chồng lên, đóng lại là về đúng form (AGENTS.md mục 5.16).
  - Bỏ nút "Tạo buổi mới" ở đầu thẻ Lịch sử (trùng nút nổi "+ Tạo buổi"; chủ dự án chọn giữ nút nổi).
  - **Hồ sơ cầu lông của tôi** (AGENTS.md mục 2.32 + dòng `static/taste.js`): máy hiểu lối đánh từ các lần Tư vấn, chỉ hỏi khi chắc, chỉ lưu trên máy, thẻ "Hợp với bạn" ở Khám phá → Tư vấn.
  - Chủ dự án góp ý thẻ gợi ý "tốn diện tích" (icon trái + hàng nút riêng) → thiết kế lại gọn: cả dòng là một nút, × ở góc, hồ sơ là một dòng chữ; 5 gợi ý vừa một màn hình điện thoại.
  - Kiểm tra: 516 test pytest + 17 bộ unittest; `node test_taste.js` 16/16; máy dev khung 375×812: ngày 1 không hỏi, "ngày 2" đọc kết quả ~21 giây thì hiện câu hỏi, bấm đồng ý → thẻ gợi ý, sửa, đổi ý (cập nhật), ẩn gợi ý, xoá, tắt / bật.
- **Nghiên cứu (không phải code):** (1) "hiểu người dùng" 8 vùng hành vi + 11 đề xuất — chủ dự án đã nhận tệp; ba việc đứng đầu chưa làm: hẹn ngày chuyển, trang "App biết gì về tôi", hạn mức thông báo chung. (2) App **Vụt - Cầu lông** (1 nhà phát triển cá nhân, 500+ lượt tải, tối 15/12 có 9 kèo mở cả nước, đều ở Hà Nội; không cọc, không chia tiền, không sổ tin cậy): bài học đáng mượn là trình độ riêng nam / nữ + "chỉ tuyển nam / nữ", giá "Chia đều, ước 55–65k", ô link Google Maps, mô tả từng mức trình độ, chip lọc nhanh cho Tìm kèo, push "host đã nhận" và nhắc trước giờ đánh — **chưa làm, chờ chủ dự án chọn**. (3) Gemini API bậc miễn phí: dùng được ở Việt Nam, nhưng Google dùng dữ liệu bậc miễn phí để cải thiện sản phẩm và người duyệt có thể đọc → không gửi tên, SĐT, STK, tên nhóm; khoá chỉ đặt ở Botkeep → Environment (đề xuất tên `SMASHPAY_GEMINI_API_KEY`), không dán vào chat / code.

**Search Console (thư ngày 14/12):** bản GitHub Pages `caohoaisang.github.io/smashpay/` đã có lượt hiển thị trên Google từ 12/12. Bản `smashpay.bot-keep.xyz` bị "noindex" — đúng như dự kiến (header của Botkeep, xem mục 2.22 AGENTS.md).

## Từ chối và lý do

(Ghi khi gặp; bản sao ở cuối Claude Doc.)

| Tính năng | Lý do | Đề xuất thay thế | Kết quả xem lại |
|---|---|---|---|
| 3.1 Bản tin lấy "thẻ Nhìn lại mà nhóm khác chọn chia sẻ" | **Hoãn, chưa từ chối.** Chưa có cách để nhóm đồng ý cho người ngoài xem tên nhóm và số liệu. Đưa ra Khám phá là mở dữ liệu nhóm cho người lạ, cùng rủi ro với Tìm kèo (5.5). | Làm sau công tắc `open_discovery`: chủ nhóm bấm "Chia sẻ ra Khám phá" trên từng thẻ, chỉ số tổng (buổi, trận), không tên người, gỡ được. | Đồng ý (14/12/2026) |
| 4.3 Phí hủy muộn tự cộng vào công nợ | **Từ chối.** Biến lời hứa thành "giá" làm người ta bùng nhiều hơn; công nợ chỉ dựng từ lượt chuyển của buổi; tạo khoản nợ host phải đi đòi. | Đã làm ở 4.2: chỉ thu cọc với người hủy muộn / vắng từ 2 lần + sổ tin cậy chỉ host thấy. | Đồng ý (14/12/2026) |
| 8.5 Báo "Đến lượt bạn" khi máy đang tắt app (Web Push) | **Chờ duyệt, chưa làm.** Cần thư viện `pywebpush` và khóa VAPID ở biến môi trường. | Đã làm phần trong app (báo khi app đang mở). | Đồng ý (14/12/2026) |
| 8.9 "Gần tôi" theo vị trí điện thoại | **Làm khác.** Sân chỉ là chữ, không có tọa độ; vị trí người lạ là dữ liệu nhạy cảm. | "Gần tôi" = khu vực người xem gõ 1 lần, lưu trên máy. | Đồng ý (14/12/2026) |
| 8.9 Người quen tự được duyệt khi đăng ký | **Làm một phần.** Chỉ Tìm kèo có bước duyệt. | Áp dụng cho Tìm kèo: cùng máy + ≥ 3 buổi + không lỗi hẹn → vào ngay. | Đồng ý (14/12/2026) |
| 8.10 Nhãn trình cạnh Elo theo mốc điểm cố định | **Làm khác.** Elo tương đối trong từng nhóm. | 1000 = trình chuẩn của nhóm, mỗi 100 điểm một bậc, chỉ sau 5 trận. | Đồng ý (14/12/2026) |
| 8.10 Tự xác nhận đã trả qua SePay "để tắt sẵn" | **Làm gần đúng.** Tắt hẳn làm hỏng nhóm đã kết nối. | Công tắc `features.autopay` mặc định tắt; nhóm đã kết nối vẫn chạy. | Đồng ý (14/12/2026) |
| 9 Thưởng tích cầu cho nhóm top đầu | **Làm có điều kiện.** Tích cầu đổi được ống cầu thật (tiền của chủ web), nên dễ bị dựng buổi giả để lấy thưởng. | Thưởng 6 / 4 / 2 quả cho hạng 1–3 chỉ khi bảng có ≥ 5 nhóm, nhóm tham gia trước khi tháng kết thúc, từ 1/1/2027; chốt ngày 4 tháng sau; đổi ống vẫn do chủ web duyệt tay. | |
| 10.4 Chụp hoá đơn / ảnh chuyển khoản để đọc số tiền | **Từ chối.** Hoá đơn quán chỉ ghi tên món và tổng, không ghi ai uống gì, nên đọc được ảnh vẫn không chia được món riêng. Phần đó đã có 10.3 (mỗi người tự thêm món), còn tổng tiền thì gõ "450k" (10.2) nhanh hơn chụp, chờ đọc rồi sửa số. Làm thêm cần khoá API trả phí hoặc Tesseract.js (~10 MB tải về máy, đọc kém hoá đơn giấy). | Dùng 10.2 + 10.3. Nếu sau này cần: chụp hoá đơn → danh sách món → mỗi người bấm nhận món của mình trên link trả tiền (Haiku 5.5 ~10đ / ảnh). | |

### 15/12/2026 tối — chủ web duyệt thiết kế thẻ trên ảnh (`v=5.37`)

Chủ web xem 7 ảnh thiết kế rồi chọn: **Hợp với bạn = phương án B** (một danh sách có vạch mảnh, "Ẩn bớt gợi ý" thay cho × từng dòng); **Công nợ chưa trả = bản gọn** đã đề xuất; **Bản tin Khám phá giữ ảnh nền như cũ** (không đổi thành danh sách ảnh nhỏ, "để tránh tất cả như một gây chán") nhưng chữ và nút nằm ngay trên nền; **mọi nút vuông thành nút bo tròn**. Chi tiết ở `AGENTS.md` mục 5.17. Đã kiểm ở 375×812 và máy tính; 516 test qua.

### 16/12/2026 — Nhận tên sau đăng nhập, chính chủ tự giữ số tài khoản: xong (`v=5.38`, PR #18 — chủ dự án đồng ý: đã gộp main `dd6c876` và deploy 16/12/2026 11:29 qua Merge files)

Chủ web hỏi: chỉ host được đổi số tài khoản thì đã đủ chưa, "vì cũng không biết chủ nhóm có phải là người gian lận không"; rồi hỏi tiếp nếu người đăng nhập chọn nhầm tên và host duyệt nhầm thì sao, và đề nghị hiện chọn tên + ô thông tin đầy đủ + xác nhận ngay sau khi đăng nhập. Chủ web duyệt 4 màn hình trên ảnh ("Duyệt, làm đi").

- **Luật:** tên chưa ai nhận → chỉ host thêm / đổi số tài khoản (như PR #17). Tên đã có người đăng nhập giữ và host đã duyệt → chỉ người đó đổi, host cũng không; host chỉ gỡ được việc nhận tên. Đang chờ duyệt thì chưa có quyền gì.
- **Người chơi:** đăng nhập xong app tự hỏi "Bạn là ai trong nhóm?" (tên máy đang dùng được chọn sẵn) → ô "Đây có phải là bạn?" (vào nhóm từ khi nào, đã đi mấy buổi, hay đánh cùng ai, trận đã lưu, đang nợ, nhận tiền vào số nào) → "Đúng, là tôi" → chờ host. Thẻ Tài khoản (Nhóm → Cài đặt) có dòng trạng thái, "Không phải tôi", "Sửa số tài khoản nhận tiền".
- **Host:** dải + thẻ "N người chờ xác nhận tên" (tên đăng nhập, email đã che, bằng chứng ✓ / !, "Duyệt" / "Không phải"; ca đáng ngờ: "Nên hỏi lại người này trước khi duyệt", nút chính là "Không phải"). Danh sách thành viên có dòng "Gắn với … · Gỡ".
- **Sửa khi duyệt nhầm (3 cách):** người đó bấm "Không phải tôi"; host bấm "Gỡ"; chính chủ đăng nhập, bấm "Đây là tên của tôi?" → host thấy hai người và chọn một. Gỡ xong: số tài khoản trở lại số trước lúc duyệt, cạnh mã QR (trong app và trang trả tiền `/?tra=`) có dòng "Số tài khoản vừa đổi dd/mm" trong 7 ngày, nhật ký tiền liệt kê các lượt đã trả trong lúc gắn nhầm. App không giữ tiền nên không hoàn được.
- **Khác bản vẽ (nhỏ):** dòng bằng chứng viết "Chưa thấy máy này dùng tên X" thay cho "chưa từng dùng" (app chỉ biết qua điểm danh, báo chuyển, bật báo, sổ quỹ); máy host tự nhận tên của mình thì được ngay, có ghi rõ trong ô xác nhận và trong nhật ký; máy thành viên chưa đăng nhập thấy ô ngân hàng bị khoá kèm lời giải thích (trước đây gõ xong mới bị báo lỗi).
- **Google:** xin thêm quyền `email`, chỉ lưu dạng đã che. **Chưa thử với Google thật** (máy dev giả nhà cung cấp); màn hình đồng ý của Google sẽ có thêm dòng địa chỉ email. Trang `/quyen-rieng-tu` đã sửa câu "không lấy email".
- **Chưa làm:** chờ 24 giờ khi thay một số tài khoản đã có (không có trong ảnh đã duyệt, cần chủ web quyết).
- **Xếp lại 2 màn hình (chủ web báo "lộn xộn", rồi duyệt "Được rồi"):** popup mã QR và trang trả tiền `/?tra=` có lưới 2 cột 4 nút chép (`.pay-grid`) + một nút chính rộng hết hàng; thẻ thành viên có dòng "Gắn với … · Gỡ" thành hàng thứ hai thẳng cột với hàng trên.
- **Sửa thêm sau khi bấm thử từng nhánh trên máy dev:** (1) đăng nhập mà phải trả lời câu "Cùng một người?" thì ô chọn tên trước đây không tự mở — giờ mở như mọi lần đăng nhập khác; (2) máy đã ở sẵn trong nhóm, đăng nhập bằng tài khoản đã có tên được duyệt thì lấy luôn tên đó (đúng câu "máy nào bạn đăng nhập cũng nhớ"); (3) host trả lời "Không phải" / bấm "Gỡ", hoặc người đó bấm "Không phải tôi" → máy thôi hiện tiền của tên ấy ở thẻ "Việc của bạn"; (4) máy host đăng xuất không còn hiện nhầm câu "không còn giữ tên"; nút "Tiếp tục" khi chưa chọn tên mờ đi.
- **Kiểm tra:** 540 test pytest (16 test mới trong `test_name_claims.py`; chạy lại sau lần xếp lại và sau các chỗ sửa trên) + 17 bộ unittest + `node test_taste.js` 16/16; DB tạo bằng mã đang chạy (`origin/main`) mở bằng mã mới 2 lần không lỗi, 8 API chính trả 200, tiền buổi cũ giữ nguyên; máy dev khung 375×812 và máy tính: chọn tên → xác nhận → chờ duyệt → host duyệt → chính chủ đổi số → nhãn cạnh mã QR → host gỡ → số cũ về + danh sách lượt đã trả; trang trả tiền công khai hiện nhãn; thêm: thẻ thành viên ở máy thường (nhãn "Chính chủ") và ở bề rộng máy tính, "Tôi chưa có tên trong danh sách", "Để sau" (7 ngày, mở lại trang không hỏi nữa), tranh chấp "Đây là tên của tôi?" → host thấy hai người + bằng chứng → "Không phải". Bốn chỗ sửa ở dòng trên chỉ có ở trình duyệt nên kiểm bằng tay trên máy dev, chưa có test tự động (app.js chưa có bộ test giao diện).
- **Nhánh này nằm trên PR #16 và PR #17** (cả hai chưa gộp). Thứ tự gộp: #17 → #16 → nhánh này.
