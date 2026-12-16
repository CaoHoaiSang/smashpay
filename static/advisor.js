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
    { id: "racket", label: "Chọn vợt", icon: "racket", render: renderRacketPanel },
    { id: "gear", label: "Giày · Cước · Cầu", icon: "shoe", render: renderGearPanel },
    { id: "rules", label: "Luật cầu lông", icon: "rulebook", render: renderRulesPanel },
  ];

  const adv = {
    tab: "racket",
    answers: loadAnswers(),
    result: null,
    seq: 0,
    timer: null,
    rendered: {},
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
    const tabs =
      TABS.length > 1
        ? `<div class="advisor-tabs" role="tablist" aria-label="Chủ đề tư vấn">${TABS.map(
            (t) =>
              `<button type="button" class="advisor-tab" role="tab" data-advisor-tab="${t.id}" aria-selected="false">${iconImg(
                t.icon
              )} ${escapeHtml(t.label)}</button>`
          ).join("")}</div>`
        : "";
    root.innerHTML = `${tabs}<div id="advisor-taste" class="advisor-taste"></div>${TABS.map(
      (t) => `<div class="advisor-panel hidden" id="advisor-panel-${t.id}" role="tabpanel"></div>`
    ).join("")}`;
    root.addEventListener("click", onClick);
    root.addEventListener("change", onChange);
  }

  function switchTab(id) {
    const tab = TABS.find((t) => t.id === id) || TABS[0];
    adv.tab = tab.id;
    document.querySelectorAll("#advisor-body .advisor-tab").forEach((btn) => {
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
    if (opts && opts.profile) applyProfile(opts.profile);
    if (opts && opts.gearKind && GEAR_FORMS[opts.gearKind]) gear.kind = opts.gearKind;
    switchTab(tab || adv.tab);
  }

  // ---------- racket picker ----------

  function renderRacketPanel(panel) {
    if (!panel) return;
    const a = adv.answers;
    panel.innerHTML = `
      <div class="advisor-intro">
        <img class="advisor-intro-art" src="/static/img/aff/racket.svg" alt="" aria-hidden="true" />
        <div>
          <strong>Chọn vài ý — gợi ý cập nhật ngay</strong>
          <span>SmashPay so thông số (nặng đầu/nhẹ đầu, độ cứng thân, trọng lượng) với lối chơi của bạn.</span>
        </div>
      </div>
      <div class="advisor-questions">
        ${RACKET_QUESTIONS.map(
          (q) => `
          <fieldset class="advisor-q">
            <legend>${escapeHtml(q.label)}</legend>
            <div class="advisor-chips${q.options.some((o) => o[2]) ? " has-hints" : ""}">
              ${q.options
                .map(
                  ([value, label, hint]) => `
                <button type="button" class="advisor-chip${a[q.key] === value ? " active" : ""}" data-q="${q.key}" data-v="${value}" aria-pressed="${
                    a[q.key] === value ? "true" : "false"
                  }">
                  <span>${escapeHtml(label)}</span>${hint ? `<small>${escapeHtml(hint)}</small>` : ""}
                </button>`
                )
                .join("")}
            </div>
          </fieldset>`
        ).join("")}
        <label class="advisor-pain">
          <input type="checkbox" id="advisor-pain" ${a.pain ? "checked" : ""} />
          <span><strong>Đang hay đau cổ tay / khuỷu tay</strong><small>Ưu tiên vợt êm, nhẹ và căng cước thấp hơn</small></span>
        </label>
      </div>
      <div id="advisor-result" class="advisor-result" aria-live="polite">
        <p class="muted small advisor-loading">Đang tìm vợt hợp với bạn…</p>
      </div>
      <button type="button" class="advisor-peek hidden" id="advisor-peek" data-advisor-peek="1"></button>
    `;
    // The floating "best match" pill only helps while the results are still below the fold.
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
      renderRacketResult(data);
    } catch (err) {
      if (seq !== adv.seq) return;
      if (box) box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message || "Mất kết nối, thử lại nhé.")}</p>`;
    } finally {
      if (seq === adv.seq) box?.classList.remove("is-busy");
    }
  }

  function specChips(profile) {
    const chips = [
      ["Trọng lượng", profile.weight_text],
      ["Cân bằng", profile.balance_text],
      ["Độ cứng", profile.flex_text],
      ["Căng cước", `${profile.tension[0]}–${profile.tension[1]} lbs`],
    ];
    return chips
      .map(([k, v]) => `<span class="advisor-spec"><small>${escapeHtml(k)}</small>${escapeHtml(v)}</span>`)
      .join("");
  }

  function racketCard(r, index) {
    const tags = [
      r.weights && r.weights.length ? r.weights.join(" / ") : "",
      r.balance_text,
      r.flex_text,
      r.max_tension_lbs ? `căng tối đa ${r.max_tension_lbs} lbs` : "",
    ].filter(Boolean);
    const badge = r.upgrade
      ? `<span class="advisor-badge is-upgrade">Nhỉnh hơn ngân sách</span>`
      : r.cheaper
      ? `<span class="advisor-badge is-saver">Tiết kiệm hơn</span>`
      : "";
    const score = Math.max(0, Math.min(100, Number(r.score) || 0));
    return `
      <article class="advisor-racket${index === 0 ? " is-top" : ""}">
        <div class="advisor-rank" aria-label="Hạng ${index + 1}">${index + 1}</div>
        <div class="advisor-racket-main">
          <div class="advisor-racket-head">
            <span class="advisor-brand">${escapeHtml(r.brand || "")}</span>
            <strong>${escapeHtml(r.model || "")}</strong>
            ${badge}
          </div>
          <div class="advisor-match" title="Độ hợp với lựa chọn của bạn">
            <div class="advisor-match-bar"><i style="width:${score}%"></i></div>
            <span>${score}% hợp</span>
          </div>
          <div class="advisor-tags">${tags.map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>
          ${r.note ? `<p class="advisor-note">${escapeHtml(r.note)}</p>` : ""}
          <ul class="advisor-reasons">
            ${(r.reasons || []).map((t) => `<li class="is-ok">${escapeHtml(t)}</li>`).join("")}
            ${(r.cautions || []).map((t) => `<li class="is-warn">${escapeHtml(t)}</li>`).join("")}
          </ul>
          <div class="advisor-racket-foot">
            <span class="advisor-price">${escapeHtml(priceRange(r.price_vnd))}</span>
            <a class="btn btn-primary btn-sm" href="${escapeHtml(r.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(
              r.id || ""
            )}">Xem giá trên Shopee</a>
          </div>
        </div>
      </article>`;
  }

  function stringCard(s) {
    return `
      <article class="advisor-string">
        <div>
          <strong>${escapeHtml(displayName(s.brand, s.model))}</strong>
          ${s.gauge_mm ? `<small>${escapeHtml(String(s.gauge_mm).replace(".", ","))} mm</small>` : ""}
          ${s.note ? `<p>${escapeHtml(s.note)}</p>` : ""}
        </div>
        <div class="advisor-string-side">
          <span class="advisor-price">${escapeHtml(priceRange(s.price_vnd))}</span>
          <a class="btn btn-secondary btn-sm" href="${escapeHtml(s.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(
            s.id || ""
          )}">Xem giá</a>
        </div>
      </article>`;
  }

  function renderRacketResult(data) {
    const box = document.getElementById("advisor-result");
    if (!box) return;
    const p = data.profile;
    const rackets = data.rackets || [];
    box.innerHTML = `
      <section class="advisor-profile">
        <h4>Cây vợt hợp với bạn</h4>
        <div class="advisor-specs">${specChips(p)}</div>
        <ul class="advisor-why">${(p.why || []).map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>
        <p class="advisor-grip">${escapeHtml(p.grip || "")}</p>
      </section>
      <section class="advisor-section">
        <h4>Gợi ý cho bạn</h4>
        ${data.brand_note ? `<p class="advisor-brand-note">${escapeHtml(data.brand_note)}</p>` : ""}
        ${
          rackets.length
            ? rackets.map(racketCard).join("")
            : `<p class="muted small">Chưa có mẫu nào khớp ngân sách này — thử nới ngân sách hoặc chọn "Hãng nào cũng được".</p>`
        }
      </section>
      ${
        (data.strings || []).length
          ? `<section class="advisor-section">
              <h4>Cước nên đan</h4>
              <p class="muted small">Căng <strong>${p.tension[0]}–${p.tension[1]} lbs</strong> (không vượt mức tối đa ghi trên thân vợt).</p>
              ${data.strings.map(stringCard).join("")}
            </section>`
          : ""
      }
      ${
        (data.tips || []).length
          ? `<section class="advisor-tips"><h4>Mẹo mua vợt</h4><ul>${data.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul></section>`
          : ""
      }
      <div class="advisor-actions">
        <button type="button" class="btn btn-secondary btn-sm" data-advisor-copy="1">Copy kết quả gửi bạn</button>
        <button type="button" class="btn btn-secondary btn-sm" data-advisor-share="1">Gửi link tư vấn</button>
        ${
          taste() && !taste().isOff()
            ? `<button type="button" class="btn btn-secondary btn-sm advisor-keep" data-advisor-keep="1">${
                taste().profile() ? "Cập nhật hồ sơ của tôi" : "Lưu làm hồ sơ của tôi"
              }</button>`
            : ""
        }
      </div>
      <p class="advisor-disclaimer">Giá tham khảo, thay đổi theo shop và thời điểm. SmashPay có thể nhận hoa hồng nhỏ khi bạn mua qua link — giá bạn trả không đổi.</p>
    `;
    const peek = document.getElementById("advisor-peek");
    if (peek) {
      const top = rackets[0];
      peek.classList.toggle("hidden", !top);
      if (top) {
        peek.innerHTML = `<span>Hợp nhất: <strong>${escapeHtml(`${top.brand} ${top.model}`)}</strong> · ${Math.round(
          top.score
        )}%</span><span class="advisor-peek-cta">Xem ↓</span>`;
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

  const rulesState = { scoring: "15", format: "singles", phase: "serve", score: 0 };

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

  function renderRulesPanel(panel) {
    if (!panel) return;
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
      <div class="gear-switch" role="group" aria-label="Chọn đồ cần tư vấn">
        ${Object.entries(GEAR_FORMS)
          .map(([kind, f]) => `<button type="button" class="advisor-chip" data-gear-kind="${kind}">${escapeHtml(f.label)}</button>`)
          .join("")}
      </div>
      <div id="gear-form"></div>
      <div id="gear-result" class="advisor-result" aria-live="polite"></div>
    `;
    renderGearForm();
  }

  function renderGearForm() {
    const form = document.getElementById("gear-form");
    if (!form) return;
    const f = GEAR_FORMS[gear.kind];
    const a = gear.answers[gear.kind];
    document.querySelectorAll("[data-gear-kind]").forEach((btn) => {
      const on = btn.dataset.gearKind === gear.kind;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    form.innerHTML = `
      <p class="gear-intro">${escapeHtml(f.intro)}</p>
      <div class="advisor-questions">
        ${f.questions
          .map(
            (q) => `
          <fieldset class="advisor-q">
            <legend>${escapeHtml(q.label)}</legend>
            <div class="advisor-chips">
              ${q.options
                .map(
                  ([value, label]) =>
                    `<button type="button" class="advisor-chip${a[q.key] === value ? " active" : ""}" data-gear-q="${q.key}" data-v="${value}" aria-pressed="${
                      a[q.key] === value ? "true" : "false"
                    }"><span>${escapeHtml(label)}</span></button>`
                )
                .join("")}
            </div>
          </fieldset>`
          )
          .join("")}
        ${f.toggles
          .map(
            ([key, label]) => `
          <label class="advisor-pain gear-toggle">
            <input type="checkbox" data-gear-toggle="${key}" ${a[key] ? "checked" : ""} />
            <span><strong>${escapeHtml(label)}</strong></span>
          </label>`
          )
          .join("")}
      </div>`;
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
    try {
      const res = await fetch("/api/advisor/gear", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: gear.kind, ...gear.answers[gear.kind] }),
      });
      const data = await res.json().catch(() => ({}));
      if (seq !== gear.seq) return;
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Chưa lấy được gợi ý, thử lại sau.");
      renderGearResult(data);
    } catch (err) {
      if (seq !== gear.seq) return;
      if (box) box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message || "Mất kết nối, thử lại nhé.")}</p>`;
    } finally {
      if (seq === gear.seq) box?.classList.remove("is-busy");
    }
  }

  function gearCard(p, index) {
    const badge = p.upgrade
      ? `<span class="advisor-badge is-upgrade">Nhỉnh hơn ngân sách</span>`
      : p.cheaper
      ? `<span class="advisor-badge is-saver">Tiết kiệm hơn</span>`
      : "";
    return `
      <article class="advisor-racket gear-card${index === 0 ? " is-top" : ""}">
        <div class="advisor-rank" aria-label="Hạng ${index + 1}">${index + 1}</div>
        <div class="advisor-racket-main">
          <div class="advisor-racket-head">
            <strong>${escapeHtml(displayName(p.brand, p.model))}</strong>
            ${badge}
          </div>
          ${(p.tags || []).length ? `<div class="advisor-tags">${p.tags.map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>` : ""}
          ${p.note ? `<p class="advisor-note">${escapeHtml(p.note)}</p>` : ""}
          ${(p.reasons || []).length ? `<ul class="advisor-reasons">${p.reasons.map((t) => `<li class="is-ok">${escapeHtml(t)}</li>`).join("")}</ul>` : ""}
          <div class="advisor-racket-foot">
            <span class="advisor-price">${escapeHtml(priceRange(p.price_vnd))}</span>
            <a class="btn btn-primary btn-sm" href="${escapeHtml(p.buy_url || "#")}" target="_blank" rel="noopener noreferrer sponsored" data-advisor-click="${escapeHtml(
              p.id || ""
            )}">Xem giá trên Shopee</a>
          </div>
        </div>
      </article>`;
  }

  function renderGearResult(data) {
    const box = document.getElementById("gear-result");
    if (!box) return;
    const picks = data.picks || [];
    const unit = { shoes: "", strings: " / vỉ", shuttles: " / ống" }[data.kind] || "";
    box.innerHTML = `
      ${
        data.tension
          ? `<div class="gear-tension"><small>Độ căng hợp với bạn</small><strong>${data.tension[0]}–${data.tension[1]} lbs</strong></div>`
          : ""
      }
      <section class="advisor-section">
        <h4>Gợi ý cho bạn${unit ? ` <small class="muted">(giá${escapeHtml(unit)})</small>` : ""}</h4>
        ${
          picks.length
            ? picks.map(gearCard).join("")
            : `<p class="muted small">Chưa có mẫu nào trong tầm giá này — thử nới ngân sách nhé.</p>`
        }
        ${picks.length === 1 ? `<p class="muted small">Tầm giá này mới có 1 mẫu trong danh mục — nới ngân sách để xem thêm.</p>` : ""}
      </section>
      ${
        (data.tips || []).length
          ? `<section class="advisor-tips"><h4>Mẹo nhỏ</h4><ul>${data.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul></section>`
          : ""
      }
      <p class="advisor-disclaimer">Giá tham khảo tháng 12/2026, thay đổi theo shop. SmashPay có thể nhận hoa hồng nhỏ khi bạn mua qua link — giá bạn trả không đổi.</p>
    `;
  }

  function onGearClick(e) {
    const kindBtn = e.target.closest("[data-gear-kind]");
    if (kindBtn) {
      if (gear.kind !== kindBtn.dataset.gearKind) {
        gear.kind = kindBtn.dataset.gearKind;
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
      chip.parentElement.querySelectorAll(".advisor-chip").forEach((el) => {
        const on = el === chip;
        el.classList.toggle("active", on);
        el.setAttribute("aria-pressed", on ? "true" : "false");
      });
      saveAnswers();
      touchTaste(gear.kind, chip.dataset.gearQ);
      requestGear();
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

  // ---------- events ----------

  function onClick(e) {
    const tabBtn = e.target.closest("[data-advisor-tab]");
    if (tabBtn) {
      switchTab(tabBtn.dataset.advisorTab);
      return;
    }
    if (onRulesClick(e) || onGearClick(e)) return;
    const chip = e.target.closest(".advisor-chip[data-q]");
    if (chip) {
      const { q, v } = chip.dataset;
      if (adv.answers[q] === v) return;
      adv.answers[q] = v;
      chip.parentElement.querySelectorAll(".advisor-chip").forEach((el) => {
        const on = el === chip;
        el.classList.toggle("active", on);
        el.setAttribute("aria-pressed", on ? "true" : "false");
      });
      saveAnswers();
      touchTaste("racket", q);
      requestRacket();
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
      document.querySelector("#advisor-result .advisor-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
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
