"""Hỏi Bông: the ready answers of the support chat (22/12/2026, mockups TC1–TC7 the owner approved).

Pure data + text matching, no database. The phone gets every answer and matches what the person
types itself (static/support.js), so a question nobody sends never leaves the phone. Bông only
says what is written here or in the owner's own answers: it never makes one up.

Every button and page name below is the one the app shows; test_support.py checks they still
exist. `go` is what the button under an answer opens (support.js GO); `needs` hides an answer
while that switch is off.
"""

import re
import unicodedata
from typing import Any, Dict, List

REPLY_DAYS = 2  # "thường trả lời trong 2 ngày"
KEEP_DAYS = 90  # a finished message is deleted this long after it is done
AUTO_CLOSE_DAYS = 14  # answered and nothing more from the person: done
MISS_DAYS = 30

KINDS = {
    "ask": "Hỏi",
    "bug": "Báo lỗi",
    "idea": "Góp ý",
    "complaint": "Khiếu nại",
    "scam": "Lừa đảo",
}

TOPICS = [
    {"key": "thu", "label": "Thu tiền, trả tiền"},
    {"key": "chi", "label": "Tiền sân, cầu, nước"},
    {"key": "di", "label": "Ghi tên, điểm danh"},
    {"key": "nhom", "label": "Nhóm, tên, quyền"},
    {"key": "quy", "label": "Quỹ, kho cầu"},
    {"key": "may", "label": "Máy, thông báo, dữ liệu"},
]

ANSWERS: List[Dict[str, Any]] = [
    # ---------- Thu tiền ----------
    {
        "id": "unmark",
        "topic": "thu",
        "top": True,
        "q": "Bấm nhầm “Đã nhận” thì sao?",
        "also": ["lỡ bấm đã nhận mà tiền chưa về", "bỏ đánh dấu đã trả", "đánh dấu nhầm người đã trả", "hoàn tác đã nhận"],
        "a": "Không sao, sửa được liền:\n1. Mở buổi đó, xuống **Thu tiền**\n2. Bấm vào tên người đó\n3. Bấm **Bỏ đánh dấu**, chọn “Chưa thấy tiền về”\n\nNgười đó sẽ thấy lý do bạn chọn.",
        "go": ["collect", "Mở Thu tiền"],
    },
    {
        "id": "said",
        "topic": "thu",
        "q": "Mình chuyển tiền rồi, báo ở đâu?",
        "also": ["đã chuyển khoản rồi bấm gì", "báo đã trả tiền", "chuyển rồi mà vẫn hiện chưa trả", "mình đã chuyển mà chưa thấy xác nhận"],
        "a": "Mở buổi đó (hoặc link trả tiền trong nhóm Zalo), chọn tên bạn rồi bấm **Mình đã chuyển**.\n\nNgười nhận xem tài khoản, thấy tiền thì bấm **Đã nhận**. Tới lúc đó lượt của bạn mới tính là xong.",
        "go": ["collect", "Mở Thu tiền"],
    },
    {
        "id": "whomark",
        "topic": "thu",
        "q": "Sao mình không bấm được “Đã nhận”?",
        "also": ["không thấy nút đã nhận", "ai được đánh dấu đã trả", "người nhận không đánh dấu được", "không có quyền đánh dấu"],
        "a": "Ba người bấm được: **người nhận tiền** (đã đăng nhập và được duyệt đúng tên của mình), **Trưởng nhóm** và **Phó nhóm**.\n\nChỉ chọn “Bạn là ai” thì chưa đủ, vì ai cũng chọn được tên người khác. Bạn đăng nhập rồi nhận tên một lần là xong.",
        "go": ["me", "Mở Cài đặt của bạn"],
    },
    {
        "id": "wrong",
        "topic": "thu",
        "q": "Số tiền của mình bị sai thì làm sao?",
        "also": ["tính sai tiền", "sao mình phải trả nhiều hơn người khác", "xem mình trả những khoản gì", "chia tiền không đúng"],
        "a": "Mở buổi đó, bấm vào tên bạn ở **Thu tiền** để xem từng khoản: sân, cầu, nước, bánh.\n\nThấy khoản nào sai thì nhắn Trưởng nhóm hoặc Phó nhóm sửa. Muốn biết ai đã sửa gì, xem **Nhật ký sửa tiền** ở nút ⋯ của buổi.",
        "go": ["collect", "Mở Thu tiền"],
    },
    {
        "id": "remind",
        "topic": "thu",
        "q": "Nhắc người chưa trả thế nào cho đỡ ngại?",
        "also": ["đòi tiền", "nhắc nợ", "nhắc trả tiền", "còn người chưa trả tiền"],
        "a": "Chốt buổi xong, nút dưới cùng thành **Nhắc … chưa trả**. Bấm vào là app chép sẵn tin nhắn, bạn dán vào Zalo.\n\nNợ của nhiều buổi gộp ở **Buổi chơi → Nợ cũ chưa trả**.",
        "go": ["collect", "Mở Thu tiền"],
    },
    {
        "id": "bankapp",
        "topic": "thu",
        "q": "App ngân hàng không tự điền số tiền?",
        "also": ["mở app ngân hàng bị trống", "quét mã qr không được", "chuyển khoản bằng mã qr", "không điền sẵn số tài khoản", "lưu mã qr"],
        "a": "Chỉ vài app ngân hàng nhận thông tin điền sẵn. App khác thì làm hai bước:\n1. Bấm **Lưu mã QR vào ảnh**\n2. Mở app ngân hàng, chọn quét QR, lấy ảnh vừa lưu\n\nTrước khi chuyển, nhớ xem tên người nhận app ngân hàng hiện ra.",
    },
    {
        "id": "gather",
        "topic": "thu",
        "q": "Cả nhóm chuyển hết cho một người được không?",
        "also": ["gom tiền về một người", "một người thu hết rồi trả lại", "đổi người nhận tiền", "chuyển cho một người thôi"],
        "a": "Được, khi có người phải chuyển cho hai người trở lên. Chốt buổi xong, ở **Thu tiền** bấm hàng **Muốn cả nhóm chuyển hết cho một người?** rồi chọn người gom.\n\nMỗi bạn chỉ chuyển một lần. Người gom trả lại cho người đã ứng, app tính sẵn trả ai bao nhiêu.",
        "go": ["collect", "Mở Thu tiền"],
    },
    {
        "id": "auto",
        "topic": "thu",
        "needs": "autopay",
        "q": "Tiền về có tự đánh dấu được không?",
        "also": ["tự động đánh dấu khi nhận tiền", "kết nối sepay", "tự xác nhận chuyển khoản"],
        "a": "Được, nếu Trưởng nhóm nối tài khoản ngân hàng qua SePay ở **Nhóm → Quỹ · Cầu → Tự đánh dấu khi tiền về**.\n\nNên dùng một tài khoản riêng cho tiền nhóm, vì SePay thấy mọi giao dịch của tài khoản đã nối.",
        "go": ["autopay", "Mở Tự đánh dấu"],
    },
    # ---------- Chi phí ----------
    {
        "id": "food",
        "topic": "chi",
        "q": "Người ăn người không, nước khác giá, chia sao?",
        "also": ["tiền nước mỗi người một khác", "chia tiền bánh", "ai uống gì trả nấy", "không uống nước có phải trả không", "món riêng"],
        "a": "Trong buổi, bấm hàng **Bánh** hoặc **Nước**, thêm từng món rồi chọn ai ăn, ai uống món đó. Ai không dùng thì không phải trả.\n\nMón hay mua thì lưu vào Bảng giá của nhóm, lần sau có sẵn.",
        "go": ["cost", "Mở buổi chơi"],
    },
    {
        "id": "guest",
        "topic": "chi",
        "q": "Khách vãng lai trả giá riêng được không?",
        "also": ["giá khách", "thu vãng lai cố định", "nam nữ khác giá", "khách trả bao nhiêu"],
        "a": "Được. Mở buổi, bấm **Ai đi**, xuống **Giá khách** rồi gõ giá. Nữ có thể đặt giá khác.\n\nGiá này gồm sân và cầu. Nước, bánh khách dùng vẫn tính riêng.",
        "go": ["cost", "Mở buổi chơi"],
    },
    {
        "id": "reopen",
        "topic": "chi",
        "q": "Chốt rồi muốn sửa chi phí thì sao?",
        "also": ["sửa tiền sau khi chốt", "mở lại chi phí", "buổi đã khóa", "sửa buổi cũ", "nhập nhầm tiền sân"],
        "a": "Trưởng nhóm hoặc Phó nhóm mở buổi, bấm hàng **Chi phí** rồi bấm **Mở lại chi phí**. Sửa xong thì chốt lại.\n\nBuổi quá 7 ngày bị khóa số tiền. Bấm **Mở khóa để sửa**, ghi lý do, buổi mở được 24 giờ.",
        "go": ["cost", "Mở buổi chơi"],
    },
    {
        "id": "court",
        "topic": "chi",
        "q": "Đặt sẵn giá sân, giá cầu ở đâu?",
        "also": ["bảng giá của nhóm", "đổi giá sân", "giờ vàng", "tiền sân sai", "giá mặc định"],
        "a": "Ở **Nhóm → Quỹ · Cầu → Bảng giá của nhóm**. Đặt một lần, buổi nào app cũng điền sẵn.\n\nBuổi nào khác giá thì bấm hàng đó trong buổi để sửa riêng buổi đó.",
        "go": ["prices", "Mở Bảng giá"],
    },
    # ---------- Ghi tên, điểm danh ----------
    {
        "id": "signup",
        "topic": "di",
        "q": "Tạo link ghi tên buổi tới thế nào?",
        "also": ["tạo lịch đăng ký", "gửi link cho mọi người ghi tên", "đăng ký buổi chơi", "tuyển người đánh"],
        "a": "Bấm nút **+** ở Buổi chơi, chọn **Lịch ghi tên buổi tới**. Điền ngày, giờ, sân, số chỗ rồi gửi link vào nhóm Zalo.\n\nNgười có link tự ghi tên, không cần cài app hay vào nhóm.",
        "go": ["signup", "Tạo lịch ghi tên"],
    },
    {
        "id": "cancel",
        "topic": "di",
        "q": "Ghi tên rồi mà bận thì làm sao?",
        "also": ["hủy đăng ký", "huỷ ghi tên", "không đi được nữa", "nhường chỗ"],
        "a": "Mở lại link ghi tên trên đúng máy đã ghi, bấm **Nhường chỗ**. Người đang chờ sẽ vào thay.\n\nBáo càng sớm thì nhóm càng dễ tìm người. Nếu bạn đã cọc, nhắn Trưởng nhóm để nhường chỗ và nhận lại cọc.",
    },
    {
        "id": "checkin",
        "topic": "di",
        "q": "Điểm danh QR dùng thế nào?",
        "also": ["quét mã điểm danh", "mở mã điểm danh", "không điểm danh được", "mã điểm danh hết hạn"],
        "a": "Trưởng nhóm hoặc Phó nhóm mở buổi, bấm **Ai đi → Điểm danh QR**. Mọi người quét mã bằng máy của mình rồi chọn tên.\n\nMã đổi mỗi 30 giây nên ảnh chụp lại không dùng được. Quét không ăn thì quét lại mã đang hiện.",
        "go": ["scan", "Quét mã"],
    },
    # ---------- Nhóm ----------
    {
        "id": "bank",
        "topic": "nhom",
        "top": True,
        "q": "Đổi số tài khoản nhận tiền ở đâu?",
        "also": ["sửa số tài khoản", "đổi ngân hàng", "đổi stk", "nhập sai số tài khoản", "thêm số tài khoản"],
        "a": "Ở **Nhóm → Thành viên**.\n\nTên của bạn, và bạn đã đăng nhập, nhận tên: bấm **Sửa STK**. Từ lúc đó chỉ bạn đổi được số này.\nTên chưa ai nhận: nhờ Trưởng nhóm hoặc Phó nhóm sửa.\n\nSố vừa đổi có ghi chú 7 ngày cạnh mã QR để mọi người hỏi lại trước khi chuyển.",
        "go": ["people", "Mở Thành viên"],
    },
    {
        "id": "invite",
        "topic": "nhom",
        "q": "Mời bạn vào nhóm thế nào?",
        "also": ["thêm người vào nhóm", "gửi mã nhóm", "mã mời", "link vào nhóm"],
        "a": "Bấm nút hình người có dấu + ở đầu trang rồi gửi link hoặc mã mời.\n\nNgười mở link gửi yêu cầu, Trưởng nhóm hoặc Phó nhóm duyệt là vào.",
        "go": ["invite", "Mời vào nhóm"],
    },
    {
        "id": "cantjoin",
        "topic": "nhom",
        "q": "Không vào được nhóm thì làm sao?",
        "also": ["vào nhóm không được", "mã nhóm không đúng", "nhập mã báo sai", "không tìm thấy nhóm với mã này", "xin vào nhóm chờ duyệt hoài", "link nhóm hết hạn"],
        "a": "Nếu app báo sai mã: nhóm có thể vừa đổi mã. Xin lại link mời mới từ người trong nhóm. Gõ sai nhiều lần thì đợi 10 phút rồi thử lại.\n\nNếu đang chờ duyệt: nhắn Trưởng nhóm hoặc Phó nhóm mở app, bấm duyệt máy của bạn.",
    },
    {
        "id": "newphone",
        "topic": "nhom",
        "q": "Đổi điện thoại thì vào lại nhóm sao?",
        "also": ["mất máy", "máy mới", "mất nhóm", "cài lại app mất nhóm", "đăng nhập máy khác"],
        "a": "Nếu máy cũ đã đăng nhập: trên máy mới đăng nhập đúng tài khoản đó, app hiện nhóm cũ, bấm **Mở lại**.\n\nChưa từng đăng nhập: xin lại link mời từ người trong nhóm. Trưởng nhóm thì dùng mã chủ nhóm đã lưu.",
        "go": ["me", "Mở Cài đặt của bạn"],
    },
    {
        "id": "claim",
        "topic": "nhom",
        "q": "Nhận tên của mình trong nhóm để làm gì?",
        "also": ["chọn tên của tôi", "bạn là ai trong nhóm", "chờ trưởng nhóm duyệt tên", "gắn tên với tài khoản"],
        "a": "Nhận tên rồi thì chỉ bạn đổi được số tài khoản của tên đó, và bạn tự bấm **Đã nhận** khi tiền về.\n\nĐăng nhập, chọn tên, Trưởng nhóm duyệt một lần là xong. Chọn nhầm thì bấm **Không phải tôi**.",
        "go": ["me", "Mở Cài đặt của bạn"],
    },
    {
        "id": "roles",
        "topic": "nhom",
        "q": "Cho người khác cùng quản lý nhóm được không?",
        "also": ["phó nhóm", "chuyển trưởng nhóm", "đồng host", "thêm người quản lý", "phân quyền"],
        "a": "Được. Trưởng nhóm vào **Nhóm → Cài đặt → Quyền trong nhóm**, bấm vào máy của người đó rồi chọn **Phó nhóm**.\n\nCũng ở đó có mục chuyển Trưởng nhóm. Người nhận phải bấm Nhận thì mới đổi.",
        "go": ["roles", "Mở Quyền trong nhóm"],
    },
    {
        "id": "leave",
        "topic": "nhom",
        "q": "Rời nhóm hoặc xoá nhóm thế nào?",
        "also": ["thoát nhóm", "ra khỏi nhóm", "xóa nhóm", "vào lại nhóm sau khi rời"],
        "a": "**Rời nhóm:** Nhóm → Cài đặt → Rời nhóm. Tiền và tên của bạn trong nhóm vẫn còn. Muốn vào lại thì xin link mời.\n\n**Xoá hẳn nhóm:** chỉ Trưởng nhóm, ở Nhóm → Cài đặt → Vùng cẩn thận. Xoá rồi không lấy lại được.",
        "go": ["setup", "Mở Cài đặt nhóm"],
    },
    # ---------- Quỹ, kho cầu ----------
    {
        "id": "fund",
        "topic": "quy",
        "q": "Lập quỹ nhóm thế nào?",
        "also": ["đóng quỹ", "nộp quỹ", "quỹ chung", "trừ quỹ cho buổi", "xem số dư quỹ của mình"],
        "a": "Ở **Nhóm → Quỹ · Cầu → Quỹ**. Trưởng nhóm chọn thủ quỹ, thủ quỹ ghi từng khoản nộp. Đánh xong bấm **Trừ quỹ cho buổi này**.\n\nMỗi người chỉ thấy số dư của mình. Tiền nằm ở tài khoản thủ quỹ, SmashPay không giữ.",
        "go": ["fund", "Mở Quỹ"],
    },
    {
        "id": "stock",
        "topic": "quy",
        "q": "Mua cầu theo ống thì ghi sao?",
        "also": ["kho cầu", "nhập ống cầu", "tính tiền cầu trong kho", "còn bao nhiêu quả cầu"],
        "a": "Ở **Nhóm → Quỹ · Cầu → Kho cầu**, ghi lần mua: mấy ống, giá, ai bỏ tiền.\n\nMỗi buổi chỉ chọn đã dùng mấy quả. App tự chia tiền và trả lại cho người mua ống.",
        "go": ["stock", "Mở Kho cầu"],
    },
    # ---------- Máy, dữ liệu ----------
    {
        "id": "notify",
        "topic": "may",
        "q": "Bật thông báo ở đâu?",
        "also": ["không nhận được thông báo", "tắt thông báo", "báo đến lượt", "iphone không có thông báo"],
        "a": "Bấm nút tròn góc trên bên phải → **Thông báo**, rồi bật từng loại.\n\niPhone phải cài SmashPay ra màn hình chính trước, rồi mở từ đó mới bật được.",
        "go": ["notify", "Mở Thông báo"],
    },
    {
        "id": "install",
        "topic": "may",
        "q": "Cài SmashPay lên màn hình thế nào?",
        "also": ["tải app", "cài app", "có app trên app store không", "tải trên ch play"],
        "a": "SmashPay không có trên App Store hay CH Play, bạn cài thẳng từ trang web.\n\nAndroid: bấm nút dưới đây. iPhone: mở bằng Safari, bấm Chia sẻ → Thêm vào MH chính.",
        "go": ["install", "Cài SmashPay"],
    },
    {
        "id": "free",
        "topic": "may",
        "q": "Dùng SmashPay có mất tiền không?",
        "also": ["có tính phí không", "miễn phí không", "app có giữ tiền của mình không", "có trừ tiền không"],
        "a": "Chia tiền, thu tiền, ghi tên, điểm danh đều miễn phí.\n\nSmashPay **không giữ tiền**. Bạn chuyển thẳng cho người nhận bằng app ngân hàng của bạn.",
    },
    {
        "id": "data",
        "topic": "may",
        "q": "Ai xem được dữ liệu của mình, muốn xoá thì sao?",
        "also": ["xóa dữ liệu", "xóa tài khoản", "bảo mật", "quyền riêng tư", "xin bản sao dữ liệu", "ai thấy số tài khoản của mình"],
        "a": "Chỉ máy đã vào nhóm mới xem được dữ liệu của nhóm. SmashPay không bán dữ liệu.\n\nXoá tài khoản đăng nhập: **Cài đặt của bạn → Xoá tài khoản**. Muốn xem hay xoá phần khác thì bấm “Chưa, hỏi người thật” và ghi tên nhóm, tên của bạn.",
        "go": ["privacy", "Xem Quyền riêng tư"],
    },
    {
        "id": "elo",
        "topic": "di",
        "q": "Điểm xếp hạng tính thế nào?",
        "also": ["điểm elo", "sao điểm mình bị trừ", "lưu kết quả trận", "nhập trận đấu", "bảng xếp hạng"],
        "a": "Ai cũng bắt đầu từ 1.000 điểm. Thắng đội mạnh hơn thì được nhiều, thua đội yếu hơn thì mất nhiều.\n\nLưu trận ở **Trên sân → Nhập trận**. Trận đánh vui thì bật **Trận giao hữu**, điểm không đổi.",
        "go": ["ranking", "Mở Trên sân"],
    },
]

_STOP = set(
    "la thi ma o co khong duoc cho cua minh toi tui ban em anh chi nao gi sao the lam bi va hay hoac voi "
    "nay do kia roi di nhe nha a u ha ho the nao tai vi de ra vao mot cac nhung len xuong khi luc con".split()
)


def norm(text: str) -> str:
    """No accents, lower case, only letters and digits (the same rule as support.js)."""
    flat = unicodedata.normalize("NFD", str(text or "").replace("đ", "d").replace("Đ", "D"))
    flat = "".join(ch for ch in flat if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", " ", flat).strip()


def words(text: str) -> set:
    return {w for w in norm(text).split() if w not in _STOP and len(w) > 1}


def alike(a: str, b: str) -> float:
    x, y = words(a), words(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def group_misses(rows: List[Dict[str, Any]], answered: List[str]) -> List[Dict[str, Any]]:
    """Questions people sent to a human, alike ones together, most asked first. `rows` =
    [{text, who}]; a question the owner already wrote an answer for is left out."""
    heaps: List[Dict[str, Any]] = []
    for row in rows:
        text = str(row["text"]).strip()
        if not words(text) or any(alike(text, q) >= 0.5 for q in answered):
            continue
        heap = next((h for h in heaps if alike(text, h["text"]) >= 0.5), None)
        if heap is None:
            heap = {"text": text, "who": set()}
            heaps.append(heap)
        heap["who"].add(row["who"])
    out = [{"text": h["text"][:160], "n": len(h["who"])} for h in heaps]
    return sorted(out, key=lambda h: -h["n"])
