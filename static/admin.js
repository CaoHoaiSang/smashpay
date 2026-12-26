/* SmashPay admin (/quan-tri, old /#admin-stats): usage stats, monetization config editor, ad + PRO requests.
 * Lazy-loaded by app.js (loadAdminScript) only when the owner opens /quan-tri.
 * Đợt 6.1: the key is typed once on the lock screen and traded for an httpOnly session cookie
 * (POST /api/admin/session); this file never stores it, and requests carry X-SmashPay-Admin.
 * Uses app.js globals: state, escapeHtml, errorDetail, showToast, vnd,
 * renderMonetizationUi, loadMonetizationConfig. Exposes window.SmashAdmin.open(). */
(function () {
  "use strict";

  // app.js versions its lazy-loaded admin script. Keep this stylesheet on that version,
  // without changing the shared index.html while another developer is working on it.
  const adminScript = document.currentScript || [...document.scripts].find((s) => s.src.includes("admin.js"));
  const adminVersion = new URL(adminScript?.src || "/static/admin.js", location.href).searchParams.get("v");
  if (!document.getElementById("smash-admin-style")) {
    const link = document.createElement("link");
    link.id = "smash-admin-style";
    link.rel = "stylesheet";
    link.href = `/static/admin.css${adminVersion ? `?v=${encodeURIComponent(adminVersion)}` : ""}`;
    document.head.append(link);
  }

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
  // Đợt 6: Việc cần làm · Đơn và tiền · Nội dung · Cài đặt · Số liệu.
  const ADMIN_TABS = ["todo", "groups", "orders", "stats", "settings"];

  // Trang con (19/12/2026, mẫu D1, D4): "‹ Hôm nay" → Đổi ống cầu (each request with the
  // evidence checks; Thi đua awards wait here for approval), "‹ Số liệu" → Tính năng đang dùng.
  const ADMIN_PAGES = {
    support: {
      back: "Hôm nay",
      title: "Hỗ trợ",
      sub: () => {
        const d = adminState.support;
        if (!d) return "Tin gửi qua Hỏi Bông";
        return `${d.waiting ? `${d.waiting} tin chờ trả lời · hẹn trong ${d.reply_days} ngày` : "Không có tin nào đang chờ"}${d.enabled ? "" : " · công tắc đang tắt"}`;
      },
    },
    data: { back: "Hôm nay", title: "Yêu cầu dữ liệu", sub: () => "Hôm nay · Cần xử lý" }, // mẫu DL6 (22/12/2026)
    consents: { back: "Yêu cầu dữ liệu", title: "Sổ đồng ý", sub: () => "20 lượt mới nhất · tải sổ để có đủ" },
    tubes: {
      back: "Hôm nay",
      title: "Đổi ống cầu",
      sub: () => {
        const n = (adminState.redemptions || []).filter((r) => r.status === "pending").length;
        return n ? `${n} yêu cầu · máy đã kiểm từng phép, bạn chỉ xem chỗ có dấu ✗ hoặc !` : "Không có yêu cầu nào đang chờ";
      },
    },
    courts: {
      back: "Hôm nay",
      title: "Sân đối tác",
      sub: () => `Giờ trống · đặt sân · tháng ${Number((adminState.today || vnToday()).slice(5, 7))}${adminState.courts && !adminState.courts.enabled ? " · công tắc đang tắt" : ""}`,
    },
    company: {
      back: "Hôm nay",
      title: "Gói doanh nghiệp",
      sub: () => "CLB của công ty · công ty trả tiền gói",
    },
    partners: {
      back: "Hôm nay",
      title: "Đối tác",
      sub: () => "Kết nối tự động · chỉ báo chỗ có vấn đề",
    },
    courtphotos: {
      back: "Đối tác",
      title: "Ảnh sân",
      sub: () => "Duyệt theo lưới · chỉ bấm ảnh sai",
    },
    pages: {
      back: "Đối tác",
      title: "Trang đối tác",
      sub: () => `Nhà phân phối · nhà tài trợ${adminState.pages && !adminState.pages.enabled ? " · công tắc đang tắt" : ""}`,
    },
    shops: {
      back: "Hôm nay",
      title: "Shop đối tác",
      sub: () => `Shop gần sân + KiotViet${adminState.shops && !adminState.shops.enabled ? " · công tắc đang tắt" : ""}`,
    },
    potential: {
      back: "Số liệu",
      title: "Tiềm năng",
      sub: () => "Đếm theo nhóm, không theo người",
    },
    usage: {
      back: "Số liệu",
      title: "Tính năng đang dùng",
      sub: () => (adminState.usage ? `Số nhóm dùng trong 30 ngày qua · ${adminState.usage.active_groups} nhóm có hoạt động` : "Số nhóm dùng trong 30 ngày qua"),
    },
    // Đợt 2 (mẫu C5, O4, I2)
    challenge: {
      back: "Hôm nay",
      title: () => {
        const ch = currentChallenge();
        return ch && !adminState.challengeNew ? `Thử thách tháng ${ch.month_no}` : "Thử thách tháng";
      },
      sub: () => {
        const ch = currentChallenge();
        return ch && !adminState.challengeNew ? [ch.sponsor, ch.title, `${ch.codes} mã quà`].filter(Boolean).join(" · ") : "Nhà tài trợ tặng mã quà cho người đi đủ buổi";
      },
    },
    groupbuy: {
      back: "Hôm nay",
      title: "Mua chung cầu",
      sub: () => {
        const r = currentRound();
        if (!r || adminState.roundNew) return "Gom đơn theo thùng cho nhà phân phối";
        const m = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})/.exec(r.close_at || "");
        return `Đợt chốt ${m ? `${m[2]} ${w2Day(m[1])}` : r.close_at} · ${r.seller}`;
      },
    },
    market: {
      back: "Số liệu",
      title: "Báo cáo thị trường",
      sub: () => {
        const d = adminState.market;
        return d ? `Tháng ${Number(d.month.slice(5))}/${d.month.slice(0, 4)} · ${d.groups} nhóm góp số liệu · ô dưới ${d.min_groups} nhóm không hiện` : "Số liệu ẩn danh của các nhóm";
      },
    },
  };
  const RANK_WORDS = ["nhất", "nhì", "ba"];
  const USAGE_NOTES = { voice: "Đang dùng cổng không chính thức của Google" };

  const adminState = {
    unlocked: false,
    remember: false,
    lastActivity: Date.now(),
    lastPing: 0,
    retryTimer: null,
    tab: "todo",
    section: null, // open Nội dung / Cài đặt section id (Đợt 6.3)
    from: null, // {tab, page} the open section / group was reached from, when it is another tab
    stats: null,
    config: null, // being edited
    saved: null, // as stored on the server, to count unsaved changes per section
    loadedTip: null,
    source: "default",
    updatedAt: "",
    today: "",
    saving: false,
    adRequests: null,
    pro: null,
    redemptions: null,
    keo: null,
    payReports: null,
    orderType: "all",
    orderStatus: "open",
    pendingAdOrder: null, // ad order whose banner is being filled in (Đợt 6.4)
    inboxSeq: 0,
    training: null, // GET /api/training (drill list + search links) for the video editor
    trainingLoading: false,
    overview: null,
    groups: null,
    groupQuery: "",
    groupFilter: "all",
    groupSort: "active",
    groupSeq: 0,
    detailSeq: 0,
    selectedGroup: null,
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
    return { level: "good", text: `✅ Đọc được mã ${token.slice(0, 6)}… — bấm Lưu rồi quay lại Google bấm "Xác minh".` };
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

  const ADMIN_NAV = [
    ["todo", "Hôm nay", "bell"], ["groups", "Nhóm", "pairs"],
    ["orders", "Tiền", "piggy"], ["stats", "Số liệu", "chart"], ["settings", "Cài đặt", "shield"],
  ];

  function buildAdminShell() {
    const shell = document.getElementById("admin-shell");
    if (!shell) return;
    shell.innerHTML = `
      <nav id="admin-tabs" class="ag-nav ag-glass" aria-label="Khu vực quản trị">
        <div class="ag-brand"><span class="ag-logo"></span>Quản trị</div>
        ${ADMIN_NAV.map(([id, label, icon]) => `<button type="button" class="ag-nav-item" data-admin-tab="${id}">${iconImg(icon)}<span>${label}</span>${id === "todo" ? '<span id="admin-todo-badge" class="ag-badge hidden"></span>' : ""}</button>`).join("")}
        <div class="ag-nav-spacer"></div>
        <button type="button" id="btn-admin-logout" class="ag-nav-item ag-nav-lock">${iconImg("key")}<span>Khóa trang</span></button>
      </nav>
      <div class="ag-topband" aria-hidden="true"><b id="admin-title-mini"></b></div>
      <main class="ag-main">
        <header id="admin-heading" class="ag-heading"><div><button type="button" id="admin-page-back" class="ag-pageback hidden" data-admin-page-back></button><h1 id="admin-title">Hôm nay</h1><p id="admin-subtitle" class="ag-sub"></p></div>
          <button type="button" class="ag-lock ag-glass" data-admin-lock-now aria-label="Khóa trang">${iconImg("key")}</button>
          <label class="ag-search" id="admin-search-wrap"><span class="ag-search-icon" aria-hidden="true">⌕</span><input type="search" id="admin-group-search" autocomplete="off" placeholder="Tìm nhóm, nội dung chuyển khoản…" aria-label="Tìm nhóm theo tên hoặc số nhóm" /><kbd>Ctrl K</kbd></label>
        </header>
        <p id="admin-stats-error" class="warning-banner hidden" role="alert"></p>
        <section id="admin-todo-panel"></section>
        <section id="admin-groups-panel" class="hidden"></section>
        <section id="admin-orders-panel" class="hidden"></section>
        <section id="admin-config-panel" class="hidden">
          <p id="admin-config-status" class="admin-config-status"></p><div id="admin-config-menu"></div>
          <button type="button" id="btn-admin-section-back" class="admin-section-back hidden">‹ Cài đặt</button>
          <form id="form-admin-config" novalidate><div id="admin-config-fields"></div>
            <div id="admin-section-bar" class="admin-section-bar hidden"><span id="admin-section-dirty">Chưa có thay đổi</span>
              <button type="button" id="btn-admin-section-cancel" class="btn btn-ghost btn-sm" disabled>Hủy</button>
              <button type="submit" id="btn-admin-config-save" class="btn btn-primary btn-sm" disabled>Lưu</button>
            </div>
          </form>
          <span id="admin-session-chip" class="ag-note"></span>
        </section>
        <section id="admin-stats-content" class="hidden"></section>
      </main>`;
  }

  function vnToday() {
    return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Ho_Chi_Minh", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
  }

  function dateShort(value) {
    const m = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? `${m[3]}/${m[2]}` : "—";
  }

  function relativeDay(value) {
    if (!value) return "Chưa chơi";
    const n = daysBetweenIso(String(value).slice(0, 10), adminState.today || vnToday());
    return n === 0 ? "Hôm nay" : n === 1 ? "Hôm qua" : n > 1 ? `${n} ngày trước` : dateShort(value);
  }

  function relativeTime(value) {
    if (!value) return "";
    const at = new Date(String(value).replace(" ", "T") + (/[Z+]/.test(value) ? "" : "+07:00"));
    const hours = Math.floor((Date.now() - at.getTime()) / 3600000);
    return Number.isNaN(hours) ? dateShort(value) : hours < 1 ? "Vừa xong" : hours < 24 ? `${hours} giờ trước` : relativeDay(value);
  }

  function updateAdminHeading() {
    const tab = adminState.tab;
    const page = adminState.section === "tiktok" ? ttScreen() : ADMIN_PAGES[adminState.page];
    const back = document.getElementById("admin-page-back");
    if (back) {
      back.classList.toggle("hidden", !page);
      back.textContent = page ? `‹ ${page.back}` : "";
    }
    document.getElementById("admin-shell").classList.toggle("ag-on-page", Boolean(page));
    if (page) {
      document.getElementById("admin-title").textContent = typeof page.title === "function" ? page.title() : page.title;
      document.getElementById("admin-subtitle").textContent = page.sub();
      document.getElementById("admin-search-wrap").classList.add("hidden");
      document.getElementById("admin-shell").dataset.tab = tab;
      return;
    }
    document.getElementById("admin-title").textContent = ADMIN_NAV.find((n) => n[0] === tab)?.[1] || "Cài đặt";
    const day = new Date(`${adminState.today || vnToday()}T12:00:00+07:00`);
    const weekday = new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Ho_Chi_Minh", weekday: "short" }).format(day);
    const dow = { Sun: "Chủ nhật", Mon: "Thứ 2", Tue: "Thứ 3", Wed: "Thứ 4", Thu: "Thứ 5", Fri: "Thứ 6", Sat: "Thứ 7" }[weekday];
    const groups = adminState.groups;
    document.getElementById("admin-subtitle").textContent = tab === "todo"
      ? `${dow}, ${dateShort(adminState.today || vnToday())} · Quản trị SmashPay`
      : tab === "groups" && groups ? `${groups.counts.all} nhóm · ${groups.active_7d} đang chơi tuần này${matchMedia("(min-width: 769px)").matches && groups.counts.pro ? ` · ${groups.counts.pro} PRO` : ""}` : "";
    document.getElementById("admin-search-wrap").classList.toggle("hidden", tab !== "todo" && tab !== "groups");
    document.getElementById("admin-group-search").placeholder = tab === "todo" ? "Tìm nhóm, nội dung chuyển khoản…" : "Tìm tên nhóm hoặc #số nhóm…";
    document.getElementById("admin-shell").dataset.tab = tab;
  }

  function showAdminPanels() {
    document.querySelectorAll("#admin-tabs [data-admin-tab]").forEach((btn) => {
      const active = btn.dataset.adminTab === adminState.tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-current", active ? "page" : "false");
    });
    const loggedIn = Boolean(adminState.stats);
    const tab = adminState.tab;
    const config = tab === "content" || tab === "settings";
    for (const [id, name] of [["admin-todo-panel", "todo"], ["admin-groups-panel", "groups"], ["admin-orders-panel", "orders"], ["admin-stats-content", "stats"]]) {
      document.getElementById(id)?.classList.toggle("hidden", !loggedIn || tab !== name);
    }
    document.getElementById("admin-config-panel")?.classList.toggle("hidden", !loggedIn || !config);
    if (loggedIn && config) renderConfigView();
    updateAdminHeading();
  }

  // ---------- One screen deeper and back: a group on the phone, a page, a settings section ----------
  // (26/12/2026, owner: "chưa thể quẹt từ cạnh trái để về trang trước", "Trang nhóm bị che mất khúc
  // trên"). Every such change goes through changeAdminScreen: it remembers where the screen above was
  // left, draws the top band again (the title comes back without a scroll event, so the band used to
  // stay down over it) and tells backNav in app.js, so Back and the edge swipe do what ‹ does.
  const ADMIN_PHONE = "(max-width: 768px), ((orientation: landscape) and (max-height: 550px))"; // as in admin.css
  const ADMIN_DEEP_PAGES = ["pages", "courtphotos", "consents"]; // their ‹ goes to another page first
  const adminScroll = []; // depth -> scrollTop of that screen when it was left
  let adminMoving = false;

  function adminGroupOpen() {
    return document.getElementById("admin-shell").classList.contains("ag-detail-open") && matchMedia(ADMIN_PHONE).matches;
  }

  function adminDepth() {
    if (!adminState.unlocked) return 0;
    const pageDepth = (id) => (!id ? 0 : ADMIN_DEEP_PAGES.includes(id) ? 2 : 1);
    const sub = adminState.section === "tiktok" && tiktokState.sub ? 1 : 0;
    if (adminState.section || (adminGroupOpen() && !adminState.page)) return 1 + sub + pageDepth(adminState.from?.page);
    return pageDepth(adminState.page);
  }

  // A settings section or a group opened from another tab (a job in Hôm nay, a message in Hỗ trợ):
  // ‹ and the swipe go back there, not to the list of the tab it lives in.
  function adminCameFrom() {
    return { tab: adminState.tab, page: adminState.page };
  }

  function adminBackLabel(list) {
    const from = adminState.from;
    if (!from) return list;
    const title = ADMIN_PAGES[from.page]?.title;
    return (typeof title === "function" ? title() : title) || ADMIN_NAV.find((n) => n[0] === from.tab)?.[1] || list;
  }

  function returnWhereCameFrom() {
    const from = adminState.from;
    if (!from) return false;
    adminState.from = null;
    adminState.tab = from.tab;
    adminState.page = from.page;
    showAdminPanels();
    renderAdminPage();
    if (from.tab === "todo" || from.tab === "orders") loadAdminInbox(); // the job may be done now
    return true;
  }

  function changeAdminScreen(change) {
    if (adminMoving) return change(); // one step made of several (a tab, then a group in it)
    adminMoving = true;
    const pane = document.getElementById("modal-admin-stats");
    const before = adminDepth();
    const at = pane.scrollTop;
    try {
      change();
    } finally {
      adminMoving = false;
    }
    const after = adminDepth();
    if (after > before) adminScroll[before] = at;
    pane.scrollTop = after < before ? adminScroll[after] || 0 : 0;
    adminScroll.length = after;
    drawAdminBand();
    syncAdminLayers();
  }

  function syncAdminLayers() {
    if (!adminState.unlocked) return;
    const want = adminDepth();
    let have = backNav.layers.filter((l) => l.kind === "admin").length;
    for (; have < want; have++) pushLayer({ kind: "admin" });
    for (; have > want; have--) dropLayer((l) => l.kind === "admin");
  }

  // Back / the edge swipe: the same as the ‹ on screen.
  function adminStepBack() {
    const before = adminDepth();
    if (adminState.section === "tiktok" && tiktokState.sub) openTtSub("");
    else if (adminState.section) closeAdminSection();
    else if (adminState.page) closeAdminPage();
    else closeAdminGroup();
    // "Bỏ các thay đổi này?" answered no: still there, so give it its history entry again. Later,
    // because popstate is still counting the layers.
    if (adminDepth() === before) setTimeout(syncAdminLayers, 0);
  }

  function closeAdminGroup() {
    changeAdminScreen(() => {
      adminState.detailSeq += 1;
      document.getElementById("admin-shell").classList.remove("ag-detail-open");
      returnWhereCameFrom();
    });
  }

  // A group opened from another tab.
  function openGroupFromHere(id) {
    const from = adminCameFrom();
    changeAdminScreen(() => {
      if (!setAdminTab("groups")) return;
      adminState.from = from;
      openAdminGroup(id);
    });
  }

  function setAdminTab(tab) {
    const next = ADMIN_TABS.includes(tab) ? tab : "todo";
    if (adminState.section && !leaveSectionOk()) return false;
    if (!adminMoving) adminScroll.length = 0; // a tab always opens at its top
    changeAdminScreen(() => {
      adminState.section = null;
      adminState.page = null;
      adminState.from = null;
      adminState.tab = next;
      document.getElementById("admin-shell").classList.remove("ag-detail-open");
      showAdminPanels();
    });
    if (adminState.stats && (next === "todo" || next === "orders")) loadAdminInbox();
    if (next === "groups") loadAdminGroups();
    return true;
  }

  function groupAvatar(g) {
    const initials = g.name.trim().split(/\s+/).slice(0, 2).map((s) => s[0]).join("").toLocaleUpperCase("vi");
    return `<span class="ag-avatar ag-a${g.id % 6}" aria-hidden="true">${escapeHtml(initials)}</span>`;
  }

  function groupTag(g, full = false) {
    const p = g.plan;
    if (!full && p.state === "free" && g.dup_name) return ""; // the row says "Trùng tên" instead (mockup)
    const left = daysBetweenIso(adminState.today || vnToday(), p.until) + 1;
    const label = p.state === "pro" ? (full ? `PRO đến ${viDate(p.until)}` : `PRO · ${dateShort(p.until)}`)
      : p.state === "trial" ? `Dùng thử · ${left} ngày` : p.state === "expired" ? `PRO hết ${dateShort(p.until)}` : "Miễn phí";
    return `<span class="ag-tag ag-${{ pro: "mint", trial: "lilac", expired: "warn", free: "grey" }[p.state]}">${escapeHtml(label)}</span>`;
  }

  async function loadAdminGroups(more = false) {
    const seq = ++adminState.groupSeq;
    const panel = document.getElementById("admin-groups-panel");
    if (!adminState.groups) panel.innerHTML = '<p class="ag-note" role="status">Đang tải nhóm…</p>';
    const offset = more ? adminState.groups?.items.length || 0 : 0;
    const params = new URLSearchParams({ q: adminState.groupQuery, filter: adminState.groupFilter, sort: adminState.groupSort, offset, limit: 50 });
    try {
      const result = await adminFetch(`/api/admin/groups?${params}`);
      if (seq !== adminState.groupSeq || !adminState.unlocked) return;
      if (more) result.items = [...adminState.groups.items, ...result.items];
      // On the phone the open group fills the screen: dropping it left a page with no way back.
      if (adminState.selectedGroup && !adminGroupOpen() && !result.items.some((g) => g.id === adminState.selectedGroup.id)) {
        adminState.detailSeq += 1;
        adminState.selectedGroup = null;
      }
      adminState.groups = result;
      renderAdminGroups();
      updateAdminHeading();
      // The desktop mockup always shows a selected group; phone opens only on a tap.
      if (matchMedia("(min-width: 769px)").matches && !adminState.selectedGroup && result.items.length) openAdminGroup(result.items[0].id, false);
    } catch (err) {
      if (seq === adminState.groupSeq && err.status !== 401) showAdminError(err.message);
    }
  }

  function renderAdminGroups() {
    const d = adminState.groups;
    if (!d) return;
    const chips = [["all", "Tất cả"], ["pro", "PRO"], ["trial", "Dùng thử"], ["new", "Mới"], ["sleeping", "Ngủ 30 ngày"]];
    const sortOptions = [["active", "Chơi gần nhất"], ["created", "Mới tạo"], ["members", "Thành viên"], ["sessions", "Buổi chơi"], ["name", "Tên nhóm"]];
    document.getElementById("admin-groups-panel").innerHTML = `
      <div class="ag-chips" aria-label="Lọc nhóm">${chips.map(([id, label]) => `<button type="button" class="ag-pill${adminState.groupFilter === id ? " is-on" : ""}" data-group-filter="${id}" aria-pressed="${adminState.groupFilter === id}">${label} ${d.counts[id]}</button>`).join("")}</div>
      <div class="ag-sort"><span>${d.total} nhóm${adminState.groupQuery ? ` khớp “${escapeHtml(adminState.groupQuery)}”` : ""}</span><select id="admin-group-sort" aria-label="Sắp xếp nhóm">${sortOptions.map(([v, t]) => `<option value="${v}"${adminState.groupSort === v ? " selected" : ""}>${t}</option>`).join("")}</select></div>
      <div class="ag-split"><div class="ag-directory-wrap"><div class="ag-directory ag-glass">
        <div class="ag-table-head"><span>Nhóm</span><span>Gói</span><span>Người</span><span>Buổi</span><button type="button" data-group-sort-active>Chơi gần nhất ▾</button><span>Tạo</span></div>
        ${d.items.map((g) => `<button type="button" class="ag-group-row${adminState.selectedGroup?.id === g.id ? " is-selected" : ""}" data-group-open="${g.id}" aria-label="Mở nhóm ${escapeHtml(g.name)} #${g.id}">
          <span class="ag-group-name">${groupAvatar(g)}<span class="ag-group-label"><b>${escapeHtml(g.name)} <small class="ag-desktop-id">#${g.id}</small></b><small class="ag-phone-meta">#${g.id} · ${g.members} người · ${g.sessions} buổi · tạo ${dateShort(g.created_at)}</small></span></span>
          <span class="ag-group-side"><span class="ag-tags">${groupTag(g)}${g.dup_name ? '<span class="ag-tag ag-warn">Trùng tên</span>' : ""}</span><small class="ag-phone-meta">${relativeDay(g.last_played).toLocaleLowerCase("vi")}</small></span>
          <span class="ag-cell">${g.members}</span><span class="ag-cell">${g.sessions}</span><span class="ag-cell">${relativeDay(g.last_played)}</span><span class="ag-cell ag-muted">${dateShort(g.created_at)}</span><span class="ag-chevron">›</span>
        </button>`).join("") || '<p class="ag-note ag-empty">Không tìm thấy nhóm nào.</p>'}
        ${d.items.length < d.total ? '<button type="button" class="ag-pill ag-more" data-group-more>Xem thêm</button>' : ""}
      </div><p class="ag-note ag-privacy">Danh sách chỉ có tên nhóm và con số. Không có tên thành viên, số điện thoại, số tài khoản hay mã mời.</p></div>
      <aside id="admin-group-detail" class="ag-detail ag-glass" aria-label="Chi tiết nhóm">${adminState.selectedGroup ? groupDetailHtml(adminState.selectedGroup) : '<p class="ag-note">Chọn một nhóm để xem.</p>'}</aside></div>`;
  }

  // Mẫu TN5: where the group came from + the owner's switch "Nhóm bạn mời" (Tiềm năng counts it apart).
  function groupSourceHtml(g) {
    const from = g.came_from === "owner" ? "Link mời của bạn"
      : g.came_from === "ref" || g.referred_by ? (g.referred_by ? `Link giới thiệu của nhóm “${escapeHtml(g.referred_by.name)}”` : "Link giới thiệu của nhóm khác")
      : g.came_from === "page" ? "Trang của một nhóm khác" : "Không rõ · tự tìm đến";
    const on = !!g.owner_invited;
    return `<h3 class="ag-section-title">Nguồn</h3><div class="ag-jobs">
      <div class="ag-job"><span class="ag-job-ico">${iconImg("send")}</span><span class="ag-job-text"><b>Nhóm bạn mời</b><small>${g.came_from === "owner" ? "Tạo từ link mời của bạn · app tự bật" : "Bật nếu bạn rủ nhóm này dùng"}</small></span>
        <button type="button" class="ag-switch${on ? " is-on" : ""}" role="switch" aria-checked="${on}" aria-label="Nhóm bạn mời" data-group-invited="${g.id}"></button></div>
      <div class="ag-job"><span class="ag-job-ico">${iconImg("pairs")}</span><span class="ag-job-text"><b>Đến từ</b><small>${from} · ${dateShort(g.created_at)}${g.referrals ? ` · đã giới thiệu ${g.referrals} nhóm` : ""}</small></span></div>
    </div>
    <p class="ag-job-foot">Nhóm bạn mời vẫn tính vào số nhóm đang dùng, nhưng không tính là nhóm tự đến. Bật cho nhóm bạn bè mà bạn rủ dùng, kể cả khi họ không dùng link mời.</p>`;
  }

  // Cứu nhóm mất máy Trưởng nhóm (api/routes_admin_leader): only when that phone never logged in.
  function groupLeaderHtml(g) {
    const s = g.leader_state;
    if (!s) return "";
    const l = s.leader;
    const now = l.phones ? `${l.phones} máy · ${l.logged_in ? "đã đăng nhập" : "chưa đăng nhập"}${l.since ? ` · vào ${dateShort(l.since)}` : ""}` : "Nhóm chưa có máy Trưởng nhóm";
    return `<h3 class="ag-section-title">Trưởng nhóm</h3><div class="ag-jobs">
      <div class="ag-job"><span class="ag-job-ico">${iconImg("crown")}</span><span class="ag-job-text"><b>Đang giữ quyền</b><small>${now}</small></span></div>
      ${s.people.map((p) => `<div class="ag-job ag-lead"><span class="ag-job-ico">${iconImg("foryou")}</span><span class="ag-job-text"><b>${escapeHtml(p.email || "Chưa rõ email")}</b><small>${escapeHtml(p.provider)} · Phó nhóm, ${p.phones} máy · tên đã duyệt</small></span>
        <button type="button" class="ag-pill ag-ghost" data-group-leader="${p.person}" data-login="${escapeHtml(`${p.provider} ${p.email || "(chưa rõ email)"}`)}">Trao quyền</button></div>`).join("")}
    </div>
    <p class="ag-job-foot">${s.why ? escapeHtml(s.why) : "Chỉ dùng khi nhóm mất máy Trưởng nhóm. So email với người nhờ bạn trước khi bấm. Mã chủ nhóm sẽ đổi, và nhóm thấy việc này trong Nhật ký sửa tiền."}</p>`;
  }

  async function giveGroupLeader(btn) {
    const g = adminState.selectedGroup;
    if (!g) return;
    const typed = prompt(`Trao Trưởng nhóm cho ${btn.dataset.login}?\nMáy Trưởng nhóm cũ thành Phó nhóm, mã chủ nhóm đổi mới.\n\nGõ đúng tên nhóm “${g.name}” để xác nhận.`);
    if (typed === null) return;
    if (typed.trim() !== g.name.trim()) return showAdminError("Tên xác nhận chưa khớp. Chưa đổi gì.");
    btn.disabled = true;
    try {
      const s = await adminFetch(`/api/admin/groups/${g.id}/leader`, { method: "POST", body: JSON.stringify({ person: btn.dataset.groupLeader, confirm_name: g.name }) });
      if (adminState.selectedGroup?.id === g.id) adminState.selectedGroup.leader_state = s;
      renderAdminGroups();
      showToast("Đã trao quyền Trưởng nhóm");
    } catch (err) {
      btn.disabled = false;
      if (err.status !== 401) showAdminError(err.message);
    }
  }

  function groupDetailHtml(g) {
    const facts = [["Chơi gần nhất", relativeDay(g.last_played), "phone"], ["Buổi chơi", g.sessions, "sessions"], ["Thành viên", g.members, "members"], ["Tạo ngày", dateShort(g.created_at), "phone"], ["Máy đang dùng", g.devices, "devices"], ["Đăng nhập", g.logins, "logins"]];
    const eventText = (e) => e.kind === "pro_trial" ? `Dùng thử ${Number(e.value) || 14} ngày`
      : e.kind === "pro_referral_reward" ? "Thưởng vì giới thiệu nhóm khác"
      : e.value === "off" ? "Tắt PRO (bấm ở trang quản trị)"
      : Number(e.value) < 30 ? `Tặng ${Number(e.value)} ngày` : `Bật tay +${Number(e.value)} ngày`;
    const events = (g.pro_events || []).map((e) => `<div class="ag-history-row"><span>${dateShort(e.at)} · ${eventText(e)}</span></div>`).join("");
    const history = events + (g.pro_history || []).map((r) => `<div class="ag-history-row"><span>${dateShort(r.created_at)} · ${escapeHtml(r.plan_label || `Gói ${r.days} ngày`)}<small>${r.status === "done" ? "Đã nhận" : r.status === "contacted" ? "Đang chờ tiền" : r.status === "rejected" ? "Đã bỏ qua" : "Chờ xử lý"} ${vnd(r.price)}${r.transfer_note ? ` · ND ${escapeHtml(r.transfer_note)}` : ""}</small></span><span class="ag-history-price">${vnd(r.price)}</span></div>`).join("");
    return `<button type="button" class="ag-back" data-group-back>‹ ${escapeHtml(adminBackLabel("Nhóm"))}</button>
      <div class="ag-detail-head">${groupAvatar(g)}<div><h2>${escapeHtml(g.name)} <small class="ag-desktop-id">#${g.id}</small></h2><span class="ag-phone-meta ag-detail-id">Nhóm #${g.id} · </span>${groupTag(g, true)}</div></div>
      <div class="ag-facts">${facts.map(([label, value, type]) => `<div class="ag-fact ag-fact-${type}"><small>${label}</small><b>${value}</b></div>`).join("")}</div>
      ${groupSourceHtml(g)}
      <h3 class="ag-section-title">Gói PRO</h3><div class="ag-pro-group"><div class="ag-button-grid">${[[30, "+ 1 tháng"], [365, "+ 1 năm"], [14, "Tặng 14 ngày"], [0, "Tắt PRO"]].filter(([n]) => n || ["pro", "trial"].includes(g.plan.state)).map(([n, label]) => `<button type="button" class="ag-pill ${n >= 30 ? "ag-primary" : n === 0 ? "ag-danger" : "ag-ghost"}" data-pro-activate="${n}" data-group-id="${g.id}" data-group-name="${escapeHtml(g.name)}">${label}</button>`).join("")}</div>
      <h3 class="ag-section-title ag-history-title">Lịch sử</h3><div class="ag-history">${history}${g.trial_until ? `<div class="ag-history-row"><span>Dùng thử đến ${viDate(g.trial_until)}</span></div>` : ""}${!history && !g.trial_until ? '<p class="ag-note">Chưa có lịch sử PRO.</p>' : ""}</div>
</div>
      ${groupLeaderHtml(g)}
      <h3 class="ag-section-title">Vùng cẩn thận</h3><div class="ag-danger-group"><button type="button" class="ag-pill ag-danger" data-group-delete="${g.id}">Xoá nhóm này…<span class="ag-chevron">›</span></button></div>`;
  }

  async function openAdminGroup(id, push = true) {
    const seq = ++adminState.detailSeq;
    if (push) {
      document.activeElement?.blur?.(); // the search box: put the keyboard away
      changeAdminScreen(() => document.getElementById("admin-shell").classList.add("ag-detail-open"));
    }
    const detail = document.getElementById("admin-group-detail");
    if (detail) detail.innerHTML = '<p class="ag-note" role="status">Đang tải nhóm…</p>';
    try {
      const [g, leader] = await Promise.all([
        adminFetch(`/api/admin/groups/${Number(id)}`),
        adminFetch(`/api/admin/groups/${Number(id)}/leader`).catch(() => null),
      ]);
      if (seq !== adminState.detailSeq || !adminState.unlocked) return;
      g.leader_state = leader;
      adminState.selectedGroup = g;
      renderAdminGroups();
    } catch (err) {
      if (seq === adminState.detailSeq) {
        closeAdminGroup();
        if (err.status !== 401) showAdminError(err.message);
      }
    }
  }

  async function loadAdminOverview() {
    try {
      const data = await adminFetch("/api/admin/overview");
      if (!adminState.unlocked) return;
      adminState.overview = data;
      renderTodoPanel();
    } catch (err) { if (err.status !== 401) showAdminError(err.message); }
  }

  function overviewHtml() {
    const d = adminState.overview;
    if (!d) return '<p class="ag-note" role="status">Đang tải số liệu tháng…</p>';
    const delta = d.active_groups_7d - d.active_groups_previous_7d;
    const labels = { shuttle: "Kho cầu", advisor: "Tư vấn", affiliate: "Sản phẩm" };
    const tiles = [["Nhóm chơi 7 ngày", d.active_groups_7d, `${delta > 0 ? "+" : ""}${delta} so với tuần trước`],
      ["Nhóm mới", d.new_groups_month, `${d.new_groups_referred_month} từ link giới thiệu`],
      ["Tiền PRO đã nhận", d.pro_received_month >= 1000 ? `${Math.round(d.pro_received_month / 1000)}k` : vnd(d.pro_received_month), `${d.pro_groups_active} nhóm đang PRO`],
      ["Bấm link tiếp thị", d.affiliate_clicks_month, d.affiliate_sources.map((s) => `${labels[s.source] || s.source} ${s.count}`).join(" · ") || "Chưa có lượt bấm"]];
    return `<h3 class="ag-section-title">Tháng ${Number(d.month.slice(5))}</h3><div class="ag-kpis">${tiles.map(([label, value, note]) => `<div class="ag-kpi ag-glass"><small>${label}</small><b>${value}</b><em>${note}</em></div>`).join("")}</div>`;
  }

  // ---------- Đợt 6.2 / 6.4: Việc cần làm + Đơn và tiền ----------
  // One load fills both tabs: PRO / tournament requests, ad orders, tube deliveries and Tìm kèo
  // reports. Every action reloads it, so a handled job leaves the list without a page reload.

  const ORDER_STAGES = { new: "Mới", contacted: "Đang chờ tiền", paid: "Đã nhận tiền", running: "Đang chạy", rejected: "Bỏ qua" };
  const ORDER_KINDS = { pro: "PRO", ad: "Quảng cáo", tour: "Mở khóa giải" };
  const KEO_REASONS = { spam: "spam", fake: "tin giả", rude: "thô lỗ", other: "khác" };
  const PAY_REPORT_REASONS = { wrong_account: "STK không phải người nhận", unknown: "không ở trong nhóm", scam: "nghi lừa đảo", other: "khác" };

  function viDate(iso) {
    const [y, m, d] = String(iso || "").split("-");
    return y && m && d ? `${d}/${m}/${y}` : String(iso || "");
  }

  async function loadAdminInbox() {
    const seq = (adminState.inboxSeq = (adminState.inboxSeq || 0) + 1);
    try {
      loadChallengesAdmin();
      loadGroupBuyAdmin();
      loadCourtsAdmin();
      loadShopsAdmin();
      loadPartnersAdmin();
      loadCompanyAdmin();
      const [pro, ads, redemptions, keo, payReports, league, support, dataReq] = await Promise.all([
        adminFetch("/api/admin/pro"),
        adminFetch("/api/admin/ad-requests"),
        adminFetch("/api/admin/redemptions").catch(() => []),
        adminFetch("/api/admin/keo-reports").catch(() => ({ items: [] })),
        adminFetch("/api/admin/pay-reports").catch(() => ({ items: [] })),
        adminFetch("/api/admin/league-awards").catch(() => ({ months: [] })),
        adminFetch("/api/admin/support").catch(() => adminState.support || null),
        adminFetch("/api/admin/data-requests").catch(() => adminState.dataReq || null),
      ]);
      if (seq !== adminState.inboxSeq) return; // a newer load is on its way
      Object.assign(adminState, { pro, adRequests: ads, redemptions: Array.isArray(redemptions) ? redemptions : [], keo, payReports, league, support, dataReq });
      renderInbox();
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
  }

  function renderInbox() {
    renderAdminBadge();
    renderTodoPanel();
    renderOrdersPanel();
    if (adminState.stats) renderAdminStats(adminState.stats);
  }

  function adminOrders() {
    const orders = [];
    (adminState.pro?.requests || []).forEach((r) => {
      const kind = r.tour ? "tour" : "pro";
      const running = r.status === "done" && (kind === "tour" ? Boolean(r.tour?.unlocked && !r.tour?.missing) : Boolean(r.group_is_pro));
      orders.push({ kind, r, running, at: r.created_at || "" });
    });
    (adminState.adRequests?.items || []).forEach((r) => orders.push({ kind: "ad", r, running: Boolean(r.running), at: r.created_at || "" }));
    return orders.sort((a, b) => (a.at < b.at ? 1 : a.at > b.at ? -1 : 0));
  }

  function orderStage(o) {
    if (o.r.status === "done") return o.running ? "running" : "paid";
    return o.r.status;
  }

  function isOpenOrder(o) {
    return o.r.status === "new" || o.r.status === "contacted";
  }

  function adPackageDays(r) {
    const pkg = (adminState.config?.advertise?.packages || []).find((p) => p.id === r.package_id);
    if (pkg && Number(pkg.days) > 0) return Number(pkg.days);
    const m = String(r.package_label || "").match(/(\d+)\s*ngày/i);
    return m ? Number(m[1]) : 30;
  }

  function contactLinks(contact) {
    const digits = String(contact || "").replace(/[^\d+]/g, "");
    const zalo = /^(\+?84|0)\d{8,10}$/.test(digits) ? `https://zalo.me/${digits.replace(/^\+?84/, "0")}` : "";
    return `${zalo ? ` · <a href="${zalo}" target="_blank" rel="noopener noreferrer">Mở Zalo</a>` : ""}${
      digits.length >= 9 ? ` · <a href="tel:${escapeHtml(digits)}">Gọi</a>` : ""
    }`;
  }

  function plainAdminText(value) {
    return String(value || "").replace(/✅/gu, "✓").replace(/[\p{Extended_Pictographic}\uFE0F\u200D]/gu, "").trim();
  }

  function orderCardHtml(o, compact = false) {
    const r = o.r;
    const open = isOpenOrder(o);
    const group = o.kind === "ad" ? r.shop_name : r.group_name;
    const plan = o.kind === "ad" ? `Quảng cáo ${r.package_label || `${adPackageDays(r)} ngày`}` : r.plan_label || "PRO";
    const attrs = o.kind === "ad" ? `data-ad-paid="${r.id}"`
      : o.kind === "tour" ? `data-tour-unlock="${r.tour.id}" data-tour-title="${escapeHtml(r.tour.title || "")}" data-request-id="${r.id}" data-price="${r.price}" data-note="${escapeHtml(r.transfer_note || "")}"`
      : `data-pro-activate="${Number(r.days) || 30}" data-group-id="${r.group_id}" data-request-id="${r.id}" data-group-name="${escapeHtml(group || "")}" data-price="${r.price}" data-note="${escapeHtml(r.transfer_note || "")}"`;
    const canActivate = open && (o.kind !== "tour" || (!r.tour.missing && !r.tour.unlocked));
    const contact = contactLinks(r.contact).replace("Mở Zalo", "Nhắn Zalo");
    const note = o.kind === "ad" ? `Đang chờ tiền · ${relativeTime(r.created_at)}`
      : `ND chuyển khoản: <strong>${escapeHtml(r.transfer_note || "")}</strong> · ${relativeTime(r.created_at)}`;
    const status = r.status === "contacted" ? "Đang chờ tiền" : plainAdminText(ORDER_STAGES[orderStage(o)] || r.status);
    const statusButtons = ["contacted", "rejected", "new"].filter((v) => v !== r.status && (v !== "new" || r.status !== "done"))
      .map((v) => `<button type="button" class="ag-pill ag-ghost" data-order-status="${v}" data-order-kind="${o.kind}" data-order-id="${r.id}">${v === "contacted" ? "Chưa thấy" : v === "rejected" ? "Bỏ qua" : "Mở lại"}</button>`).join("");
    return `<article class="ag-todo ag-glass"><div class="ag-todo-top"><span class="ag-icon-box ag-${o.kind === "ad" ? "pink" : "warn"}">${iconImg(o.kind === "ad" ? "megaphone" : o.kind === "tour" ? "cup" : "medal")}</span><div class="ag-todo-title"><b>${escapeHtml(group || "(nhóm)")} · ${escapeHtml(plan)}</b><span>${note}</span>${r.status === "contacted" ? '<span class="ag-waiting">Đang chờ tiền</span>' : ""}</div><strong class="ag-money">${vnd(r.price || 0)}</strong></div>
      <div class="ag-todo-actions">${o.kind === "ad" && contact ? `<span class="ag-contact">${contact}</span>` : ""}${canActivate ? `<button type="button" class="ag-pill ag-primary" ${attrs}>✓ Đã nhận tiền</button>` : `<span class="ag-note">${status}</span>`}${compact && o.kind !== "ad" && r.status === "new" ? `<button type="button" class="ag-pill ag-ghost" data-order-status="contacted" data-order-kind="${o.kind}" data-order-id="${r.id}">Chưa thấy</button>` : ""}</div>
      ${compact ? "" : `<div class="ag-order-meta"><span>${status} · #${r.id}</span>${r.contact ? `<p>${escapeHtml(r.contact)}${o.kind !== "ad" ? contact : ""}</p>` : ""}${r.message ? `<p>${escapeHtml(r.message)}</p>` : ""}${o.kind === "tour" ? `<p>${r.tour.missing ? "Giải đã bị xóa" : escapeHtml(r.tour.title || "")}</p>` : ""}${o.kind === "ad" ? `<p>ND chuyển khoản: ${escapeHtml((adminState.config?.advertise?.note_prefix || "QC SmashPay") + " " + r.id)}</p>${r.sponsor_until ? `<p>Banner đến ${viDate(r.sponsor_until)}</p>` : ""}` : ""}<div class="ag-todo-actions">${statusButtons}</div></div>`}</article>`;
  }

  function redemptionCardsHtml(rows) {
    const label = { pending: "⏳ Chờ giao", delivered: "✅ Đã giao", cancelled: "Đã hủy", declined: "Không giao" };
    return `<div class="admin-ads-list">${
      rows
        .map(
          (r) => `
        <div class="admin-ads-card ${r.status === "pending" ? "is-new" : "is-done"}">
          <div class="admin-ads-head">
            <strong>📦 ${escapeHtml(r.group_name || `Nhóm #${r.group_id}`)}</strong>
            <span>${label[r.status] || escapeHtml(r.status)}</span>
          </div>
          <p class="admin-ads-meta">Ống ${Number(r.tube)} quả (${Number(r.cost)} điểm) · 🕒 ${escapeHtml(r.created_at || "")}${r.closed_at ? ` → ${escapeHtml(r.closed_at)}` : ""}</p>
          ${
            r.status === "pending"
              ? `<p class="admin-ads-meta">${escapeHtml(r.recipient)} · ${escapeHtml(r.phone)}${contactLinks(r.phone)}<br>${escapeHtml(r.address)}${
                  r.note ? `<br><em>${escapeHtml(r.note)}</em>` : ""
                }</p>
              <div class="admin-ads-actions">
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

  function keoReportCardsHtml(items) {
    const hideAt = Number(adminState.keo?.hide_at) || 3;
    return `<div class="admin-ads-list">${items
      .map(
        (k) => `
        <div class="admin-ads-card is-new">
          <div class="admin-ads-head">
            <strong>🚩 ${escapeHtml(k.title || "Lịch đánh")} · ${escapeHtml(k.group_name || "")}</strong>
            <span>${!k.listed ? "Đã gỡ khỏi Tìm kèo" : k.hidden ? "🙈 Đang tự ẩn" : "Đang hiện"}</span>
          </div>
          <p class="admin-ads-meta">${Number(k.reports)} người báo trong 30 ngày (${Object.entries(k.reasons || {})
            .map(([r, n]) => `${escapeHtml(KEO_REASONS[r] || r)} ${Number(n)}`)
            .join(", ")}) · tin tự ẩn khi ${hideAt} người báo</p>
          <p class="admin-ads-meta">🕒 ${escapeHtml(k.starts_at || "")}${k.venue ? ` · 📍 ${escapeHtml(k.venue)}` : ""}</p>
          <div class="admin-ads-actions">
            ${k.listed ? `<button type="button" class="btn btn-primary btn-xs" data-keo-act="unlist" data-keo-id="${Number(k.signup_id)}">Gỡ khỏi Tìm kèo</button>` : ""}
            <button type="button" class="btn btn-ghost btn-xs" data-keo-act="dismiss" data-keo-id="${Number(k.signup_id)}">Tin ổn · bỏ qua báo cáo</button>
          </div>
        </div>`
      )
      .join("")}</div>`;
  }

  // Trang trả tiền bị báo cáo (12/2026): one row per group (17/12/2026, owner approved mockup n1).
  // Tapping the row opens the group, where "Xoá nhóm này…" is, for a group made up to collect money.
  function payReportCardsHtml(items) {
    return `<div class="ag-jobs">${items
      .map((g) => {
        const [y, m] = String(g.since || "").split("-");
        const reasons = Object.entries(g.reasons || {})
          .map(([r, n]) => `${PAY_REPORT_REASONS[r] || r}${Number(n) > 1 ? ` ${Number(n)}` : ""}`)
          .join(", ");
        return `
        <div class="ag-job">
          <button type="button" class="ag-job-main" data-pay-report-open="${Number(g.group_id)}">
            ${groupAvatar({ name: g.group_name || "Nhóm", id: Number(g.group_id) || 0 })}
            <span class="ag-job-text"><b>${escapeHtml(g.group_name || `Nhóm #${g.group_id}`)}</b>
              <small>${Number(g.reports)} người báo · ${escapeHtml(reasons)} · ${escapeHtml(dateShort(g.last_at))}</small>
              <small>Dùng từ ${y && m ? `${Number(m)}/${y}` : "?"} · ${Number(g.sessions) || 0} buổi${g.new ? " · nhóm mới" : ""}</small></span>
          </button>
          <button type="button" class="ag-job-pill" data-pay-report-dismiss="${Number(g.group_id)}">Nhóm ổn</button>
        </div>`;
      })
      .join("")}</div>
      <p class="ag-job-foot">Nhóm lập ra để lừa thu tiền: bấm vào nhóm → "Xoá nhóm này…".</p>`;
  }

  // Setup still missing in the config. The affiliate one is a money leak, so it counts as a job.
  // Each is one row: a short title, one line of why, a chevron (17/12/2026, mockup n1).
  function adminSetupTodos(cfg) {
    const items = [];
    const affs = Array.isArray(cfg.affiliates) ? cfg.affiliates : [];
    const notAffiliate = affs.filter((a) => a.enabled && a.url && affiliateLinkHint(a.url).level === "warn").length;
    if (notAffiliate)
      items.push({
        urgent: true,
        target: "admin-sec-affiliates",
        icon: "gift",
        tone: "amber",
        title: `${notAffiliate} thẻ sản phẩm chưa có hoa hồng`,
        sub: "Đang là link tìm kiếm thường · đổi sang link tiếp thị của bạn",
      });
    const tt = adminState.stats?.config_status?.tiktok_links;
    const ttDue = Number(tt?.manual_due || 0);
    const ttQueue = Number(tt?.queue || 0);
    if (ttQueue)
      items.push({
        urgent: Boolean(cfg.features?.tiktok_shop),
        target: "admin-sec-tiktok",
        icon: "shop",
        tone: "mint",
        short: "TikTok Shop",
        title: `${ttQueue} shop TikTok chờ bạn xem`,
        sub: "App đã kiểm mẫu và giá · bạn chỉ trả lời tin hay không",
      });
    if (ttDue && cfg.features?.tiktok_shop)
      items.push({
        urgent: true,
        target: "admin-sec-tiktok",
        icon: "clock",
        tone: "amber",
        title: `${ttDue} link TikTok Shop sắp hết / đã hết hạn`,
        sub: "Link dán tay không tự làm mới · dán link sản phẩm TikTok để app tự làm mới",
      });
    if (!(cfg.advisor || {}).link_template)
      items.push({ target: "admin-f-advisor-link_template", icon: "racket", short: "Tư vấn", title: "Tư vấn chưa có mẫu link tiếp thị", sub: "Link mua trong Tư vấn và trang /vot-cau-long chưa có hoa hồng" });
    if (!(cfg.site || {}).google_verification)
      items.push({ target: "admin-f-site-google_verification", icon: "chart", short: "Google", title: "Chưa xác minh Google Search Console", sub: "Để Google tìm thấy trang và đọc sitemap" });
    if (!(cfg.social || {}).tiktok_url)
      items.push({ target: "admin-f-social-tiktok_url", icon: "megaphone", short: "kênh TikTok", title: "Chưa có link kênh TikTok", sub: "Hiện ở chân trang và Góc tập luyện" });
    if (!(cfg.bank_offer || {}).url)
      items.push({ target: "admin-f-bank_offer-url", icon: "bank", short: "link ngân hàng", title: "Chưa có link mở tài khoản ngân hàng", sub: "Thẻ giới thiệu hiện khi thành viên chưa có số tài khoản" });
    return items;
  }

  function adminTodoParts() {
    const setup = adminState.config ? adminSetupTodos(adminState.config) : [];
    const orders = adminOrders().filter(isOpenOrder);
    const tubes = (adminState.redemptions || []).filter((r) => r.status === "pending");
    const leagueMonths = (adminState.league?.months || []).filter((m) => m.pending);
    const reports = adminState.keo?.items || [];
    const payReports = adminState.payReports?.items || [];
    const urgent = setup.filter((t) => t.urgent);
    const chReview = (adminState.challenges?.challenges || []).reduce((n, c) => n + (c.review || []).length, 0);
    return {
      orders,
      tubes,
      leagueMonths,
      reports,
      payReports,
      urgent,
      later: setup.filter((t) => !t.urgent),
      count: orders.length + tubes.length + leagueMonths.length + reports.length + payReports.length + urgent.length + chReview + Number(adminState.support?.waiting || 0) + Number(adminState.dataReq?.waiting || 0),
    };
  }

  function renderAdminBadge() {
    const badge = document.getElementById("admin-todo-badge");
    if (!badge || !adminState.pro) return;
    const n = adminTodoParts().count;
    badge.textContent = String(n);
    badge.classList.toggle("hidden", !n);
  }

  function todoRowHtml(t) {
    return `<button type="button" class="ag-job ag-job-main" data-admin-jump="${t.target}">
      <span class="ag-job-ico is-${t.tone || "grey"}">${iconImg(t.icon || "shield")}</span>
      <span class="ag-job-text"><b>${escapeHtml(t.title)}</b><small>${escapeHtml(t.sub)}</small></span>
      <span class="ag-job-chev" aria-hidden="true">›</span></button>`;
  }

  function todoListHtml(items) {
    return `<div class="ag-jobs">${items.map(todoRowHtml).join("")}</div>`;
  }

  // "Khi rảnh" is one row; it opens in place to the jobs inside.
  function laterJobsHtml(items) {
    const names = items.map((t) => t.short).filter(Boolean).join(", ");
    return `<details class="ag-jobs ag-later-jobs"><summary class="ag-job ag-job-main">
      <span class="ag-job-ico is-grey">${iconImg("clock")}</span>
      <span class="ag-job-text"><b>Khi rảnh · ${items.length} việc</b><small>${escapeHtml(names)}</small></span>
      <span class="ag-job-chev" aria-hidden="true">›</span></summary>${items.map(todoRowHtml).join("")}</details>`;
  }

  function openAdminPage(id) {
    if (!ADMIN_PAGES[id]) return;
    changeAdminScreen(() => drawAdminPage(id));
  }

  function drawAdminPage(id) {
    adminState.page = id;
    adminState.tubeOpen = 0;
    if (id === "usage") loadFeatureUsage();
    if (id === "support") {
      adminState.spTab = "open";
      adminState.spOpen = Number(adminState.support?.items.find((t) => t.status === "open")?.id || 0);
      adminState.spCompose = null;
      loadSupportAdmin();
    }
    if (id === "data") {
      adminState.dataOpen = Number(adminState.dataReq?.items.find((r) => r.status !== "done")?.id || 0);
      loadDataAdmin();
    }
    if (id === "potential") {
      try { localStorage.setItem(PT_SEEN, "1"); } catch (_) {}
      if (!adminState.potential) loadPotential();
    }
    if (id === "challenge") {
      adminState.challengeNew = false;
      loadChallengesAdmin();
    }
    if (id === "groupbuy") {
      adminState.roundNew = false;
      adminState.roundExtra = false;
      adminState.gbOpen = 0;
      loadGroupBuyAdmin();
    }
    if (id === "market") loadMarketAdmin();
    if (id === "courts") {
      adminState.courtNew = false;
      adminState.courtEdit = 0;
      adminState.courtOpen = 0;
      loadCourtsAdmin();
    }
    if (id === "company") {
      adminState.coOpen = 0;
      loadCompanyAdmin();
    }
    if (id === "partners" || id === "pages") {
      adminState.ptRotate = false;
      adminState.ptNew = false;
      adminState.pgNew = "";
      adminState.pgEdit = 0;
      loadPartnersAdmin();
      loadCourtPhotosAdmin();
    }
    if (id === "courtphotos") {
      adminState.cphActive = 0;
      loadCourtPhotosAdmin();
    }
    if (id === "shops") {
      adminState.shopNew = false;
      adminState.shopEdit = 0;
      adminState.shopOpen = 0;
      loadShopsAdmin();
    }
    renderAdminPage();
  }

  function closeAdminPage() {
    if (["pages", "courtphotos"].includes(adminState.page)) return openAdminPage("partners");
    if (adminState.page === "consents") return openAdminPage("data");
    changeAdminScreen(() => {
      adminState.page = null;
      renderAdminPage();
    });
  }

  function renderAdminPage() {
    if (adminState.tab === "todo") renderTodoPanel();
    else if (adminState.tab === "stats" && adminState.stats) renderAdminStats(adminState.stats);
    updateAdminHeading();
  }

  // ---------- Tiềm năng (20/12/2026, mẫu TN1–TN3 bản 2): standard early-product numbers, per group ----------
  const PT_SOURCES = [
    ["owner", "Bạn mời", "Link mời của bạn, hoặc bạn đánh dấu", "s-moi"],
    ["ref", "Nhóm khác giới thiệu", "Link giới thiệu, ảnh tổng kết buổi", "s-gt"],
    ["page", "Thấy ở trang nhóm khác", "Trang trả tiền, ghi tên, giải đấu", "s-tr"],
    ["direct", "Tự tìm đến", "Google, TikTok, người quen kể", "s-tu"],
  ];
  const PT_BENEFITS = { split: "Chia tiền nhanh", ask: "Đỡ ngại đòi tiền", signup: "Ghi tên, chống bùng kèo", fund: "Quỹ nhóm", stock: "Kho cầu", rank: "Xếp hạng, chia cặp", other: "Phần khác" };
  const PT_STATE = { early: "Chưa đủ để kết luận", good: "Có dấu hiệu tiềm năng", notyet: "Chưa đạt mốc" };
  const PT_SEEN = "smashpay.potentialSeen";

  async function loadPotential() {
    adminState.potentialLoading = true;
    try {
      adminState.potential = await adminFetch(`/api/admin/potential?mine=${adminState.potentialMine ? 1 : 0}`);
      adminState.potentialFailed = false;
    } catch (err) {
      adminState.potentialFailed = true;
      if (err.status !== 401) showAdminError(err.message);
    }
    adminState.potentialLoading = false;
    if (adminState.tab === "stats") renderAdminPage();
  }

  // The row's line in Số liệu: the verdict of the page, from the "all groups" numbers.
  function potentialLine() {
    const d = adminState.potential;
    if (!d || adminState.potentialMine) return "Nhóm còn dùng, nhóm tự đến, câu hỏi cho trưởng nhóm";
    return `${d.verdict.active}/${d.verdict.goal} nhóm · ${PT_STATE[d.verdict.state].toLocaleLowerCase("vi")}`;
  }

  function ptPct(cell) {
    return cell && cell.pct != null ? `${cell.pct}%` : "–";
  }

  function ptDm(iso) {
    const p = String(iso || "").slice(0, 10).split("-");
    return p.length === 3 ? `${Number(p[2])}/${Number(p[1])}` : "";
  }

  function ptChecksHtml(d) {
    const v = d.verdict;
    const r = d.cohorts.avg[d.goals.retain_week];
    const s = d.sources;
    const g = d.growth;
    const p = d.survey;
    const cls = { ok: "", bad: "x", warn: "w", none: "g", off: "g" };
    const li = (key, text, note) => `<li class="${cls[v.checks[key]]}">${text}<small>${note}</small></li>`;
    return [
      v.checks.retain === "none"
        ? li("retain", `Giữ chân tuần ${d.goals.retain_week}: chưa có nhóm nào đủ ${d.goals.retain_week} tuần`, `mốc ${d.goals.retain}%`)
        : li("retain", `Giữ chân tuần ${d.goals.retain_week}: ${r.pct}% nhóm còn chơi`, `mốc ${d.goals.retain}% · ${r.eligible} nhóm đủ ${d.goals.retain_week} tuần`),
      v.checks.organic === "none"
        ? li("organic", "Không do bạn mời: chưa có nhóm mới trong 30 ngày", "mốc 1/3")
        : li("organic", `Không do bạn mời: ${s.not_invited_pct}% nhóm mới`, "mốc 1/3 · 30 ngày qua"),
      v.checks.growth === "none"
        ? li("growth", "Tăng đều: chưa đủ 4 tuần số liệu", "mốc 4/4 tuần")
        : li("growth", `Tăng đều: ${g.rises} trong 4 tuần gần nhất`, "mốc 4/4 tuần"),
      v.checks.pmf === "none"
        ? li("pmf", "“Rất thất vọng” nếu mất app: chưa ai trả lời", `mốc ${d.goals.pmf}% · cần ${d.goals.pmf_min} câu trả lời`)
        : li("pmf", `“Rất thất vọng” nếu mất app: ${p.very_pct}%`, `mốc ${d.goals.pmf}% · ${p.counted < d.goals.pmf_min ? `mới ${p.counted}/${d.goals.pmf_min} câu trả lời` : `${p.counted} câu trả lời`}`),
      li("pay", "Có trả tiền không", "đo sau khi đăng ký hộ kinh doanh và bật dùng thử PRO"),
    ].join("");
  }

  function ptChartHtml(rows) {
    const top = Math.max(4, ...rows.map((r) => r.total)) * 1.16;
    const cols = rows
      .map((r, i) => {
        const segs = PT_SOURCES.filter(([k]) => r[k])
          .map(([k, , , c]) => `<i class="${c}" style="height:${((r[k] / top) * 100).toFixed(1)}%"></i>`)
          .join("");
        return `<div class="ag-pt-col${i === rows.length - 1 ? " is-now" : ""}">${segs}<b style="bottom:calc(${((r.total / top) * 100).toFixed(1)}% + 3px)">${r.total}</b></div>`;
      })
      .join("");
    const x = rows.map((r) => `<span><b>${ptDm(r.start)}</b></span>`).join("");
    const leg = PT_SOURCES.map(([, label, , c]) => `<span><i class="${c}"></i>${label}</span>`).join("");
    return `<div class="ag-pt-chart">${cols}</div><div class="ag-pt-x">${x}</div><div class="ag-pt-legend">${leg}</div>`;
  }

  function ptCurveHtml(avg) {
    const X = (w) => 40 + w * 34;
    const Y = (pct) => 18 + (100 - pct) * 1.06;
    const pts = avg.map((c, w) => (c ? [X(w), Y(c.pct), c.pct, w] : null)).filter(Boolean);
    if (!pts.length) return "";
    const line = pts.map(([x, y]) => `${x},${y.toFixed(1)}`).join(" ");
    const area = `M${pts[0][0]},${Y(0).toFixed(1)} L${pts.map(([x, y]) => `${x},${y.toFixed(1)}`).join(" L")} L${pts[pts.length - 1][0]},${Y(0).toFixed(1)} Z`;
    const grid = [0, 50, 100].map((v) => `<line x1="40" x2="312" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="g"/><text x="32" y="${(Y(v) + 4).toFixed(1)}" class="yl">${v}%</text>`).join("");
    const goal = `<line x1="40" x2="312" y1="${Y(40).toFixed(1)}" y2="${Y(40).toFixed(1)}" class="goal"/><text x="44" y="${(Y(40) + 13).toFixed(1)}" class="gl">mốc 40%</text>`;
    const big = (w) => w === 0 || w === 4 || w === 8;
    const dots = pts.map(([x, y, , w]) => `<circle cx="${x}" cy="${y.toFixed(1)}" r="${big(w) ? 4.2 : 3}" class="${big(w) ? "big" : "d"}"/>`).join("");
    const labels = pts.filter(([, , , w]) => w === 4 || w === 8).map(([x, y, pct]) => `<text x="${x}" y="${(y - 10).toFixed(1)}" class="vl">${pct}%</text>`).join("");
    const xl = Array.from({ length: 9 }, (_, w) => `<text x="${X(w)}" y="146" class="xl">${w}</text>`).join("");
    return `<svg class="ag-pt-curve" viewBox="0 0 330 156" role="img" aria-label="Phần trăm nhóm còn chơi theo tuần">${grid}<path d="${area}" class="a"/>${goal}<polyline points="${line}" class="l"/>${dots}${labels}${xl}</svg>
      <p class="ag-pt-xcap">Tuần thứ mấy sau tuần có buổi đầu</p>`;
  }

  function ptCellHtml(c) {
    if (!c) return "<i></i>";
    const a = 0.12 + (0.78 * c.pct) / 100;
    return `<i style="background:rgba(25,214,174,${a.toFixed(2)})" title="${c.active}/${c.eligible} nhóm">${c.pct}</i>`;
  }

  function ptCohortHtml(coh) {
    const head = `<div class="ag-pt-row h"><span>Bắt đầu</span><span>Nhóm</span>${Array.from({ length: 9 }, (_, k) => `<span>${k}</span>`).join("")}</div>`;
    const avg = `<div class="ag-pt-row avg"><span>Tất cả</span><span class="n">${coh.groups}</span>${coh.avg.map(ptCellHtml).join("")}</div>`;
    const rows = coh.rows.map((r) => `<div class="ag-pt-row"><span>${ptDm(r.start)}</span><span class="n">${r.groups}</span>${r.cells.map(ptCellHtml).join("")}</div>`).join("");
    return `<div class="ag-pt-coh"><div class="ag-pt-cap">Tuần thứ mấy sau tuần có buổi đầu →</div>${head}${avg}${rows}</div>`;
  }

  function ptAnswerHtml(label, pct, n, mark) {
    return `<div class="ag-pt-ans"><span>${label}</span><span class="ag-pt-bar${mark ? "" : " dim"}"><i style="width:${pct || 0}%"></i>${mark ? '<span class="ag-pt-mark" style="left:40%"><small>mốc 40%</small></span>' : ""}</span><em>${pct == null ? "–" : `${pct}%`} · ${n}</em></div>`;
  }

  function potentialPageHtml() {
    const d = adminState.potential;
    const chips = `<div class="ag-chips"><button type="button" class="ag-pill${adminState.potentialMine ? "" : " is-on"}" data-pt-mine="0">Tất cả nhóm</button><button type="button" class="ag-pill${adminState.potentialMine ? " is-on" : ""}" data-pt-mine="1">Bỏ nhóm bạn mời</button></div>`;
    if (!d) return `<div class="ag-subpage">${chips}<p class="ag-note">${adminState.potentialFailed ? "Chưa tải được số liệu." : "Đang tải…"}</p></div>`;
    const v = d.verdict;
    const g = d.growth;
    const coh = d.cohorts;
    const s = d.sources;
    const a = d.activation;
    const e = d.engagement;
    const p = d.survey;
    const sub = v.state === "early" ? `${v.active} nhóm đang dùng · cần khoảng ${v.goal} nhóm để tin con số`
      : v.state === "good" ? `${v.active} nhóm đang dùng · đạt mọi mốc bạn đặt` : `${v.active} nhóm đang dùng · còn mốc chưa đạt`;
    const delta = g.delta > 0 ? `+${g.delta} so 7 ngày trước` : g.delta < 0 ? `−${-g.delta} so 7 ngày trước` : "bằng 7 ngày trước";
    const srcRows = PT_SOURCES.map(([k, label, note, c]) => {
      const n = s.counts[k];
      return `<div class="ag-job"><span class="ag-pt-src ${c}"></span><span class="ag-job-text"><b>${label}</b><small>${note}</small></span><span class="ag-num">${n}<small>${s.total ? `${Math.round((n * 100) / s.total)}%` : "–"}</small></span></div>`;
    }).join("");
    const benefits = p.benefits.map((b, i) => (i ? `${PT_BENEFITS[b.key]} (${b.n})` : `<b>${PT_BENEFITS[b.key]}</b> (${b.n})`)).join(" · ");
    return `<div class="ag-subpage ag-pt">
      ${chips}
      <div class="ag-jobs">
        <div class="ag-pt-head"><span class="ag-job-ico ag-pt-${v.state}">${iconImg("sprout")}</span><span><b>${PT_STATE[v.state]}</b><small>${sub}</small></span></div>
        <div class="ag-pt-prog"><i class="ag-use"><i style="width:${Math.min(100, Math.round((v.active * 100) / v.goal))}%"></i></i><span><em>${v.active} nhóm</em><em>mốc ${v.goal}</em></span></div>
        <ul class="ag-checks">${ptChecksHtml(d)}</ul>
      </div>
      <h3 class="ag-section-title">Nhóm đang dùng mỗi tuần</h3>
      <div class="ag-jobs">
        <div class="ag-pt-big"><b>${g.last}</b><span>nhóm 7 ngày qua</span><em class="${g.delta < 0 ? "dn" : ""}">${delta}</em></div>
        <p class="ag-pt-trend">${g.rate != null ? `4 tuần gần nhất: trung bình ${g.rate >= 0 ? "+" : "−"}${Math.abs(g.rate)}% mỗi tuần` : "Chưa đủ 4 tuần số liệu để tính mức tăng"}</p>
        ${ptChartHtml(d.weekly)}
      </div>
      <p class="ag-job-foot">Nhóm đang dùng = trong 7 ngày có ít nhất một buổi từ 2 người trở lên có ghi tiền. Mỗi cột là 7 ngày, cột cuối là 7 ngày qua.</p>
      <h3 class="ag-section-title">Giữ chân</h3>
      <div class="ag-jobs">
        ${coh.rows.length ? `<div class="ag-pt-sum"><div><small>Tuần 4 còn chơi</small><b>${ptPct(coh.avg[4])}</b></div><div><small>Tuần 8 còn chơi</small><b>${ptPct(coh.avg[8])}</b></div></div>
        ${ptCurveHtml(coh.avg)}
        <details class="ag-pt-fold" open><summary class="ag-job"><span class="ag-job-text"><b>Theo từng đợt bắt đầu</b><small>Nhóm có buổi đầu cùng tuần là một đợt</small></span><span class="ag-job-chev ag-pt-down" aria-hidden="true">›</span></summary>
        ${ptCohortHtml(coh)}</details>` : '<p class="ag-note" style="padding:14px">Chưa có nhóm nào có buổi đầu trong 12 tuần qua.</p>'}
      </div>
      <p class="ag-job-foot">Tuần 0 là tuần có buổi đầu nên luôn 100%. Một nhóm tính là còn chơi ở tuần N nếu đúng tuần đó có buổi ghi tiền. Đường cong là trung bình của mọi đợt, đợt đông nhóm nặng ký hơn. Ô trống là tuần chưa tới. Đợt dưới 5 nhóm thì một nhóm bỏ cũng làm số nhảy mạnh.</p>
      <h3 class="ag-section-title">Nhóm mới đến từ đâu · 30 ngày</h3>
      <div class="ag-jobs">
        ${srcRows}
        <div class="ag-job"><span class="ag-job-ico">${iconImg("send")}</span><span class="ag-job-text"><b>Link mời của bạn</b><small>Nhóm tạo từ link này là Bạn mời</small></span><button type="button" class="ag-job-pill" data-pt-copy>Chép</button></div>
      </div>
      <h3 class="ag-section-title">Dùng thật hay chỉ thử</h3>
      <div class="ag-jobs">
        <div class="ag-job"><span class="ag-job-ico">${iconImg("calendar")}</span><span class="ag-job-text"><b>Có buổi đầu trong 7 ngày</b><small>${a.total ? `${a.played} trong ${a.total} nhóm mới tạo` : "Chưa có nhóm tạo từ 7–36 ngày trước"}</small></span><span class="ag-num">${a.pct == null ? "–" : `${a.pct}%`}</span></div>
        <div class="ag-job"><span class="ag-job-ico">${iconImg("pairs")}</span><span class="ag-job-text"><b>Người khác tự bấm trên máy mình</b><small>Báo đã chuyển, điểm danh QR · ${e.acted}/${e.total} buổi</small></span><span class="ag-num">${e.pct == null ? "–" : `${e.pct}%`}</span></div>
      </div>
      <h3 class="ag-section-title">Hỏi trưởng nhóm</h3>
      <div class="ag-jobs">
        <p class="ag-pt-q">“Nếu không thể dùng SmashPay nữa, bạn sẽ thấy thế nào?”<small>${p.counted} trưởng nhóm đã trả lời · cần ${d.goals.pmf_min} câu trả lời trở lên để tin${p.na ? ` · ${p.na} người “không còn dùng” không tính` : ""}</small></p>
        ${p.counted ? `<div class="ag-pt-answers">${ptAnswerHtml("Rất thất vọng", p.pct.very, p.counts.very, true)}${ptAnswerHtml("Hơi thất vọng", p.pct.somewhat, p.counts.somewhat)}${ptAnswerHtml("Không thất vọng", p.pct.not, p.counts.not)}</div>` : '<p class="ag-pt-none">Chưa trưởng nhóm nào trả lời.</p>'}
        ${benefits ? `<p class="ag-pt-why">Lợi ích chính, theo người chọn “Rất thất vọng”: ${benefits}</p>` : ""}
      </div>
      <p class="ag-job-foot">Đúng cách đo của Sean Ellis: chỉ hỏi người đã dùng ít nhất 2 tuần và có dùng trong 2 tuần qua; người chọn “Không còn dùng” không tính. App hỏi Trưởng nhóm sau một buổi đã thu đủ tiền, một lần. Câu trả lời không có tên người.</p>
      <p class="ag-job-foot">Các mốc ${v.goal} nhóm, ${d.goals.retain}%, 1/3 là mốc SmashPay tự đặt để quyết khi nào đăng ký kinh doanh, không phải chuẩn chung.</p>
    </div>`;
  }

  function copyPotentialLink() {
    const link = adminState.potential?.invite_url;
    if (!link) return;
    (navigator.clipboard?.writeText ? navigator.clipboard.writeText(link) : Promise.reject())
      .then(() => showToast("Đã chép link mời của bạn"))
      .catch(() => window.prompt("Chép link mời:", link));
  }

  async function toggleGroupInvited(btn) {
    const id = Number(btn.dataset.groupInvited);
    const on = btn.getAttribute("aria-checked") !== "true";
    btn.disabled = true;
    try {
      const r = await adminFetch(`/api/admin/groups/${id}/invited`, { method: "PUT", body: JSON.stringify({ on }) });
      if (adminState.selectedGroup && adminState.selectedGroup.id === id) {
        adminState.selectedGroup.owner_invited = r.owner_invited;
        adminState.selectedGroup.source = r.source;
      }
      adminState.potential = null;
      renderAdminGroups();
      showToast(on ? "Đã tính là nhóm bạn mời" : "Đã bỏ đánh dấu nhóm bạn mời");
    } catch (err) {
      btn.disabled = false;
      if (err.status !== 401) showAdminError(err.message);
    }
  }

  async function loadFeatureUsage() {
    try {
      adminState.usage = await adminFetch("/api/admin/feature-usage");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "usage") renderAdminPage();
  }

  // ---------- Đợt 2 (19/12/2026, mẫu C5, O4, I2): Thử thách tháng, Mua chung cầu, Báo cáo thị trường ----------
  function w2Dm(iso) {
    const p = String(iso || "").slice(0, 10).split("-");
    return p.length === 3 ? `${Number(p[2])}/${Number(p[1])}` : "";
  }

  function w2Day(iso) {
    const d = new Date(`${String(iso).slice(0, 10)}T12:00:00+07:00`);
    if (Number.isNaN(d.getTime())) return "";
    return `${["CN", "Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"][d.getUTCDay()]} ${w2Dm(iso)}`;
  }

  function w2K(n) {
    return n >= 1000 ? `${Math.round(n / 1000)}k` : String(n);
  }

  function w2Initials(name) {
    return String(name || "?").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toLocaleUpperCase("vi");
  }

  async function loadChallengesAdmin() {
    try {
      adminState.challenges = await adminFetch("/api/admin/challenges");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "challenge" || adminState.tab === "todo") renderTodoPanel();
    renderAdminBadge();
  }

  async function loadGroupBuyAdmin() {
    try {
      adminState.groupBuy = await adminFetch("/api/admin/group-buy");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "groupbuy" || adminState.tab === "todo") renderTodoPanel();
  }

  async function loadMarketAdmin(month) {
    adminState.marketMonth = month || adminState.marketMonth || "";
    try {
      adminState.market = await adminFetch(`/api/admin/market-report${adminState.marketMonth ? `?month=${encodeURIComponent(adminState.marketMonth)}` : ""}`);
      adminState.marketMonth = adminState.market.month;
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "market") renderAdminPage();
  }

  function currentChallenge() {
    const list = adminState.challenges?.challenges || [];
    return list.find((c) => c.id === adminState.challengeId) || list[0] || null;
  }

  function currentRound() {
    const list = adminState.groupBuy?.rounds || [];
    return list.find((r) => r.id === adminState.roundId) || list[0] || null;
  }

  function partnersRowsHtml() {
    const ch = currentChallenge();
    const rnd = currentRound();
    const chSub = !ch
      ? "Chưa có · tạo thử thách cho tháng tới"
      : ch.status === "open"
      ? `Đang mở · ${ch.joined} tham gia · ${ch.given} đã đạt · còn ${ch.codes_left} mã`
      : ch.status === "draft"
      ? `Nháp · ${ch.open_checks.filter((c) => !c.ok).length ? `còn thiếu ${ch.open_checks.filter((c) => !c.ok).length} việc trước khi mở` : "đủ giấy tờ, mở được"}`
      : `Đã đóng · ${ch.given} mã đã phát`;
    const rndSub = !rnd
      ? `Chưa có đợt nào${adminState.groupBuy && !adminState.groupBuy.enabled ? " · công tắc đang tắt" : ""}`
      : `${{ draft: "Nháp", open: "Đang mở", closed: "Đã chốt", done: "Đã giao", cancelled: "Đã huỷ" }[rnd.status] || rnd.status} · ${rnd.groups} nhóm · ${escapeHtml(rnd.seller)}`;
    const review = ch ? ch.review.length : 0;
    return `<h3 class="ag-section-title">Đối tác & nhà tài trợ</h3>
      <div class="ag-jobs">
        <button type="button" class="ag-job ag-job-main" data-admin-page="challenge"><span class="ag-job-ico is-amber">${iconImg("cup")}</span>
          <span class="ag-job-text"><b>${ch ? `Thử thách tháng ${ch.month_no}` : "Thử thách tháng"}</b><small>${escapeHtml(chSub)}</small></span>
          ${review ? `<span class="ag-tag is-wait">Cần xem ${review}</span>` : ""}<span class="ag-job-chev" aria-hidden="true">›</span></button>
        <button type="button" class="ag-job ag-job-main" data-admin-page="groupbuy"><span class="ag-job-ico is-mint">${iconImg("tube")}</span>
          <span class="ag-job-text"><b>Mua chung cầu</b><small>${rndSub}</small></span><span class="ag-job-chev" aria-hidden="true">›</span></button>
        ${partnersJobRowHtml()}
        ${companyJobRowHtml()}
        ${courtsJobRowHtml()}
        ${shopsJobRowHtml()}
      </div>`;
  }

  function courtsJobRowHtml() {
    const d = adminState.courts;
    if (!d) return "";
    const active = d.courts.filter((c) => c.status === "active").length;
    const need = d.courts.filter((c) => c.status !== "active" || c.pending_owner || (c.bank.account_no && c.bank.status !== "ok")).length + (d.stale || []).length;
    const sub = !d.courts.length
      ? `Chưa có sân nào${d.enabled ? "" : " · công tắc đang tắt"}`
      : `${active} sân đang chạy${d.enabled ? "" : " · công tắc đang tắt"}`;
    return `<button type="button" class="ag-job ag-job-main" data-admin-page="courts"><span class="ag-job-ico is-mint">${iconImg("court-clock")}</span>
      <span class="ag-job-text"><b>Sân đối tác</b><small>${escapeHtml(sub)}</small></span>${need ? `<span class="ag-tag is-wait">Cần xem ${need}</span>` : ""}<span class="ag-job-chev" aria-hidden="true">›</span></button>`;
  }

  // ----- Đợt 3: Sân đối tác (mẫu ST6) — behind features.court_partners -----
  async function loadCourtsAdmin() {
    try {
      adminState.courts = await adminFetch("/api/admin/courts");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "courts" || adminState.tab === "todo") renderTodoPanel();
  }

  function courtPlanText(c) {
    if (c.plan === "month") {
      if (!c.plan_until) return `Gói tháng ${vnd(c.plan_price)} · chưa ghi hạn`;
      const left = Math.round((new Date(`${c.plan_until}T12:00:00+07:00`) - new Date(`${adminState.today || vnToday()}T12:00:00+07:00`)) / 86400000);
      return left >= 0 ? `Gói tháng ${vnd(c.plan_price)} · còn ${left} ngày` : `Gói tháng · hết hạn ${w2Dm(c.plan_until)}`;
    }
    if (c.plan === "per_use") return `Theo lượt · ${vnd(c.plan_price)} mỗi lượt sân xác nhận`;
    return "Chưa chọn gói";
  }

  function courtChecks(c) {
    const takes = c.booking && c.booking.pay_mode !== "venue";
    const out = [
      c.contract_on ? ["ok", `Hợp đồng ký ${w2Dm(c.contract_on)} · ${courtPlanText(c)}`] : ["w", "Chưa có ngày ký hợp đồng"],
      c.plan ? null : ["w", "Chưa chọn gói (tháng hoặc theo lượt)"],
      c.legal_name && c.tax_code ? ["ok", `Bên bán: ${c.legal_name} · MST ${c.tax_code}`] : ["w", "Thiếu tên pháp lý hoặc mã số thuế / số đăng ký hộ kinh doanh"],
      c.price_board.length ? ["ok", `Bảng giá niêm yết · ${c.price_board.length} khung · duyệt ${w2Dm(c.price_board_at)}`] : ["w", "Bảng giá niêm yết: chưa có ảnh chụp bảng giá ở sân"],
      c.owner
        ? ["ok", `Chủ sân đăng nhập: ${c.owner.name || ""}${c.owner.hint ? ` (${c.owner.hint})` : ""}`]
        : c.pending_owner
        ? ["w", `${c.pending_owner.name || "Một người"}${c.pending_owner.hint ? ` (${c.pending_owner.hint})` : ""} xin làm chủ trang — gọi sân hỏi đúng người chưa`]
        : ["w", "Chủ sân chưa đăng nhập — gửi link trang sân cho chủ sân"],
      takes
        ? c.bank.status === "ok"
          ? ["ok", `Tài khoản nhận tiền đã kiểm: ${c.bank.bank_id} ••${String(c.bank.account_no).slice(-4)}`]
          : c.bank.account_no
          ? ["w", `Tài khoản nhận tiền vừa đổi: ${c.bank.bank_id} ••${String(c.bank.account_no).slice(-4)} · ${c.bank.account_name} — gọi sân hỏi lại trước khi bấm “Đã kiểm”`]
          : ["w", "Sân nhận tiền trước nhưng chưa nhập tài khoản"]
        : null,
    ].filter(Boolean);
    return `<ul class="ag-ct-checks">${out.map(([k, t]) => `<li class="${k === "w" ? "is-w" : ""}">${escapeHtml(t)}</li>`).join("")}</ul>`;
  }

  function courtActsHtml(c) {
    const btns = [];
    if (c.pending_owner) {
      btns.push(`<button type="button" class="ag-pill" data-ct-act="owner_no" data-ct-id="${c.id}">Không phải chủ sân</button>`);
      btns.push(`<button type="button" class="ag-pill ag-go" data-ct-act="owner_ok" data-ct-id="${c.id}">Đúng chủ sân</button>`);
    }
    if (c.bank.account_no && c.bank.status !== "ok") btns.push(`<button type="button" class="ag-pill" data-ct-act="bank_ok" data-ct-id="${c.id}">Đã kiểm tài khoản</button>`);
    btns.push(`<button type="button" class="ag-pill" data-ct-copy="${c.id}">Chép link trang sân</button>`);
    btns.push(`<button type="button" class="ag-pill" data-ct-edit="${c.id}">Sửa</button>`);
    if (c.status === "active") {
      btns.push(`<button type="button" class="ag-pill" data-ct-act="rotate" data-ct-id="${c.id}">Đổi link</button>`);
      btns.push(`<button type="button" class="ag-pill" data-ct-act="pause" data-ct-id="${c.id}">Tạm dừng</button>`);
    } else {
      btns.push(`<button type="button" class="ag-pill ag-go" data-ct-act="approve" data-ct-id="${c.id}" ${c.missing.length || !adminState.courts.enabled ? "disabled" : ""}>Bật sân</button>`);
    }
    return `<div class="ag-check-act ag-ct-act">${btns.join("")}</div>`;
  }

  function courtRowHtml(c, right) {
    return `<button type="button" class="ag-job" data-ct-open="${c.id}"><span class="ag-sqav ag-sq${c.id % 5}" aria-hidden="true">${escapeHtml(w2Initials(c.name))}</span>
      <span class="ag-job-text"><b>${escapeHtml(c.name)}</b><small>${escapeHtml(
        c.status === "active" ? `${courtPlanText(c)}${c.visible ? "" : " · đang ẩn"}` : [c.legal_name ? "Đã có giấy tờ" : "", `${c.courts || "?"} sân`, c.area].filter(Boolean).join(" · ")
      )}</small></span>${right}</button>`;
  }

  // "21.0285, 105.8542" (as Google Maps copies it) → {lat, lng}; anything else → none.
  function courtCoords(text) {
    const m = text.replace(/[°]/g, "").match(/^\s*(-?\d{1,2}(?:\.\d+)?)\s*[,; ]\s*(-?\d{2,3}(?:\.\d+)?)\s*$/);
    return m ? { lat: Number(m[1]), lng: Number(m[2]) } : { lat: null, lng: null };
  }

  function courtFormHtml(c) {
    const v = c || { name: "", legal_name: "", tax_code: "", address: "", area: "", maps_url: "", phone: "", courts: 4, plan: "per_use", plan_price: 15000, plan_until: "", contract_on: "", price_board: [] };
    const f = (name, label, value, type = "text", extra = "") =>
      `<label class="admin-field"><span>${label}</span><input type="${type}" name="${name}" value="${escapeHtml(value == null ? "" : String(value))}" ${extra} /></label>`;
    const rows = (v.price_board.length ? v.price_board : [{ from: "05:00", to: "17:00", price: "", days: "all" }]).concat(adminState.courtExtra ? [{ from: "17:00", to: "22:00", price: "", days: "all" }] : []);
    const dayOpt = (sel) => [["all", "Mọi ngày"], ["weekday", "T2–T6"], ["weekend", "T7, CN"]].map(([k, t]) => `<option value="${k}" ${sel === k ? "selected" : ""}>${t}</option>`).join("");
    return `<form class="ag-w2-form" data-ct-form="${c ? c.id : 0}">
      ${f("name", "Tên sân (hiện cho nhóm)", v.name, "text", 'maxlength="80" required')}
      ${f("legal_name", "Tên pháp lý / tên chủ hộ kinh doanh (bên bán)", v.legal_name, "text", 'maxlength="120"')}
      ${f("tax_code", "Mã số thuế / số đăng ký hộ kinh doanh", v.tax_code, "text", 'maxlength="20"')}
      ${f("address", "Địa chỉ", v.address, "text", 'maxlength="160"')}
      ${f("area", "Khu vực (quận / phường)", v.area, "text", 'maxlength="60"')}
      ${f("maps_url", "Link Google Maps", v.maps_url, "url")}
      ${f("coords", "Toạ độ (Google Maps: chạm giữ vào sân rồi chép số, VD 21.0285, 105.8542) — để Sân trống xếp “Gần tôi”", v.lat != null && v.lng != null ? `${v.lat}, ${v.lng}` : "", "text", 'inputmode="decimal" maxlength="40"')}
      ${f("phone", "Số điện thoại quầy", v.phone, "tel", 'maxlength="20"')}
      ${f("courts", "Số sân", v.courts, "number", 'min="1" max="60"')}
      <label class="admin-field"><span>Gói</span><select name="plan"><option value="per_use" ${v.plan === "per_use" ? "selected" : ""}>Theo lượt sân xác nhận</option><option value="month" ${v.plan === "month" ? "selected" : ""}>Gói tháng</option><option value="" ${!v.plan ? "selected" : ""}>Chưa chọn</option></select></label>
      ${f("plan_price", "Giá gói (đ / lượt hoặc đ / tháng)", v.plan_price, "number", 'min="0" step="1000"')}
      ${f("plan_until", "Gói tháng trả tới ngày", v.plan_until, "date")}
      ${f("contract_on", "Ngày ký hợp đồng", v.contract_on, "date")}
      <p class="ag-note">Bảng giá niêm yết — gõ đúng theo ảnh chụp bảng giá ở sân (đ / giờ)</p>
      ${rows
        .map(
          (r, i) => `<div class="ag-w2-item">
            <input type="time" name="from_${i}" value="${escapeHtml(r.from || "")}" aria-label="Từ giờ" />
            <input type="time" name="to_${i}" value="${escapeHtml(r.to || "")}" aria-label="Đến giờ" />
            <input type="number" name="price_${i}" value="${r.price || ""}" placeholder="đ / giờ" min="10000" step="1000" aria-label="Giá mỗi giờ" />
            <select name="days_${i}" aria-label="Ngày">${dayOpt(r.days)}</select></div>`
        )
        .join("")}
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-ct-add-row>+ Thêm khung giờ</button><button type="button" class="ag-pill" data-ct-cancel>Huỷ</button><button type="submit" class="ag-pill ag-go">Lưu sân</button></div>
    </form>`;
  }

  function courtsPageHtml() {
    const d = adminState.courts;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const off = d.enabled ? "" : '<p class="ag-note">Công tắc “Sân đối tác” đang tắt (Cài đặt → Công tắc tính năng) — nhóm chưa thấy giờ trống nào, sân chưa bật được.</p>';
    if (adminState.courtNew || adminState.courtEdit) {
      const c = adminState.courtEdit ? d.courts.find((x) => x.id === adminState.courtEdit) : null;
      return `<div class="ag-subpage">${off}<h3 class="ag-section-title">${c ? `Sửa · ${escapeHtml(c.name)}` : "Sân mới"}</h3><div class="ag-jobs ag-w2-pad">${courtFormHtml(c)}</div>
        <p class="ag-job-foot">Ký hợp đồng với sân trước (bên bán là sân: tên pháp lý, mã số thuế hiện cho người giữ sân). Bảng giá gõ theo ảnh chụp ở sân — giờ trống đăng cao hơn bảng này không bao giờ hiện.</p></div>`;
    }
    const active = d.courts.filter((c) => c.status === "active");
    const review = d.courts.filter((c) => c.status !== "active" || c.pending_owner || (c.bank.account_no && c.bank.status !== "ok"));
    const areas = [...new Set(active.map((c) => c.area).filter(Boolean))].slice(0, 3).join(", ");
    const held = active.reduce((n, c) => n + (c.month.held || 0), 0);
    const open = (c) =>
      adminState.courtOpen === c.id ? `<div class="ag-tube-detail">${courtChecks(c)}${courtActsHtml(c)}</div>` : "";
    const stale = (d.stale || [])
      .map(
        (h) => `<div class="ag-job"><span class="ag-job-ico is-amber">${iconImg("court-clock")}</span>
        <span class="ag-job-text"><b>${escapeHtml(h.court_name)} · mã ${escapeHtml(h.code)}</b><small>${escapeHtml(h.name)} · ${escapeHtml(h.phone)} · báo đã chuyển ${vnd(h.deposit)} lúc ${escapeHtml(String(h.claimed_at).slice(11, 16))} ${escapeHtml(w2Dm(h.claimed_at))}</small></span>
        <span class="ag-tag is-wait">${h.reported_at ? "Người giữ báo" : "Quá 30′"}</span></div>`
      )
      .join("");
    return `<div class="ag-subpage">${off}
      <div class="ag-kpis ag-w2-kpis"><div class="ag-kpi ag-glass"><small>Sân đang chạy</small><b>${active.length}</b><em>${escapeHtml(areas || "—")}</em></div>
        <div class="ag-kpi ag-glass"><small>Sân xác nhận</small><b>${held}</b><em>lượt giữ chỗ tháng này</em></div></div>
      ${stale ? `<h3 class="ag-section-title">Báo chuyển chưa được xác nhận · ${d.stale.length}</h3><div class="ag-jobs">${stale}</div>
        <p class="ag-job-foot">Người giữ đã báo chuyển mà sân chưa bấm “Đã nhận tiền”. Lượt này không tự huỷ — gọi sân xem tiền đã về chưa.</p>` : ""}
      ${review.length ? `<h3 class="ag-section-title">Cần bạn xem · ${review.length}</h3><div class="ag-jobs">${review
        .map((c) => `${courtRowHtml(c, `<span class="ag-tag is-wait">${c.status === "active" ? "Cần xem" : c.status === "paused" ? "Tạm dừng" : "Chưa bật"}</span>`)}<div class="ag-tube-detail">${courtChecks(c)}${courtActsHtml(c)}</div>`)
        .join("")}</div>` : ""}
      ${active.length ? `<h3 class="ag-section-title">Đang chạy · ${active.length}</h3><div class="ag-jobs">${active
        .filter((c) => !review.includes(c))
        .map((c) => `${courtRowHtml(c, `<span class="ag-ct-num">${c.month.held}<small>xác nhận</small></span>`)}${open(c)}`)
        .join("")}</div>` : ""}
      <div class="ag-w2-btns ag-ct-btns"><button type="button" class="ag-pill ag-go" data-ct-new>+ Sân mới</button></div>
      <p class="ag-job-foot">Giá gạch phải là giá niêm yết. Sân đăng giá cao hơn ảnh bảng giá thì app không hiện tin. Sân không thấy tên nhóm nào xem tin, chỉ thấy người đã xin giữ và số điện thoại người đó đồng ý gửi. Tiền giữ sân vào thẳng tài khoản của sân — SmashPay không giữ tiền.</p>
    </div>`;
  }

  async function saveCourtForm(form) {
    const fd = new FormData(form);
    const board = [];
    for (let i = 0; i < 8; i += 1) {
      if (!fd.has(`from_${i}`)) break;
      const price = Number(fd.get(`price_${i}`)) || 0;
      if (price) board.push({ from: fd.get(`from_${i}`), to: fd.get(`to_${i}`), price, days: fd.get(`days_${i}`) || "all" });
    }
    const body = {
      name: String(fd.get("name") || "").trim(),
      legal_name: String(fd.get("legal_name") || "").trim(),
      tax_code: String(fd.get("tax_code") || "").trim(),
      address: String(fd.get("address") || "").trim(),
      area: String(fd.get("area") || "").trim(),
      maps_url: String(fd.get("maps_url") || "").trim(),
      phone: String(fd.get("phone") || "").trim(),
      courts: Number(fd.get("courts")) || 0,
      ...courtCoords(String(fd.get("coords") || "")),
      plan: String(fd.get("plan") || ""),
      plan_price: Number(fd.get("plan_price")) || 0,
      plan_until: String(fd.get("plan_until") || ""),
      contract_on: String(fd.get("contract_on") || ""),
      price_board: board,
    };
    const id = Number(form.dataset.ctForm);
    try {
      const saved = await adminFetch(id ? `/api/admin/courts/${id}` : "/api/admin/courts", { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
      adminState.courtNew = false;
      adminState.courtEdit = 0;
      adminState.courtExtra = false;
      adminState.courtOpen = saved.id;
      showToast("Đã lưu sân");
      await loadCourtsAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  const COURT_ASK = {
    approve: "Bật sân này? Giờ trống sân đăng sẽ hiện cho nhóm có người đang chờ.",
    pause: "Tạm dừng sân? Giờ trống của sân ẩn ngay; lượt đã giữ vẫn giữ.",
    rotate: "Đổi link trang sân? Link cũ hết dùng ngay — gửi link mới cho chủ sân.",
    owner_ok: "Đúng là chủ sân? Từ giờ tài khoản này mở được trang sân (thấy số điện thoại người giữ).",
    owner_no: "Không phải chủ sân? Yêu cầu bị bỏ.",
    bank_ok: "Đã gọi sân hỏi lại số tài khoản này? Khách sẽ chuyển tiền thẳng vào đây.",
  };

  // ----- Đợt 3: Shop đối tác + KiotViet (mẫu SH1–SH4) — behind features.shop_partners -----
  async function loadShopsAdmin() {
    try {
      adminState.shops = await adminFetch("/api/admin/shops");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "shops" || adminState.tab === "todo") renderTodoPanel();
  }

  function shopsJobRowHtml() {
    const d = adminState.shops;
    if (!d) return "";
    const active = d.shops.filter((s) => s.status === "active").length;
    const need = d.shops.filter((s) => s.status !== "active" || s.pending_owner || (s.kiotviet && s.kiotviet.status !== "ok")).length;
    const sub = !d.shops.length ? `Chưa có shop nào${d.enabled ? "" : " · công tắc đang tắt"}` : `${active} shop đang chạy${d.enabled ? "" : " · công tắc đang tắt"}`;
    return `<button type="button" class="ag-job ag-job-main" data-admin-page="shops"><span class="ag-job-ico is-amber">${iconImg("shop")}</span>
      <span class="ag-job-text"><b>Shop đối tác</b><small>${escapeHtml(sub)}</small></span>${need ? `<span class="ag-tag is-wait">Cần xem ${need}</span>` : ""}<span class="ag-job-chev" aria-hidden="true">›</span></button>`;
  }

  function shopChecks(s) {
    const out = [
      s.contract_on ? ["ok", `Hợp đồng ký ${w2Dm(s.contract_on)} · ${courtPlanText(s)}`] : ["w", "Chưa có ngày ký hợp đồng"],
      s.legal_name && s.tax_code ? ["ok", `Bên bán: ${s.legal_name} · MST ${s.tax_code}`] : ["w", "Thiếu tên pháp lý hoặc mã số thuế / số đăng ký hộ kinh doanh"],
      s.owner
        ? ["ok", `Chủ shop đăng nhập: ${s.owner.name || ""}${s.owner.hint ? ` (${s.owner.hint})` : ""}`]
        : s.pending_owner
        ? ["w", `${s.pending_owner.name || "Một người"}${s.pending_owner.hint ? ` (${s.pending_owner.hint})` : ""} xin làm chủ trang — gọi shop hỏi đúng người chưa`]
        : ["w", "Chủ shop chưa đăng nhập — gửi link trang shop cho chủ shop"],
      s.kiotviet
        ? s.kiotviet.status === "ok"
          ? ["ok", `KiotViet · ${s.kiotviet.retailer} · đọc lúc ${String(s.kiotviet.last_ok_at).slice(11, 16)} · ${s.items_shown} món đang hiện`]
          : ["w", `KiotViet lỗi: ${s.kiotviet.last_error || "không đọc được"}`]
        : ["w", "Chưa kết nối KiotViet — chưa có số tồn kho, shop chưa hiện trong “Shop gần sân”"],
    ];
    if (!adminState.shops.can_seal) out.push(["w", "Máy chủ chưa có khoá SMASHPAY_PARTNER_SECRET_KEY — shop chưa kết nối KiotViet được"]);
    return `<ul class="ag-ct-checks">${out.map(([k, t]) => `<li class="${k === "w" ? "is-w" : ""}">${escapeHtml(t)}</li>`).join("")}</ul>`;
  }

  function shopActsHtml(s) {
    const btns = [];
    if (s.pending_owner) {
      btns.push(`<button type="button" class="ag-pill" data-sh-act="owner_no" data-sh-id="${s.id}">Không phải chủ shop</button>`);
      btns.push(`<button type="button" class="ag-pill ag-go" data-sh-act="owner_ok" data-sh-id="${s.id}">Đúng chủ shop</button>`);
    }
    btns.push(`<button type="button" class="ag-pill" data-sh-copy="${s.id}">Chép link trang shop</button>`);
    btns.push(`<button type="button" class="ag-pill" data-sh-edit="${s.id}">Sửa</button>`);
    if (s.status === "active") {
      btns.push(`<button type="button" class="ag-pill" data-sh-act="rotate" data-sh-id="${s.id}">Đổi link</button>`);
      btns.push(`<button type="button" class="ag-pill" data-sh-act="pause" data-sh-id="${s.id}">Tạm dừng</button>`);
    } else {
      btns.push(`<button type="button" class="ag-pill ag-go" data-sh-act="approve" data-sh-id="${s.id}" ${s.missing.length || !adminState.shops.enabled ? "disabled" : ""}>Bật shop</button>`);
    }
    return `<div class="ag-check-act ag-ct-act">${btns.join("")}</div>`;
  }

  function shopFormHtml(s) {
    const v = s || { name: "", legal_name: "", tax_code: "", address: "", area: "", near_note: "", maps_url: "", phone: "", open_until: "21:00", plan: "month", plan_price: 300000, plan_until: "", contract_on: "" };
    const f = (name, label, value, type = "text", extra = "") =>
      `<label class="admin-field"><span>${label}</span><input type="${type}" name="${name}" value="${escapeHtml(value == null ? "" : String(value))}" ${extra} /></label>`;
    return `<form class="ag-w2-form" data-sh-form="${s ? s.id : 0}">
      ${f("name", "Tên shop (hiện cho nhóm)", v.name, "text", 'maxlength="80" required')}
      ${f("legal_name", "Tên pháp lý / tên chủ hộ kinh doanh (bên bán)", v.legal_name, "text", 'maxlength="120"')}
      ${f("tax_code", "Mã số thuế / số đăng ký hộ kinh doanh", v.tax_code, "text", 'maxlength="20"')}
      ${f("address", "Địa chỉ", v.address, "text", 'maxlength="160"')}
      ${f("area", "Khu vực (quận / phường)", v.area, "text", 'maxlength="60"')}
      ${f("near_note", "Gần sân nào (VD: ~400 m từ Sân Cầu Giấy)", v.near_note, "text", 'maxlength="80"')}
      ${f("maps_url", "Link Google Maps", v.maps_url, "url")}
      ${f("phone", "Số điện thoại quầy", v.phone, "tel", 'maxlength="20"')}
      ${f("open_until", "Mở cửa tới", v.open_until, "time")}
      <label class="admin-field"><span>Gói</span><select name="plan"><option value="month" ${v.plan === "month" ? "selected" : ""}>Gói tháng (phí đăng)</option><option value="per_use" ${v.plan === "per_use" ? "selected" : ""}>Theo lượt giữ hàng</option><option value="" ${!v.plan ? "selected" : ""}>Chưa chọn</option></select></label>
      ${f("plan_price", "Giá gói (đ / tháng hoặc đ / lượt)", v.plan_price, "number", 'min="0" step="1000"')}
      ${f("plan_until", "Gói tháng trả tới ngày", v.plan_until, "date")}
      ${f("contract_on", "Ngày ký hợp đồng", v.contract_on, "date")}
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-sh-cancel>Huỷ</button><button type="submit" class="ag-pill ag-go">Lưu shop</button></div>
    </form>`;
  }

  function shopsPageHtml() {
    const d = adminState.shops;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const off = d.enabled ? "" : '<p class="ag-note">Công tắc “Shop đối tác” đang tắt (Cài đặt → Công tắc tính năng) — nhóm chưa thấy shop nào, shop chưa bật được.</p>';
    if (adminState.shopNew || adminState.shopEdit) {
      const s = adminState.shopEdit ? d.shops.find((x) => x.id === adminState.shopEdit) : null;
      return `<div class="ag-subpage">${off}<h3 class="ag-section-title">${s ? `Sửa · ${escapeHtml(s.name)}` : "Shop mới"}</h3><div class="ag-jobs ag-w2-pad">${shopFormHtml(s)}</div>
        <p class="ag-job-foot">Ký hợp đồng với shop trước (bên bán là shop: tên pháp lý, mã số thuế hiện cho người giữ hàng). Shop hiện kèm nhãn “Quảng cáo”.</p></div>`;
    }
    const review = d.shops.filter((s) => s.status !== "active" || s.pending_owner || (s.kiotviet && s.kiotviet.status !== "ok"));
    const active = d.shops.filter((s) => s.status === "active" && !review.includes(s));
    const row = (s, right) => `<button type="button" class="ag-job" data-sh-open="${s.id}"><span class="ag-sqav ag-sq${s.id % 5}" aria-hidden="true">${escapeHtml(w2Initials(s.name))}</span>
      <span class="ag-job-text"><b>${escapeHtml(s.name)}</b><small>${escapeHtml(s.status === "active" ? `${courtPlanText(s)}${s.visible ? "" : " · đang ẩn"}` : [s.area, s.near_note].filter(Boolean).join(" · ") || "Chưa có giấy tờ")}</small></span>${right}</button>`;
    const detail = (s) => `<div class="ag-tube-detail">${shopChecks(s)}${shopActsHtml(s)}</div>`;
    const held = d.shops.reduce((n, s) => n + (s.month.held || 0), 0);
    return `<div class="ag-subpage">${off}
      <div class="ag-kpis ag-w2-kpis"><div class="ag-kpi ag-glass"><small>Shop đang chạy</small><b>${d.shops.filter((s) => s.status === "active").length}</b><em>${escapeHtml([...new Set(d.shops.map((s) => s.area).filter(Boolean))].slice(0, 3).join(", ") || "—")}</em></div>
        <div class="ag-kpi ag-glass"><small>Shop giữ hàng</small><b>${held}</b><em>lượt tháng này</em></div></div>
      ${review.length ? `<h3 class="ag-section-title">Cần bạn xem · ${review.length}</h3><div class="ag-jobs">${review
        .map((s) => `${row(s, `<span class="ag-tag is-wait">${s.status === "active" ? "Cần xem" : s.status === "paused" ? "Tạm dừng" : "Chưa bật"}</span>`)}${detail(s)}`)
        .join("")}</div>` : ""}
      ${active.length ? `<h3 class="ag-section-title">Đang chạy · ${active.length}</h3><div class="ag-jobs">${active
        .map((s) => `${row(s, `<span class="ag-ct-num">${s.month.held}<small>giữ</small></span>`)}${adminState.shopOpen === s.id ? detail(s) : ""}`)
        .join("")}</div>` : ""}
      <div class="ag-w2-btns ag-ct-btns"><button type="button" class="ag-pill ag-go" data-sh-new>+ Shop mới</button></div>
      <p class="ag-job-foot">Shop chỉ hiện khi kho cầu của nhóm sắp hết, có nhãn “Quảng cáo”, số tồn kho đọc từ KiotViet (cũ hơn 30 phút thì ẩn). SmashPay chỉ đọc tên món, giá, tồn kho — không đọc khách hàng, hoá đơn. Người chơi trả tiền thẳng cho shop.</p>
    </div>`;
  }

  async function saveShopForm(form) {
    const fd = new FormData(form);
    const body = Object.fromEntries(["name", "legal_name", "tax_code", "address", "area", "near_note", "maps_url", "phone", "open_until", "plan", "plan_until", "contract_on"].map((k) => [k, String(fd.get(k) || "").trim()]));
    body.plan_price = Number(fd.get("plan_price")) || 0;
    if (!body.open_until) body.open_until = "21:00";
    const id = Number(form.dataset.shForm);
    try {
      const saved = await adminFetch(id ? `/api/admin/shops/${id}` : "/api/admin/shops", { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
      adminState.shopNew = false;
      adminState.shopEdit = 0;
      adminState.shopOpen = saved.id;
      showToast("Đã lưu shop");
      await loadShopsAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  const SHOP_ASK = {
    approve: "Bật shop này? Shop hiện cho nhóm có kho cầu sắp hết (nhãn Quảng cáo).",
    pause: "Tạm dừng shop? Shop ẩn ngay; lượt đã giữ vẫn giữ.",
    rotate: "Đổi link trang shop? Link cũ hết dùng ngay — gửi link mới cho chủ shop.",
    owner_ok: "Đúng là chủ shop? Từ giờ tài khoản này mở được trang shop (thấy số điện thoại người giữ đồng ý gửi).",
    owner_no: "Không phải chủ shop? Yêu cầu bị bỏ.",
  };

  function onShopsAdminClick(e) {
    if (adminState.page !== "shops") return false;
    const t = e.target;
    if (t.closest("[data-sh-new]")) {
      adminState.shopNew = true;
      adminState.shopEdit = 0;
      return renderTodoPanel();
    }
    if (t.closest("[data-sh-cancel]")) {
      adminState.shopNew = false;
      adminState.shopEdit = 0;
      return renderTodoPanel();
    }
    const edit = t.closest("[data-sh-edit]");
    if (edit) {
      adminState.shopEdit = Number(edit.dataset.shEdit);
      return renderTodoPanel();
    }
    const copy = t.closest("[data-sh-copy]");
    if (copy) {
      const s = adminState.shops.shops.find((x) => x.id === Number(copy.dataset.shCopy));
      if (!s) return;
      const link = `${location.origin}/?shop=${s.token}`;
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(link) : Promise.reject())
        .then(() => showToast("Đã chép link trang shop — chỉ gửi cho chủ shop"))
        .catch(() => window.prompt("Link trang shop (chỉ gửi cho chủ shop):", link));
      return;
    }
    const act = t.closest("[data-sh-act]");
    if (act) {
      const action = act.dataset.shAct;
      if (SHOP_ASK[action] && !confirm(SHOP_ASK[action])) return;
      act.disabled = true;
      adminFetch(`/api/admin/shops/${act.dataset.shId}/${action}`, { method: "POST", body: "{}" })
        .then(() => loadShopsAdmin())
        .catch((err) => {
          act.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    const row = t.closest("[data-sh-open]");
    if (row) {
      const id = Number(row.dataset.shOpen);
      adminState.shopOpen = adminState.shopOpen === id ? 0 : id;
      return renderTodoPanel();
    }
    return false;
  }

  // ----- Đợt 3: Đối tác (AD1) + trang nhà phân phối / nhà tài trợ (NP1, TT1) -----
  const PARTNER_KIND = { court: "Sân", shop: "Shop", distributor: "Nhà phân phối", sponsor: "Nhà tài trợ" };
  const PARTNER_ICON = { court: "court-clock", shop: "shop", distributor: "tube", sponsor: "cup" };
  const PARTNER_TONE = { court: "is-mint", shop: "is-amber", distributor: "is-mint", sponsor: "is-amber" };

  async function loadPartnersAdmin() {
    try {
      const [ov, pages] = await Promise.all([adminFetch("/api/admin/partners/overview"), adminFetch("/api/admin/partner-pages")]);
      adminState.partners = ov;
      adminState.pages = pages;
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (["partners", "pages", "courtphotos"].includes(adminState.page) || adminState.tab === "todo") renderTodoPanel();
  }

  function partnersJobRowHtml() {
    const d = adminState.partners;
    if (!d) return "";
    const n = d.review.length;
    return `<button type="button" class="ag-job ag-job-main" data-admin-page="partners"><span class="ag-job-ico is-sky">${iconImg("shop")}</span>
      <span class="ag-job-text"><b>Đối tác</b><small>${escapeHtml(`${d.running_count} đối tác · kết nối tự động, chỉ báo chỗ có vấn đề`)}</small></span>${n ? `<span class="ag-tag is-wait">Cần xem ${n}</span>` : ""}<span class="ag-job-chev" aria-hidden="true">›</span></button>`;
  }

  function partnersPageHtml() {
    const d = adminState.partners;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const review = d.review
      .map(
        (r) => `<button type="button" class="ag-job" data-pt-go="${r.kind}"><span class="ag-job-ico ${PARTNER_TONE[r.kind] || "is-sky"}">${iconImg(PARTNER_ICON[r.kind] || "shop")}</span>
        <span class="ag-job-text"><b>${escapeHtml(r.name)}</b><small>${escapeHtml(r.text)}</small></span><span class="ag-tag is-wait">${escapeHtml(r.tag)}</span></button>`
      )
      .join("");
    const running = d.running
      .map(
        (r) => `<button type="button" class="ag-job" data-pt-go="${r.kind}"><span class="ag-job-ico ${PARTNER_TONE[r.kind]}">${iconImg(PARTNER_ICON[r.kind])}</span>
        <span class="ag-job-text"><b>${escapeHtml(r.title)}</b><small>${escapeHtml(r.sub)}</small></span><span class="ag-job-chev" aria-hidden="true">›</span></button>`
      )
      .join("");
    const rotate = adminState.ptRotate
      ? `<div class="ag-jobs ag-pt-pick">${
          d.partners.length
            ? d.partners
                .map(
                  (p) => `<button type="button" class="ag-job" data-pt-rotate="${p.id}"><span class="ag-job-ico ${PARTNER_TONE[p.kind]}">${iconImg(PARTNER_ICON[p.kind])}</span>
                  <span class="ag-job-text"><b>${escapeHtml(p.name)}</b><small>${escapeHtml(PARTNER_KIND[p.kind] || "")}</small></span><span class="ag-pill">Đổi link</span></button>`
                )
                .join("")
            : '<p class="ag-note">Chưa có đối tác nào.</p>'
        }</div>`
      : "";
    const adding = adminState.ptNew
      ? `<div class="ag-jobs ag-pt-pick">${["court", "shop", "distributor", "sponsor"]
          .map(
            (k) => `<button type="button" class="ag-job" data-pt-new-kind="${k}"><span class="ag-job-ico ${PARTNER_TONE[k]}">${iconImg(PARTNER_ICON[k])}</span>
            <span class="ag-job-text"><b>${PARTNER_KIND[k]}</b></span><span class="ag-job-chev" aria-hidden="true">›</span></button>`
          )
          .join("")}</div>`
      : "";
    return `<div class="ag-subpage">
      ${review ? `<h3 class="ag-section-title">Cần bạn xem · ${d.review.length}</h3><div class="ag-jobs">${review}</div>` : ""}
      <h3 class="ag-section-title">Đang chạy tốt · ${d.running_count}</h3><div class="ag-jobs">${running}</div>
      <div class="ag-jobs">${courtPhotosRowHtml()}</div>
      <div class="ag-w2-btns ag-ct-btns ag-pt-btns"><button type="button" class="ag-pill" data-pt-rotate-open>Đổi link một đối tác</button><button type="button" class="ag-pill" data-pt-new>+ Đối tác mới</button></div>
      ${rotate}${adding}
      <p class="ag-job-foot">Mỗi đối tác có một link riêng, chỉ thấy phần của họ. Kết nối lỗi thì app tự ẩn tin của đối tác đó, nhắn cho đối tác cách sửa và chỉ báo bạn khi quá 1 ngày chưa sửa — không hiện số liệu cũ cho người chơi.</p>
    </div>`;
  }

  function pageChecks(p) {
    const link = p.link;
    const out = [
      p.owner
        ? ["ok", `Đăng nhập: ${p.owner.name || ""}${p.owner.hint ? ` (${p.owner.hint})` : ""}`]
        : p.pending_owner
        ? ["w", `${p.pending_owner.name || "Một người"}${p.pending_owner.hint ? ` (${p.pending_owner.hint})` : ""} xin làm chủ trang — gọi hỏi đúng người chưa`]
        : ["w", "Chưa ai đăng nhập — gửi link trang cho đối tác"],
      p.contract_on ? ["ok", `Hợp đồng ký ${w2Dm(p.contract_on)}${p.legal_name ? ` · ${p.legal_name}` : ""}`] : ["w", "Chưa có ngày ký hợp đồng"],
      link
        ? p.kind === "distributor"
          ? ["ok", `Đợt mua chung #${link.id} · chốt ${String(link.close_at).slice(0, 16)} · ${link.tubes} ống`]
          : ["ok", `Thử thách tháng ${link.month_no} · ${link.joined} tham gia · còn ${link.codes_left}/${link.codes} mã`]
        : ["w", p.kind === "distributor" ? "Chưa gắn đợt mua chung nào" : "Chưa gắn thử thách nào"],
    ];
    if (p.status !== "active") out.push(["w", "Đang tạm dừng — trang không mở"]);
    return `<ul class="ag-ct-checks">${out.map(([k, t]) => `<li class="${k === "w" ? "is-w" : ""}">${escapeHtml(t)}</li>`).join("")}</ul>`;
  }

  function pageFormHtml(p, kind) {
    const v = p || { kind, name: "", legal_name: "", tax_code: "", phone: "", contract_on: "", link: null };
    const k = v.kind || kind;
    const f = (name, label, value, type = "text", extra = "") =>
      `<label class="admin-field"><span>${label}</span><input type="${type}" name="${name}" value="${escapeHtml(value == null ? "" : String(value))}" ${extra} /></label>`;
    const d = adminState.pages || { rounds: [], challenges: [] };
    const cur = v.link ? v.link.id : 0;
    const opts =
      k === "distributor"
        ? d.rounds.map((r) => `<option value="${r.id}" ${r.id === cur ? "selected" : ""}>#${r.id} · ${escapeHtml(r.seller)} · chốt ${escapeHtml(String(r.close_at).slice(0, 10))} · ${escapeHtml(r.status)}</option>`)
        : d.challenges.map((c) => `<option value="${c.id}" ${c.id === cur ? "selected" : ""}>Tháng ${escapeHtml(c.month)} · ${escapeHtml(c.sponsor || "—")} · ${escapeHtml(c.status)}</option>`);
    return `<form class="ag-w2-form" data-pg-form="${p ? p.id : 0}" data-pg-kind="${k}">
      ${f("name", `Tên ${k === "distributor" ? "nhà phân phối" : "nhà tài trợ"} (hiện trên trang)`, v.name, "text", 'maxlength="80" required')}
      ${f("legal_name", "Tên pháp lý", v.legal_name, "text", 'maxlength="120"')}
      ${f("tax_code", "Mã số thuế", v.tax_code, "text", 'maxlength="20"')}
      ${f("phone", "Số điện thoại liên hệ", v.phone, "tel", 'maxlength="20"')}
      ${f("contract_on", "Ngày ký hợp đồng", v.contract_on, "date")}
      <label class="admin-field"><span>${k === "distributor" ? "Đợt mua chung" : "Thử thách tháng"}</span><select name="link_id"><option value="0">Chưa gắn</option>${opts.join("")}</select></label>
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-pg-cancel>Huỷ</button><button type="submit" class="ag-pill ag-go">Lưu</button></div>
    </form>`;
  }

  function pagesPageHtml() {
    const d = adminState.pages;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const off = d.enabled ? "" : '<p class="ag-note">Công tắc “Trang nhà phân phối / nhà tài trợ” đang tắt (Cài đặt → Công tắc tính năng) — trang của đối tác chưa mở.</p>';
    if (adminState.pgNew || adminState.pgEdit) {
      const p = adminState.pgEdit ? d.partners.find((x) => x.id === adminState.pgEdit) : null;
      const kind = p ? p.kind : adminState.pgNew;
      return `<div class="ag-subpage">${off}<h3 class="ag-section-title">${p ? `Sửa · ${escapeHtml(p.name)}` : PARTNER_KIND[kind] + " mới"}</h3><div class="ag-jobs ag-w2-pad">${pageFormHtml(p, kind)}</div></div>`;
    }
    const group = (kind) => {
      const list = d.partners.filter((p) => p.kind === kind);
      const rows = list
        .map((p) => {
          const tag = p.pending_owner ? '<span class="ag-tag is-wait">Chờ xác nhận</span>' : p.status !== "active" ? '<span class="ag-tag">Tạm dừng</span>' : "";
          const acts = [
            p.pending_owner ? `<button type="button" class="ag-pill" data-pg-act="owner_no" data-pg-id="${p.id}">Không phải</button><button type="button" class="ag-pill ag-go" data-pg-act="owner_ok" data-pg-id="${p.id}">Đúng người</button>` : "",
            `<button type="button" class="ag-pill" data-pg-copy="${p.id}">Chép link trang</button>`,
            `<button type="button" class="ag-pill" data-pg-edit="${p.id}">Sửa</button>`,
            p.status === "active" ? `<button type="button" class="ag-pill" data-pg-act="pause" data-pg-id="${p.id}">Tạm dừng</button>` : `<button type="button" class="ag-pill ag-go" data-pg-act="approve" data-pg-id="${p.id}">Mở lại</button>`,
          ].join("");
          const open = adminState.pgOpen === p.id || p.pending_owner;
          return `<button type="button" class="ag-job" data-pg-open="${p.id}"><span class="ag-sqav ag-sq${p.id % 5}" aria-hidden="true">${escapeHtml(w2Initials(p.name))}</span>
            <span class="ag-job-text"><b>${escapeHtml(p.name)}</b><small>${escapeHtml(p.legal_name || PARTNER_KIND[p.kind])}</small></span>${tag}</button>
            ${open ? `<div class="ag-tube-detail">${pageChecks(p)}<div class="ag-check-act ag-ct-act">${acts}</div></div>` : ""}`;
        })
        .join("");
      return `<h3 class="ag-section-title">${PARTNER_KIND[kind]} · ${list.length}</h3><div class="ag-jobs">${rows || '<p class="ag-note">Chưa có.</p>'}</div>`;
    };
    return `<div class="ag-subpage">${off}${group("distributor")}${group("sponsor")}
      <div class="ag-w2-btns ag-ct-btns"><button type="button" class="ag-pill" data-pt-new-kind="distributor">+ Nhà phân phối</button><button type="button" class="ag-pill" data-pt-new-kind="sponsor">+ Nhà tài trợ</button></div>
      <p class="ag-job-foot">Nhà phân phối chỉ thấy tên + số điện thoại người nhận của đơn đủ thùng (nhóm đã đồng ý gửi). Nhà tài trợ chỉ thấy số người, số mã — không thấy tên, số điện thoại hay nhóm.</p></div>`;
  }

  async function savePageForm(form) {
    const fd = new FormData(form);
    const body = Object.fromEntries(["name", "legal_name", "tax_code", "phone", "contract_on"].map((k) => [k, String(fd.get(k) || "").trim()]));
    body.kind = form.dataset.pgKind;
    body.link_id = Number(fd.get("link_id")) || 0;
    const id = Number(form.dataset.pgForm);
    try {
      const saved = await adminFetch(id ? `/api/admin/partner-pages/${id}` : "/api/admin/partner-pages", { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
      adminState.pgNew = "";
      adminState.pgEdit = 0;
      adminState.pgOpen = saved.id;
      showToast("Đã lưu");
      await loadPartnersAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  function copyPartnerLink(param, token, who) {
    const link = `${location.origin}/?${param}=${token}`;
    (navigator.clipboard?.writeText ? navigator.clipboard.writeText(link) : Promise.reject())
      .then(() => showToast(`Đã chép link — chỉ gửi cho ${who}`))
      .catch(() => window.prompt(`Link trang (chỉ gửi cho ${who}):`, link));
  }

  function onPartnersAdminClick(e) {
    if (!["partners", "pages"].includes(adminState.page)) return false;
    const t = e.target;
    const go = t.closest("[data-pt-go]");
    if (go) {
      const kind = go.dataset.ptGo;
      return openAdminPage(kind === "court" ? "courts" : kind === "shop" ? "shops" : "pages");
    }
    if (t.closest("[data-pt-rotate-open]")) {
      adminState.ptRotate = !adminState.ptRotate;
      adminState.ptNew = false;
      return renderTodoPanel();
    }
    if (t.closest("[data-pt-new]")) {
      adminState.ptNew = !adminState.ptNew;
      adminState.ptRotate = false;
      return renderTodoPanel();
    }
    const newKind = t.closest("[data-pt-new-kind]");
    if (newKind) {
      const k = newKind.dataset.ptNewKind;
      adminState.ptNew = false;
      if (k === "court") {
        openAdminPage("courts");
        adminState.courtNew = true;
        return renderTodoPanel();
      }
      if (k === "shop") {
        openAdminPage("shops");
        adminState.shopNew = true;
        return renderTodoPanel();
      }
      if (adminState.page !== "pages") openAdminPage("pages");
      adminState.pgNew = k;
      adminState.pgEdit = 0;
      return renderTodoPanel();
    }
    const rot = t.closest("[data-pt-rotate]");
    if (rot) {
      const p = adminState.partners.partners.find((x) => x.id === Number(rot.dataset.ptRotate));
      if (!p || !confirm(`Đổi link của ${p.name}? Link cũ hết dùng ngay — gửi link mới cho đối tác.`)) return;
      adminFetch(`/api/admin/partners/${p.id}/rotate`, { method: "POST", body: "{}" })
        .then((r) => {
          adminState.ptRotate = false;
          copyPartnerLink(r.param, r.token, r.name);
          loadPartnersAdmin();
        })
        .catch((err) => showAdminError(err.message));
      return;
    }
    if (t.closest("[data-pg-cancel]")) {
      adminState.pgNew = "";
      adminState.pgEdit = 0;
      return renderTodoPanel();
    }
    const edit = t.closest("[data-pg-edit]");
    if (edit) {
      adminState.pgEdit = Number(edit.dataset.pgEdit);
      return renderTodoPanel();
    }
    const copy = t.closest("[data-pg-copy]");
    if (copy) {
      const p = adminState.pages.partners.find((x) => x.id === Number(copy.dataset.pgCopy));
      if (p) copyPartnerLink("doitac", p.token, PARTNER_KIND[p.kind].toLowerCase());
      return;
    }
    const act = t.closest("[data-pg-act]");
    if (act) {
      act.disabled = true;
      adminFetch(`/api/admin/partner-pages/${act.dataset.pgId}/${act.dataset.pgAct}`, { method: "POST", body: "{}" })
        .then(() => loadPartnersAdmin())
        .catch((err) => {
          act.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    const row = t.closest("[data-pg-open]");
    if (row) {
      const id = Number(row.dataset.pgOpen);
      adminState.pgOpen = adminState.pgOpen === id ? 0 : id;
      return renderTodoPanel();
    }
    return false;
  }

  // ----- Đợt 3: Gói doanh nghiệp (DN5) -----
  const COMPANY_TAG = { asked: ["is-wait", "Báo giá"], trial: ["is-ok", "Dùng thử"], active: ["is-ok", "Đang dùng"], off: ["", "Đã tắt"] };

  async function loadCompanyAdmin() {
    try {
      adminState.company = await adminFetch("/api/admin/company-plans");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (adminState.page === "company" || adminState.tab === "todo") renderTodoPanel();
  }

  function companyJobRowHtml() {
    const d = adminState.company;
    if (!d) return "";
    const asked = d.plans.filter((p) => p.status === "asked").length;
    return `<button type="button" class="ag-job ag-job-main" data-admin-page="company"><span class="ag-job-ico is-sky">${iconImg("office")}</span>
      <span class="ag-job-text"><b>Gói doanh nghiệp</b><small>${escapeHtml(`${d.using} CLB đang dùng${d.enabled ? "" : " · công tắc đang tắt"}`)}</small></span>${asked ? `<span class="ag-tag is-wait">Báo giá ${asked}</span>` : ""}<span class="ag-job-chev" aria-hidden="true">›</span></button>`;
  }

  function companyPageHtml() {
    const d = adminState.company;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const off = d.enabled ? "" : '<p class="ag-note">Công tắc “Gói doanh nghiệp” đang tắt (Cài đặt → Công tắc tính năng) — chưa nhóm nào thấy, chưa cho dùng thử được.</p>';
    const rows = d.plans
      .map((p) => {
        const [cls, text] = COMPANY_TAG[p.status] || ["", p.status];
        const open = adminState.coOpen === p.group_id;
        const acts = [
          p.status !== "trial" ? `<button type="button" class="ag-pill ag-go" data-co-act="trial" data-co-id="${p.group_id}">Cho dùng thử 30 ngày</button>` : "",
          p.status !== "active" ? `<button type="button" class="ag-pill" data-co-act="active" data-co-id="${p.group_id}" ${d.invoice_ready ? "" : "disabled"}>Đang dùng (có hoá đơn)</button>` : "",
          p.status !== "off" ? `<button type="button" class="ag-pill" data-co-act="off" data-co-id="${p.group_id}">Tắt</button>` : "",
        ].join("");
        return `<button type="button" class="ag-job" data-co-open="${p.group_id}"><span class="ag-sqav ag-sq${p.group_id % 5}" aria-hidden="true">${escapeHtml(w2Initials(p.company))}</span>
          <span class="ag-job-text"><b>${escapeHtml(p.company)}</b><small>${escapeHtml(`${p.group} · ${p.employees}/${p.regulars} nhân viên · ${p.mode_text}`)}</small></span><span class="ag-tag ${cls}">${text}</span></button>
          ${
            open
              ? `<div class="ag-tube-detail"><ul class="ag-ct-checks">
                  <li>${escapeHtml(p.status === "trial" ? `Dùng thử tới ${p.trial_until}` : p.status === "active" ? "Đang dùng gói trả tiền" : p.status === "off" ? "Đã tắt" : "Trưởng nhóm vừa hỏi — gọi báo giá, gửi mẫu hợp đồng")}</li>
                  <li>${escapeHtml(p.month_cap ? `Tối đa ${p.month_cap.toLocaleString("vi-VN")}đ mỗi tháng` : "Không đặt mức tối đa mỗi tháng")}</li>
                  ${p.enabled ? "" : '<li class="is-w">Trưởng nhóm đang tắt “Công ty hỗ trợ”</li>'}
                </ul><div class="ag-check-act ag-ct-act">${acts}</div></div>`
              : ""
          }`;
      })
      .join("");
    return `<div class="ag-subpage">${off}
      <div class="ag-kpis ag-w2-kpis"><div class="ag-kpi ag-glass"><small>Đang dùng</small><b>${d.using}</b><em>${d.trials} dùng thử · ${d.paid} trả tiền</em></div>
        <div class="ag-kpi ag-glass"><small>Nhân viên</small><b>${d.employees}</b><em>đã đồng ý có tên</em></div></div>
      <h3 class="ag-section-title">Trước khi bán</h3>
      <div class="ag-jobs ag-w2-pad"><ul class="ag-ct-checks">
        <li>Giá gói: ${d.price.toLocaleString("vi-VN")}đ/tháng mỗi CLB</li>
        <li>Mẫu hợp đồng với công ty</li>
        <li class="${d.invoice_ready ? "" : "is-x"}">Hoá đơn: ${d.invoice_ready ? "đã xuất được" : "cần hộ kinh doanh hoặc công ty để xuất"}</li>
      </ul></div>
      <h3 class="ag-section-title">Yêu cầu · ${d.plans.length}</h3>
      <div class="ag-jobs">${rows || '<p class="ag-note">Chưa có CLB nào hỏi.</p>'}</div>
      <p class="ag-job-foot">Công ty trả tiền gói cho SmashPay; tiền sân công ty hỗ trợ đi thẳng từ công ty tới thủ quỹ CLB, SmashPay không giữ. Chưa xuất được hoá đơn thì chỉ cho dùng thử.</p>
    </div>`;
  }

  function onCompanyAdminClick(e) {
    if (adminState.page !== "company") return false;
    const t = e.target;
    const act = t.closest("[data-co-act]");
    if (act) {
      const a = act.dataset.coAct;
      if (a === "off" && !confirm("Tắt gói doanh nghiệp của nhóm này? Từ buổi sau mọi người chia như thường; buổi đã chốt giữ nguyên.")) return;
      act.disabled = true;
      adminFetch(`/api/admin/company-plans/${act.dataset.coId}/${a}`, { method: "POST", body: "{}" })
        .then((d) => {
          adminState.company = d;
          renderTodoPanel();
        })
        .catch((err) => {
          act.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    const row = t.closest("[data-co-open]");
    if (row) {
      const id = Number(row.dataset.coOpen);
      adminState.coOpen = adminState.coOpen === id ? 0 : id;
      return renderTodoPanel();
    }
    return false;
  }

  // ----- Đợt 3: Ảnh sân (AS7) — duyệt theo lưới, chỉ bấm ảnh sai -----
  // Images need the admin header, so they are fetched and shown as blob URLs (an <img> cannot send it).
  const cphBlobs = new Map();

  async function loadCourtPhotosAdmin() {
    try {
      adminState.cphotos = await adminFetch("/api/admin/court-photos");
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
    if (["partners", "courtphotos"].includes(adminState.page)) renderTodoPanel();
  }

  function cphAdminImgs() {
    document.querySelectorAll("img[data-cph-admin-img]").forEach(async (img) => {
      const id = img.dataset.cphAdminImg;
      if (cphBlobs.has(id)) {
        img.src = cphBlobs.get(id);
        return;
      }
      try {
        const res = await fetch(`/api/admin/court-photos/${id}/img`, { credentials: "same-origin", headers: { "X-SmashPay-Admin": "1" } });
        if (!res.ok) return;
        const url = URL.createObjectURL(await res.blob());
        cphBlobs.set(id, url);
        img.src = url;
      } catch (_) {}
    });
  }

  function cphWhen(photos) {
    const last = photos.map((p) => String(p.taken_at || "").slice(0, 10)).sort().pop() || "";
    if (last === (adminState.today || vnToday())) return "hôm nay";
    return last ? `${last.slice(8, 10)}/${last.slice(5, 7)}` : "";
  }

  function courtPhotosRowHtml() {
    const d = adminState.cphotos;
    if (!d) return "";
    const n = d.pending.reduce((a, p) => a + p.photos.length, 0);
    const sub = [`${n} ảnh chờ duyệt`, d.reports.length ? `${d.reports.length} sân bị báo khác ảnh` : "", d.old.length ? `${d.old.length} sân sắp quá 90 ngày` : ""].filter(Boolean).join(" · ");
    return `<button type="button" class="ag-job" data-admin-page="courtphotos"><span class="ag-job-ico is-sky">${iconImg("picture")}</span>
      <span class="ag-job-text"><b>Ảnh sân</b><small>${escapeHtml(sub)}</small></span>${n ? `<span class="ag-tag is-wait">Chờ duyệt ${n}</span>` : ""}<span class="ag-job-chev" aria-hidden="true">›</span></button>`;
  }

  function courtPhotosPageHtml() {
    const d = adminState.cphotos;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const rej = adminState.cphReject || (adminState.cphReject = {});
    const reasons = d.reject_reasons || [];
    const reasonLabel = (k) => (reasons.find((r) => r.key === k) || {}).label || k;
    const groups = d.pending
      .map((g) => {
        const tiles = g.photos
          .map(
            (p) => `<button type="button" class="ag-cph-tile${rej[p.id] ? " is-bad" : ""}" data-cph-pick="${p.id}"><span class="ag-cph-pic"><img data-cph-admin-img="${p.id}" alt="" />${
              rej[p.id] ? `<span class="ag-cph-tag">Không duyệt</span>` : ""
            }</span><small>${escapeHtml(p.label)}</small></button>`
          )
          .join("");
        const active = g.photos.find((p) => p.id === adminState.cphActive && rej[p.id]);
        const chips = active
          ? `<div class="ag-cph-why">${reasons.map((r) => `<button type="button" class="${rej[active.id] === r.key ? "is-on" : ""}" data-cph-reason="${r.key}">${escapeHtml(r.label)}</button>`).join("")}</div>`
          : "";
        const bad = g.photos.filter((p) => rej[p.id]);
        const good = g.photos.length - bad.length;
        const label = [good ? `Duyệt ${good} ảnh` : "", bad.length ? `trả lại ${bad.map((p) => p.label).join(", ")}` : ""].filter(Boolean).join(" · ");
        return `<div class="ag-jobs">
          <div class="ag-job"><span class="ag-sqav ag-sq${g.partner_id % 5}" aria-hidden="true">${escapeHtml(w2Initials(g.name))}</span><span class="ag-job-text"><b>${escapeHtml(g.name)}</b><small>${g.photos.length} ảnh mới · chụp ${cphWhen(g.photos)}</small></span><span class="ag-tag is-wait">Chờ duyệt</span></div>
          <div class="ag-cph-grid">${tiles}</div>${chips}
          <ul class="ag-ct-checks"><li>Chụp trong app bằng tài khoản chủ sân, có số sân và ngày</li><li class="is-w">Bạn xem: số trên biển có khớp số sân đã chọn? có người? có chữ?</li></ul>
          <div class="ag-check-act ag-ct-act"><button type="button" class="ag-pill ag-go" data-cph-decide="${g.partner_id}">${escapeHtml(label || "Duyệt")}</button></div>
        </div>`;
      })
      .join("");
    const reports = d.reports
      .map(
        (r) => `<div class="ag-jobs"><div class="ag-job"><span class="ag-sqav ag-sq${r.partner_id % 5}" aria-hidden="true">${escapeHtml(w2Initials(r.name))}</span>
          <span class="ag-job-text"><b>${escapeHtml(r.name)} · ${escapeHtml(r.court)}</b><small>${r.count} người báo · 30 ngày qua</small></span>${r.hidden ? '<span class="ag-tag is-wait">Đã ẩn ảnh</span>' : ""}</div>
          <p class="ag-job-foot ag-cph-foot">${escapeHtml(r.reasons.join(" · "))}. ${r.hidden ? `Chỉ ẩn ảnh ${escapeHtml(r.court)}, sân khác giữ nguyên. Đã nhắc sân chụp lại.` : `Đủ ${d.hide_reports} người khác nhau thì ảnh tự ẩn.`}</p></div>`
      )
      .join("");
    const old = d.old
      .map(
        (o) => `<div class="ag-job"><span class="ag-sqav ag-sq${o.partner_id % 5}" aria-hidden="true">${escapeHtml(w2Initials(o.name))}</span><span class="ag-job-text"><b>${escapeHtml(o.name)}</b><small>${o.count} ảnh · ${o.age} ngày · sân thấy nhắc từ 75 ngày</small></span><span class="ag-cph-num">${o.days_left}<small>ngày còn</small></span></div>`
      )
      .join("");
    const off = d.enabled ? "" : '<p class="ag-note">Công tắc “Sân đối tác” đang tắt — người chơi chưa thấy ảnh nào.</p>';
    return `<div class="ag-subpage">${off}
      <h3 class="ag-section-title">Chờ duyệt · ${d.pending.reduce((a, p) => a + p.photos.length, 0)} ảnh</h3>
      ${groups || '<div class="ag-jobs"><p class="ag-note">Không có ảnh nào chờ.</p></div>'}
      ${reports ? `<h3 class="ag-section-title">Người chơi báo khác ảnh · ${d.reports.length}</h3>${reports}` : ""}
      ${old ? `<h3 class="ag-section-title">Sắp quá 90 ngày · ${d.old.length}</h3><div class="ag-jobs">${old}</div>` : ""}
      <p class="ag-job-foot">Ảnh quá 90 ngày tự ẩn, không cần bạn làm gì. Ảnh bị trả lại thì sân thấy lý do và chụp lại. Tin của một sân chỉ hiện ảnh của đúng sân đó.</p>
    </div>`;
  }

  function onCourtPhotosAdminClick(e) {
    if (adminState.page !== "courtphotos") return false;
    const t = e.target;
    const rej = adminState.cphReject || (adminState.cphReject = {});
    const pick = t.closest("[data-cph-pick]");
    if (pick) {
      const id = Number(pick.dataset.cphPick);
      if (rej[id] && adminState.cphActive === id) {
        delete rej[id];
        adminState.cphActive = 0;
      } else {
        rej[id] = rej[id] || "people";
        adminState.cphActive = id;
      }
      return renderTodoPanel();
    }
    const reason = t.closest("[data-cph-reason]");
    if (reason && adminState.cphActive) {
      rej[adminState.cphActive] = reason.dataset.cphReason;
      return renderTodoPanel();
    }
    const decide = t.closest("[data-cph-decide]");
    if (decide) {
      const g = (adminState.cphotos?.pending || []).find((x) => x.partner_id === Number(decide.dataset.cphDecide));
      if (!g) return;
      const approve = g.photos.filter((p) => !rej[p.id]).map((p) => p.id);
      const reject = {};
      g.photos.filter((p) => rej[p.id]).forEach((p) => (reject[p.id] = rej[p.id]));
      decide.disabled = true;
      adminFetch("/api/admin/court-photos/decide", { method: "POST", body: JSON.stringify({ approve, reject }) })
        .then((d) => {
          adminState.cphotos = d;
          g.photos.forEach((p) => delete rej[p.id]);
          adminState.cphActive = 0;
          renderTodoPanel();
        })
        .catch((err) => {
          decide.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    return false;
  }

  function onCourtsAdminClick(e) {
    if (adminState.page !== "courts") return false;
    const t = e.target;
    if (t.closest("[data-ct-new]")) {
      adminState.courtNew = true;
      adminState.courtEdit = 0;
      adminState.courtExtra = false;
      return renderTodoPanel();
    }
    if (t.closest("[data-ct-cancel]")) {
      adminState.courtNew = false;
      adminState.courtEdit = 0;
      return renderTodoPanel();
    }
    if (t.closest("[data-ct-add-row]")) {
      adminState.courtExtra = true;
      return renderTodoPanel();
    }
    const edit = t.closest("[data-ct-edit]");
    if (edit) {
      adminState.courtEdit = Number(edit.dataset.ctEdit);
      adminState.courtExtra = false;
      return renderTodoPanel();
    }
    const copy = t.closest("[data-ct-copy]");
    if (copy) {
      const c = adminState.courts.courts.find((x) => x.id === Number(copy.dataset.ctCopy));
      if (!c) return;
      const link = `${location.origin}/?san=${c.token}`;
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(link) : Promise.reject())
        .then(() => showToast("Đã chép link trang sân — chỉ gửi cho chủ sân"))
        .catch(() => window.prompt("Link trang sân (chỉ gửi cho chủ sân):", link));
      return;
    }
    const act = t.closest("[data-ct-act]");
    if (act) {
      const action = act.dataset.ctAct;
      if (COURT_ASK[action] && !confirm(COURT_ASK[action])) return;
      act.disabled = true;
      adminFetch(`/api/admin/courts/${act.dataset.ctId}/${action}`, { method: "POST", body: "{}" })
        .then(() => loadCourtsAdmin())
        .catch((err) => {
          act.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    const row = t.closest("[data-ct-open]");
    if (row) {
      const id = Number(row.dataset.ctOpen);
      adminState.courtOpen = adminState.courtOpen === id ? 0 : id;
      return renderTodoPanel();
    }
    return false;
  }

  function challengeFormHtml(ch) {
    const v = ch || { month: "", goal: 8, title: "", sponsor: "", prize: "", use_at: "", valid_until: "", sponsor_url: "", terms_url: "", notice_no: "", contract_on: "" };
    const next = (() => {
      const t = new Date(`${adminState.today || vnToday()}T12:00:00+07:00`);
      t.setUTCMonth(t.getUTCMonth() + 1);
      return `${t.getUTCFullYear()}-${String(t.getUTCMonth() + 1).padStart(2, "0")}`;
    })();
    const f = (name, label, value, type = "text", extra = "") =>
      `<label class="admin-field"><span>${label}</span><input type="${type}" name="${name}" value="${escapeHtml(value == null ? "" : String(value))}" ${extra} /></label>`;
    return `<form class="ag-w2-form" data-ch-form="${ch ? ch.id : 0}">
      ${f("month", "Tháng", v.month || next, "month", "required")}
      ${f("goal", "Đi đủ mấy buổi", v.goal, "number", 'min="1" max="31" required')}
      ${f("title", "Tên thử thách (trống = “Đi đủ N buổi”)", v.title)}
      ${f("sponsor", "Nhà tài trợ", v.sponsor, "text", 'maxlength="60"')}
      ${f("prize", "Quà", v.prize, "text", 'maxlength="120" placeholder="VD: Mã giảm 100.000đ"')}
      ${f("use_at", "Dùng ở đâu", v.use_at, "text", 'maxlength="120"')}
      ${f("valid_until", "Mã dùng tới ngày", v.valid_until, "date")}
      ${f("sponsor_url", "Link của nhà tài trợ (https)", v.sponsor_url, "url")}
      ${f("terms_url", "Link thể lệ đầy đủ (https)", v.terms_url, "url")}
      ${f("notice_no", "Số thông báo khuyến mại của hãng", v.notice_no, "text", 'maxlength="60"')}
      ${f("contract_on", "Ngày ký hợp đồng với nhà tài trợ", v.contract_on, "date")}
      <button type="submit" class="ag-pill ag-go">Lưu</button>
    </form>`;
  }

  function challengePageHtml() {
    if (!adminState.challenges) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const ch = currentChallenge();
    if (!ch || adminState.challengeNew) {
      return `<div class="ag-subpage"><h3 class="ag-section-title">Thử thách mới</h3><div class="ag-jobs ag-w2-pad">${challengeFormHtml(null)}</div>
        <p class="ag-job-foot">Nhà tài trợ gửi mã quà và tự làm thông báo khuyến mại với Sở Công Thương. Đủ giấy tờ, mã và thể lệ thì mới mở được.</p></div>`;
    }
    const list = adminState.challenges.challenges;
    const chips = list.length > 1
      ? `<div class="ag-chips">${list.map((c) => `<button type="button" class="ag-pill${c.id === ch.id ? " is-on" : ""}" data-ch-pick="${c.id}">Tháng ${c.month_no}/${c.month.slice(0, 4)}</button>`).join("")}</div>`
      : "";
    const before = ch.status === "draft"
      ? `<h3 class="ag-section-title">Trước khi mở</h3><div class="ag-jobs"><ul class="ag-checks ag-w2-checks">${ch.open_checks
          .map((c) => `<li class="${c.ok ? (c.key === "month" ? "w" : "") : "x"}">${escapeHtml(c.text)}</li>`)
          .join("")}</ul>
          <div class="ag-check-act ag-w2-act"><button type="button" class="ag-pill ag-go" data-ch-status="open" ${ch.open_checks.every((c) => c.ok) ? "" : "disabled"}>Mở thử thách</button></div></div>`
      : `<div class="ag-jobs ag-w2-gap"><div class="ag-job"><span class="ag-job-ico is-${ch.status === "open" ? "mint" : "grey"}">${iconImg("calendar")}</span>
          <span class="ag-job-text"><b>${ch.status === "open" ? "Đang mở" : "Đã đóng"}</b><small>${escapeHtml(ch.starts ? `${w2Dm(ch.starts)} – ${w2Dm(ch.ends)}` : "")} · còn ${ch.codes_left}/${ch.codes} mã</small></span>
          ${ch.status === "open" ? '<button type="button" class="ag-job-pill" data-ch-status="closed">Đóng</button>' : ""}</div></div>`;
    const review = ch.review
      .map(
        (e) => `<div class="ag-jobs"><div class="ag-job"><span class="ag-sqav ag-sq${e.id % 5}" aria-hidden="true">A${e.id % 10}</span>
          <span class="ag-job-text"><b>Người chơi ${escapeHtml(e.label)} · ${e.count}/${e.goal} buổi</b><small>${e.status === "no_codes" ? "Đã đạt nhưng hết mã lúc đó" : `Đạt lúc ${escapeHtml(String(e.reached_at || "").slice(11, 16))} ${escapeHtml(w2Day(e.reached_at))}`}</small></span>
          <span class="ag-tag is-wait">Cần xem</span></div>
          <ul class="ag-checks">${e.checks.map((c) => `<li class="${c.ok ? "" : "x"}">${escapeHtml(c.text)}</li>`).join("")}</ul>
          <div class="ag-check-act"><button type="button" class="ag-pill" data-ch-entry="decline" data-ch-entry-id="${e.id}">Không phát</button><button type="button" class="ag-pill ag-go" data-ch-entry="give" data-ch-entry-id="${e.id}">Vẫn phát</button></div></div>`
      )
      .join("");
    const auto = ch.given - 0;
    return `<div class="ag-subpage">${chips}
      <div class="ag-kpis ag-w2-kpis"><div class="ag-kpi ag-glass"><small>Tham gia</small><b>${ch.joined}</b><em>người</em></div>
        <div class="ag-kpi ag-glass"><small>Đã đạt</small><b>${ch.given}</b><em>mã đã phát</em></div></div>
      ${before}
      ${review ? `<h3 class="ag-section-title">Cần bạn xem · ${ch.review.length}</h3>${review}` : ""}
      ${auto ? `<h3 class="ag-section-title">Đã phát · ${auto}</h3><div class="ag-jobs"><div class="ag-job"><span class="ag-job-ico is-amber">${iconImg("cup")}</span>
        <span class="ag-job-text"><b>${auto} người đã nhận mã</b><small>Mã gửi ngay trong app · còn ${ch.codes_left} mã${ch.declined ? ` · ${ch.declined} không phát` : ""}</small></span></div></div>` : ""}
      ${review ? '<p class="ag-job-foot">Không phát: người đó thấy “Chưa phát được mã lần này, SmashPay sẽ liên hệ”. Không nêu lý do nghi ngờ.</p>' : ""}
      <h3 class="ag-section-title">Mã quà</h3>
      <div class="ag-jobs ag-w2-pad"><label class="admin-field"><span>Dán mã quà (mỗi dòng một mã)</span><textarea rows="4" data-ch-codes></textarea></label>
        <button type="button" class="ag-pill ag-go" data-ch-add-codes>Thêm mã</button></div>
      <details class="ag-jobs ag-w2-more"><summary class="ag-job ag-job-main"><span class="ag-job-ico is-amber">${iconImg("ticket")}</span>
        <span class="ag-job-text"><b>${escapeHtml(ch.sponsor || "Nhà tài trợ")} · ${escapeHtml(ch.title)}</b><small>Sửa thông tin, giấy tờ, thể lệ</small></span><span class="ag-job-chev" aria-hidden="true">›</span></summary>
        <div class="ag-w2-pad">${challengeFormHtml(ch)}</div></details>
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-ch-new>+ Thử thách tháng khác</button></div>
    </div>`;
  }

  function roundFormHtml(r) {
    const v = r || { seller: "", seller_legal: "", seller_tax: "", seller_policy_url: "", fee_pct: 3, close_at: "", deliver_from: "", deliver_to: "", items: [] };
    const items = (v.items && v.items.length ? v.items : [{ brand: "", price_per_tube: "", box_tubes: 50, per_tube: 12 }]).concat(adminState.roundExtra ? [{ brand: "", price_per_tube: "", box_tubes: 50, per_tube: 12 }] : []);
    const f = (name, label, value, type = "text", extra = "") =>
      `<label class="admin-field"><span>${label}</span><input type="${type}" name="${name}" value="${escapeHtml(value == null ? "" : String(value))}" ${extra} /></label>`;
    return `<form class="ag-w2-form" data-gb-form="${r ? r.id : 0}">
      ${f("seller", "Tên gọi nhà phân phối (hiện cho người chơi)", v.seller, "text", 'maxlength="60" required')}
      ${f("seller_legal", "Tên công ty", v.seller_legal, "text", 'maxlength="120"')}
      ${f("seller_tax", "Mã số thuế", v.seller_tax, "text", 'maxlength="20"')}
      ${f("seller_policy_url", "Link chính sách đổi trả (https)", v.seller_policy_url, "url")}
      ${f("fee_pct", "Phí giới thiệu SmashPay nhận (%)", v.fee_pct, "number", 'min="0" max="30" step="0.5"')}
      ${f("close_at", "Giờ chốt", String(v.close_at || "").replace(" ", "T"), "datetime-local", "required")}
      ${f("deliver_from", "Giao từ ngày", v.deliver_from, "date")}
      ${f("deliver_to", "Giao tới ngày", v.deliver_to, "date")}
      <p class="ag-note">Loại cầu · thùng tối thiểu</p>
      ${items
        .map(
          (it, i) => `<div class="ag-w2-item" data-gb-item-row="${it.id || 0}">
            <input type="text" name="brand_${i}" value="${escapeHtml(it.brand || "")}" placeholder="Loại cầu" maxlength="60" aria-label="Loại cầu" />
            <input type="number" name="price_${i}" value="${it.price_per_tube || ""}" placeholder="Giá / ống" min="1000" aria-label="Giá mỗi ống" />
            <input type="number" name="box_${i}" value="${it.box_tubes || 50}" min="1" max="500" aria-label="Số ống một thùng" />
            <input type="number" name="per_${i}" value="${it.per_tube || 12}" min="1" max="24" aria-label="Số quả một ống" />
            <input type="hidden" name="id_${i}" value="${it.id || ""}" /></div>`
        )
        .join("")}
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-gb-add-item>+ Thêm loại cầu</button><button type="submit" class="ag-pill ag-go">Lưu đợt</button></div>
    </form>`;
  }

  function groupBuyPageHtml() {
    const data = adminState.groupBuy;
    if (!data) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const r = currentRound();
    const off = data.enabled ? "" : '<p class="ag-note">Công tắc “Mua chung cầu” đang tắt (Cài đặt → Công tắc tính năng) — người chơi chưa thấy đợt nào.</p>';
    if (!r || adminState.roundNew) {
      return `<div class="ag-subpage">${off}<h3 class="ag-section-title">Đợt mua chung mới</h3><div class="ag-jobs ag-w2-pad">${roundFormHtml(null)}</div>
        <p class="ag-job-foot">Cần hợp đồng với nhà phân phối trước. SmashPay không thu tiền, không giữ tiền: nhóm trả thẳng cho nhà phân phối khi nhận cầu.</p></div>`;
    }
    const itemsById = new Map(r.items.map((i) => [i.id, i]));
    const live = r.orders.filter((o) => o.status !== "cancelled");
    const tagOf = (o) => {
      const it = itemsById.get(o.item_id);
      if (o.status === "ordered") return it && it.tubes >= it.box_tubes ? ["ok", "Đã đồng ý gửi SĐT"] : ["wait", "Chờ đủ thùng"];
      return { confirmed: ["ok", "Đã đồng ý gửi SĐT"], delivered: ["ok", "Đã giao"], received: ["ok", "Nhóm đã nhận"], short: ["wait", "Không đủ thùng"] }[o.status] || ["wait", o.status];
    };
    const rows = live
      .map((o) => {
        const [tone, tag] = tagOf(o);
        const open = adminState.gbOpen === o.id;
        return `<button type="button" class="ag-job" data-gb-order-open="${o.id}"><span class="ag-sqav ag-sq${o.group_id % 5}" aria-hidden="true">${escapeHtml(w2Initials(o.group))}</span>
            <span class="ag-job-text"><b>${escapeHtml(o.group || "Nhóm")} · #${o.group_id}</b><small>${o.tubes} ống ${escapeHtml(o.brand)} · ${escapeHtml(o.venue || "chưa ghi sân")}${o.deliver_on ? ` · ${w2Dm(o.deliver_on)}` : ""}</small></span>
            <span class="ag-tag is-${tone}">${tag}</span></button>${
          open
            ? `<div class="ag-tube-detail"><p><b>${escapeHtml(o.recipient || "")}</b> · ${escapeHtml(o.phone || "đã xoá số")}${o.phone ? contactLinks(o.phone) : ""}<br>${vnd(o.total)} · đồng ý gửi SĐT lúc ${escapeHtml(String(o.consent_at || "").slice(11, 16))} ${escapeHtml(w2Dm(o.consent_at))}</p>
                ${o.status === "confirmed" || o.status === "ordered" ? `<div class="ag-check-act"><button type="button" class="ag-pill" data-gb-order-act="cancel" data-gb-order-id="${o.id}">Huỷ đơn</button>${o.status === "confirmed" ? `<button type="button" class="ag-pill ag-go" data-gb-order-act="delivered" data-gb-order-id="${o.id}">✓ Đã giao</button>` : ""}</div>` : ""}</div>`
            : ""
        }`;
      })
      .join("");
    const second =
      r.status === "draft"
        ? '<button type="button" class="ag-pill ag-go" data-gb-round="open">Mở đợt</button>'
        : r.status === "open"
        ? '<button type="button" class="ag-pill ag-go" data-gb-round="close">Chốt đợt ngay</button>'
        : r.status === "closed"
        ? '<button type="button" class="ag-pill ag-go" data-gb-round="delivered">Đã giao hết</button>'
        : "";
    return `<div class="ag-subpage">${off}
      <div class="ag-kpis ag-w2-kpis">${r.items
        .map((i) => `<div class="ag-kpi ag-glass"><small>${escapeHtml(i.brand)}</small><b>${i.tubes}/${i.box_tubes}</b><em>ống · ${i.groups} nhóm</em></div>`)
        .join("")}</div>
      <h3 class="ag-section-title">Đơn · ${live.length} nhóm</h3>
      ${rows ? `<div class="ag-jobs">${rows}</div>` : '<p class="ag-note">Chưa có nhóm nào đặt.</p>'}
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-gb-copy ${live.length ? "" : "disabled"}>Chép danh sách</button>${second}</div>
      <h3 class="ag-section-title">Đối tác</h3>
      <details class="ag-jobs ag-w2-more"><summary class="ag-job ag-job-main"><span class="ag-job-ico is-mint">${iconImg("tube")}</span>
        <span class="ag-job-text"><b>${escapeHtml(r.seller)} · phí giới thiệu ${Number(r.fee_pct)}%</b><small>${escapeHtml([r.seller_tax ? `MST ${r.seller_tax}` : "Chưa có MST", r.fee ? `đợt này ước ~${vnd(r.fee)}` : ""].filter(Boolean).join(" · "))}</small></span><span class="ag-job-chev" aria-hidden="true">›</span></summary>
        <div class="ag-w2-pad">${roundFormHtml(r)}</div></details>
      <p class="ag-job-foot">Danh sách gửi nhà phân phối chỉ có tên + số điện thoại người nhận đã đồng ý, sân, ngày, số ống. Tiền nhóm trả thẳng cho nhà phân phối. Số điện thoại tự xoá 30 ngày sau khi giao.</p>
      <div class="ag-w2-btns">${r.status === "draft" || r.status === "open" ? '<button type="button" class="ag-pill" data-gb-round="cancel">Huỷ đợt</button>' : ""}<button type="button" class="ag-pill" data-gb-new>+ Đợt mới</button></div>
    </div>`;
  }

  function marketPageHtml() {
    const d = adminState.market;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    if (d.off) return '<div class="ag-subpage"><p class="ag-note">Báo cáo thị trường đang tắt. Bật công tắc “Báo cáo thị trường” ở Cài đặt khi luật sư đã đọc báo cáo và câu xin đồng ý.</p></div>';
    const chips = `<div class="ag-chips">${(d.months || [])
      .map((m) => `<button type="button" class="ag-pill${m === d.month ? " is-on" : ""}" data-market-month="${m}">Tháng ${Number(m.slice(5))}/${m.slice(0, 4)}</button>`)
      .join("")}</div>`;
    const prices = d.prices
      .map((p) =>
        p.hidden
          ? `<div class="ag-job"><span class="ag-job-text"><b>${escapeHtml(p.brand)}</b><small>dưới ${d.min_groups} nhóm</small></span><span class="ag-num">ẩn<small>chưa đủ nhóm</small></span></div>`
          : `<div class="ag-job"><span class="ag-job-text"><b>${escapeHtml(p.brand)}</b><small>${p.groups} nhóm · ${w2K(p.low)}–${w2K(p.high)}</small></span><span class="ag-num">${w2K(p.median)}<small>trung vị / ống</small></span></div>`
      )
      .join("");
    const top = Math.max(1, ...d.share.brands.map((b) => b.pct));
    const share = d.share.brands
      .map((b) => `<div class="ag-job"><span class="ag-job-text"><b>${escapeHtml(b.brand)}</b><i class="ag-use"><i style="width:${Math.round((b.pct / top) * 100)}%"></i></i></span><span class="ag-num">${b.pct}%<small>số nhóm</small></span></div>`)
      .join("");
    const cell = (c, label, unit) =>
      c.hidden
        ? `<div class="ag-job"><span class="ag-job-text"><b>${label}</b><small>dưới ${d.min_groups} nhóm</small></span><span class="ag-num">ẩn<small>chưa đủ nhóm</small></span></div>`
        : `<div class="ag-job"><span class="ag-job-text"><b>${label}</b><small>Phần lớn nhóm ${c.low}–${c.high} ${unit}</small></span><span class="ag-num">${c.median}<small>trung vị</small></span></div>`;
    return `<div class="ag-subpage">${chips}
      <h3 class="ag-section-title">Giá ống cầu nhóm trả</h3>
      ${prices ? `<div class="ag-jobs">${prices}</div>` : '<p class="ag-note">Tháng này chưa nhóm nào ghi lần mua cầu có giá.</p>'}
      <h3 class="ag-section-title">Loại cầu các nhóm dùng</h3>
      ${d.share.hidden || !share ? `<p class="ag-note">Chưa đủ ${d.min_groups} nhóm dùng cầu trong kho.</p>` : `<div class="ag-jobs">${share}</div>`}
      <h3 class="ag-section-title">Một buổi</h3>
      <div class="ag-jobs">${cell(d.shuttles, "Số quả mỗi buổi", "quả")}${cell(d.people, "Người mỗi buổi", "người")}</div>
      <div class="ag-w2-btns"><button type="button" class="ag-pill" data-market-csv>Tải CSV</button><button type="button" class="ag-pill ag-go" data-market-print>Tải bản gửi hãng (PDF)</button></div>
      <p class="ag-job-foot">Bản tải chỉ có số tổng hợp theo tháng. Nhóm tắt “Góp số liệu ẩn danh” thì không tính. Hai nhóm chung quá nửa số máy tính là một.</p>
    </div>`;
  }

  async function adminRaw(url) {
    const res = await fetch(url, { credentials: "same-origin", headers: { "X-SmashPay-Admin": "1" } });
    if (res.status === 401) showAdminLock("Phiên đã hết sau 30 phút không dùng. Mở khóa lại để làm tiếp.");
    if (!res.ok) throw new Error("Không tải được báo cáo.");
    return res;
  }

  async function downloadMarketCsv() {
    try {
      const res = await adminRaw(`/api/admin/market-report.csv?month=${encodeURIComponent(adminState.marketMonth || "")}`);
      const blob = await res.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `smashpay-thi-truong-${adminState.marketMonth || "thang"}.csv`;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {
        URL.revokeObjectURL(a.href);
        a.remove();
      }, 1000);
    } catch (err) {
      showAdminError(err.message);
    }
  }

  async function printMarket() {
    const win = window.open("", "_blank");
    try {
      const res = await adminRaw(`/api/admin/market-report/print?month=${encodeURIComponent(adminState.marketMonth || "")}`);
      const html = await res.text();
      if (!win) throw new Error("Trình duyệt chặn cửa sổ mới — cho phép cửa sổ bật lên rồi bấm lại.");
      win.document.open();
      win.document.write(html);
      win.document.close();
      setTimeout(() => win.print(), 400);
    } catch (err) {
      if (win) win.close();
      showAdminError(err.message);
    }
  }

  function readForm(form) {
    return Object.fromEntries(new FormData(form).entries());
  }

  async function saveChallengeForm(form) {
    const v = readForm(form);
    const body = { ...v, goal: Number(v.goal) || 8 };
    try {
      const saved = await adminFetch("/api/admin/challenges", { method: "PUT", body: JSON.stringify(body) });
      adminState.challengeId = saved.id;
      adminState.challengeNew = false;
      showToast("Đã lưu thử thách");
      await loadChallengesAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  async function saveRoundForm(form) {
    const v = readForm(form);
    const items = [];
    for (let i = 0; `brand_${i}` in v; i += 1) {
      if (!String(v[`brand_${i}`]).trim()) continue;
      items.push({
        ...(v[`id_${i}`] ? { id: Number(v[`id_${i}`]) } : {}),
        brand: v[`brand_${i}`].trim(),
        price_per_tube: Number(v[`price_${i}`]) || 0,
        box_tubes: Number(v[`box_${i}`]) || 50,
        per_tube: Number(v[`per_${i}`]) || 12,
      });
    }
    const id = Number(form.dataset.gbForm) || null;
    const body = {
      ...(id ? { id } : {}),
      seller: v.seller,
      seller_legal: v.seller_legal,
      seller_tax: v.seller_tax,
      seller_policy_url: v.seller_policy_url,
      fee_pct: Number(v.fee_pct) || 0,
      close_at: String(v.close_at || "").replace("T", " ").slice(0, 16),
      deliver_from: v.deliver_from,
      deliver_to: v.deliver_to,
      items,
    };
    try {
      const saved = await adminFetch("/api/admin/group-buy/rounds", { method: "PUT", body: JSON.stringify(body) });
      adminState.roundId = saved.id;
      adminState.roundNew = false;
      adminState.roundExtra = false;
      showToast("Đã lưu đợt mua chung");
      await loadGroupBuyAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  async function challengeAdminAct(url, ask, body) {
    if (ask && !confirm(ask)) return;
    try {
      await adminFetch(url, { method: "POST", body: JSON.stringify(body || {}) });
      await loadChallengesAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  async function groupBuyAdminAct(url, ask) {
    if (ask && !confirm(ask)) return;
    try {
      await adminFetch(url, { method: "POST", body: "{}" });
      await loadGroupBuyAdmin();
    } catch (err) {
      showAdminError(err.message);
    }
  }

  function copyGroupBuyList() {
    const r = currentRound();
    if (!r) return;
    const full = new Set(r.items.filter((i) => i.tubes >= i.box_tubes).map((i) => i.id));
    const lines = r.orders
      .filter((o) => o.status === "confirmed" || (o.status === "ordered" && full.has(o.item_id)))
      .map((o) => `${o.recipient} · ${o.phone} · ${o.venue || ""}${o.deliver_on ? ` · ${w2Dm(o.deliver_on)}` : ""} · ${o.tubes} ống ${o.brand} · ${vnd(o.total)}`);
    if (!lines.length) return showToast("Chưa loại nào đủ thùng");
    const text = `Mua chung cầu · ${r.seller}\n${lines.join("\n")}`;
    (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
      .then(() => showToast(`Đã chép ${lines.length} đơn`))
      .catch(() => window.prompt("Chép danh sách:", text));
  }

  function onWave2AdminClick(e) {
    const t = e.target;
    const pick = t.closest("[data-ch-pick]");
    if (pick) {
      adminState.challengeId = Number(pick.dataset.chPick);
      return renderTodoPanel();
    }
    if (t.closest("[data-ch-new]")) {
      adminState.challengeNew = true;
      return renderTodoPanel();
    }
    const st = t.closest("[data-ch-status]");
    if (st) {
      const ch = currentChallenge();
      const open = st.dataset.chStatus === "open";
      return challengeAdminAct(`/api/admin/challenges/${ch.id}/status`, open ? `Mở Thử thách tháng ${ch.month_no}? Người chơi đăng nhập sẽ thấy thẻ thử thách ở tab Thành tích.` : "Đóng thử thách? Người đang tham gia không đếm thêm buổi.", { status: st.dataset.chStatus });
    }
    const ent = t.closest("[data-ch-entry]");
    if (ent) {
      const give = ent.dataset.chEntry === "give";
      return challengeAdminAct(`/api/admin/challenges/entries/${ent.dataset.chEntryId}/${give ? "give" : "decline"}`, give ? "Vẫn phát mã cho người này?" : "Không phát mã? Người đó chỉ thấy “Chưa phát được mã lần này, SmashPay sẽ liên hệ”.");
    }
    if (t.closest("[data-ch-add-codes]")) {
      const box = document.querySelector("[data-ch-codes]");
      const ch = currentChallenge();
      if (!box || !box.value.trim() || !ch) return;
      return adminFetch(`/api/admin/challenges/${ch.id}/codes`, { method: "POST", body: JSON.stringify({ codes: box.value }) })
        .then((res) => {
          showToast(`Đã thêm ${res.added} mã`);
          return loadChallengesAdmin();
        })
        .catch((err) => showAdminError(err.message));
    }
    if (t.closest("[data-gb-new]")) {
      adminState.roundNew = true;
      return renderTodoPanel();
    }
    if (t.closest("[data-gb-add-item]")) {
      adminState.roundExtra = true;
      const form = t.closest("form");
      const keep = form ? readForm(form) : null;
      renderTodoPanel();
      if (keep) {
        const again = document.querySelector(`[data-gb-form="${form.dataset.gbForm}"]`);
        if (again) {
          Object.entries(keep).forEach(([k, val]) => {
            const input = again.querySelector(`[name="${k}"]`);
            if (input) input.value = val;
          });
          again.closest("details")?.setAttribute("open", "");
        }
      }
      return;
    }
    const rnd = t.closest("[data-gb-round]");
    if (rnd) {
      const r = currentRound();
      const act = rnd.dataset.gbRound;
      const ask = {
        open: "Mở đợt mua chung? Nhóm có kho cầu sắp hết sẽ thấy gợi ý (khi công tắc bật).",
        close: "Chốt đợt ngay? Loại nào đủ thùng thì đơn được xác nhận, loại chưa đủ tự huỷ.",
        delivered: "Nhà phân phối đã giao hết? Các đơn đã xác nhận chuyển sang Đã giao.",
        cancel: "Huỷ cả đợt? Mọi đơn đang chờ bị huỷ, số điện thoại xoá ngay.",
      }[act];
      return groupBuyAdminAct(`/api/admin/group-buy/rounds/${r.id}/${act}`, ask);
    }
    const ord = t.closest("[data-gb-order-act]");
    if (ord) {
      const act = ord.dataset.gbOrderAct;
      return groupBuyAdminAct(`/api/admin/group-buy/orders/${ord.dataset.gbOrderId}/${act}`, act === "cancel" ? "Huỷ đơn này?" : "");
    }
    const row = t.closest("[data-gb-order-open]");
    if (row) {
      const id = Number(row.dataset.gbOrderOpen);
      adminState.gbOpen = adminState.gbOpen === id ? 0 : id;
      return renderTodoPanel();
    }
    if (t.closest("[data-gb-copy]")) return copyGroupBuyList();
    const month = t.closest("[data-market-month]");
    if (month) return loadMarketAdmin(month.dataset.marketMonth);
    if (t.closest("[data-market-csv]")) return downloadMarketCsv();
    if (t.closest("[data-market-print]")) return printMarket();
    return false;
  }

  function giftsRowHtml(tubes, leagueMonths) {
    const need = tubes.filter((r) => !r.ready && !r.approved).length;
    const parts = [
      need ? `${need} cần bạn xem` : "",
      tubes.length - need ? `${tubes.length - need} sẵn sàng giao` : "",
      ...leagueMonths.map((m) => `Thi đua tháng ${Number(m.month.slice(5))} chờ duyệt thưởng`),
    ].filter(Boolean);
    return `<h3 class="ag-section-title">Quà cho nhóm · ${tubes.length + leagueMonths.length}</h3>
      <div class="ag-jobs"><button type="button" class="ag-job ag-job-main" data-admin-page="tubes">
        <span class="ag-job-ico is-amber">${iconImg("tube")}</span>
        <span class="ag-job-text"><b>${tubes.length ? `${tubes.length} yêu cầu đổi ống cầu` : "Đổi ống cầu"}</b><small>${escapeHtml(parts.join(" · "))}</small></span>
        <span class="ag-job-chev" aria-hidden="true">›</span></button></div>`;
  }

  function tubeRowHtml(r, tag, tone, sub) {
    const name = r.group_name || `Nhóm #${r.group_id}`;
    const initials = name.trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toLocaleUpperCase("vi");
    return `<button type="button" class="ag-job" data-tube-open="${Number(r.id)}">
      <span class="ag-sqav ag-sq${Number(r.group_id) % 5}" aria-hidden="true">${escapeHtml(initials)}</span>
      <span class="ag-job-text"><b>${escapeHtml(name)} · #${Number(r.group_id)}</b><small>${escapeHtml(sub)}</small></span>
      <span class="ag-tag is-${tone}">${tag}</span></button>`;
  }

  function tubeContactHtml(r) {
    return `<div class="ag-tube-detail"><p><b>${escapeHtml(r.recipient || "")}</b> · ${escapeHtml(r.phone || "")}${contactLinks(r.phone)}<br>${escapeHtml(r.address || "")}${r.note ? `<br><em>${escapeHtml(r.note)}</em>` : ""}</p>
      <div class="ag-check-act"><button type="button" class="ag-pill" data-tube-act="cancel" data-tube-id="${Number(r.id)}">Không giao</button><button type="button" class="ag-pill ag-go" data-tube-act="deliver" data-tube-id="${Number(r.id)}">✓ Đã giao</button></div></div>`;
  }

  function tubesPageHtml() {
    const pending = (adminState.redemptions || []).filter((r) => r.status === "pending");
    const need = pending.filter((r) => !r.ready && !r.approved);
    const ready = pending.filter((r) => r.ready || r.approved);
    const sent = (r) => `Ống ${Number(r.tube)} quả · ${Number(r.cost)} quả · gửi ${dateShort(r.created_at)}`;
    const needHtml = need
      .map((r) => `<div class="ag-jobs">${tubeRowHtml(r, "Cần xem", "wait", sent(r))}
        <ul class="ag-checks">${(r.checks || []).map((c) => `<li class="${c.ok === false ? "x" : c.ok === null ? "w" : ""}">${escapeHtml(c.text)}</li>`).join("")}</ul>
        <div class="ag-check-act"><button type="button" class="ag-pill" data-tube-act="cancel" data-tube-id="${Number(r.id)}">Không giao</button><button type="button" class="ag-pill ag-go" data-tube-act="approve" data-tube-id="${Number(r.id)}">Vẫn giao</button></div></div>`)
      .join("");
    const readyHtml = ready.length
      ? `<div class="ag-jobs">${ready
          .map((r) => {
            const sub = r.ready ? `Ống ${Number(r.tube)} quả · ${Number(r.cost)} quả · qua cả ${(r.checks || []).length} phép kiểm` : `${sent(r)} · bạn đã cho giao`;
            return tubeRowHtml(r, r.ready ? "Sẵn sàng giao" : "Bạn cho giao", "ok", sub) + (adminState.tubeOpen === Number(r.id) ? tubeContactHtml(r) : "");
          })
          .join("")}</div>`
      : "";
    const months = (adminState.league?.months || []).filter((m) => m.pending);
    const leagueHtml = months
      .map((m) => {
        const mm = Number(m.month.slice(5));
        const wins = (m.awards || []).filter((a) => !a.approved_at).sort((a, b) => a.rank - b.rank)
          .map((a, i) => `${RANK_WORDS[a.rank - 1] || `hạng ${a.rank}`} #${Number(a.group_id)} (${Number(a.points)}${i ? "" : " quả"})`);
        return `<h3 class="ag-section-title">Thi đua tháng ${mm}</h3>
          <div class="ag-jobs"><div class="ag-job"><span class="ag-job-ico is-amber">${iconImg("cup")}</span>
          <span class="ag-job-text"><b>Duyệt thưởng tháng ${mm}</b><small>${m.clusters != null ? `${Number(m.clusters)} cụm trên bảng · ` : ""}${escapeHtml(wins.join(", "))}</small></span>
          <button type="button" class="ag-job-pill" data-league-approve="${escapeHtml(m.month)}">Duyệt</button></div></div>`;
      })
      .join("");
    return `<div class="ag-subpage">
      ${need.length ? `<h3 class="ag-section-title">Cần bạn xem · ${need.length}</h3>${needHtml}
        <p class="ag-job-foot">Không giao: quả trả lại cho nhóm, nhóm thấy “Chưa đổi được lần này, SmashPay sẽ liên hệ”. Không nêu lý do nghi ngờ.</p>` : ""}
      ${ready.length ? `<h3 class="ag-section-title">Qua hết phép kiểm · ${ready.length}</h3>${readyHtml}
        <p class="ag-job-foot">Bấm một nhóm để xem người nhận, địa chỉ. Giao xong bấm Đã giao: app xoá tên, số điện thoại, địa chỉ và thêm 1 ống vào Kho cầu của nhóm.</p>` : ""}
      ${leagueHtml ? `${leagueHtml}<p class="ag-job-foot">Quà Thi đua chỉ cộng vào Tích cầu sau khi bạn duyệt. Hai nhóm chung quá nửa số máy tính là một cụm.</p>` : ""}
      ${!pending.length && !months.length ? '<p class="ag-note">Không có yêu cầu đổi ống hay thưởng Thi đua nào đang chờ.</p>' : ""}
    </div>`;
  }

  function usagePageHtml() {
    const d = adminState.usage;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const maxOf = (unit) => Math.max(1, ...d.features.filter((f) => f.unit === unit).map((f) => f.now));
    const unitWord = (f) => (f.unit === "opens" ? "lượt mở" : "nhóm");
    const rows = d.features
      .map((f) => {
        const delta = f.now - (f.before || 0);
        return `<div class="ag-job"><span class="ag-job-text"><b>${escapeHtml(f.label)}</b><i class="ag-use"><i style="width:${Math.round((f.now / maxOf(f.unit)) * 100)}%"></i></i></span>
          <span class="ag-num">${f.now} ${unitWord(f)}<small class="${delta >= 0 ? "up" : "dn"}">${delta >= 0 ? "+" : ""}${delta} so 30 ngày trước</small></span></div>`;
      })
      .join("");
    const quiet = d.quiet
      .map((f) => {
        const note = USAGE_NOTES[f.key] || f.note || "";
        return `<div class="ag-job"><span class="ag-job-ico">${iconImg("chart")}</span><span class="ag-job-text"><b>${escapeHtml(f.label)}</b><small>0 ${unitWord(f)} · ${d.quiet_days} ngày${note ? ` · ${escapeHtml(note)}` : ""}</small></span></div>`;
      })
      .join("");
    return `<div class="ag-subpage">
      ${rows ? `<div class="ag-jobs">${rows}</div>` : '<p class="ag-note">Chưa có tính năng nào được dùng trong 60 ngày.</p>'}
      ${quiet ? `<h3 class="ag-section-title">Không nhóm nào dùng ${d.quiet_days} ngày · ${d.quiet.length}</h3><div class="ag-jobs">${quiet}</div>
        <p class="ag-job-foot">Gợi ý ẩn hoặc gỡ — bạn quyết. Gỡ hẳn thì nhờ AI làm thành một PR riêng.</p>` : ""}
    </div>`;
  }

  async function tubeAct(btn) {
    const act = btn.dataset.tubeAct;
    const id = Number(btn.dataset.tubeId);
    const ask = {
      cancel: "Không giao ống này? Quả trả lại cho nhóm. Nhóm chỉ thấy “Chưa đổi được lần này, SmashPay sẽ liên hệ”, không thấy lý do.",
      deliver: "Đã giao ống cầu này? Tên, số điện thoại, địa chỉ sẽ bị xoá và nhóm có thêm 1 ống trong Kho cầu.",
    }[act];
    if (ask && !confirm(ask)) return;
    btn.disabled = true;
    try {
      await adminFetch(`/api/admin/redemptions/${id}/${act}`, { method: "POST" });
      if (act === "approve") adminState.tubeOpen = id;
      showToast(act === "approve" ? "Đã chuyển sang Sẵn sàng giao" : act === "deliver" ? "Đã ghi giao ống cầu ✓" : "Đã không giao, quả trả lại cho nhóm");
      await loadAdminInbox();
    } catch (err) {
      btn.disabled = false;
      showAdminError(err.message);
    }
  }

  async function approveLeague(btn) {
    const month = btn.dataset.leagueApprove;
    if (!confirm(`Duyệt thưởng Thi đua tháng ${Number(month.slice(5))}? Quả sẽ cộng vào Tích cầu của các nhóm được thưởng.`)) return;
    btn.disabled = true;
    try {
      await adminFetch(`/api/admin/league-awards/${encodeURIComponent(month)}/approve`, { method: "POST" });
      showToast("Đã duyệt thưởng Thi đua ✓");
      await loadAdminInbox();
    } catch (err) {
      btn.disabled = false;
      showAdminError(err.message);
    }
  }

  // ---------- Hỗ trợ (22/12/2026, mẫu TC7): what people sent through Hỏi Bông ----------
  const SP_KIND = {
    bug: ["Lỗi", "bug", "pink", "wait"],
    scam: ["Lừa đảo", "scale", "mint", "bad"],
    complaint: ["Khiếu nại", "scale", "mint", "wait"],
    idea: ["Góp ý", "foryou", "mint", "grey"],
    ask: ["Câu hỏi", "rulebook", "mint", "grey"],
  };
  const SP_TABS = [["open", "Chờ trả lời"], ["answered", "Đã trả lời"], ["done", "Xong"]];
  const spBlobs = new Map();
  const spDrafts = {}; // what is being typed survives a reload of the inbox
  const spOneLine = (t) => String(t.messages[0]?.text || "").replace(/\s+/g, " ").trim();
  const spWho = (t) => `${t.name ? `${t.name} · ` : ""}${t.group_id ? `nhóm số ${Number(t.group_id)}` : "Một máy ngoài nhóm"} · ${relativeTime(t.updated_at).toLowerCase()}`;
  const spText = (s) => escapeHtml(s).replace(/\n/g, "<br>");

  async function loadSupportAdmin() {
    try {
      adminState.support = await adminFetch("/api/admin/support");
      renderAdminBadge();
      if (adminState.page === "support") renderAdminPage();
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
  }

  // ---------- Yêu cầu dữ liệu + Sổ đồng ý (22/12/2026, mẫu DL6) ----------
  const drDrafts = {};
  const drShort = (iso) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
  const drSent = (r) => relativeDay(r.at).toLowerCase();
  const drLeft = (r) => (r.status === "done" ? "Đã trả lời" : r.days_left < 0 ? "Quá hạn" : r.days_left === 0 ? "Hạn hôm nay" : `Còn ${r.days_left} ngày`);

  async function loadDataAdmin() {
    try {
      adminState.dataReq = await adminFetch("/api/admin/data-requests");
      renderAdminBadge();
      if (["data", "consents"].includes(adminState.page)) renderAdminPage();
    } catch (err) {
      if (err.status !== 401) showAdminError(err.message);
    }
  }

  // Waiting requests sit in "Cần xử lý"; with none, the row stays as the way to the consent book.
  function dataJobRowHtml() {
    const d = adminState.dataReq;
    if (!d) return "";
    const next = d.items.find((r) => r.status !== "done");
    const sub = next ? `${drLeft(next)} · ${next.text.replace(/\s+/g, " ")}` : `Không có yêu cầu nào · đã lưu ${Number(d.consents).toLocaleString("vi-VN")} lượt đồng ý`;
    return `<div class="ag-jobs ag-sp-job"><button type="button" class="ag-job ag-job-main" data-admin-page="data"><span class="ag-job-ico is-${next ? "amber" : "mint"}">${iconImg(next ? "clock" : "shield")}</span>
      <span class="ag-job-text"><b>${d.waiting ? `Yêu cầu dữ liệu · ${d.waiting}` : "Yêu cầu dữ liệu"}</b><small>${escapeHtml(sub)}</small></span><span class="ag-job-chev" aria-hidden="true">›</span></button></div>`;
  }

  function dataItemHtml(r) {
    const open = adminState.dataOpen === r.id;
    const who = [r.name, r.group_id && `nhóm số ${Number(r.group_id)}`, r.status === "done" ? `trả lời ${drShort(r.answered_at)}` : `gửi ${drSent(r)}`].filter(Boolean).join(" · ");
    const waiting = r.status !== "done";
    const head = `<button type="button" class="ag-job ag-job-main" data-dr-open="${r.id}" aria-expanded="${open}"><span class="ag-job-ico is-${waiting ? "amber" : "mint"}">${iconImg("clock")}</span>
      <span class="ag-job-text"><b>${escapeHtml(r.text.replace(/\s+/g, " "))}</b><small>${escapeHtml(who)}</small></span><span class="ag-tag is-${!waiting ? "ok" : r.days_left < 0 ? "bad" : "wait"}">${drLeft(r)}</span></button>`;
    if (!open) return head;
    return `${head}<div class="ag-sp-open">
      <p class="ag-dr-quote">“${escapeHtml(r.text)}”</p>
      <p class="ag-sp-facts">Muốn: ${escapeHtml(r.label.toLowerCase())}${waiting ? ` · ${r.status === "more" ? "đã xin thêm giờ, " : ""}làm xong trước ${drShort(r.due)}` : ""}</p>
      ${r.more_reason ? `<p class="ag-sp-facts">Lý do cần thêm giờ: ${escapeHtml(r.more_reason)}</p>` : ""}
      ${
        waiting
          ? `<textarea id="ag-dr-text" data-dr-draft="${r.id}" rows="2" maxlength="1500" placeholder="Viết câu trả lời" aria-label="Câu trả lời">${escapeHtml(drDrafts[r.id] || "")}</textarea>
      <div class="ag-sp-act">${r.can_extend ? `<button type="button" class="ag-pill" data-dr-send="more" data-id="${r.id}">Cần thêm giờ</button>` : ""}<i></i><button type="button" class="ag-pill ag-go" data-dr-send="reply" data-id="${r.id}">Trả lời · Đã làm xong</button></div>`
          : `<p class="ag-dr-quote">${escapeHtml(r.reply)}</p>`
      }</div>`;
  }

  function dataPageHtml() {
    const d = adminState.dataReq;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const waiting = d.items.filter((r) => r.status !== "done");
    const done = d.items.filter((r) => r.status === "done");
    return `<div class="ag-subpage ag-sp">
      ${waiting.length ? `<div class="ag-jobs">${waiting.map(dataItemHtml).join("")}</div>` : '<p class="ag-note">Không có yêu cầu nào đang chờ. Yêu cầu mới sẽ hiện ở đây và ở số đỏ trên Hôm nay.</p>'}
      <h3 class="ag-section-title">Hạn theo luật, app tự đếm</h3>
      <div class="ag-jobs">${d.terms.map(([k, v]) => `<div class="ag-job ag-dr-term"><span class="ag-job-text"><b>${escapeHtml(k)}</b></span><b>${escapeHtml(v)}</b></div>`).join("")}</div>
      <h3 class="ag-section-title">Sổ đồng ý</h3>
      <div class="ag-jobs"><button type="button" class="ag-job ag-job-main" data-admin-page="consents"><span class="ag-job-ico is-mint">${iconImg("rulebook")}</span><span class="ag-job-text"><b>Đã lưu ${Number(d.consents).toLocaleString("vi-VN")} lượt đồng ý</b><small>Máy nào, lúc nào, đồng ý điều gì</small></span><span class="ag-job-chev" aria-hidden="true">›</span></button>
        <button type="button" class="ag-job ag-job-main" data-dr-csv><span class="ag-job-ico is-mint">${iconImg("copy")}</span><span class="ag-job-text"><b>Tải sổ để nộp kèm hồ sơ</b></span><span class="ag-job-chev" aria-hidden="true">›</span></button></div>
      ${done.length ? `<h3 class="ag-section-title">Đã trả lời · ${done.length}</h3><div class="ag-jobs">${done.map(dataItemHtml).join("")}</div>` : ""}
    </div>`;
  }

  function consentsPageHtml() {
    const d = adminState.dataReq;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    return `<div class="ag-subpage ag-sp">${
      d.recent.length
        ? `<div class="ag-jobs">${d.recent.map((r) => `<div class="ag-job"><span class="ag-job-text"><b>${escapeHtml(r.action)} · ${escapeHtml(r.what)}</b><small>Máy ${escapeHtml(r.phone)} · ${drShort(r.at)} ${r.at.slice(11, 16)}${r.age ? ` · ${escapeHtml(r.age)}` : ""} · bản ${drShort(r.version)}</small></span></div>`).join("")}</div>`
        : '<p class="ag-note">Chưa có lượt nào. Người chơi trả lời lần đầu thì hiện ở đây.</p>'
    }<p class="ag-job-foot">Mỗi máy là một mã, không có tên người. Tên người giám hộ của bạn dưới 16 tuổi chỉ có trong tệp tải về.</p></div>`;
  }

  async function onDataAdminTap(e) {
    let b;
    if ((b = e.target.closest("[data-dr-open]"))) {
      const id = Number(b.dataset.drOpen);
      adminState.dataOpen = adminState.dataOpen === id ? 0 : id;
      return renderAdminPage();
    }
    if ((b = e.target.closest("[data-dr-csv]"))) {
      b.disabled = true;
      try {
        const res = await adminRaw("/api/admin/consents.csv");
        const link = document.createElement("a");
        link.href = URL.createObjectURL(await res.blob());
        link.download = "smashpay-so-dong-y.csv";
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(link.href), 4000);
      } catch (err) {
        if (err.status !== 401) showAdminError(err.message);
      }
      b.disabled = false;
      return;
    }
    if ((b = e.target.closest("[data-dr-send]"))) {
      const id = Number(b.dataset.id);
      const more = b.dataset.drSend === "more";
      const box = document.getElementById("ag-dr-text");
      const text = (box?.value || "").trim();
      if (!text) {
        showToast(more ? "Viết lý do cần thêm giờ vào ô trên nhé." : "Viết câu trả lời trước nhé.");
        return box?.focus();
      }
      if (more && !confirm("Xin thêm giờ cho yêu cầu này? Người gửi thấy lý do bạn viết, và chỉ xin được một lần.")) return;
      b.disabled = true;
      showAdminError("");
      try {
        adminState.dataReq = await adminFetch(`/api/admin/data-requests/${id}/${b.dataset.drSend}`, { method: "POST", body: JSON.stringify({ text }) });
        delete drDrafts[id];
        if (!more) adminState.dataOpen = 0;
        showToast(more ? "Đã xin thêm giờ. Người gửi thấy lý do ở chuông" : "Đã trả lời. Người gửi thấy ở chuông khi mở app", "ok");
        renderAdminBadge();
        renderAdminPage();
      } catch (err) {
        b.disabled = false;
        if (err.status !== 401) showAdminError(err.message);
      }
    }
  }

  document.addEventListener("click", (e) => {
    if (adminState.page === "data" && e.target.closest?.("#admin-shell")) onDataAdminTap(e);
  });
  document.addEventListener("input", (e) => {
    if (e.target.dataset?.drDraft) drDrafts[e.target.dataset.drDraft] = e.target.value;
  });

  function supportJobRowHtml() {
    const d = adminState.support;
    if (!d || (!d.enabled && !d.items.length)) return "";
    const late = d.items.filter((t) => t.late).length;
    const scam = d.items.filter((t) => t.status === "open" && t.kind === "scam").length;
    const sub = !d.waiting ? "Không có tin nào đang chờ" : [scam && `${scam} báo lừa đảo`, late && `${late} tin quá ${d.reply_days} ngày`].filter(Boolean).join(" · ") || spOneLine(d.items[0]);
    return `<div class="ag-jobs ag-sp-job"><button type="button" class="ag-job ag-job-main" data-admin-page="support"><span class="ag-job-ico is-mint"><img src="/static/img/bong/mat-tai-nghe.svg" alt="" width="32" height="32" /></span>
      <span class="ag-job-text"><b>${d.waiting ? `Hỗ trợ · ${d.waiting} tin chờ trả lời` : "Hỗ trợ"}</b><small>${escapeHtml(sub)}</small></span><span class="ag-job-chev" aria-hidden="true">›</span></button></div>`;
  }

  function supportItemHtml(t) {
    const [label, icon, tone, tag] = SP_KIND[t.kind] || SP_KIND.ask;
    const open = adminState.spOpen === t.id;
    const head = `<button type="button" class="ag-job ag-job-main" data-sp-open="${t.id}" aria-expanded="${open}"><span class="ag-job-ico is-${tone}">${iconImg(icon)}</span>
      <span class="ag-job-text"><b>${escapeHtml(spOneLine(t))}</b><small${t.late ? ' class="is-late"' : ""}>${escapeHtml(spWho(t))}${t.late ? " · quá hẹn" : ""}</small></span><span class="ag-tag is-${tag}">${label}</span></button>`;
    if (!open) return head;
    const facts = [t.info, t.photo && "có 1 ảnh"].filter(Boolean).join(" · ");
    const talk = t.messages.length > 1 || spOneLine(t).length > 34
      ? `<div class="ag-sp-talk">${t.messages.map((m) => `<p class="${m.who === "team" ? "is-team" : ""}"><small>${m.who === "team" ? "Bạn" : escapeHtml(t.name || "Người gửi")} · ${m.at.slice(8, 10)}/${m.at.slice(5, 7)} ${m.at.slice(11, 16)}</small>${spText(m.text)}</p>`).join("")}</div>`
      : "";
    const picker = adminState.spPick === t.id
      ? `<div class="ag-sp-pick">${[...adminState.support.answers.map((x) => ({ q: x.question, a: x.answer })), ...adminState.support.ready]
          .map((x, i) => `<button type="button" data-sp-use="${i}">${escapeHtml(x.q)}</button>`).join("")}</div>`
      : "";
    return `${head}<div class="ag-sp-open">
      ${facts ? `<p class="ag-sp-facts">${escapeHtml(facts)}</p>` : ""}
      ${t.photo ? `<img class="ag-sp-photo" data-sp-photo="${t.id}" alt="Ảnh người gửi kèm" />` : ""}
      ${talk}
      ${t.about ? `<button type="button" class="ag-pill" data-sp-group="${Number(t.about.id)}">Xem nhóm bị nhắc tới: ${escapeHtml(t.about.name)} · số ${Number(t.about.id)}</button>` : ""}
      <textarea id="ag-sp-text" data-sp-draft="${t.id}" rows="3" maxlength="1500" placeholder="Viết câu trả lời" aria-label="Câu trả lời">${escapeHtml(spDrafts[t.id] || "")}</textarea>
      <div class="ag-sp-act"><button type="button" class="ag-pill" data-sp-pick="${t.id}" aria-expanded="${adminState.spPick === t.id}">Câu soạn sẵn</button><i></i>
        <button type="button" class="ag-pill${t.kind === "bug" ? "" : " ag-go"}" data-sp-send="${t.id}">Gửi</button>${t.kind === "bug" ? `<button type="button" class="ag-pill ag-go" data-sp-send="${t.id}" data-fixed="1">Gửi · Đã sửa</button>` : ""}</div>
      ${picker}
      ${t.status === "open" ? `<button type="button" class="ag-sp-link" data-sp-close="${t.id}">Đóng, không trả lời</button>` : ""}
    </div>`;
  }

  function supportComposeHtml(c) {
    return `<div class="ag-sp-open"><label>Câu hỏi<input id="ag-sp-q" maxlength="200" value="${escapeHtml(c.question)}" /></label>
      <label>Câu trả lời của Bông<textarea id="ag-sp-a" rows="4" maxlength="1500">${escapeHtml(c.answer)}</textarea></label>
      <p class="ag-sp-facts">Bông dùng đúng câu này cho mọi người hỏi giống vậy, nên đừng ghi tên hay chuyện riêng của ai.</p>
      <div class="ag-sp-act"><button type="button" class="ag-pill" data-sp-compose-off>Thôi</button><i></i><button type="button" class="ag-pill ag-go" data-sp-save>Lưu cho Bông</button></div></div>`;
  }

  function supportPageHtml() {
    const d = adminState.support;
    if (!d) return '<div class="ag-subpage"><p class="ag-note">Đang tải…</p></div>';
    const tab = adminState.spTab || "open";
    const list = d.items.filter((t) => t.status === tab);
    const c = adminState.spCompose;
    const none = { open: "Không có tin nào đang chờ. Tin mới sẽ hiện ở đây và ở số đỏ trên Hôm nay.", answered: "Chưa có tin nào đang chờ người gửi trả lời lại.", done: "Chưa có tin nào xong." }[tab];
    const row = (title, sub, btns) => `<div class="ag-job"><span class="ag-job-text"><b>${escapeHtml(title)}</b><small>${escapeHtml(sub)}</small></span>${btns}</div>`;
    return `<div class="ag-subpage ag-sp">
      <div class="ag-sp-seg" role="tablist">${SP_TABS.map(([k, label]) => `<button type="button" role="tab" aria-selected="${tab === k}" class="${tab === k ? "is-on" : ""}" data-sp-tab="${k}">${label}${k === "open" && d.waiting ? ` ${d.waiting}` : ""}</button>`).join("")}</div>
      ${list.length ? `<div class="ag-jobs">${list.map(supportItemHtml).join("")}</div>` : `<p class="ag-note">${none}</p>`}
      ${tab !== "open" && list.length ? `<p class="ag-job-foot">${tab === "answered" ? "Người gửi không trả lời lại trong 14 ngày thì tin tự chuyển sang Xong." : `Chữ và ảnh tự xoá sau ${d.keep_days} ngày kể từ khi xong.`}</p>` : ""}
      ${d.misses.length ? `<h3 class="ag-section-title">Câu Bông chưa trả lời được, 30 ngày</h3><div class="ag-jobs">${d.misses
        .map((m, i) => row(m.text, `${m.n} người hỏi`, `<button type="button" class="ag-job-pill" data-sp-miss="${i}">Soạn câu trả lời</button>`) + (c && c.miss === i ? supportComposeHtml(c) : ""))
        .join("")}</div>` : ""}
      <h3 class="ag-section-title">Câu bạn soạn cho Bông${d.answers.length ? ` · ${d.answers.length}` : ""}</h3>
      <div class="ag-jobs">${d.answers
        .map((x) => row(x.question, x.answer.replace(/\s+/g, " "), `<button type="button" class="ag-job-pill" data-sp-edit="${x.id}">Sửa</button><button type="button" class="ag-job-pill" data-sp-del="${x.id}">Xoá</button>`) + (c && c.id === x.id ? supportComposeHtml(c) : ""))
        .join("")}
        ${c && c.miss == null && !c.id ? supportComposeHtml(c) : `<button type="button" class="ag-job ag-job-main ag-sp-add" data-sp-new><span class="ag-job-text"><b>+ Soạn câu mới</b><small>${d.ready.length} câu có sẵn đã nằm trong app</small></span></button>`}</div>
    </div>`;
  }

  function supportPhotos() {
    document.querySelectorAll("img[data-sp-photo]").forEach(async (img) => {
      const id = img.dataset.spPhoto;
      try {
        if (!spBlobs.has(id)) {
          const res = await fetch(`/api/admin/support/${id}/photo`, { credentials: "same-origin", headers: { "X-SmashPay-Admin": "1" } });
          if (!res.ok) return img.remove();
          spBlobs.set(id, URL.createObjectURL(await res.blob()));
        }
        img.src = spBlobs.get(id);
      } catch (_) {
        img.remove();
      }
    });
  }

  async function supportSave(btn, url, options, done) {
    btn.disabled = true;
    showAdminError("");
    try {
      adminState.support = await adminFetch(url, options);
      if (done) showToast(done, "ok");
      renderAdminBadge();
      return true;
    } catch (err) {
      btn.disabled = false;
      if (err.status === 404) loadSupportAdmin(); // the person deleted it meanwhile
      if (err.status !== 401) showAdminError(err.message);
      return false;
    }
  }

  function onSupportAdminClick(e) {
    if (adminState.page !== "support") return false;
    const hit = (name) => e.target.closest(`[data-sp-${name}]`);
    let b;
    const draw = () => renderAdminPage();
    if ((b = hit("group"))) return void openGroupFromHere(b.dataset.spGroup);
    if ((b = hit("tab"))) {
      adminState.spTab = b.dataset.spTab;
      adminState.spOpen = 0;
      return draw();
    }
    if ((b = hit("open"))) {
      const id = Number(b.dataset.spOpen);
      adminState.spOpen = adminState.spOpen === id ? 0 : id;
      adminState.spPick = 0;
      return draw();
    }
    if ((b = hit("pick"))) {
      const id = Number(b.dataset.spPick);
      adminState.spPick = adminState.spPick === id ? 0 : id;
      return draw();
    }
    if ((b = hit("use"))) {
      const d = adminState.support;
      const all = [...d.answers.map((x) => x.answer), ...d.ready.map((x) => x.a)];
      spDrafts[adminState.spPick] = all[Number(b.dataset.spUse)];
      adminState.spPick = 0;
      draw();
      document.getElementById("ag-sp-text")?.focus();
      return;
    }
    if ((b = hit("send"))) {
      const id = Number(b.dataset.spSend);
      const text = (document.getElementById("ag-sp-text")?.value || "").trim();
      if (!text) return document.getElementById("ag-sp-text")?.focus();
      const body = JSON.stringify({ text, fixed: Boolean(b.dataset.fixed) });
      return void supportSave(b, `/api/admin/support/${id}/reply`, { method: "POST", body }, "Đã gửi. Người đó thấy ở chuông khi mở app.").then((ok) => {
        if (!ok) return;
        delete spDrafts[id];
        adminState.spOpen = 0;
        draw();
      });
    }
    if ((b = hit("close"))) {
      if (!confirm("Đóng tin này mà không trả lời? Người gửi chỉ thấy tin đã xong.")) return;
      return void supportSave(b, `/api/admin/support/${Number(b.dataset.spClose)}/close`, { method: "POST" }, "Đã đóng tin").then((ok) => ok && draw());
    }
    if ((b = hit("miss"))) {
      adminState.spCompose = { miss: Number(b.dataset.spMiss), question: adminState.support.misses[Number(b.dataset.spMiss)].text, answer: "" };
      return draw();
    }
    if (hit("new")) {
      adminState.spCompose = { question: "", answer: "" };
      return draw();
    }
    if ((b = hit("edit"))) {
      const x = adminState.support.answers.find((y) => y.id === Number(b.dataset.spEdit));
      adminState.spCompose = { ...x };
      return draw();
    }
    if (hit("compose-off")) {
      adminState.spCompose = null;
      return draw();
    }
    if ((b = hit("save"))) {
      const c = adminState.spCompose;
      const body = JSON.stringify({ id: c.id || null, question: document.getElementById("ag-sp-q").value, answer: document.getElementById("ag-sp-a").value });
      return void supportSave(b, "/api/admin/support/answers", { method: "POST", body }, "Đã lưu. Lần sau có người hỏi, Bông tự trả lời.").then((ok) => {
        if (!ok) return;
        adminState.spCompose = null;
        draw();
      });
    }
    if ((b = hit("del"))) {
      if (!confirm("Xoá câu này? Bông sẽ không trả lời câu đó nữa.")) return;
      return void supportSave(b, `/api/admin/support/answers/${Number(b.dataset.spDel)}`, { method: "DELETE" }, "Đã xoá câu").then((ok) => ok && draw());
    }
    return false;
  }

  document.addEventListener("input", (e) => {
    if (e.target.dataset?.spDraft) spDrafts[e.target.dataset.spDraft] = e.target.value;
    const c = adminState.spCompose;
    if (c && e.target.id === "ag-sp-q") c.question = e.target.value;
    if (c && e.target.id === "ag-sp-a") c.answer = e.target.value;
  });

  function renderTodoPanel() {
    const panel = document.getElementById("admin-todo-panel");
    if (!panel || !adminState.pro) return;
    if (adminState.page === "support") {
      panel.innerHTML = supportPageHtml();
      updateAdminHeading();
      supportPhotos();
      return;
    }
    if (["data", "consents"].includes(adminState.page)) {
      panel.innerHTML = adminState.page === "data" ? dataPageHtml() : consentsPageHtml();
      return updateAdminHeading();
    }
    if (["tubes", "challenge", "groupbuy", "courts", "shops", "partners", "pages", "company", "courtphotos"].includes(adminState.page)) {
      panel.innerHTML =
        adminState.page === "tubes"
          ? tubesPageHtml()
          : adminState.page === "challenge"
          ? challengePageHtml()
          : adminState.page === "courts"
          ? courtsPageHtml()
          : adminState.page === "shops"
          ? shopsPageHtml()
          : adminState.page === "partners"
          ? partnersPageHtml()
          : adminState.page === "pages"
          ? pagesPageHtml()
          : adminState.page === "company"
          ? companyPageHtml()
          : adminState.page === "courtphotos"
          ? courtPhotosPageHtml()
          : groupBuyPageHtml();
      updateAdminHeading();
      if (adminState.page === "courtphotos") cphAdminImgs();
      return;
    }
    const { orders, tubes, leagueMonths, reports, payReports, urgent, later, count } = adminTodoParts();
    const dataWaiting = Number(adminState.dataReq?.waiting || 0);
    // "Chờ bạn" heads the orders; with none, each kind of job below carries its own count.
    panel.innerHTML = `${orders.length ? `<h3 class="ag-section-title">Chờ bạn · ${orders.length}</h3>` : ""}
      ${orders.map((o) => orderCardHtml(o, true)).join("")}
      ${supportJobRowHtml()}
      ${dataWaiting ? "" : dataJobRowHtml()}
      ${!count ? '<p class="ag-note">Không còn việc nào đang chờ. Đơn mới và báo cáo sẽ hiện ở đây.</p>' : ""}
      ${tubes.length || leagueMonths.length ? giftsRowHtml(tubes, leagueMonths) : ""}
      ${payReports.length ? `<h3 class="ag-section-title">Trang trả tiền bị báo cáo · ${payReports.length}</h3>${plainAdminText(payReportCardsHtml(payReports))}` : ""}
      ${reports.length ? `<h3 class="ag-section-title">Tin Tìm kèo bị báo cáo · ${reports.length}</h3>${plainAdminText(keoReportCardsHtml(reports))}` : ""}
      ${urgent.length || dataWaiting ? `<h3 class="ag-section-title">Cần xử lý · ${urgent.length + dataWaiting}</h3>${dataWaiting ? dataJobRowHtml() : ""}${urgent.length ? todoListHtml(urgent) : ""}` : ""}
      ${partnersRowsHtml()}
      ${overviewHtml()}
      ${later.length ? laterJobsHtml(later) : ""}`;
  }

  function renderOrdersPanel() {
    const panel = document.getElementById("admin-orders-panel");
    const data = adminState.pro;
    if (!panel || !data) return;
    const all = adminOrders();
    const kind = adminState.orderType;
    const typed = all.filter((o) => kind === "all" || o.kind === kind);
    const stageOf = (o) => (isOpenOrder(o) ? "open" : orderStage(o));
    const statusFilter = adminState.orderStatus;
    const list = typed.filter((o) => statusFilter === "all" || stageOf(o) === statusFilter);
    const countBy = (fn) => all.filter(fn).length;
    const typeChips = [
      ["all", "Tất cả", all.length],
      ["pro", ORDER_KINDS.pro, countBy((o) => o.kind === "pro")],
      ["ad", ORDER_KINDS.ad, countBy((o) => o.kind === "ad")],
      ["tour", ORDER_KINDS.tour, countBy((o) => o.kind === "tour")],
    ]
      .map(([id, label, n]) => `<button type="button" class="admin-nav-chip${kind === id ? " is-on" : ""}" data-order-type="${id}">${label} · ${n}</button>`)
      .join("");
    const statusChips = [
      ["open", "Đang chờ"],
      ["paid", ORDER_STAGES.paid],
      ["running", ORDER_STAGES.running],
      ["rejected", ORDER_STAGES.rejected],
      ["all", "Mọi trạng thái"],
    ]
      .map(([id, label]) => {
        const n = id === "all" ? typed.length : typed.filter((o) => stageOf(o) === id).length;
        return `<button type="button" class="admin-nav-chip${statusFilter === id ? " is-on" : ""}" data-order-status-filter="${id}">${label} · ${n}</button>`;
      })
      .join("");
    const tubes = adminState.redemptions || [];
    const redeemOn = Boolean(adminState.config?.features?.shuttle_redeem_orders);
    panel.innerHTML = `
      <p class="muted small" style="margin:0 0 10px;">
        Đơn trả tiền cho bạn: gói PRO, quảng cáo sân / shop, mở khóa giải lớn. Tiền vào tài khoản "Mời cà phê" (Cài đặt).
        Khớp số tiền và nội dung chuyển khoản rồi bấm <strong>Đã nhận tiền</strong>. Đơn quảng cáo mở sẵn banner với số ngày của gói.
      </p>
      <div class="admin-nav admin-order-filter" aria-label="Lọc theo loại">${typeChips}</div>
      <div class="admin-nav admin-order-filter" aria-label="Lọc theo trạng thái">${statusChips}</div>
      <div class="admin-ads-list">${list.map((o) => orderCardHtml(o)).join("") || `<p class="muted small">Không có đơn nào ở mục này.</p>`}</div>
      <h4 style="margin:14px 0 6px;">Đổi ống cầu từ điểm tích (${tubes.filter((r) => r.status === "pending").length} chờ giao)</h4>
      <p class="muted small" style="margin:0 0 8px;">${
        redeemOn
          ? "Đang mở đổi quà. Giao xong bấm <strong>Đã giao</strong>: app xóa tên, SĐT, địa chỉ và thêm 1 ống vào Kho cầu của nhóm."
          : "Công tắc “Đổi điểm lấy ống cầu thật” đang tắt — nhóm chỉ tích điểm, chưa gửi được yêu cầu."
      }</p>
      ${redemptionCardsHtml(tubes)}`;
  }

  async function closeRedemption(btn) {
    const deliver = btn.dataset.redeemClose === "deliver";
    if (!confirm(deliver ? "Đã giao ống cầu này? Tên, SĐT, địa chỉ sẽ bị xóa." : "Hủy yêu cầu này? Nhóm được trả lại điểm.")) return;
    btn.disabled = true;
    try {
      await adminFetch(`/api/admin/redemptions/${btn.dataset.redeemId}/${btn.dataset.redeemClose}`, { method: "POST" });
      showToast(deliver ? "Đã ghi giao ống cầu ✓" : "Đã hủy, trả điểm cho nhóm");
      await loadAdminInbox();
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
    await loadAdminInbox();
    await Promise.all([loadAdminGroups(), loadAdminOverview()]);
    if (adminState.selectedGroup) await openAdminGroup(adminState.selectedGroup.id, false);
    adminFetch("/api/admin/stats")
      .then((data) => {
        adminState.stats = data;
        renderAdminStats(data);
      })
      .catch(() => {});
  }

  // "Đã nhận tiền" on an ad order: open Nội dung → Banner tài trợ filled in with the shop and
  // the package's days. Saving that section switches the banner on and marks the order "Đang chạy".
  function startAdBanner(id) {
    const r = (adminState.adRequests?.items || []).find((x) => String(x.id) === String(id));
    const cfg = adminState.config;
    if (!r || !cfg) return;
    const days = adPackageDays(r);
    const sp = cfg.sponsor;
    const today = adminState.today;
    const live = Boolean(sp.enabled && sp.title && sp.url && (!sp.active_until || sp.active_until >= today));
    const same = String(sp.title || "").trim().toLowerCase() === String(r.shop_name || "").trim().toLowerCase();
    if (live && !same && !confirm(`Banner đang chạy cho "${sp.title}"${sp.active_until ? ` tới hết ${viDate(sp.active_until)}` : ""}.\n\nThay bằng banner của "${r.shop_name}"?`)) return;
    if (!openAdminSection("sponsor")) return;
    if (!same) Object.assign(sp, { title: String(r.shop_name || "").slice(0, 80), description: "", url: "", promo_code: "" });
    sp.enabled = true;
    const start = same && live && sp.active_until ? sp.active_until : addDaysIso(today, -1);
    sp.active_until = addDaysIso(start, days);
    adminState.pendingAdOrder = { id: r.id, shop: r.shop_name, days };
    renderAdminConfigForm();
    const target = document.getElementById(sp.url ? "admin-f-sponsor-description" : "admin-f-sponsor-url");
    target?.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => target?.focus({ preventScroll: true }), 300);
  }

  async function onInboxClick(e) {
    const jump = e.target.closest("[data-admin-jump]");
    if (jump) return adminJump(jump.dataset.adminJump);
    const typeChip = e.target.closest("[data-order-type]");
    if (typeChip) {
      adminState.orderType = typeChip.dataset.orderType;
      return renderOrdersPanel();
    }
    const statusChip = e.target.closest("[data-order-status-filter]");
    if (statusChip) {
      adminState.orderStatus = statusChip.dataset.orderStatusFilter;
      return renderOrdersPanel();
    }
    const adPaid = e.target.closest("[data-ad-paid]");
    if (adPaid) return startAdBanner(adPaid.dataset.adPaid);
    const keoBtn = e.target.closest("[data-keo-act]");
    const statusBtn = e.target.closest("[data-order-status]");
    const redeemBtn = e.target.closest("[data-redeem-close]");
    if (redeemBtn) return closeRedemption(redeemBtn);
    const payReportOpen = e.target.closest("[data-pay-report-open]");
    if (payReportOpen) {
      return openGroupFromHere(payReportOpen.dataset.payReportOpen);
    }
    const payReportBtn = e.target.closest("[data-pay-report-dismiss]");
    if (payReportBtn) {
      payReportBtn.disabled = true;
      showAdminError("");
      try {
        await adminFetch(`/api/admin/pay-reports/${payReportBtn.dataset.payReportDismiss}/dismiss`, { method: "POST" });
        showToast("Đã bỏ qua báo cáo ✓");
        await loadAdminInbox();
      } catch (err) {
        payReportBtn.disabled = false;
        showAdminError(err.message);
      }
      return;
    }
    if (keoBtn || statusBtn) {
      const btn = keoBtn || statusBtn;
      if (keoBtn && keoBtn.dataset.keoAct === "unlist" && !confirm("Gỡ lịch này khỏi Tìm kèo? Nhóm vẫn giữ lịch và danh sách tên; chủ nhóm đăng lại được.")) return;
      btn.disabled = true;
      showAdminError("");
      try {
        if (keoBtn) {
          await adminFetch(`/api/admin/keo-reports/${keoBtn.dataset.keoId}/${keoBtn.dataset.keoAct}`, { method: "POST" });
          showToast(keoBtn.dataset.keoAct === "unlist" ? "Đã gỡ khỏi Tìm kèo ✓" : "Đã bỏ qua báo cáo ✓");
        } else {
          const url = statusBtn.dataset.orderKind === "ad" ? `/api/admin/ad-requests/${statusBtn.dataset.orderId}` : `/api/admin/pro-requests/${statusBtn.dataset.orderId}`;
          await adminFetch(url, { method: "PATCH", body: JSON.stringify({ status: statusBtn.dataset.orderStatus }) });
        }
        await loadAdminInbox();
      } catch (err) {
        btn.disabled = false;
        showAdminError(err.message);
      }
      return;
    }
    return onProPanelClick(e);
  }

  async function onProPanelClick(e) {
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
          return loadAdminInbox();
        })
        .catch((err) => {
          tourBtn.disabled = false;
          showAdminError(err.message);
        });
      return;
    }
    const btn = e.target.closest("[data-pro-activate]");
    if (!btn || btn.disabled) return;
    const days = Number(btn.dataset.proActivate) || 0;
    const name = `${btn.dataset.groupName || "nhóm"} (#${btn.dataset.groupId})`;
    const price = Number(btn.dataset.price) || 0;
    const question = days === 0
      ? `Tắt PRO cho nhóm "${name}" ngay bây giờ? Số ngày còn lại sẽ mất.`
      : price
        ? `Bật PRO +${days} ngày cho nhóm "${name}"?\n\nChỉ bấm khi đã nhận đủ ${vnd(price)} với nội dung "${btn.dataset.note || ""}".`
        : `Bật PRO +${days} ngày cho nhóm "${name}"?`;
    if (!confirm(question)) return;
    const body = { group_id: Number(btn.dataset.groupId), days };
    if (btn.dataset.requestId) body.request_id = Number(btn.dataset.requestId);
    btn.disabled = true;
    showAdminError("");
    try {
      await activateGroupPro(body, name);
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
      if (!adminState.unlocked) return;
      document.getElementById("admin-tabs")?.classList.remove("hidden");
      adminState.stats = data;
      renderAdminStats(data);
      // Unlocking again after the session ended keeps whatever was being edited.
      if (!anyAdminChanges()) applyAdminConfigView(cfg);
      else renderAdminConfigForm();
      showAdminPanels();
      loadAdminInbox();
      loadAdminOverview();
      if (adminState.tab === "groups") loadAdminGroups();
    } catch (err) {
      if (err.status === 401) return; // the lock screen is up; data stays as it was
      adminState.stats = null;
      showAdminPanels();
      showAdminError(err.message);
    }
  }

  // ---------- Đợt 6.5: số liệu theo nguồn thu ----------
  // Each step is the same counter as the raw table (total · last 7 days); % is against the step above.

  const TARGET_LABELS = {
    shelf: "kệ Ưu đãi",
    footer: "chân trang",
    member: "popup thành viên",
    qr: "popup mã QR",
    copy_code: "copy mã giới thiệu",
    export: "tải báo cáo",
    week: "tuần",
    month: "gói tháng",
    year: "gói năm",
    notice: "thông báo",
    settled: "sau khi buổi trả đủ",
    training: "Góc tập luyện",
    scoreboard: "Bảng điểm",
    ranking: "bảng xếp hạng",
    copy: "copy tin",
    image: "ảnh",
    native: "chia sẻ của máy",
    download: "tải ảnh",
    open: "mở",
    link: "link",
    group: "tin gửi nhóm",
    zalo: "Zalo",
    tiktok: "TikTok",
    facebook: "Facebook",
    youtube: "YouTube",
    shuttle: "cầu (Kho cầu / Nhìn lại)",
    singles: "đánh đơn",
    doubles: "đánh đôi",
    session: "trong buổi",
    recap: "Nhìn lại",
    card: "thẻ",
    intro: "lời giới thiệu",
    remind: "nhắc",
    results: "kết quả",
    schedule: "lịch thi đấu",
    sponsor: "nhà tài trợ",
    pay_qr: "mã QR lệ phí",
    public: "qua link",
    manual: "ban tổ chức thêm",
    withdraw: "rút tên",
    request: "gửi yêu cầu",
    admin: "chủ web",
    entries: "danh sách",
    guide: "hướng dẫn",
    created: "vừa tạo",
    connect: "kết nối",
    list: "đăng tin",
    advisor: "Tư vấn",
    home: "trang chủ",
    tournament: "giải mini",
    open_tour: "giải đấu mở",
  };

  function targetLabel(t) {
    const s = String(t || "");
    if (TARGET_LABELS[s]) return TARGET_LABELS[s];
    if (/^\d{4,}$/.test(s)) return `${Number(s).toLocaleString("vi-VN")}đ`;
    return s;
  }

  function funnelsHtml(data) {
    const byType = data.monetization?.by_type || {};
    const refs = data.referrals || {};
    const val = (k) => byType[k] || { total: 0, last_7d: 0 };
    const funnels = [
      {
        title: "⭐ Gói PRO",
        steps: [["pro_open", "Mở bảng giá PRO"], ["pro_plan", "Chọn gói"], ["pro_request", "Gửi yêu cầu nâng cấp"]],
        end: ["Nhóm PRO đang chạy", data.monetization?.pro_groups_active || 0],
        more: [["pro_trial", "Bật dùng thử"], ["pro_export", "Tải báo cáo tháng"], ["pro_referral_gift", "Quà mời nhóm (cả 2 nhóm)"]],
      },
      {
        title: "📣 Quảng cáo sân / shop",
        steps: [["ads_open", "Mở bảng giá quảng cáo"], ["ads_package", "Chọn gói"], ["ads_request", "Gửi yêu cầu đặt chỗ"]],
        end: ["Đơn đã nhận tiền", adminState.adRequests ? adminState.adRequests.counts?.done || 0 : "…"],
        more: [["ads_contact", "Bấm nhắn Zalo đặt chỗ"], ["sponsor_click", "Bấm banner tài trợ"], ["partner_click", "Bấm ưu đãi đối tác"]],
      },
      {
        title: "☕ Mời cà phê",
        steps: [["tip_open", "Mở mã QR mời cà phê"], ["tip_amount", "Chọn mức ủng hộ"], ["tip_copy_stk", "Copy số tài khoản"]],
        more: [["tip_nudge_show", "Hiện lời mời sau khi buổi trả đủ"], ["tip_nudge_open", "Bấm lời mời đó"]],
      },
      {
        title: "🛒 Sản phẩm gợi ý",
        steps: [["advisor_open", "Mở Tư vấn cầu lông"], ["advisor_click", "Bấm link mua trong Tư vấn"]],
        more: [
          ["affiliate_click", "Bấm thẻ sản phẩm (kệ Ưu đãi, Kho cầu, Nhìn lại)"],
          ["bank_offer_click", "Bấm mở tài khoản ngân hàng"],
          ["training_video", "Bấm video bài tập"],
        ],
      },
      {
        title: "🌱 Lan tỏa",
        steps: [["referral_share", "Chia sẻ link giới thiệu nhóm"]],
        end: ["Nhóm mới nhờ giới thiệu", refs.groups_referred || 0],
        more: [
          ["share_image", "Ảnh gửi nhóm (tạo / chia sẻ / tải)"],
          ["signup_share", "Chia sẻ link đăng ký buổi"],
          ["signup_view", "Người mở link đăng ký"],
          ["social_click", "Bấm kênh TikTok / Facebook / YouTube"],
        ],
      },
    ];
    const cards = funnels
      .map((f) => {
        const top = Math.max(1, ...f.steps.map(([k]) => val(k).total));
        const steps = f.steps
          .map(([k, label], i) => {
            const v = val(k);
            const prev = i ? val(f.steps[i - 1][0]).total : 0;
            const pct = i && prev ? Math.round((v.total * 100) / prev) : null;
            const width = v.total ? Math.max(3, Math.round((v.total * 100) / top)) : 0;
            return `
              <div class="admin-funnel-step">
                <div class="admin-funnel-label"><span>${escapeHtml(label)}</span><strong>${v.total}${pct !== null ? ` <em>${pct}%</em>` : ""}</strong></div>
                <div class="admin-funnel-bar"><i style="width:${width}%"></i></div>
                <small>${v.last_7d} trong 7 ngày</small>
              </div>`;
          })
          .join("");
        const end = f.end ? `<p class="admin-funnel-end">→ ${escapeHtml(f.end[0])}: <strong>${f.end[1]}</strong></p>` : "";
        const more = (f.more || [])
          .map(([k, label]) => `<div class="admin-event-row"><span>${escapeHtml(label)}</span><strong>${val(k).total} · ${val(k).last_7d} (7 ngày)</strong></div>`)
          .join("");
        return `<div class="admin-funnel"><h5>${f.title}</h5>${steps}${end}${more ? `<div class="admin-events-list admin-funnel-more">${more}</div>` : ""}</div>`;
      })
      .join("");
    return `
      <h4 style="margin:14px 0 4px;">💵 Theo nguồn thu</h4>
      <p class="muted small" style="margin:0 0 8px;">Mỗi dòng là số lượt ghi nhận (giống bảng sự kiện thô bên dưới); % là so với bước ngay trên.</p>
      <div class="admin-funnels">${cards}</div>`;
  }

  function renderAdminStats(data) {
    const contentEl = document.getElementById("admin-stats-content");
    if (!contentEl) return;
    if (adminState.page === "usage") {
      contentEl.innerHTML = usagePageHtml();
      return;
    }
    if (adminState.page === "potential") {
      contentEl.innerHTML = potentialPageHtml();
      return;
    }
    if (!adminState.potential && !adminState.potentialLoading && !adminState.potentialFailed) loadPotential();
    if (adminState.page === "market") {
      contentEl.innerHTML = marketPageHtml();
      return;
    }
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
        pro_referral_gift: "Quà mời nhóm (cả 2 nhóm được PRO)",
        partner_click: "Bấm ưu đãi đối tác",
        keo: "Tìm kèo (đăng tin / xin vào / báo cáo)",
        match_moment: "Khoảnh khắc sau khi lưu trận",
        session_pass: "Thẻ 10 buổi / gói tháng",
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
      // Đợt 6.5: say why the banner is not showing, not just "Tắt".
      const sponsorText =
        {
          running: `🏷️ Tài trợ đang chạy${cfg.sponsor_until ? ` (tới hết ${escapeHtml(viDate(cfg.sponsor_until))})` : ""}`,
          off: "🏷️ Tài trợ: công tắc đang tắt",
          empty: "🏷️ Tài trợ: chưa có nhà tài trợ",
          expired: `🏷️ Tài trợ hết hạn ${escapeHtml(viDate(cfg.sponsor_until))}`,
        }[cfg.sponsor_state] || (cfg.sponsor_active ? "🏷️ Tài trợ đang chạy" : "🏷️ Tài trợ đang tắt");
      const todoCount = adminState.pro ? adminTodoParts().count : 0;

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
                  <span>${escapeHtml(labels[t.event_type] || t.event_type)} · ${escapeHtml(targetLabel(t.target_id))}</span>
                  <strong>${t.total} tổng · ${t.last_7d} (7 ngày)</strong>
                </div>
              `
            )
            .join("")
        : `<p class="muted small">Chưa có dữ liệu chi tiết theo mục.</p>`;

      contentEl.innerHTML = `
        <div class="ag-jobs ag-usage-entry"><button type="button" class="ag-job ag-job-main" data-admin-page="potential">
          <span class="ag-job-ico is-mint">${iconImg("sprout")}</span>
          <span class="ag-job-text"><b>Tiềm năng${localStorage.getItem(PT_SEEN) ? "" : '<span class="ag-new">Mới</span>'}</b><small>${escapeHtml(potentialLine())}</small></span>
          <span class="ag-job-chev" aria-hidden="true">›</span></button>
          <button type="button" class="ag-job ag-job-main" data-admin-page="usage">
          <span class="ag-job-ico">${iconImg("chart")}</span>
          <span class="ag-job-text"><b>Tính năng đang dùng</b><small>Mỗi tính năng có bao nhiêu nhóm dùng trong 30 ngày</small></span>
          <span class="ag-job-chev" aria-hidden="true">›</span></button>
          <button type="button" class="ag-job ag-job-main" data-admin-page="market">
          <span class="ag-job-ico is-sky">${iconImg("chart")}</span>
          <span class="ag-job-text"><b>Báo cáo thị trường</b><small>Giá và loại cầu các nhóm dùng · ẩn danh, gộp từ 10 nhóm</small></span>
          <span class="ag-job-chev" aria-hidden="true">›</span></button></div>
        <p class="muted small" style="margin:0 0 10px;">
          Trạng thái cấu hình:
          <strong>${cfg.tip_active ? "☕ Mời cà phê đang bật" : "☕ Mời cà phê chưa điền"}</strong> ·
          <strong>${sponsorText}</strong> ·
          <strong>📣 Bán quảng cáo ${cfg.advertise_active ? "đang bật" : "đang tắt"}</strong> ·
          <strong>${iconImg("bank")} Mở tài khoản ${cfg.bank_offer_active ? "có link" : "chưa có link"}</strong> ·
          <strong>⭐ Bán PRO ${cfg.pro_active ? "đang bật" : "đang tắt"}</strong> ·
          <strong>🛒 ${cfg.affiliates_count || 0} sản phẩm gợi ý${platformText ? ` (${escapeHtml(platformText)})` : ""}</strong> ·
          <span>${cfg.source === "saved" ? "Nguồn: đã lưu từ trang quản trị" : "Nguồn: file mặc định"}</span>
        </p>
        ${
          todoCount
            ? `<p class="admin-link-hint is-warn">Có <strong>${todoCount}</strong> việc đang chờ — xem mục <strong>Hôm nay</strong>.</p>`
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
        ${funnelsHtml(data)}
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
        <details class="admin-raw">
          <summary>📋 Bảng sự kiện thô (mọi bộ đếm)</summary>
          <h4 style="margin:12px 0 6px;">Sự kiện kiếm tiền &amp; tương tác</h4>
          <div class="admin-events-list">${eventRows}</div>
          <h4 style="margin:12px 0 6px;">Chi tiết theo mục / mức ủng hộ</h4>
          <div class="admin-events-list">${targetRows}</div>
        </details>
      `;
    }
  }

  // ---------- Đợt 6.3: Nội dung / Cài đặt — one section per screen, saved on its own ----------

  const PRO_TOUR_FIELDS = ["tour_free_entries", "tour_price"];
  const ADMIN_SECTIONS = [
    { id: "affiliates", tab: "content", key: "affiliates", title: "🛒 Sản phẩm gợi ý" },
    { id: "sponsor", tab: "content", key: "sponsor", title: "🏷️ Banner tài trợ" },
    { id: "advertise", tab: "content", key: "advertise", title: "📣 Bảng giá quảng cáo" },
    { id: "partners", tab: "content", key: "partners", title: "🤝 Ưu đãi đối tác" },
    { id: "advisor", tab: "content", key: "advisor", title: "🏸 Tư vấn chọn vợt" },
    { id: "products", tab: "content", extra: true, title: "🆕 Sản phẩm mới cho Tư vấn" },
    { id: "tiktok", tab: "content", extra: true, title: "🎵 Link TikTok Shop" },
    { id: "training", tab: "content", key: "training", title: "🎬 Video bài tập" },
    { id: "social", tab: "content", key: "social", title: "🎵 Kênh mạng xã hội" },
    { id: "bank", tab: "content", key: "bank_offer", title: "🏦 Mở tài khoản ngân hàng" },
    { id: "pro", tab: "settings", key: "pro", omit: PRO_TOUR_FIELDS, title: "⭐ Gói PRO và công tắc" },
    { id: "tours", tab: "settings", key: "pro", fields: PRO_TOUR_FIELDS, title: "🏆 Giải đấu có lệ phí" },
    { id: "tip", tab: "settings", key: "tip", title: "☕ Tài khoản nhận tiền" },
    { id: "site", tab: "settings", key: "site", title: "🔎 Google Search Console" },
    // 20/12/2026 (chủ web): Pickleball has its own row in Cài đặt, out of the long list below.
    { id: "sports", tab: "settings", key: "features", fields: ["multi_sport"], title: "🏓 Pickleball" },
    { id: "features", tab: "settings", key: "features", omit: ["multi_sport"], title: "🧪 Tính năng chờ kiểm tra" },
    { id: "session", tab: "settings", extra: true, title: "🔐 Phiên đăng nhập" },
    { id: "danger", tab: "settings", extra: true, title: "⚠️ Vùng cẩn thận" },
  ];

  const sectionDef = (id) => ADMIN_SECTIONS.find((d) => d.id === id) || null;
  const sectionName = (def) => def.title.replace(/^\S+\s/, "");
  const cloneJson = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));

  function pickFields(obj, fields) {
    const out = {};
    fields.forEach((f) => {
      if (obj && f in obj) out[f] = obj[f];
    });
    return out;
  }

  function omitFields(obj, fields) {
    const out = { ...(obj || {}) };
    fields.forEach((f) => delete out[f]);
    return out;
  }

  function sectionSlice(cfg, def) {
    const value = cfg ? cfg[def.key] : undefined;
    if (def.fields) return pickFields(value || {}, def.fields);
    if (def.omit) return omitFields(value, def.omit);
    return value;
  }

  // Inputs hand back strings ("25"), the server numbers (25); "", null and false mean "empty".
  function leafNorm(v) {
    if (v === null || v === undefined || v === false) return "";
    if (v === true) return "1";
    const s = String(v).trim();
    return /^-?\d+(\.\d+)?$/.test(s) ? String(Number(s)) : s;
  }

  function leafDiff(a, b) {
    const isObj = (v) => v !== null && typeof v === "object";
    if (isObj(a) || isObj(b)) {
      let n = (!isObj(a) && leafNorm(a) !== "") || (!isObj(b) && leafNorm(b) !== "") ? 1 : 0;
      const x = isObj(a) ? a : {};
      const y = isObj(b) ? b : {};
      new Set([...Object.keys(x), ...Object.keys(y)]).forEach((k) => {
        n += leafDiff(x[k], y[k]);
      });
      return n;
    }
    return leafNorm(a) === leafNorm(b) ? 0 : 1;
  }

  function sectionChanges(def) {
    if (!def || def.extra || !adminState.saved || !adminState.config) return 0;
    return leafDiff(sectionSlice(adminState.saved, def), sectionSlice(adminState.config, def));
  }

  function anyAdminChanges() {
    return ADMIN_SECTIONS.some((d) => sectionChanges(d) > 0);
  }

  function sponsorStateOf(sp, today) {
    if (sp.enabled && sp.title && sp.url && (!sp.active_until || sp.active_until >= today)) return "running";
    if (!sp.enabled) return "off";
    if (!(sp.title && sp.url)) return "empty";
    return "expired";
  }

  function sectionSummary(def) {
    const cfg = adminState.config || {};
    switch (def.id) {
      case "affiliates": {
        const affs = Array.isArray(cfg.affiliates) ? cfg.affiliates : [];
        const on = affs.filter((a) => a.enabled && a.title && a.url);
        const warn = on.filter((a) => affiliateLinkHint(a.url).level === "warn").length;
        return `${on.length} thẻ đang hiện${warn ? ` · ⚠️ ${warn} chưa có hoa hồng` : ""}`;
      }
      case "sponsor": {
        const sp = cfg.sponsor || {};
        const st = sponsorStateOf(sp, adminState.today);
        if (st === "running") return `🟢 ${sp.title}${sp.active_until ? ` · tới hết ${viDate(sp.active_until)}` : ""}`;
        if (st === "off") return "Đang tắt";
        if (st === "empty") return "Chưa có nhà tài trợ (công tắc đang bật)";
        return `Hết hạn từ ${viDate(sp.active_until)}`;
      }
      case "advertise":
        return cfg.advertise?.enabled ? `Đang bán · ${(cfg.advertise.packages || []).length} gói` : "Đang tắt";
      case "partners": {
        const n = (cfg.partners || []).filter((p) => p.enabled !== false && p.url).length;
        return n ? `${n} ưu đãi đang hiện` : "Chưa có ưu đãi";
      }
      case "advisor":
        return cfg.advisor?.link_template ? "Có mẫu link hoa hồng" : "Chưa có mẫu link hoa hồng";
      case "training": {
        const n = Object.values(cfg.training?.videos || {}).filter((v) => v && (v.tiktok || v.youtube)).length;
        return n ? `${n} bài có video ghim` : "Tự tìm theo tên kỹ thuật (không cần điền)";
      }
      case "social": {
        const n = ["tiktok_url", "facebook_url", "youtube_url"].filter((k) => (cfg.social || {})[k]).length;
        return n ? `${n} kênh` : "Chưa có kênh";
      }
      case "bank":
        return cfg.bank_offer?.url ? `Có link${cfg.bank_offer.bank_name ? ` · ${cfg.bank_offer.bank_name}` : ""}` : "Chưa có link";
      case "pro":
        return cfg.pro?.enabled ? `Đang bán · ${vnd(cfg.pro.price_month || 0)}/tháng · ${vnd(cfg.pro.price_year || 0)}/năm` : "Đang tắt bán";
      case "tours": {
        const free = Number(cfg.pro?.tour_free_entries ?? 24);
        const price = Number(cfg.pro?.tour_price ?? 199000);
        return `${free ? `${free} đăng ký miễn phí / giải` : "Không giới hạn"}${price ? ` · mở khóa ${vnd(price)}` : " · không bán mở khóa"}`;
      }
      case "tip": {
        const tip = cfg.tip || {};
        const acc = String(tip.account_no || "");
        return tip.enabled && acc ? `${tip.bank_id || ""} · ••${acc.slice(-4)}` : "Chưa bật / chưa điền";
      }
      case "site":
        return cfg.site?.google_verification ? "Đã có thẻ xác minh" : "Chưa xác minh";
      case "sports":
        return cfg.features?.multi_sport === true ? "Đang bật · nhóm chọn được Pickleball" : "Đang tắt · chỉ có cầu lông";
      case "features": {
        const keys = ["bank_deeplink", "prize_draw", "shuttle_redeem_orders", "open_discovery", "host_login", "autopay", "tiktok_shop", "group_buy", "open_tour_fees", "advisor_feed", "advisor_images", "market_report", "passport", "challenge", "referral_gift", "shuttle_points", "khai_xuan_pro", "court_partners", "shop_partners", "partner_pages", "company_plan", "support_chat", "bong_pet", "voice_server"];
        const on = keys.filter((k) => (cfg.features || {})[k] === true).length;
        return `${on}/${keys.length} đang bật`;
      }
      case "session":
        return adminState.remember ? "Nhớ máy này 30 ngày" : "Tự khóa sau 30 phút không dùng";
      case "danger":
        return "Về mặc định · Xoá một nhóm";
      case "tiktok": {
        const c = tiktokState.data?.counts || adminState.stats?.config_status?.tiktok_links;
        if (!c) return "Nút TikTok Shop cạnh nút Shopee · mỗi link 100 ngày";
        const q = Number(tiktokState.data?.shops?.length ?? c.queue ?? 0);
        const due = Number(c.manual_due || 0);
        return `${Number(c.ok || 0) + Number(c.soon || 0)} link đang chạy${q ? ` · ${q} shop chờ bạn xem` : ""}${due ? ` · ${due} cần tạo lại` : ""}`;
      }
      case "products": {
        const c = productsState.data?.counts;
        return c ? `${Number(c.candidate || 0)} chờ duyệt · ${Number(c.approved || 0)} đã vào gợi ý` : "Hàng chờ duyệt, kiểm tra hằng tuần";
      }
      default:
        return "";
    }
  }

  function renderConfigView() {
    const menu = document.getElementById("admin-config-menu");
    if (!menu || !adminState.config) return;
    const open = sectionDef(adminState.section);
    const defs = ADMIN_SECTIONS.filter((d) => !d.key || adminState.config[d.key] != null);
    menu.classList.toggle("hidden", Boolean(open));
    document.getElementById("admin-config-status")?.classList.toggle("hidden", Boolean(open) || adminState.tab !== "settings");
    if (!open) {
      const sectionIcons = { affiliates: "gift", sponsor: "ticket", advertise: "megaphone", partners: "together", advisor: "racket", products: "foryou", tiktok: "clock", training: "coach", social: "send", bank: "bank", pro: "medal", tours: "cup", tip: "coffee", site: "chart", sports: "pball", features: "rulebook", session: "key", danger: "shield" };
      menu.innerHTML = ["content", "settings"].map((tab) => `<h3 class="ag-section-title">${tab === "content" ? "Nội dung" : "Cài đặt"}</h3><div class="admin-menu-list">${defs.filter((d) => d.tab === tab).map((d) => {
        const n = sectionChanges(d);
        return `<button type="button" class="admin-menu-row${d.id === "danger" ? " is-danger" : ""}" data-admin-open="${d.id}"><span class="ag-icon-box ag-${d.id === "danger" ? "pink" : "mint"}">${iconImg(sectionIcons[d.id])}</span><span class="admin-menu-text"><strong>${escapeHtml(sectionName(d))}</strong><small>${escapeHtml(sectionSummary(d))}</small>${n ? `<em class="admin-menu-dirty">${n} thay đổi chưa lưu</em>` : ""}</span><b aria-hidden="true">›</b></button>`;
      }).join("")}</div>`).join("") + `<div class="admin-menu-list ag-session-actions"><button type="button" class="admin-menu-row" data-admin-lock-now>${iconImg("key")}<span>Khóa trang</span><b>›</b></button><button type="button" class="admin-menu-row is-danger" data-admin-revoke-all>${iconImg("shield")}<span>Đăng xuất mọi máy</span><b>›</b></button></div>`;
    }
    document.querySelectorAll("#admin-config-fields > .admin-config-section").forEach((sec) => {
      sec.classList.toggle("hidden", !open || sec.id !== `admin-sec-${open.id}`);
    });
    const back = document.getElementById("btn-admin-section-back");
    if (back) {
      back.classList.toggle("hidden", !open || open.id === "tiktok"); // its ‹ is in the heading
      back.textContent = `‹ ${adminBackLabel("Cài đặt")}`;
    }
    document.getElementById("admin-section-bar")?.classList.toggle("hidden", !open || Boolean(open.extra));
    updateSectionBar();
    updateAdminHeading();
  }

  function updateSectionBar() {
    const def = sectionDef(adminState.section);
    const n = def && !def.extra ? sectionChanges(def) : 0;
    const text = document.getElementById("admin-section-dirty");
    if (text) text.textContent = n ? `● ${n} thay đổi chưa lưu` : "Chưa có thay đổi";
    document.getElementById("admin-section-bar")?.classList.toggle("is-dirty", n > 0);
    const save = document.getElementById("btn-admin-config-save");
    if (save) save.disabled = !n || adminState.saving;
    const cancel = document.getElementById("btn-admin-section-cancel");
    if (cancel) cancel.disabled = !n || adminState.saving;
  }

  function revertSection(def) {
    const saved = adminState.saved ? adminState.saved[def.key] : undefined;
    if (def.fields) Object.assign(adminState.config[def.key], cloneJson(pickFields(saved || {}, def.fields)));
    else if (def.omit) adminState.config[def.key] = { ...cloneJson(omitFields(saved, def.omit)), ...pickFields(adminState.config[def.key], def.omit) };
    else adminState.config[def.key] = cloneJson(saved);
    if (def.id === "sponsor") adminState.pendingAdOrder = null;
    renderAdminConfigForm();
  }

  // Leaving a section with unsaved edits asks first; "OK" drops them.
  function leaveSectionOk() {
    const def = sectionDef(adminState.section);
    const n = sectionChanges(def);
    if (!n) return true;
    if (!confirm(`Mục "${sectionName(def)}" còn ${n} thay đổi chưa lưu.\n\nBỏ các thay đổi này?`)) return false;
    revertSection(def);
    return true;
  }

  function openAdminSection(id) {
    const def = sectionDef(id);
    if (!def) return false;
    if (adminState.section !== id && !leaveSectionOk()) return false;
    changeAdminScreen(() => drawAdminSection(id));
    return true;
  }

  function drawAdminSection(id) {
    if (adminState.tab !== "settings") adminState.from = adminCameFrom();
    adminState.section = id;
    adminState.page = null;
    if (id === "products") {
      loadAdvisorProducts();
      loadAdvisorImages();
    }
    if (id === "tiktok") {
      Object.assign(tiktokState, { sub: "", open: "", shop: null, answered: null, skipOpen: false, skipAll: {} });
      if (tiktokState.data) renderTikTokLinks();
      loadTikTokLinks();
    }
    if (adminState.tab !== "settings") {
      adminState.tab = "settings";
      showAdminPanels();
    } else {
      renderConfigView();
    }
  }

  function closeAdminSection() {
    if (!leaveSectionOk()) return;
    changeAdminScreen(() => {
      adminState.section = null;
      if (!returnWhereCameFrom()) renderConfigView();
    });
  }

  function adminJump(targetId) {
    let target = document.getElementById(targetId);
    if (!target) return;
    const sec = target.classList.contains("admin-config-section") ? target : target.closest(".admin-config-section");
    if (sec && !openAdminSection(sec.id.replace(/^admin-sec-/, ""))) return;
    if (targetId === "admin-sec-tiktok") return; // a page of its own, seen from its top
    // Opening a section draws it again: find the target in the new page.
    target = document.getElementById(targetId) || target;
    target.closest("details")?.setAttribute("open", "");
    const flash = (sec && document.getElementById(sec.id)) || target;
    flash.classList.remove("is-flash");
    void flash.offsetWidth;
    flash.classList.add("is-flash");
    target.scrollIntoView({ behavior: "smooth", block: target.matches("input, textarea") ? "center" : "start" });
    if (target.matches("input, textarea")) setTimeout(() => target.focus({ preventScroll: true }), 350);
  }

  // ---------- Tư vấn: products proposed after the catalog (19/12/2026) ----------

  const PRODUCT_KIND = { racket: "Vợt", string: "Cước", shoe: "Giày", shuttle: "Cầu" };
  const PRODUCT_STATUS = [
    ["candidate", "Chờ duyệt"],
    ["approved", "Đã vào gợi ý"],
    ["rejected", "Đã loại"],
    ["retired", "Đã gỡ"],
  ];
  const BALANCE_VI = { head_light: "Nhẹ đầu", even: "Cân bằng", slightly_head_heavy: "Hơi nặng đầu", head_heavy: "Nặng đầu" };
  const FLEX_VI = { flexible: "Dẻo", medium: "Trung bình", stiff: "Cứng", extra_stiff: "Rất cứng" };
  const GRADE_VI = { training: "Tập luyện", club: "Phong trào", tournament: "Thi đấu" };
  const productsState = { status: "candidate", data: null, busy: false };

  function productsSectionHtml() {
    return `
      <section class="admin-config-section" id="admin-sec-products">
        <div class="admin-section-head"><h4>🆕 Sản phẩm mới cho Tư vấn</h4></div>
        <div id="admin-products-box"><p class="muted small">Đang tải…</p></div>
        <div class="admin-section-head" style="margin-top:18px;"><h4>🖼️ Ảnh sản phẩm</h4></div>
        <div id="admin-images-box"><p class="muted small">Đang tải…</p></div>
      </section>`;
  }

  function tiktokSectionHtml() {
    return `
      <section class="admin-config-section is-plain" id="admin-sec-tiktok">
        <div id="admin-tiktok-box"><p class="muted small">Đang tải…</p></div>
      </section>`;
  }

  // ---------- Link TikTok Shop (19/12/2026, api/tiktok_links.py + api/tiktok_feed.py) ----------
  // Its first screen asks one question per TikTok shop (26/12/2026, mẫu HT1–HT5): the app already
  // checked the model, the price and the stock, so only "is this shop trustworthy?" is left. The
  // links themselves and the two lists of shops are one screen deeper (tiktokState.sub).
  // Every link stops working 100 days after it was made, so each row counts the days left.
  const tiktokState = { data: null, kind: "", open: "", sub: "", shop: null, answered: null, skipOpen: false, skipAll: {}, busy: "", hold: 0 };
  const TT_KINDS = [
    ["", "Tất cả"],
    ["rackets", "Vợt"],
    ["strings", "Cước"],
    ["shoes", "Giày"],
    ["shuttles", "Cầu"],
    ["gear", "Đồ tập"],
  ];

  async function loadTikTokLinks() {
    const box = document.getElementById("admin-tiktok-box");
    if (!box) return;
    try {
      ttApply(await adminFetch("/api/admin/advisor-tiktok"));
      loadAdvisorScript().catch(() => {}); // the full-screen photo lives there: ready for the first tap
    } catch (err) {
      box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message)}</p>`;
    }
  }

  function ttStateText(i) {
    const auto = i.renews && tiktokState.data?.auto?.key;
    if (i.state === "expired") return auto ? "Đang làm mới" : "Hết hạn · đã ẩn nút";
    if (i.state === "soon" || i.state === "ok") return auto ? `↻ ${i.days_left} ngày` : `Còn ${i.days_left} ngày`;
    return "Chưa có link";
  }

  const TT_SOURCE = { auto: "App tự tìm", approved: "Bạn đã duyệt", manual: "Bạn dán" };

  const TT_SUBS = {
    links: { title: "Link cho người chơi", sub: () => `${ttRunning()} link đang chạy` },
    trusted: { title: "Shop bạn tin", sub: () => `${(tiktokState.data?.auto?.trusted_shops || []).length} shop` },
    blocked: { title: "Shop bạn không nhận", sub: () => `${(tiktokState.data?.auto?.blocked_shops || []).length} shop` },
  };

  function ttRunning() {
    const c = tiktokState.data?.counts || {};
    return Number(c.ok || 0) + Number(c.soon || 0);
  }

  // What the page heading says while this section is open.
  function ttScreen() {
    const sub = TT_SUBS[tiktokState.sub];
    if (sub) return { back: "Link TikTok Shop", title: sub.title, sub: sub.sub };
    return {
      back: adminBackLabel("Cài đặt"),
      title: "Link TikTok Shop",
      sub: () => (!tiktokState.data ? "" : tiktokState.data.enabled ? `${ttRunning()} link đang chạy` : `${ttRunning()} link · nút TikTok Shop đang tắt, người chơi chưa thấy`),
    };
  }

  function openTtSub(id) {
    changeAdminScreen(() => {
      tiktokState.sub = id;
      tiktokState.open = "";
      renderTikTokLinks();
    });
  }

  function ttApply(data) {
    tiktokState.data = data;
    const counts = adminState.stats?.config_status?.tiktok_links;
    if (counts) counts.queue = (data.shops || []).length; // Hôm nay says the same number
    renderTikTokLinks();
  }

  const TQ_GLASS = `<i aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg></i>`;
  const TQ_GO = `<span class="tq-go" aria-hidden="true"></span>`;
  const tqNum = (n) => Number(n || 0).toLocaleString("vi-VN");
  const tqDown = (open) => `<span class="tq-down${open ? " is-up" : ""}" aria-hidden="true"></span>`;

  function tqAvatar(name) {
    const words = String(name).trim().split(/\s+/);
    const initials = (words.length > 1 ? words[0][0] + words[1][0] : words[0].slice(0, 2)).toLocaleUpperCase("vi");
    const tone = [...String(name)].reduce((n, ch) => n + ch.codePointAt(0), 0) % 6;
    return `<span class="ag-avatar ag-a${tone}" aria-hidden="true">${escapeHtml(initials)}</span>`;
  }

  // One product of that shop: the seller's own photo (only the site owner sees it here), a tap = bigger.
  function tqItemHtml(i) {
    const com = i.commission == null ? "hoa hồng chưa rõ" : `hoa hồng ${String(Math.round(i.commission * 100) / 100).replace(".", ",")}%`;
    const pic = i.image
      ? `<button type="button" class="tq-pic" data-tq-zoom="${Number(i.id)}" aria-label="Phóng to ảnh ${escapeHtml(i.name)}"><img src="${escapeHtml(i.image)}" alt="" loading="lazy" referrerpolicy="no-referrer" />${TQ_GLASS}</button>`
      : `<span class="tq-pic">${iconImg("picture")}</span>`;
    return `<div class="tq-item">${pic}<div class="tq-text"><b>${escapeHtml(i.name)}</b>
      <div class="tq-price">${i.price ? escapeHtml(vnd(i.price)) : "Chưa có giá"}</div>
      <small>${i.sold == null ? "Chưa rõ đã bán mấy cái" : `Đã bán ${tqNum(i.sold)}`} · ${com}</small>
      <span class="tq-note${i.note?.tone ? ` is-${i.note.tone}` : ""}">${escapeHtml(i.note?.text || "")}</span></div></div>`;
  }

  function tqActsHtml(s) {
    const busy = tiktokState.busy === s.key;
    return `<div class="tq-acts"><button type="button" class="ag-pill ag-primary" data-tq-answer="trust"${tiktokState.busy ? " disabled" : ""}>${busy ? "Đang tạo link…" : "Tin shop này"}</button><button type="button" class="ag-pill ag-ghost" data-tq-answer="block"${tiktokState.busy ? " disabled" : ""}>Không</button></div>`;
  }

  const tqSub = (s) => `${s.items.length} mẫu · đã bán ${tqNum(s.sold)}`;

  function tqShopHtml(s, wide) {
    const open = tiktokState.shop === s.key;
    return `<div class="tq-shop${wide && open ? " is-sel" : ""}" data-tq-shop="${escapeHtml(s.key)}">
      <button type="button" class="ag-job" data-tq-open ${wide ? `aria-current="${open}"` : `aria-expanded="${open}"`}>${tqAvatar(s.shop)}<span class="ag-job-text"><b>${escapeHtml(s.shop)}</b><small>${tqSub(s)}</small></span>${wide ? TQ_GO : tqDown(open)}</button>
      ${
        open && !wide
          ? `<div class="tq-body">${s.items.map(tqItemHtml).join("")}${tqActsHtml(s)}
          <a class="tq-link" href="${escapeHtml(s.items[0].url)}" target="_blank" rel="noopener noreferrer">Xem shop trong app TikTok${TQ_GO}</a></div>`
          : ""
      }</div>`;
  }

  function tqDoneHtml(a) {
    return `<div class="ag-job tq-done"><span class="tq-check" aria-hidden="true">✓</span><span class="ag-job-text"><b>${escapeHtml(a.shop)}</b><small>${escapeHtml(a.text)}</small></span><button type="button" class="tq-back" data-tq-undo${tiktokState.busy ? " disabled" : ""}>Hoàn tác</button></div>`;
  }

  // On a computer: the shop picked on the left, its products and a code to open it on the phone
  // (TikTok does not show product pages in a computer's browser).
  function tqPanelHtml(s) {
    let code = "";
    try {
      code = window.SmashQR.svg(s.items[0].url);
    } catch (_) {}
    return `<div class="tq-panel" data-tq-shop="${escapeHtml(s.key)}"><h2>${escapeHtml(s.shop)}</h2><p class="tq-lead">${tqSub(s)}</p>
      ${s.items.map(tqItemHtml).join("")}${tqActsHtml(s)}
      ${code ? `<div class="tq-qr"><span class="tq-code">${code}</span><p>Quét bằng điện thoại để xem shop trong app TikTok. Trên máy tính TikTok không cho xem trang sản phẩm.</p></div>` : ""}</div>`;
  }

  const TQ_SKIP_SHOWN = 3;

  function tqSkippedHtml(d) {
    const groups = d.skipped || [];
    const n = groups.reduce((sum, g) => sum + g.items.length, 0);
    if (!n) return "";
    const open = tiktokState.skipOpen;
    return `<h3 class="ag-section-title">App đã tự bỏ qua</h3><div class="ag-jobs">
      <button type="button" class="ag-job" data-tq-skip aria-expanded="${open}"><span class="ag-job-ico">${iconImg("scale")}</span><span class="ag-job-text"><b>${n} tin không cần bạn xem</b><small>Chưa bán được, hoặc không hoa hồng</small></span>${tqDown(open)}</button>
      ${
        open
          ? groups
              .map((g) => {
                const shown = tiktokState.skipAll[g.why] ? g.items : g.items.slice(0, TQ_SKIP_SHOWN);
                const more = g.items.length - shown.length;
                return `<p class="tq-group">${escapeHtml(g.label)} · ${g.items.length}</p>${shown
                  .map(
                    (i) => `<div class="ag-job tq-skip"><span class="ag-job-text"><b>${escapeHtml(i.name)}</b><small>${escapeHtml(i.shop || "không rõ shop")}${i.price ? ` · ${escapeHtml(vnd(i.price))}` : ""}${i.sold ? ` · đã bán ${tqNum(i.sold)}` : ""}</small></span><button type="button" class="ag-job-pill" data-tq-keep="${Number(i.id)}">Xem lại</button></div>`
                  )
                  .join("")}${more ? `<button type="button" class="tq-link is-more" data-tq-more="${escapeHtml(g.why)}">Xem thêm ${more} tin${tqDown(false)}</button>` : ""}`;
              })
              .join("")
          : ""
      }</div>`;
  }

  const TT_USED_UP = /hết lượt/;

  function tqNightText(a) {
    if (a.running) return "Đang tìm…";
    if (!a.search) return "Đang tắt · link đang chạy vẫn tự làm mới";
    if (!a.last_run) return "Chưa chạy lần nào";
    const day = a.last_run.slice(0, 10);
    const added = `${day === vnToday() ? "Hôm nay" : `Lần gần nhất ${dateShort(day)}`} thêm ${Number(a.last?.auto || 0)} mẫu`;
    return day === vnToday() && Number(a.calls_today || 0) >= Number(a.daily_calls || 1) ? `${added} · hết lượt, mai chạy tiếp` : added;
  }

  function tqRunningHtml(d) {
    const a = d.auto || {};
    const row = (sub, icon, title, small) =>
      `<button type="button" class="ag-job" data-tq-sub="${sub}"><span class="ag-job-ico">${iconImg(icon)}</span><span class="ag-job-text"><b>${title}</b><small>${small}</small></span>${TQ_GO}</button>`;
    const errs = (a.last?.errors || []).filter((x) => x && !TT_USED_UP.test(x));
    const due = Number(d.counts?.manual_due || 0);
    return `<h3 class="ag-section-title">Đang chạy</h3><div class="ag-jobs">
      ${row("links", "send", `${ttRunning()} link cho người chơi`, due ? `${due} link dán tay sắp hết hạn, cần dán lại` : "App tự làm mới trước khi hết hạn")}
      ${
        a.key
          ? `<div class="ag-job"><span class="ag-job-ico">${iconImg("clock")}</span><span class="ag-job-text"><b>Tự tìm mỗi đêm</b><small>${escapeHtml(tqNightText(a))}</small></span><button type="button" class="ag-switch${a.search ? " is-on" : ""}" role="switch" aria-checked="${Boolean(a.search)}" aria-label="Tự tìm mỗi đêm" data-tq-search></button></div>
      ${row("trusted", "shop", `Shop bạn tin · ${(a.trusted_shops || []).length}`, "Mẫu mới của các shop này tự lên")}
      ${row("blocked", "shield", `Shop bạn không nhận · ${(a.blocked_shops || []).length}`, "App không đề xuất nữa")}`
          : ""
      }</div>${errs.length ? `<p class="advisor-error tq-err">Lần chạy gần nhất: ${errs.map(escapeHtml).join(" · ")}</p>` : ""}`;
  }

  const TT_NO_KEY = `<div class="ag-products-status">
      <span><strong>Chưa nối API ACCESSTRADE.</strong> Khi có khoá, app tự tìm sản phẩm trên TikTok Shop qua ACCESSTRADE, tự kiểm tra, tự tạo link và tự làm mới trước ngày 100. Bạn chỉ trả lời shop nào tin được.</span>
      <span>Cách nối: ACCESSTRADE → Tài khoản → API key, chép khoá → Botkeep → Environment → thêm <code>SMASHPAY_ACCESSTRADE_API_KEY</code> → Restart.</span>
    </div>`;

  function tqMainHtml(d) {
    if (!d.auto?.key) return TT_NO_KEY + tqRunningHtml(d);
    const wide = !matchMedia(ADMIN_PHONE).matches;
    const shops = d.shops || [];
    const done = tiktokState.answered;
    if (tiktokState.shop === null || (wide && !shops.some((s) => s.key === tiktokState.shop))) tiktokState.shop = shops[0]?.key || "";
    const rows = shops.map((s) => tqShopHtml(s, wide));
    if (done) rows.splice(Math.min(done.at, rows.length), 0, tqDoneHtml(done));
    if (!shops.length)
      rows.push(`<div class="ag-job"><span class="tq-check" aria-hidden="true">✓</span><span class="ag-job-text"><b>Bạn đã xem hết</b><small>${d.auto.search ? "App tìm tiếp mỗi đêm, có shop mới sẽ báo ở Hôm nay" : "Bật Tự tìm mỗi đêm thì app tìm tiếp"}</small></span></div>`);
    const list = `<div class="ag-jobs tq-list">${rows.join("")}</div>${
      shops.length ? `<p class="ag-job-foot">Tin: món này lên ngay, mẫu khác của shop về sau tự lên nếu qua phép kiểm. Không: app thôi đề xuất shop này.</p>` : ""
    }`;
    const head = `<h3 class="ag-section-title">Shop chờ bạn xem${shops.length ? ` · ${shops.length}` : ""}</h3>${
      shops.length ? `<p class="tq-lead">App đã kiểm đúng mẫu và còn hàng. Bạn chỉ trả lời: shop này tin được không?</p>` : ""
    }`;
    const picked = wide && shops.find((s) => s.key === tiktokState.shop);
    const rest = tqSkippedHtml(d) + tqRunningHtml(d);
    return head + (picked ? `<div class="tq-two"><div>${list}${rest}</div>${tqPanelHtml(picked)}</div>` : list + rest);
  }

  function ttLinksHtml(d) {
    const c = d.counts || {};
    const items = (d.items || []).filter((i) => !tiktokState.kind || i.kind === tiktokState.kind);
    return `<div class="ag-products-tabs">${TT_KINDS.map(
        ([k, label]) => `<button type="button" class="advisor-chip${tiktokState.kind === k ? " active" : ""}" data-tt-kind="${k}">${escapeHtml(label)}</button>`
      ).join("")}</div>
      <p class="tq-lead">Sản phẩm hay được bấm xem giá nhất ở trên. ↻ là số ngày tới lúc app tự làm mới; link TikTok Shop chỉ dùng được ${Number(d.link_days || 100)} ngày.${c.expired ? ` ${Number(c.expired)} link đã hết hạn.` : ""} Đừng tự bấm hay tự mua qua link của mình.</p>
      <div class="ag-tt-list">${items.map(ttRowHtml).join("") || `<p class="muted small" style="padding:12px 14px">Không có sản phẩm.</p>`}</div>
      ${d.auto?.key ? `<div class="tq-foot-act"><button type="button" class="ag-pill ag-ghost" data-tt-run="1"${d.auto.running ? " disabled" : ""}>${d.auto.running ? "Đang tìm…" : "Tìm thêm ngay"}</button></div>` : ""}`;
  }

  function ttShopsHtml(d) {
    const trusted = tiktokState.sub === "trusted";
    const names = (trusted ? d.auto?.trusted_shops : d.auto?.blocked_shops) || [];
    return `<p class="tq-lead">${
      trusted
        ? "Mẫu mới của các shop này tự lên nếu đúng tên, đúng tầm giá và còn hàng. Shop có tên hãng kèm “Official”, “Store”, “Mall” đã được tin sẵn. Bỏ một shop thì link đang chạy của shop vẫn giữ."
        : "App không đề xuất các shop này nữa. Cho lại thì tin của shop quay về mục chờ bạn xem."
    }</p>${
      names.length
        ? `<div class="ag-jobs">${names
            .map((n) => `<div class="ag-job">${tqAvatar(n)}<span class="ag-job-text"><b>${escapeHtml(n)}</b></span><button type="button" class="ag-job-pill" data-tq-${trusted ? "untrust" : "unblock"}="${escapeHtml(n)}">${trusted ? "Bỏ" : "Cho lại"}</button></div>`)
            .join("")}</div>`
        : `<p class="muted small" style="margin:0 6px">Chưa có shop nào.</p>`
    }${trusted ? `<div class="tq-add"><input type="text" data-tq-add-name maxlength="120" placeholder="Tên shop trên TikTok" aria-label="Tên shop trên TikTok" autocomplete="off" /><button type="button" class="ag-pill ag-ghost" data-tq-add>Thêm</button></div>` : ""}`;
  }

  function ttRowHtml(i) {
    const open = tiktokState.open === i.pkey;
    const label = `${i.brand ? `${i.brand} ` : ""}${i.name}`;
    return `<div class="ag-tt-row is-${i.state}${open ? " is-open" : ""}" data-tt="${escapeHtml(i.pkey)}">
      <button type="button" class="ag-tt-main" data-tt-open="1" aria-expanded="${open ? "true" : "false"}">
        <span class="ag-tt-text"><small>${escapeHtml(i.kind_label)}${i.source ? ` · ${escapeHtml(TT_SOURCE[i.source] || "")}` : ""}${i.clicks ? ` · ${i.clicks} lượt bấm Shopee / 90 ngày` : ""}</small><b>${escapeHtml(label)}</b>${
          i.tt_shop ? `<small>${escapeHtml(i.tt_shop)}</small>` : ""
        }</span>
        <span class="ag-tt-state">${escapeHtml(ttStateText(i))}</span>
      </button>
      ${
        open
          ? `<div class="ag-tt-edit">
          <p class="muted small" style="margin:0 0 6px;">${
            tiktokState.data?.auto?.key
              ? "Dán <strong>link sản phẩm TikTok</strong> (Chia sẻ → Sao chép liên kết): app tự tạo link tiếp thị và tự làm mới. Dán link ACCESSTRADE có sẵn cũng được, nhưng phải tự làm mới."
              : "Dán link tạo ở ACCESSTRADE → Product Feeds → Tạo link tuỳ chỉnh. Khi nối API ACCESSTRADE, chỉ cần dán link sản phẩm TikTok."
          }</p>
          <div class="form-group"><label>Link sản phẩm TikTok hoặc link ACCESSTRADE</label>
            <input type="url" inputmode="url" data-tt-url value="${escapeHtml(i.url || "")}" placeholder="https://…" maxlength="600" autocomplete="off" /></div>
          <div class="form-group"><label>Ngày tạo link <small class="muted">(dán link mới thì tự lấy hôm nay)</small></label>
            <input type="date" data-tt-made value="${escapeHtml(i.state === "expired" ? "" : i.made_on || "")}" /></div>
          ${i.note ? `<p class="ag-tt-note">${escapeHtml(i.note)}</p>` : ""}
          <div class="admin-ads-actions">
            <button type="button" class="btn btn-primary btn-sm" data-tt-save="1">Lưu</button>
            ${i.url ? `<button type="button" class="btn btn-ghost-danger btn-sm" data-tt-remove="1">Bỏ link</button>` : ""}
          </div>
        </div>`
          : ""
      }
    </div>`;
  }

  function renderTikTokLinks() {
    const box = document.getElementById("admin-tiktok-box");
    const d = tiktokState.data;
    if (!box || !d) return;
    box.innerHTML = tiktokState.sub === "links" ? ttLinksHtml(d) : tiktokState.sub ? ttShopsHtml(d) : tqMainHtml(d);
    // The seller took the photo down: a drawn one, nothing to zoom.
    box.querySelectorAll(".tq-pic img:not(.ico)").forEach((img) => {
      img.onerror = () => {
        img.onerror = null;
        img.src = "/static/img/icons/picture.svg";
        img.parentElement.classList.add("is-lost");
        img.parentElement.disabled = true;
      };
    });
    updateAdminHeading();
  }

  async function ttPost(url, body, method = "POST") {
    ttApply(await adminFetch(url, { method, body: JSON.stringify(body) }));
  }

  // The nightly run starts after 3 in the morning.
  function tqNextNight() {
    const hour = Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Ho_Chi_Minh", hour: "2-digit", hour12: false }).format(new Date()));
    return hour < 3 ? "3 giờ sáng nay" : "3 giờ sáng mai";
  }

  function tqAnswerText(action, { added, later }) {
    if (action === "block") return "Không nhận · app thôi đề xuất";
    if (added && later) return `Đã tin · ${added} mẫu đã lên, ${later} mẫu lên lúc ${tqNextNight()}`;
    if (added) return `Đã tin · ${added} mẫu đã lên`;
    return later ? `Đã tin · lên lúc ${tqNextNight()}` : "Đã tin · mẫu mới của shop sẽ tự lên";
  }

  async function tqAnswer(key, action) {
    const old = tiktokState.answered;
    const shops = tiktokState.data?.shops || [];
    const at = shops.findIndex((s) => s.key === key);
    const name = action === "undo" ? old?.shop : shops[at]?.shop;
    if (!name || tiktokState.busy) return;
    tiktokState.busy = key;
    renderTikTokLinks();
    try {
      const out = await adminFetch("/api/admin/advisor-tiktok/shops", { method: "POST", body: JSON.stringify({ shop: name, action }) });
      tiktokState.busy = "";
      if (action === "undo") {
        tiktokState.answered = null;
        tiktokState.shop = key;
      } else {
        tiktokState.answered = { key, shop: name, at, text: tqAnswerText(action, out.answer || {}) };
        tiktokState.shop = (shops[at + 1] || shops[at - 1])?.key || "";
      }
      tiktokState.hold = Date.now() + 500; // the next shop is now where the finger is
      ttApply(out);
    } catch (err) {
      tiktokState.busy = "";
      showToast(err.message);
      renderTikTokLinks();
    }
  }

  async function tqZoom(id) {
    const item = (tiktokState.data?.shops || []).flatMap((s) => s.items).find((i) => i.id === id);
    if (!item) return;
    try {
      (await loadAdvisorScript()).zoomPhoto({ name: item.name, src: item.image, credit: "Ảnh của shop trên TikTok, chỉ bạn thấy ở đây" });
    } catch (err) {
      showToast(err.message);
    }
  }

  async function onTikTokClick(e) {
    const hit = (name) => e.target.closest(`[data-tq-${name}]`);
    const shopKey = e.target.closest("[data-tq-shop]")?.dataset.tqShop;
    if (hit("answer")) {
      if (Date.now() > tiktokState.hold) tqAnswer(shopKey, hit("answer").dataset.tqAnswer);
      return;
    }
    if (hit("undo")) return void tqAnswer(tiktokState.answered?.key, "undo");
    if (hit("zoom")) return void tqZoom(Number(hit("zoom").dataset.tqZoom));
    if (hit("open")) {
      if (tiktokState.busy) return;
      tiktokState.shop = tiktokState.shop === shopKey && matchMedia(ADMIN_PHONE).matches ? "" : shopKey;
      return renderTikTokLinks();
    }
    if (hit("skip")) {
      tiktokState.skipOpen = !tiktokState.skipOpen;
      return renderTikTokLinks();
    }
    if (hit("more")) {
      tiktokState.skipAll[hit("more").dataset.tqMore] = true;
      return renderTikTokLinks();
    }
    if (hit("sub")) return openTtSub(hit("sub").dataset.tqSub);
    const auto = tiktokState.data?.auto || {};
    const settings = (body) => ttPost("/api/admin/advisor-tiktok/settings", body, "PUT");
    let work = null;
    if (hit("keep")) {
      const id = Number(hit("keep").dataset.tqKeep);
      work = () =>
        ttPost(`/api/admin/advisor-tiktok/candidates/${id}`, { action: "keep" }).then(() => {
          tiktokState.shop = (tiktokState.data.shops || []).find((s) => s.items.some((i) => i.id === id))?.key || "";
          renderTikTokLinks();
          document.querySelector(`[data-tq-shop="${CSS.escape(tiktokState.shop)}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
        });
    } else if (hit("search")) {
      work = () => settings({ search: !auto.search });
    } else if (hit("untrust")) {
      const name = hit("untrust").dataset.tqUntrust;
      work = () => settings({ trusted_shops: (auto.trusted_shops || []).filter((n) => n !== name) });
    } else if (hit("unblock")) {
      const name = hit("unblock").dataset.tqUnblock;
      work = () => ttPost("/api/admin/advisor-tiktok/shops", { shop: name, action: "undo" });
    } else if (hit("add")) {
      const name = String(document.querySelector("[data-tq-add-name]")?.value || "").trim();
      if (!name) return;
      work = () => settings({ trusted_shops: [...(auto.trusted_shops || []), name] });
    }
    if (work) {
      const btn = e.target.closest("button");
      btn.disabled = true;
      tiktokState.answered = null; // its place in the list may not be right any more
      try {
        await work();
      } catch (err) {
        showToast(err.message);
        btn.disabled = false;
      }
      return;
    }
    if (e.target.closest("[data-tt-run]")) {
      try {
        const out = await adminFetch("/api/admin/advisor-tiktok/run", { method: "POST" });
        showToast(out.started ? "Đang tìm — vài phút sau mở lại mục này." : "Lần chạy trước còn đang chạy.");
      } catch (err) {
        showToast(err.message);
      }
      return;
    }
    const kind = e.target.closest("[data-tt-kind]");
    if (kind) {
      tiktokState.kind = kind.dataset.ttKind;
      tiktokState.open = "";
      renderTikTokLinks();
      return;
    }
    const row = e.target.closest("[data-tt]");
    if (!row) return;
    if (e.target.closest("[data-tt-open]")) {
      tiktokState.open = tiktokState.open === row.dataset.tt ? "" : row.dataset.tt;
      renderTikTokLinks();
      return;
    }
    const save = e.target.closest("[data-tt-save]");
    const remove = e.target.closest("[data-tt-remove]");
    if (!save && !remove) return;
    if (remove && !confirm("Bỏ link TikTok Shop của sản phẩm này? Nút TikTok Shop sẽ không hiện cho sản phẩm này nữa.")) return;
    const url = remove ? "" : String(row.querySelector("[data-tt-url]")?.value || "").trim();
    const old = (tiktokState.data?.items || []).find((i) => i.pkey === row.dataset.tt) || {};
    let made = remove ? null : row.querySelector("[data-tt-made]")?.value || null;
    // A new link was made today unless the owner picked another day.
    if (url && url !== old.url && made === old.made_on) made = null;
    const btns = row.querySelectorAll("button");
    btns.forEach((b) => (b.disabled = true));
    try {
      const saved = await adminFetch("/api/admin/advisor-tiktok", {
        method: "PUT",
        body: JSON.stringify({ pkey: row.dataset.tt, url, made_on: made }),
      });
      tiktokState.open = "";
      ttApply(saved);
      showToast(url ? "Đã lưu link TikTok Shop." : "Đã bỏ link.");
    } catch (err) {
      showToast(err.message);
      btns.forEach((b) => (b.disabled = false));
    }
  }

  // ---------- Ảnh sản phẩm (19/12/2026, phương án B): the brand's own photos ----------
  const imagesState = { data: null };

  async function loadAdvisorImages() {
    const box = document.getElementById("admin-images-box");
    if (!box) return;
    try {
      imagesState.data = await adminFetch("/api/admin/advisor-images");
      renderAdvisorImages();
    } catch (err) {
      box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message)}</p>`;
    }
  }

  function renderAdvisorImages() {
    const box = document.getElementById("admin-images-box");
    const d = imagesState.data;
    if (!box || !d) return;
    const items = d.items || [];
    const off = new Set(d.off_brands || []);
    const brands = [...new Set([...(d.sites || []), ...items.map((i) => i.brand), ...off])].sort();
    const per = (b, st) => items.filter((i) => i.brand === b && i.status === st).length;
    const shown = items.filter((i) => i.status === "ok" && i.src);
    const removed = items.filter((i) => i.status === "removed");
    box.innerHTML = `
      <p class="muted small" style="margin:0 0 8px;">Ảnh của chính hãng, lấy từ trang của hãng (không lấy ảnh shop hay sàn), lưu bản nhỏ trên máy chủ SmashPay và luôn ghi "Ảnh: tên hãng" kèm link về trang hãng. Mẫu không tìm thấy trên trang hãng thì dùng hình vẽ của app. Hãng nào yêu cầu gỡ: tắt hãng đó, mọi ảnh của hãng bị xoá ngay.</p>
      <div class="ag-products-status"><span>${Number(d.counts?.ok || 0)} mẫu có ảnh · ${Number(d.counts?.none || 0)} chưa tìm thấy · ${Number(d.counts?.removed || 0)} đã gỡ</span></div>
      <div class="ag-img-brands">${brands
        .map(
          (b) => `<label class="admin-check"><input type="checkbox" data-img-brand="${escapeHtml(b)}" ${off.has(b) ? "" : "checked"} /> ${escapeHtml(b)} <small class="muted">· ${per(b, "ok")} ảnh</small></label>`
        )
        .join("")}</div>
      <div class="admin-ads-actions" style="margin:8px 0 10px;"><button type="button" class="btn btn-secondary btn-sm" data-img-run="1">Tìm ảnh ngay</button></div>
      ${
        shown.length
          ? `<div class="ag-img-grid">${shown
              .map(
                (i) => `
          <figure class="ag-img" data-img="${escapeHtml(i.pkey)}">
            <span class="ag-img-frame"><img src="${escapeHtml(i.src)}" alt="" loading="lazy" /></span>
            <figcaption><strong>${escapeHtml(`${i.brand} ${i.model}`)}</strong><small>${i.page ? `<a href="${escapeHtml(i.page)}" target="_blank" rel="noopener noreferrer">trang hãng ↗</a>` : ""}</small></figcaption>
            <button type="button" class="btn btn-ghost-danger btn-xs" data-img-remove="1">Gỡ ảnh</button>
          </figure>`
              )
              .join("")}</div>`
          : `<p class="muted small">Chưa có ảnh nào — ảnh được tìm trong lần chạy hằng ngày (sau 3 giờ sáng) hoặc khi bấm "Tìm ảnh ngay".</p>`
      }
      ${
        removed.length
          ? `<p class="muted small" style="margin:10px 0 4px;">Đã gỡ:</p>${removed
              .map(
                (i) => `<div class="ag-img-removed" data-img="${escapeHtml(i.pkey)}"><span>${escapeHtml(`${i.brand} ${i.model}`)}</span><button type="button" class="btn btn-secondary btn-xs" data-img-back="1">Đưa lại</button></div>`
              )
              .join("")}`
          : ""
      }`;
  }

  async function onImagesClick(e) {
    if (e.target.closest("[data-img-run]")) {
      try {
        const out = await adminFetch("/api/admin/advisor-images/run", { method: "POST" });
        showToast(out.started ? "Đang tìm ảnh — vài phút sau mở lại mục này." : "Lần kiểm tra hằng ngày đang chạy, ảnh được tìm trong lần đó.");
      } catch (err) {
        showToast(err.message);
      }
      return;
    }
    const row = e.target.closest("[data-img]");
    const back = e.target.closest("[data-img-back]");
    if (!row || !(back || e.target.closest("[data-img-remove]"))) return;
    if (!back && !confirm("Gỡ ảnh này? Mẫu sẽ dùng hình vẽ của app, máy chủ không lấy lại ảnh cho tới khi bạn bấm Đưa lại.")) return;
    try {
      imagesState.data = await adminFetch("/api/admin/advisor-images/remove", {
        method: "POST",
        body: JSON.stringify({ pkey: row.dataset.img, back: !!back }),
      });
      renderAdvisorImages();
      showToast(back ? "Lần chạy tới sẽ lấy lại ảnh này." : "Đã gỡ ảnh.");
    } catch (err) {
      showToast(err.message);
    }
  }

  async function onImagesChange(e) {
    const input = e.target.closest("[data-img-brand]");
    if (!input) return;
    const brand = input.dataset.imgBrand;
    if (!input.checked && !confirm(`Tắt ảnh của ${brand}? Mọi ảnh của hãng này bị xoá ngay và không lấy lại cho tới khi bạn bật lại.`)) {
      input.checked = true;
      return;
    }
    try {
      imagesState.data = await adminFetch("/api/admin/advisor-images/brands", {
        method: "PUT",
        body: JSON.stringify({ brand, off: !input.checked }),
      });
      renderAdvisorImages();
    } catch (err) {
      showToast(err.message);
      input.checked = !input.checked;
    }
  }

  async function loadAdvisorProducts(status) {
    if (status) productsState.status = status;
    const box = document.getElementById("admin-products-box");
    if (!box) return;
    productsState.busy = true;
    try {
      productsState.data = await adminFetch(`/api/admin/advisor-products?status=${encodeURIComponent(productsState.status)}`);
      renderAdvisorProducts();
    } catch (err) {
      box.innerHTML = `<p class="advisor-error">${escapeHtml(err.message)}</p>`;
    } finally {
      productsState.busy = false;
    }
  }

  function productSpecs(item) {
    const out = [];
    const price = item.price_vnd || item.price_vnd_per_set || item.price_vnd_per_tube;
    out.push(Array.isArray(price) && price[1] ? `${vnd(price[0])}–${vnd(price[1])}` : "Chưa có giá");
    if (item.kind === "racket") {
      out.push((item.weights || []).join("/") || "—", BALANCE_VI[item.balance] || "thiếu cân bằng", FLEX_VI[item.flex] || "thiếu độ cứng");
      if (item.max_tension_lbs) out.push(`≤ ${item.max_tension_lbs} lbs`);
    } else if (item.kind === "string") {
      out.push(item.gauge_mm ? `${item.gauge_mm} mm` : "thiếu cỡ cước");
    } else if (item.kind === "shuttle") {
      out.push(GRADE_VI[item.grade] || "thiếu loại cầu");
    }
    return out;
  }

  function productFixHtml(row) {
    const item = row.item;
    const sel = (field, map, value) =>
      `<label class="ag-fix"><small>${field === "balance" ? "Cân bằng" : field === "flex" ? "Độ cứng" : "Loại cầu"}</small><select data-product-fix="${field}">${[
        ["", "—"],
        ...Object.entries(map),
      ]
        .map(([k, v]) => `<option value="${k}"${value === k ? " selected" : ""}>${escapeHtml(v)}</option>`)
        .join("")}</select></label>`;
    if (item.kind === "racket") return `<div class="ag-fix-row">${sel("balance", BALANCE_VI, item.balance)}${sel("flex", FLEX_VI, item.flex)}</div>`;
    if (item.kind === "shuttle") return `<div class="ag-fix-row">${sel("grade", GRADE_VI, item.grade)}</div>`;
    return "";
  }

  function productCardHtml(row) {
    const item = row.item;
    const links = [item.official_url, ...(item.sources || [])].filter((u, i, all) => u && all.indexOf(u) === i).slice(0, 3);
    const host = (u) => {
      try {
        return new URL(u).hostname.replace(/^www\./, "");
      } catch (_) {
        return u;
      }
    };
    const actions = {
      candidate: [["approve", "Duyệt", "btn-primary"], ["reject", "Loại", "btn-ghost-danger"]],
      approved: [["retire", "Gỡ khỏi gợi ý", "btn-ghost-danger"]],
      rejected: [["wait", "Xem lại", "btn-secondary"]],
      retired: [["approve", "Đưa lại", "btn-secondary"]],
    }[row.status] || [];
    return `
      <article class="ag-product" data-product="${Number(row.id)}">
        <div class="ag-product-head">
          <span class="ag-product-kind">${escapeHtml(PRODUCT_KIND[row.kind] || row.kind)}</span>
          <strong>${escapeHtml(`${item.brand} ${item.model}`)}</strong>
          <span class="ag-product-score">${Math.round((Number(row.score) || 0) * 100)}%</span>
        </div>
        <p class="muted small ag-product-specs">${productSpecs(item).map(escapeHtml).join(" · ")}${item.released ? ` · ra mắt ${escapeHtml(item.released)}` : ""}</p>
        ${item.note_vi ? `<p class="small ag-product-note">${escapeHtml(item.note_vi)}</p>` : ""}
        ${
          (row.checks || []).length
            ? `<ul class="ag-product-checks">${row.checks
                .map((c) => `<li class="${c.ok === true ? "is-ok" : c.ok === false ? "is-bad" : "is-na"}">${escapeHtml(c.text)}</li>`)
                .join("")}</ul>`
            : `<p class="muted small">Chưa kiểm — bấm "Kiểm lại".</p>`
        }
        ${row.reason ? `<p class="small ag-product-reason">${escapeHtml(row.reason)}</p>` : ""}
        <p class="muted small">${links.length ? `Nguồn: ${links.map((u) => `<a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer">${escapeHtml(host(u))}</a>`).join(" · ")}` : "Không có nguồn"} · ${
          row.source === "gemini" ? "Gemini tìm" : row.source === "research" ? "danh sách nghiên cứu" : escapeHtml(row.source || "")
        }${row.auto ? " · tự duyệt" : ""}</p>
        ${row.status === "candidate" ? productFixHtml(row) : ""}
        <div class="admin-ads-actions">
          ${actions.map(([act, label, cls]) => `<button type="button" class="btn ${cls} btn-sm" data-product-act="${act}">${label}</button>`).join("")}
          <button type="button" class="btn btn-secondary btn-sm" data-product-check="1">Kiểm lại</button>
        </div>
      </article>`;
  }

  function renderAdvisorProducts() {
    const box = document.getElementById("admin-products-box");
    const d = productsState.data;
    if (!box || !d) return;
    const counts = d.counts || {};
    const st = d.state || {};
    const last = st.last || {};
    box.innerHTML = `
      <p class="muted small" style="margin:0 0 8px;">Sản phẩm mới chỉ vào gợi ý khi máy chủ tự đọc được trang sản phẩm (trang hãng hoặc trang tin cậy) có đúng tên mẫu và thông số không mâu thuẫn. Còn lại chờ bạn duyệt ở đây. Không lấy dữ liệu từ Shopee, Lazada, Tiki, TikTok Shop.</p>
      <div class="ag-products-status">
        <span>${d.has_key ? `Gemini: đã có khoá · còn ${Number(d.calls_left)}/${Number(d.daily_calls)} lượt hôm nay${d.model ? ` · ${escapeHtml(d.model)}` : ""}` : "Chưa có khoá Gemini (SMASHPAY_GEMINI_API_KEY) — vẫn kiểm sản phẩm từ danh sách nghiên cứu"}</span>
        <span>${st.last_run ? `Lần chạy gần nhất: ${escapeHtml(st.last_run)} · thêm ${Number(last.added || 0)}, kiểm ${Number(last.checked || 0)}, tự duyệt ${Number(last.approved || 0)}${(last.errors || []).length ? ` · ${last.errors.length} lỗi` : ""}` : "Chưa chạy lần nào"}${st.running ? " · đang chạy…" : ""}</span>
        <span>Danh sách gốc: ${Number(d.static?.rackets || 0)} vợt · ${Number(d.static?.strings || 0)} cước · ${Number(d.static?.shoes || 0)} giày · ${Number(d.static?.shuttles || 0)} cầu</span>
      </div>
      <label class="admin-check"><input type="checkbox" data-product-auto ${d.settings?.auto ? "checked" : ""} /> Tự duyệt khi đủ bằng chứng (tắt thì mọi sản phẩm mới chờ bạn)</label>
      <div class="admin-ads-actions" style="margin:8px 0 10px;">
        <button type="button" class="btn btn-primary btn-sm" data-product-run="1" ${st.running ? "disabled" : ""}>Chạy kiểm tra ngay</button>
      </div>
      <div class="ag-products-tabs">${PRODUCT_STATUS.map(
        ([key, label]) =>
          `<button type="button" class="advisor-chip${productsState.status === key ? " active" : ""}" data-product-status="${key}">${label} · ${Number(counts[key] || 0)}</button>`
      ).join("")}</div>
      ${
        (d.items || []).length
          ? d.items.map(productCardHtml).join("")
          : `<p class="muted small">Không có sản phẩm nào ở mục này.</p>`
      }`;
  }

  async function onProductsClick(e) {
    if (e.target.closest("#admin-images-box")) return onImagesClick(e);
    const tab = e.target.closest("[data-product-status]");
    if (tab) return loadAdvisorProducts(tab.dataset.productStatus);
    if (e.target.closest("[data-product-run]")) {
      try {
        await adminFetch("/api/admin/advisor-feed/run", { method: "POST" });
        showToast("Đã bắt đầu kiểm tra — vài phút sau bấm lại mục này để xem kết quả.");
        setTimeout(() => loadAdvisorProducts(), 4000);
      } catch (err) {
        showToast(err.message);
      }
      return;
    }
    const card = e.target.closest("[data-product]");
    if (!card) return;
    const id = Number(card.dataset.product);
    const act = e.target.closest("[data-product-act]");
    const check = e.target.closest("[data-product-check]");
    if (!act && !check) return;
    const btns = card.querySelectorAll("button");
    btns.forEach((b) => (b.disabled = true));
    try {
      if (check) {
        await adminFetch(`/api/admin/advisor-products/${id}/check`, { method: "POST" });
      } else {
        const action = act.dataset.productAct;
        if (action === "retire" && !confirm("Gỡ sản phẩm này khỏi gợi ý Tư vấn?")) {
          btns.forEach((b) => (b.disabled = false));
          return;
        }
        const edits = {};
        card.querySelectorAll("[data-product-fix]").forEach((sel) => {
          if (sel.value) edits[sel.dataset.productFix] = sel.value;
        });
        await adminFetch(`/api/admin/advisor-products/${id}`, {
          method: "POST",
          body: JSON.stringify({ action, edits: Object.keys(edits).length ? edits : null }),
        });
        showToast({ approve: "Đã đưa vào gợi ý.", reject: "Đã loại.", retire: "Đã gỡ khỏi gợi ý.", wait: "Đã đưa về chờ duyệt." }[action] || "Đã lưu.");
      }
      await loadAdvisorProducts();
    } catch (err) {
      showToast(err.message);
      btns.forEach((b) => (b.disabled = false));
    }
  }

  async function onProductsChange(e) {
    if (e.target.closest("#admin-images-box")) return onImagesChange(e);
    if (!e.target.matches("[data-product-auto]")) return;
    try {
      await adminFetch("/api/admin/advisor-feed/settings", { method: "PUT", body: JSON.stringify({ auto: e.target.checked }) });
      showToast(e.target.checked ? "Sẽ tự duyệt khi đủ bằng chứng." : "Mọi sản phẩm mới sẽ chờ bạn duyệt.");
    } catch (err) {
      showToast(err.message);
      e.target.checked = !e.target.checked;
    }
  }

  function sessionSectionHtml() {
    return `
      <section class="admin-config-section" id="admin-sec-session">
        <div class="admin-section-head"><h4>🔐 Phiên đăng nhập</h4></div>
        <p class="muted small" style="margin:0 0 6px;">${
          adminState.remember
            ? "Máy này được nhớ 30 ngày: không tự khóa khi để yên. Dùng máy chung thì bấm Khóa ngay khi xong."
            : "Máy này tự khóa sau 30 phút không dùng. Trình duyệt không lưu khóa quản trị, chỉ giữ một phiên ngắn hạn."
        }</p>
        <p class="muted small" style="margin:0 0 10px;">Đổi khóa <code>SMASHPAY_ADMIN_KEY</code> trên máy chủ thì mọi phiên cũ hết hạn ngay.</p>
        <div class="admin-ads-actions">
          <button type="button" class="btn btn-secondary btn-sm" data-admin-lock-now>🔒 Khóa ngay</button>
          <button type="button" class="btn btn-ghost-danger btn-sm" data-admin-revoke-all>Đăng xuất mọi máy</button>
        </div>
      </section>`;
  }

  function dangerSectionHtml() {
    return `
      <section class="admin-config-section admin-danger" id="admin-sec-danger">
        <div class="admin-section-head"><h4>⚠️ Vùng cẩn thận</h4></div>
        <p class="small" style="margin:0 0 8px;"><strong>Về mặc định</strong> bỏ toàn bộ cấu hình đã lưu — link sản phẩm, banner tài trợ, giá PRO, ưu đãi, đối tác, tài khoản nhận tiền, công tắc — và dùng lại file <code>monetization.json</code>. Không hoàn tác được.</p>
        <div class="form-group">
          <label for="input-admin-reset-confirm">Gõ <strong>về mặc định</strong> để mở nút</label>
          <input type="text" id="input-admin-reset-confirm" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="về mặc định" />
        </div>
        <button type="button" id="btn-admin-config-reset" class="btn btn-ghost-danger btn-sm" disabled>↺ Về mặc định</button>
        <hr style="margin:16px 0;border:none;border-top:1px dashed #f3c4c4;" />
        <p class="small" style="margin:0 0 8px;"><strong>Xoá một nhóm</strong> (nhóm thử, nhóm bỏ không còn máy nào giữ quyền chủ): xoá hẳn buổi chơi, thành viên, trận, quỹ, lịch đăng ký của nhóm đó. Chỉ tìm theo <strong>đúng tên</strong> nhóm. Không hoàn tác được. Chủ nhóm còn máy thì nên tự xoá ở Nhóm → Cài đặt.</p>
        <div class="form-group">
          <label for="input-admin-group-name">Tên nhóm</label>
          <input type="text" id="input-admin-group-name" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="80" placeholder="Gõ đúng tên nhóm" />
        </div>
        <button type="button" id="btn-admin-group-find" class="btn btn-secondary btn-sm">Tìm nhóm</button>
        <div id="admin-group-find-result" style="margin-top:10px;"></div>
      </section>`;
  }

  function groupFindHtml(items, name) {
    if (!items.length) return `<p class="muted small" style="margin:0;">Không có nhóm nào tên “${escapeHtml(name)}”.</p>`;
    return items.map((g) => `
      <div class="admin-config-section" style="margin:0 0 8px;padding:10px 12px;">
        <div><strong>${escapeHtml(g.name)}</strong> <span class="muted small">· Nhóm #${Number(g.id)}</span></div>
        <div class="muted small" style="margin:4px 0 8px;">Tạo ${escapeHtml(String(g.created_at || "").slice(0, 10))} · ${Number(g.sessions)} buổi${g.last_played ? ` (gần nhất ${escapeHtml(String(g.last_played).slice(0, 10))})` : ""} · ${Number(g.members)} thành viên · ${Number(g.matches)} trận · ${Number(g.devices)} máy</div>
        ${(g.money_left || []).length ? `<p class="small" style="margin:0 0 8px;color:var(--money-red);">Còn tiền chưa xong: ${g.money_left.map((t) => escapeHtml(t)).join(" · ")}. Xoá là mất sổ của những người này.</p>` : ""}
        <button type="button" class="btn btn-ghost-danger btn-xs" data-admin-group-delete="${Number(g.id)}">🗑 Xoá hẳn nhóm #${Number(g.id)}</button>
      </div>`).join("");
  }

  async function findAdminGroup() {
    const input = document.getElementById("input-admin-group-name");
    const out = document.getElementById("admin-group-find-result");
    const name = String(input?.value || "").trim();
    if (!out) return;
    if (name.length < 2) {
      out.innerHTML = `<p class="muted small" style="margin:0;">Gõ đúng tên nhóm (ít nhất 2 ký tự).</p>`;
      return;
    }
    try {
      const res = await adminFetch(`/api/admin/groups/find?name=${encodeURIComponent(name)}`);
      adminState.groupFind = { name, items: res.items || [] };
      out.innerHTML = groupFindHtml(adminState.groupFind.items, name);
    } catch (err) {
      out.innerHTML = `<p class="small" style="margin:0;color:#b91c1c;">${escapeHtml(err.message)}</p>`;
    }
  }

  async function deleteAdminGroup(id) {
    const g = adminState.selectedGroup?.id === Number(id) ? adminState.selectedGroup : (adminState.groupFind?.items || []).find((x) => Number(x.id) === Number(id));
    if (!g) return;
    const typed = prompt(`Gõ đúng tên nhóm “${g.name}” (#${g.id}) để xoá hẳn. Không hoàn tác được.`);
    if (typed === null) return;
    if (typed !== g.name) return showAdminError("Tên xác nhận chưa khớp. Nhóm chưa bị xoá.");
    const ok = confirm(`Xoá hẳn nhóm “${g.name}” (#${g.id})?\n${g.sessions} buổi, ${g.members} thành viên, ${g.matches ?? "Toàn bộ"} trận sẽ mất. Không hoàn tác được.`);
    if (!ok) return;
    try {
      const res = await adminFetch(`/api/admin/groups/${Number(g.id)}`, {
        method: "DELETE",
        body: JSON.stringify({ confirm_name: g.name }),
      });
      const d = res.deleted || {};
      adminState.groupFind = { name: adminState.groupFind?.name || "", items: (adminState.groupFind?.items || []).filter((x) => x.id !== g.id) };
      adminState.selectedGroup = null;
      closeAdminGroup();
      await Promise.all([loadAdminGroups(), loadAdminOverview(), loadAdminInbox()]);
      const out = document.getElementById("admin-group-find-result");
      if (out) out.innerHTML = `<p class="small" style="margin:0;">✓ Đã xoá nhóm “${escapeHtml(g.name)}” (#${Number(g.id)}): ${Number(d.sessions) || 0} buổi, ${Number(d.members) || 0} thành viên, ${Number(d.matches) || 0} trận.</p>`;
      showToast("Đã xoá nhóm ✓");
    } catch (err) {
      showAdminError(err.message);
    }
  }

  function resetConfirmed() {
    const typed = String(document.getElementById("input-admin-reset-confirm")?.value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/gi, "d")
      .trim()
      .toLowerCase()
      .replace(/\s+/g, " ");
    return typed === "ve mac dinh";
  }

  // ---------- Admin: editable monetization config ----------

  function applyAdminConfigView(view) {
    adminState.config = JSON.parse(JSON.stringify(view.config || {}));
    adminState.saved = JSON.parse(JSON.stringify(view.config || {}));
    adminState.pendingAdOrder = null;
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

  // Kept for the edit handlers: the count comes from comparing saved and edited values.
  function setAdminDirty() {
    updateSectionBar();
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
      const seenIp = adminState.stats?.client_ip;
      if (seenIp) {
        // The per-IP limits (wrong codes, admin key tries…) count this address (16/12/2026).
        statusEl.innerHTML += `<br><small class="muted">Máy chủ thấy máy này ở địa chỉ IP <strong>${escapeHtml(seenIp)}</strong> — phải là IP mạng bạn đang dùng (tra “what is my ip”), không phải 10.x, 172.x hay 192.168.x.</small>`;
      }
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
        ${
          adminState.pendingAdOrder
            ? `<p class="admin-link-hint is-info">📣 Đơn #${Number(adminState.pendingAdOrder.id)} · <strong>${escapeHtml(adminState.pendingAdOrder.shop || "")}</strong> · ${Number(adminState.pendingAdOrder.days)} ngày. Điền link và mô tả, rồi bấm <strong>Lưu</strong>: banner bật và đơn chuyển "Đang chạy". <button type="button" class="btn btn-ghost btn-xs" data-ad-pending-cancel>Bỏ</button></p>`
            : ""
        }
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
        <p class="muted small" style="margin:0 0 10px;">Khi chưa có banner tài trợ đang chạy, app hiện ô "Vị trí còn trống" để sân/shop xem giá và gửi yêu cầu. Yêu cầu hiện ở mục <strong>Hôm nay</strong> và <strong>Tiền</strong>; tiền chuyển vào tài khoản "Mời cà phê" (Cài đặt).</p>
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
        <p class="muted small" style="margin:0 0 10px;">Chủ nhóm thấy thẻ "Nâng cấp PRO" trong tab Thành viên, chọn gói và quét VietQR vào tài khoản "Mời cà phê" bên dưới (nội dung CK: tiền tố + mã mời nhóm). Kích hoạt ở mục <strong>Hôm nay</strong> hoặc <strong>Nhóm</strong>. Đặt giá 0 để ẩn gói đó. PRO đang có: ẩn khu vực quảng cáo cho cả nhóm + xuất báo cáo tháng (CSV).</p>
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
        ${renderProPromos(pro)}
      </section>
      <section class="admin-config-section" id="admin-sec-tours">
        <div class="admin-section-head"><h4>🏆 Giải đấu mở có lệ phí</h4></div>
        <div class="form-row">
          ${adminInput("pro.tour_free_entries", pro.tour_free_entries ?? 24, { label: "Số đăng ký miễn phí mỗi giải (0 = không giới hạn)", type: "number", extra: 'min="0" max="512" step="1" inputmode="numeric"' })}
          ${adminInput("pro.tour_price", pro.tour_price ?? 199000, { label: "Giá mở khóa giải lớn (đ, 0 = miễn phí)", type: "number", extra: 'min="0" step="1000" inputmode="numeric"' })}
        </div>
        <p class="muted small" style="margin:12px 0 0;">Ban tổ chức nhận miễn phí tới số đăng ký trên; muốn nhận thêm thì chuyển giá mở khóa vào tài khoản Tip (nội dung <strong>GIAI &lt;mã giải&gt;</strong>) và bạn bấm "Đã nhận tiền" ở mục Hôm nay. Lệ phí của VĐV luôn vào thẳng tài khoản ban tổ chức.</p>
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
          label: "Mẫu link affiliate (tùy chọn), chứa {url} hoặc {url_b64}",
          type: "url",
          placeholder: "https://go.isclix.com/deep_link/v6/<mã của bạn>/<chiến dịch>?url_enc={url_b64}",
          maxlength: 400,
          extra: 'inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false"',
        })}
        <p class="admin-link-hint is-${advisorCfg.link_template ? "good" : "muted"}">${
          advisorCfg.link_template
            ? "✅ Mọi link mua trong Tư vấn đi qua mẫu này."
            : "⚪ Chưa có mẫu — link mua là trang tìm kiếm Shopee thường (chưa có hoa hồng). Lấy mẫu deep link trên ACCESSTRADE (Shopee) rồi dán vào đây."
        }</p>
      </section>

      <section class="admin-config-section" id="admin-sec-sports">
        <div class="admin-section-head"><h4>🏓 Pickleball</h4></div>
        <p class="muted small" style="margin:0 0 10px;">Môn thứ hai của app, mặc định <strong>tắt</strong>. Một công tắc cho mọi nhóm.</p>
        <div class="admin-feature-row">
          ${adminSwitch("features.multi_sport", Boolean((cfg.features || {}).multi_sport), "Cho nhóm chơi Pickleball")}
          <p class="muted small"><strong>Bật:</strong> nhóm chọn môn khi tạo nhóm và ở Nhóm → Cài đặt → Nhóm dùng những gì. Nhóm chơi cả hai môn thì có nút chuyển Cầu lông · Pickleball ở Trên sân, Xếp hạng và Tư vấn → Luật; có bảng điểm, kho bóng, tiền bóng của pickleball.</p>
          <p class="muted small"><strong>Tắt:</strong> ẩn mọi nút chuyển giữa Cầu lông và Pickleball (lúc tạo nhóm, Trên sân, Xếp hạng, Tư vấn → Luật, Nhóm dùng những gì), không còn kho bóng, tiền bóng; mọi nhóm dùng bảng điểm cầu lông. Trận và bóng pickleball đã lưu vẫn giữ, bật lại là hiện lại.</p>
          <p class="muted small">Máy đang mở app đổi theo khi người chơi quay lại app.</p>
        </div>
      </section>

      <section class="admin-config-section" id="admin-sec-features">
        <div class="admin-section-head">
          <h4>🧪 Tính năng đã làm, đang tắt chờ bạn kiểm tra</h4>
        </div>
        <p class="muted small" style="margin:0 0 10px;">Mỗi công tắc mặc định <strong>tắt</strong>. Đọc lời nhắc bên dưới, thử trên máy thật rồi mới bật.</p>
        ${[
          ["bank_deeplink", "Nút “Mở app ngân hàng” (VietQR deeplink)", "Link mở app của VietQR (dl.vietqr.io), chưa có tài liệu chính thức của NAPAS. Theo danh sách của VietQR chỉ 5 app tự điền STK + số tiền + nội dung (MB, VietinBank, BIDV, ACB, OCB); app khác chỉ mở lên, nên trang chép sẵn thông tin để người trả dán. Người trả chọn app bằng logo, máy nhớ lựa chọn."],
          ["prize_draw", "Rút thăm quà có giá trị", "Quà có giá trị (ống cầu, voucher đối tác) có thể bị coi là khuyến mại có thưởng — cần hỏi luật về thể lệ / đăng ký trước khi bật. Quay may mắn trong buổi (ai mua nước) không cần công tắc này."],
          ["shuttle_redeem_orders", "Đổi điểm lấy ống cầu thật", "Bật là app gửi đơn đổi quà thật — cần có shop đồng ý giao, giá ống cầu và cách đối soát. Điểm tích vẫn chạy khi tắt."],
          ["open_discovery", "Tìm kèo cho người lạ + Thi đua giữa các nhóm", "Người lạ thấy lịch đánh của nhóm và xin vào; mục Thi đua hiện bảng xếp hạng các nhóm (chỉ nhóm có chủ nhóm bấm tham gia, chỉ tên nhóm và số tổng). Cần quy định chặn spam / báo xấu trước khi bật."],
          ["autopay", "Tự đánh dấu đã trả khi tiền về (SePay)", "Nhóm mới kết nối được SePay để tiền về là app tự đánh dấu. Mỗi host tự mở tài khoản SePay, tự liên kết ngân hàng và tự chấp nhận điều khoản của SePay; gói miễn phí của SePay giới hạn số giao dịch mỗi tháng (xem tài liệu bàn giao, Đợt 8.10). Tắt: nhóm đã kết nối vẫn chạy, nhóm khác trả tiền như cũ (bấm Đã trả)."],
          ["tiktok_shop", "Nút “Xem trên TikTok Shop” (Tư vấn, Đồ tập, thẻ Ưu đãi TikTok)", "Chỉ bật khi ACCESSTRADE đã duyệt chiến dịch TikTok Shop CPS cho tài khoản của bạn và đã khai báo chỗ đặt link mới (form “Xác thực cách triển khai” hoặc email support@accesstrade.vn). Bật thì: sản phẩm nào có link TikTok còn hạn (Nội dung → Link TikTok Shop) hiện thêm nút TikTok Shop cạnh nút Shopee, và thẻ Ưu đãi có link TikTok mới hiện. Tắt: chỉ có nút Shopee như cũ, link đã dán vẫn được giữ."],
          ["group_buy", "Mua chung cầu theo thùng (Kho cầu)", "Chỉ bật khi đã có hợp đồng với nhà phân phối (tên công ty, MST, chính sách đổi trả) và đã hỏi luật sư: gom đơn của nhiều nhóm có thể làm SmashPay thành bên trung gian thương mại điện tử. Bật thì: khi có đợt đang mở (Hôm nay → Mua chung cầu), tấm “Kho cầu sắp hết” có mục Mua chung với nhãn “Đối tác”. Nhóm trả thẳng cho nhà phân phối, SmashPay không thu / giữ tiền. Tắt: không nhóm nào thấy, đơn cũ vẫn giữ."],
          ["open_tour_fees", "Giải mở thu lệ phí qua app", "Người lạ đóng lệ phí cho ban tổ chức qua trang của SmashPay có thể làm SmashPay thành sàn trung gian thương mại điện tử (Luật 122/2025, cần pháp nhân và đăng ký với Bộ Công Thương). Chỉ bật khi luật sư trả lời bằng văn bản là không phải. Tắt: giải mới không đặt được lệ phí, nội dung cũ không tăng lệ phí được; giải đang thu lệ phí vẫn chạy (người đã đóng không bị ảnh hưởng); giải không lệ phí vẫn tạo bình thường."],
          ["advisor_feed", "Tư vấn tự cập nhật", "Mỗi ngày máy chủ đọc danh sách sản phẩm ở trang shop / hãng và hỏi Gemini, rồi đưa mẫu mới vào Tư vấn. Chưa chạy thật lần nào. Tắt: không đọc trang nào, không gọi Gemini, nút Chạy ngay / Kiểm lại bị chặn; sản phẩm đã duyệt vẫn hiện."],
          ["advisor_images", "Ảnh sản phẩm của hãng", "Chép ảnh sản phẩm từ trang của hãng về máy chủ để hiện trong Tư vấn. Ảnh thuộc bản quyền của hãng. Tắt: không chép thêm ảnh, Tư vấn hiện hình vẽ của app, ảnh đã chép không phát ra ngoài."],
          ["market_report", "Báo cáo thị trường", "Báo cáo ẩn danh (giá ống cầu, loại cầu, số người mỗi buổi theo khu vực) từ các nhóm bật “Góp số liệu ẩn danh”, để bán cho hãng. Chỉ bật khi luật sư đã đọc báo cáo và câu xin đồng ý. Tắt: trang báo cáo, Excel, bản in đều không mở."],
          ["passport", "Hộ chiếu trình độ", "Người chơi mang trình độ (từ trận đã lưu và phiếu chấm) sang nhóm khác khi ghi tên. Tắt: không hiện trong hồ sơ, không gửi kèm khi ghi tên, Chia cặp không dùng; người chơi tự bật “Gửi kèm” từng người khi công tắc bật."],
          ["challenge", "Thử thách tháng", "Khuyến mại có thưởng với nhà tài trợ: đi đủ buổi có điểm danh QR thì nhận mã quà. Cần hợp đồng, số thông báo khuyến mại, thể lệ. Tắt: người chơi không thấy, không mở được thử thách; bạn vẫn soạn nháp được. Đang mở mà xoá giấy tờ thì thử thách tự ẩn."],
          ["referral_gift", "Quà PRO khi mời nhóm khác", "Nhóm được mời chơi đủ buổi thật thì cả hai nhóm được ngày PRO miễn phí. Một người với vài trình duyệt vẫn có thể giả 4 máy. Tắt: không tặng, không hiện lời hứa quà; thưởng khi nhóm được mời trả tiền PRO vẫn chạy."],
          ["shuttle_points", "Tích cầu", "Thẻ Tích cầu (đếm quả theo buổi có điểm danh QR). Một người với 4 trình duyệt vẫn qua được luật điểm danh. Tắt: thẻ ẩn; quả không mất, bật lại là đếm lại từ các buổi. Đổi ống có công tắc riêng."],
          ["khai_xuan_pro", "Tháng PRO mùa Khai xuân", "Nhóm có buổi Khai xuân thì được 1 tháng PRO. Hiện chỉ cần 2 người và một khoản chi. Tắt: không tặng thêm; nhóm đã được tặng giữ nguyên."],
          ["court_partners", "Sân đối tác (giờ trống)", "Sân đăng giờ trống, nhóm có người chờ xin giữ sân, người chơi trả tiền thẳng cho sân. Người chơi đặt dịch vụ của người bán qua SmashPay nên nhiều khả năng SmashPay là sàn trung gian thương mại điện tử (Luật 122/2025): cần công ty và đăng ký với Bộ Công Thương trước khi bật. Tắt: nhóm không thấy sân, sân không mở được trang, việc giữ sân đang chờ vẫn xem được ở trang quản trị."],
          ["shop_partners", "Shop đối tác (KiotViet)", "Shop gần sân nối kho KiotViet, người chơi giữ hàng rồi tới lấy. Như sân: nhiều khả năng là sàn trung gian TMĐT (Luật 122/2025), và phải xem điều khoản API của KiotViet trước khi bật. Tắt: không ai thấy shop, không đọc kho KiotViet."],
          ["partner_pages", "Trang nhà phân phối / nhà tài trợ", "Nhà phân phối (Mua chung cầu) và nhà tài trợ (Thử thách tháng) đăng nhập xem đơn / mã quà của mình. Tắt: chỉ chủ web xem ở trang quản trị như cũ."],
          ["company_plan", "Gói doanh nghiệp", "Công ty trả gói cho CLB của nhân viên, phòng nhân sự xem báo cáo buổi chơi của người đã đồng ý. Cần hộ kinh doanh hoặc công ty để xuất hoá đơn trước khi bán. Tắt: không ai thấy gói này."],
          ["support_chat", "Hỏi Bông (trò chuyện hỗ trợ)", "Người chơi hỏi cách dùng, báo lỗi, góp ý, khiếu nại. Bông trả lời bằng câu soạn sẵn; câu chưa có thì chuyển cho bạn ở <strong>Hôm nay → Hỗ trợ</strong>, app hẹn người chơi là thường trả lời trong 2 ngày. Bật khi bạn sẵn sàng trả lời. Tắt: không ai gửi thêm được, người đã gửi vẫn đọc được câu trả lời."],
          ["bong_pet", "Bông dạo chơi", "Linh vật Bông đi lại và nghịch ở trang Buổi chơi trên điện thoại: giấu nút +, câu cá, thổi bóng bay lên… Người chơi chạm vào màn hình là mọi thứ về chỗ ngay; Bông không vào màn trả tiền, thu tiền. Mỗi người tự tắt được trong Cài đặt của bạn. Tắt ở đây: không ai thấy Bông."],
          ["voice_server", "Nhập điểm bằng giọng nói trên app iPhone", "Chỉ dành cho app đã cài ra màn hình chính iPhone, nơi trình duyệt không tự nghe được: đoạn ghi âm đi qua máy chủ rồi tới một địa chỉ của Google mà SmashPay chưa có thoả thuận, và dữ liệu ra nước ngoài (Luật 91/2025). Tắt: máy đó hiện lời nhắc mở bằng Safari; Chrome và Safari vẫn đọc điểm bình thường."],
          ["host_login", "Bắt host đăng nhập (Zalo / Facebook / Google)", "Chỉ bật sau khi đã đăng ký app với Zalo / Meta / Google và điền khóa ở biến môi trường máy chủ (xem tài liệu bàn giao, Đợt 7). Bật thì: tạo nhóm mới cần đăng nhập; nhóm nào host đã đăng nhập 1 lần thì việc của host (sửa buổi, đánh dấu đã thu, cài đặt) cần đăng nhập — máy chủ nhóm chưa đăng nhập tạm thành máy thành viên. Nhóm cũ chưa ai đăng nhập vẫn chạy như cũ. Người chơi không bao giờ phải đăng nhập để trả tiền."],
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
          <li>Dán vào ô trên → <strong>💾 Lưu</strong> → quay lại Google bấm <strong>Xác minh</strong>.</li>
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
      ${productsSectionHtml()}
      ${tiktokSectionHtml()}
      ${sessionSectionHtml()}
      ${dangerSectionHtml()}
    `;
    renderConfigView();
    if (productsState.data) renderAdvisorProducts();
    if (imagesState.data) renderAdvisorImages();
    if (tiktokState.data) renderTikTokLinks();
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
    if (e.target.closest && e.target.closest("#admin-sec-products")) {
      if (e.type === "change") onProductsChange(e);
      return;
    }
    if (e.target.closest && e.target.closest("#admin-sec-tiktok")) return; // saved by its own buttons
    if (e.target.id === "input-admin-reset-confirm") {
      const btn = document.getElementById("btn-admin-config-reset");
      if (btn) btn.disabled = !resetConfirmed();
      return;
    }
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
    if (e.target.closest("#admin-sec-products")) {
      onProductsClick(e);
      return;
    }
    if (e.target.closest("#admin-sec-tiktok")) {
      onTikTokClick(e);
      return;
    }
    const cfg = adminState.config;
    if (!cfg) return;
    const jump = e.target.closest("[data-admin-jump]");
    if (jump) return adminJump(jump.dataset.adminJump);
    if (e.target.closest("[data-admin-lock-now]")) return adminLogout();
    if (e.target.closest("[data-admin-revoke-all]")) return revokeAllAdmin();
    if (e.target.closest("#btn-admin-config-reset")) return resetAdminConfig();
    if (e.target.closest("#btn-admin-group-find")) return findAdminGroup();
    const groupDel = e.target.closest("[data-admin-group-delete]");
    if (groupDel) return deleteAdminGroup(groupDel.dataset.adminGroupDelete);
    if (e.target.closest("[data-ad-pending-cancel]")) return revertSection(sectionDef("sponsor"));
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
      if (!confirm(`Xóa sản phẩm "${item.title || item.id}"? (Chỉ mất hẳn sau khi bấm Lưu)`)) return;
      cfg.affiliates.splice(idx, 1);
      setAdminDirty(true);
      renderAdminConfigForm();
    }
  }

  function adminConfigPayload(cfg = adminState.config) {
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

  // Đợt 6.3: save only the open section. A section that shares its config key with another
  // (PRO / Giải đấu) sends the stored values for the other one, so its edits stay unsaved.
  async function saveAdminSection(e) {
    e?.preventDefault();
    const def = sectionDef(adminState.section);
    if (!def || def.extra || !adminState.config || !adminState.saved || adminState.saving) return;
    if (!sectionChanges(def)) return;
    const cur = adminConfigPayload(adminState.config);
    const base = adminConfigPayload(adminState.saved);
    let value = cur[def.key];
    if (def.fields) value = { ...(base[def.key] || {}), ...pickFields(cur[def.key] || {}, def.fields) };
    else if (def.omit) value = { ...(cur[def.key] || {}), ...pickFields(base[def.key] || {}, def.omit) };

    if (def.key === "affiliates") {
      const badLink = value.find((a) => a.url && affiliateLinkHint(a.url).level === "bad");
      if (badLink) {
        showAdminError(`Sản phẩm "${badLink.title || badLink.id}": link phải bắt đầu bằng https://`);
        return;
      }
    }
    if (def.key === "tip") {
      const prev = adminState.loadedTip || {};
      const nextBank = String(value.bank_id || "").trim().toUpperCase();
      const nextAcc = String(value.account_no || "").trim();
      if ((prev.bank_id || prev.account_no) && (nextBank !== prev.bank_id || nextAcc !== prev.account_no)) {
        const ok = confirm(
          `Bạn sắp ĐỔI tài khoản nhận tiền (mời cà phê, PRO, quảng cáo, mở khóa giải):\n${prev.bank_id} · ${prev.account_no}\n→ ${nextBank || "(trống)"} · ${nextAcc || "(trống)"}\n\nTiếp tục lưu?`
        );
        if (!ok) return;
      }
    }

    const pending = def.id === "sponsor" ? adminState.pendingAdOrder : null;
    adminState.saving = true;
    updateSectionBar();
    showAdminError("");
    try {
      const body = await adminFetch("/api/admin/monetization", { method: "PUT", body: JSON.stringify({ [def.key]: value }) });
      const fresh = body.config || {};
      adminState.saved = cloneJson(fresh);
      if (def.fields) Object.assign(adminState.config[def.key], cloneJson(pickFields(fresh[def.key] || {}, def.fields)));
      else if (def.omit) adminState.config[def.key] = { ...cloneJson(omitFields(fresh[def.key], def.omit)), ...pickFields(adminState.config[def.key], def.omit) };
      else adminState.config[def.key] = cloneJson(fresh[def.key]);
      adminState.source = body.source || adminState.source;
      adminState.updatedAt = body.updated_at || adminState.updatedAt;
      if (body.today) adminState.today = body.today;
      if (def.key === "tip") adminState.loadedTip = { bank_id: fresh.tip?.bank_id || "", account_no: fresh.tip?.account_no || "" };
      if (body.public) {
        state.monetization = body.public;
        renderMonetizationUi();
      } else {
        loadMonetizationConfig();
      }
      if (pending) {
        adminState.pendingAdOrder = null;
        const until = fresh.sponsor?.active_until || addDaysIso(adminState.today, pending.days - 1);
        await adminFetch(`/api/admin/ad-requests/${pending.id}`, { method: "PATCH", body: JSON.stringify({ status: "done", sponsor_until: until }) });
        showToast(`Đã bật banner "${pending.shop}" · đơn #${pending.id} chuyển Đang chạy ✓`);
        loadAdminInbox();
      } else {
        showToast(`Đã lưu "${sectionName(def)}" ✓`);
      }
      renderAdminConfigForm();
      adminFetch("/api/admin/stats")
        .then((data) => {
          adminState.stats = data;
          renderAdminStats(data);
        })
        .catch(() => {});
    } catch (err) {
      showAdminError(err.message);
    } finally {
      adminState.saving = false;
      updateSectionBar();
    }
  }

  // "Về mặc định" sits in Vùng cẩn thận and needs the words typed first (no confirm box).
  async function resetAdminConfig() {
    if (!adminState.config || !resetConfirmed()) return;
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

  async function revokeAllAdmin() {
    if (!confirm("Đăng xuất mọi máy đang mở trang quản trị, kể cả máy này?")) return;
    if (anyAdminChanges() && !confirm("Còn thay đổi chưa lưu. Vẫn đăng xuất?")) return;
    try {
      const res = await adminFetch("/api/admin/sessions/revoke-all", { method: "POST" });
      clearAdminData();
      showAdminLock(`Đã đăng xuất ${Number(res.ended) || 0} phiên trên mọi máy. Dán khóa quản trị để mở lại.`);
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
    document.getElementById("admin-shell")?.classList.add("hidden");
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
    drawAdminBand();
    syncAdminLayers(); // Back may have been pressed on the lock screen
  }

  function clearAdminData() {
    Object.assign(adminState, {
      groups: null, overview: null, selectedGroup: null, groupQuery: "", groupFilter: "all", groupSort: "active",
      groupSeq: adminState.groupSeq + 1, detailSeq: adminState.detailSeq + 1, inboxSeq: adminState.inboxSeq + 1,
      stats: null,
      config: null,
      saved: null,
      loadedTip: null,
      tab: "todo",
      section: null,
      page: null,
      from: null,
      adRequests: null,
      pro: null,
      redemptions: null,
      keo: null,
    payReports: null,
      pendingAdOrder: null,
    });
    ["admin-todo-panel", "admin-groups-panel", "admin-orders-panel", "admin-stats-content", "admin-config-menu", "admin-config-fields"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = "";
    });
    document.getElementById("admin-todo-badge")?.classList.add("hidden");
    document.getElementById("admin-group-search").value = "";
    document.getElementById("admin-shell")?.classList.remove("ag-detail-open");
    adminScroll.length = 0;
    showAdminPanels();
    showAdminError("");
    document.getElementById("admin-shell")?.classList.add("hidden");
  }

  // "Khóa": end the session on the server, then forget everything on screen.
  async function adminLogout() {
    if (anyAdminChanges() && !confirm("Cấu hình còn thay đổi chưa lưu. Vẫn khóa?")) return;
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

  // Phone: once the big title has scrolled under the top band, a small copy shows in the band.
  function drawAdminBand() {
    const title = document.getElementById("admin-title");
    if (!title) return;
    const box = title.getBoundingClientRect(); // no height = hidden (a group is open): not scrolled away
    const past = box.height > 0 && box.bottom < document.getElementById("modal-admin-stats").getBoundingClientRect().top + 30;
    if (past) document.getElementById("admin-title-mini").textContent = title.textContent;
    document.getElementById("admin-shell").classList.toggle("ag-scrolled", past);
  }

  function bindAdminTitleBand() {
    const page = document.getElementById("modal-admin-stats");
    if (!page || page.dataset.titleBand) return;
    page.dataset.titleBand = "1";
    matchMedia(ADMIN_PHONE).addEventListener?.("change", () => adminState.section === "tiktok" && renderTikTokLinks());
    let raf = 0;
    page.addEventListener("scroll", () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        drawAdminBand();
      });
    }, { passive: true });
  }

  function bindAdminDirectoryEvents() {
    const shell = document.getElementById("admin-shell");
    bindAdminTitleBand();
    let searchTimer;
    shell.addEventListener("click", (e) => {
      if (e.target.closest("[data-admin-lock-now]")) return adminLogout();
      const page = e.target.closest("[data-admin-page]");
      if (page) return openAdminPage(page.dataset.adminPage);
      if (e.target.closest("[data-admin-page-back]")) return adminState.section ? adminStepBack() : closeAdminPage();
      if (onSupportAdminClick(e) !== false) return;
      if (onCourtsAdminClick(e) !== false) return;
      if (onShopsAdminClick(e) !== false) return;
      if (onPartnersAdminClick(e) !== false) return;
      if (onCompanyAdminClick(e) !== false) return;
      if (onCourtPhotosAdminClick(e) !== false) return;
      if (onWave2AdminClick(e) !== false) return;
      const ptMine = e.target.closest("[data-pt-mine]");
      if (ptMine) {
        const mine = ptMine.dataset.ptMine === "1";
        if (mine === !!adminState.potentialMine) return;
        adminState.potentialMine = mine;
        adminState.potential = null;
        renderAdminPage();
        return loadPotential();
      }
      if (e.target.closest("[data-pt-copy]")) return copyPotentialLink();
      const invited = e.target.closest("[data-group-invited]");
      if (invited) return toggleGroupInvited(invited);
      const tubeBtn = e.target.closest("[data-tube-act]");
      if (tubeBtn) return tubeAct(tubeBtn);
      const tubeRow = e.target.closest("[data-tube-open]");
      if (tubeRow && adminState.page === "tubes") {
        const id = Number(tubeRow.dataset.tubeOpen);
        adminState.tubeOpen = adminState.tubeOpen === id ? 0 : id;
        return renderTodoPanel();
      }
      const leagueBtn = e.target.closest("[data-league-approve]");
      if (leagueBtn) return approveLeague(leagueBtn);
      if (e.target.closest("[data-admin-revoke-all]") && !e.target.closest("#form-admin-config")) return revokeAllAdmin();
      const filter = e.target.closest("[data-group-filter]");
      if (filter) { adminState.groupFilter = filter.dataset.groupFilter; return loadAdminGroups(); }
      if (e.target.closest("[data-group-more]")) { e.target.closest("button").disabled = true; return loadAdminGroups(true); }
      const open = e.target.closest("[data-group-open]");
      if (open) return openAdminGroup(open.dataset.groupOpen);
      if (e.target.closest("[data-group-back]")) return closeAdminGroup();
      const lead = e.target.closest("[data-group-leader]");
      if (lead) return giveGroupLeader(lead);
      const del = e.target.closest("[data-group-delete]");
      if (del) return deleteAdminGroup(Number(del.dataset.groupDelete));
      if (e.target.closest("#admin-group-detail [data-pro-activate]")) return onProPanelClick(e);
      if (e.target.closest("[data-group-sort-active]")) { adminState.groupSort = "active"; return loadAdminGroups(); }
    });
    shell.addEventListener("submit", (e) => {
      const ch = e.target.closest("[data-ch-form]");
      const gb = e.target.closest("[data-gb-form]");
      const ct = e.target.closest("[data-ct-form]");
      if (ct) {
        e.preventDefault();
        return saveCourtForm(ct);
      }
      const sh = e.target.closest("[data-sh-form]");
      if (sh) {
        e.preventDefault();
        return saveShopForm(sh);
      }
      const pg = e.target.closest("[data-pg-form]");
      if (pg) {
        e.preventDefault();
        return savePageForm(pg);
      }
      if (!ch && !gb) return;
      e.preventDefault();
      if (ch) saveChallengeForm(ch);
      else saveRoundForm(gb);
    });
    shell.addEventListener("change", (e) => {
      if (e.target.matches("#admin-group-sort")) { adminState.groupSort = e.target.value; loadAdminGroups(); }
    });
    document.getElementById("admin-group-search").addEventListener("input", (e) => {
      const value = e.target.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        adminState.groupQuery = value.trim();
        adminState.groupFilter = "all";
        if (adminState.tab !== "groups") setAdminTab("groups");
        else loadAdminGroups();
      }, 280);
    });
    document.addEventListener("keydown", (e) => {
      if (adminState.unlocked && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (setAdminTab("groups")) document.getElementById("admin-group-search").focus();
      }
      if (adminState.unlocked && e.key === "Escape" && adminGroupOpen()) closeAdminGroup();
    });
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
    configForm?.addEventListener("keydown", (e) => {
      // Enter in the group-name box searches; it must not submit (save) the settings form.
      if (e.key === "Enter" && e.target.id === "input-admin-group-name") {
        e.preventDefault();
        findAdminGroup();
      }
    });
    configForm?.addEventListener("submit", saveAdminSection);
    document.getElementById("admin-config-menu")?.addEventListener("click", (e) => {
      const row = e.target.closest("[data-admin-open]");
      if (row) openAdminSection(row.dataset.adminOpen);
    });
    document.getElementById("btn-admin-section-back")?.addEventListener("click", closeAdminSection);
    document.getElementById("btn-admin-section-cancel")?.addEventListener("click", () => {
      const def = sectionDef(adminState.section);
      if (def && sectionChanges(def)) revertSection(def);
    });
    ["admin-todo-panel", "admin-orders-panel"].forEach((id) => {
      const panel = document.getElementById(id);
      panel?.addEventListener("click", onInboxClick);

    });
    window.addEventListener("beforeunload", (e) => {
      if (adminState.unlocked && anyAdminChanges()) {
        e.preventDefault();
        e.returnValue = "";
      }
    });
  }

  buildAdminShell();
  bindAdminEvents();
  bindAdminDirectoryEvents();
  window.SmashAdmin = { open: openAdmin, depth: adminDepth, stepBack: adminStepBack };
})();
