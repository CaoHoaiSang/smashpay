// Bông dạo chơi: what one phone sees over the days. Run by test_bong.py. No page here: only the
// part of static/bong.js that decides what comes next.
const { choose, pause, isNight, GAGS } = require("./static/bong.js");
const HOUR = 36e5;
const names = Object.keys(GAGS);
let passed = 0, total = 0;
const ok = (name, value) => {
  total++;
  if (value) passed++;
  else console.log("SAI:", name);
};
let s = 7;
const rnd = () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646;

ok("đủ nhiều trò", names.length >= 30);
ok("chỉ chọn trò làm được trên màn hình này", Array.from({ length: 300 }, () => choose(["fish", "cup"], {}, HOUR * 1e5, rnd)).every((n) => n === "fish" || n === "cup"));

// Thirty days, three visits a day, three tricks a visit.
let now = HOUR * 1e5, seen = {}, log = [];
for (let day = 0; day < 30; day++) {
  for (let visit = 0; visit < 3; visit++) {
    for (let k = 0; k < 5; k++) {
      const n = choose(names, seen, now, rnd);
      if (n) { seen[n] = now; log.push([n, now, day]); }
      now += 40 * 1000;
    }
    now += 4 * HOUR;
  }
  now += 12 * HOUR - 6 * 60 * 1000;
}
const by = {};
log.forEach(([n, t]) => (by[n] ||= []).push(t));
ok("không trò nào lặp lại trước giờ nghỉ của nó", Object.entries(by).every(([n, ts]) => ts.every((t, i) => !i || t - ts[i - 1] >= GAGS[n].rest * HOUR)));
ok("một tháng thì thấy hết các trò thường", names.filter((n) => n !== "ufo").every((n) => by[n]));
ok("giấu nút + nhiều nhất ba lần một ngày", by.steal.length <= 90 && by.steal.length >= 15);
ok("UFO hiếm", (by.ufo || []).length <= 5);
const firstWeek = new Set(log.filter(([, , d]) => d < 3).map(([n]) => n));
ok("ba ngày đầu đã thấy nhiều trò khác nhau", firstWeek.size >= 22);
const order = (seed) => { s = seed; let sn = {}, t = HOUR * 1e5; return Array.from({ length: 6 }, () => { const n = choose(names, sn, t, rnd); sn[n] = t; t += 5e4; return n; }).join(); };
ok("hai máy không thấy cùng thứ tự", new Set([11, 222, 3333, 44444, 555555].map(order)).size === 5);

// Someone who keeps watching: never the same trick twice within twenty minutes.
seen = {}; now = HOUR * 1e5; log = [];
for (let k = 0; k < 90; k++) { const n = choose(names, seen, now, rnd); if (n) { ok(`xem lâu: ${n} cách ít nhất 20 phút`, !seen[n] || now - seen[n] > 20 * 6e4); seen[n] = now; log.push(n); } now += 45 * 1000; }
ok("xem lâu vẫn có trò", log.length > 40);

const gaps = Array.from({ length: 400 }, (_, i) => pause(i % 9, rnd));
ok("khoảng nghỉ không đều", new Set(gaps.map((g) => Math.round(g))).size > 25);
ok("trò đầu tới trong 2–7 giây", Array.from({ length: 200 }, () => pause(0, rnd)).every((g) => g >= 2 && g <= 7));
const later = Array.from({ length: 2000 }, (_, i) => pause(1 + (i % 4), rnd));
ok("có lúc nghịch liền hai trò", later.filter((g) => g < 4.1).length > 400 && later.filter((g) => g < 4.1).length < 700);
ok("trung bình mười mấy giây một trò", later.reduce((a, b) => a + b) / later.length > 10 && later.reduce((a, b) => a + b) / later.length < 18);
ok("khuya thì ngủ", isNight(new Date(2026, 11, 22, 23, 0)) && isNight(new Date(2026, 11, 22, 3, 0)) && !isNight(new Date(2026, 11, 22, 21, 0)) && !isNight(new Date(2026, 11, 22, 6, 0)));

console.log(`${passed}/${total} passed`);
process.exit(passed === total ? 0 : 1);
