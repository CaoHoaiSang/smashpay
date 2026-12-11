/* SmashPay admin (/#admin-stats): usage stats + monetization config editor.
 * Lazy-loaded by app.js (loadAdminScript) only when the owner opens #admin-stats.
 * Uses app.js globals: state, escapeHtml, errorDetail, showToast, vnd,
 * renderMonetizationUi, loadMonetizationConfig. Exposes window.SmashAdmin.open(). */
(function () {
  "use strict";

  const ADMIN_KEY_STORAGE = "smashpay.adminKey";
  const MAX_ADMIN_AFFILIATES = 12;
  const adminState = {
    key: "",
    tab: "stats",
    stats: null,
    config: null,
    loadedTip: null,
    source: "default",
    updatedAt: "",
    dirty: false,
    saving: false,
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
    adminState.tab = tab === "config" ? "config" : "stats";
    document.querySelectorAll("#admin-tabs [data-admin-tab]").forEach((btn) => {
      const active = btn.dataset.adminTab === adminState.tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    const loggedIn = Boolean(adminState.stats);
    document.getElementById("admin-stats-content")?.classList.toggle("hidden", !loggedIn || adminState.tab !== "stats");
    document.getElementById("admin-config-panel")?.classList.toggle("hidden", !loggedIn || adminState.tab !== "config");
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
        sponsor_click: "Bấm banner Tài trợ",
        affiliate_click: "Bấm link Đồ cầu lông",
        scoreboard_start: "Bắt đầu trận Bảng điểm",
      };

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
          <strong>${cfg.sponsor_active ? "🏷️ Tài trợ Bật" : "🏷️ Tài trợ Tắt"}</strong> ·
          <strong>🛒 ${cfg.affiliates_count || 0} link Affiliate</strong> ·
          <span>${cfg.source === "saved" ? "Nguồn: đã lưu từ trang quản trị" : "Nguồn: file mặc định"}</span>
        </p>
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
    if (host.endsWith("tiktok.com")) {
      return { level: "info", text: "ℹ️ Link TikTok — hãy chắc đây là link lấy từ TikTok Shop Affiliate." };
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
    else value = el.value;
    setAdminConfigValue(path, value);
    setAdminDirty(true);

    const affMatch = path.match(/^affiliates\.(\d+)\.(url|enabled|title)$/);
    if (affMatch) {
      const idx = Number(affMatch[1]);
      const card = el.closest(".admin-aff-card");
      const item = adminState.config.affiliates[idx];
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

  function onAdminConfigClick(e) {
    const cfg = adminState.config;
    if (!cfg) return;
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
    return {
      tip,
      sponsor: { ...cfg.sponsor },
      affiliates: cfg.affiliates
        .filter((a) => String(a.title || "").trim() || String(a.url || "").trim())
        .map((a) => ({ ...a })),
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
    Object.assign(adminState, { key: "", stats: null, config: null, loadedTip: null, tab: "stats" });
    setAdminDirty(false);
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
  }

  bindAdminEvents();
  window.SmashAdmin = { open: openAdmin };
})();
