// Hỏi Bông: does what people really type find the right ready answer, and does Bông stay quiet
// when it has none? Run by test_support.py with the answers on stdin.
const { buildIndex, find, intent } = require("./static/support.js");
const answers = JSON.parse(require("fs").readFileSync(0, "utf8")).answers;
const index = buildIndex(answers);

const RIGHT = [
  ["lỡ bấm đã nhận mà tiền chưa về", "unmark"],
  ["bam nham da nhan", "unmark"],
  ["đánh dấu nhầm người trả rồi", "unmark"],
  ["mình ck rồi mà sao vẫn báo chưa trả", "said"],
  ["chuyển khoản xong báo ở đâu", "said"],
  ["sao ko thấy nút đã nhận", "whomark"],
  ["app tính sai tiền của mình", "wrong"],
  ["nhắc mấy đứa chưa trả tiền sao", "remind"],
  ["đòi tiền sao cho đỡ ngại", "remind"],
  ["mở app ngân hàng không có số tiền", "bankapp"],
  ["quét mã qr không được", "bankapp"],
  ["gom tiền về một người", "gather"],
  ["nước mỗi người uống khác nhau tính sao", "food"],
  ["ai uống nước thì trả thôi được ko", "food"],
  ["giá khách vãng lai", "guest"],
  ["khách nữ trả ít hơn được không", "guest"],
  ["chốt rồi sửa lại tiền sân được không", "reopen"],
  ["buổi bị khóa không sửa được", "reopen"],
  ["đổi giá sân của nhóm", "court"],
  ["tạo link đăng ký buổi tới", "signup"],
  ["ghi tên rồi giờ bận không đi được", "cancel"],
  ["điểm danh qr sao", "checkin"],
  ["doi stk nhan tien", "bank"],
  ["sửa số tài khoản ở đâu", "bank"],
  ["mời thêm người vào nhóm", "invite"],
  ["mã mời ở đâu", "invite"],
  ["mình đổi điện thoại mới mất nhóm rồi", "newphone"],
  ["không vào được nhóm", "cantjoin"],
  ["nhập mã nhóm nó báo sai", "cantjoin"],
  ["xin vào nhóm mà chờ duyệt hoài", "cantjoin"],
  ["phó nhóm làm sao", "roles"],
  ["chuyển trưởng nhóm cho người khác", "roles"],
  ["xóa nhóm", "leave"],
  ["thoát khỏi nhóm", "leave"],
  ["đóng quỹ nhóm thế nào", "fund"],
  ["kho cầu ghi sao", "stock"],
  ["mua ống cầu nhập ở đâu", "stock"],
  ["không nhận được thông báo", "notify"],
  ["bật thông báo trên iphone", "notify"],
  ["có app trên app store không", "install"],
  ["app này có mất phí không", "free"],
  ["smashpay có giữ tiền không", "free"],
  ["xóa dữ liệu của tôi", "data"],
  ["ai thấy số tài khoản của mình", "data"],
  ["điểm elo tính sao", "elo"],
];

// Nothing ready for these: a confident answer would be a wrong one.
const NONE = [
  "hôm nay trời mưa không",
  "bán vợt yonex không shop",
  "ông bà nội tui khỏe không",
  "sân ở quận 7 giá bao nhiêu một giờ",
  "đổi màu tên nhóm",
  "cho mình xin số zalo của admin",
  "thêm môn bóng đá",
  "asdfgh",
  "chào bông",
  "in hóa đơn đỏ",
];

let bad = 0;
let sure = 0;
for (const [text, id] of RIGHT) {
  const hit = find(index, text);
  if (hit.sure) sure += 1;
  const ok = hit.sure ? hit.sure.id === id : hit.maybe.some((a) => a.id === id);
  if (!ok) {
    bad += 1;
    console.log(`SAI  "${text}" → ${hit.sure ? hit.sure.id : `[${hit.maybe.map((a) => a.id)}]`} (cần ${id}, ${(hit.score || 0).toFixed(2)})`);
  } else if (process.env.SHOW) console.log(`${hit.sure ? "chắc" : "gợi ý"} ${(hit.score || 0).toFixed(2)} "${text}" → ${id}`);
}
for (const text of NONE) {
  const hit = find(index, text);
  if (hit.sure) {
    bad += 1;
    console.log(`SAI  "${text}" không có câu nào mà trả lời ${hit.sure.id} (${hit.score.toFixed(2)})`);
  } else if (process.env.SHOW) console.log(`không chắc ${(hit.score || 0).toFixed(2)} "${text}" [${hit.maybe.map((a) => a.id)}]`);
}
for (const a of answers) {
  const hit = find(index, a.q);
  if (!hit.sure || hit.sure.id !== a.id) {
    bad += 1;
    console.log(`SAI  câu của chính nó: ${a.id} → ${hit.sure ? hit.sure.id : "không chắc"}`);
  }
}
for (const [text, want] of [
  ["nhóm này lừa đảo tiền của tui", "scam"],
  ["bấm chốt thì quay hoài không xong", "bug"],
  ["mình góp ý là nên thêm giờ kết thúc", "idea"],
  ["đổi số tài khoản ở đâu", ""],
])
  if (intent(text) !== want) {
    bad += 1;
    console.log(`SAI  ý định "${text}" → ${intent(text)}`);
  }
if (sure < RIGHT.length * 0.6) {
  bad += 1;
  console.log(`SAI  chỉ trả lời thẳng ${sure}/${RIGHT.length} câu`);
}
console.log(`trả lời thẳng ${sure}/${RIGHT.length}, sai ${bad}`);
process.exit(bad ? 1 : 0);
