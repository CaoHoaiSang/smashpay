/* VietQR drawn on the phone (16/12/2026).
 *
 * Before this, every transfer QR in the app was an image from img.vietqr.io: that server
 * received the bank, account number, holder name, amount and note each time a QR opened,
 * and whatever it drew was what people scanned. Now the app writes the VietQR text itself
 * (EMVCo / NAPAS layout) and draws the code here, so the account that gets the money is
 * exactly the one the app shows, and no one else learns it.
 *
 * - payload(): the same text img.vietqr.io encodes (checked character by character in
 *   test_vietqr.py against codes it served), CRC-16/CCITT-FALSE at the end.
 * - matrix(): a port of qr.py (byte mode, level M, versions 1–10). test_vietqr.py checks
 *   it module by module against qr.py, which test_qr.py checks against the `qrcode`
 *   package, and reads the result back with a phone-style reader (zxing).
 *
 * No network, no storage: test_vietqr.py fails if any network or storage call shows up here.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SmashQR = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // Bank code in the app (members.bank_id) -> NAPAS BIN. The app's own list first; the rest
  // so an older or hand-typed code still gets a QR. A 6-digit BIN is used as it is.
  const BANK_BINS = {
    VCB: "970436", TCB: "970407", MB: "970422", ACB: "970416", BIDV: "970418", ICB: "970415",
    VPB: "970432", TPB: "970423", STB: "970403", VIB: "970441", HDB: "970437", OCB: "970448",
    SHB: "970443", MSB: "970426", VBA: "970405", CAKE: "546034", TIMO: "963388", LPB: "970449",
    SEAB: "970440", NAB: "970428", EXB: "970431", EIB: "970431",
    MOMO: "971025", ZALOPAY: "971101", VTLMONEY: "971005", VNPTMONEY: "971011",
    ABB: "970425", BAB: "970409", BVB: "970438", CBB: "970444", COOPBANK: "970446",
    GPB: "970408", IVB: "970434", KLB: "970452", MBV: "970414", NCB: "970419", PGB: "970430",
    PVCB: "970412", SCB: "970429", SGICB: "970400", VAB: "970427", VCCB: "970454",
    VIETBANK: "970433", VRB: "970421", SHBVN: "970424", WVN: "970457",
    UOB: "970458", PBVN: "970439", HLBVN: "970442", SCVN: "970410", HSBC: "458761",
    CIMB: "422589", KBANK: "668888", UBANK: "546035", VIKKI: "970406",
  };
  // EXB is the app's own code for Eximbank (VietQR calls it EIB); every BIN above was checked
  // against VietQR's public bank list (api.vietqr.io/v2/banks) on 16/12/2026.

  const NOTE_MAX = 40; // what img.vietqr.io keeps; every bank app reads it

  function bankBin(bankId) {
    const code = String(bankId || "").trim().toUpperCase();
    if (/^\d{6}$/.test(code)) return code;
    return BANK_BINS[code] || "";
  }

  function plainText(text) {
    return String(text || "")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/đ/g, "d")
      .replace(/Đ/g, "D")
      .replace(/[^A-Za-z0-9 ]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function note(text) {
    return plainText(text).slice(0, NOTE_MAX).trim();
  }

  function field(id, value) {
    const v = String(value);
    return id + String(v.length).padStart(2, "0") + v;
  }

  function crc16(text) {
    let crc = 0xffff;
    for (let i = 0; i < text.length; i++) {
      crc ^= text.charCodeAt(i) << 8;
      for (let b = 0; b < 8; b++) crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
    }
    return crc.toString(16).toUpperCase().padStart(4, "0");
  }

  // The text inside a transfer QR. "" when the bank or the account cannot go into one.
  function payload({ bankId, accountNo, amount, addInfo } = {}) {
    const bin = bankBin(bankId);
    const account = String(accountNo || "").replace(/\s+/g, "");
    if (!bin || !/^[A-Za-z0-9]{1,19}$/.test(account)) return "";
    const money = Math.max(0, Math.round(Number(amount) || 0));
    const memo = note(addInfo);
    let out =
      field("00", "01") +
      field("01", money > 0 ? "12" : "11") +
      field("38", field("00", "A000000727") + field("01", field("00", bin) + field("01", account)) + field("02", "QRIBFTTA")) +
      field("53", "704") +
      (money > 0 ? field("54", String(money)) : "") +
      field("58", "VN") +
      (memo ? field("62", field("08", memo)) : "");
    out += "6304";
    return out + crc16(out);
  }

  // ---------- QR code (port of qr.py) ----------
  const BLOCKS_M = {
    1: [10, [[1, 16]]],
    2: [16, [[1, 28]]],
    3: [26, [[1, 44]]],
    4: [18, [[2, 32]]],
    5: [24, [[2, 43]]],
    6: [16, [[4, 27]]],
    7: [18, [[4, 31]]],
    8: [22, [[2, 38], [2, 39]]],
    9: [22, [[3, 36], [2, 37]]],
    10: [26, [[4, 43], [1, 44]]],
  };
  const ALIGN = { 1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50] };

  const EXP = new Array(512).fill(0);
  const LOG = new Array(256).fill(0);
  (function () {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      EXP[i] = x;
      LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
  })();

  const gfMul = (a, b) => (a === 0 || b === 0 ? 0 : EXP[LOG[a] + LOG[b]]);

  function rsGenerator(degree) {
    let poly = [1];
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      poly.forEach((coef, j) => {
        next[j] ^= coef;
        next[j + 1] ^= gfMul(coef, EXP[i]);
      });
      poly = next;
    }
    return poly;
  }

  function rsRemainder(data, degree) {
    const gen = rsGenerator(degree);
    const rem = data.concat(new Array(degree).fill(0));
    for (let i = 0; i < data.length; i++) {
      const factor = rem[i];
      if (factor) for (let j = 1; j < gen.length; j++) rem[i + j] ^= gfMul(gen[j], factor);
    }
    return rem.slice(data.length);
  }

  const dataCapacity = (version) => BLOCKS_M[version][1].reduce((sum, [count, size]) => sum + count * size, 0);

  function pickVersion(length) {
    for (let v = 1; v <= 10; v++) {
      const countBits = v < 10 ? 8 : 16;
      if (4 + countBits + 8 * length <= dataCapacity(v) * 8) return v;
    }
    throw new Error("Nội dung quá dài để tạo mã QR.");
  }

  function utf8(text) {
    if (typeof TextEncoder !== "undefined") return Array.from(new TextEncoder().encode(text));
    return Array.from(Buffer.from(text, "utf8")); // node without TextEncoder
  }

  function codewords(bytes, version) {
    const countBits = version < 10 ? 8 : 16;
    const bits = [];
    const put = (value, width) => {
      for (let i = 0; i < width; i++) bits.push((value >> (width - 1 - i)) & 1);
    };
    put(0b0100, 4);
    put(bytes.length, countBits);
    bytes.forEach((b) => put(b, 8));
    const capacity = dataCapacity(version) * 8;
    put(0, Math.min(4, capacity - bits.length));
    while (bits.length % 8) bits.push(0);
    const data = [];
    for (let i = 0; i < bits.length; i += 8) data.push(parseInt(bits.slice(i, i + 8).join(""), 2));
    let pad = 0xec;
    while (data.length < capacity / 8) {
      data.push(pad);
      pad = pad === 0xec ? 0x11 : 0xec;
    }
    const [ecLen, groups] = BLOCKS_M[version];
    const blocks = [];
    let start = 0;
    groups.forEach(([count, size]) => {
      for (let i = 0; i < count; i++) {
        blocks.push(data.slice(start, start + size));
        start += size;
      }
    });
    const ecc = blocks.map((block) => rsRemainder(block, ecLen));
    const out = [];
    const longest = Math.max(...blocks.map((b) => b.length));
    for (let i = 0; i < longest; i++) blocks.forEach((b) => i < b.length && out.push(b[i]));
    for (let i = 0; i < ecLen; i++) ecc.forEach((e) => out.push(e[i]));
    return out;
  }

  const MASKS = [
    (r, c) => (r + c) % 2 === 0,
    (r) => r % 2 === 0,
    (r, c) => c % 3 === 0,
    (r, c) => (r + c) % 3 === 0,
    (r, c) => (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0,
    (r, c) => ((r * c) % 2) + ((r * c) % 3) === 0,
    (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2 === 0,
    (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2 === 0,
  ];

  function makeGrid(version) {
    const size = 17 + 4 * version;
    const dark = Array.from({ length: size }, () => new Array(size).fill(false));
    const fixed = Array.from({ length: size }, () => new Array(size).fill(false));
    const set = (r, c, d) => {
      dark[r][c] = d;
      fixed[r][c] = true;
    };

    function drawFormat(mask) {
      const n = size;
      const data = (0 << 3) | mask; // level M
      let rem = data;
      for (let i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >> 9) * 0x537);
      const bits = ((data << 10) | rem) ^ 0x5412;
      const bit = (i) => ((bits >> i) & 1) === 1;
      for (let i = 0; i < 6; i++) set(i, 8, bit(i));
      set(7, 8, bit(6));
      set(8, 8, bit(7));
      set(8, 7, bit(8));
      for (let i = 9; i < 15; i++) set(8, 14 - i, bit(i));
      for (let i = 0; i < 8; i++) set(8, n - 1 - i, bit(i));
      for (let i = 8; i < 15; i++) set(n - 15 + i, 8, bit(i));
      set(n - 8, 8, true);
    }

    function drawFunctionPatterns() {
      const n = size;
      for (let i = 0; i < n; i++) {
        set(6, i, i % 2 === 0);
        set(i, 6, i % 2 === 0);
      }
      [[3, 3], [3, n - 4], [n - 4, 3]].forEach(([row, col]) => {
        for (let dr = -4; dr <= 4; dr++)
          for (let dc = -4; dc <= 4; dc++) {
            const r = row + dr;
            const c = col + dc;
            if (r >= 0 && r < n && c >= 0 && c < n) {
              const dist = Math.max(Math.abs(dr), Math.abs(dc));
              set(r, c, dist !== 2 && dist !== 4);
            }
          }
      });
      const spots = ALIGN[version];
      const last = spots.length - 1;
      spots.forEach((row, i) =>
        spots.forEach((col, j) => {
          if ((i === 0 && j === 0) || (i === 0 && j === last) || (i === last && j === 0)) return;
          for (let dr = -2; dr <= 2; dr++)
            for (let dc = -2; dc <= 2; dc++) set(row + dr, col + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1);
        })
      );
      drawFormat(0);
      if (version >= 7) {
        let rem = version;
        for (let i = 0; i < 12; i++) rem = (rem << 1) ^ ((rem >> 11) * 0x1f25);
        const bits = (version << 12) | rem;
        for (let i = 0; i < 18; i++) {
          const b = ((bits >> i) & 1) === 1;
          const a = n - 11 + (i % 3);
          const c = Math.floor(i / 3);
          set(c, a, b);
          set(a, c, b);
        }
      }
    }

    function drawData(words) {
      const n = size;
      let i = 0;
      const total = words.length * 8;
      let right = n - 1;
      while (right >= 1) {
        if (right === 6) right = 5;
        const upward = ((right + 1) & 2) === 0;
        for (let vert = 0; vert < n; vert++) {
          const row = upward ? n - 1 - vert : vert;
          for (let j = 0; j < 2; j++) {
            const col = right - j;
            if (!fixed[row][col] && i < total) {
              dark[row][col] = ((words[i >> 3] >> (7 - (i & 7))) & 1) === 1;
              i += 1;
            }
          }
        }
        right -= 2;
      }
    }

    function applyMask(mask) {
      const test = MASKS[mask];
      for (let r = 0; r < size; r++) for (let c = 0; c < size; c++) if (!fixed[r][c] && test(r, c)) dark[r][c] = !dark[r][c];
    }

    return { dark, drawFunctionPatterns, drawData, applyMask, drawFormat };
  }

  function penalty(grid) {
    const n = grid.length;
    let score = 0;
    const cols = grid[0].map((_, c) => grid.map((row) => row[c]));
    grid.concat(cols).forEach((line) => {
      let run = 0;
      let prev = null;
      line.forEach((cell) => {
        if (cell === prev) run += 1;
        else {
          if (run >= 5) score += run - 2;
          run = 1;
          prev = cell;
        }
      });
      if (run >= 5) score += run - 2;
      const text = line.map((c) => (c ? "1" : "0")).join("");
      ["10111010000", "00001011101"].forEach((pattern) => {
        let at = text.indexOf(pattern);
        while (at !== -1) {
          score += 40;
          at = text.indexOf(pattern, at + 1);
        }
      });
    });
    for (let r = 0; r < n - 1; r++)
      for (let c = 0; c < n - 1; c++) {
        const v = grid[r][c];
        if (v === grid[r][c + 1] && v === grid[r + 1][c] && v === grid[r + 1][c + 1]) score += 3;
      }
    let dark = 0;
    grid.forEach((row) => row.forEach((cell) => (dark += cell ? 1 : 0)));
    score += 10 * Math.floor(Math.abs(dark * 20 - n * n * 10) / (n * n));
    return score;
  }

  function matrix(text, mask, version) {
    const bytes = utf8(String(text));
    const v = version || pickVersion(bytes.length);
    const words = codewords(bytes, v);
    let best = null;
    const candidates = mask === undefined || mask === null ? [0, 1, 2, 3, 4, 5, 6, 7] : [mask];
    candidates.forEach((m) => {
      const grid = makeGrid(v);
      grid.drawFunctionPatterns();
      grid.drawData(words);
      grid.applyMask(m);
      grid.drawFormat(m);
      const score = candidates.length > 1 ? penalty(grid.dark) : 0;
      if (best === null || score < best[0]) best = [score, grid.dark];
    });
    return best[1];
  }

  function svg(text, { quiet = 4, size = 400 } = {}) {
    const grid = matrix(text);
    const n = grid.length;
    const total = n + 2 * quiet;
    const parts = [];
    grid.forEach((row, r) => {
      let c = 0;
      while (c < n) {
        if (row[c]) {
          const start = c;
          while (c < n && row[c]) c += 1;
          parts.push(`M${start + quiet} ${r + quiet}h${c - start}v1h-${c - start}z`);
        } else c += 1;
      }
    });
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${total} ${total}" shape-rendering="crispEdges">` +
      `<rect width="${total}" height="${total}" fill="#fff"/><path fill="#111" d="${parts.join("")}"/></svg>`
    );
  }

  // Shown instead of a code when the bank is not one the app knows: the account is still on screen.
  function placeholderSvg() {
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">' +
      '<rect width="400" height="400" rx="28" fill="#f1f5f9"/>' +
      '<text x="200" y="190" text-anchor="middle" font-family="sans-serif" font-size="26" font-weight="700" fill="#334155">Chưa vẽ được mã QR</text>' +
      '<text x="200" y="230" text-anchor="middle" font-family="sans-serif" font-size="22" fill="#64748b">Chuyển theo số tài khoản</text></svg>'
    );
  }

  const dataUrl = (markup) => "data:image/svg+xml;charset=utf-8," + encodeURIComponent(markup);

  // What <img src> takes: the transfer QR, or the placeholder.
  function transferImage(details) {
    const text = payload(details);
    return dataUrl(text ? svg(text) : placeholderSvg());
  }

  // Draws the code straight onto a canvas (pictures to share), white quiet zone included.
  function drawOnCanvas(ctx, text, x, y, width) {
    const grid = matrix(text);
    const n = grid.length;
    const quiet = 4;
    const cell = width / (n + 2 * quiet);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x, y, width, width);
    ctx.fillStyle = "#111111";
    grid.forEach((row, r) =>
      row.forEach((dark, c) => {
        if (dark) ctx.fillRect(Math.floor(x + (c + quiet) * cell), Math.floor(y + (r + quiet) * cell), Math.ceil(cell), Math.ceil(cell));
      })
    );
  }

  return { BANK_BINS, bankBin, note, crc16, payload, matrix, svg, transferImage, drawOnCanvas };
});
