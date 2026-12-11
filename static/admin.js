/* SmashPay admin (/#admin-stats): usage stats + monetization config editor.
 * Lazy-loaded by app.js (loadAdminScript) only when the owner opens #admin-stats.
 * Uses app.js globals: state, escapeHtml, errorDetail, showToast, vnd,
 * renderMonetizationUi, loadMonetizationConfig. Exposes window.SmashAdmin.open(). */
(function () {
  "use strict";

  const ADMIN_KEY_STORAGE = "smashpay.adminKey";
  const MAX_ADMIN_AFFILIATES = 12;
  const MAX_ADMIN_AD_PACKAGES = 4;
  const ADMIN_TABS = ["stats", "config", "ads"];
  const AD_STATUS_LABELS = { new: "🆕 Mới", contacted: "📞 Đã liên hệ", done: "✅ Đã chốt", rejected: "✖ Bỏ qua" };
  const adminState = {
    key: "",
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
  };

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
      headers: { "X-Admin-Key": adminState.key, "Content-Type": "application/json", ...(options.headers || {}) },
    });
    const data = await res.json().catch(() => ({}));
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
    if (loggedIn && adminState.tab === "ads") loadAdRequests();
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

  async function fetchAndRenderAdminStats(adminKey) {
    const contentEl = document.getElementById("admin-stats-content");
    const logoutBtn = document.getElementById("btn-admin-logout");
    if (!contentEl) return;

    showAdminError("");
    adminState.key = adminKey;
    try {
      const [data, cfg] = await Promise.all([
        adminFetch("/api/admin/stats"),
        adminFetch("/api/admin/monetization"),
      ]);
      sessionStorage.setItem(ADMIN_KEY_STORAGE, adminKey);
      if (logoutBtn) logoutBtn.classList.remove("hidden");
      document.getElementById("admin-tabs")?.classList.remove("hidden");
      adminState.stats = data;
      renderAdminStats(data);
      renderAdBadge();
      if (!adminState.dirty) applyAdminConfigView(cfg);
      else renderAdminConfigForm();
      setAdminTab(adminState.tab);
    } catch (err) {
      adminState.stats = null;
      document.getElementById("admin-tabs")?.classList.add("hidden");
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
          <strong>🛒 ${cfg.affiliates_count || 0} link Affiliate${platformText ? ` (${escapeHtml(platformText)})` : ""}</strong> ·
          <span>${cfg.source === "saved" ? "Nguồn: đã lưu từ trang quản trị" : "Nguồn: file mặc định"}</span>
        </p>
        ${
          adNew
            ? `<p class="admin-link-hint is-warn">📣 Có <strong>${adNew}</strong> sân/shop mới gửi yêu cầu đặt quảng cáo — xem tab <strong>Khách đặt QC</strong>.</p>`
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
        </div>
        <h4 style="margin:12px 0 6px;">🎁 Giới thiệu nhóm mới (link ?ref=)</h4>
        <div class="admin-stats-grid">
          <div class="admin-stat-box"><span>Nhóm mới nhờ giới thiệu</span><strong>${refs.groups_referred || 0}</strong></div>
          <div class="admin-stat-box"><span>Trong 30 ngày</span><strong>${refs.groups_referred_30d || 0}</strong></div>
          <div class="admin-stat-box"><span>Nhóm đã lấy link giới thiệu</span><strong>${refs.groups_with_ref_link || 0}</strong></div>
        </div>
        ${refRows ? `<div class="admin-events-list">${refRows}</div>` : ""}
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
    const bankOfferClicks = adminState.stats?.monetization?.by_type?.bank_offer_click?.total || 0;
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
      <section class="admin-config-section">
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

      <section class="admin-config-section">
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

      <section class="admin-config-section">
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

      <section class="admin-config-section">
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

      <section class="admin-config-section">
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

      <section class="admin-config-section">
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
    else value = el.value;
    setAdminConfigValue(path, value);
    setAdminDirty(true);
    if (path === "sponsor.active_until") refreshUntilHint();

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

  function adminLogout() {
    if (adminState.dirty && !confirm("Cấu hình còn thay đổi chưa lưu. Vẫn thoát?")) return;
    sessionStorage.removeItem(ADMIN_KEY_STORAGE);
    Object.assign(adminState, { key: "", stats: null, config: null, loadedTip: null, tab: "stats", adRequests: null });
    setAdminDirty(false);
    const adsPanel = document.getElementById("admin-ads-panel");
    if (adsPanel) adsPanel.innerHTML = "";
    renderAdBadge();
    const keyInput = document.getElementById("input-admin-key");
    if (keyInput) keyInput.value = "";
    document.getElementById("admin-tabs")?.classList.add("hidden");
    document.getElementById("btn-admin-logout")?.classList.add("hidden");
    document.getElementById("admin-config-fields").innerHTML = "";
    setAdminTab("stats");
    showAdminError("");
  }

  function openAdmin() {
    const saved = sessionStorage.getItem(ADMIN_KEY_STORAGE);
    const keyInput = document.getElementById("input-admin-key");
    if (saved && keyInput) {
      keyInput.value = saved;
      fetchAndRenderAdminStats(saved);
    }
  }

  function bindAdminEvents() {
    document.getElementById("form-admin-stats-auth")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const key = document.getElementById("input-admin-key")?.value.trim();
      if (key) fetchAndRenderAdminStats(key);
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
  }

  bindAdminEvents();
  window.SmashAdmin = { open: openAdmin };
})();
