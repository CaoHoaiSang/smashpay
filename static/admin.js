/* SmashPay admin (/quan-tri, old /#admin-stats): usage stats, monetization config editor, ad + PRO requests.
 * Lazy-loaded by app.js (loadAdminScript) only when the owner opens /quan-tri.
 * Đợt 6.1: the key is typed once on the lock screen and traded for an httpOnly session cookie
 * (POST /api/admin/session); this file never stores it, and requests carry X-SmashPay-Admin.
 * Uses app.js globals: state, escapeHtml, errorDetail, showToast, vnd,
 * renderMonetizationUi, loadMonetizationConfig. Exposes window.SmashAdmin.open(). */
(function () {
  "use strict";

  // Older versions kept the raw key here: remove it so it does not linger in this tab.
  try {
    sessionStorage.removeItem("smashpay.adminKey");
  } catch (_) {}
  const ADMIN_IDLE_MS = 30 * 60 * 1000;
  const ADMIN_PING_MS = 5 * 60 * 1000;
  const REF_SOURCE_LABELS = {
    pay: "Trang trả tiền (sau khi trả xong)",
    qr: "Ảnh mã QR đã lưu",
    recap: "Bộ thẻ Nhìn lại",
    fund: "Sổ quỹ 1 link",
    zalo: "Tin gửi nhóm Zalo",
  };
  const MAX_ADMIN_AFFILIATES = 12;
  const MAX_ADMIN_AD_PACKAGES = 4;
  const ADMIN_TABS = ["stats", "config", "ads", "pro"];
  const AD_STATUS_LABELS = { new: "🆕 Mới", contacted: "📞 Đã liên hệ", done: "✅ Đã chốt", rejected: "✖ Bỏ qua" };
  const adminState = {
    unlocked: false,
    remember: false,
    lastActivity: Date.now(),
    lastPing: 0,
    retryTimer: null,
    tab: "stats",
    stats: null,
    config: null,
    loadedTip: null,
    source: "default",
    updatedAt: "",
    today: "",
    dirty: false,
    saving: false,
    adRequests: null,
    pro: null,
    training: null, // GET /api/training (drill list + search links) for the video editor
    trainingLoading: false,
  };

  const TIKTOK_VIDEO = /^https:\/\/((www|vt|vm|m)\.)?tiktok\.com\//i;
  const YOUTUBE_VIDEO = /^https:\/\/((www|m)\.)?(youtube\.com|youtu\.be)\//i;
  const GOOGLE_TOKEN = /^[A-Za-z0-9_-]{20,100}$/;

  function googleTokenFrom(text) {
    const raw = String(text || "").trim();
    if (!raw) return "";
    if (raw.includes("<") && !/google-site-verification/i.test(raw)) return null;
    const m = raw.match(/content\s*=\s*["']([^"']+)["']/i);
    const token = (m ? m[1] : raw).trim();
    return GOOGLE_TOKEN.test(token) ? token : null;
  }

  function googleHint(text) {
    const token = googleTokenFrom(text);
    if (token === "") return { level: "muted", text: "⚪ Chưa có thẻ xác minh. Làm theo 5 bước bên dưới (chỉ cần làm 1 lần)." };
    if (token === null) return { level: "warn", text: "⚠️ Chưa đọc được mã. Dán nguyên dòng <meta name=\"google-site-verification\" content=\"...\"> mà Google đưa." };
    return { level: "good", text: `✅ Đọc được mã ${token.slice(0, 6)}… — Lưu cấu hình rồi quay lại Google bấm "Xác minh".` };
  }

  function videoHint(kind, url) {
    const value = String(url || "").trim();
    if (!value) return { level: "muted", text: `⚪ Để trống: nút mở trang tìm kiếm ${kind === "tiktok" ? "TikTok" : "YouTube"} đúng tên bài tập.` };
    const ok = (kind === "tiktok" ? TIKTOK_VIDEO : YOUTUBE_VIDEO).test(value);
    return ok
      ? { level: "good", text: `✅ Người chơi bấm sẽ mở thẳng video này.` }
      : { level: "warn", text: `⚠️ Không giống link ${kind === "tiktok" ? "TikTok" : "YouTube"}. Trên điện thoại: mở video → Chia sẻ → Sao chép liên kết.` };
  }

  function loadAdminTraining() {
    if (adminState.training || adminState.trainingLoading) return;
    adminState.trainingLoading = true;
    fetch("/api/training", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        adminState.training = data;
        const list = document.getElementById("admin-training-list");
        if (list && adminState.config) list.innerHTML = adminTrainingListHtml();
        const count = document.getElementById("admin-training-count");
        if (count && adminState.config) count.textContent = adminTrainingCountText();
      })
      .catch(() => {})
      .finally(() => {
        adminState.trainingLoading = false;
      });
  }

  function adminTrainingVideos() {
    const cfg = adminState.config;
    cfg.training = cfg.training && typeof cfg.training === "object" ? cfg.training : { enabled: true, videos: {} };
    cfg.training.videos = cfg.training.videos && typeof cfg.training.videos === "object" ? cfg.training.videos : {};
    return cfg.training.videos;
  }

  function adminTrainingCountText() {
    const focus = adminState.training?.focus || [];
    const total = focus.reduce((n, f) => n + f.drills.length, 0);
    const videos = adminTrainingVideos();
    const chosen = Object.values(videos).filter((v) => v && (v.tiktok || v.youtube)).length;
    return total ? `${total} bài đều có tìm kiếm sẵn · ${chosen} bài có video ghim` : "";
  }

  function adminTrainingListHtml() {
    const focus = adminState.training?.focus || [];
    if (!focus.length) return `<p class="muted small">Đang tải danh sách bài tập…</p>`;
    const videos = adminTrainingVideos();
    return focus
      .map((f) => {
        const picked = f.drills.filter((d) => videos[d.id]?.tiktok || videos[d.id]?.youtube).length;
        const drills = f.drills
          .map((d) => {
            const v = videos[d.id] || {};
            const tHint = videoHint("tiktok", v.tiktok);
            const yHint = videoHint("youtube", v.youtube);
            return `
              <div class="admin-train-drill">
                <div class="admin-train-drill-head">
                  <strong>${escapeHtml(d.title)}</strong>
                  ${d.term ? `<small class="admin-train-term">${escapeHtml(d.term)}${d.term_en ? ` · ${escapeHtml(d.term_en)}` : ""}</small>` : ""}
                  <span class="admin-train-search">${
                    (d.searches || [{ label: "Tìm trên TikTok", tiktok: d.tiktok_search || d.tiktok }])
                      .map((s) => `<a href="${escapeHtml(s.tiktok)}" target="_blank" rel="noopener" title="${escapeHtml(s.query || "")}">${escapeHtml(s.label)} ↗</a>`)
                      .join("")
                  }<a href="${escapeHtml(d.youtube_search || d.youtube)}" target="_blank" rel="noopener">YouTube ↗</a></span>
                </div>
                ${adminInput(`training.videos.${d.id}.tiktok`, v.tiktok || "", {
                  label: "Ghim video TikTok (tùy chọn)",
                  type: "url",
                  placeholder: "https://vt.tiktok.com/...",
                  maxlength: 500,
                  extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
                })}
                <p class="admin-link-hint is-${tHint.level}" data-video-hint="${escapeHtml(d.id)}.tiktok">${escapeHtml(tHint.text)}</p>
                ${adminInput(`training.videos.${d.id}.youtube`, v.youtube || "", {
                  label: "Link video YouTube (tùy chọn)",
                  type: "url",
                  placeholder: "https://youtube.com/shorts/...",
                  maxlength: 500,
                  extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
                })}
                <p class="admin-link-hint is-${yHint.level}" data-video-hint="${escapeHtml(d.id)}.youtube">${escapeHtml(yHint.text)}</p>
              </div>`;
          })
          .join("");
        return `
          <details class="admin-train-focus">
            <summary><span>${escapeHtml(f.name)}</span><small>${picked ? `${picked}/${f.drills.length} có video ghim` : "tự tìm theo tên kỹ thuật"}</small></summary>
            ${drills}
          </details>`;
      })
      .join("");
  }

  function adminTodoHtml(cfg, notAffiliate) {
    const items = [];
    if (notAffiliate)
      items.push(["admin-sec-affiliates", `${notAffiliate} thẻ sản phẩm còn link tìm kiếm thường, bấm vào chưa có hoa hồng. Thay bằng link s.shopee.vn / TikTok Shop của bạn.`]);
    if (!(cfg.advisor || {}).link_template)
      items.push(["admin-f-advisor-link_template", "Tư vấn chọn vợt chưa có mẫu link affiliate: link mua trong Tư vấn và trang /vot-cau-long chưa có hoa hồng."]);
    if (!(cfg.site || {}).google_verification)
      items.push(["admin-f-site-google_verification", "Chưa xác minh trang với Google Search Console (để Google tìm thấy trang và đọc sitemap)."]);
    if (!(cfg.social || {}).tiktok_url)
      items.push(["admin-f-social-tiktok_url", "Chưa có link kênh TikTok của bạn (hiện ở chân trang và Góc tập luyện)."]);
    if (!(cfg.bank_offer || {}).url) items.push(["admin-f-bank_offer-url", "Chưa có link giới thiệu mở tài khoản ngân hàng."]);
    const nav = [
      ["affiliates", "Sản phẩm"],
      ["sponsor", "Tài trợ"],
      ["advertise", "Quảng cáo"],
      ["pro", "PRO"],
      ["partners", "Đối tác"],
      ["social", "Mạng xã hội"],
      ["bank", "Ngân hàng"],
      ["advisor", "Tư vấn"],
      ["training", "Video bài tập"],
      ["site", "Google"],
      ["features", "Chờ kiểm tra"],
      ["tip", "Cà phê"],
    ]
      .filter(([key]) => key !== "pro" || cfg.pro)
      .map(([key, label]) => `<button type="button" class="admin-nav-chip" data-admin-jump="admin-sec-${key}">${label}</button>`)
      .join("");
    return `
      <div class="admin-todo">
        ${
          items.length
            ? `<h4>📝 Việc nên làm (${items.length})</h4>
              <ul>${items
                .map(([target, text]) => `<li><button type="button" class="admin-todo-item" data-admin-jump="${target}">${escapeHtml(text)} <b>Điền ›</b></button></li>`)
                .join("")}</ul>`
            : `<p class="admin-todo-done">✅ Đã điền đủ các mục kiếm tiền chính.</p>`
        }
        <div class="admin-nav" aria-label="Đi tới mục">${nav}</div>
      </div>`;
  }

  function adminErrorDetail(data, fallback) {
    if (data && Array.isArray(data.detail)) {
      const msgs = data.detail.map((d) => {
        const where = Array.isArray(d.loc) ? d.loc.filter((p) => p !== "body").join(".") : "";
        return where ? `${where}: ${d.msg}` : d.msg;
      });
      if (msgs.length) return msgs.join("; ");
    }
    return errorDetail(data, fallback);
  }

  async function adminFetch(url, options = {}) {
    const res = await fetch(url, {
      ...options,
      credentials: "same-origin",
      headers: { "X-SmashPay-Admin": "1", "Content-Type": "application/json", ...(options.headers || {}) },
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && url !== "/api/admin/session") {
      // The session ended (30 minutes without use, "Khóa" on another tab, a new key):
      // back to the lock screen, keeping whatever is being edited underneath.
      showAdminLock("Phiên đã hết sau 30 phút không dùng. Mở khóa lại để làm tiếp — phần đang sửa vẫn giữ nguyên.");
    }
    if (!res.ok) {
      const err = new Error(adminErrorDetail(data, "Không thực hiện được yêu cầu quản trị."));
      err.status = res.status;
      throw err;
    }
    return data;
  }

  function showAdminError(message) {
    const errEl = document.getElementById("admin-stats-error");
    if (!errEl) return;
    if (message) {
      errEl.textContent = message;
      errEl.classList.remove("hidden");
    } else {
      errEl.textContent = "";
      errEl.classList.add("hidden");
    }
  }

  function setAdminTab(tab) {
    adminState.tab = ADMIN_TABS.includes(tab) ? tab : "stats";
    document.querySelectorAll("#admin-tabs [data-admin-tab]").forEach((btn) => {
      const active = btn.dataset.adminTab === adminState.tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    const loggedIn = Boolean(adminState.stats);
    document.getElementById("admin-stats-content")?.classList.toggle("hidden", !loggedIn || adminState.tab !== "stats");
    document.getElementById("admin-config-panel")?.classList.toggle("hidden", !loggedIn || adminState.tab !== "config");
    document.getElementById("admin-ads-panel")?.classList.toggle("hidden", !loggedIn || adminState.tab !== "ads");
    document.getElementById("admin-pro-panel")?.classList.toggle("hidden", !loggedIn || adminState.tab !== "pro");
    if (loggedIn && adminState.tab === "ads") loadAdRequests();
    if (loggedIn && adminState.tab === "pro") loadProOverview();
  }

  // ---------- Admin: ad-slot requests from courts / shops ----------

  function renderAdBadge() {
    const badge = document.getElementById("admin-ads-badge");
    const n = adminState.adRequests?.counts?.new ?? adminState.stats?.monetization?.ad_requests_new ?? 0;
    if (!badge) return;
    badge.textContent = String(n);
    badge.classList.toggle("hidden", !n);
  }

  async function loadAdRequests() {
    const panel = document.getElementById("admin-ads-panel");
    if (!panel) return;
    if (!adminState.adRequests) panel.innerHTML = `<p class="muted small">Đang tải…</p>`;
    try {
      adminState.adRequests = await adminFetch("/api/admin/ad-requests");
      renderAdRequests();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  function renderAdRequests() {
    const panel = document.getElementById("admin-ads-panel");
    const data = adminState.adRequests;
    if (!panel || !data) return;
    renderAdBadge();
    const items = Array.isArray(data.items) ? data.items : [];
    const c = data.counts || {};
    const cards = items
      .map((r) => {
        const contact = String(r.contact || "");
        const digits = contact.replace(/[^\d+]/g, "");
        const zalo = /^(\+?84|0)\d{8,10}$/.test(digits) ? `https://zalo.me/${digits.replace(/^\+?84/, "0")}` : "";
        const buttons = Object.keys(AD_STATUS_LABELS)
          .filter((s) => s !== r.status)
          .map((s) => `<button type="button" class="btn btn-ghost btn-xs" data-ad-status="${s}" data-ad-id="${r.id}">${AD_STATUS_LABELS[s]}</button>`)
          .join("");
        return `
          <div class="admin-ads-card is-${escapeHtml(r.status)}">
            <div class="admin-ads-head">
              <strong>#${r.id} · ${escapeHtml(r.shop_name)}</strong>
              <span>${AD_STATUS_LABELS[r.status] || escapeHtml(r.status)}</span>
            </div>
            <p class="admin-ads-meta">
              📞 <strong>${escapeHtml(contact)}</strong>
              ${zalo ? ` · <a href="${zalo}" target="_blank" rel="noopener noreferrer">Mở Zalo</a>` : ""}
              ${digits.length >= 9 ? ` · <a href="tel:${escapeHtml(digits)}">Gọi</a>` : ""}
            </p>
            <p class="admin-ads-meta">📦 ${r.package_label ? `${escapeHtml(r.package_label)} · ${vnd(r.price || 0)}` : "Chưa chọn gói"} · 🕒 ${escapeHtml(r.created_at || "")}</p>
            ${r.message ? `<p class="admin-ads-meta">💬 ${escapeHtml(r.message)}</p>` : ""}
            <p class="admin-ads-meta muted">Nội dung CK nếu khách chuyển trước: <strong>${escapeHtml(
              (adminState.config?.advertise?.note_prefix || "QC SmashPay") + " " + r.id
            )}</strong></p>
            <div class="admin-ads-actions">${buttons}</div>
          </div>`;
      })
      .join("");
    panel.innerHTML = `
      <p class="muted small" style="margin:0 0 10px;">
        ${c.new || 0} mới · ${c.contacted || 0} đã liên hệ · ${c.done || 0} đã chốt.
        Khi khách đã chuyển khoản: sang tab <strong>⚙️ Cấu hình</strong> → Banner Tài trợ → điền nội dung, bấm <strong>+ số ngày</strong> của gói rồi Lưu.
      </p>
      <div class="admin-ads-list">${cards || `<p class="muted small">Chưa có sân/shop nào gửi yêu cầu. Vị trí "Còn trống" đang hiện trong app để mời họ.</p>`}</div>`;
  }

  async function onAdRequestsClick(e) {
    const btn = e.target.closest("[data-ad-status]");
    if (!btn) return;
    btn.disabled = true;
    showAdminError("");
    try {
      await adminFetch(`/api/admin/ad-requests/${btn.dataset.adId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: btn.dataset.adStatus }),
      });
      await loadAdRequests();
    } catch (err) {
      btn.disabled = false;
      showAdminError(err.message);
    }
  }

  // ---------- Admin: PRO plan per group (upgrade requests + activation) ----------

  function viDate(iso) {
    const [y, m, d] = String(iso || "").split("-");
    return y && m && d ? `${d}/${m}/${y}` : String(iso || "");
  }

  function renderProBadge() {
    const badge = document.getElementById("admin-pro-badge");
    const n = adminState.pro?.counts?.new ?? adminState.stats?.monetization?.pro_requests_new ?? 0;
    if (!badge) return;
    badge.textContent = String(n);
    badge.classList.toggle("hidden", !n);
  }

  async function loadProOverview() {
    const panel = document.getElementById("admin-pro-panel");
    if (!panel) return;
    if (!adminState.pro) panel.innerHTML = `<p class="muted small">Đang tải…</p>`;
    try {
      adminState.pro = await adminFetch("/api/admin/pro");
      renderProOverview();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  function contactLinks(contact) {
    const digits = String(contact || "").replace(/[^\d+]/g, "");
    const zalo = /^(\+?84|0)\d{8,10}$/.test(digits) ? `https://zalo.me/${digits.replace(/^\+?84/, "0")}` : "";
    return `${zalo ? ` · <a href="${zalo}" target="_blank" rel="noopener noreferrer">Mở Zalo</a>` : ""}${
      digits.length >= 9 ? ` · <a href="tel:${escapeHtml(digits)}">Gọi</a>` : ""
    }`;
  }

  function proUntilText(g, today) {
    if (!g.pro_until) return "Miễn phí";
    const left = daysBetweenIso(today, g.pro_until) + 1;
    if (left <= 0) return `⛔ Hết hạn ${viDate(g.pro_until)}`;
    return `⭐ PRO tới hết ${viDate(g.pro_until)} (còn ${left} ngày)`;
  }

  function renderProOverview() {
    const panel = document.getElementById("admin-pro-panel");
    const data = adminState.pro;
    if (!panel || !data) return;
    renderProBadge();
    const today = data.today || adminState.today;
    const c = data.counts || {};
    const requests = Array.isArray(data.requests) ? data.requests : [];
    const groups = Array.isArray(data.groups) ? data.groups : [];

    const requestCards = requests
      .map((r) => {
        const open = r.status === "new" || r.status === "contacted";
        const statusButtons = Object.keys(AD_STATUS_LABELS)
          .filter((st) => st !== r.status)
          .map((st) => `<button type="button" class="btn btn-ghost btn-xs" data-pro-status="${st}" data-pro-request="${r.id}">${AD_STATUS_LABELS[st]}</button>`)
          .join("");
        const groupNow = r.group_is_pro
          ? `⭐ đang PRO tới hết ${escapeHtml(viDate(r.group_pro_until))}`
          : "đang dùng miễn phí";
        const rotated =
          !r.tour && r.current_invite_code && r.transfer_note && !r.transfer_note.endsWith(r.current_invite_code)
            ? ` · mã mời hiện tại: <strong>${escapeHtml(r.current_invite_code)}</strong>`
            : "";
        return `
          <div class="admin-ads-card is-${escapeHtml(r.status)}">
            <div class="admin-ads-head">
              <strong>#${r.id} · ${escapeHtml(r.group_name || "(nhóm)")}</strong>
              <span>${AD_STATUS_LABELS[r.status] || escapeHtml(r.status)}</span>
            </div>
            <p class="admin-ads-meta">📦 ${escapeHtml(r.plan_label || "")} · <strong>${vnd(r.price || 0)}</strong> · 🕒 ${escapeHtml(r.created_at || "")}</p>
            <p class="admin-ads-meta">💬 Nội dung CK: <strong>${escapeHtml(r.transfer_note || "")}</strong>${rotated}</p>
            ${r.contact ? `<p class="admin-ads-meta">📞 <strong>${escapeHtml(r.contact)}</strong>${contactLinks(r.contact)}</p>` : ""}
            <p class="admin-ads-meta muted">Nhóm ${groupNow}</p>
            ${
              r.tour
                ? `<p class="admin-ads-meta">🏆 ${
                    r.tour.missing
                      ? "Giải đã bị xóa"
                      : `<strong>${escapeHtml(r.tour.title || "")}</strong> · ${Number(r.tour.entries) || 0} đăng ký · ${r.tour.unlocked ? "✅ đã mở khóa" : "chưa mở khóa"}`
                  }</p>`
                : ""
            }
            <div class="admin-ads-actions">
              ${
                open && r.tour && !r.tour.missing && !r.tour.unlocked
                  ? `<button type="button" class="btn btn-primary btn-xs" data-tour-unlock="${r.tour.id}" data-request-id="${r.id}" data-tour-title="${escapeHtml(r.tour.title || "")}" data-price="${Number(r.price) || 0}" data-note="${escapeHtml(r.transfer_note || "")}">✅ Đã nhận tiền · mở khóa giải</button>`
                  : ""
              }
              ${
                open && r.group_id && !r.tour
                  ? `<button type="button" class="btn btn-primary btn-xs" data-pro-activate="${Number(r.days) || 30}" data-group-id="${r.group_id}" data-request-id="${r.id}" data-group-name="${escapeHtml(r.group_name || "")}" data-price="${Number(r.price) || 0}" data-note="${escapeHtml(r.transfer_note || "")}">✅ Đã nhận tiền · bật +${Number(r.days) || 30} ngày</button>`
                  : ""
              }
              ${statusButtons}
            </div>
          </div>`;
      })
      .join("");

    const groupCards = groups
      .map(
        (g) => `
          <div class="admin-ads-card ${g.is_pro ? "is-pro-on" : "is-done"}">
            <div class="admin-ads-head">
              <strong>#${g.id} · ${escapeHtml(g.name)}</strong>
              <span>${g.is_trial ? "🎁 Dùng thử · " : ""}${escapeHtml(proUntilText(g, today))}</span>
            </div>
            <p class="admin-ads-meta">Mã mời: <strong>${escapeHtml(g.invite_code)}</strong></p>
            <div class="admin-ads-actions">
              <button type="button" class="btn btn-secondary btn-xs" data-pro-activate="30" data-group-id="${g.id}" data-group-name="${escapeHtml(g.name)}">+30 ngày</button>
              <button type="button" class="btn btn-secondary btn-xs" data-pro-activate="365" data-group-id="${g.id}" data-group-name="${escapeHtml(g.name)}">+365 ngày</button>
              ${g.is_pro ? `<button type="button" class="btn btn-ghost-danger btn-xs" data-pro-activate="0" data-group-id="${g.id}" data-group-name="${escapeHtml(g.name)}">Tắt PRO</button>` : ""}
            </div>
          </div>`
      )
      .join("");

    panel.innerHTML = `
      <p class="muted small" style="margin:0 0 10px;">
        ${c.new || 0} yêu cầu mới · ${c.contacted || 0} đã liên hệ · ${c.done || 0} đã kích hoạt.
        Khi tài khoản nhận được tiền với nội dung <strong>PRO &lt;mã mời&gt;</strong>, bấm <strong>✅ Đã nhận tiền</strong> trên yêu cầu khớp số tiền.
        Còn hạn thì cộng nối tiếp; hạn tính theo giờ Việt Nam (hết ngày cuối mới tắt).
      </p>
      <form id="form-admin-pro-manual" class="admin-pro-manual" novalidate>
        <div class="form-group">
          <label for="input-admin-pro-code">Bật PRO theo mã mời nhóm (khách trả qua Zalo, tặng...)</label>
          <input type="text" id="input-admin-pro-code" maxlength="20" placeholder="VD: ABC234" autocomplete="off" autocapitalize="characters" spellcheck="false" />
        </div>
        <button type="button" class="btn btn-secondary btn-xs" data-pro-manual="30">+30 ngày</button>
        <button type="button" class="btn btn-secondary btn-xs" data-pro-manual="365">+365 ngày</button>
      </form>
      <h4 style="margin:12px 0 6px;">Yêu cầu nâng cấp</h4>
      <div class="admin-ads-list">${requestCards || `<p class="muted small">Chưa có chủ nhóm nào gửi yêu cầu PRO.</p>`}</div>
      <h4 style="margin:14px 0 6px;">Nhóm PRO (${groups.filter((g) => g.is_pro).length} đang chạy)</h4>
      <div class="admin-pro-groups">${groupCards || `<p class="muted small">Chưa có nhóm nào dùng PRO.</p>`}</div>
      <div id="admin-redemptions"></div>`;
    loadRedemptions();
  }

  // ---------- Tích cầu: tubes to deliver (Đợt 4.5) ----------
  // Name / phone / address stay on the server only until "Đã giao" or "Hủy", then they are wiped.

  async function loadRedemptions() {
    const box = document.getElementById("admin-redemptions");
    if (!box) return;
    let rows = [];
    try {
      rows = await adminFetch("/api/admin/redemptions");
    } catch (err) {
      box.innerHTML = `<p class="muted small">${escapeHtml(err.message)}</p>`;
      return;
    }
    const on = Boolean(adminState.config?.features?.shuttle_redeem_orders);
    const label = { pending: "⏳ Chờ giao", delivered: "✅ Đã giao", cancelled: "Đã hủy" };
    box.innerHTML = `
      <h4 style="margin:14px 0 6px;">Đổi ống cầu từ điểm tích (${rows.filter((r) => r.status === "pending").length} chờ giao)</h4>
      <p class="muted small" style="margin:0 0 8px;">${
        on
          ? "Đang mở đổi quà. Giao xong bấm <strong>Đã giao</strong>: app xóa tên, SĐT, địa chỉ và thêm 1 ống vào Kho cầu của nhóm."
          : "Công tắc “Đổi điểm lấy ống cầu thật” đang tắt — nhóm chỉ tích điểm, chưa gửi được yêu cầu."
      }</p>
      <div class="admin-ads-list">${
        rows
          .map(
            (r) => `
          <div class="admin-ad-card">
            <div><strong>${escapeHtml(r.group_name || `Nhóm #${r.group_id}`)}</strong> · ống ${Number(r.tube)} quả (${Number(r.cost)} điểm) · ${label[r.status] || escapeHtml(r.status)}</div>
            <div class="muted small">${escapeHtml(r.created_at || "")}${r.closed_at ? ` → ${escapeHtml(r.closed_at)}` : ""}</div>
            ${
              r.status === "pending"
                ? `<div class="small">${escapeHtml(r.recipient)} · ${escapeHtml(r.phone)}${contactLinks(r.phone)}<br>${escapeHtml(r.address)}${
                    r.note ? `<br><em>${escapeHtml(r.note)}</em>` : ""
                  }</div>
                  <div class="admin-ad-actions">
                    <button type="button" class="btn btn-primary btn-xs" data-redeem-close="deliver" data-redeem-id="${Number(r.id)}">✅ Đã giao</button>
                    <button type="button" class="btn btn-ghost-danger btn-xs" data-redeem-close="cancel" data-redeem-id="${Number(r.id)}">Hủy · trả điểm</button>
                  </div>`
                : ""
            }
          </div>`
          )
          .join("") || `<p class="muted small">Chưa có yêu cầu đổi ống cầu.</p>`
      }</div>`;
  }

  async function closeRedemption(btn) {
    const deliver = btn.dataset.redeemClose === "deliver";
    if (!confirm(deliver ? "Đã giao ống cầu này? Tên, SĐT, địa chỉ sẽ bị xóa." : "Hủy yêu cầu này? Nhóm được trả lại điểm.")) return;
    btn.disabled = true;
    try {
      await adminFetch(`/api/admin/redemptions/${btn.dataset.redeemId}/${btn.dataset.redeemClose}`, { method: "POST" });
      showToast(deliver ? "Đã ghi giao ống cầu ✓" : "Đã hủy, trả điểm cho nhóm");
      await loadRedemptions();
    } catch (err) {
      btn.disabled = false;
      showAdminError(err.message);
    }
  }

  async function activateGroupPro(body, label) {
    showAdminError("");
    const res = await adminFetch("/api/admin/pro/activate", { method: "POST", body: JSON.stringify(body) });
    const g = res.group || {};
    const reward = res.referral_reward;
    showToast(
      body.days > 0
        ? `Đã bật PRO cho "${g.name || label}" tới hết ${viDate(g.pro_until)} ✓${
            reward ? ` · Tặng ${reward.days} ngày PRO cho nhóm giới thiệu #${reward.group_id}` : ""
          }`
        : `Đã tắt PRO cho "${g.name || label}"`
    );
    await loadProOverview();
    adminFetch("/api/admin/stats")
      .then((data) => {
        adminState.stats = data;
        renderAdminStats(data);
      })
      .catch(() => {});
  }

  async function onProPanelClick(e) {
    const redeemBtn = e.target.closest("[data-redeem-close]");
    if (redeemBtn) return closeRedemption(redeemBtn);
    const tourBtn = e.target.closest("[data-tour-unlock]");
    if (tourBtn) {
      const price = Number(tourBtn.dataset.price) || 0;
      if (!confirm(`Mở khóa giải "${tourBtn.dataset.tourTitle || ""}"?\n\nChỉ bấm khi đã nhận đủ ${vnd(price)} với nội dung "${tourBtn.dataset.note || ""}".`)) return;
      tourBtn.disabled = true;
      adminFetch(`/api/admin/open-tours/${tourBtn.dataset.tourUnlock}/unlock`, {
        method: "POST",
        body: JSON.stringify({ unlocked: true, request_id: Number(tourBtn.dataset.requestId) }),
      })
        .then((res) => {
          showToast(`Đã mở khóa giải "${res.title || ""}" ✓`);
          return loadProOverview();
        })
        .catch((err) => {
          tourBtn.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    const statusBtn = e.target.closest("[data-pro-status]");
    const activateBtn = e.target.closest("[data-pro-activate]");
    const manualBtn = e.target.closest("[data-pro-manual]");
    const btn = statusBtn || activateBtn || manualBtn;
    if (!btn) return;
    let action;
    if (statusBtn) {
      action = () =>
        adminFetch(`/api/admin/pro-requests/${statusBtn.dataset.proRequest}`, {
          method: "PATCH",
          body: JSON.stringify({ status: statusBtn.dataset.proStatus }),
        }).then(loadProOverview);
    } else if (activateBtn) {
      const days = Number(activateBtn.dataset.proActivate) || 0;
      const name = activateBtn.dataset.groupName || "nhóm";
      const price = Number(activateBtn.dataset.price) || 0;
      const question =
        days === 0
          ? `Tắt PRO cho nhóm "${name}" ngay bây giờ? Số ngày còn lại sẽ mất.`
          : price
            ? `Bật PRO +${days} ngày cho nhóm "${name}"?\n\nChỉ bấm khi đã nhận đủ ${vnd(price)} với nội dung "${activateBtn.dataset.note || ""}".`
            : `Bật PRO +${days} ngày cho nhóm "${name}"?`;
      if (!confirm(question)) return;
      const body = { group_id: Number(activateBtn.dataset.groupId), days };
      if (activateBtn.dataset.requestId) body.request_id = Number(activateBtn.dataset.requestId);
      action = () => activateGroupPro(body, name);
    } else {
      const input = document.getElementById("input-admin-pro-code");
      const code = String(input?.value || "").trim().toUpperCase();
      if (code.length < 4) {
        showAdminError("Nhập mã mời của nhóm (6 ký tự, xem trong tab Thành viên của nhóm đó).");
        return;
      }
      const days = Number(manualBtn.dataset.proManual) || 30;
      if (!confirm(`Bật PRO +${days} ngày cho nhóm có mã mời ${code}?`)) return;
      action = () => activateGroupPro({ invite_code: code, days }, code).then(() => {
        const fresh = document.getElementById("input-admin-pro-code");
        if (fresh) fresh.value = "";
      });
    }
    btn.disabled = true;
    showAdminError("");
    try {
      await action();
    } catch (err) {
      btn.disabled = false;
      showAdminError(err.message);
    }
  }

  async function fetchAndRenderAdminStats() {
    const contentEl = document.getElementById("admin-stats-content");
    if (!contentEl) return;

    showAdminError("");
    try {
      const [data, cfg] = await Promise.all([
        adminFetch("/api/admin/stats"),
        adminFetch("/api/admin/monetization"),
      ]);
      document.getElementById("admin-tabs")?.classList.remove("hidden");
      adminState.stats = data;
      renderAdminStats(data);
      renderAdBadge();
      renderProBadge();
      if (!adminState.dirty) applyAdminConfigView(cfg);
      else renderAdminConfigForm();
      setAdminTab(adminState.tab);
    } catch (err) {
      if (err.status === 401) return; // the lock screen is up; data stays as it was
      adminState.stats = null;
      setAdminTab(adminState.tab);
      showAdminError(err.message);
    }
  }

  function renderAdminStats(data) {
    const contentEl = document.getElementById("admin-stats-content");
    if (!contentEl) return;
    {
      const u = data.usage || {};
      const byType = data.monetization?.by_type || {};
      const targets = data.monetization?.top_targets || [];
      const cfg = data.config_status || {};
      const labels = {
        tip_open: "Mở QR Mời cà phê",
        tip_amount: "Chọn mức ủng hộ",
        tip_copy_stk: "Copy STK ủng hộ",
        tip_nudge_show: "Hiện lời nhắc cà phê (sau khi trả đủ)",
        tip_nudge_open: "Bấm lời nhắc cà phê",
        sponsor_click: "Bấm banner Tài trợ",
        affiliate_click: "Bấm link Đồ cầu lông",
        ads_open: "Mở bảng giá Quảng cáo",
        ads_package: "Chọn gói Quảng cáo",
        ads_request: "Gửi yêu cầu đặt Quảng cáo",
        ads_contact: "Bấm nhắn Zalo đặt QC",
        social_click: "Bấm kênh TikTok/Facebook/YouTube",
        scoreboard_start: "Bắt đầu trận Bảng điểm",
        bank_offer_click: "Bấm link mở tài khoản ngân hàng",
        referral_share: "Chia sẻ link giới thiệu nhóm",
        share_image: "Ảnh tổng kết buổi chơi (tạo / chia sẻ / tải)",
        match_save: "Lưu kết quả trận vào Xếp hạng nhóm",
        match_undo: "Hoàn tác trận vừa lưu nhầm",
        pro_trial: "Bật dùng thử PRO",
        pro_referral_reward: "Tặng ngày PRO cho nhóm giới thiệu",
        pairing_open: "Mở Chia cặp cân sức",
        player_profile_open: "Xem hồ sơ người chơi",
        training_open: "Mở bài tập (Góc tập luyện)",
        autopay: "Tiền về tự đánh dấu (SePay) — kết nối / khớp / thiếu tiền",
        autopay_open: "Mở hướng dẫn Tự đánh dấu khi tiền về",
        autopay_copy: "Copy link webhook / khóa SePay",
        training_video: "Bấm video bài tập (TikTok / YouTube)",
        signup_create: "Tạo lịch đăng ký buổi tới",
        signup_share: "Chia sẻ link đăng ký buổi",
        signup_view: "Người chơi mở link đăng ký",
        fund_open: "Mở Quỹ nhóm",
        fund_entry: "Ghi nộp/rút quỹ",
        fund_session: "Trừ quỹ cho 1 buổi",
        fund_remind: "Nhắc nộp quỹ qua Zalo",
        fund_link: "Link sổ quỹ (tạo / chọn tên / báo đã chuyển / xác nhận)",
        fund_link_view: "Mở link sổ quỹ",
        fund_link_copy: "Copy trong link sổ quỹ",
        shuttle_batch: "Ghi lần mua cầu vào kho",
        shuttle_use: "Lấy cầu trong kho cho 1 buổi",
        tournament_open: "Mở Giải mini",
        tournament_create: "Tạo giải mini",
        tournament_share: "Chia sẻ kết quả giải mini",
        open_tour_create: "Tạo giải đấu mở (có lệ phí / miễn phí)",
        open_tour_open: "Bấm “Tổ chức giải mở” ở thẻ Đăng ký",
        open_tour_view: "Người chơi mở link giải đấu mở",
        open_tour_share: "Chia sẻ giải mở (mời / nhắc lệ phí / kết quả)",
        open_tour_entry: "Đăng ký giải mở (qua link / BTC thêm / rút tên)",
        open_tour_draw: "Bốc thăm nhánh đấu giải mở",
        open_tour_fee: "Lệ phí giải mở tự ghi khi tiền về (SePay)",
        open_tour_unlock: "Mở khóa giải lớn (yêu cầu / đã mở)",
        recap_open: "Mở Nhìn lại tháng / năm",
        signup_notify: "Báo có chỗ cho người chờ (copy Zalo)",
        signup_deposit: "Cọc giữ chỗ (đánh dấu đã cọc / nhắc cọc / bấm khóa PRO)",
        signup_calendar: "Thêm lịch đánh vào lịch điện thoại",
        signup_cancel: "Nhường chỗ (sớm / muộn / rời hàng chờ / báo nhóm)",
        recap_share: "Chia sẻ tổng kết tháng / năm (ảnh / copy)",
        pairing_plan: "Chia cặp cân sức (lượt được xếp)",
        pro_open: "Mở bảng giá PRO",
        pro_plan: "Chọn gói PRO",
        pro_request: "Chủ nhóm gửi yêu cầu PRO",
        pro_export: "Tải báo cáo tháng (PRO)",
        advisor_open: "Mở Tư vấn cầu lông",
        advisor_click: "Bấm link mua / copy / chia sẻ trong Tư vấn",
      };
      const refs = data.referrals || {};
      const refRows = (refs.top_referrers || [])
        .map(
          (r) => `
            <div class="admin-event-row">
              <span>Nhóm #${Number(r.group_id)}</span>
              <strong>${r.total} nhóm mới · ${r.active} đã tạo buổi</strong>
            </div>`
        )
        .join("");
      const platformNames = { shopee: "Shopee", tiktok: "TikTok Shop", lazada: "Lazada", tiki: "Tiki", other: "Khác" };
      const platformText = Object.entries(cfg.affiliate_platforms || {})
        .map(([k, n]) => `${platformNames[k] || k}: ${n}`)
        .join(", ");
      const sponsorText = cfg.sponsor_active
        ? `🏷️ Tài trợ Bật${cfg.sponsor_until ? ` (đến ${escapeHtml(cfg.sponsor_until)})` : ""}`
        : cfg.sponsor_until
          ? `🏷️ Tài trợ hết hạn ${escapeHtml(cfg.sponsor_until)}`
          : "🏷️ Tài trợ Tắt";
      const adNew = data.monetization?.ad_requests_new || 0;
      const proNew = data.monetization?.pro_requests_new || 0;

      const eventRows = Object.keys(byType).length
        ? Object.entries(byType)
            .map(
              ([k, v]) => `
                <div class="admin-event-row">
                  <span>${escapeHtml(labels[k] || k)}</span>
                  <strong>${v.total} tổng · ${v.last_7d} (7 ngày)</strong>
                </div>
              `
            )
            .join("")
        : `<p class="muted small">Chưa có sự kiện nào được ghi nhận.</p>`;

      const targetRows = targets.length
        ? targets
            .map(
              (t) => `
                <div class="admin-event-row">
                  <span>${escapeHtml(labels[t.event_type] || t.event_type)} (${escapeHtml(t.target_id)})</span>
                  <strong>${t.total} tổng · ${t.last_7d} (7 ngày)</strong>
                </div>
              `
            )
            .join("")
        : `<p class="muted small">Chưa có dữ liệu chi tiết theo mục.</p>`;

      contentEl.innerHTML = `
        <p class="muted small" style="margin:0 0 10px;">
          Trạng thái cấu hình:
          <strong>${cfg.tip_active ? "☕ Tip Bật" : "☕ Tip Chưa điền"}</strong> ·
          <strong>${sponsorText}</strong> ·
          <strong>📣 Bán QC ${cfg.advertise_active ? "Bật" : "Tắt"}</strong> ·
          <strong>${iconImg("bank")} Mở TK ${cfg.bank_offer_active ? "Bật" : "Chưa có link"}</strong> ·
          <strong>⭐ Bán PRO ${cfg.pro_active ? "Bật" : "Tắt"}</strong> ·
          <strong>🛒 ${cfg.affiliates_count || 0} link Affiliate${platformText ? ` (${escapeHtml(platformText)})` : ""}</strong> ·
          <span>${cfg.source === "saved" ? "Nguồn: đã lưu từ trang quản trị" : "Nguồn: file mặc định"}</span>
        </p>
        ${
          adNew
            ? `<p class="admin-link-hint is-warn">📣 Có <strong>${adNew}</strong> sân/shop mới gửi yêu cầu đặt quảng cáo — xem tab <strong>Khách đặt QC</strong>.</p>`
            : ""
        }
        ${
          proNew
            ? `<p class="admin-link-hint is-warn">⭐ Có <strong>${proNew}</strong> chủ nhóm mới gửi yêu cầu nâng cấp PRO — xem tab <strong>Nhóm PRO</strong>.</p>`
            : ""
        }
        <div class="admin-stats-grid">
          <div class="admin-stat-box"><span>Tổng số nhóm</span><strong>${u.groups_total || 0}</strong></div>
          <div class="admin-stat-box"><span>Nhóm hoạt động (7 ngày)</span><strong>${u.groups_active_7d || 0}</strong></div>
          <div class="admin-stat-box"><span>Nhóm hoạt động (30 ngày)</span><strong>${u.groups_active_30d || 0}</strong></div>
          <div class="admin-stat-box"><span>Thiết bị đang vào</span><strong>${u.devices_active || 0}</strong></div>
          <div class="admin-stat-box"><span>Tổng thành viên</span><strong>${u.members_active || 0}</strong></div>
          <div class="admin-stat-box"><span>Tổng buổi chơi (7 ngày)</span><strong>${u.sessions_total || 0} (${u.sessions_7d || 0})</strong></div>
          <div class="admin-stat-box"><span>Giao dịch đã trả</span><strong>${u.paid_settlements_count || 0}</strong></div>
          <div class="admin-stat-box"><span>Tiền đã tất toán qua app</span><strong>${vnd(u.paid_settlements_amount || 0)}</strong></div>
          <div class="admin-stat-box"><span>Nhóm PRO đang chạy</span><strong>${data.monetization?.pro_groups_active || 0}</strong></div>
        </div>
        <h4 style="margin:12px 0 6px;">🎁 Giới thiệu nhóm mới (link ?ref=)</h4>
        <div class="admin-stats-grid">
          <div class="admin-stat-box"><span>Nhóm mới nhờ giới thiệu</span><strong>${refs.groups_referred || 0}</strong></div>
          <div class="admin-stat-box"><span>Trong 30 ngày</span><strong>${refs.groups_referred_30d || 0}</strong></div>
          <div class="admin-stat-box"><span>Nhóm đã lấy link giới thiệu</span><strong>${refs.groups_with_ref_link || 0}</strong></div>
        </div>
        ${refRows ? `<div class="admin-events-list">${refRows}</div>` : ""}
        ${
          (refs.by_source || []).length
            ? `<p class="muted small" style="margin:8px 0 4px;">Link mở từ đâu → thành nhóm mới:</p>
              <div class="admin-events-list">${refs.by_source
                .map(
                  (r) => `<div class="admin-event-row"><span>${escapeHtml(REF_SOURCE_LABELS[r.source] || r.source || "Link cũ / nút Giới thiệu")}</span><strong>${r.opens || 0} lượt mở · ${r.groups} nhóm mới</strong></div>`
                )
                .join("")}</div>`
            : ""
        }
        <h4 style="margin:12px 0 6px;">Sự kiện kiếm tiền &amp; tương tác</h4>
        <div class="admin-events-list">${eventRows}</div>
        <h4 style="margin:12px 0 6px;">Chi tiết theo mục / mức ủng hộ</h4>
        <div class="admin-events-list">${targetRows}</div>
      `;
    }
  }

  // ---------- Admin: editable monetization config ----------

  function applyAdminConfigView(view) {
    adminState.config = JSON.parse(JSON.stringify(view.config || {}));
    adminState.loadedTip = {
      bank_id: adminState.config.tip?.bank_id || "",
      account_no: adminState.config.tip?.account_no || "",
    };
    adminState.source = view.source || "default";
    adminState.updatedAt = view.updated_at || "";
    adminState.today = view.today || new Date().toISOString().slice(0, 10);
    setAdminDirty(false);
    renderAdminConfigForm();
  }

  function setAdminDirty(dirty) {
    adminState.dirty = dirty;
    document.getElementById("admin-config-dirty")?.classList.toggle("hidden", !dirty);
  }

  function affiliateClickCounts() {
    const counts = {};
    (adminState.stats?.monetization?.top_targets || []).forEach((t) => {
      if (t.event_type === "affiliate_click") counts[t.target_id] = t;
    });
    return counts;
  }

  function adminAffiliateThumb(item) {
    const own = String(item?.image_url || "").trim();
    if (/^https?:\/\//i.test(own) || /^\/static\/img\//.test(own)) return own;
    return `/static/img/aff/${affiliateIllustration(item || {})}.svg`;
  }

  function affiliateLinkHint(rawUrl) {
    const url = String(rawUrl || "").trim();
    if (!url) return { level: "muted", text: "⚪ Chưa có link — thẻ này đang ẩn với người dùng." };
    let parsed;
    try {
      parsed = new URL(url);
    } catch (_) {
      return { level: "bad", text: "❌ Link không hợp lệ. Hãy dán đầy đủ, bắt đầu bằng https://" };
    }
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
      return { level: "bad", text: "❌ Link phải bắt đầu bằng https://" };
    }
    const host = parsed.hostname.toLowerCase();
    const query = parsed.search.toLowerCase();
    if (host === "s.shopee.vn" || host === "shope.ee") {
      return { level: "good", text: "✅ Link rút gọn Shopee Affiliate — có tính hoa hồng." };
    }
    if (host === "shopee.vn" || host.endsWith(".shopee.vn")) {
      if (query.includes("utm_medium=affiliates") || query.includes("utm_source=an_")) {
        return { level: "good", text: "✅ Link Shopee đã gắn mã tiếp thị liên kết." };
      }
      return {
        level: "warn",
        text: "⚠️ Link Shopee thường — CHƯA gắn mã Affiliate nên chưa có hoa hồng. Tạo link tại affiliate.shopee.vn rồi dán link s.shopee.vn vào đây.",
      };
    }
    if (host.endsWith("isclix.com") || host.includes("accesstrade")) {
      return { level: "good", text: "✅ Link theo dõi ACCESSTRADE." };
    }
    if (host === "c.lazada.vn") {
      return { level: "good", text: "✅ Link rút gọn Lazada Affiliate." };
    }
    if (host === "vt.tiktok.com" || host === "vm.tiktok.com") {
      return {
        level: "good",
        text: "✅ Link rút gọn TikTok — có hoa hồng nếu bạn lấy từ nút Chia sẻ của sản phẩm trong mục TikTok Shop Affiliate (Sản phẩm hoa hồng).",
      };
    }
    if (host === "tiktok.com" || host.endsWith(".tiktok.com")) {
      return {
        level: "info",
        text: "ℹ️ Link TikTok thường — vào TikTok Shop Affiliate, thêm sản phẩm vào Showcase rồi bấm Chia sẻ để lấy link vt.tiktok.com có hoa hồng.",
      };
    }
    return { level: "info", text: "ℹ️ Link ngoài — kiểm tra lại link đã gắn mã Affiliate/đối tác chưa." };
  }

  function adminInput(path, value, { label, type = "text", placeholder = "", maxlength = 120, extra = "" } = {}) {
    const id = `admin-f-${path.replace(/\./g, "-")}`;
    const field =
      type === "textarea"
        ? `<textarea id="${id}" rows="2" data-path="${path}" maxlength="${maxlength}" placeholder="${escapeHtml(placeholder)}">${escapeHtml(value)}</textarea>`
        : `<input type="${type}" id="${id}" data-path="${path}" value="${escapeHtml(value)}" maxlength="${maxlength}" placeholder="${escapeHtml(placeholder)}" ${extra} />`;
    return `<div class="form-group"><label for="${id}">${label}</label>${field}</div>`;
  }

  function adminSwitch(path, checked, label) {
    return `
      <label class="admin-switch">
        <input type="checkbox" data-path="${path}" ${checked ? "checked" : ""} />
        <span>${label}</span>
      </label>`;
  }

  function addDaysIso(iso, days) {
    const [y, m, d] = String(iso).split("-").map(Number);
    const dt = new Date(Date.UTC(y, (m || 1) - 1, d || 1));
    dt.setUTCDate(dt.getUTCDate() + days);
    return dt.toISOString().slice(0, 10);
  }

  function daysBetweenIso(fromIso, toIso) {
    const a = Date.parse(`${fromIso}T00:00:00Z`);
    const b = Date.parse(`${toIso}T00:00:00Z`);
    return Number.isFinite(a) && Number.isFinite(b) ? Math.round((b - a) / 86400000) : 0;
  }

  function sponsorUntilText(sp) {
    const until = sp.active_until || "";
    const today = adminState.today;
    if (!until) return { level: "muted", text: "Không giới hạn ngày — banner hiện tới khi bạn tắt." };
    const left = daysBetweenIso(today, until);
    if (left < 0) return { level: "bad", text: `⛔ Đã hết hạn từ ${until} — banner đang ẨN. Bấm + số ngày để gia hạn.` };
    if (left <= 3) return { level: "warn", text: `⏳ Còn ${left + 1} ngày (tới hết ${until}). Nhắc khách gia hạn nhé.` };
    return { level: "good", text: `✅ Đang chạy, còn ${left + 1} ngày (tới hết ${until}).` };
  }

  // Đợt 5.8: PRO discounts with a first and last day, and partner offers for owners.
  const MAX_ADMIN_PROMOS = 6;
  const MAX_ADMIN_PARTNERS = 6;

  function renderProPromos(pro) {
    const rows = Array.isArray(pro.promos) ? pro.promos : [];
    const today = adminState.today || "";
    const cards = rows
      .map((p, i) => {
        const base = `pro.promos.${i}`;
        const live = today && p.starts_on && p.ends_on && p.starts_on <= today && today <= p.ends_on;
        return `
          <div class="admin-pkg-card">
            <div class="admin-section-head">
              <strong>Đợt ${i + 1}${live ? ' · <span class="admin-live">đang chạy</span>' : ""}</strong>
              <button type="button" class="btn btn-ghost-danger btn-xs" data-promo-remove="${i}" aria-label="Xóa đợt">🗑</button>
            </div>
            <div class="form-row admin-row-3">
              ${adminInput(`${base}.title`, p.title, { label: "Tên đợt", maxlength: 60, placeholder: "Ưu đãi Tết" })}
              ${adminInput(`${base}.percent`, p.percent || "", { label: "Giảm (%)", type: "number", extra: 'min="5" max="90" step="1" inputmode="numeric"' })}
              <span></span>
            </div>
            <div class="form-row">
              ${adminInput(`${base}.starts_on`, p.starts_on, { label: "Từ ngày", type: "date" })}
              ${adminInput(`${base}.ends_on`, p.ends_on, { label: "Tới hết ngày", type: "date" })}
            </div>
          </div>`;
      })
      .join("");
    return `
      <h4 style="margin:14px 0 6px;">🎁 Ưu đãi PRO theo dịp</h4>
      <p class="muted small" style="margin:0 0 8px;">Trong các ngày đã chọn, giá PRO giảm theo % bạn đặt (làm tròn 1.000đ) và chủ nhóm miễn phí thấy 1 thông báo "PRO giảm X%" ở trang chủ — không bao giờ cạnh mã VietQR hay lúc trả tiền. Mỗi đợt tối đa 3 tháng.</p>
      ${cards || `<p class="muted small">Chưa có đợt ưu đãi nào.</p>`}
      <button type="button" class="btn btn-secondary btn-sm" id="btn-admin-promo-add" ${rows.length >= MAX_ADMIN_PROMOS ? "disabled" : ""}>＋ Thêm đợt ưu đãi</button>
      <div style="margin-top:12px;">${adminSwitch("pro.nudges", pro.nudges !== false, "Gợi ý PRO cho chủ nhóm đúng lúc")}</div>
      <p class="muted small" style="margin:4px 0 0;">Bật: chủ nhóm miễn phí thấy gợi ý khi nhóm đạt 25 buổi, hoặc khi 3 lịch đăng ký liền có người hủy muộn / vắng (gợi ý cọc giữ chỗ). Mỗi gợi ý tối đa 2 lần.</p>`;
  }

  function renderPartners(cfg) {
    const rows = Array.isArray(cfg.partners) ? cfg.partners : [];
    const cards = rows
      .map((p, i) => {
        const base = `partners.${i}`;
        return `
          <div class="admin-pkg-card">
            <div class="admin-section-head">
              <strong>Đối tác ${i + 1}</strong>
              <span>${adminSwitch(`${base}.enabled`, p.enabled !== false, "Hiện")}
              <button type="button" class="btn btn-ghost-danger btn-xs" data-partner-remove="${i}" aria-label="Xóa ưu đãi">🗑</button></span>
            </div>
            <div class="form-row">
              ${adminInput(`${base}.name`, p.name, { label: "Tên đối tác", maxlength: 40, placeholder: "Shop cầu lông ABC" })}
              ${adminInput(`${base}.title`, p.title, { label: "Ưu đãi", maxlength: 80, placeholder: "Giảm 10% đan cước cho nhóm SmashPay" })}
            </div>
            ${adminInput(`${base}.body`, p.body, { label: "Mô tả ngắn", maxlength: 160 })}
            <div class="form-row admin-row-3">
              ${adminInput(`${base}.url`, p.url, { label: "Link (https://)", type: "url", maxlength: 500, extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"' })}
              ${adminInput(`${base}.code`, p.code, { label: "Mã giảm giá", maxlength: 30 })}
              <span></span>
            </div>
            <div class="form-row">
              ${adminInput(`${base}.starts_on`, p.starts_on, { label: "Từ ngày (trống = ngay)", type: "date" })}
              ${adminInput(`${base}.ends_on`, p.ends_on, { label: "Tới hết ngày (trống = không hạn)", type: "date" })}
            </div>
          </div>`;
      })
      .join("");
    return `
      <section class="admin-config-section" id="admin-sec-partners">
        <div class="admin-section-head"><h4>🤝 Ưu đãi đối tác (cho chủ nhóm)</h4></div>
        <p class="muted small" style="margin:0 0 10px;">Hiện thành thông báo có nhãn <strong>"Đối tác"</strong> cho chủ nhóm miễn phí (nhóm PRO không thấy), tối đa 2 lần mỗi máy. Không bao giờ hiện cạnh mã VietQR hay trong lúc trả tiền, không có trong tin nhắn gửi nhóm. Bạn tự thỏa thuận với đối tác; SmashPay không gửi SĐT hay tên người chơi cho đối tác.</p>
        ${cards || `<p class="muted small">Chưa có ưu đãi đối tác nào.</p>`}
        <button type="button" class="btn btn-secondary btn-sm" id="btn-admin-partner-add" ${rows.length >= MAX_ADMIN_PARTNERS ? "disabled" : ""}>＋ Thêm ưu đãi đối tác</button>
      </section>`;
  }

  function renderAdPackages(ad) {
    const pkgs = Array.isArray(ad.packages) ? ad.packages : [];
    const cards = pkgs
      .map((p, i) => {
        const base = `advertise.packages.${i}`;
        return `
          <div class="admin-pkg-card">
            <div class="admin-section-head">
              <strong>Gói ${i + 1}</strong>
              <button type="button" class="btn btn-ghost-danger btn-xs" data-pkg-remove="${i}" aria-label="Xóa gói">🗑</button>
            </div>
            <div class="form-row admin-row-3">
              ${adminInput(`${base}.name`, p.name, { label: "Tên gói", maxlength: 40, placeholder: "Gói 1 tháng" })}
              ${adminInput(`${base}.price`, p.price || "", { label: "Giá (đ)", type: "number", extra: 'min="1000" step="1000" inputmode="numeric"' })}
              ${adminInput(`${base}.days`, p.days || "", { label: "Số ngày", type: "number", extra: 'min="1" max="366" inputmode="numeric"' })}
            </div>
            ${adminInput(`${base}.description`, p.description, { label: "Ghi chú ngắn", maxlength: 100, placeholder: "Phổ biến nhất" })}
          </div>`;
      })
      .join("");
    return `
      ${cards || `<p class="muted small">Chưa có gói nào — người xem chỉ thấy nút liên hệ.</p>`}
      <button type="button" class="btn btn-secondary btn-sm" id="btn-admin-pkg-add" ${pkgs.length >= MAX_ADMIN_AD_PACKAGES ? "disabled" : ""}>＋ Thêm gói</button>`;
  }

  function renderAdminConfigForm() {
    const wrap = document.getElementById("admin-config-fields");
    const statusEl = document.getElementById("admin-config-status");
    const cfg = adminState.config;
    if (!wrap || !cfg) return;

    if (statusEl) {
      statusEl.innerHTML =
        adminState.source === "saved"
          ? `🟢 Đang dùng cấu hình <strong>đã lưu trên máy chủ</strong>${adminState.updatedAt ? ` (cập nhật ${escapeHtml(adminState.updatedAt)})` : ""}. Đồng bộ code từ GitHub sẽ không ghi đè phần này.`
          : `⚪ Đang dùng cấu hình <strong>mặc định từ file monetization.json</strong>. Bấm Lưu để chuyển sang cấu hình riêng của bạn.`;
    }

    const tip = cfg.tip || {};
    const sp = cfg.sponsor || {};
    const ad = cfg.advertise || {};
    const social = cfg.social || {};
    const bankOffer = cfg.bank_offer || {};
    const advisorCfg = cfg.advisor || { enabled: true, link_template: "" };
    const trainingCfg = cfg.training || { enabled: true, videos: {} };
    const siteCfg = cfg.site || { google_verification: "" };
    const trainingVideoClicks = adminState.stats?.monetization?.by_type?.training_video?.total || 0;
    loadAdminTraining();
    const advisorOpens = adminState.stats?.monetization?.by_type?.advisor_open?.total || 0;
    const advisorClicks = adminState.stats?.monetization?.by_type?.advisor_click?.total || 0;
    const bankOfferClicks = adminState.stats?.monetization?.by_type?.bank_offer_click?.total || 0;
    const pro = cfg.pro || null;
    const untilHint = sponsorUntilText(sp);
    const affs = Array.isArray(cfg.affiliates) ? cfg.affiliates : [];
    const clicks = affiliateClickCounts();
    const notAffiliate = affs.filter((a) => a.enabled && a.url && affiliateLinkHint(a.url).level === "warn").length;

    const affCards = affs
      .map((item, i) => {
        const hint = affiliateLinkHint(item.url);
        const c = clicks[item.id];
        const p = `affiliates.${i}`;
        return `
          <div class="admin-aff-card ${item.enabled ? "" : "is-off"}" data-aff-index="${i}">
            <div class="admin-aff-head">
              ${adminSwitch(`${p}.enabled`, item.enabled, "Hiển thị")}
              <span class="admin-aff-name">#${i + 1} ${escapeHtml(item.title || "(chưa đặt tên)")}</span>
              <span class="admin-aff-tools">
                <button type="button" class="btn btn-ghost btn-xs" data-aff-move="-1" data-idx="${i}" ${i === 0 ? "disabled" : ""} aria-label="Đưa lên">↑</button>
                <button type="button" class="btn btn-ghost btn-xs" data-aff-move="1" data-idx="${i}" ${i === affs.length - 1 ? "disabled" : ""} aria-label="Đưa xuống">↓</button>
                <button type="button" class="btn btn-ghost-danger btn-xs" data-aff-remove="${i}" aria-label="Xóa sản phẩm">🗑</button>
              </span>
            </div>
            <div class="admin-aff-clicks">👆 ${c ? `${c.total} lượt bấm · ${c.last_7d} trong 7 ngày` : "Chưa có lượt bấm"}</div>
            ${adminInput(`${p}.url`, item.url, {
              label: "Link Affiliate",
              type: "url",
              placeholder: "https://s.shopee.vn/...",
              maxlength: 500,
              extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
            })}
            <p class="admin-link-hint is-${hint.level}" data-hint-index="${i}">${escapeHtml(hint.text)}</p>
            <div class="admin-aff-image">
              <img class="admin-aff-thumb" src="${escapeHtml(adminAffiliateThumb(item))}" alt="" />
              ${adminInput(`${p}.image_url`, item.image_url, {
                label: "Link hình sản phẩm (để trống = hình minh họa tự chọn theo tên)",
                type: "url",
                placeholder: "https://... ảnh .jpg / .png / .webp",
                maxlength: 500,
                extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
              })}
            </div>
            <div class="form-row">
              ${adminInput(`${p}.title`, item.title, { label: "Tên sản phẩm", maxlength: 80, placeholder: "VD: Ống cầu Hải Yến" })}
              ${adminInput(`${p}.category_tag`, item.category_tag, { label: "Nhóm", maxlength: 40, placeholder: "VD: Tiêu hao mỗi buổi" })}
            </div>
            ${adminInput(`${p}.subtitle`, item.subtitle, { label: "Mô tả ngắn", maxlength: 120 })}
            <div class="form-row admin-row-3">
              ${adminInput(`${p}.price_hint`, item.price_hint, { label: "Giá gợi ý", maxlength: 30, placeholder: "Từ ~240k/ống" })}
              ${adminInput(`${p}.badge`, item.badge, { label: "Nhãn", maxlength: 24, placeholder: "Bán chạy" })}
              ${adminInput(`${p}.cta_text`, item.cta_text, { label: "Chữ nút", maxlength: 30, placeholder: "Xem Shopee" })}
            </div>
            ${adminInput(`${p}.id`, item.id, { label: "Mã theo dõi (đổi mã sẽ tính lượt bấm lại từ đầu)", maxlength: 40 })}
          </div>`;
      })
      .join("");

    wrap.innerHTML = `
      ${adminTodoHtml(cfg, notAffiliate)}
      <section class="admin-config-section" id="admin-sec-affiliates">
        <div class="admin-section-head">
          <h4>🛒 Sản phẩm Affiliate (${affs.length}/${MAX_ADMIN_AFFILIATES})</h4>
          <button type="button" class="btn btn-secondary btn-sm" id="btn-admin-aff-add" ${affs.length >= MAX_ADMIN_AFFILIATES ? "disabled" : ""}>＋ Thêm sản phẩm</button>
        </div>
        ${
          notAffiliate
            ? `<p class="admin-link-hint is-warn">⚠️ ${notAffiliate} thẻ đang hiển thị nhưng chưa phải link Affiliate — người dùng bấm vào sẽ <strong>không</strong> tạo hoa hồng. Tắt tạm hoặc thay link.</p>`
            : ""
        }
        <p class="muted small" style="margin:0 0 10px;">Thẻ chỉ hiện khi đã bật, có tên và có link. Link sai định dạng sẽ bị từ chối khi lưu.</p>
        <div class="admin-aff-list">${affCards || `<p class="muted small">Chưa có sản phẩm nào.</p>`}</div>
      </section>

      <section class="admin-config-section" id="admin-sec-sponsor">
        <div class="admin-section-head">
          <h4>🏷️ Banner Tài trợ</h4>
          ${adminSwitch("sponsor.enabled", sp.enabled, "Bật")}
        </div>
        <div class="form-row">
          ${adminInput("sponsor.title", sp.title, { label: "Tên sân / shop", maxlength: 80, placeholder: "VD: Sân cầu lông ABC" })}
          ${adminInput("sponsor.badge", sp.badge, { label: "Nhãn", maxlength: 24 })}
        </div>
        ${adminInput("sponsor.description", sp.description, { label: "Mô tả ưu đãi", type: "textarea", maxlength: 200 })}
        ${adminInput("sponsor.url", sp.url, {
          label: "Link (Zalo, Facebook, web...)",
          type: "url",
          placeholder: "https://zalo.me/...",
          maxlength: 500,
          extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
        })}
        <div class="form-row">
          ${adminInput("sponsor.promo_code", sp.promo_code, { label: "Mã giảm giá (tùy chọn)", maxlength: 30 })}
          ${adminInput("sponsor.cta_text", sp.cta_text, { label: "Chữ nút", maxlength: 30 })}
        </div>
        <div class="admin-until-row">
          ${adminInput("sponsor.active_until", sp.active_until, { label: "Hiện tới hết ngày (để trống = không giới hạn)", type: "date" })}
          ${[7, 30, 90].map((d) => `<button type="button" class="btn btn-secondary btn-xs" data-until-add="${d}">+${d} ngày</button>`).join("")}
          <button type="button" class="btn btn-ghost btn-xs" data-until-add="0">Bỏ hạn</button>
        </div>
        <p class="admin-link-hint is-${untilHint.level}" id="admin-until-hint">${escapeHtml(untilHint.text)}</p>
      </section>

      <section class="admin-config-section" id="admin-sec-advertise">
        <div class="admin-section-head">
          <h4>📣 Bán vị trí quảng cáo (sân / shop tự đặt)</h4>
          ${adminSwitch("advertise.enabled", ad.enabled, "Bật")}
        </div>
        <p class="muted small" style="margin:0 0 10px;">Khi chưa có banner tài trợ đang chạy, app hiện ô "Vị trí còn trống" để sân/shop xem giá và gửi yêu cầu. Yêu cầu nằm ở tab <strong>Khách đặt QC</strong>; tiền chuyển vào tài khoản "Mời cà phê" bên dưới.</p>
        ${adminInput("advertise.title", ad.title, { label: "Tiêu đề", maxlength: 80 })}
        ${adminInput("advertise.description", ad.description, { label: "Mô tả cho chủ sân/shop", type: "textarea", maxlength: 300 })}
        <div class="form-row admin-row-3">
          ${adminInput("advertise.contact_url", ad.contact_url, {
            label: "Link liên hệ (tùy chọn)",
            type: "url",
            placeholder: "https://zalo.me/09xxxxxxxx",
            maxlength: 500,
            extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
          })}
          ${adminInput("advertise.contact_label", ad.contact_label, { label: "Chữ nút liên hệ", maxlength: 30 })}
          ${adminInput("advertise.note_prefix", ad.note_prefix, { label: "Nội dung CK (không dấu)", maxlength: 30 })}
        </div>
        ${renderAdPackages(ad)}
      </section>

      ${
        pro
          ? `<section class="admin-config-section" id="admin-sec-pro">
        <div class="admin-section-head">
          <h4>⭐ Gói PRO cho nhóm (trưởng nhóm / CLB)</h4>
          ${adminSwitch("pro.enabled", pro.enabled, "Bật bán")}
        </div>
        <p class="muted small" style="margin:0 0 10px;">Chủ nhóm thấy thẻ "Nâng cấp PRO" trong tab Thành viên, chọn gói và quét VietQR vào tài khoản "Mời cà phê" bên dưới (nội dung CK: tiền tố + mã mời nhóm). Kích hoạt ở tab <strong>⭐ Nhóm PRO</strong>. Đặt giá 0 để ẩn gói đó. PRO đang có: ẩn khu vực quảng cáo cho cả nhóm + xuất báo cáo tháng (CSV).</p>
        ${adminInput("pro.title", pro.title, { label: "Tiêu đề", maxlength: 80 })}
        ${adminInput("pro.description", pro.description, { label: "Mô tả cho chủ nhóm", type: "textarea", maxlength: 300 })}
        <div class="form-row admin-row-3">
          ${adminInput("pro.price_month", pro.price_month || 0, { label: "Giá gói 1 tháng (đ)", type: "number", extra: 'min="0" step="1000" inputmode="numeric"' })}
          ${adminInput("pro.price_year", pro.price_year || 0, { label: "Giá gói 1 năm (đ)", type: "number", extra: 'min="0" step="1000" inputmode="numeric"' })}
          ${adminInput("pro.note_prefix", pro.note_prefix, { label: "Tiền tố nội dung CK", maxlength: 20 })}
        </div>
        <div class="form-row">
          ${adminInput("pro.trial_days", pro.trial_days ?? 14, { label: "Dùng thử miễn phí (ngày, 0 = tắt)", type: "number", extra: 'min="0" max="60" step="1" inputmode="numeric"' })}
          ${adminInput("pro.referral_days", pro.referral_days ?? 30, { label: "Quà giới thiệu: số ngày PRO tặng (ngày, 0 = tắt)", type: "number", extra: 'min="0" max="365" step="1" inputmode="numeric"' })}
          ${adminInput("pro.referral_gift_sessions", pro.referral_gift_sessions ?? 3, { label: "Nhóm được mời chơi đủ mấy buổi thật (≥ 4 người, có chi tiền, nhập ở các ngày khác nhau) thì CẢ 2 nhóm nhận quà (0 = chỉ tặng nhóm giới thiệu khi nhóm được mời trả PRO)", type: "number", extra: 'min="0" max="20" step="1" inputmode="numeric"' })}
        </div>
        <p class="muted small" style="margin:0;">Mỗi nhóm chỉ dùng thử 1 lần (nhóm từng có PRO thì không). Ngày tặng giới thiệu chỉ cộng 1 lần khi bạn bật PRO trả phí từ 30 ngày trở lên cho nhóm được mời.</p>
        <div style="margin-top:10px;">${adminSwitch("pro.fund_pro_only", pro.fund_pro_only, "Quỹ nhóm chỉ dành cho nhóm PRO")}</div>
        <p class="muted small" style="margin:4px 0 0;">Bật: nhóm miễn phí vẫn xem được quỹ nhưng muốn ghi nộp quỹ / trừ quỹ phải nâng cấp (hoặc dùng thử). Tắt: miễn phí cho mọi nhóm. Chỉ có hiệu lực khi đang bật bán PRO.</p>
        <div style="margin-top:10px;">${adminSwitch("pro.deposit_pro_only", pro.deposit_pro_only !== false, "Cọc giữ chỗ (phiếu đăng ký) chỉ dành cho nhóm PRO")}</div>
        <p class="muted small" style="margin:4px 0 0;">Bật (mặc định): trưởng nhóm miễn phí thấy nút "🔒 Thu cọc giữ chỗ" mở popup PRO. Tiền cọc luôn chuyển thẳng vào tài khoản người nhận trong nhóm, app không giữ tiền.</p>
        <div style="margin-top:10px;">${adminSwitch("pro.autopay_pro_only", pro.autopay_pro_only === true, "Tự đánh dấu khi tiền về (SePay) chỉ dành cho nhóm PRO")}</div>
        <p class="muted small" style="margin:4px 0 0;">Tắt (mặc định): nhóm nào cũng kết nối được. Bật: nhóm miễn phí thấy thẻ nhưng phải nâng cấp mới tạo kết nối; kết nối cũ ngừng đánh dấu khi nhóm hết PRO.</p>
        <h4 style="margin:14px 0 6px;">🏆 Giải đấu mở có lệ phí</h4>
        <div class="form-row">
          ${adminInput("pro.tour_free_entries", pro.tour_free_entries ?? 24, { label: "Số đăng ký miễn phí mỗi giải (0 = không giới hạn)", type: "number", extra: 'min="0" max="512" step="1" inputmode="numeric"' })}
          ${adminInput("pro.tour_price", pro.tour_price ?? 199000, { label: "Giá mở khóa giải lớn (đ, 0 = miễn phí)", type: "number", extra: 'min="0" step="1000" inputmode="numeric"' })}
        </div>
        ${renderProPromos(pro)}
        <p class="muted small" style="margin:12px 0 0;">Ban tổ chức nhận miễn phí tới số đăng ký trên; muốn nhận thêm thì chuyển giá mở khóa vào tài khoản Tip (nội dung <strong>GIAI &lt;mã giải&gt;</strong>) và bạn bấm "Đã nhận tiền · mở khóa giải" ở tab ⭐ Nhóm PRO. Lệ phí của VĐV luôn vào thẳng tài khoản ban tổ chức.</p>
      </section>`
          : ""
      }

      ${renderPartners(cfg)}

      <section class="admin-config-section" id="admin-sec-social">
        <div class="admin-section-head">
          <h4>🎵 Kênh TikTok / Facebook / YouTube</h4>
        </div>
        <p class="muted small" style="margin:0 0 10px;">Hiện ở chân trang để người chơi theo dõi kênh của bạn. Kênh TikTok đủ người theo dõi sẽ mở được TikTok Shop Affiliate (gắn giỏ hàng vào video) và nhận booking từ nhãn hàng.</p>
        ${adminInput("social.tiktok_url", social.tiktok_url, {
          label: "Kênh TikTok",
          type: "url",
          placeholder: "https://www.tiktok.com/@ten_kenh",
          maxlength: 500,
          extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
        })}
        <div class="form-row">
          ${adminInput("social.facebook_url", social.facebook_url, {
            label: "Trang / nhóm Facebook",
            type: "url",
            placeholder: "https://facebook.com/...",
            maxlength: 500,
            extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
          })}
          ${adminInput("social.youtube_url", social.youtube_url, {
            label: "Kênh YouTube",
            type: "url",
            placeholder: "https://youtube.com/@...",
            maxlength: 500,
            extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
          })}
        </div>
      </section>

      <section class="admin-config-section" id="admin-sec-bank">
        <div class="admin-section-head">
          <h4>${iconImg("bank")} Giới thiệu mở tài khoản ngân hàng</h4>
          ${adminSwitch("bank_offer.enabled", bankOffer.enabled, "Bật")}
        </div>
        <p class="muted small" style="margin:0 0 10px;">Hiện cho người <strong>chưa có số tài khoản</strong>: lúc thêm thành viên và trong mã QR của người chưa có STK. Ngân hàng trả thưởng cho mỗi tài khoản mở qua link của bạn: lấy link "Mời bạn bè" trong app Cake / VPBank NEO / MB..., hoặc link chiến dịch mở tài khoản trên ACCESSTRADE / Ecomobi.</p>
        ${adminInput("bank_offer.url", bankOffer.url, {
          label: "Link giới thiệu mở tài khoản",
          type: "url",
          placeholder: "https://...",
          maxlength: 500,
          extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
        })}
        <p class="admin-link-hint is-${bankOffer.url ? "good" : "muted"}">${
          bankOffer.url ? "✅ Đang hiện cho người chưa có STK" : "⚪ Chưa có link — ô này đang ẩn với người dùng."
        }${bankOfferClicks ? ` · 👆 ${bankOfferClicks} lượt bấm` : ""}</p>
        <div class="form-row admin-row-3">
          ${adminInput("bank_offer.bank_name", bankOffer.bank_name, { label: "Tên ngân hàng", maxlength: 40, placeholder: "Cake by VPBank" })}
          ${adminInput("bank_offer.cta_text", bankOffer.cta_text, { label: "Chữ nút", maxlength: 30 })}
          ${adminInput("bank_offer.bonus_text", bankOffer.bonus_text, { label: "Quà cho người mở (tùy chọn)", maxlength: 60, placeholder: "VD: Nhận 20k khi mở qua link" })}
        </div>
        ${adminInput("bank_offer.ref_code", bankOffer.ref_code, { label: "Mã giới thiệu người mở cần nhập (tùy chọn)", maxlength: 30, placeholder: "VD: 0366866248", extra: 'autocomplete="off"' })}
        ${adminInput("bank_offer.title", bankOffer.title, { label: "Tiêu đề", maxlength: 80 })}
        ${adminInput("bank_offer.description", bankOffer.description, { label: "Mô tả", type: "textarea", maxlength: 200 })}
      </section>

      <section class="admin-config-section" id="admin-sec-advisor">
        <div class="admin-section-head">
          <h4>${iconImg("racket")} Tư vấn cầu lông (chọn vợt…)</h4>
          ${adminSwitch("advisor.enabled", advisorCfg.enabled !== false, "Bật")}
        </div>
        <p class="muted small" style="margin:0 0 10px;">Người chơi trả lời vài câu, app gợi ý vợt + cước kèm nút "Xem giá trên Shopee". Mở ở chân trang, ô trong "Góc cầu lông" hoặc link <code>/#tu-van</code>.${
          advisorOpens ? ` · 👀 ${advisorOpens} lượt mở · 👆 ${advisorClicks} lượt bấm` : ""
        }</p>
        ${adminInput("advisor.link_template", advisorCfg.link_template, {
          label: "Mẫu link affiliate (tùy chọn) — chứa {url}",
          type: "url",
          placeholder: "https://go.isclix.com/deep_link/<mã của bạn>?url={url}",
          maxlength: 400,
          extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
        })}
        <p class="admin-link-hint is-${advisorCfg.link_template ? "good" : "muted"}">${
          advisorCfg.link_template
            ? "✅ Mọi link mua trong Tư vấn đi qua mẫu này ({url} = link Shopee đã mã hóa)."
            : "⚪ Chưa có mẫu — link mua là trang tìm kiếm Shopee thường (chưa có hoa hồng). Lấy mẫu deep link trên ACCESSTRADE (Shopee) rồi dán vào đây."
        }</p>
      </section>

      <section class="admin-config-section" id="admin-sec-features">
        <div class="admin-section-head">
          <h4>🧪 Tính năng đã làm, đang tắt chờ bạn kiểm tra</h4>
        </div>
        <p class="muted small" style="margin:0 0 10px;">Mỗi công tắc mặc định <strong>tắt</strong>. Đọc lời nhắc bên dưới, thử trên máy thật rồi mới bật.</p>
        ${[
          ["bank_deeplink", "Nút “Mở app ngân hàng” (VietQR deeplink)", "Định dạng link lấy theo thư viện VietQR.Deeplink bên thứ ba, chưa có tài liệu chính thức của NAPAS. Chỉ vài app (BIDV, MB, OCB, TPBank…) tự điền số tiền + nội dung; app khác chỉ mở màn hình chính. Thử với app ngân hàng của bạn trước khi bật."],
          ["prize_draw", "Rút thăm quà có giá trị", "Quà có giá trị (ống cầu, voucher đối tác) có thể bị coi là khuyến mại có thưởng — cần hỏi luật về thể lệ / đăng ký trước khi bật. Quay may mắn trong buổi (ai mua nước) không cần công tắc này."],
          ["shuttle_redeem_orders", "Đổi điểm lấy ống cầu thật", "Bật là app gửi đơn đổi quà thật — cần có shop đồng ý giao, giá ống cầu và cách đối soát. Điểm tích vẫn chạy khi tắt."],
          ["open_discovery", "Tìm kèo cho người lạ (ngoài nhóm)", "Người lạ thấy lịch đánh của nhóm và xin vào. Cần quy định chặn spam / báo xấu và đồng ý của trưởng nhóm trước khi bật."],
        ]
          .map(
            ([key, label, note]) => `<div class="admin-feature-row">
              ${adminSwitch(`features.${key}`, Boolean((cfg.features || {})[key]), label)}
              <p class="muted small">${note}</p>
            </div>`
          )
          .join("")}
      </section>

      <section class="admin-config-section" id="admin-sec-training">
        <div class="admin-section-head">
          <h4>${iconImg("coach")} Video bài tập (Góc tập luyện)</h4>
          ${adminSwitch("training.enabled", trainingCfg.enabled !== false, "Bật")}
        </div>
        <p class="muted small" style="margin:0 0 10px;">Trong hồ sơ người chơi, mỗi điểm yếu có 2 bài tập. Mỗi bài ghi <strong>tên kỹ thuật</strong> (tiếng Việt + tiếng Anh) và có sẵn 3 nút tìm trên TikTok: <em>Cách làm</em>, <em>Lỗi hay gặp</em>, <em>Video quốc tế</em> — người mới không cần biết tên bài vẫn tìm đúng. Vì vậy <strong>không cần điền gì</strong>. Chỉ khi gặp video thật hay muốn ghim lên đầu: mở video → Chia sẻ → Sao chép liên kết → dán vào ô.</p>
        <p class="admin-link-hint is-muted"><span id="admin-training-count">${escapeHtml(adminTrainingCountText())}</span>${
          trainingVideoClicks ? ` · 👆 ${trainingVideoClicks} lượt bấm video` : ""
        }</p>
        <div id="admin-training-list" class="admin-training-list">${adminTrainingListHtml()}</div>
      </section>

      <section class="admin-config-section" id="admin-sec-site">
        <div class="admin-section-head">
          <h4>🔎 Đưa trang lên Google (Search Console)</h4>
        </div>
        <p class="muted small" style="margin:0 0 10px;">Google Search Console là công cụ miễn phí của Google: xác minh bạn là chủ trang, rồi khai báo <strong>sitemap</strong> (danh sách các trang) để Google tìm và hiện các trang như "Chọn vợt cầu lông", "Luật 3×15" nhanh hơn.</p>
        ${adminInput("site.google_verification", siteCfg.google_verification || "", {
          label: 'Thẻ xác minh (cách "Thẻ HTML")',
          placeholder: '<meta name="google-site-verification" content="..." />',
          maxlength: 400,
          extra: 'autocomplete="off" autocapitalize="off" spellcheck="false"',
        })}
        <p class="admin-link-hint is-${googleHint(siteCfg.google_verification).level}" id="admin-google-hint">${escapeHtml(googleHint(siteCfg.google_verification).text)}</p>
        <ol class="admin-steps">
          <li>Mở <a href="https://search.google.com/search-console" target="_blank" rel="noopener">Google Search Console ↗</a> bằng tài khoản Google của bạn → <strong>Thêm thuộc tính</strong>.</li>
          <li>Chọn ô <strong>Tiền tố URL</strong> (không chọn "Miền"), nhập <code>${escapeHtml(location.origin)}/</code> → Tiếp tục.</li>
          <li>Ở "Các phương thức xác minh khác" chọn <strong>Thẻ HTML</strong> → Sao chép dòng <code>&lt;meta …&gt;</code>.</li>
          <li>Dán vào ô trên → <strong>💾 Lưu cấu hình</strong> → quay lại Google bấm <strong>Xác minh</strong>.</li>
          <li>Vào mục <strong>Sơ đồ trang web</strong>, nhập <code>sitemap.xml</code> → <strong>Gửi</strong>. (<a href="/sitemap.xml" target="_blank" rel="noopener">Xem sitemap ↗</a>) Google thường cần vài ngày tới vài tuần để hiện trang.</li>
        </ol>
      </section>

      <section class="admin-config-section" id="admin-sec-tip">
        <div class="admin-section-head">
          <h4>☕ Nhận tiền "Mời cà phê" (VietQR)</h4>
          ${adminSwitch("tip.enabled", tip.enabled, "Bật")}
        </div>
        <div class="form-row admin-row-3">
          ${adminInput("tip.bank_id", tip.bank_id, { label: "Mã ngân hàng", maxlength: 20, placeholder: "CAKE, MB, VCB..." })}
          ${adminInput("tip.account_no", tip.account_no, { label: "Số tài khoản", maxlength: 30, extra: 'inputmode="numeric" autocomplete="off"' })}
          ${adminInput("tip.account_name", tip.account_name, { label: "Tên chủ TK (không dấu)", maxlength: 80 })}
        </div>
        ${adminInput("tip.title", tip.title, { label: "Tiêu đề popup", maxlength: 80 })}
        ${adminInput("tip.subtitle", tip.subtitle, { label: "Lời nhắn", type: "textarea", maxlength: 300 })}
        <div class="form-row">
          ${adminInput("tip.amounts", (tip.amounts || []).join(", "), { label: "Mức gợi ý (đ, cách nhau dấu phẩy)", maxlength: 80, placeholder: "15000, 30000, 50000" })}
          ${adminInput("tip.note_prefix", tip.note_prefix, { label: "Nội dung chuyển khoản", maxlength: 50 })}
        </div>
      </section>
    `;
  }

  function setAdminConfigValue(path, value) {
    const parts = path.split(".");
    let target = adminState.config;
    for (let i = 0; i < parts.length - 1; i += 1) {
      const key = /^\d+$/.test(parts[i]) ? Number(parts[i]) : parts[i];
      if (target[key] == null) return;
      target = target[key];
    }
    target[parts[parts.length - 1]] = value;
  }

  function parseTipAmounts(text) {
    return String(text || "")
      .split(/[,;\s]+/)
      .map((chunk) => Math.round(Number(chunk.replace(/[.đ]/g, ""))))
      .filter((n) => Number.isFinite(n) && n > 0)
      .filter((n, i, arr) => arr.indexOf(n) === i)
      .slice(0, 6);
  }

  function onAdminConfigInput(e) {
    const el = e.target.closest("[data-path]");
    if (!el || !adminState.config) return;
    const path = el.dataset.path;
    let value;
    if (el.type === "checkbox") value = el.checked;
    else if (path === "tip.amounts") value = parseTipAmounts(el.value);
    else if (/^advertise\.packages\.\d+\.(price|days)$/.test(path)) value = Math.max(0, Math.round(Number(el.value) || 0));
    else if (/^pro\.price_(month|year)$/.test(path)) value = Math.max(0, Math.round(Number(el.value) || 0));
    else value = el.value;
    const videoMatch = path.match(/^training\.videos\.([\w-]+)\.(tiktok|youtube)$/);
    if (videoMatch) {
      const videos = adminTrainingVideos();
      videos[videoMatch[1]] = { tiktok: "", youtube: "", ...(videos[videoMatch[1]] || {}) };
    }
    if (path.startsWith("training.")) adminTrainingVideos();
    if (path.startsWith("site.")) adminState.config.site = adminState.config.site || { google_verification: "" };
    setAdminConfigValue(path, value);
    setAdminDirty(true);
    if (path === "sponsor.active_until") refreshUntilHint();
    if (videoMatch) {
      const hintEl = document.querySelector(`[data-video-hint="${videoMatch[1]}.${videoMatch[2]}"]`);
      if (hintEl) {
        const hint = videoHint(videoMatch[2], value);
        hintEl.className = `admin-link-hint is-${hint.level}`;
        hintEl.textContent = hint.text;
      }
      const count = document.getElementById("admin-training-count");
      if (count) count.textContent = adminTrainingCountText();
    }
    if (path === "site.google_verification") {
      const hintEl = document.getElementById("admin-google-hint");
      if (hintEl) {
        const hint = googleHint(value);
        hintEl.className = `admin-link-hint is-${hint.level}`;
        hintEl.textContent = hint.text;
      }
    }

    const affMatch = path.match(/^affiliates\.(\d+)\.(url|enabled|title|image_url|category_tag)$/);
    if (affMatch) {
      const idx = Number(affMatch[1]);
      const card = el.closest(".admin-aff-card");
      const item = adminState.config.affiliates[idx];
      if (["image_url", "title", "category_tag"].includes(affMatch[2])) {
        const thumb = card?.querySelector(".admin-aff-thumb");
        if (thumb) thumb.src = adminAffiliateThumb(item);
      }
      if (affMatch[2] === "url") {
        const hintEl = card?.querySelector(`[data-hint-index="${idx}"]`);
        if (hintEl) {
          const hint = affiliateLinkHint(item.url);
          hintEl.className = `admin-link-hint is-${hint.level}`;
          hintEl.textContent = hint.text;
        }
      } else if (affMatch[2] === "enabled") {
        card?.classList.toggle("is-off", !item.enabled);
      } else if (affMatch[2] === "title") {
        const nameEl = card?.querySelector(".admin-aff-name");
        if (nameEl) nameEl.textContent = `#${idx + 1} ${item.title || "(chưa đặt tên)"}`;
      }
    }
  }

  function refreshUntilHint() {
    const hintEl = document.getElementById("admin-until-hint");
    if (!hintEl || !adminState.config) return;
    const hint = sponsorUntilText(adminState.config.sponsor || {});
    hintEl.className = `admin-link-hint is-${hint.level}`;
    hintEl.textContent = hint.text;
  }

  function onAdminConfigClick(e) {
    const cfg = adminState.config;
    if (!cfg) return;
    const jump = e.target.closest("[data-admin-jump]");
    if (jump) {
      const target = document.getElementById(jump.dataset.adminJump);
      if (!target) return;
      target.closest("details")?.setAttribute("open", "");
      const section = target.closest(".admin-config-section") || target;
      section.classList.remove("is-flash");
      void section.offsetWidth;
      section.classList.add("is-flash");
      target.scrollIntoView({ behavior: "smooth", block: target.matches("input, textarea") ? "center" : "start" });
      if (target.matches("input, textarea")) setTimeout(() => target.focus({ preventScroll: true }), 350);
      return;
    }
    const untilBtn = e.target.closest("[data-until-add]");
    if (untilBtn) {
      const days = Number(untilBtn.dataset.untilAdd);
      const current = cfg.sponsor.active_until || "";
      // Extend from the current end date if it is still running, otherwise from today.
      const start = current && current >= adminState.today ? current : addDaysIso(adminState.today, -1);
      cfg.sponsor.active_until = days > 0 ? addDaysIso(start, days) : "";
      const input = document.getElementById("admin-f-sponsor-active_until");
      if (input) input.value = cfg.sponsor.active_until;
      setAdminDirty(true);
      refreshUntilHint();
      return;
    }
    if (e.target.closest("#btn-admin-promo-add") && cfg.pro) {
      cfg.pro.promos = Array.isArray(cfg.pro.promos) ? cfg.pro.promos : [];
      if (cfg.pro.promos.length >= MAX_ADMIN_PROMOS) return;
      cfg.pro.promos.push({ title: "", percent: 20, starts_on: adminState.today || "", ends_on: "" });
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    const promoRemove = e.target.closest("[data-promo-remove]");
    if (promoRemove && cfg.pro) {
      cfg.pro.promos.splice(Number(promoRemove.dataset.promoRemove), 1);
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    if (e.target.closest("#btn-admin-partner-add")) {
      cfg.partners = Array.isArray(cfg.partners) ? cfg.partners : [];
      if (cfg.partners.length >= MAX_ADMIN_PARTNERS) return;
      cfg.partners.push({ id: `dt-${Date.now().toString(36)}`, enabled: true, name: "", title: "", body: "", url: "", code: "", starts_on: "", ends_on: "" });
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    const partnerRemove = e.target.closest("[data-partner-remove]");
    if (partnerRemove) {
      cfg.partners.splice(Number(partnerRemove.dataset.partnerRemove), 1);
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    if (e.target.closest("#btn-admin-pkg-add")) {
      cfg.advertise.packages = Array.isArray(cfg.advertise.packages) ? cfg.advertise.packages : [];
      if (cfg.advertise.packages.length >= MAX_ADMIN_AD_PACKAGES) return;
      cfg.advertise.packages.push({ id: `goi-${Date.now().toString(36)}`, name: "", price: 0, days: 30, description: "" });
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    const pkgRemove = e.target.closest("[data-pkg-remove]");
    if (pkgRemove) {
      cfg.advertise.packages.splice(Number(pkgRemove.dataset.pkgRemove), 1);
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    if (e.target.closest("#btn-admin-aff-add")) {
      if (cfg.affiliates.length >= MAX_ADMIN_AFFILIATES) return;
      cfg.affiliates.push({
        id: `sp-${Date.now().toString(36)}`,
        enabled: true,
        category_tag: "Đề xuất",
        title: "",
        subtitle: "",
        badge: "",
        price_hint: "",
        cta_text: "Xem ngay",
        url: "",
        image_url: "",
      });
      setAdminDirty(true);
      renderAdminConfigForm();
      const cards = document.querySelectorAll("#admin-config-fields .admin-aff-card");
      const last = cards[cards.length - 1];
      last?.scrollIntoView({ behavior: "smooth", block: "center" });
      last?.querySelector('input[type="url"]')?.focus({ preventScroll: true });
      return;
    }
    const moveBtn = e.target.closest("[data-aff-move]");
    if (moveBtn) {
      const idx = Number(moveBtn.dataset.idx);
      const to = idx + Number(moveBtn.dataset.affMove);
      if (to < 0 || to >= cfg.affiliates.length) return;
      const [item] = cfg.affiliates.splice(idx, 1);
      cfg.affiliates.splice(to, 0, item);
      setAdminDirty(true);
      renderAdminConfigForm();
      return;
    }
    const removeBtn = e.target.closest("[data-aff-remove]");
    if (removeBtn) {
      const idx = Number(removeBtn.dataset.affRemove);
      const item = cfg.affiliates[idx];
      if (!item) return;
      if (!confirm(`Xóa sản phẩm "${item.title || item.id}"? (Chỉ mất hẳn sau khi bấm Lưu cấu hình)`)) return;
      cfg.affiliates.splice(idx, 1);
      setAdminDirty(true);
      renderAdminConfigForm();
    }
  }

  function adminConfigPayload() {
    const cfg = adminState.config;
    const tip = { ...cfg.tip, amounts: Array.isArray(cfg.tip.amounts) ? cfg.tip.amounts : [] };
    const ad = cfg.advertise || {};
    return {
      tip,
      sponsor: { ...cfg.sponsor },
      affiliates: cfg.affiliates
        .filter((a) => String(a.title || "").trim() || String(a.url || "").trim())
        .map((a) => ({ ...a })),
      advertise: {
        ...ad,
        packages: (Array.isArray(ad.packages) ? ad.packages : [])
          .filter((p) => String(p.name || "").trim() || Number(p.price) > 0)
          .map((p) => ({ ...p, price: Math.round(Number(p.price) || 0), days: Math.round(Number(p.days) || 0) })),
      },
      social: { ...(cfg.social || {}) },
      bank_offer: { ...(cfg.bank_offer || {}) },
      advisor: { enabled: true, link_template: "", ...(cfg.advisor || {}) },
      features: { ...(cfg.features || {}) },
      training: {
        enabled: cfg.training?.enabled !== false,
        videos: Object.fromEntries(
          Object.entries(cfg.training?.videos || {})
            .map(([id, v]) => [id, { tiktok: String(v?.tiktok || "").trim(), youtube: String(v?.youtube || "").trim() }])
            .filter(([, v]) => v.tiktok || v.youtube)
        ),
      },
      site: { google_verification: String(cfg.site?.google_verification || "").trim() },
      pro: cfg.pro
        ? {
            ...cfg.pro,
            price_month: Math.max(0, Math.round(Number(cfg.pro.price_month) || 0)),
            price_year: Math.max(0, Math.round(Number(cfg.pro.price_year) || 0)),
            trial_days: Math.min(60, Math.max(0, Math.round(Number(cfg.pro.trial_days ?? 14) || 0))),
            referral_days: Math.min(365, Math.max(0, Math.round(Number(cfg.pro.referral_days ?? 30) || 0))),
            referral_gift_sessions: Math.min(20, Math.max(0, Math.round(Number(cfg.pro.referral_gift_sessions ?? 3) || 0))),
            tour_free_entries: Math.min(512, Math.max(0, Math.round(Number(cfg.pro.tour_free_entries ?? 24) || 0))),
            tour_price: Math.max(0, Math.round(Number(cfg.pro.tour_price ?? 199000) || 0)),
            promos: (Array.isArray(cfg.pro.promos) ? cfg.pro.promos : [])
              .filter((p) => String(p.title || "").trim() || Number(p.percent) > 0 || p.starts_on || p.ends_on)
              .map((p) => ({ ...p, percent: Math.round(Number(p.percent) || 0) })),
          }
        : undefined,
      partners: (Array.isArray(cfg.partners) ? cfg.partners : [])
        .filter((p) => String(p.name || "").trim() || String(p.title || "").trim() || String(p.url || "").trim())
        .map((p) => ({ ...p })),
    };
  }

  async function saveAdminConfig(e) {
    e?.preventDefault();
    if (!adminState.config || adminState.saving) return;
    const payload = adminConfigPayload();

    const badLink = payload.affiliates.find((a) => a.url && affiliateLinkHint(a.url).level === "bad");
    if (badLink) {
      showAdminError(`Sản phẩm "${badLink.title || badLink.id}": link phải bắt đầu bằng https://`);
      return;
    }
    const prev = adminState.loadedTip || {};
    const nextBank = String(payload.tip.bank_id || "").trim().toUpperCase();
    const nextAcc = String(payload.tip.account_no || "").trim();
    if ((prev.bank_id || prev.account_no) && (nextBank !== prev.bank_id || nextAcc !== prev.account_no)) {
      const ok = confirm(
        `Bạn sắp ĐỔI tài khoản nhận tiền ủng hộ:\n${prev.bank_id} · ${prev.account_no}\n→ ${nextBank || "(trống)"} · ${nextAcc || "(trống)"}\n\nTiếp tục lưu?`
      );
      if (!ok) return;
    }

    const btn = document.getElementById("btn-admin-config-save");
    adminState.saving = true;
    if (btn) btn.disabled = true;
    showAdminError("");
    try {
      const body = await adminFetch("/api/admin/monetization", { method: "PUT", body: JSON.stringify(payload) });
      applyAdminConfigView(body);
      if (body.public) {
        state.monetization = body.public;
        renderMonetizationUi();
      } else {
        loadMonetizationConfig();
      }
      showToast("Đã lưu cấu hình kiếm tiền ✓");
      adminFetch("/api/admin/stats")
        .then((data) => {
          adminState.stats = data;
          renderAdminStats(data);
          renderAdminConfigForm();
        })
        .catch(() => {});
    } catch (err) {
      showAdminError(err.message);
    } finally {
      adminState.saving = false;
      if (btn) btn.disabled = false;
    }
  }

  async function resetAdminConfig() {
    if (!adminState.config) return;
    if (!confirm("Bỏ cấu hình đã lưu và quay về file monetization.json mặc định?")) return;
    showAdminError("");
    try {
      const body = await adminFetch("/api/admin/monetization", { method: "DELETE" });
      applyAdminConfigView(body);
      if (body.public) {
        state.monetization = body.public;
        renderMonetizationUi();
      }
      showToast("Đã quay về cấu hình mặc định");
    } catch (err) {
      showAdminError(err.message);
    }
  }

  // ---------- Màn khóa + phiên (Đợt 6.1) ----------

  function setLockError(message) {
    const el = document.getElementById("admin-lock-error");
    if (!el) return;
    el.textContent = message || "";
    el.classList.toggle("hidden", !message);
  }

  function showAdminLock(message) {
    adminState.unlocked = false;
    document.getElementById("admin-lock")?.classList.remove("hidden");
    const lead = document.getElementById("admin-lock-lead");
    if (lead) {
      lead.textContent =
        message || "Dán khóa quản trị rồi bấm Enter. Trình duyệt không lưu khóa; trang tự khóa sau 30 phút không dùng.";
    }
    setLockError("");
    const input = document.getElementById("input-admin-key");
    if (input) {
      input.value = "";
      setTimeout(() => input.focus(), 50);
    }
  }

  function showAdminShell(info) {
    adminState.unlocked = true;
    adminState.remember = Boolean(info?.remember);
    adminState.lastActivity = Date.now();
    adminState.lastPing = Date.now();
    document.getElementById("admin-lock")?.classList.add("hidden");
    document.getElementById("admin-shell")?.classList.remove("hidden");
    const chip = document.getElementById("admin-session-chip");
    if (chip) chip.textContent = adminState.remember ? "Đã mở khóa · nhớ máy này 30 ngày" : "Đã mở khóa";
    setLockError("");
  }

  function clearAdminData() {
    Object.assign(adminState, { stats: null, config: null, loadedTip: null, tab: "stats", adRequests: null, pro: null });
    setAdminDirty(false);
    const adsPanel = document.getElementById("admin-ads-panel");
    if (adsPanel) adsPanel.innerHTML = "";
    const proPanel = document.getElementById("admin-pro-panel");
    if (proPanel) proPanel.innerHTML = "";
    const content = document.getElementById("admin-stats-content");
    if (content) content.innerHTML = "";
    renderAdBadge();
    renderProBadge();
    document.getElementById("admin-config-fields").innerHTML = "";
    setAdminTab("stats");
    showAdminError("");
    document.getElementById("admin-shell")?.classList.add("hidden");
  }

  // "Khóa": end the session on the server, then forget everything on screen.
  async function adminLogout() {
    if (adminState.dirty && !confirm("Cấu hình còn thay đổi chưa lưu. Vẫn khóa?")) return;
    try {
      await fetch("/api/admin/session", { method: "DELETE", credentials: "same-origin" });
    } catch (_) {}
    clearAdminData();
    showAdminLock("Đã khóa. Dán khóa quản trị để mở lại.");
  }

  function startRetryCountdown(seconds) {
    const btn = document.getElementById("btn-admin-unlock");
    clearInterval(adminState.retryTimer);
    let left = Math.max(1, Number(seconds) || 60);
    const tick = () => {
      if (left <= 0) {
        clearInterval(adminState.retryTimer);
        if (btn) {
          btn.disabled = false;
          btn.textContent = "Mở khóa";
        }
        setLockError("");
        return;
      }
      if (btn) {
        btn.disabled = true;
        btn.textContent = `Chờ ${left} giây`;
      }
      left -= 1;
    };
    tick();
    adminState.retryTimer = setInterval(tick, 1000);
  }

  async function unlockAdmin() {
    const input = document.getElementById("input-admin-key");
    const btn = document.getElementById("btn-admin-unlock");
    const key = (input?.value || "").trim();
    if (!key) {
      setLockError("Chưa dán khóa. Dán khóa quản trị vào ô trên.");
      input?.focus();
      return;
    }
    if (btn?.disabled) return;
    if (btn) btn.disabled = true;
    try {
      const res = await fetch("/api/admin/session", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ key, remember: Boolean(document.getElementById("input-admin-remember")?.checked) }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        if (input) {
          input.value = "";
          input.type = "password";
        }
        document.getElementById("btn-admin-key-peek")?.setAttribute("aria-pressed", "false");
        if (btn) btn.disabled = false;
        showAdminShell(data);
        fetchAndRenderAdminStats();
        return;
      }
      if (btn) btn.disabled = false;
      setLockError(data.detail || "Không mở khóa được. Thử lại nhé.");
      if (res.status === 429) startRetryCountdown(data.retry_after);
    } catch (_) {
      if (btn) btn.disabled = false;
      setLockError("Mất kết nối. Kiểm tra mạng rồi thử lại.");
    }
  }

  // Server ends a session after 30 minutes without requests; editing for a long time without
  // saving is still "using", so ping while the person is active, and lock when they are not.
  function noteAdminActivity() {
    if (!adminState.unlocked) return;
    const now = Date.now();
    adminState.lastActivity = now;
    if (now - adminState.lastPing > ADMIN_PING_MS) {
      adminState.lastPing = now;
      fetch("/api/admin/session", { credentials: "same-origin" })
        .then((r) => r.json())
        .then((d) => {
          if (!d.active) showAdminLock("Phiên đã hết. Mở khóa lại để làm tiếp — phần đang sửa vẫn giữ nguyên.");
        })
        .catch(() => {});
    }
  }

  function checkAdminIdle() {
    if (!adminState.unlocked || adminState.remember) return;
    if (Date.now() - adminState.lastActivity < ADMIN_IDLE_MS) return;
    fetch("/api/admin/session", { method: "DELETE", credentials: "same-origin" }).catch(() => {});
    showAdminLock("Đã tự khóa sau 30 phút không dùng. Phần đang sửa vẫn giữ nguyên.");
  }

  async function openAdmin() {
    try {
      const res = await fetch("/api/admin/session", { credentials: "same-origin" });
      const data = await res.json().catch(() => ({}));
      if (data.active) {
        showAdminShell(data);
        fetchAndRenderAdminStats();
        return;
      }
      showAdminLock(
        data.configured === false
          ? "Máy chủ chưa có SMASHPAY_ADMIN_KEY (biến môi trường). Đặt khóa rồi khởi động lại app."
          : ""
      );
    } catch (_) {
      showAdminLock("Mất kết nối. Kiểm tra mạng rồi tải lại trang.");
    }
  }

  function bindAdminEvents() {
    document.getElementById("form-admin-stats-auth")?.addEventListener("submit", (e) => {
      e.preventDefault();
      unlockAdmin();
    });
    document.getElementById("btn-admin-key-peek")?.addEventListener("click", (e) => {
      const input = document.getElementById("input-admin-key");
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      e.currentTarget.setAttribute("aria-pressed", show ? "true" : "false");
      e.currentTarget.setAttribute("aria-label", show ? "Ẩn khóa" : "Hiện khóa để kiểm tra");
      input.focus();
    });
    const page = document.getElementById("modal-admin-stats");
    ["pointerdown", "keydown", "scroll", "input"].forEach((type) =>
      page?.addEventListener(type, noteAdminActivity, { passive: true, capture: true })
    );
    setInterval(checkAdminIdle, 30 * 1000);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) checkAdminIdle();
    });

    document.getElementById("btn-admin-logout")?.addEventListener("click", adminLogout);

    document.getElementById("admin-tabs")?.addEventListener("click", (e) => {
      const tabBtn = e.target.closest("[data-admin-tab]");
      if (tabBtn) setAdminTab(tabBtn.dataset.adminTab);
    });

    const configForm = document.getElementById("form-admin-config");
    configForm?.addEventListener("input", onAdminConfigInput);
    configForm?.addEventListener("change", onAdminConfigInput);
    configForm?.addEventListener("click", onAdminConfigClick);
    configForm?.addEventListener("submit", saveAdminConfig);
    document.getElementById("btn-admin-config-reset")?.addEventListener("click", resetAdminConfig);
    document.getElementById("admin-ads-panel")?.addEventListener("click", onAdRequestsClick);
    const proPanel = document.getElementById("admin-pro-panel");
    proPanel?.addEventListener("click", onProPanelClick);
    proPanel?.addEventListener("submit", (e) => {
      // Enter in the invite-code box = +30 days.
      e.preventDefault();
      proPanel.querySelector('[data-pro-manual="30"]')?.click();
    });
  }

  bindAdminEvents();
  window.SmashAdmin = { open: openAdmin };
})();
