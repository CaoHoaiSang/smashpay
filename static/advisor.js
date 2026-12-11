/* SmashPay badminton advisor (#tu-van): racket picker today, more topics as tabs.
 * Lazy-loaded by app.js (loadAdvisorScript) the first time someone opens the advisor.
 * Uses app.js globals: escapeHtml, vnd, showToast, trackMonetizationEvent, iconImg.
 * Exposes window.SmashAdvisor.open(tab). */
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
  const TABS = [{ id: "racket", label: "Chọn vợt", icon: "racket", render: renderRacketPanel }];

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
      localStorage.setItem(STORE_KEY, JSON.stringify({ racket: adv.answers }));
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
    root.innerHTML = `${tabs}${TABS.map(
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
  }

  function open(tab) {
    renderShell();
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
          <strong>${escapeHtml(`${s.brand || ""} ${s.model || ""}`.trim())}</strong>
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

  // ---------- events ----------

  function onClick(e) {
    const tabBtn = e.target.closest("[data-advisor-tab]");
    if (tabBtn) {
      switchTab(tabBtn.dataset.advisorTab);
      return;
    }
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
      requestRacket();
      return;
    }
    const buy = e.target.closest("[data-advisor-click]");
    if (buy) {
      trackMonetizationEvent("advisor_click", buy.dataset.advisorClick);
      return;
    }
    if (e.target.closest("[data-advisor-copy]")) {
      trackMonetizationEvent("advisor_click", "copy");
      copyText(summaryText(), "Đã copy gợi ý — dán vào Zalo gửi bạn nhé.");
      return;
    }
    if (e.target.closest("[data-advisor-share]")) {
      shareLink();
      return;
    }
    if (e.target.closest("[data-advisor-peek]")) {
      document.querySelector("#advisor-result .advisor-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function onChange(e) {
    if (e.target && e.target.id === "advisor-pain") {
      adv.answers.pain = Boolean(e.target.checked);
      saveAnswers();
      requestRacket();
    }
  }

  window.SmashAdvisor = { open };
})();
