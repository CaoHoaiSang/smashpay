/* SmashPay badminton advisor (#tu-van): racket picker today, more topics as tabs.
 * Lazy-loaded by app.js (loadAdvisorScript) the first time someone opens the advisor.
 * Uses app.js globals: escapeHtml, vnd, showToast, trackMonetizationEvent, iconImg.
 * Tabs: racket picker and shoes/strings/shuttles (API-scored), rules explainer (static, searchable).
 * Exposes window.SmashAdvisor.open(tab, opts), .leave() and .answers().
 * Tells window.SmashTaste (static/taste.js, on this phone only) which answers were really
 * chosen, so the app can one day ask "Có phải bạn đánh kiểu này?" instead of guessing. */
(function () {
  "use strict";

  const STORE_KEY = "smashpay.advisor";
  const RACKET_QUESTIONS = [
    {
      key: "level",
      label: "Trình độ của bạn",
      options: [
        ["new", "Mới tập", "dưới 6 tháng"],
        ["casual", "Phong trào", "đánh vui đều đặn"],
        ["intermediate", "Khá", "đập, phông cuối sân tốt"],
        ["advanced", "Thi đấu", "đánh giải, kỹ thuật vững"],
      ],
    },
    {
      key: "style",
      label: "Bạn thích đánh kiểu nào?",
      options: [
        ["attack", "Tấn công", "thích đập, ép cuối sân"],
        ["defense", "Phòng thủ", "phản tạt, chặn lưới nhanh"],
        ["allround", "Toàn diện", "công thủ đều"],
        ["control", "Điều cầu", "bỏ nhỏ, đặt cầu"],
      ],
    },
    {
      key: "format",
      label: "Hay đánh",
      options: [
        ["doubles", "Đánh đôi"],
        ["singles", "Đánh đơn"],
        ["both", "Cả hai"],
      ],
    },
    {
      key: "strength",
      label: "Sức tay",
      options: [
        ["weak", "Hơi yếu"],
        ["normal", "Bình thường"],
        ["strong", "Khỏe"],
      ],
    },
    {
      key: "budget",
      label: "Ngân sách cho cây vợt",
      options: [
        ["u700", "Dưới 700k"],
        ["700_1500", "700k – 1,5 triệu"],
        ["1500_3000", "1,5 – 3 triệu"],
        ["3000p", "Trên 3 triệu"],
      ],
    },
    {
      key: "brand",
      label: "Hãng yêu thích",
      options: [
        ["any", "Hãng nào cũng được"],
        ["yonex", "Yonex"],
        ["lining", "Li-Ning"],
        ["victor", "Victor"],
        ["budget", "Hãng giá tốt"],
      ],
    },
  ];
  const DEFAULT_ANSWERS = {
    level: "casual",
    style: "allround",
    format: "doubles",
    strength: "normal",
    budget: "700_1500",
    brand: "any",
    pain: false,
  };

  // Topics shown as tabs. Each one renders itself into its own panel the first time it opens.
  const TABS = [
    { id: "racket", label: "Vợt", icon: "racket", render: renderRacketPanel },
    { id: "gear", label: "Giày · Cước · Cầu", icon: "shoe", render: renderGearPanel },
    { id: "practice", label: "Đồ tập", icon: "coach", render: renderPracticePanel },
    { id: "rules", label: "Luật", icon: "rulebook", render: renderRulesPanel },
  ];

  const adv = {
    tab: "racket",
    answers: loadAnswers(),
    result: null,
    seq: 0,
    timer: null,
    rendered: {},
    info: null, // GET /api/advisor/info: brands per kind, counts, new products
    openRow: null, // the result row opened in place
    compare: [], // the 2 racket ids side by side
    comparing: null, // the racket whose "So với cây nào?" list is open
  };

  function loadAnswers() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
      return { ...DEFAULT_ANSWERS, ...(saved && typeof saved === "object" ? saved.racket || {} : {}) };
    } catch (_) {
      return { ...DEFAULT_ANSWERS };
    }
  }

  function saveAnswers() {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify({ racket: adv.answers, gear: gear.answers }));
    } catch (_) {}
  }

  function shortVnd(n) {
    const value = Number(n) || 0;
    if (value >= 1_000_000) {
      const m = Math.round(value / 100_000) / 10;
      return `${String(m).replace(".", ",")}tr`;
    }
    return `${Math.round(value / 1000)}k`;
  }

  function priceRange(range) {
    if (!Array.isArray(range) || range.length < 2) return "";
    return range[0] === range[1] ? shortVnd(range[0]) : `${shortVnd(range[0])} – ${shortVnd(range[1])}`;
  }

  // ---------- shell ----------

  function body() {
    return document.getElementById("advisor-body");
  }

  function renderShell() {
    const root = body();
    if (!root || root.dataset.ready === "1") return;
    root.dataset.ready = "1";
    const tabs = `<div class="adv-seg-wrap"><div class="adv-seg" role="tablist" aria-label="Chủ đề tư vấn">${TABS.map(
      (t) =>
        `<button type="button" class="adv-seg-btn" role="tab" data-advisor-tab="${t.id}" aria-selected="false">${iconImg(t.icon)}<span>${escapeHtml(
          t.label
        )}</span></button>`
    ).join("")}</div></div>`;
    root.innerHTML = `${tabs}<div id="advisor-taste" class="advisor-taste"></div>${TABS.map(
      (t) => `<div class="advisor-panel hidden" id="advisor-panel-${t.id}" role="tabpanel"></div>`
    ).join("")}`;
    root.addEventListener("click", onClick);
    root.addEventListener("change", onChange);
    // A photo that does not load (taken down meanwhile): the drawing in the tile, nothing in
    // the open row. `error` does not bubble, so listen while it goes down.
    root.addEventListener(
      "error",
      (e) => {
        const img = e.target;
        if (!(img instanceof HTMLImageElement)) return;
        if (img.dataset.advArt) {
          img.src = img.dataset.advArt;
          delete img.dataset.advArt;
          img.closest(".adv-thumb")?.classList.add("is-drawn");
        } else if (img.closest(".adv-photo")) {
          img.closest(".adv-photo").remove();
        }
      },
      true
    );
  }

  function switchTab(id) {
    const tab = TABS.find((t) => t.id === id) || TABS[0];
    adv.tab = tab.id;
    document.querySelectorAll("#advisor-body [data-advisor-tab]").forEach((btn) => {
      const on = btn.dataset.advisorTab === tab.id;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
    TABS.forEach((t) => {
      const panel = document.getElementById(`advisor-panel-${t.id}`);
      if (panel) panel.classList.toggle("hidden", t.id !== tab.id);
    });
    if (!adv.rendered[tab.id]) {
      adv.rendered[tab.id] = true;
      tab.render(document.getElementById(`advisor-panel-${tab.id}`));
    }
    beginTaste();
  }

  // ---------- "Hồ sơ cầu lông của tôi" (static/taste.js) ----------

  const TASTE_LOOK_MS = 21000; // just past taste.js LOOK_SECONDS

  function taste() {
    return window.SmashTaste || null;
  }

  function tasteTopic() {
    if (adv.tab === "racket") return "racket";
    return adv.tab === "gear" ? gear.kind : "";
  }

  function tasteAnswers(topic) {
    return topic === "racket" ? adv.answers : gear.answers[topic] || {};
  }

  // The form now on screen starts a visit (and ends the one before).
  function beginTaste() {
    const topic = tasteTopic();
    taste()?.begin(topic, tasteAnswers(topic));
    showTasteSlot();
  }

  function touchTaste(topic, key) {
    taste()?.touch(topic, key, tasteAnswers(topic));
    showTasteSlot();
  }

  // The question may become due while the person reads the result: look again after a while.
  function showTasteSlot() {
    clearTimeout(adv.tasteTimer);
    if (typeof window.renderAdvisorTaste !== "function") return;
    window.renderAdvisorTaste();
    adv.tasteTimer = setTimeout(() => {
      if (!document.getElementById("modal-advisor")?.classList.contains("hidden")) window.renderAdvisorTaste();
    }, TASTE_LOOK_MS);
  }

  function leave() {
    clearTimeout(adv.tasteTimer);
    taste()?.end();
  }

  // Fill the forms from a saved profile (only the questions the profile knows).
  function applyProfile(values) {
    const t = taste();
    if (!t || !values) return;
    Object.assign(adv.answers, t.answersFor("racket", values));
    ["shoes", "strings"].forEach((kind) => Object.assign(gear.answers[kind], t.answersFor(kind, values)));
    saveAnswers();
    adv.rendered = {};
  }

  function open(tab, opts) {
    renderShell();
    // 20/12/2026: the Pickleball switch was turned on / off since Luật was drawn: draw it again so
    // the Cầu lông · Pickleball chips come and go with the switch.
    if (adv.rendered.rules && adv.rulesSportOn !== multiSportNow()) adv.rendered.rules = false;
    if (opts && opts.profile) applyProfile(opts.profile);
    if (opts && opts.gearKind && GEAR_FORMS[opts.gearKind]) gear.kind = opts.gearKind;
    if (opts && opts.practiceFocus) {
      practice.focus = String(opts.practiceFocus);
      practice.problem = "";
      practice.asked = true; // the row it came from already chose the part
      practice.openItem = "";
      if (adv.rendered.practice) renderPracticeBody();
    }
    if (opts && opts.practiceProblem) {
      // Opened from the body log tips ("Đau khuỷu / cổ tay"): the problem chip picked.
      practice.problem = String(opts.practiceProblem);
      practice.problemsOpen = true;
      practice.asked = true;
      practice.openItem = "";
      if (adv.rendered.practice) renderPracticeBody();
    }
    switchTab(tab || adv.tab);
    if (opts && opts.practiceFocus) {
      // Opened from "Đồ tập hỗ trợ phần này": start at the top, the chosen part showing.
      let el = body();
      while (el && el !== document.body && el.scrollHeight <= el.clientHeight + 2) el = el.parentElement;
      if (el && el !== document.body) el.scrollTop = 0;
    }
  }

  // ---------- shared pieces (19/12/2026 redesign: compact rows, "Vì …", Mới, any brand) ----------

  async function loadInfo() {
    if (adv.info || adv.infoBusy) return;
    adv.infoBusy = true;
    try {
      const res = await fetch("/api/advisor/info");
      if (res.ok) {
        adv.info = await res.json();
        refreshBrandRows();
        document.querySelectorAll("[data-adv-count]").forEach((el) => {
          el.textContent = catalogLine(el.dataset.advCount);
        });
      }
    } catch (_) {
      /* brand chips keep the built-in list */
    } finally {
      adv.infoBusy = false;
    }
  }

  const KIND_OF = { racket: "racket", shoes: "shoe", strings: "string", shuttles: "shuttle" };
  const KIND_WORD = { racket: "mẫu vợt", shoe: "mẫu giày", string: "loại cước", shuttle: "loại cầu" };

  function catalogLine(kind) {
    const info = adv.info;
    if (!info || !info.counts) return "";
    const n = Number(info.counts[kind] || 0);
    const brands = (info.brands && info.brands[kind]) || [];
    if (!n) return "";
    return `${n} ${KIND_WORD[kind]} từ ${brands.length} hãng · cập nhật hằng tuần`;
  }

  function brandOptions(kind) {
    const list = (adv.info && adv.info.brands && adv.info.brands[kind]) || null;
    const out = [["any", "Tất cả"]];
    if (list) list.forEach((b) => out.push([b.key, b.name]));
    else if (kind === "racket") out.push(["yonex", "Yonex"], ["lining", "Li-Ning"], ["victor", "Victor"]);
    if (kind === "racket") out.push(["budget", "Hãng giá tốt"]);
    return out;
  }

  function brandQuestion(kind) {
    return { key: "brand", label: "Hãng", options: brandOptions(kind) };
  }

  function refreshBrandRows() {
    document.querySelectorAll("[data-brand-row]").forEach((row) => {
      const kind = row.dataset.brandRow;
      const attr = row.dataset.attr;
      const current = attr === "q" ? adv.answers.brand : (gear.answers[gear.kind] || {}).brand || "any";
      row.outerHTML = questionRow(brandQuestion(kind), current, attr, kind);
    });
  }

  function questionRow(q, current, attr, brandKind) {
    const active = q.options.find((o) => o[0] === current);
    const brandAttrs = brandKind ? ` data-brand-row="${brandKind}" data-attr="${attr}"` : "";
    return `
      <div class="adv-q" data-qrow="${q.key}"${brandAttrs}>
        <div class="adv-q-head"><span>${escapeHtml(q.label)}</span><small>${active && active[2] ? escapeHtml(active[2]) : ""}</small></div>
        <div class="adv-chips" role="group" aria-label="${escapeHtml(q.label)}">${q.options
          .map(
            ([value, label, hint]) =>
              `<button type="button" class="advisor-chip${current === value ? " active" : ""}" data-${attr}="${q.key}" data-v="${escapeHtml(
                value
              )}"${hint ? ` data-hint="${escapeHtml(hint)}"` : ""} aria-pressed="${current === value ? "true" : "false"}">${escapeHtml(label)}</button>`
          )
          .join("")}</div>
      </div>`;
  }

  // After a tap: mark the chip, show its hint, keep it in view inside the scrolling row.
  function markChip(chip) {
    const row = chip.closest(".adv-q");
    chip.parentElement.querySelectorAll(".advisor-chip").forEach((el) => {
      const on = el === chip;
      el.classList.toggle("active", on);
      el.setAttribute("aria-pressed", on ? "true" : "false");
    });
    const hint = row?.querySelector(".adv-q-head small");
    if (hint) hint.textContent = chip.dataset.hint || "";
    const strip = chip.parentElement;
    if (strip.scrollWidth > strip.clientWidth) {
      const left = chip.offsetLeft - (strip.clientWidth - chip.offsetWidth) / 2;
      strip.scrollTo({ left: Math.max(0, left), behavior: "smooth" });
    }
  }

  function switchRow(id, title, small, on, attrs) {
    return `
      <label class="adv-switch-row" for="${id}">
        <span><strong>${escapeHtml(title)}</strong>${small ? `<small>${escapeHtml(small)}</small>` : ""}</span>
        <input type="checkbox" class="adv-switch" id="${id}" ${attrs || ""} ${on ? "checked" : ""} />
      </label>`;
  }

  function lowerFirst(text) {
    const t = String(text || "");
    return t ? t.charAt(0).toLowerCase() + t.slice(1) : "";
  }

  function hasPrice(range) {
    return Array.isArray(range) && Number(range[1]) > 0;
  }

  function priceShort(range) {
    if (!hasPrice(range)) return "Xem giá";
    const [lo, hi] = range.map(Number);
    return lo === hi ? shortVnd(lo) : `${shortVnd(lo)}–${shortVnd(hi)}`;
  }

  function scoreRing(score) {
    const s = Math.max(0, Math.min(100, Math.round(Number(score) || 0)));
    return `<span class="adv-ring" style="--p:${s}" aria-label="${s}% hợp với bạn"><b>${s}<i>%</i></b></span>`;
  }

  function badgeHtml(p) {
    if (p.upgrade) return `<i class="adv-badge is-up">Nhỉnh hơn ngân sách</i>`;
    if (p.cheaper) return `<i class="adv-badge is-save">Tiết kiệm</i>`;
    return "";
  }

  // "Xem trên TikTok Shop" (api/tiktok_links.py): only when the site owner pasted a link for
  // this product and the switch is on. The player picks the shop; neither is the "main" one.
  function ttHref(p) {
    return p && typeof p.tiktok_url === "string" && /^https:\/\//.test(p.tiktok_url) ? p.tiktok_url : "";
  }

  function buyHtml(p, words) {
    const tt = ttHref(p);
    if (tt) {
      return `
      <div class="adv-buy">
        <div class="adv-buy-price"><small>Giá tham khảo</small><strong>${escapeHtml(hasPrice(p.price_vnd) ? priceRange(p.price_vnd) : "Chưa có — xem ở shop")}</strong></div>
      </div>
      <div class="adv-buy-shops">
        <a class="btn btn-primary btn-sm" href="${escapeHtml(p.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(p.id || "")}">Xem trên Shopee</a>
        <a class="btn btn-primary btn-sm" href="${escapeHtml(tt)}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(`tt_${p.id || ""}`.slice(0, 40))}">Xem trên TikTok Shop</a>
      </div>
      <p class="adv-aff"><span class="ad-label">Link tiếp thị</span> Mua ở sàn nào là do bạn chọn · giá bạn trả không đổi</p>`;
    }
    return `
      <div class="adv-buy">
        <div class="adv-buy-price"><small>Giá tham khảo</small><strong>${escapeHtml(hasPrice(p.price_vnd) ? priceRange(p.price_vnd) : "Chưa có — xem ở shop")}</strong></div>
        <a class="btn btn-primary btn-sm" href="${escapeHtml(p.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(
          p.id || ""
        )}">${escapeHtml(words || "Xem giá trên Shopee")}</a>
      </div>
      <p class="adv-aff"><span class="ad-label">Link tiếp thị</span> Mở trang tìm kiếm Shopee · giá bạn trả không đổi</p>`;
  }

  // The "Vì …" line says what sets this pick apart: a reason every row shares says nothing.
  function distinctReason(p, all) {
    const reasons = p.reasons || [];
    if (!all || all.length < 2) return reasons[0] || "";
    const shared = (t) => all.every((x) => (x.reasons || []).includes(t));
    return reasons.find((t) => !shared(t)) || "";
  }

  // ---------- the brand's own photo (19/12/2026, chủ web: người chơi nhìn dáng vợt mới chọn) ----------
  // A copy kept on SmashPay's server (api/advisor_images.py): the phone never calls the brand's
  // site. A list where some product has a photo gives every row a tile, the app's drawing when
  // there is none, so the rows stay aligned.
  const KIND_ART = {
    rackets: "/static/img/icons/racket.svg",
    racket: "/static/img/icons/racket.svg",
    shoes: "/static/img/icons/shoe.svg",
    strings: "/static/img/aff/string.svg",
    shuttles: "/static/img/icons/tube.svg",
  };

  function hasPhoto(p) {
    return !!(p && p.image && typeof p.image.src === "string" && p.image.src.startsWith("/api/advisor/images/"));
  }

  function anyPhoto(list) {
    return (list || []).some(hasPhoto);
  }

  function photoTile(p, kind, small) {
    const art = KIND_ART[kind] || KIND_ART.rackets;
    return hasPhoto(p)
      ? `<span class="adv-thumb${small ? " is-small" : ""}"><img src="${escapeHtml(p.image.src)}" alt="" loading="lazy" decoding="async" data-adv-art="${escapeHtml(art)}" /></span>`
      : `<span class="adv-thumb is-drawn${small ? " is-small" : ""}"><img src="${escapeHtml(art)}" alt="" aria-hidden="true" /></span>`;
  }

  // No photo here (a brand's photos are the brand's: they stay off until SmashPay may show
  // them): a tap away on Google Images instead, so the shape and colours can still be seen.
  const PHOTO_WORDS = { rackets: "vợt cầu lông", racket: "vợt cầu lông", shoes: "giày cầu lông", strings: "cước cầu lông", shuttles: "quả cầu lông" };

  function photoSearchHtml(p, kind) {
    const name = `${p.brand || ""} ${p.model || ""}`.replace(/\([^)]*\)/g, " ").replace(/\s+/g, " ").trim();
    if (!name) return "";
    const url = `https://www.google.com/search?tbm=isch&q=${encodeURIComponent(`${PHOTO_WORDS[kind] || PHOTO_WORDS.rackets} ${name}`)}`;
    return `<a class="adv-seephoto" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" data-adv-seephoto="1">
        <img src="/static/img/icons/picture.svg" alt="" aria-hidden="true" />
        <span><strong>Xem ảnh thật</strong><small>Mở Google Hình ảnh</small></span><span class="sf-chev" aria-hidden="true"></span>
      </a>`;
  }

  // The big photo at the top of an open row, with whose photo it is and a link to its page.
  function photoHtml(p, kind) {
    if (!hasPhoto(p)) return photoSearchHtml(p, kind);
    const page = typeof p.image.page === "string" && p.image.page.startsWith("https://") ? p.image.page : "";
    return `
      <figure class="adv-photo">
        <span class="adv-photo-frame"><img src="${escapeHtml(p.image.src)}" alt="${escapeHtml(`${p.brand || ""} ${p.model || ""}`.trim())}" loading="lazy" decoding="async" /></span>
        <figcaption>${escapeHtml(p.image.credit || `Ảnh: ${p.brand || "hãng"}`)}${
          page ? ` · <a href="${escapeHtml(page)}" target="_blank" rel="noopener noreferrer">Xem trên trang hãng ↗</a>` : ""
        }</figcaption>
      </figure>`;
  }

  function pickRow(p, i, opts) {
    const id = String(p.id || `${p.brand}-${p.model}`);
    const open = adv.openRow === id;
    const reason = distinctReason(p, opts && opts.all);
    const why = reason ? `Vì ${lowerFirst(reason)}` : p.note || "";
    p._noteShown = !reason; // the detail does not repeat the note
    const photos = !!(opts && opts.photos);
    const list = (opts && opts.all) || [];
    const others = p.other_brand && i > 0 && !list[i - 1]?.other_brand ? `<p class="adv-other-brands">Hãng khác để so sánh</p>` : "";
    return `${others}
      <div class="adv-row${open ? " is-open" : ""}${i === 0 ? " is-top" : ""}${photos ? " has-photo" : ""}" data-row="${escapeHtml(id)}">
        <button type="button" class="adv-row-main" data-adv-row="${escapeHtml(id)}" aria-expanded="${open ? "true" : "false"}">
          ${photos ? photoTile(p, opts.kind) : scoreRing(p.score)}
          <span class="adv-row-text">
            <span class="adv-row-top"><small>${escapeHtml(p.brand || "")}</small>${p.fresh ? `<i class="adv-new">Mới</i>` : ""}${badgeHtml(p)}</span>
            <strong>${escapeHtml(opts && opts.display ? displayName(p.brand, p.model) : p.model || "")}</strong>
            ${why ? `<span class="adv-why">${escapeHtml(why)}</span>` : ""}
          </span>
          <span class="adv-row-side">${photos ? scoreRing(p.score) : ""}<span class="adv-price">${escapeHtml(priceShort(p.price_vnd))}</span>${
            opts && opts.extra ? `<small class="adv-row-extra">${escapeHtml(opts.extra(p))}</small>` : ""
          }</span>
          <span class="sf-chev" aria-hidden="true"></span>
        </button>
        ${open ? `<div class="adv-detail">${photoHtml(p, opts && opts.kind)}${opts && opts.detail ? opts.detail(p) : ""}</div>` : ""}
      </div>`;
  }

  // ---------- racket picker ----------

  function renderRacketPanel(panel) {
    if (!panel) return;
    const a = adv.answers;
    panel.innerHTML = `
      <p class="adv-lead"><img src="/static/img/aff/racket.svg" alt="" aria-hidden="true" /><span><strong>Chạm vài ý — gợi ý đổi ngay</strong><small data-adv-count="racket">${escapeHtml(
        catalogLine("racket") || "So thông số vợt với lối chơi của bạn"
      )}</small></span></p>
      <section class="adv-block">
        <div class="adv-group">
          ${RACKET_QUESTIONS.filter((q) => q.key !== "brand")
            .map((q) => questionRow(q, a[q.key], "q"))
            .join("")}
          ${questionRow(brandQuestion("racket"), a.brand, "q", "racket")}
          ${switchRow("advisor-pain", "Hay đau cổ tay / khuỷu tay", "Ưu tiên vợt êm, nhẹ, căng cước thấp", a.pain)}
        </div>
      </section>
      <div id="advisor-result" class="advisor-result" aria-live="polite">
        <p class="muted small advisor-loading">Đang tìm vợt hợp với bạn…</p>
      </div>
      <button type="button" class="advisor-peek hidden" id="advisor-peek" data-advisor-peek="1"></button>
    `;
    const result = document.getElementById("advisor-result");
    if (result && "IntersectionObserver" in window) {
      new IntersectionObserver(
        (entries) => {
          adv.resultsInView = entries.some((en) => en.isIntersecting);
          document.getElementById("advisor-peek")?.classList.toggle("is-away", adv.resultsInView);
        },
        { root: document.querySelector("#modal-advisor .modal-card"), threshold: 0.05 }
      ).observe(result);
    }
    loadInfo();
    requestRacket();
  }

  function requestRacket() {
    clearTimeout(adv.timer);
    adv.timer = setTimeout(fetchRacket, 120);
  }

  async function fetchRacket() {
    const seq = ++adv.seq;
    const box = document.getElementById("advisor-result");
    box?.classList.add("is-busy");
    try {
      const res = await fetch("/api/advisor/racket", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(adv.answers),
      });
      const data = await res.json().catch(() => ({}));
      if (seq !== adv.seq) return;
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Chưa lấy được gợi ý, thử lại sau.");
      adv.result = data;
      const ids = (data.rackets || []).map((r) => r.id);
      adv.compare = adv.compare.filter((id) => ids.includes(id));
      if (adv.openRow && !ids.includes(adv.openRow) && !(data.strings || []).some((s) => s.id === adv.openRow)) adv.openRow = null;
      renderRacketResult(data);
    } catch (err) {
      if (seq !== adv.seq) return;
      if (box) box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message || "Mất kết nối, thử lại nhé.")}</p>`;
    } finally {
      if (seq === adv.seq) box?.classList.remove("is-busy");
    }
  }

  function specTiles(profile) {
    const tiles = [
      ["Trọng lượng", profile.weight_text],
      ["Cân bằng", profile.balance_text],
      ["Độ cứng", profile.flex_text],
      ["Căng cước", `${profile.tension[0]}–${profile.tension[1]} lbs`],
    ];
    return tiles.map(([k, v]) => `<div class="adv-spec"><small>${escapeHtml(k)}</small><strong>${escapeHtml(v)}</strong></div>`).join("");
  }

  function racketDetail(r) {
    const tags = [
      r.weights && r.weights.length ? r.weights.join(" / ") : "",
      r.balance_text,
      r.flex_text,
      r.max_tension_lbs ? `căng tối đa ${r.max_tension_lbs} lbs` : "",
      r.arm_friendly ? "êm tay" : "",
    ].filter(Boolean);
    const others = ((adv.result && adv.result.rackets) || []).filter((x) => x.id !== r.id);
    const picking = adv.comparing === r.id;
    return `
      ${tags.length ? `<div class="adv-tags">${tags.map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>` : ""}
      ${r.note && !r._noteShown ? `<p class="adv-note">${escapeHtml(r.note)}</p>` : ""}
      ${
        (r.reasons || []).length || (r.cautions || []).length
          ? `<ul class="adv-reasons">${(r.reasons || []).map((t) => `<li class="is-ok">${escapeHtml(t)}</li>`).join("")}${(r.cautions || [])
              .map((t) => `<li class="is-warn">${escapeHtml(t)}</li>`)
              .join("")}</ul>`
          : ""
      }
      ${buyHtml(r)}
      ${
        others.length
          ? `<button type="button" class="adv-compare-toggle${picking ? " is-on" : ""}" data-adv-compare="${escapeHtml(r.id)}" aria-expanded="${picking ? "true" : "false"}">So sánh với vợt khác<span class="sf-chev" aria-hidden="true"></span></button>
      ${
        picking
          ? `<div class="adv-vs" role="group" aria-label="So với cây nào?"><p>So với cây nào?</p>${others
              .map((x) => `<button type="button" class="advisor-chip" data-adv-with="${escapeHtml(x.id)}">${escapeHtml(`${x.brand} ${x.model}`)}</button>`)
              .join("")}</div>`
          : ""
      }`
          : ""
      }`;
  }

  function compareCard(rackets) {
    if (adv.compare.length < 2) return "";
    const [a, b] = adv.compare.map((id) => rackets.find((r) => r.id === id));
    if (!a || !b) return "";
    const rows = [
      ["Hợp với bạn", `${Math.round(a.score)}%`, `${Math.round(b.score)}%`],
      ["Giá", priceShort(a.price_vnd), priceShort(b.price_vnd)],
      ["Trọng lượng", (a.weights || []).join(" / ") || "—", (b.weights || []).join(" / ") || "—"],
      ["Cân bằng", a.balance_text || "—", b.balance_text || "—"],
      ["Độ cứng", a.flex_text || "—", b.flex_text || "—"],
      ["Căng tối đa", a.max_tension_lbs ? `${a.max_tension_lbs} lbs` : "—", b.max_tension_lbs ? `${b.max_tension_lbs} lbs` : "—"],
      ["Êm tay", a.arm_friendly ? "Có" : "—", b.arm_friendly ? "Có" : "—"],
    ].filter(([, x, y]) => x !== "—" || y !== "—");
    const better = a.score === b.score ? "" : a.score > b.score ? a : b;
    return `
      <div class="adv-compare" id="adv-compare">
        <div class="adv-compare-head">
          <span><small>${escapeHtml(a.brand)}</small><strong>${escapeHtml(a.model)}</strong></span>
          <i>vs</i>
          <span><small>${escapeHtml(b.brand)}</small><strong>${escapeHtml(b.model)}</strong></span>
        </div>
        <table>${rows
          .map(
            ([k, x, y]) => `<tr${x === y ? ` class="is-same"` : ""}><td>${escapeHtml(x)}</td><th>${escapeHtml(k)}</th><td>${escapeHtml(y)}</td></tr>`
          )
          .join("")}</table>
        <p class="adv-compare-verdict">${
          better
            ? `Với lựa chọn của bạn, <strong>${escapeHtml(`${better.brand} ${better.model}`)}</strong> hợp hơn ${Math.abs(Math.round(a.score - b.score))} điểm.`
            : "Hai cây hợp với bạn ngang nhau — chọn theo giá hoặc cảm giác cầm thử."
        }</p>
        <button type="button" class="btn btn-secondary btn-sm" data-adv-compare-clear="1">Bỏ so sánh</button>
      </div>`;
  }

  function stringRow(s, photos) {
    return `
      <div class="adv-row is-flat${photos ? " has-photo" : ""}">
        <div class="adv-row-main">
          ${photos ? photoTile(s, "strings", true) : ""}
          <span class="adv-row-text">
            <span class="adv-row-top"><small>${escapeHtml(s.brand || "")}</small>${s.fresh ? `<i class="adv-new">Mới</i>` : ""}${
              s.gauge_mm ? `<small>· ${escapeHtml(String(s.gauge_mm).replace(".", ","))} mm</small>` : ""
            }</span>
            <strong>${escapeHtml(s.model || "")}</strong>
            ${s.note ? `<span class="adv-why">${escapeHtml(s.note)}</span>` : ""}
            ${ttHref(s) && hasPrice(s.price_vnd) ? `<span class="adv-why">Giá tham khảo ${escapeHtml(priceShort(s.price_vnd))}</span>` : ""}
          </span>
          ${
            ttHref(s)
              ? `<span class="adv-row-shops">
              <a class="btn btn-secondary btn-xs adv-row-buy" href="${escapeHtml(s.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(s.id || "")}">Shopee</a>
              <a class="btn btn-secondary btn-xs adv-row-buy" href="${escapeHtml(ttHref(s))}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(`tt_${s.id || ""}`.slice(0, 40))}">TikTok Shop</a>
            </span>`
              : `<a class="btn btn-secondary btn-xs adv-row-buy" href="${escapeHtml(s.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(
                  s.id || ""
                )}">${escapeHtml(hasPrice(s.price_vnd) ? priceShort(s.price_vnd) : "Xem giá")}</a>`
          }
        </div>
      </div>`;
  }

  function renderRacketResult(data) {
    const box = document.getElementById("advisor-result");
    if (!box) return;
    const p = data.profile;
    const rackets = data.rackets || [];
    box.innerHTML = `
      <section class="adv-block adv-profile">
        <h4 class="adv-h">Cây vợt hợp với bạn</h4>
        <div class="adv-spec-grid">${specTiles(p)}</div>
        <details class="adv-fold">
          <summary><span>Vì sao gợi ý như vậy?</span><span class="sf-chev" aria-hidden="true"></span></summary>
          <ul class="adv-dots">${(p.why || []).map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>
          ${p.grip ? `<p class="adv-note">${escapeHtml(p.grip)}</p>` : ""}
        </details>
      </section>
      <section class="adv-block" id="adv-picks">
        <div class="adv-h-row"><h4 class="adv-h">Gợi ý cho bạn</h4>${rackets.length ? `<small>Chạm để xem chi tiết</small>` : ""}</div>
        ${data.brand_note ? `<p class="adv-brand-note">${escapeHtml(data.brand_note)}</p>` : ""}
        ${compareCard(rackets)}
        ${
          rackets.length
            ? `<div class="adv-list">${rackets
                .map((r, i) => pickRow(r, i, { detail: racketDetail, all: rackets, photos: anyPhoto(rackets), kind: "rackets" }))
                .join("")}</div>`
            : `<p class="adv-empty">Chưa có mẫu nào khớp ngân sách này — thử nới ngân sách hoặc chọn "Tất cả" ở Hãng.</p>`
        }
      </section>
      ${
        (data.strings || []).length
          ? `<section class="adv-block">
              <div class="adv-h-row"><h4 class="adv-h">Cước nên đan</h4><small>căng ${p.tension[0]}–${p.tension[1]} lbs</small></div>
              <div class="adv-list">${data.strings.map((x) => stringRow(x, anyPhoto(data.strings))).join("")}</div>
              <p class="adv-aff"><span class="ad-label">Link tiếp thị</span> ${
                data.strings.some(ttHref) ? "Nút Shopee / TikTok Shop mở trang của sàn đó" : "Nút giá mở trang tìm kiếm Shopee"
              }</p>
            </section>`
          : ""
      }
      ${
        (data.tips || []).length
          ? `<details class="adv-fold adv-tips"><summary><span>Mẹo mua vợt</span><span class="sf-chev" aria-hidden="true"></span></summary><ul class="adv-dots">${data.tips
              .map((t) => `<li>${escapeHtml(t)}</li>`)
              .join("")}</ul></details>`
          : ""
      }
      <div class="adv-actions">
        <button type="button" class="btn btn-secondary btn-sm" data-advisor-copy="1">Copy gửi bạn</button>
        <button type="button" class="btn btn-secondary btn-sm" data-advisor-share="1">Gửi link tư vấn</button>
        ${
          taste() && !taste().isOff()
            ? `<button type="button" class="btn btn-mint btn-sm advisor-keep" data-advisor-keep="1">${
                taste().profile() ? "Cập nhật hồ sơ của tôi" : "Lưu làm hồ sơ của tôi"
              }</button>`
            : ""
        }
      </div>
      <p class="advisor-disclaimer">Giá tham khảo, thay đổi theo shop và thời điểm. Sản phẩm mới được máy kiểm tên và thông số trên trang sản phẩm trước khi vào gợi ý. ${
        anyPhoto(rackets) ? "Ảnh sản phẩm là ảnh của hãng, lấy từ trang chính hãng — mở một mẫu để xem nguồn. " : ""
      }SmashPay có thể nhận hoa hồng nhỏ khi bạn mua qua link — giá bạn trả không đổi.</p>
    `;
    const peek = document.getElementById("advisor-peek");
    if (peek) {
      const top = rackets[0];
      peek.classList.toggle("hidden", !top);
      if (top) {
        peek.innerHTML = `<span>Hợp nhất: <strong>${escapeHtml(`${top.brand} ${top.model}`)}</strong> · ${Math.round(
          top.score
        )}%</span><span class="advisor-peek-cta">Xem</span>`;
      }
    }
  }

  function summaryText() {
    const data = adv.result;
    if (!data) return "";
    const p = data.profile;
    const lines = [
      "🏸 Gợi ý chọn vợt từ SmashPay",
      `Hợp với mình: ${p.weight_text} · ${p.balance_text} · ${p.flex_text} · căng ${p.tension[0]}–${p.tension[1]} lbs`,
      ...(data.rackets || []).map(
        (r, i) => `${i + 1}. ${r.brand} ${r.model} (${priceRange(r.price_vnd)}) — ${Math.round(r.score)}% hợp`
      ),
    ];
    if ((data.strings || []).length) {
      lines.push(`Cước: ${data.strings.map((s) => `${s.brand} ${s.model}`).join(" / ")}`);
    }
    lines.push(`Tự tư vấn miễn phí: ${shareUrl()}`);
    return lines.join("\n");
  }

  function shareUrl() {
    return `${window.location.origin}/#tu-van`;
  }

  async function copyText(text, okMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(okMsg);
    } catch (_) {
      showToast("Máy chưa cho copy — hãy chụp màn hình gửi bạn nhé.");
    }
  }

  async function shareLink() {
    const url = shareUrl();
    trackMonetizationEvent("advisor_click", "share");
    if (navigator.share) {
      try {
        await navigator.share({ title: "Tư vấn chọn vợt cầu lông", text: "Trả lời vài câu là biết nên mua vợt nào:", url });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    copyText(url, "Đã copy link tư vấn — dán vào Zalo gửi bạn nhé.");
  }


  // ---------- rules explainer ----------

  // Scoring differs by format: BWF switches to 3×15 on 4 Jan 2027; 3×21 stays an allowed option.
  const SCORING = {
    15: {
      label: "15 điểm",
      badge: "Luật BWF mới · từ 4/1/2027",
      points: [
        "Trận đánh 3 ván, thắng 2 ván là thắng trận. Mỗi pha cầu đều tính 1 điểm cho bên thắng pha đó (kể cả bên nhận).",
        "Ván tới <strong>15 điểm</strong>. <strong>14–14</strong>: phải hơn 2 điểm mới thắng ván.",
        "<strong>20–20</strong>: ai ghi điểm thứ 21 thắng ván (ván dài nhất là 21–20).",
        "Nghỉ tối đa 60 giây khi bên dẫn đạt <strong>8 điểm</strong>; nghỉ 2 phút giữa các ván.",
        "Đổi sân sau mỗi ván; ván 3 đổi sân khi một bên đạt <strong>8 điểm</strong>. Bên thắng ván giao trước ở ván sau.",
      ],
    },
    21: {
      label: "21 điểm",
      badge: "Thể thức quen thuộc · vẫn được phép",
      points: [
        "Trận đánh 3 ván, thắng 2 ván là thắng trận. Mỗi pha cầu đều tính 1 điểm cho bên thắng pha đó (kể cả bên nhận).",
        "Ván tới <strong>21 điểm</strong>. <strong>20–20</strong>: phải hơn 2 điểm mới thắng ván.",
        "<strong>29–29</strong>: ai ghi điểm thứ 30 thắng ván (ván dài nhất là 30–29).",
        "Nghỉ tối đa 60 giây khi bên dẫn đạt <strong>11 điểm</strong>; nghỉ 2 phút giữa các ván.",
        "Đổi sân sau mỗi ván; ván 3 đổi sân khi một bên đạt <strong>11 điểm</strong>. Bên thắng ván giao trước ở ván sau.",
      ],
    },
  };

  // Cute icon for each topic card (static/img/icons).
  const RULE_TOPIC_ICONS = { serve: "racket", court: "pairs", faults: "whistle", let: "replay", etiquette: "together" };

  // Topic cards (plain facts; HTML allowed only in our own strings).
  const RULE_TOPICS = [
    {
      id: "serve",
      title: "Giao cầu đúng luật",
      points: [
        "Người giao và người nhận đứng trong ô giao cầu <strong>chéo nhau</strong>, không dẫm lên vạch.",
        "Một phần của cả hai bàn chân luôn chạm sàn và đứng yên cho tới khi giao xong — không bước, không nhảy.",
        "Vợt chạm vào <strong>đế cầu</strong> (núm) trước; vung vợt về trước một mạch, không dừng giữa chừng để đánh lừa.",
        "Thi đấu BWF: toàn bộ quả cầu phải <strong>thấp hơn 1,15 m</strong> tính từ mặt sân lúc chạm vợt. Phong trào thường chỉ cần giao dưới thắt lưng.",
        "Vung trượt cầu khi giao là <strong>lỗi</strong>. Cầu chạm lưới rồi rơi đúng ô là <strong>hợp lệ</strong> — đánh tiếp, không giao lại như tennis.",
        "Đánh đôi: chỉ người nhận được đỡ quả giao; đồng đội đứng đâu cũng được nhưng không che tầm nhìn đối phương.",
      ],
    },
    {
      id: "court",
      title: "Sân & vạch: cầu trong hay ngoài?",
      points: [
        "Cầu rơi <strong>trúng vạch là TRONG</strong>.",
        "Đánh đơn: sân hẹp (vạch biên trong), dài tới vạch cuối sân. Đánh đôi: sân rộng (vạch biên ngoài), dài tới vạch cuối sân.",
        "Quả giao đơn: ô hẹp nhưng <strong>dài tới vạch cuối</strong>. Quả giao đôi: ô rộng nhưng <strong>ngắn</strong> — chỉ tới vạch giao cầu xa (cách cuối sân 0,76 m).",
        "Quả giao phải bay qua vạch giao cầu gần (cách lưới 1,98 m).",
        "Kích thước chuẩn: sân 13,4 × 6,1 m (đơn rộng 5,18 m); lưới cao 1,524 m ở giữa, 1,55 m ở hai cột.",
      ],
    },
    {
      id: "faults",
      title: "Các lỗi hay gặp khi đánh qua lại",
      points: [
        "Cầu rơi ngoài sân, không qua lưới, chui qua/dưới lưới, hoặc chạm trần, tường, vật cản.",
        "Cầu chạm <strong>người hoặc quần áo</strong> của bạn — bạn mất điểm.",
        "Vợt, người hay quần áo <strong>chạm lưới hoặc cột lưới</strong> khi cầu còn đang trong cuộc.",
        "Đánh cầu khi cầu <strong>chưa sang phần sân mình</strong>. Đánh xong ở phần sân mình thì vợt được vung theo đà qua lưới.",
        "Chui chân/vợt sang sân đối phương dưới lưới làm cản trở hoặc khiến đối phương phân tâm.",
        "Một người đánh 2 lần liên tiếp, hoặc 2 người cùng đội đánh nối tiếp. Cầu chạm cả khung lẫn mặt lưới trong <em>cùng một cú</em> thì vẫn hợp lệ.",
        "Cầu dính trên mặt vợt rồi bị hất đi; cố tình la hét, giơ vợt để làm đối phương phân tâm.",
      ],
    },
    {
      id: "let",
      title: "Khi nào đánh lại (let)?",
      points: [
        "Giao cầu khi người nhận chưa sẵn sàng — nhưng nếu người nhận đã cố đỡ thì coi như đã sẵn sàng.",
        "Người giao và người nhận cùng phạm lỗi một lúc.",
        "<strong>Sau quả giao</strong>, cầu mắc trên mép lưới hoặc mắc vào lưới sau khi đã qua lưới. (Nếu xảy ra <strong>ngay ở quả giao</strong> thì là lỗi của người giao.)",
        "Cầu bị vỡ, đế cầu rời ra; hoặc tình huống bất ngờ như cầu sân bên bay sang.",
        "Đánh lại thì pha đó không tính, người vừa giao giao lại.",
      ],
    },
    {
      id: "etiquette",
      title: "Văn hóa sân phong trào",
      points: [
        "Thống nhất trước khi đánh: chạm mấy điểm (15 hay 21), mấy ván, có đổi sân không.",
        "Cầu rơi bên sân nào thì <strong>bên đó gọi</strong> trong/ngoài, gọi sớm và rõ. Không chắc thì tính trong hoặc đánh lại.",
        "Người giao đọc điểm to trước mỗi quả giao (điểm bên giao đọc trước).",
        "Cầu sân bên lăn sang: hô to và dừng pha đó, đánh lại cho an toàn.",
        "Trả cầu cho bên giao bằng một cú nhẹ qua lưới; hết giờ thuê sân thì dọn chai nước, vỏ cầu.",
      ],
    },
  ];

  // Quick answers for the search box: q = question, k = extra keywords (no accents needed).
  const RULE_FAQ = [
    { q: "Cầu rơi trúng vạch là trong hay ngoài?", k: "vach line in out cham vach trong ngoai bien", a: "TRONG. Cầu chạm bất kỳ phần nào của vạch đều tính là trong sân." },
    { q: "Giao cầu chạm lưới rồi rơi vào ô có được không?", k: "giao cham luoi net service let qua luoi", a: "Được, hợp lệ và đánh tiếp. Cầu lông không có luật giao lại khi chạm lưới như tennis. Chỉ khi cầu mắc lại trên lưới ở quả giao mới là lỗi." },
    { q: "Giao cầu phải thấp bao nhiêu?", k: "do cao giao cau 1m15 1,15 that lung eo cao qua", a: "Luật BWF: toàn bộ quả cầu thấp hơn 1,15 m tính từ mặt sân lúc chạm vợt. Đánh phong trào thường chỉ cần giao dưới thắt lưng." },
    { q: "Vung trượt khi giao cầu thì sao?", k: "giao truot hut vung truot miss", a: "Là lỗi giao cầu, bên nhận được điểm và giành quyền giao." },
    { q: "Đứng ô nào để giao cầu?", k: "o giao ben phai ben trai chan le vi tri giao", a: "Điểm của bên giao chẵn (0, 2, 4…) thì giao từ ô PHẢI, lẻ thì giao từ ô TRÁI — chéo sang ô đối diện. Dùng công cụ \"Giao cầu ô nào?\" bên dưới để xem trên hình sân." },
    { q: "Đánh đôi: ai giao khi đội mình giành lại quyền giao?", k: "danh doi ai giao doi giao xoay vong luot giao dong doi", a: "Không ai đổi ô. Người đang đứng ở ô ứng với điểm số mới của đội (chẵn = ô phải, lẻ = ô trái) sẽ giao. Chỉ khi thắng điểm trên quả giao của mình, người giao mới đổi sang ô bên kia và giao tiếp." },
    { q: "Đứng sai ô giao hoặc nhận thì sao?", k: "sai o nham vi tri dung sai giao sai nguoi", a: "Phát hiện thì sửa lại vị trí cho đúng, điểm số giữ nguyên." },
    { q: "Vợt qua lưới có bị lỗi không?", k: "vot qua luoi vung theo da qua phan san doi phuong", a: "Không lỗi nếu bạn chạm cầu ở phần sân mình rồi vợt vung theo đà qua lưới (và không chạm lưới). Lỗi nếu bạn vươn qua lưới đánh cầu khi cầu còn ở sân đối phương." },
    { q: "Chạm lưới có bị lỗi không?", k: "cham luoi dung luoi vot cham luoi nguoi cham luoi cot", a: "Lỗi nếu vợt, người hoặc quần áo chạm lưới hay cột lưới khi cầu còn đang trong cuộc. Cầu đã chạm sàn rồi mới chạm lưới thì không tính." },
    { q: "Cầu chạm người thì tính sao?", k: "cau cham nguoi trung nguoi ao trung than", a: "Cầu chạm người hoặc quần áo của ai thì bên đó mất điểm — kể cả khi bạn đang đứng ngoài sân." },
    { q: "Cầu chạm khung vợt (đánh cán) có được không?", k: "khung vot can vot frame danh 2 lan hai lan double hit", a: "Được, nếu là một cú đánh. Cầu chạm cả khung lẫn mặt lưới trong cùng một cú vẫn hợp lệ. Lỗi là khi một người đánh 2 cú liên tiếp hoặc 2 người cùng đội đánh nối tiếp." },
    { q: "14–14 hoặc 20–20 thì sao?", k: "deuce 14 14 20 20 29 29 hon 2 diem cham 30 cham 21 cach biet", a: "Luật 15 điểm: 14–14 phải hơn 2 điểm, 20–20 thì ai ghi điểm thứ 21 thắng. Luật 21 điểm: 20–20 phải hơn 2 điểm, 29–29 thì ai ghi điểm thứ 30 thắng." },
    { q: "Luật mới 15 điểm áp dụng từ khi nào?", k: "luat moi 15 diem 3x15 2027 bwf thay doi tinh diem", a: "BWF chuyển sang 3 ván × 15 điểm từ ngày 4/1/2027. Thể thức 3 × 21 vẫn là lựa chọn được phép; nhóm phong trào chọn kiểu nào cũng được, miễn thống nhất trước." },
    { q: "Nghỉ giữa ván và đổi sân khi nào?", k: "nghi giai lao doi san 60 giay 2 phut 8 diem 11 diem", a: "Luật 15 điểm: nghỉ 60 giây khi bên dẫn đạt 8 điểm; ván 3 đổi sân ở 8 điểm. Luật 21 điểm: mốc này là 11 điểm. Giữa các ván nghỉ 2 phút và đổi sân." },
    { q: "Người nhận chưa sẵn sàng mà bên kia đã giao?", k: "chua san sang giao som giao nhanh nguoi nhan", a: "Đánh lại (let). Nhưng nếu người nhận đã cố đỡ quả giao thì coi như đã sẵn sàng, pha đó tính bình thường." },
    { q: "Cầu mắc trên lưới thì sao?", k: "mac luoi nam tren luoi cau treo tren luoi ket luoi", a: "Ngay ở quả giao: lỗi của người giao. Trong lúc đánh qua lại (sau quả giao): đánh lại pha đó." },
    { q: "Cầu chạm trần hoặc đèn?", k: "tran nha den quat vat can cham tran", a: "Là lỗi của bên đánh quả đó (theo luật chung). Một số sân phong trào thống nhất luật riêng — nên nói trước khi đánh." },
    { q: "Ai được giao trước?", k: "giao truoc tung cau chon san boc tham", a: "Thi đấu: bốc thăm, bên thắng chọn giao/nhận trước hoặc chọn sân. Phong trào: thường tung cầu lên, đầu cầu chỉ về bên nào thì bên đó giao trước. Ván sau, bên thắng ván trước giao trước." },
    { q: "Ô giao cầu đôi khác đơn thế nào?", k: "o giao doi don san giao cau doi vach giao xa 0,76 dai hep rong", a: "Giao đôi: ô rộng tới biên ngoài nhưng ngắn, chỉ tới vạch giao cầu xa (cách cuối sân 0,76 m). Giao đơn: ô hẹp tới biên trong nhưng dài tới vạch cuối sân." },
    { q: "Chân giao cầu được nhấc lên không?", k: "chan nhac chan buoc chan nhay giao cau dung yen dam vach", a: "Không. Một phần của cả hai bàn chân phải chạm sàn, đứng yên trong ô (không dẫm vạch) cho tới khi giao xong." },
  ];

  function normalizeVi(text) {
    return String(text || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/g, "d")
      .replace(/[^a-z0-9,.\s–-]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  const FAQ_INDEX = RULE_FAQ.map((item) => ({
    item,
    head: ` ${normalizeVi(`${item.q} ${item.k}`)} `,
    body: ` ${normalizeVi(item.a)} `,
  }));

  function searchFaq(query) {
    const q = normalizeVi(query);
    const words = q.split(" ").filter((w) => w.length >= 2 || /\d/.test(w));
    if (!words.length) return [];
    return FAQ_INDEX.map((row) => {
      let score = 0;
      words.forEach((w) => {
        if (row.head.includes(` ${w} `)) score += 3;
        else if (row.head.includes(w)) score += 2;
        else if (row.body.includes(` ${w} `)) score += 1;
      });
      // Reward consecutive word pairs ("cham luoi", "giao cau") matched as a phrase.
      for (let i = 0; i < words.length - 1; i += 1) {
        if (row.head.includes(`${words[i]} ${words[i + 1]}`)) score += 3;
      }
      return { item: row.item, score };
    })
      .filter((r) => r.score >= Math.min(3, words.length * 2))
      .sort((a, b) => b.score - a.score)
      .filter((r, i, all) => i === 0 || r.score >= all[0].score * 0.7)
      .slice(0, 4)
      .map((r) => r.item);
  }

  const rulesState = { scoring: "15", format: "singles", phase: "serve", score: 0, a: 14, b: 13 };

  // "Thử điểm số" (19/12/2026): one score, read under both formats side by side.
  const GAME = { 15: { target: 15, cap: 21, mid: 8 }, 21: { target: 21, cap: 30, mid: 11 } };

  function gameWon(w, l, g) {
    return w === g.cap || (w >= g.target && w - l >= 2);
  }

  function gameStatus(a, b, fmt) {
    const g = GAME[fmt];
    const hi = Math.max(a, b);
    const lo = Math.min(a, b);
    const lead = a > b ? "Bên A" : "Bên B";
    if (hi > g.cap || (a === b && a >= g.cap)) {
      return { tone: "off", text: `Không có tỉ số này — ván dài nhất là ${g.cap}–${g.cap - 1}.` };
    }
    if (gameWon(hi, lo, g) && gameWon(hi - 1, lo, g)) {
      let w = hi;
      while (w > 0 && gameWon(w - 1, lo, g)) w -= 1;
      return { tone: "off", text: `Không có tỉ số này — ván đã kết thúc ở ${w}–${lo}.` };
    }
    if (a !== b && gameWon(hi, lo, g)) return { tone: "win", text: `${lead} thắng ván ${hi}–${lo}.` };
    if (a === b && a === g.cap - 1) return { tone: "hot", text: `${a}–${b}: ai ghi điểm thứ ${g.cap} thắng ván.` };
    if (a === b && a >= g.target - 1) return { tone: "hot", text: `Hoà ${a}–${b}: phải hơn 2 điểm mới thắng ván.` };
    if (hi >= g.target - 1 && hi > lo) return { tone: "hot", text: `${lead} còn 1 điểm là thắng ván (điểm quyết định).` };
    if (hi === g.mid && hi > lo) return { tone: "info", text: `${lead} vừa chạm ${g.mid}: nghỉ tối đa 60 giây (ván 3 thì đổi sân).` };
    return { tone: "", text: `Đánh tiếp — thắng ván khi chạm ${g.target} và hơn 2 điểm (tối đa ${g.cap}).` };
  }

  function renderTryScore() {
    const box = document.getElementById("rules-try");
    if (!box) return;
    box.querySelector("[data-rt-a]").textContent = String(rulesState.a);
    box.querySelector("[data-rt-b]").textContent = String(rulesState.b);
    box.querySelector(".rules-try-out").innerHTML = ["15", "21"]
      .map((fmt) => {
        const st = gameStatus(rulesState.a, rulesState.b, fmt);
        return `<li class="${st.tone ? `is-${st.tone}` : ""}"><b>3×${fmt}</b><span>${escapeHtml(st.text)}</span></li>`;
      })
      .join("");
  }

  function faqHtml(items) {
    return items
      .map(
        (f) => `
        <details class="rules-faq" open>
          <summary><span class="rules-q" aria-hidden="true">?</span><span class="rules-sum-text">${escapeHtml(f.q)}</span><span class="rules-chev" aria-hidden="true"></span></summary>
          <p>${escapeHtml(f.a)}</p>
        </details>`
      )
      .join("");
  }

  // Court in metres: 6.1 wide × 13.4 long, net across the middle; the server is at the bottom.
  function courtSvg({ format, phase, score }) {
    const doubles = format === "doubles";
    const sideL = doubles ? 0 : 0.46;
    const sideR = doubles ? 6.1 : 5.64;
    const even = score % 2 === 0;
    let areas = "";
    let labels = "";
    if (phase === "rally") {
      areas = `<rect x="${sideL}" y="0" width="${(sideR - sideL).toFixed(2)}" height="13.4" class="court-in" />`;
      labels = `<text x="3.05" y="3.4" class="court-label">Trong sân</text><text x="3.05" y="10.4" class="court-label">Trong sân</text>`;
    } else {
      // Server stands in the right box (screen right) on even scores, left box on odd scores.
      const sx = even ? 3.05 : sideL;
      const sw = even ? sideR - 3.05 : 3.05 - sideL;
      const serverBack = doubles ? 12.64 : 13.4;
      const tx = even ? sideL : 3.05;
      const tw = even ? 3.05 - sideL : sideR - 3.05;
      const targetBack = doubles ? 0.76 : 0;
      areas = `
        <rect x="${sx}" y="8.68" width="${sw.toFixed(2)}" height="${(serverBack - 8.68).toFixed(2)}" class="court-server" />
        <rect x="${tx}" y="${targetBack}" width="${tw.toFixed(2)}" height="${(4.72 - targetBack).toFixed(2)}" class="court-target" />`;
      labels = `
        <text x="${(sx + sw / 2).toFixed(2)}" y="11.2" class="court-label">Bạn giao</text>
        <text x="${(tx + tw / 2).toFixed(2)}" y="2.6" class="court-label">Cầu phải</text>
        <text x="${(tx + tw / 2).toFixed(2)}" y="3.15" class="court-label">rơi vào đây</text>
        <path d="M${(sx + sw / 2).toFixed(2)} 10.6 L${(tx + tw / 2).toFixed(2)} 3.6" class="court-arrow" marker-end="url(#court-arrowhead)" />`;
    }
    return `
      <svg class="court-svg" viewBox="-0.7 -0.6 7.5 14.6" role="img" aria-label="Sơ đồ sân cầu lông">
        <defs>
          <marker id="court-arrowhead" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
            <path d="M0 0 L10 5 L0 10 z" fill="#db2777" />
          </marker>
        </defs>
        <rect x="0" y="0" width="6.1" height="13.4" class="court-floor" />
        ${areas}
        <g class="court-lines">
          <rect x="0" y="0" width="6.1" height="13.4" />
          <line x1="0.46" y1="0" x2="0.46" y2="13.4" />
          <line x1="5.64" y1="0" x2="5.64" y2="13.4" />
          <line x1="0" y1="0.76" x2="6.1" y2="0.76" />
          <line x1="0" y1="12.64" x2="6.1" y2="12.64" />
          <line x1="0" y1="4.72" x2="6.1" y2="4.72" />
          <line x1="0" y1="8.68" x2="6.1" y2="8.68" />
          <line x1="3.05" y1="0" x2="3.05" y2="4.72" />
          <line x1="3.05" y1="8.68" x2="3.05" y2="13.4" />
        </g>
        <line x1="-0.35" y1="6.7" x2="6.45" y2="6.7" class="court-net" />
        <circle cx="-0.35" cy="6.7" r="0.14" class="court-post" />
        <circle cx="6.45" cy="6.7" r="0.14" class="court-post" />
        <text x="0.75" y="6.5" class="court-net-label">LƯỚI</text>
        ${labels}
      </svg>`;
  }

  function serveExplain({ format, phase, score }) {
    if (phase === "rally") {
      return format === "doubles"
        ? "Đánh đôi: sân <strong>rộng tới biên ngoài</strong>, dài tới vạch cuối sân. Cầu rơi trúng vạch là trong."
        : "Đánh đơn: sân <strong>hẹp tới biên trong</strong>, dài tới vạch cuối sân. Cầu rơi trúng vạch là trong.";
    }
    const even = score % 2 === 0;
    const box = even ? "PHẢI" : "TRÁI";
    const parity = even ? "chẵn" : "lẻ";
    const zone =
      format === "doubles"
        ? "Ô giao đôi rộng tới biên ngoài nhưng chỉ dài tới <strong>vạch giao cầu xa</strong> (cách cuối sân 0,76 m)."
        : "Ô giao đơn hẹp tới biên trong nhưng dài tới <strong>vạch cuối sân</strong>.";
    const who =
      format === "doubles"
        ? `Đội giao có ${score} điểm (${parity}) → người đứng <strong>ô ${box}</strong> của đội giao, chéo sang ô ${box.toLowerCase()} của đối phương.`
        : `Bạn có ${score} điểm (${parity}) → giao từ <strong>ô ${box}</strong>, chéo sang ô đối diện.`;
    return `${who} ${zone}`;
  }

  function renderCourtTool() {
    const holder = document.getElementById("rules-court");
    if (!holder) return;
    const s = rulesState;
    holder.querySelector(".court-figure").innerHTML = courtSvg(s);
    holder.querySelector(".court-explain").innerHTML = serveExplain(s);
    holder.querySelector("[data-court-score-value]").textContent = String(s.score);
    holder.querySelector(".court-score").classList.toggle("hidden", s.phase !== "serve");
    holder.querySelectorAll("[data-court]").forEach((btn) => {
      const on = s[btn.dataset.court] === btn.dataset.v;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function renderScoring() {
    const box = document.getElementById("rules-scoring");
    if (!box) return;
    const fmt = SCORING[rulesState.scoring];
    box.querySelectorAll("[data-scoring]").forEach((btn) => {
      const on = btn.dataset.scoring === rulesState.scoring;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    box.querySelector(".rules-scoring-badge").textContent = fmt.badge;
    box.querySelector(".rules-scoring-list").innerHTML = fmt.points.map((p) => `<li>${p}</li>`).join("");
  }

  // Đợt 3 (PB4): with the multi_sport switch on, Luật has Cầu lông · Pickleball.
  let rulesSport = "badminton";

  function rulesSportChips() {
    if (!(typeof window.smashMultiSport === "function" && window.smashMultiSport())) return "";
    return `<div class="rules-toggle rules-sport" role="group" aria-label="Luật môn nào">${[
      ["badminton", "Cầu lông"],
      ["pickleball", "Pickleball"],
    ]
      .map(([k, label]) => `<button type="button" class="advisor-chip${rulesSport === k ? " active" : ""}" data-rules-sport="${k}" aria-pressed="${rulesSport === k}">${label}</button>`)
      .join("")}</div>`;
  }

  function pbRuleRow(icon, tone, title, text) {
    return `<div class="ios-row pb-rule"><span class="ios-ico ${tone}"><img class="ico" src="/static/img/icons/${icon}.svg" alt="" aria-hidden="true" /></span><span class="ios-text"><b>${title}</b><small>${text}</small></span></div>`;
  }

  function renderPickleballRules(panel) {
    panel.innerHTML = `${rulesSportChips()}
      <div class="pb-rules-court">
        <svg viewBox="0 0 320 170" role="img" aria-label="Sân pickleball: giao bóng chéo từ ô phải sang ô chéo bên kia lưới">
          <text class="pbr-net-t" x="160" y="11" text-anchor="middle">LƯỚI</text>
          <rect class="pbr-court" x="14" y="18" width="292" height="128" rx="3"/>
          <rect class="pbr-kitchen" x="113" y="18" width="94" height="128"/>
          <line class="pbr-line" x1="14" y1="82" x2="113" y2="82"/><line class="pbr-line" x1="207" y1="82" x2="306" y2="82"/>
          <line class="pbr-line" x1="113" y1="18" x2="113" y2="146"/><line class="pbr-line" x1="207" y1="18" x2="207" y2="146"/>
          <line class="pbr-net" x1="160" y1="14" x2="160" y2="152"/>
          <text class="pbr-k" x="136" y="86" text-anchor="middle">BẾP</text><text class="pbr-k" x="184" y="86" text-anchor="middle">BẾP</text>
          <text class="pbr-t" x="63" y="54" text-anchor="middle">Ô trái</text><text class="pbr-t" x="63" y="118" text-anchor="middle">Ô phải</text>
          <path class="pbr-path" d="M24 134 Q150 128 262 58"/><path class="pbr-arrow" d="M262 50 l12 0 l-6 12 z"/>
          <text class="pbr-serve" x="232" y="78" text-anchor="middle">giao chéo</text>
          <circle class="pbr-ball" cx="22" cy="134" r="6"/>
          <text class="pbr-side" x="63" y="164" text-anchor="middle">Đội giao</text><text class="pbr-side" x="257" y="164" text-anchor="middle">Đội nhận</text>
        </svg>
      </div>
      <p class="pb-rules-cap">Sân 6,1 × 13,4 m · vùng bếp 2,13 m sát lưới mỗi bên</p>
      <div class="sf-h">Tính điểm</div>
      <div class="ios-list">
        ${pbRuleRow("scorecard", "is-mint", "Chỉ đội đang giao được điểm", "Ván tới 11, phải hơn 2 điểm. Giải có thể chơi tới 15 hoặc 21.")}
        ${pbRuleRow("megaphone", "is-sky", "Hô điểm 3 số: 4 – 2 – 1", "Điểm đội giao – điểm đội nhận – người giao số mấy. Đầu ván hô 0 – 0 – 2: đội giao đầu chỉ có 1 người giao.")}
        ${pbRuleRow("replay", "is-lilac", "Mỗi pha đều có điểm (tuỳ giải)", "Một số giải tính điểm mỗi pha. Bảng điểm có lựa chọn này.")}
      </div>
      <div class="sf-h">Khi đánh</div>
      <div class="ios-list">
        ${pbRuleRow("pball", "is-amber", "Giao bóng chéo sân", "Bóng phải qua khỏi vùng bếp. Giao vô-lê: vung tay từ dưới lên, chạm bóng dưới thắt lưng — hoặc thả bóng cho nảy rồi đánh.")}
        ${pbRuleRow("pairs", "is-mint", "Luật 2 lần nảy", "Bóng giao nảy ở bên nhận, cú trả đầu tiên nảy ở bên giao. Sau đó mới được đánh vô-lê.")}
        ${pbRuleRow("shield", "is-rose", "Vùng bếp (kitchen)", "Không được vô-lê khi chân trong vùng bếp hay chạm vạch. Bóng đã nảy thì được vào đánh.")}
        ${pbRuleRow("ticket", "is-sky", "Bóng chạm vạch là trong", "Trừ cú giao chạm vạch vùng bếp — là hỏng.")}
      </div>
      <p class="advisor-disclaimer">Theo luật USA Pickleball 2026. Giải trong nước có thể dùng luật riêng, hỏi ban tổ chức trước.</p>`;
    bindRulesSport(panel);
  }

  function bindRulesSport(panel) {
    panel.querySelectorAll("[data-rules-sport]").forEach((b) =>
      b.addEventListener("click", () => {
        if (rulesSport === b.dataset.rulesSport) return;
        rulesSport = b.dataset.rulesSport;
        renderRulesPanel(panel);
      })
    );
  }

  const multiSportNow = () => typeof window.smashMultiSport === "function" && Boolean(window.smashMultiSport());

  function renderRulesPanel(panel) {
    if (!panel) return;
    adv.rulesSportOn = multiSportNow();
    if (!adv.rulesSportOn) rulesSport = "badminton";
    if (rulesSport === "pickleball") return renderPickleballRules(panel);
    renderBadmintonRules(panel);
    const chips = rulesSportChips();
    if (chips) {
      panel.insertAdjacentHTML("afterbegin", chips);
      bindRulesSport(panel);
    }
  }

  function renderBadmintonRules(panel) {
    const suggestions = ["Cầu chạm vạch?", "Giao chạm lưới?", "Vợt qua lưới?", "Đổi sân khi nào?", "Luật 15 điểm"];
    panel.innerHTML = `
      <div class="rules-search">
        <label for="rules-q" class="rules-search-label">Hỏi nhanh về luật</label>
        <input id="rules-q" type="search" autocomplete="off" placeholder="VD: cầu chạm vạch, chạm lưới, giao cầu cao bao nhiêu…" />
        <div class="rules-suggest">${suggestions
          .map((s) => `<button type="button" class="advisor-chip rules-suggest-chip" data-rules-ask="${escapeHtml(s)}">${escapeHtml(s)}</button>`)
          .join("")}</div>
        <div id="rules-answers" class="rules-answers" aria-live="polite"></div>
      </div>

      <section class="rules-card" id="rules-scoring">
        <div class="rules-card-head">
          <h4>Tính điểm</h4>
          <div class="rules-toggle" role="group" aria-label="Thể thức tính điểm">
            <button type="button" class="advisor-chip" data-scoring="15">15 điểm</button>
            <button type="button" class="advisor-chip" data-scoring="21">21 điểm</button>
          </div>
        </div>
        <span class="rules-scoring-badge"></span>
        <ul class="rules-scoring-list"></ul>
        <div class="rules-try" id="rules-try">
          <div class="rules-try-head"><strong>Thử một tỉ số</strong><small>xem hai luật xử khác nhau thế nào</small></div>
          <div class="rules-try-score">
            <div class="rt-team"><span>Bên A</span><div class="court-stepper"><button type="button" class="court-step" data-rt="a" data-d="-1" aria-label="Bớt 1 điểm bên A">−</button><strong data-rt-a>0</strong><button type="button" class="court-step" data-rt="a" data-d="1" aria-label="Thêm 1 điểm bên A">+</button></div></div>
            <div class="rt-team"><span>Bên B</span><div class="court-stepper"><button type="button" class="court-step" data-rt="b" data-d="-1" aria-label="Bớt 1 điểm bên B">−</button><strong data-rt-b>0</strong><button type="button" class="court-step" data-rt="b" data-d="1" aria-label="Thêm 1 điểm bên B">+</button></div></div>
          </div>
          <ul class="rules-try-out"></ul>
        </div>
      </section>

      <section class="rules-card" id="rules-court">
        <div class="rules-card-head">
          <h4>Giao cầu ô nào? Cầu trong hay ngoài?</h4>
        </div>
        <div class="court-tool">
          <div class="court-controls">
            <div class="rules-toggle" role="group" aria-label="Đánh đơn hay đôi">
              <button type="button" class="advisor-chip" data-court="format" data-v="singles">Đánh đơn</button>
              <button type="button" class="advisor-chip" data-court="format" data-v="doubles">Đánh đôi</button>
            </div>
            <div class="rules-toggle" role="group" aria-label="Lúc giao cầu hay đánh qua lại">
              <button type="button" class="advisor-chip" data-court="phase" data-v="serve">Lúc giao cầu</button>
              <button type="button" class="advisor-chip" data-court="phase" data-v="rally">Đánh qua lại</button>
            </div>
            <div class="court-score">
              <span>Điểm bên giao</span>
              <div class="court-stepper">
                <button type="button" class="court-step" data-court-step="-1" aria-label="Bớt 1 điểm">−</button>
                <strong data-court-score-value>0</strong>
                <button type="button" class="court-step" data-court-step="1" aria-label="Thêm 1 điểm">+</button>
              </div>
            </div>
            <p class="court-explain"></p>
          </div>
          <div class="court-figure"></div>
        </div>
      </section>

      ${RULE_TOPICS.map(
        (t) => `
        <details class="rules-topic rules-topic-${t.id}">
          <summary>
            <span class="rules-bubble"><img src="/static/img/icons/${RULE_TOPIC_ICONS[t.id] || "rulebook"}.svg" alt="" aria-hidden="true" /></span>
            <span class="rules-sum-text">${escapeHtml(t.title)}<small>${t.points.length} ý chính</small></span>
            <span class="rules-chev" aria-hidden="true"></span>
          </summary>
          <ul>${t.points.map((p) => `<li>${p}</li>`).join("")}</ul>
        </details>`
      ).join("")}

      <p class="advisor-disclaimer">Tóm tắt theo Luật Cầu lông của Liên đoàn Cầu lông Thế giới (BWF), cập nhật luật tính điểm 3×15 áp dụng từ 4/1/2027. Giải đấu có thể có điều lệ riêng.</p>
    `;
    renderScoring();
    renderTryScore();
    renderCourtTool();
    let timer = null;
    panel.querySelector("#rules-q").addEventListener("input", (e) => {
      clearTimeout(timer);
      const value = e.target.value;
      timer = setTimeout(() => showAnswers(value), 120);
    });
  }

  function showAnswers(query) {
    const box = document.getElementById("rules-answers");
    if (!box) return;
    const q = String(query || "").trim();
    if (!q) {
      box.innerHTML = "";
      return;
    }
    const hits = searchFaq(q);
    box.innerHTML = hits.length
      ? faqHtml(hits)
      : `<p class="muted small">Chưa thấy câu trả lời khớp — thử từ khác như "giao cầu", "chạm lưới", "vạch", "đổi sân", hoặc xem các mục bên dưới.</p>`;
    if (hits.length) trackMonetizationEvent("advisor_open", "rules_search");
  }

  function onRulesClick(e) {
    const ask = e.target.closest("[data-rules-ask]");
    if (ask) {
      const input = document.getElementById("rules-q");
      if (input) input.value = ask.dataset.rulesAsk;
      showAnswers(ask.dataset.rulesAsk);
      return true;
    }
    const scoring = e.target.closest("[data-scoring]");
    if (scoring) {
      rulesState.scoring = scoring.dataset.scoring;
      renderScoring();
      return true;
    }
    const rt = e.target.closest("[data-rt]");
    if (rt) {
      const key = rt.dataset.rt;
      rulesState[key] = Math.max(0, Math.min(30, rulesState[key] + Number(rt.dataset.d)));
      renderTryScore();
      return true;
    }
    const court = e.target.closest("[data-court]");
    if (court) {
      rulesState[court.dataset.court] = court.dataset.v;
      renderCourtTool();
      return true;
    }
    const step = e.target.closest("[data-court-step]");
    if (step) {
      rulesState.score = Math.max(0, Math.min(29, rulesState.score + Number(step.dataset.courtStep)));
      renderCourtTool();
      return true;
    }
    return false;
  }


  // ---------- shoes, strings, shuttles ----------

  const GEAR_FORMS = {
    shoes: {
      label: "Giày",
      icon: "shoe",
      art: "shoe",
      intro: "Giày đúng loại giúp bám sân, đỡ lật cổ chân và đỡ đau gối.",
      questions: [
        { key: "foot", label: "Bàn chân của bạn", options: [["normal", "Bình thường"], ["wide", "Bè / mu cao"]] },
        {
          key: "priority",
          label: "Bạn cần nhất",
          options: [
            ["cushion", "Êm, đỡ đau gối"],
            ["stability", "Chắc cổ chân"],
            ["light", "Nhẹ, di chuyển nhanh"],
            ["durable", "Đế bền"],
          ],
        },
        { key: "budget", label: "Ngân sách", options: [["u1000", "Dưới 1 triệu"], ["1000_2000", "1 – 2 triệu"], ["2000p", "Trên 2 triệu"]] },
      ],
      toggles: [],
      defaults: { foot: "normal", priority: "cushion", budget: "1000_2000" },
    },
    strings: {
      label: "Cước",
      icon: "racket",
      art: "string",
      intro: "Cước quyết định độ nảy và cảm giác cầu không kém gì cây vợt.",
      questions: [
        {
          key: "feel",
          label: "Bạn thích cảm giác",
          options: [["durable", "Bền, ít đứt"], ["repulsion", "Nảy, tiếng nổ to"], ["control", "Kiểm soát, bám cầu"]],
        },
        {
          key: "level",
          label: "Trình độ",
          options: [["new", "Mới tập"], ["casual", "Phong trào"], ["intermediate", "Khá"], ["advanced", "Thi đấu"]],
        },
      ],
      toggles: [
        ["breaks", "Hay bị đứt cước"],
        ["pain", "Hay đau cổ tay / khuỷu tay"],
      ],
      defaults: { feel: "durable", level: "casual", breaks: false, pain: false },
    },
    shuttles: {
      label: "Cầu",
      icon: "tube",
      art: "shuttle",
      intro: "Chọn cầu cho nhóm: đúng tốc, đủ bền, giá hợp lý mỗi buổi.",
      questions: [
        { key: "use", label: "Dùng để", options: [["training", "Tập luyện"], ["club", "Đánh phong trào"], ["tournament", "Thi đấu / giải"]] },
        { key: "budget", label: "Giá mỗi ống", options: [["u260", "Dưới 260k"], ["260_320", "260k – 320k"], ["any", "Không giới hạn"]] },
      ],
      toggles: [],
      defaults: { use: "club", budget: "260_320" },
    },
  };

  const gear = { kind: "shoes", answers: loadGearAnswers(), seq: 0, timer: null };

  function loadGearAnswers() {
    const out = {};
    let saved = {};
    try {
      saved = JSON.parse(localStorage.getItem(STORE_KEY) || "{}").gear || {};
    } catch (_) {}
    Object.keys(GEAR_FORMS).forEach((kind) => {
      out[kind] = { ...GEAR_FORMS[kind].defaults, ...(saved && typeof saved[kind] === "object" ? saved[kind] : {}) };
    });
    return out;
  }

  function displayName(brand, model) {
    const b = String(brand || "").trim();
    const m = String(model || "").trim();
    return m.toLowerCase().startsWith(b.toLowerCase()) ? m : `${b} ${m}`.trim();
  }

  function renderGearPanel(panel) {
    if (!panel) return;
    panel.innerHTML = `
      <div class="adv-subseg" role="group" aria-label="Chọn đồ cần tư vấn" style="--seg-n:${Object.keys(GEAR_FORMS).length}">
        ${Object.entries(GEAR_FORMS)
          .map(([kind, f]) => `<button type="button" class="adv-subseg-btn" data-gear-kind="${kind}">${iconImg(f.icon)}<span>${escapeHtml(f.label)}</span></button>`)
          .join("")}
      </div>
      <div id="gear-form"></div>
      <div id="gear-result" class="advisor-result" aria-live="polite"></div>
    `;
    loadInfo();
    renderGearForm();
  }

  // Shuttles: how many a night, how many people — the advisor turns tube prices into "per night".
  function nightDefaults() {
    let need = 0;
    try {
      // eslint-disable-next-line no-undef
      need = typeof shuttleState !== "undefined" && shuttleState.data ? Number(shuttleState.data.need) || 0 : 0;
    } catch (_) {
      need = 0;
    }
    return { perNight: need || 8, people: 8, fromStock: Boolean(need) };
  }

  function stepper(key, value, label, min, max) {
    return `
      <div class="adv-step">
        <small>${escapeHtml(label)}</small>
        <div class="court-stepper">
          <button type="button" class="court-step" data-adv-step="${key}" data-d="-1" aria-label="Bớt" ${value <= min ? "disabled" : ""}>−</button>
          <strong>${value}</strong>
          <button type="button" class="court-step" data-adv-step="${key}" data-d="1" aria-label="Thêm" ${value >= max ? "disabled" : ""}>+</button>
        </div>
      </div>`;
  }

  function renderGearForm() {
    const form = document.getElementById("gear-form");
    if (!form) return;
    const f = GEAR_FORMS[gear.kind];
    const a = gear.answers[gear.kind];
    const kind = KIND_OF[gear.kind];
    document.querySelectorAll("[data-gear-kind]").forEach((btn) => {
      const on = btn.dataset.gearKind === gear.kind;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (gear.kind === "shuttles" && !a.perNight) Object.assign(a, nightDefaults());
    form.innerHTML = `
      <p class="adv-lead"><img src="/static/img/aff/${f.art}.svg" alt="" aria-hidden="true" /><span><strong>${escapeHtml(f.intro)}</strong><small data-adv-count="${kind}">${escapeHtml(
        catalogLine(kind) || ""
      )}</small></span></p>
      <section class="adv-block">
        <div class="adv-group">
          ${f.questions.map((q) => questionRow(q, a[q.key], "gear-q")).join("")}
          ${questionRow(brandQuestion(kind), a.brand || "any", "gear-q", kind)}
          ${f.toggles.map(([key, label]) => switchRow(`gear-${key}`, label, "", a[key], `data-gear-toggle="${key}"`)).join("")}
        </div>
      </section>
      ${
        gear.kind === "shuttles"
          ? `<section class="adv-block">
              <div class="adv-h-row"><h4 class="adv-h">Tiền cầu mỗi buổi</h4>${a.fromStock ? `<small>theo Kho cầu của nhóm</small>` : ""}</div>
              <div class="adv-group adv-steps">
                ${stepper("perNight", a.perNight, "Mỗi buổi dùng (quả)", 1, 60)}
                ${stepper("people", a.people, "Số người chia", 1, 40)}
              </div>
            </section>`
          : ""
      }`;
    requestGear();
  }

  function requestGear() {
    clearTimeout(gear.timer);
    gear.timer = setTimeout(fetchGear, 120);
  }

  async function fetchGear() {
    const seq = ++gear.seq;
    const box = document.getElementById("gear-result");
    box?.classList.add("is-busy");
    const { perNight: _night, people: _people, fromStock: _stock, ...answers } = gear.answers[gear.kind];
    try {
      const res = await fetch("/api/advisor/gear", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: gear.kind, ...answers }),
      });
      const data = await res.json().catch(() => ({}));
      if (seq !== gear.seq) return;
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Chưa lấy được gợi ý, thử lại sau.");
      gear.result = data;
      renderGearResult(data);
    } catch (err) {
      if (seq !== gear.seq) return;
      if (box) box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message || "Mất kết nối, thử lại nhé.")}</p>`;
    } finally {
      if (seq === gear.seq) box?.classList.remove("is-busy");
    }
  }

  function perNight(p) {
    const a = gear.answers.shuttles;
    if (!hasPrice(p.price_vnd)) return null;
    const tube = (Number(p.price_vnd[0]) + Number(p.price_vnd[1])) / 2;
    const night = Math.round((tube / 12) * a.perNight / 1000) * 1000;
    const each = Math.round(night / Math.max(1, a.people) / 500) * 500;
    return { night, each };
  }

  function gearDetail(p) {
    const cost = gear.kind === "shuttles" ? perNight(p) : null;
    return `
      ${(p.tags || []).length ? `<div class="adv-tags">${p.tags.map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>` : ""}
      ${p.note && !p._noteShown ? `<p class="adv-note">${escapeHtml(p.note)}</p>` : ""}
      ${(p.reasons || []).length ? `<ul class="adv-reasons">${p.reasons.map((t) => `<li class="is-ok">${escapeHtml(t)}</li>`).join("")}</ul>` : ""}
      ${
        cost
          ? `<p class="adv-cost">≈ <strong>${escapeHtml(vnd(cost.night))}</strong> mỗi buổi (${gear.answers.shuttles.perNight} quả) · <strong>${escapeHtml(
              vnd(cost.each)
            )}</strong> mỗi người</p>`
          : ""
      }
      ${buyHtml(p)}`;
  }

  function renderGearResult(data) {
    const box = document.getElementById("gear-result");
    if (!box) return;
    const picks = data.picks || [];
    const unit = { shoes: "", strings: "giá mỗi vỉ", shuttles: "giá mỗi ống" }[data.kind] || "";
    const extra = data.kind === "shuttles" ? (p) => (perNight(p) ? `${shortVnd(perNight(p).each)}/người` : "") : null;
    box.innerHTML = `
      ${
        data.tension
          ? `<section class="adv-block"><div class="adv-spec-grid is-one"><div class="adv-spec"><small>Độ căng hợp với bạn</small><strong>${data.tension[0]}–${data.tension[1]} lbs</strong></div></div></section>`
          : ""
      }
      <section class="adv-block">
        <div class="adv-h-row"><h4 class="adv-h">Gợi ý cho bạn</h4>${unit ? `<small>${escapeHtml(unit)}</small>` : ""}</div>
        ${data.brand_note ? `<p class="adv-brand-note">${escapeHtml(data.brand_note)}</p>` : ""}
        ${
          picks.length
            ? `<div class="adv-list">${picks
                .map((p, i) => pickRow(p, i, { display: true, detail: gearDetail, extra, all: picks, photos: anyPhoto(picks), kind: gear.kind }))
                .join("")}</div>`
            : `<p class="adv-empty">Chưa có mẫu nào trong tầm giá này — thử nới ngân sách hoặc chọn "Tất cả" ở Hãng.</p>`
        }
        ${picks.length === 1 ? `<p class="adv-empty">Tầm giá này mới có 1 mẫu — nới ngân sách để xem thêm.</p>` : ""}
      </section>
      ${
        (data.tips || []).length
          ? `<details class="adv-fold adv-tips"><summary><span>Mẹo nhỏ</span><span class="sf-chev" aria-hidden="true"></span></summary><ul class="adv-dots">${data.tips
              .map((t) => `<li>${escapeHtml(t)}</li>`)
              .join("")}</ul></details>`
          : ""
      }
      <p class="advisor-disclaimer">Giá tham khảo, thay đổi theo shop. ${
        anyPhoto(picks) ? "Ảnh sản phẩm là ảnh của hãng, lấy từ trang chính hãng — mở một mẫu để xem nguồn. " : ""
      }SmashPay có thể nhận hoa hồng nhỏ khi bạn mua qua link — giá bạn trả không đổi.</p>
    `;
  }

  function onGearClick(e) {
    const kindBtn = e.target.closest("[data-gear-kind]");
    if (kindBtn) {
      if (gear.kind !== kindBtn.dataset.gearKind) {
        gear.kind = kindBtn.dataset.gearKind;
        adv.openRow = null;
        renderGearForm();
        beginTaste();
      }
      return true;
    }
    const chip = e.target.closest("[data-gear-q]");
    if (chip) {
      const answers = gear.answers[gear.kind];
      if (answers[chip.dataset.gearQ] === chip.dataset.v) return true;
      answers[chip.dataset.gearQ] = chip.dataset.v;
      markChip(chip);
      saveAnswers();
      if (chip.dataset.gearQ !== "brand") touchTaste(gear.kind, chip.dataset.gearQ);
      requestGear();
      return true;
    }
    const step = e.target.closest("[data-adv-step]");
    if (step) {
      const a = gear.answers.shuttles;
      const key = step.dataset.advStep;
      const max = key === "perNight" ? 60 : 40;
      a[key] = Math.max(1, Math.min(max, (Number(a[key]) || 1) + Number(step.dataset.d)));
      if (key === "perNight") a.fromStock = false;
      saveAnswers();
      renderGearForm();
      return true;
    }
    return false;
  }

  function onGearChange(e) {
    const key = e.target && e.target.dataset ? e.target.dataset.gearToggle : "";
    if (!key) return false;
    gear.answers[gear.kind][key] = Boolean(e.target.checked);
    saveAnswers();
    touchTaste(gear.kind, key);
    requestGear();
    return true;
  }

  // ---------- Đồ tập (19/12/2026, mẫu B1–B2) ----------
  // Small training gear for the part of the game the player works on: the same parts, the same
  // chips and the same drills as Góc tập luyện (app.js coachDrillCardHtml), so the two read as
  // one. No brand, no photo: a price range SmashPay wrote itself and a shop search (link
  // labelled "Link tiếp thị"). GET /api/advisor/practice (practice_gear.py).

  const practice = {
    data: null,
    busy: false,
    error: "",
    focus: loadPracticeFocus(),
    problem: "",
    problemsOpen: false,
    openItem: "",
    drillsOpen: false,
    hint: null,
    asked: false,
  };

  function loadPracticeFocus() {
    try {
      return String(JSON.parse(localStorage.getItem(STORE_KEY) || "{}").practice || "");
    } catch (_) {
      return "";
    }
  }

  function savePracticeFocus() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "{}") || {};
      saved.practice = practice.focus;
      localStorage.setItem(STORE_KEY, JSON.stringify(saved));
    } catch (_) {}
  }

  // "60–150k" (mẫu B1): one unit at the end when both ends are under a million.
  function practicePrice(range) {
    if (!hasPrice(range)) return "Xem giá";
    const [lo, hi] = range.map(Number);
    if (hi < 1_000_000) return lo === hi ? shortVnd(lo) : `${Math.round(lo / 1000)}–${Math.round(hi / 1000)}k`;
    return priceShort(range);
  }

  function practiceIcon(name) {
    if (name === "socks") return "/static/img/aff/socks.svg";
    return `/static/img/icons/${name}.svg`;
  }

  function renderPracticePanel(panel) {
    if (!panel) return;
    panel.innerHTML = `<div id="practice-body"><p class="muted small">Đang tải…</p></div>`;
    loadPractice();
  }

  async function loadPractice() {
    if (practice.busy) return;
    practice.busy = true;
    try {
      const [res, hint] = await Promise.all([
        fetch("/api/advisor/practice"),
        !practice.asked && typeof window.practiceHint === "function" ? window.practiceHint().catch(() => null) : Promise.resolve(null),
      ]);
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Chưa tải được đồ tập, thử lại sau.");
      practice.data = data;
      practice.error = "";
      if (hint) {
        practice.hint = hint;
        // The part chosen last in Góc tập luyện, else the first one the matches point to.
        if (!practice.asked) {
          const ids = data.focus.map((f) => f.id);
          const pick = [hint.last, ...(hint.suggested || [])].find((id) => ids.includes(id));
          if (pick) practice.focus = pick;
        }
      }
      practice.asked = true;
    } catch (err) {
      practice.error = err.message || "Mất kết nối, thử lại nhé.";
    } finally {
      practice.busy = false;
    }
    renderPracticeBody();
  }

  function practiceFocusList() {
    return (practice.data && practice.data.focus) || [];
  }

  function currentFocus() {
    const list = practiceFocusList();
    return list.find((f) => f.id === practice.focus) || list.find((f) => f.id === "smash") || list[0] || null;
  }

  function practiceRow(entry, item, focus) {
    const open = practice.openItem === item.id;
    const drills = focus && focus.drills && focus.drills.length ? focus.drills : [];
    const unit = item.unit ? `<small class="adv-row-extra">${escapeHtml(item.unit.replace("/", "mỗi "))}</small>` : "";
    const detail = open
      ? `<div class="adv-detail acc-detail">
          <p><b>Cách dùng:</b> ${escapeHtml(item.how)}</p>
          <p><b>Chọn:</b> ${escapeHtml(item.choose)}</p>
          <p><b>Lưu ý:</b> ${escapeHtml(item.note)}</p>
          ${
            ttHref(item)
              ? `<div class="adv-buy-shops">
            <a class="btn btn-primary btn-sm" href="${escapeHtml(item.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-practice-buy="${escapeHtml(item.id)}">Xem trên Shopee</a>
            <a class="btn btn-primary btn-sm" href="${escapeHtml(ttHref(item))}" target="_blank" rel="noopener noreferrer sponsored" data-practice-buy="${escapeHtml(item.id)}" data-practice-tt="1">Xem trên TikTok Shop</a>
          </div>
          <p class="adv-aff"><span class="ad-label">Link tiếp thị</span> Mua ở sàn nào là do bạn chọn · giá bạn trả không đổi</p>`
              : `<div class="acc-actions">
            <a class="btn btn-primary btn-sm" href="${escapeHtml(item.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-practice-buy="${escapeHtml(item.id)}">Xem giá trên Shopee</a>
            <span class="ad-label">Link tiếp thị</span>
          </div>`
          }
          ${
            drills.length
              ? `<button type="button" class="acc-fold" aria-expanded="${practice.drillsOpen ? "true" : "false"}" data-practice-drills>
                  <span class="acc-ico"><img class="ico" src="/static/img/icons/coach.svg" alt="" aria-hidden="true" /></span>
                  <span class="acc-fold-text"><b>${drills.length} bài tập ${escapeHtml(focus.name)}</b><small>Giống Góc tập luyện · có video TikTok</small></span>
                  <span class="sf-chev" aria-hidden="true"></span>
                </button>
                ${
                  practice.drillsOpen && typeof window.coachDrillCardHtml === "function"
                    ? `<div class="acc-drills">${drills.map((dr, i) => window.coachDrillCardHtml(dr, i)).join("")}</div>`
                    : ""
                }`
              : ""
          }
        </div>`
      : "";
    return `
      <div class="adv-row${open ? " is-open" : ""}" data-row="${escapeHtml(item.id)}">
        <button type="button" class="adv-row-main" data-practice-item="${escapeHtml(item.id)}" aria-expanded="${open ? "true" : "false"}">
          <span class="acc-ico"><img src="${escapeHtml(practiceIcon(item.icon))}" alt="" aria-hidden="true" /></span>
          <span class="adv-row-text">
            <span class="adv-row-top"><small>${escapeHtml(entry.kicker)}</small></span>
            <strong>${escapeHtml(item.name)}</strong>
            <span class="adv-why">Vì ${escapeHtml(entry.why)}</span>
          </span>
          <span class="adv-row-side"><span class="adv-price">${escapeHtml(practicePrice(item.price_vnd))}</span>${unit}</span>
          <span class="sf-chev" aria-hidden="true"></span>
        </button>
        ${detail}
      </div>`;
  }

  function renderPracticeBody() {
    const box = document.getElementById("practice-body");
    if (!box) return;
    if (practice.error && !practice.data) {
      box.innerHTML = `<div class="advisor-load-error"><p>${escapeHtml(practice.error)}</p><button type="button" class="btn btn-primary btn-sm" data-practice-retry>Thử lại</button></div>`;
      return;
    }
    if (!practice.data) {
      box.innerHTML = `<p class="muted small">Đang tải…</p>`;
      return;
    }
    const focusList = practiceFocusList();
    const problems = practice.data.problems || [];
    const problem = practice.problem ? problems.find((p) => p.id === practice.problem) : null;
    const focus = problem ? null : currentFocus();
    const hint = practice.hint;
    const suggested = (hint && hint.suggested) || [];
    const dotLabel = suggested.some((id) => focusList.some((f) => f.id === id))
      ? ` <small><i class="coach-chip-dot" aria-hidden="true"></i>gợi ý từ các trận${hint.name ? ` của ${escapeHtml(hint.name)}` : ""}</small>`
      : "";
    const chips = focusList
      .map((f) => {
        const on = !problem && focus && f.id === focus.id;
        const dot = suggested.includes(f.id);
        return `<button type="button" class="coach-chip${on ? " is-active" : ""}${dot ? " is-suggested" : ""}" data-practice-focus="${escapeHtml(f.id)}" aria-pressed="${on}">${
          dot ? `<i class="coach-chip-dot" aria-hidden="true"></i>` : ""
        }${escapeHtml(f.name)}${dot ? `<span class="sr-only"> (gợi ý)</span>` : ""}</button>`;
      })
      .join("");
    const problemChips = problems
      .map(
        (p) =>
          `<button type="button" class="coach-chip${problem && problem.id === p.id ? " is-active" : ""}" data-practice-problem="${escapeHtml(p.id)}" aria-pressed="${
            problem && problem.id === p.id ? "true" : "false"
          }">${escapeHtml(p.name)}</button>`
      )
      .join("");
    const target = problem || focus;
    const entries = target ? target.gear || [] : [];
    const items = practice.data.items || {};
    const head = problem ? `Đồ cho “${problem.name}”` : focus ? `Đồ hỗ trợ phần ${focus.name}` : "";
    const problemsOpen = practice.problemsOpen || !!problem;
    box.innerHTML = `
      <p class="adv-lead"><img src="/static/img/aff/grip.svg" alt="" aria-hidden="true" /><span><strong>Đồ tập đúng phần bạn đang tập</strong><small>Cùng các phần của Góc tập luyện · không cần chính hãng</small></span></p>
      <section class="adv-block">
        <div class="adv-group acc-focus">
          <p class="coach-label">Bạn muốn cải thiện phần nào?${dotLabel}</p>
          <div class="coach-chips">${chips}</div>
          ${target ? `<p class="coach-why"><strong>${escapeHtml(target.name)}:</strong> ${escapeHtml(target.why)}</p>` : ""}
          <button type="button" class="acc-fold is-problems" aria-expanded="${problemsOpen ? "true" : "false"}" data-practice-problems>
            <span class="acc-fold-text"><b>Hoặc đồ đang làm khó bạn</b><small>${escapeHtml(problems.map((p) => p.name).join(" · "))}</small></span>
            <span class="sf-chev" aria-hidden="true"></span>
          </button>
          ${problemsOpen ? `<div class="coach-chips acc-problem-chips">${problemChips}</div>` : ""}
        </div>
      </section>
      ${entries.length ? `<div class="acc-list-head">${escapeHtml(head)} · ${entries.length} món</div>` : ""}
      ${
        entries.length
          ? `<section class="adv-block acc-list">${entries
              .filter((e) => items[e.id])
              .map((e) => practiceRow(e, items[e.id], focus))
              .join("")}</section>`
          : ""
      }
      <p class="acc-note">Giá là khoảng tham khảo SmashPay tự ghi, không lấy từ sàn. SmashPay có thể nhận hoa hồng nhỏ khi bạn mua qua link — giá bạn trả không đổi. Đau kéo dài thì đi khám, đừng chỉ dựa vào băng hay đai.</p>`;
  }

  function onPracticeClick(e) {
    if (adv.tab !== "practice") return false;
    if (e.target.closest("[data-practice-retry]")) {
      practice.error = "";
      renderPracticeBody();
      loadPractice();
      return true;
    }
    const chip = e.target.closest("[data-practice-focus]");
    if (chip) {
      practice.focus = chip.dataset.practiceFocus;
      practice.problem = "";
      practice.openItem = "";
      practice.drillsOpen = false;
      savePracticeFocus();
      trackMonetizationEvent("practice_gear", `focus_${practice.focus}`.slice(0, 40));
      renderPracticeBody();
      return true;
    }
    if (e.target.closest("[data-practice-problems]")) {
      practice.problemsOpen = !(practice.problemsOpen || !!practice.problem);
      if (!practice.problemsOpen) practice.problem = "";
      renderPracticeBody();
      return true;
    }
    const prob = e.target.closest("[data-practice-problem]");
    if (prob) {
      practice.problem = practice.problem === prob.dataset.practiceProblem ? "" : prob.dataset.practiceProblem;
      practice.problemsOpen = true;
      practice.openItem = "";
      practice.drillsOpen = false;
      if (practice.problem) trackMonetizationEvent("practice_gear", `problem_${practice.problem}`.slice(0, 40));
      renderPracticeBody();
      return true;
    }
    const row = e.target.closest("[data-practice-item]");
    if (row) {
      const id = row.dataset.practiceItem;
      practice.openItem = practice.openItem === id ? "" : id;
      practice.drillsOpen = false;
      if (practice.openItem) trackMonetizationEvent("practice_gear", `item_${id}`.slice(0, 40));
      renderPracticeBody();
      if (practice.openItem) document.querySelector(`#practice-body .adv-row[data-row="${CSS.escape(id)}"]`)?.scrollIntoView({ behavior: "smooth", block: "start" });
      return true;
    }
    if (e.target.closest("[data-practice-drills]")) {
      practice.drillsOpen = !practice.drillsOpen;
      if (practice.drillsOpen) trackMonetizationEvent("practice_gear", "drills");
      renderPracticeBody();
      return true;
    }
    const buy = e.target.closest("[data-practice-buy]");
    if (buy) {
      trackMonetizationEvent("advisor_click", `${buy.dataset.practiceTt ? "tt_" : ""}gear_${buy.dataset.practiceBuy}`.slice(0, 40));
      return true;
    }
    const video = e.target.closest("[data-train-video]");
    if (video) {
      trackMonetizationEvent("training_video", /^(youtube|tiktok_pin|tiktok_[0-2])$/.test(video.dataset.trainVideo) ? video.dataset.trainVideo : "tiktok");
      return true;
    }
    return false;
  }

  // ---------- events ----------

  function onClick(e) {
    const tabBtn = e.target.closest("[data-advisor-tab]");
    if (tabBtn) {
      switchTab(tabBtn.dataset.advisorTab);
      return;
    }
    if (onRulesClick(e) || onGearClick(e) || onPracticeClick(e)) return;
    const chip = e.target.closest(".advisor-chip[data-q]");
    if (chip) {
      const { q, v } = chip.dataset;
      if (adv.answers[q] === v) return;
      adv.answers[q] = v;
      markChip(chip);
      saveAnswers();
      if (q !== "brand") touchTaste("racket", q);
      requestRacket();
      return;
    }
    const row = e.target.closest("[data-adv-row]");
    if (row) {
      const id = row.dataset.advRow;
      adv.openRow = adv.openRow === id ? null : id;
      adv.comparing = null;
      const holder = row.closest(".adv-row");
      if (adv.tab === "gear" && gear.result) renderGearResult(gear.result);
      else if (adv.result) renderRacketResult(adv.result);
      if (adv.openRow) {
        const again = document.querySelector(`.adv-row[data-row="${CSS.escape(id)}"]`);
        again?.scrollIntoView({ behavior: "smooth", block: "start" });
      }
      void holder;
      return;
    }
    const cmp = e.target.closest("[data-adv-compare]");
    if (cmp) {
      const id = cmp.dataset.advCompare;
      adv.comparing = adv.comparing === id ? null : id;
      renderRacketResult(adv.result);
      if (adv.comparing) document.querySelector(".adv-vs")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    const vs = e.target.closest("[data-adv-with]");
    if (vs && adv.comparing) {
      adv.compare = [adv.comparing, vs.dataset.advWith];
      adv.comparing = null;
      adv.openRow = null;
      trackMonetizationEvent("advisor_open", "compare");
      renderRacketResult(adv.result);
      document.getElementById("adv-compare")?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (e.target.closest("[data-adv-seephoto]")) {
      trackMonetizationEvent("advisor_open", "photo");
      return;
    }
    if (e.target.closest("[data-adv-compare-clear]")) {
      adv.compare = [];
      renderRacketResult(adv.result);
      return;
    }
    const buy = e.target.closest("[data-advisor-click]");
    if (buy) {
      // Opening a shop link is the strongest sign the answers on screen are the real ones.
      taste()?.engage();
      trackMonetizationEvent("advisor_click", buy.dataset.advisorClick);
      return;
    }
    if (e.target.closest("[data-advisor-keep]")) {
      if (typeof window.tasteKeepFromAdvisor === "function") window.tasteKeepFromAdvisor({ ...adv.answers });
      if (adv.result) renderRacketResult(adv.result);
      return;
    }
    if (e.target.closest("[data-advisor-copy]")) {
      taste()?.engage();
      trackMonetizationEvent("advisor_click", "copy");
      copyText(summaryText(), "Đã copy gợi ý — dán vào Zalo gửi bạn nhé.");
      return;
    }
    if (e.target.closest("[data-advisor-share]")) {
      taste()?.engage();
      shareLink();
      return;
    }
    if (e.target.closest("[data-advisor-peek]")) {
      document.getElementById("adv-picks")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function onChange(e) {
    if (onGearChange(e)) return;
    if (e.target && e.target.id === "advisor-pain") {
      adv.answers.pain = Boolean(e.target.checked);
      saveAnswers();
      touchTaste("racket", "pain");
      requestRacket();
    }
  }

  window.SmashAdvisor = { open, leave, answers: () => ({ ...adv.answers }) };
})();
