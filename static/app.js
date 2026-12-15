const BANKS = [
  { code: "", label: "-- Chưa chọn ngân hàng --", keywords: "" },
  { code: "MOMO", label: "Ví MoMo (971025)", keywords: "momo vi momo psp 971025 ví momo" },
  { code: "VCB", label: "Vietcombank (VCB)", keywords: "vcb vietcombank ngoai thuong" },
  { code: "TCB", label: "Techcombank (TCB)", keywords: "tcb techcombank ky thuong" },
  { code: "MB", label: "MB Bank (MB)", keywords: "mb mbbank quan doi" },
  { code: "ACB", label: "ACB", keywords: "acb a chau" },
  { code: "BIDV", label: "BIDV", keywords: "bidv dau tu phat trien" },
  { code: "ICB", label: "VietinBank (ICB)", keywords: "icb vietinbank cong thuong" },
  { code: "VPB", label: "VPBank (VPB)", keywords: "vpb vpbank thinh vuong" },
  { code: "TPB", label: "TPBank (TPB)", keywords: "tpb tpbank tien phong" },
  { code: "STB", label: "Sacombank (STB)", keywords: "stb sacombank sai gon thuong tin" },
  { code: "VIB", label: "VIB", keywords: "vib quoc te" },
  { code: "HDB", label: "HDBank (HDB)", keywords: "hdb hdbank phat trien tphcm" },
  { code: "OCB", label: "OCB", keywords: "ocb phuong dong" },
  { code: "SHB", label: "SHB", keywords: "shb sai gon ha noi" },
  { code: "MSB", label: "MSB", keywords: "msb hang hai" },
  { code: "VBA", label: "Agribank (VBA)", keywords: "vba agribank nong nghiep" },
  { code: "CAKE", label: "CAKE by VPBank", keywords: "cake by vpbank ngan hang so" },
  { code: "TIMO", label: "Timo by BVBank", keywords: "timo by bvbank ban viet" },
  { code: "ZALOPAY", label: "Ví ZaloPay (971101)", keywords: "zalopay zalo pay vi dien tu 971101" },
  { code: "VTLMONEY", label: "Viettel Money (971005)", keywords: "viettel money vtl viettelpay 971005" },
  { code: "LPB", label: "LPBank (Lộc Phát)", keywords: "lpb lienvietpostbank loc phat" },
  { code: "SEAB", label: "SeABank", keywords: "seab seabank dong nam a" },
  { code: "NAB", label: "Nam A Bank", keywords: "nab nam a bank" },
  { code: "EXB", label: "Eximbank", keywords: "exb eximbank xuat nhap khau" },
];

const ICONS = {
  shuttle: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><path d="M9 18c0 2 1.34 3.5 3 3.5s3-1.5 3-3.5v-1H9v1z" fill="currentColor" fill-opacity="0.22"/><line x1="9" y1="17" x2="15" y2="17" stroke-width="2"/><path d="M9 17L4 4.5"/><path d="M10.2 17L7.8 4.2"/><path d="M12 17V3.8"/><path d="M13.8 17l2.4-12.8"/><path d="M15 17l5-12.5"/><path d="M7.2 13.5c1.4.8 3.2 1.2 4.8 1.2s3.4-.4 4.8-1.2" stroke-width="1.6"/><path d="M5.5 9c1.9 1.1 4.2 1.7 6.5 1.7s4.6-.6 6.5-1.7" stroke-width="1.6"/><path d="M4 4.5c2.4.9 5.1 1.4 8 1.4s5.6-.5 8-1.4" stroke-width="1.8"/><path d="M4 4.5c1.2 4.5 3.2 9 5 12.5"/><path d="M20 4.5c-1.2 4.5-3.2 9-5 12.5"/></svg>`,
  court: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="12" x2="12" y1="5" y2="19"/><line x1="2" x2="22" y1="12" y2="12"/><circle cx="12" cy="12" r="2.5"/></svg>`,
  parking: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><rect width="18" height="18" x="3" y="3" rx="4"/><path d="M9 17V7h4a3 3 0 0 1 0 6H9"/></svg>`,
  snack: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><circle cx="9" cy="7" r="2"/><path d="M7.2 7.9 3 11v9c0 .6.4 1 1 1h16c.6 0 1-.4 1-1v-9c0-2-3-6-7-8l-3.6 2.6"/><path d="M16 13H3"/><path d="M16 17H3"/></svg>`,
  drink: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><path d="M17 8h1a4 4 0 1 1 0 8h-1"/><path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/><line x1="6" x2="6" y1="2" y2="4"/><line x1="10" x2="10" y1="2" y2="4"/><line x1="14" x2="14" y1="2" y2="4"/></svg>`,
  other: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1-2-1Z"/><path d="M14 8H8"/><path d="M16 12H8"/><path d="M13 16H8"/></svg>`,
  linked: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon svg-linked"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>`,
  couple: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon svg-linked"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>`,
  bank: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>`,
  qr: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><rect width="5" height="5" x="3" y="3" rx="1"/><rect width="5" height="5" x="16" y="3" rx="1"/><rect width="5" height="5" x="3" y="16" rx="1"/><path d="M21 16h-3a2 2 0 0 0-2 2v3"/><path d="M21 21v.01"/><path d="M12 7v3a2 2 0 0 1-2 2H7"/><path d="M3 12h.01"/><path d="M12 3h.01"/><path d="M12 16v.01"/><path d="M16 12h1"/><path d="M21 12v.01"/><path d="M12 21v-1"/></svg>`,
  copy: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>`,
  check: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><polyline points="20 6 9 17 4 12"/></svg>`,
  arrowRight: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><line x1="5" x2="19" y1="12" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>`,
  edit: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>`,
  trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>`,
  plus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" class="svg-icon"><line x1="12" x2="12" y1="5" y2="19"/><line x1="5" x2="19" y1="12" y2="12"/></svg>`,
};

const AVATAR_PALETTES = [
  { bg: "linear-gradient(135deg, #10b981 0%, #059669 100%)", color: "#ffffff", shadow: "rgba(16, 185, 129, 0.3)" },
  { bg: "linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%)", color: "#ffffff", shadow: "rgba(59, 130, 246, 0.3)" },
  { bg: "linear-gradient(135deg, #8b5cf6 0%, #6d28d9 100%)", color: "#ffffff", shadow: "rgba(139, 92, 246, 0.3)" },
  { bg: "linear-gradient(135deg, #f59e0b 0%, #d97706 100%)", color: "#ffffff", shadow: "rgba(245, 158, 11, 0.3)" },
  { bg: "linear-gradient(135deg, #ec4899 0%, #be185d 100%)", color: "#ffffff", shadow: "rgba(236, 72, 153, 0.3)" },
  { bg: "linear-gradient(135deg, #06b6d4 0%, #0e7490 100%)", color: "#ffffff", shadow: "rgba(6, 182, 212, 0.3)" },
  { bg: "linear-gradient(135deg, #6366f1 0%, #4338ca 100%)", color: "#ffffff", shadow: "rgba(99, 102, 241, 0.3)" },
  { bg: "linear-gradient(135deg, #14b8a6 0%, #0f766e 100%)", color: "#ffffff", shadow: "rgba(20, 184, 166, 0.3)" },
  { bg: "linear-gradient(135deg, #f97316 0%, #c2410c 100%)", color: "#ffffff", shadow: "rgba(249, 115, 22, 0.3)" },
  { bg: "linear-gradient(135deg, #a855f7 0%, #7e22ce 100%)", color: "#ffffff", shadow: "rgba(168, 85, 247, 0.3)" },
  { bg: "linear-gradient(135deg, #0ea5e9 0%, #0369a1 100%)", color: "#ffffff", shadow: "rgba(14, 165, 233, 0.3)" },
  { bg: "linear-gradient(135deg, #84cc16 0%, #4d7c0f 100%)", color: "#ffffff", shadow: "rgba(132, 204, 22, 0.3)" },
];

function getAvatarStyle(name, id = null) {
  let idx = 0;
  if (id !== null && id !== undefined && Number.isFinite(Number(id)) && Number(id) > 0) {
    idx = Math.abs(Number(id)) % AVATAR_PALETTES.length;
  } else {
    let hash = 2166136261;
    const str = String(name || "A");
    for (let i = 0; i < str.length; i++) {
      hash ^= str.charCodeAt(i);
      hash = Math.imul(hash, 16777619);
    }
    idx = (hash >>> 0) % AVATAR_PALETTES.length;
  }
  const p = AVATAR_PALETTES[idx];
  return `background: ${p.bg}; color: ${p.color}; box-shadow: 0 2px 6px ${p.shadow}; border: 1.5px solid rgba(255, 255, 255, 0.7);`;
}

const CAT_META = {
  court: { label: "Tiền sân", iconSvg: ICONS.court, colorClass: "cat-court", defaultSplit: "equal_split" },
  shuttle: { label: "Tiền cầu", iconSvg: ICONS.shuttle, colorClass: "cat-shuttle", defaultSplit: "equal_split" },
  parking: { label: "Gửi xe", iconSvg: ICONS.parking, colorClass: "cat-parking", defaultSplit: "parking" },
  snack: { label: "Bánh / Ăn nhẹ", iconSvg: ICONS.snack, colorClass: "cat-snack", defaultSplit: "itemized" },
  drink: { label: "Nước uống", iconSvg: ICONS.drink, colorClass: "cat-drink", defaultSplit: "itemized" },
  other: { label: "Khoản khác", iconSvg: ICONS.other, colorClass: "cat-other", defaultSplit: "equal_split" },
};

function getInitials(name) {
  if (!name) return "??";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

const GROUP_TOKEN_KEY = "smashpay.groupToken";
const JOIN_CLAIM_KEY = "smashpay.joinClaim";
const SAVED_GROUPS_KEY = "smashpay.savedGroups";

function getSavedGroups() {
  try {
    const raw = localStorage.getItem(SAVED_GROUPS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function saveGroupRecord(group, token, role) {
  if (!group || !token) return;
  let list = getSavedGroups();
  const isNewToken = !list.some((g) => g.token === token);
  list = list.filter((g) => g.id !== group.id && g.token !== token);
  list.unshift({
    id: group.id,
    name: group.name || "Nhóm cầu lông",
    token: token,
    role: role || (group.role || "member"),
    lastUsed: Date.now(),
  });
  if (list.length > 30) list = list.slice(0, 30);
  localStorage.setItem(SAVED_GROUPS_KEY, JSON.stringify(list));
  renderGroupSwitcherBadge();
  if (isNewToken && typeof scheduleLoginLink === "function") scheduleLoginLink();
}

function removeSavedGroup(groupId) {
  const list = getSavedGroups();
  const target = list.find((g) => g.id === groupId);
  if (!target) return;

  const currentToken = groupToken();
  const isActive = state.group && (state.group.id === groupId || currentToken === target.token);
  const groupName = target.name || "nhóm này";

  const confirmMsg = isActive
    ? `Bạn đang ở trong nhóm "${groupName}".\n\nBạn có chắc chắn muốn xóa và rời khỏi nhóm này trên thiết bị này không?\n\n(Dữ liệu trên máy chủ vẫn được giữ nguyên, bạn có thể tham gia lại bằng mã mời hoặc mã chủ bất cứ lúc nào).`
    : `Xóa nhóm "${groupName}" khỏi danh sách lưu trên thiết bị này?\n\n(Bạn có thể vào lại bằng mã mời hoặc link chia sẻ bất kỳ lúc nào).`;

  if (!confirm(confirmMsg)) return;

  const updatedList = list.filter((g) => g.id !== groupId);
  localStorage.setItem(SAVED_GROUPS_KEY, JSON.stringify(updatedList));

  if (isActive) {
    if (joinTimer) clearInterval(joinTimer);
    localStorage.removeItem(JOIN_CLAIM_KEY);
    if (updatedList.length > 0) {
      closeModal("modal-switch-group");
      showToast(`Đã xóa nhóm "${groupName}". Đang chuyển sang "${updatedList[0].name}"...`);
      switchToGroup(updatedList[0].id);
    } else {
      closeModal("modal-switch-group");
      dropGroupAccess();
      showToast(`Đã rời và xóa nhóm "${groupName}" trên thiết bị này.`);
    }
  } else {
    renderGroupSwitcherBadge();
    renderSavedGroupsModalList();
    renderGateSavedGroups();
    showToast(`Đã xóa nhóm "${groupName}" khỏi danh sách máy này.`);
  }
}

async function switchToGroup(groupId) {
  const list = getSavedGroups();
  const target = list.find((g) => g.id === groupId);
  if (!target) return;
  localStorage.setItem(GROUP_TOKEN_KEY, target.token);
  target.lastUsed = Date.now();
  localStorage.setItem(SAVED_GROUPS_KEY, JSON.stringify(list));
  closeModal("modal-switch-group");
  closeGroupGate();
  showToast(`Chuyển sang nhóm: ${target.name}`);
  // The open evening belongs to the old group: drop it so the new group starts on its own home.
  state.current = null;
  setSessionView("home");
  const url = new URL(window.location.href);
  if (url.searchParams.has("session")) {
    url.searchParams.delete("session");
    window.history.replaceState({}, "", url.pathname + url.search + url.hash);
  }
  try {
    await enterGroup();
  } catch (err) {
    showToast(`Không thể tải nhóm: ${err.message}`);
    openGroupGate();
  }
}

function renderGroupSwitcherBadge() {
  const list = getSavedGroups();
  const btn = document.getElementById("btn-open-switch-group");
  const badge = document.getElementById("saved-groups-badge");
  if (!btn || !badge) return;
  badge.textContent = String(list.length);
  btn.classList.toggle("hidden", list.length === 0 || !state.group);
}

function renderSavedGroupsModalList() {
  const container = document.getElementById("saved-groups-list");
  if (!container) return;
  const list = getSavedGroups();
  const currentToken = groupToken();
  if (list.length === 0) {
    container.innerHTML = `<p class="muted small" style="text-align:center; padding:16px 0;">Chưa lưu nhóm nào trên máy này.</p>`;
    return;
  }
  container.innerHTML = list
    .map((g) => {
      const isActive = state.group && (state.group.id === g.id || currentToken === g.token);
      const isOwner = g.role === "owner";
      const initial = (g.name || "N").trim().charAt(0).toUpperCase();
      return `
        <div class="saved-group-item ${isActive ? "is-active" : ""}" onclick="switchToGroup(${g.id})">
          <div class="saved-group-avatar">${escapeHtml(initial)}</div>
          <div class="saved-group-info">
            <div class="saved-group-name-row">
              <span class="saved-group-name">${escapeHtml(g.name)}</span>
              ${isActive ? `<span class="saved-group-badge-active">Đang dùng</span>` : ""}
            </div>
            <div class="saved-group-meta">
              <span>${isOwner ? "👑 Chủ nhóm" : "Thành viên"}</span>
            </div>
          </div>
          <button type="button" class="btn-icon-trash" title="Xóa nhóm khỏi danh sách máy này" onclick="event.stopPropagation(); removeSavedGroup(${g.id});">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>
          </button>
        </div>
      `;
    })
    .join("");
}

function renderGateSavedGroups() {
  const section = document.getElementById("group-gate-saved-section");
  const listContainer = document.getElementById("group-gate-saved-list");
  if (!section || !listContainer) return;
  const list = getSavedGroups();
  if (typeof renderGateLogin === "function") renderGateLogin();
  if (list.length === 0) {
    section.classList.add("hidden");
    return;
  }
  section.classList.remove("hidden");
  listContainer.innerHTML = list
    .map((g) => {
      const isOwner = g.role === "owner";
      return `
        <div class="gate-saved-group-pill" onclick="switchToGroup(${g.id})">
          <div style="min-width:0; flex:1;">
            <span class="gate-saved-group-name">${escapeHtml(g.name)}</span>
            <span class="muted small" style="margin-left:6px;">(${isOwner ? "Chủ nhóm" : "Thành viên"})</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="color:var(--primary); font-weight:600; font-size:12.5px;">Vào ngay →</span>
            <button type="button" class="btn-icon-trash" style="padding:4px;" title="Xóa nhóm khỏi máy này" onclick="event.stopPropagation(); removeSavedGroup(${g.id});">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>
            </button>
          </div>
        </div>
      `;
    })
    .join("");
}

window.switchToGroup = switchToGroup;
window.removeSavedGroup = removeSavedGroup;

const state = {
  group: null,
  joinCode: "",
  saving: false,
  joinRequests: [],
  members: [],
  hiddenMembers: [],
  sessions: [],
  current: null, // full session payload
  qrTarget: null,
  monetization: null,
  tipAmount: 30000,
  adsPackageId: "",
  pro: null, // owner's PRO card data: { is_pro, pro_until, today, pending }
  proPlanId: "",
  proMonth: "",
  expenseDraft: {
    equalIds: new Set(),
    parkingIds: new Set(),
    items: [],
  },
  sessionParticipantIds: new Set(),
  sessionCouplePairs: new Map(), // memberId -> payerId
};

// ---------- Helpers ----------

function vnd(n) {
  const num = Number(n) || 0;
  return num.toLocaleString("vi-VN") + "đ";
}

// Short price for posts and chips: 60000 → "60k", 62500 → "62,5k", 1500000 → "1,5tr".
function vndShort(n) {
  const num = Math.round(Number(n) || 0);
  if (Math.abs(num) >= 1000000) return `${(num / 1e6).toLocaleString("vi-VN", { maximumFractionDigits: 2 })}tr`;
  if (Math.abs(num) >= 1000) return `${(num / 1000).toLocaleString("vi-VN", { maximumFractionDigits: 1 })}k`;
  return vnd(num);
}

function formatSigned(n) {
  const num = Number(n) || 0;
  return (num > 0 ? "+" : "") + vnd(num);
}

function formatPaidTime(str) {
  if (!str) return "";
  let iso = String(str).trim();
  if (!iso.includes("T") && !iso.endsWith("Z")) {
    iso = iso.replace(" ", "T") + "Z";
  }
  const d = new Date(iso);
  if (isNaN(d.getTime())) return str;
  const hours = String(d.getHours()).padStart(2, "0");
  const mins = String(d.getMinutes()).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const year = d.getFullYear();
  return `${hours}:${mins} · ${day}/${month}/${year}`;
}

function readMoneyInput(id, fallback) {
  const raw = document.getElementById(id).value;
  if (String(raw).trim() === "") return fallback;
  const num = Number(raw);
  if (!Number.isFinite(num) || num < 0) return fallback;
  return Math.round(num);
}

function moneyOrFallback(value, fallback) {
  if (value === null || value === undefined || value === "") return fallback;
  const num = Number(value);
  return Number.isFinite(num) ? num : fallback;
}

function netOriginHtml(r) {
  const pass = Number(r.pass_covered)
    ? `<div class="net-origin">Thẻ buổi đã trả ${vnd(r.pass_covered)} sân + cầu</div>`
    : Number(r.pass_received)
    ? `<div class="net-origin">Đã nhận trước ${vnd(r.pass_received)} tiền thẻ buổi</div>`
    : "";
  const deposit = Number(r.prepaid_out)
    ? `<div class="net-origin">Gồm ${vnd(r.prepaid_out)} đã cọc trước</div>`
    : Number(r.prepaid_in)
    ? `<div class="net-origin">Đã nhận ${vnd(r.prepaid_in)} tiền cọc</div>`
    : "";
  return depositlessNetOrigin(r) + deposit + pass;
}

function depositlessNetOrigin(r) {
  const merged = Boolean(r.paid_by_name) || (r.paid_for_names && r.paid_for_names.length);
  if (!merged) return "";
  const rawText = formatSigned(r.raw_net);
  if (r.paid_by_name) {
    return `<div class="net-origin">Gốc ${rawText} · đã gộp sang ${escapeHtml(r.paid_by_name)}</div>`;
  }
  return `<div class="net-origin">Gốc ${rawText} · gồm phần của ${escapeHtml(r.paid_for_names.join(", "))}</div>`;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function removeVietnameseTones(str) {
  return String(str || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .replace(/[^a-zA-Z0-9\s-]/g, "")
    .trim();
}

function toVietnameseUpperNoTones(str) {
  return String(str || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "D")
    .replace(/Đ/g, "D")
    .replace(/[^a-zA-Z0-9\s]/g, "")
    .toUpperCase();
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 2600);
}

function groupToken() {
  return localStorage.getItem(GROUP_TOKEN_KEY) || "";
}

function authHeaders(extra = {}) {
  const headers = { ...extra };
  const token = groupToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

function errorDetail(data, fallback) {
  if (data && typeof data.detail === "string" && data.detail) return data.detail;
  // FastAPI 422: detail is a list of field errors; say which field instead of a bare "Có lỗi xảy ra".
  if (data && Array.isArray(data.detail) && data.detail.length) {
    const first = data.detail[0] || {};
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1] ?? "") : "";
    const type = String(first.type || "");
    if (/too_short/.test(type)) return `${fallback}: chưa chọn đủ${field ? ` (${field})` : ""}.`;
    if (/too_long/.test(type)) return `${fallback}: chọn quá nhiều${field ? ` (${field})` : ""}.`;
    if (/greater_than|less_than|_type|parsing|missing/.test(type)) return `${fallback}: giá trị chưa hợp lệ${field ? ` (${field})` : ""}.`;
  }
  return fallback;
}

function sessionStamp() {
  return state.current && state.current.session ? state.current.session.updated_at : "";
}

function withSessionStamp(payload) {
  const stamp = sessionStamp();
  if (!stamp) return payload;
  return { ...payload, base_updated_at: stamp };
}

async function api(url, options = {}) {
  const method = String(options.method || "GET").toUpperCase();
  const writing = method !== "GET" && method !== "HEAD";
  if (writing) state.saving = true;
  const phone = String(url).startsWith("/api/fund") ? { "X-Device-Key": signupDeviceKey() } : {};
  const headers = authHeaders({ "Content-Type": "application/json", ...phone, ...(options.headers || {}) });
  let res;
  try {
    res = await fetch(url, { ...options, headers });
  } finally {
    if (writing) state.saving = false;
  }
  if (res.status === 401) {
    dropGroupAccess();
    throw new Error("Hãy vào nhóm trước.");
  }
  if (res.status === 409) {
    const errBody = await res.json().catch(() => ({}));
    const message = errorDetail(errBody, "Buổi này vừa được sửa trên máy khác. Hãy tải lại.");
    const conflict = new Error(message);
    conflict.conflict = true;
    // Only a stale session reloads it; a 409 from a tournament, a court call... just reports.
    const sessionRequest = /^\/api\/(sessions|expenses|settlements)\b/.test(String(url));
    if (sessionRequest && state.current && state.current.session) {
      const sessionId = state.current.session.id;
      document.querySelectorAll(".modal-backdrop:not(.hidden)").forEach((el) => closeModal(el.id));
      openSession(sessionId).catch(() => {});
    }
    throw conflict;
  }
  if (res.status === 403 && res.headers.get("X-SmashPay-Login") === "host") {
    const errBody = await res.json().catch(() => ({}));
    // Only for something the person just did; a background load never pops the sheet.
    if (writing && typeof openLogin === "function") openLogin(String(url) === "/api/groups" ? "create" : "host");
    throw new Error(errorDetail(errBody, "Việc này cần đăng nhập."));
  }
  if (!res.ok) {
    let msg = "Có lỗi xảy ra";
    try {
      const err = await res.json();
      msg = errorDetail(err, msg);
    } catch (_) {}
    throw new Error(msg);
  }
  return res.json();
}

function showGroupError(message) {
  const el = document.getElementById("group-gate-error");
  if (!el) return;
  if (!message) {
    el.textContent = "";
    el.classList.add("hidden");
    return;
  }
  el.textContent = message;
  el.classList.remove("hidden");
}

function renderGroupBar() {
  const bar = document.getElementById("group-bar");
  const group = state.group;
  if (!bar) return;
  if (!group) {
    bar.classList.add("hidden");
    document.body.classList.remove("is-owner");
    state.pro = null;
    applyProGroupUi();
    renderTopBar();
    return;
  }
  bar.classList.remove("hidden");
  document.body.classList.toggle("is-owner", group.role === "owner");
  document.getElementById("group-bar-name").textContent = group.name;
  document.getElementById("group-bar-role").textContent = group.role === "owner" ? "Chủ nhóm" : "Thành viên";
  const inviteCode = document.getElementById("group-invite-code");
  if (inviteCode) inviteCode.textContent = group.invite_code || "";
  const ownerCode = document.getElementById("group-owner-code");
  if (ownerCode) ownerCode.textContent = group.role === "owner" ? (group.owner_code || "") : "";
  if (state.pro && state.pro.groupId !== group.id) state.pro = null;
  applyProGroupUi();
  if (group.role === "owner") {
    refreshOwnerQueue();
    refreshProCard();
  }
  renderTopBar();
}

function renderTabPlaceholders() {
  const hasGroup = Boolean(state.group);
  const toggle = (id, hide) => document.getElementById(id)?.classList.toggle("hidden", hide);
  toggle("history-no-group", true); // Buổi chơi without a group opens the join screen instead
  toggle("history-content-box", !hasGroup);
  toggle("members-no-group", hasGroup);
  toggle("members-content-box", !hasGroup);
  toggle("stats-no-group", hasGroup);
  toggle("ranking-card", !hasGroup);
  toggle("court-tour-no-group", hasGroup);
  toggle("court-mini-card", !hasGroup);
  document.querySelectorAll(".group-only").forEach((el) => el.classList.toggle("hidden", !hasGroup));
  setGroupSub(navState.groupSub);
  const groupBar = document.getElementById("group-bar");
  if (groupBar && !hasGroup) groupBar.classList.add("hidden");
}

function setAppLocked(locked) {
  const gate = document.getElementById("group-gate");
  const gateOpen = Boolean(gate && !gate.classList.contains("hidden"));
  document.body.classList.toggle("group-locked", locked);
  document.body.classList.toggle("gate-open", gateOpen);
  document.body.classList.toggle("on-scoreboard", currentActiveTab === "scoreboard" && navState.courtSub === "match");
  const container = document.querySelector("main.container");
  if (container) {
    if (gateOpen) {
      container.setAttribute("inert", "");
    } else {
      container.removeAttribute("inert");
    }
  }
}

async function openGroupGate(allowCancel = false) {
  const gate = document.getElementById("group-gate");
  if (gate) gate.classList.remove("hidden");
  setAppLocked(true);
  renderGateSavedGroups();

  const cancelBtn = document.getElementById("btn-gate-cancel");
  const currentNameSpan = document.getElementById("gate-current-group-name");
  if (cancelBtn) {
    if (state.group && (allowCancel || getSavedGroups().length > 0)) {
      cancelBtn.classList.remove("hidden");
      if (currentNameSpan) currentNameSpan.textContent = state.group.name || "Nhóm";
    } else if (NO_GROUP_TABS.has(currentActiveTab)) {
      cancelBtn.classList.remove("hidden");
      if (currentNameSpan)
        currentNameSpan.textContent = { scoreboard: "Trên sân", members: "Nhóm", discover: "Khám phá", stats: "Thành tích" }[currentActiveTab] || "SmashPay";
    } else {
      cancelBtn.classList.add("hidden");
    }
  }

  const claim = document.getElementById("group-claim-box");
  try {
    const res = await fetch("/api/groups/status");
    const data = await res.json();
    if (claim) claim.classList.toggle("hidden", !data.legacy_unclaimed);
  } catch (_) {
    if (claim) claim.classList.add("hidden");
  }
}

function closeGroupGate() {
  const gate = document.getElementById("group-gate");
  if (gate) gate.classList.add("hidden");
  setAppLocked(!state.group);
}

function dropGroupAccess() {
  localStorage.removeItem(GROUP_TOKEN_KEY);
  stopLiveRefresh();
  state.group = null;
  state.joinCode = "";
  state.joinRequests = [];
  state.devices = [];
  const requestBox = document.getElementById("group-request-box");
  if (requestBox) requestBox.classList.add("hidden");
  const banner = document.getElementById("pending-banner");
  if (banner) banner.classList.add("hidden");
  state.current = null;
  state.members = [];
  state.hiddenMembers = [];
  state.sessions = [];
  renderGroupBar();
  renderGroupSwitcherBadge();
  renderTabPlaceholders();
  onRankingGroupChange();
  loadSignups();
  loadOpenTours();
  loadFund();
  loadShuttles();
  loadAutopay();
  loadNotices();
  const url = new URL(window.location.href);
  if (url.searchParams.has("session")) {
    url.searchParams.delete("session");
    window.history.replaceState({}, "", url.pathname + url.search);
  }
  openGroupGate();
}

async function enterGroup() {
  state.group = await api("/api/group");
  const token = groupToken();
  if (state.group && token) {
    saveGroupRecord(state.group, token, state.group.role);
  }
  renderGroupBar();
  renderGroupSwitcherBadge();
  renderTabPlaceholders();
  if (typeof renderLoginUi === "function") renderLoginUi();
  startBoardPolling();
  closeGroupGate();
  showGroupError("");
  onRankingGroupChange();
  loadSignups();
  loadOpenTours();
  loadFund();
  loadShuttles();
  loadAutopay();
  loadNotices();
  loadKhaiXuan(true);
  const requestedId = Number(new URLSearchParams(window.location.search).get("session"));
  const openRequested = requestedId
    ? openSession(requestedId).catch(() => null)
    : Promise.resolve(null);
  await Promise.all([loadMembers(), loadSessions(), openRequested]);
  if (!state.current) {
    setSessionView("home");
    if (state.sessions.length > 0) await loadSessionQuietly(state.sessions[0].id).catch(() => null);
    else renderCurrentSession();
  }
  renderSessionHome();
  startLiveRefresh();
}

async function acceptGroupLogin(data) {
  if (!data || !data.token) throw new Error("Không vào được nhóm.");
  localStorage.setItem(GROUP_TOKEN_KEY, data.token);
  await enterGroup();
}

const COPY_ICON_SVG = `<svg class="icon-copy-svg" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>`;
const CHECK_ICON_SVG = `<svg class="icon-check-svg" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>`;

function animateCopyButtonSuccess(btn) {
  if (!btn) return;
  btn.classList.add("is-copied");
  const iconWrap = btn.querySelector(".btn-copy-icon");
  if (iconWrap) {
    iconWrap.innerHTML = CHECK_ICON_SVG;
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(() => {
      btn.classList.remove("is-copied");
      iconWrap.innerHTML = COPY_ICON_SVG;
    }, 1800);
  } else {
    btn.innerHTML = CHECK_ICON_SVG;
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(() => {
      btn.classList.remove("is-copied");
      btn.innerHTML = COPY_ICON_SVG;
    }, 1800);
  }
}

// ----- Mã chủ nhóm: hiện rõ ngay sau khi tạo nhóm (trước đây chỉ một dòng nhắc chạy qua) -----
const OWNER_CODE_SAVED_KEY = "smashpay.ownerCodeSaved";

function ownerCodeText() {
  const g = state.group || {};
  return `Mã chủ nhóm SmashPay "${g.name || ""}": ${g.owner_code || ""}\nGiữ riêng, đừng gửi vào nhóm. Đổi máy thì mở ${location.origin}, gõ mã này để lấy lại quyền chủ nhóm.`;
}

function openOwnerCodeModal(fresh = false) {
  const g = state.group;
  if (!g || g.role !== "owner" || !g.owner_code) return;
  document.getElementById("owner-code-lead").textContent = fresh
    ? `Đã tạo nhóm "${g.name}". Lưu mã chủ nhóm ngay để không mất quyền khi đổi máy.`
    : `Mã chủ nhóm của "${g.name}".`;
  document.getElementById("owner-code-value").textContent = g.owner_code;
  // Web Share opens Zalo's share sheet on phones; elsewhere this button just copies.
  document.getElementById("btn-owner-code-share").textContent = navigator.share ? "Gửi vào Cloud của tôi (Zalo)" : "Sao chép kèm lời dặn";
  openModal("modal-owner-code");
  trackMonetizationEvent("owner_code", fresh ? "open_new" : "open");
}

function markOwnerCodeSaved() {
  try {
    const saved = JSON.parse(localStorage.getItem(OWNER_CODE_SAVED_KEY) || "{}");
    if (state.group) saved[state.group.id] = localIsoDate();
    localStorage.setItem(OWNER_CODE_SAVED_KEY, JSON.stringify(saved));
  } catch (_) {}
}

function bindOwnerCodeModal() {
  document.getElementById("btn-owner-code-copy")?.addEventListener("click", (e) => {
    copyGroupText(state.group?.owner_code, `Đã sao chép mã chủ nhóm: ${state.group?.owner_code}`, e.currentTarget);
    markOwnerCodeSaved();
    trackMonetizationEvent("owner_code", "copy");
  });
  document.getElementById("btn-owner-code-share")?.addEventListener("click", async (e) => {
    const text = ownerCodeText();
    markOwnerCodeSaved();
    trackMonetizationEvent("owner_code", "share");
    if (navigator.share) {
      try {
        await navigator.share({ text });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    copyGroupText(text, "Đã sao chép mã kèm lời dặn. Dán vào Cloud của tôi trong Zalo hoặc ghi chú.", e.currentTarget);
  });
  document.getElementById("btn-owner-code-done")?.addEventListener("click", () => {
    markOwnerCodeSaved();
    closeModal("modal-owner-code");
    showToast("Bấm Mời ở đầu trang để gửi link vào nhóm.");
  });
}

// ----- Xoá hẳn nhóm (chủ nhóm): DELETE /api/group, phải gõ đúng tên nhóm -----
function openDeleteGroupModal() {
  if (!state.group || state.group.role !== "owner") return;
  document.getElementById("delete-group-name").textContent = `"${state.group.name}"`;
  const input = document.getElementById("input-delete-group");
  input.value = "";
  input.placeholder = state.group.name;
  document.getElementById("btn-delete-group-confirm").disabled = true;
  document.getElementById("delete-group-error").classList.add("hidden");
  openModal("modal-delete-group");
}

async function confirmDeleteGroup() {
  const g = state.group;
  const input = document.getElementById("input-delete-group");
  const btn = document.getElementById("btn-delete-group-confirm");
  const err = document.getElementById("delete-group-error");
  if (!g || input.value.trim() !== String(g.name).trim()) return;
  btn.disabled = true;
  try {
    await api("/api/group", { method: "DELETE", body: JSON.stringify({ confirm_name: input.value.trim() }) });
  } catch (e) {
    err.textContent = e.message;
    err.classList.remove("hidden");
    btn.disabled = false;
    return;
  }
  closeModal("modal-delete-group");
  // The group is gone on the server: forget it here without the "rời nhóm?" question.
  const rest = getSavedGroups().filter((x) => x.id !== g.id);
  localStorage.setItem(SAVED_GROUPS_KEY, JSON.stringify(rest));
  if (joinTimer) clearInterval(joinTimer);
  localStorage.removeItem(JOIN_CLAIM_KEY);
  if (rest.length) switchToGroup(rest[0].id);
  else dropGroupAccess();
  showToast(`Đã xoá hẳn nhóm "${g.name}".`);
}

function bindDeleteGroup() {
  document.getElementById("btn-delete-group")?.addEventListener("click", openDeleteGroupModal);
  document.getElementById("input-delete-group")?.addEventListener("input", (e) => {
    document.getElementById("btn-delete-group-confirm").disabled = !state.group || e.target.value.trim() !== String(state.group.name).trim();
  });
  document.getElementById("btn-delete-group-confirm")?.addEventListener("click", confirmDeleteGroup);
}

async function copyGroupText(text, okMsg, btn) {
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    showToast(okMsg);
    if (btn) animateCopyButtonSuccess(btn);
  } catch (_) {
    showToast(text);
    if (btn) animateCopyButtonSuccess(btn);
  }
}

let liveTimer = null;
let joinTimer = null;

function normalizeCode(code) {
  return String(code || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}

function stripJoinParam() {
  const url = new URL(window.location.href);
  if (!url.searchParams.has("join")) return;
  url.searchParams.delete("join");
  const search = url.searchParams.toString();
  window.history.replaceState({}, "", url.pathname + (search ? `?${search}` : ""));
}

function selectedInviteRole() {
  const picked = document.querySelector('input[name="invite-role"]:checked');
  if (picked && picked.value === "owner" && state.group && state.group.role === "owner" && state.group.owner_code) {
    return "owner";
  }
  return "member";
}

function inviteLink() {
  if (!state.group) return "";
  const role = selectedInviteRole();
  const code = role === "owner" ? state.group.owner_code : state.group.invite_code;
  if (!code) return "";
  const url = new URL(window.location.origin + window.location.pathname);
  url.searchParams.set("join", code);
  return url.toString();
}

function inviteMessage() {
  const name = state.group ? state.group.name : "SmashPay";
  if (selectedInviteRole() === "owner") {
    return `Mở link để vào thẳng SmashPay nhóm ${name} với quyền chủ nhóm: ${inviteLink()}`;
  }
  return `Mở link để vào SmashPay nhóm ${name}. Mã mời đã gắn sẵn, gõ tên và chờ duyệt: ${inviteLink()}`;
}

function refreshSharePreview() {
  const preview = document.getElementById("share-link-preview");
  const note = document.getElementById("share-role-note");
  if (preview) preview.textContent = inviteLink();
  if (note) {
    note.textContent = selectedInviteRole() === "owner"
      ? "Người nhận mở link là vào thẳng với quyền chủ nhóm."
      : "Người nhận mở link, thấy sẵn mã mời, gõ tên và chờ duyệt.";
  }
}

function startLiveRefresh() {
  if (liveTimer) return;
  liveTimer = setInterval(() => {
    refreshOpenSession();
    refreshOwnerQueue();
  }, 4000);
}

function stopLiveRefresh() {
  if (liveTimer) clearInterval(liveTimer);
  liveTimer = null;
}

async function refreshOpenSession() {
  if (state.saving || !state.group || !state.current || !state.current.session) return;
  if (document.querySelector(".modal-backdrop:not(.hidden)")) return;
  const active = document.activeElement;
  if (active && active.closest && active.closest("input, textarea, select")) return;
  const id = state.current.session.id;
  const started = state.current.session.updated_at;
  const paid = JSON.stringify((state.current.settlements || []).map((s) => [s.id, s.is_paid, s.amount]));
  let fresh;
  try {
    fresh = await api(`/api/sessions/${id}`);
  } catch (_) {
    return;
  }
  if (state.saving || !state.current || state.current.session.id !== id) return;
  if (state.current.session.updated_at !== started) return;
  const paidNow = JSON.stringify((fresh.settlements || []).map((s) => [s.id, s.is_paid, s.amount]));
  if (fresh.session.updated_at === started && paidNow === paid) return;
  state.current = fresh;
  renderCurrentSession();
  loadSessions().catch(() => {});
}

async function refreshOwnerQueue() {
  if (!state.group || state.group.role !== "owner") return;
  try {
    const rows = await api("/api/group/requests");
    state.joinRequests = rows;
    const badge = document.getElementById("device-pending-count");
    if (badge) {
      badge.textContent = String(rows.length);
      badge.classList.toggle("hidden", rows.length === 0);
    }
    const banner = document.getElementById("pending-banner");
    if (banner) {
      banner.classList.toggle("hidden", rows.length === 0);
      banner.textContent = rows.length === 1
        ? `${rows[0].display_name} đang chờ vào nhóm`
        : `${rows.length} máy đang chờ vào nhóm`;
    }
    const modal = document.getElementById("modal-devices");
    if (modal && !modal.classList.contains("hidden")) renderDeviceLists(rows);
    renderTopBar();
  } catch (_) {}
}

function renderDeviceLists(requests, devices) {
  if (requests) state.joinRequests = requests;
  if (devices) state.devices = devices;
  const reqEl = document.getElementById("device-requests");
  const listEl = document.getElementById("device-list");
  if (!reqEl || !listEl) return;
  const reqs = state.joinRequests || [];
  reqEl.innerHTML = reqs.length
    ? reqs.map((r) => `
        <div class="device-row">
          <div>
            <strong>${escapeHtml(r.display_name)}</strong>
            <div class="muted small">${escapeHtml(r.created_at || "")}</div>
          </div>
          <div class="action-row">
            <button type="button" class="btn btn-primary btn-xs" data-approve-request="${r.id}">Duyệt</button>
            <button type="button" class="btn btn-secondary btn-xs" data-reject-request="${r.id}">Từ chối</button>
          </div>
        </div>`).join("")
    : `<p class="muted small">Không có máy nào đang chờ.</p>`;
  const devs = state.devices || [];
  listEl.innerHTML = devs.length
    ? devs.map((d) => `
        <div class="device-row">
          <div>
            <strong>${escapeHtml(d.label)}</strong>
            <div class="muted small">${d.role === "owner" ? "Chủ nhóm / đồng host" : "Thành viên"}${d.is_current ? " · Máy này" : ""}</div>
          </div>
          ${
            d.is_current
              ? ""
              : `<div class="action-row">
                  <button type="button" class="btn btn-secondary btn-xs" data-device-role="${d.role === "owner" ? "member" : "owner"}" data-device-key="${escapeHtml(d.device_key)}">${d.role === "owner" ? "Bỏ quyền host" : "Cho làm đồng host"}</button>
                  <button type="button" class="btn btn-danger btn-xs" data-revoke-device="${escapeHtml(d.device_key)}">Gỡ</button>
                </div>`
          }
        </div>`).join("")
    : `<p class="muted small">Chưa có máy nào.</p>`;
}

async function openDevices() {
  openModal("modal-devices");
  const [requests, devices] = await Promise.all([
    api("/api/group/requests"),
    api("/api/group/devices"),
  ]);
  renderDeviceLists(requests, devices);
  const count = requests.length;
  const badge = document.getElementById("device-pending-count");
  if (badge) {
    badge.textContent = String(count);
    badge.classList.toggle("hidden", count === 0);
  }
}

async function lookupCode(code) {
  const res = await fetch(`/api/groups/lookup?code=${encodeURIComponent(code)}`);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(errorDetail(data, "Không tìm thấy nhóm với mã này."));
  return data;
}

function showRequestForm(code, info) {
  state.joinCode = code;
  const box = document.getElementById("group-request-box");
  const intro = document.getElementById("group-request-intro");
  const form = document.getElementById("form-join-request");
  const wait = document.getElementById("group-request-wait");
  if (box) box.classList.remove("hidden");
  if (form) form.classList.remove("hidden");
  if (wait) wait.classList.add("hidden");
  if (!intro) return;
  if (info.needs_owner) {
    intro.textContent = `Nhóm ${info.name} chưa có chủ để duyệt. Nhờ người giữ sổ nhận nhóm trước.`;
    if (form) form.classList.add("hidden");
    return;
  }
  intro.textContent = `Xin vào nhóm ${info.name}. Gõ tên để chủ nhóm nhận ra máy này, rồi chờ duyệt.`;
}

async function presentJoinLink(code) {
  await openGroupGate();
  try {
    const info = await lookupCode(code);
    const input = document.getElementById("group-join-code");
    if (input) input.value = code;
    if (info.kind === "owner") {
      await enterWithOwnerCode(code);
      return;
    }
    showRequestForm(code, info);
  } catch (err) {
    showGroupError(err.message);
  }
}

async function enterWithOwnerCode(code) {
  const res = await fetch("/api/groups/join", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    await openGroupGate();
    showGroupError(errorDetail(data, "Không vào được bằng mã chủ."));
    const input = document.getElementById("group-join-code");
    if (input) input.value = code;
    return;
  }
  stripJoinParam();
  await acceptGroupLogin(data);
  showToast("Đã vào với quyền chủ nhóm.");
}

async function enterWithJoinCode(code) {
  let info = null;
  try {
    info = await lookupCode(code);
  } catch (err) {
    showGroupError(err.message);
    await openGroupGate();
    return;
  }
  if (info.kind === "owner") {
    await enterWithOwnerCode(code);
    return;
  }
  if (groupToken()) {
    try {
      await enterGroup();
      if (state.group && normalizeCode(state.group.invite_code) === normalizeCode(code)) {
        stripJoinParam();
        return;
      }
    } catch (_) {}
  }
  await presentJoinLink(code);
}

function beginJoinWait(claim, groupName, displayName) {
  localStorage.setItem(JOIN_CLAIM_KEY, claim);
  const form = document.getElementById("form-join-request");
  const wait = document.getElementById("group-request-wait");
  const box = document.getElementById("group-request-box");
  if (box) box.classList.remove("hidden");
  if (form) form.classList.add("hidden");
  if (wait) {
    wait.classList.remove("hidden");
    wait.textContent = `Đang chờ chủ nhóm duyệt máy “${displayName}” vào ${groupName}.`;
  }
  if (joinTimer) clearInterval(joinTimer);
  joinTimer = setInterval(() => pollJoinClaim(claim), 2000);
  pollJoinClaim(claim);
}

async function pollJoinClaim(claim) {
  const res = await fetch(`/api/groups/requests/status?claim=${encodeURIComponent(claim)}`);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) return;
  if (data.group_name && data.display_name && data.status === "pending") {
    const wait = document.getElementById("group-request-wait");
    if (wait) wait.textContent = `Đang chờ chủ nhóm duyệt máy “${data.display_name}” vào ${data.group_name}.`;
  }
  if (data.status === "approved" && data.token) {
    if (joinTimer) clearInterval(joinTimer);
    joinTimer = null;
    localStorage.removeItem(JOIN_CLAIM_KEY);
    stripJoinParam();
    await acceptGroupLogin({ token: data.token });
    showToast("Chủ nhóm đã duyệt. Bạn đã vào nhóm.");
    return;
  }
  if (data.status === "rejected" || data.status === "revoked") {
    if (joinTimer) clearInterval(joinTimer);
    joinTimer = null;
    localStorage.removeItem(JOIN_CLAIM_KEY);
    const wait = document.getElementById("group-request-wait");
    if (wait) wait.classList.add("hidden");
    const form = document.getElementById("form-join-request");
    if (form) form.classList.remove("hidden");
    showGroupError(data.status === "rejected" ? "Chủ nhóm chưa cho máy này vào." : "Máy này không còn được vào nhóm.");
  }
}

function openShareSheet() {
  if (!state.group) return;
  const memberRadio = document.querySelector('input[name="invite-role"][value="member"]');
  if (memberRadio) memberRadio.checked = true;
  refreshSharePreview();
  const sheet = document.getElementById("share-sheet");
  const more = document.getElementById("share-more");
  if (more) more.classList.toggle("hidden", typeof navigator.share !== "function");
  if (sheet) sheet.classList.remove("hidden");
  updateBodyScrollLock();
}

function closeShareSheet() {
  const sheet = document.getElementById("share-sheet");
  if (sheet) sheet.classList.add("hidden");
  updateBodyScrollLock();
}

function openZaloShare(url) {
  closeShareSheet();
  const msg = inviteMessage();
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(msg).catch(() => {});
    }
  } catch (_) {}

  if (navigator.share && /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)) {
    navigator.share({
      title: "SmashPay - Chia tiền cầu lông",
      text: msg,
      url: url,
    }).catch((err) => {
      if (err.name !== "AbortError") {
        showToast("Đã copy nội dung mời. Dán vào Zalo để gửi!");
      }
    });
    return;
  }

  showToast("Đã sao chép nội dung mời. Đang mở Zalo...");
  window.open("https://chat.zalo.me/", "_blank", "noopener");
}

function openMessengerShare(url) {
  closeShareSheet();
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).catch(() => {});
    }
  } catch (_) {}
  showToast("Đã sao chép link mời. Đang mở Messenger...");
  if (/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)) {
    window.location.href = `fb-messenger://share/?link=${encodeURIComponent(url)}`;
  } else {
    window.open(`https://www.messenger.com/t/?link=${encodeURIComponent(url)}`, "_blank", "noopener");
  }
}

async function downloadBackup() {
  const res = await fetch("/api/group/backup", { headers: authHeaders() });
  if (res.status === 401) {
    dropGroupAccess();
    return;
  }
  if (!res.ok) {
    showToast("Không tải được bản lưu.");
    return;
  }
  const blob = await res.blob();
  const link = document.createElement("a");
  const named = (res.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/);
  link.href = URL.createObjectURL(blob);
  link.download = named ? named[1] : "smashpay-backup.db";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 4000);
  showToast("Đã tải bản lưu về máy.");
}

function bindGroupEvents() {
  const createForm = document.getElementById("form-create-group");
  const joinForm = document.getElementById("form-join-group");
  const requestForm = document.getElementById("form-join-request");
  const claimBtn = document.getElementById("btn-claim-legacy");
  if (createForm) {
    createForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      showGroupError("");
      const name = document.getElementById("group-create-name").value.trim();
      try {
        const ref = pendingReferralCode();
        const res = await fetch("/api/groups", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(ref ? { name, ref, ref_src: pendingReferralSource() || undefined } : { name }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showGroupError(errorDetail(data, "Không tạo được nhóm."));
          return;
        }
        if (ref) localStorage.removeItem(REFERRAL_KEY);
        await acceptGroupLogin(data);
        openOwnerCodeModal(true);
      } catch (err) {
        showGroupError(err.message || "Không tạo được nhóm.");
      }
    });
  }
  if (joinForm) {
    joinForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      showGroupError("");
      const code = document.getElementById("group-join-code").value.trim();
      try {
        const info = await lookupCode(code);
        if (info.kind === "invite") {
          showRequestForm(code, info);
          const nameInput = document.getElementById("group-request-name");
          if (nameInput) nameInput.focus();
          return;
        }
        const res = await fetch("/api/groups/join", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showGroupError(errorDetail(data, "Không vào được nhóm."));
          return;
        }
        stripJoinParam();
        await acceptGroupLogin(data);
        showToast("Đã vào lại với quyền chủ nhóm.");
      } catch (err) {
        showGroupError(err.message || "Không vào được nhóm.");
      }
    });
  }
  if (requestForm) {
    requestForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      showGroupError("");
      const displayName = document.getElementById("group-request-name").value.trim();
      try {
        const res = await fetch("/api/groups/requests", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: state.joinCode, display_name: displayName }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showGroupError(errorDetail(data, "Không gửi được yêu cầu."));
          return;
        }
        beginJoinWait(data.claim_code, data.group_name, data.display_name);
      } catch (err) {
        showGroupError(err.message || "Không gửi được yêu cầu.");
      }
    });
  }
  if (claimBtn) {
    claimBtn.addEventListener("click", async () => {
      showGroupError("");
      try {
        const res = await fetch("/api/groups/claim-legacy", { method: "POST" });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showGroupError(errorDetail(data, "Không nhận được sổ cũ."));
          return;
        }
        await acceptGroupLogin(data);
        showToast("Đã nhận sổ cũ. Bạn là chủ nhóm.");
      } catch (err) {
        showGroupError(err.message || "Không nhận được sổ cũ.");
      }
    });
  }
  const gateSbBtn = document.getElementById("btn-gate-to-scoreboard");
  if (gateSbBtn) {
    gateSbBtn.addEventListener("click", () => {
      switchTab("scoreboard");
    });
  }
  const gateCancelBtn = document.getElementById("btn-gate-cancel");
  if (gateCancelBtn) {
    gateCancelBtn.addEventListener("click", () => {
      closeGroupGate();
    });
  }
  document.querySelectorAll(".btn-open-gate-trigger").forEach((el) => {
    el.addEventListener("click", () => {
      openGroupGate(true);
    });
  });
  const switchGroupBtn = document.getElementById("btn-open-switch-group");
  if (switchGroupBtn) {
    switchGroupBtn.addEventListener("click", () => {
      renderSavedGroupsModalList();
      openModal("modal-switch-group");
    });
  }
  const addAnotherGroupBtn = document.getElementById("btn-add-another-group");
  if (addAnotherGroupBtn) {
    addAnotherGroupBtn.addEventListener("click", () => {
      closeModal("modal-switch-group");
      openGroupGate(true);
    });
  }
  const copyInvite = document.getElementById("btn-copy-invite");
  const copyOwner = document.getElementById("btn-copy-owner");
  const leaveBtn = document.getElementById("btn-leave-group");
  const shareBtn = document.getElementById("btn-share-invite");
  const devicesBtn = document.getElementById("btn-devices");
  const backupBtn = document.getElementById("btn-download-backup");
  const banner = document.getElementById("pending-banner");
  if (copyInvite) {
    copyInvite.addEventListener("click", () => {
      if (!state.group || !state.group.invite_code) return;
      copyGroupText(state.group.invite_code, `Đã sao chép mã mời: ${state.group.invite_code}`, copyInvite);
    });
  }
  if (copyOwner) {
    copyOwner.addEventListener("click", () => {
      if (!state.group || !state.group.owner_code) return;
      copyGroupText(state.group.owner_code, `Đã sao chép mã chủ nhóm: ${state.group.owner_code}`, copyOwner);
    });
  }
  if (leaveBtn) {
    leaveBtn.addEventListener("click", () => {
      if (!state.group) return;
      removeSavedGroup(state.group.id);
    });
  }
  if (shareBtn) shareBtn.addEventListener("click", openShareSheet);
  document.querySelectorAll('input[name="invite-role"]').forEach((input) => {
    input.addEventListener("change", refreshSharePreview);
  });
  if (devicesBtn) devicesBtn.addEventListener("click", () => openDevices().catch((err) => showToast(err.message)));
  if (banner) banner.addEventListener("click", () => openDevices().catch((err) => showToast(err.message)));
  if (backupBtn) backupBtn.addEventListener("click", () => downloadBackup());
  document.querySelectorAll("[data-close-share]").forEach((el) => {
    el.addEventListener("click", closeShareSheet);
  });
  const shareZalo = document.getElementById("share-zalo");
  const shareMessenger = document.getElementById("share-messenger");
  const shareCopy = document.getElementById("share-copy");
  const shareMore = document.getElementById("share-more");
  if (shareZalo) {
    shareZalo.addEventListener("click", () => {
      const url = inviteLink();
      if (!url) return;
      openZaloShare(url);
    });
  }
  if (shareMessenger) {
    shareMessenger.addEventListener("click", () => {
      const url = inviteLink();
      if (!url) return;
      openMessengerShare(url);
    });
  }
  if (shareCopy) {
    shareCopy.addEventListener("click", () => {
      copyGroupText(inviteLink(), "Đã sao chép link mời.");
      closeShareSheet();
    });
  }
  if (shareMore) {
    shareMore.addEventListener("click", async () => {
      const url = inviteLink();
      closeShareSheet();
      if (!url || typeof navigator.share !== "function") {
        copyGroupText(url, "Đã sao chép link mời.");
        return;
      }
      try {
        await navigator.share({ title: "SmashPay", text: inviteMessage(), url });
      } catch (_) {}
    });
  }
  const deviceModal = document.getElementById("modal-devices");
  if (deviceModal) {
    deviceModal.addEventListener("click", async (e) => {
      const approve = e.target.closest("[data-approve-request]");
      const reject = e.target.closest("[data-reject-request]");
      const revoke = e.target.closest("[data-revoke-device]");
      const roleBtn = e.target.closest("[data-device-role]");
      try {
        if (roleBtn) {
          const promote = roleBtn.dataset.deviceRole === "owner";
          const ask = promote
            ? "Cho máy này làm đồng host? Máy đó có toàn quyền như chủ nhóm: sửa / xóa buổi, duyệt máy, quỹ, mã chủ. Chỉ chọn người bạn tin."
            : "Bỏ quyền host của máy này? Máy vẫn ở trong nhóm như thành viên.";
          if (!confirm(ask)) return;
          await api(`/api/group/devices/${encodeURIComponent(roleBtn.dataset.deviceKey)}/role`, {
            method: "POST",
            body: JSON.stringify({ role: roleBtn.dataset.deviceRole }),
          });
          showToast(promote ? "Đã thêm đồng host. Máy đó mở lại app là có quyền." : "Đã bỏ quyền host.");
          await openDevices();
        } else if (approve) {
          await api(`/api/group/requests/${approve.dataset.approveRequest}/approve`, { method: "POST" });
          showToast("Đã duyệt máy này.");
          await openDevices();
        } else if (reject) {
          await api(`/api/group/requests/${reject.dataset.rejectRequest}/reject`, { method: "POST" });
          showToast("Đã từ chối.");
          await openDevices();
        } else if (revoke) {
          if (!confirm("Gỡ máy này khỏi nhóm? Máy đó phải xin vào lại.")) return;
          await api(`/api/group/devices/${encodeURIComponent(revoke.dataset.revokeDevice)}`, { method: "DELETE" });
          showToast("Đã gỡ máy.");
          await openDevices();
        }
      } catch (err) {
        showToast(err.message);
      }
    });
  }
  const rotateBtn = document.getElementById("btn-rotate-invite");
  if (rotateBtn) {
    rotateBtn.addEventListener("click", async () => {
      if (!confirm("Đổi link mời? Link cũ sẽ không xin vào được nữa. Máy đã duyệt vẫn ở trong nhóm.")) return;
      try {
        state.group = await api("/api/group/invite/rotate", { method: "POST" });
        renderGroupBar();
        const preview = document.getElementById("share-link-preview");
        if (preview) preview.textContent = inviteLink();
        showToast("Đã đổi link mời.");
      } catch (err) {
        showToast(err.message);
      }
    });
  }
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeShareSheet();
  });
}

function updateBodyScrollLock() {
  const openModals = document.querySelectorAll(".modal-backdrop:not(.hidden), .share-sheet:not(.hidden)");
  if (openModals.length > 0) {
    if (!document.body.classList.contains("modal-open")) {
      const scrollY = window.pageYOffset || document.documentElement.scrollTop || document.body.scrollTop || 0;
      const scrollbarWidth = window.innerWidth - document.documentElement.clientWidth;
      document.body.dataset.savedScrollY = String(scrollY);
      document.body.classList.add("modal-open");
      document.body.style.position = "fixed";
      document.body.style.top = `-${scrollY}px`;
      document.body.style.left = "0";
      document.body.style.right = "0";
      document.body.style.width = "100%";
      document.body.style.overflow = "hidden";
      if (scrollbarWidth > 0) {
        document.body.style.paddingRight = `${scrollbarWidth}px`;
      }
    }
  } else {
    if (document.body.classList.contains("modal-open")) {
      const scrollY = parseInt(document.body.dataset.savedScrollY || "0", 10);
      document.body.classList.remove("modal-open");
      document.body.style.position = "";
      document.body.style.top = "";
      document.body.style.left = "";
      document.body.style.right = "";
      document.body.style.width = "";
      document.body.style.overflow = "";
      document.body.style.paddingRight = "";
      delete document.body.dataset.savedScrollY;
      window.scrollTo(0, scrollY);
    }
  }
}

function openModal(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove("hidden");
  updateBodyScrollLock();
  if (typeof renderNoticeBanner === "function") renderNoticeBanner();
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.add("hidden");
  updateBodyScrollLock();
  if (typeof renderNoticeBanner === "function") renderNoticeBanner();
}

let currentActiveTab = "session";
const tabScrollPositions = {
  session: 0,
  history: 0,
  members: 0,
  scoreboard: 0,
};

window.addEventListener("scroll", () => {
  if (currentActiveTab) {
    tabScrollPositions[currentActiveTab] = window.scrollY || window.pageYOffset || 0;
  }
}, { passive: true });

// ---------- Điều hướng 5 tab (Đợt 3.1) ----------
// Buổi chơi · Trên sân · Khám phá · Thành tích · Nhóm. Panels keep their old ids
// (tab-scoreboard = Trên sân, tab-members = Nhóm); "history" is now part of Buổi chơi.
const TAB_ALIASES = { history: "session" };
const NO_GROUP_TABS = new Set(["scoreboard", "members", "discover", "stats"]);
const ME_KEY = "smashpay.me"; // { [group id]: member id } — "bạn là ai" on this phone
const navState = { sessionView: "home", courtSub: "match", discoverSub: "", groupSub: "people", touchX: null, touchY: null };

function scrollKeyFor(tab) {
  return tab === "session" ? `session:${navState.sessionView}` : tab;
}

function switchTab(tabName, opts = {}) {
  if (!tabName) return;
  if (TAB_ALIASES[tabName]) {
    if (tabName === "history") opts = { ...opts, focus: "history" };
    tabName = TAB_ALIASES[tabName];
  }
  if (!document.getElementById(`tab-${tabName}`)) return;
  if (currentActiveTab) {
    tabScrollPositions[scrollKeyFor(currentActiveTab)] = window.scrollY || window.pageYOffset || 0;
  }
  currentActiveTab = tabName;

  document.querySelectorAll(".nav-tab").forEach((b) => {
    const on = b.dataset.tab === tabName;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
  if (opts.focus === "history") setSessionView("home");

  document.body.classList.toggle("on-scoreboard", tabName === "scoreboard" && navState.courtSub === "match");
  if (state.group) {
    if (tabName === "scoreboard" || tabName === "stats") loadRanking();
    if (tabName === "scoreboard") renderCourtQueue();
    if (tabName === "session") loadDebts();
    if (tabName === "stats") {
      renderRecapCard();
      loadKhaiXuan();
      loadShuttlePoints();
    }
    if (tabName === "members") {
      loadFund();
      loadShuttles();
      loadAutopay();
      loadHostPnl();
    }
  }
  if (tabName === "discover") renderDiscover();
  if (!state.group) {
    if (NO_GROUP_TABS.has(tabName)) closeGroupGate();
    else openGroupGate();
  }
  renderTabPlaceholders();
  renderSessionChrome();
  if (typeof renderNoticeBanner === "function") renderNoticeBanner();

  const targetScroll = opts.focus ? null : tabScrollPositions[scrollKeyFor(tabName)] || 0;
  requestAnimationFrame(() => {
    if (opts.focus === "history") {
      document.getElementById("history-content-box")?.scrollIntoView({ block: "start" });
      return;
    }
    try {
      window.scrollTo({ top: targetScroll || 0, left: 0, behavior: "instant" });
    } catch (_) {
      window.scrollTo(0, targetScroll || 0);
    }
    resetSubnav();
  });
}

// ----- Buổi chơi: trang chủ (việc của bạn, buổi tới, lịch sử) ↔ một buổi -----

function setSessionView(view) {
  navState.sessionView = view === "detail" && state.current ? "detail" : "home";
  const detail = navState.sessionView === "detail";
  document.getElementById("session-home")?.classList.toggle("hidden", detail);
  document.getElementById("session-detail")?.classList.toggle("hidden", !detail);
  renderSessionChrome();
}

function showSessionHome() {
  refreshKeoHost();
  tabScrollPositions["session:detail"] = 0;
  setSessionView("home");
  const url = new URL(window.location.href);
  if (url.searchParams.has("session")) {
    url.searchParams.delete("session");
    window.history.replaceState({}, "", url.pathname + url.search + url.hash);
  }
  renderSessionHome();
  const top = tabScrollPositions["session:home"] || 0;
  requestAnimationFrame(() => window.scrollTo(0, top));
}

function renderSessionChrome() {
  const onSession = currentActiveTab === "session";
  const detail = onSession && navState.sessionView === "detail";
  document.body.classList.toggle("session-detail-open", detail);
  // An empty group already has the big "+ Tạo buổi đánh mới" button: no second one floating.
  document.getElementById("fab-new-session")?.classList.toggle("hidden", !(onSession && !detail && state.group && state.sessions.length));
  renderSessionActbar();
}

function renderSessionHome() {
  const hasGroup = Boolean(state.group);
  const sessions = Array.isArray(state.sessions) ? state.sessions : [];
  document.getElementById("session-empty")?.classList.toggle("hidden", !hasGroup || sessions.length > 0);
  renderMeTodo();
  renderNavDot();
}

function getMe() {
  if (!state.group) return 0;
  try {
    const all = JSON.parse(localStorage.getItem(ME_KEY) || "{}") || {};
    const id = Number(all[state.group.id] || 0);
    return state.members.some((m) => Number(m.id) === id) ? id : 0;
  } catch (_) {
    return 0;
  }
}

function setMe(memberId) {
  if (!state.group) return;
  let all = {};
  try {
    all = JSON.parse(localStorage.getItem(ME_KEY) || "{}") || {};
  } catch (_) {}
  if (memberId) all[state.group.id] = Number(memberId);
  else delete all[state.group.id];
  localStorage.setItem(ME_KEY, JSON.stringify(all));
  if (memberId && typeof scheduleLoginLink === "function") scheduleLoginLink();
  renderSessionHome();
  renderSessionActbar();
}

function myDebtPairs() {
  const me = getMe();
  const pairs = (debtsState.data && debtsState.groupId === state.group?.id && debtsState.data.pairs) || [];
  return {
    me,
    owe: me ? pairs.filter((p) => Number(p.from_member_id) === me) : [],
    receive: me ? pairs.filter((p) => Number(p.to_member_id) === me) : [],
    pairs,
  };
}

// The latest real session that still has unpaid transfers: who has not paid, how much is left.
function hostOpenSession() {
  const pairs = (debtsState.data && debtsState.groupId === state.group?.id && debtsState.data.pairs) || [];
  const bySession = new Map();
  pairs.forEach((p) =>
    p.items.forEach((it) => {
      const row = bySession.get(it.session_id) || { id: it.session_id, title: it.session_title, played_at: it.played_at, people: new Set(), amount: 0 };
      row.people.add(Number(p.from_member_id));
      row.amount += Number(it.amount) || 0;
      bySession.set(it.session_id, row);
    })
  );
  const rows = [...bySession.values()].sort((a, b) => String(b.played_at).localeCompare(String(a.played_at)) || b.id - a.id);
  return rows[0] || null;
}

function nearlyFullSignup() {
  const list = signupState.groupId === state.group?.id ? signupState.list || [] : [];
  return list.find((s) => {
    if (s.status !== "open" || !s.slots) return false;
    const left = s.slots - (s.going || []).length;
    return left > 0 && left <= 2;
  });
}

function renderNavDot() {
  let on = false;
  let label = "";
  if (state.group) {
    const { owe } = myDebtPairs();
    const host = state.group.role === "owner" ? hostOpenSession() : null;
    if (owe.length) {
      on = true;
      label = "Bạn còn khoản chưa trả";
    } else if (host) {
      on = true;
      label = `${host.people.size} bạn chưa trả buổi gần nhất`;
    } else if (nearlyFullSignup()) {
      on = true;
      label = "Buổi tới sắp hết chỗ";
    }
  }
  document.querySelectorAll('[data-nav-dot="session"]').forEach((dot) => {
    dot.classList.toggle("hidden", !on);
    dot.setAttribute("title", label);
  });
  setAppBadgeCount(state.group ? myDebtPairs().owe.length : 0);
  document.querySelectorAll('.nav-tab[data-tab="session"]').forEach((b) => b.setAttribute("aria-label", on ? `Buổi chơi · ${label}` : "Buổi chơi"));
}

function meChooserHtml(prompt) {
  const options = state.members
    .slice()
    .sort((a, b) => String(a.name).localeCompare(String(b.name), "vi"))
    .map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`)
    .join("");
  return `
    <label class="me-pick">
      <span>${prompt}</span>
      <select id="me-pick-select"><option value="">Chọn tên của bạn…</option>${options}</select>
    </label>`;
}

function renderMeTodo() {
  const card = document.getElementById("me-todo");
  if (!card) return;
  if (!state.group || !state.members.length) {
    card.classList.add("hidden");
    return;
  }
  const isOwner = state.group.role === "owner";
  const { me, owe, receive } = myDebtPairs();
  const meName = me ? (state.members.find((m) => Number(m.id) === me) || {}).name || "" : "";
  const blocks = [];

  if (isOwner) {
    const host = hostOpenSession();
    if (host) {
      blocks.push(`
        <div class="me-todo-block">
          <h4>${escapeHtml(host.title || "Buổi gần nhất")} · ${escapeHtml(shortDateVi(host.played_at))}: ${host.people.size} bạn chưa trả</h4>
          <p class="me-todo-big">${vnd(host.amount)}</p>
          <div class="me-todo-actions">
            <button type="button" class="btn btn-primary" data-me-act="remind" data-session-id="${host.id}">Nhắc qua Zalo</button>
            <button type="button" class="btn btn-secondary" data-me-act="open" data-session-id="${host.id}">Xem buổi</button>
          </div>
        </div>`);
    }
  }

  if (me) {
    const oweTotal = owe.reduce((s, p) => s + p.total, 0);
    const recvTotal = receive.reduce((s, p) => s + p.total, 0);
    if (oweTotal > 0) {
      const sessions = new Set(owe.flatMap((p) => p.items.map((it) => it.session_id))).size;
      blocks.push(`
        <div class="me-todo-block">
          <h4>${escapeHtml(meName)}, bạn còn nợ${sessions > 1 ? ` (${sessions} buổi)` : ""}</h4>
          <p class="me-todo-big">${vnd(oweTotal)}</p>
          <p class="muted small">${owe.map((p) => `${escapeHtml(p.to_name)} ${vnd(p.total)}`).join(" · ")}</p>
          <div class="me-todo-actions">
            <button type="button" class="btn btn-primary" data-me-act="pay">Trả ngay</button>
          </div>
        </div>`);
    } else if (!isOwner || !blocks.length) {
      blocks.push(`
        <div class="me-todo-block me-todo-clear">
          <h4>${escapeHtml(meName)}, bạn không nợ ai 🎉</h4>
          ${recvTotal > 0 ? `<p class="muted small">Đang chờ nhận ${vnd(recvTotal)} từ ${receive.map((p) => escapeHtml(p.from_name)).join(", ")}.</p>` : ""}
        </div>`);
    }
  } else if (!isOwner) {
    blocks.push(`<div class="me-todo-block">${meChooserHtml("Bạn là ai trong nhóm? Chọn tên để xem mình còn nợ bao nhiêu.")}</div>`);
  }

  if (!blocks.length) {
    card.classList.add("hidden");
    return;
  }
  const foot = me
    ? `<button type="button" class="me-todo-switch" data-me-act="forget">Không phải ${escapeHtml(meName)}? Đổi tên</button>`
    : isOwner
    ? `<button type="button" class="me-todo-switch" data-me-act="choose">Bạn cũng đánh? Chọn tên để xem phần của bạn</button>`
    : "";
  card.innerHTML = `<p class="me-todo-kicker">Việc của bạn</p>${blocks.join("")}${foot}`;
  card.classList.remove("hidden");
}

function bindMeTodoEvents() {
  const card = document.getElementById("me-todo");
  if (!card) return;
  card.addEventListener("change", (e) => {
    if (e.target.id === "me-pick-select" && e.target.value) setMe(e.target.value);
  });
  card.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-me-act]");
    if (!btn) return;
    const act = btn.dataset.meAct;
    const sid = Number(btn.dataset.sessionId || 0);
    if (act === "open" && sid) openSession(sid).catch((err) => showToast(err.message));
    else if (act === "remind" && sid) remindSessionFromHome(sid);
    else if (act === "pay") payMyDebts();
    else if (act === "forget") setMe(0);
    else if (act === "choose") {
      const block = document.createElement("div");
      block.className = "me-todo-block";
      block.innerHTML = meChooserHtml("Chọn tên của bạn trong nhóm:");
      btn.replaceWith(block);
      block.querySelector("select")?.focus();
    }
  });
}

// iPhone only lets a page write the clipboard right after a tap, so the message is copied
// only when the session and its pay link are already loaded; otherwise open the session.
function remindSessionFromHome(sessionId) {
  if (state.current && Number(state.current.session.id) === sessionId && payLinks[sessionId]) {
    copyZaloShort();
    return;
  }
  openSession(sessionId)
    .then(() => {
      document.getElementById("btn-zalo-short")?.scrollIntoView({ block: "center" });
      showToast("Bấm \"Gửi vào nhóm Zalo\" để chép tin nhắc.");
    })
    .catch((err) => showToast(err.message));
}

function payMyDebts() {
  const { owe } = myDebtPairs();
  if (!owe.length) return;
  if (owe.length === 1) {
    showDebtQr(owe[0]);
    return;
  }
  openActionSheet(
    "Trả cho ai trước?",
    owe.map((p) => ({
      label: `${p.to_name} · ${vnd(p.total)}`,
      sub: `${p.items.length} buổi`,
      run: () => showDebtQr(p),
    }))
  );
}

// ----- Thanh hành động ở đáy màn hình buổi -----

function renderSessionActbar() {
  const backTitle = document.getElementById("session-backbar-title");
  if (backTitle) backTitle.textContent = state.current?.session?.title || "";
  const bar = document.getElementById("session-actbar");
  if (!bar) return;
  const show = currentActiveTab === "session" && navState.sessionView === "detail" && state.current && state.group;
  if (!show || state.current.session.is_template) {
    bar.classList.add("hidden");
    bar.innerHTML = "";
    return;
  }
  // A small floating pill, not a full-width bar: it shows only while there is something to do
  // (money to collect / to pay); "⋯" keeps the other actions one tap away without covering the page.
  const unpaid = (state.current.settlements || []).filter((s) => !s.is_paid);
  const more = `<button type="button" class="actbar-more" data-act="${state.group.role === "owner" ? "more" : "pairing"}" aria-label="${
    state.group.role === "owner" ? "Thêm cho buổi này" : "Chia cặp"
  }" title="${state.group.role === "owner" ? "Thêm cho buổi này" : "Chia cặp"}">${
    state.group.role === "owner"
      ? '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></svg>'
      : iconImg("pairs", "ico")
  }</button>`;
  let main = "";
  if (state.group.role === "owner") {
    const people = new Set(unpaid.map((s) => Number(s.from_member_id))).size;
    if (people) main = `<button type="button" class="actbar-main" data-act="collect">Thu tiền (${people})</button>`;
  } else {
    const me = getMe();
    const mine = me ? unpaid.filter((s) => Number(s.from_member_id) === me) : [];
    const total = mine.reduce((sum, s) => sum + Number(s.amount || 0), 0);
    if (mine.length) main = `<button type="button" class="actbar-main" data-act="pay">Trả ${vnd(total)}</button>`;
    else if (!me && unpaid.length) main = `<button type="button" class="actbar-main" data-act="pay">Trả tiền</button>`;
  }
  bar.innerHTML = main + more;
  bar.classList.remove("hidden");
}

function scrollToSettlements() {
  const list = document.getElementById("settlements-list");
  if (!list) return;
  list.scrollIntoView({ block: "start", behavior: "smooth" });
  list.classList.add("flash-focus");
  setTimeout(() => list.classList.remove("flash-focus"), 1600);
}

function clickById(id) {
  const el = document.getElementById(id);
  if (el && !el.classList.contains("hidden")) el.click();
  return Boolean(el);
}

function bindSessionActbarEvents() {
  document.getElementById("session-actbar")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn || !state.current) return;
    const act = btn.dataset.act;
    if (act === "pay") {
      const me = getMe();
      const mine = me ? state.current.settlements.filter((s) => !s.is_paid && Number(s.from_member_id) === me) : [];
      if (mine.length === 1) window.openQrModal(mine[0].id);
      else if (mine.length > 1)
        openActionSheet(
          "Trả cho ai?",
          mine.map((s) => ({ label: `${s.to_name} · ${vnd(s.amount)}`, run: () => window.openQrModal(s.id) }))
        );
      else scrollToSettlements();
    } else if (act === "pairing") {
      clickById("btn-open-pairing");
    } else if (act === "collect") {
      openActionSheet("Thu tiền buổi này", [
        { label: "Gửi vào nhóm Zalo", sub: "Tin ngắn: bao nhiêu bạn đã trả + link trả tiền", run: () => clickById("btn-zalo-short") },
        { label: "Tin chi tiết", sub: "Từng khoản chi và từng lượt chuyển", run: () => clickById("btn-copy-zalo") },
        { label: "Xem ai chưa trả", sub: "Bấm \"Đã trả\" khi nhận tiền", run: scrollToSettlements },
      ]);
    } else if (act === "more") {
      openActionSheet("Thêm cho buổi này", [
        { label: "Thêm khoản chi", sub: "Tiền sân, cầu, nước…", run: () => document.querySelector(".quick-add-grid")?.scrollIntoView({ block: "center", behavior: "smooth" }) },
        state.group?.role === "owner" && { label: "Điểm danh QR tại sân", sub: "Mọi người quét mã, chọn tên — tự vào buổi", run: () => openCheckinModal(false) },
        { label: "Ảnh tổng kết buổi", sub: "Ảnh gửi nhóm Zalo", run: () => clickById("btn-share-image") },
        { label: "Nhật ký sửa tiền", sub: "Ai sửa gì, lúc nào — cả nhóm xem được", run: () => openMoneyLog("session") },
        { label: "Sửa buổi", sub: "Tên, ngày, ghi chú, giá khách", run: () => clickById("btn-edit-session") },
        { label: "Tạo buổi giống buổi này", run: () => clickById("btn-clone-session") },
      ]);
    }
  });
}

// ----- Bảng chọn dùng chung (bottom sheet) -----

let actionSheetRows = [];

function openActionSheet(title, rows) {
  actionSheetRows = rows.filter(Boolean);
  document.getElementById("action-sheet-title").textContent = title;
  document.getElementById("action-sheet-body").innerHTML = actionSheetRows
    .map(
      (r, i) => `
      <button type="button" class="row-link" data-sheet-row="${i}">
        <span><strong>${escapeHtml(r.label)}</strong>${r.sub ? `<small>${escapeHtml(r.sub)}</small>` : ""}</span>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
      </button>`
    )
    .join("");
  openModal("modal-action-sheet");
}

function bindActionSheetEvents() {
  document.getElementById("action-sheet-body")?.addEventListener("click", (e) => {
    const row = e.target.closest("[data-sheet-row]");
    if (!row) return;
    const item = actionSheetRows[Number(row.dataset.sheetRow)];
    closeModal("modal-action-sheet");
    if (item && typeof item.run === "function") item.run(); // same tap: copy still allowed on iPhone
  });
}

// ----- Đầu trang: tên nhóm, chuông, mời -----

function renderTopBar() {
  const has = Boolean(state.group);
  document.body.classList.toggle("has-group", has);
  const groupBtn = document.getElementById("btn-top-group");
  if (groupBtn) {
    groupBtn.classList.toggle("hidden", !has);
    document.getElementById("top-group-name").textContent = has ? state.group.name || "Nhóm" : "";
  }
  document.getElementById("btn-top-bell")?.classList.toggle("hidden", !has);
  document.getElementById("btn-top-invite")?.classList.toggle("hidden", !has);
  const count = bellItems().filter((it) => it.counts).length;
  const badge = document.getElementById("top-bell-count");
  if (badge) {
    badge.textContent = String(count);
    badge.classList.toggle("hidden", !count);
  }
  renderGroupSummary();
}

function bellItems() {
  const items = [];
  if (!state.group) return items;
  const joins = (state.joinRequests || []).length;
  if (state.group.role === "owner" && joins) {
    items.push({ counts: true, label: `${joins} máy xin vào nhóm`, sub: "Duyệt hoặc từ chối", run: () => openDevices().catch((err) => showToast(err.message)) });
  }
  const claims = state.current ? (state.current.settlements || []).filter((s) => !s.is_paid && s.claim) : [];
  if (claims.length) {
    const sid = state.current.session.id;
    items.push({
      counts: true,
      label: `${claims.length} bạn báo đã chuyển tiền`,
      sub: `${state.current.session.title || "Buổi gần nhất"} · bấm "Đã nhận" khi thấy tiền về`,
      run: () => openSession(sid).then(scrollToSettlements),
    });
  }
  (noticeState.list || []).forEach((n) => {
    items.push({
      counts: false,
      label: n.title,
      sub: n.body || "",
      run: () => {
        if (n.cta) runNoticeCta(n);
        else switchTab("session");
      },
    });
  });
  return items;
}

function openBell() {
  const items = bellItems();
  if (!items.length) {
    openActionSheet("Thông báo", [{ label: "Chưa có gì mới 🎉", sub: "Lời chúc theo dịp và việc cần làm sẽ hiện ở đây.", run: () => {} }]);
    return;
  }
  openActionSheet("Thông báo", items);
}

function renderGroupSummary() {
  const box = document.getElementById("group-summary");
  if (!box) return;
  if (!state.group) {
    box.classList.add("hidden");
    return;
  }
  const n = state.members.length;
  box.innerHTML = `
    <div class="group-summary-main">
      <strong>${escapeHtml(state.group.name || "Nhóm")}</strong>
      <span class="muted small">${n} thành viên · ${state.group.role === "owner" ? "bạn là chủ nhóm" : "thành viên"}${groupIsPro() ? " · ⭐ PRO" : ""}</span>
    </div>
    <div class="group-summary-actions">
      <button type="button" class="btn btn-primary" data-group-act="invite">Mời bạn</button>
      <button type="button" class="btn btn-secondary" data-group-act="switch">Đổi nhóm</button>
    </div>`;
  box.classList.remove("hidden");
}

function bindTopBarEvents() {
  document.getElementById("btn-top-group")?.addEventListener("click", () => {
    renderSavedGroupsModalList();
    openModal("modal-switch-group");
  });
  document.getElementById("btn-top-bell")?.addEventListener("click", openBell);
  document.getElementById("btn-top-invite")?.addEventListener("click", openShareSheet);
  document.getElementById("group-summary")?.addEventListener("click", (e) => {
    const act = e.target.closest("[data-group-act]")?.dataset.groupAct;
    if (act === "invite") openShareSheet();
    else if (act === "switch") {
      renderSavedGroupsModalList();
      openModal("modal-switch-group");
    }
  });
}

// ----- Trên sân: Trận đấu / Giải đấu -----

function setCourtSub(sub) {
  navState.courtSub = sub === "tour" ? "tour" : "match";
  document.querySelectorAll("[data-court-sub]").forEach((b) => b.setAttribute("aria-selected", b.dataset.courtSub === navState.courtSub ? "true" : "false"));
  document.getElementById("court-pane-match")?.classList.toggle("hidden", navState.courtSub !== "match");
  document.getElementById("court-pane-tour")?.classList.toggle("hidden", navState.courtSub !== "tour");
  document.body.classList.toggle("on-scoreboard", currentActiveTab === "scoreboard" && navState.courtSub === "match");
  renderTabPlaceholders();
}

// ----- Nhóm: Thành viên · Quỹ · Cầu · Cài đặt (14/12/2026) -----

const GROUP_SUBS = ["people", "money", "setup"];

function setGroupSub(sub, opts = {}) {
  navState.groupSub = GROUP_SUBS.includes(sub) ? sub : "people";
  // No group yet: there are no tabs, the join card and the "Khác" links show together.
  const all = !state.group;
  document
    .querySelectorAll("[data-group-sub]")
    .forEach((b) => b.setAttribute("aria-selected", b.dataset.groupSub === navState.groupSub ? "true" : "false"));
  GROUP_SUBS.forEach((s) => document.getElementById(`group-pane-${s}`)?.classList.toggle("hidden", !all && s !== navState.groupSub));
  if (opts.toTop) {
    // Scrolled down inside one tab: the next one starts at its top, right under the tab bar.
    const pane = document.getElementById(`group-pane-${navState.groupSub}`);
    const seg = document.querySelector(".group-seg");
    if (pane && seg) {
      const top = pane.getBoundingClientRect().top + window.scrollY - topbarHeight() - seg.offsetHeight - 12;
      if (window.scrollY > top) window.scrollTo({ top: Math.max(0, top), left: 0, behavior: "instant" });
    }
  }
}

// Open the Nhóm tab on the small tab that holds this card, then scroll to it.
function goToGroupCard(id, block = "start", delay = 120) {
  switchTab("members");
  const pane = document.getElementById(id)?.closest(".group-pane");
  setGroupSub(pane ? pane.id.replace("group-pane-", "") : "people");
  setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block }), delay);
}

// ----- Thanh mục con nổi (14/12/2026) -----
// ‹ Buổi chơi, Trận đấu / Giải đấu, các mục Khám phá và Nhóm dính ngay dưới đầu trang. Trên điện thoại
// kéo xuống thì thanh lùi đi cho rộng chỗ, kéo lên một đoạn là hiện lại: không phải kéo lên tận đầu mới thoát.

const subnavScroll = { y: 0, ticking: false };

function topbarHeight() {
  return Math.round(document.querySelector(".topbar")?.getBoundingClientRect().height || 0);
}

function setTopbarHeight() {
  const h = topbarHeight();
  if (h) document.documentElement.style.setProperty("--topbar-h", `${h}px`);
}

function resetSubnav() {
  subnavScroll.y = window.scrollY || 0;
  document.body.classList.remove("subnav-away");
  document.body.classList.toggle("page-scrolled", subnavScroll.y > 120);
}

function onSubnavScroll() {
  subnavScroll.ticking = false;
  if (document.body.classList.contains("modal-open")) return;
  const y = window.scrollY || 0;
  const dy = y - subnavScroll.y;
  document.body.classList.toggle("page-scrolled", y > 120);
  if (y < 140) {
    document.body.classList.remove("subnav-away");
    subnavScroll.y = y;
  } else if (dy > 10) {
    document.body.classList.add("subnav-away");
    subnavScroll.y = y;
  } else if (dy < -10) {
    document.body.classList.remove("subnav-away");
    subnavScroll.y = y;
  }
}

function scrollPageTop() {
  document.body.classList.remove("subnav-away");
  try {
    window.scrollTo({ top: 0, left: 0, behavior: "smooth" });
  } catch (_) {
    window.scrollTo(0, 0);
  }
}

function bindSubnav() {
  setTopbarHeight();
  const topbar = document.querySelector(".topbar");
  if (topbar && window.ResizeObserver) new ResizeObserver(setTopbarHeight).observe(topbar);
  window.addEventListener("resize", setTopbarHeight, { passive: true });
  window.addEventListener(
    "scroll",
    () => {
      if (subnavScroll.ticking) return;
      subnavScroll.ticking = true;
      requestAnimationFrame(onSubnavScroll);
    },
    { passive: true }
  );
  document.querySelectorAll("[data-group-sub]").forEach((b) => b.addEventListener("click", () => setGroupSub(b.dataset.groupSub, { toTop: true })));
}

// ----- Khám phá: Tìm kèo · Giải đấu · Bản tin · Ưu đãi -----

const discoverState = { news: null, newsLoading: false, tours: null, toursLoading: false };

function discoverSubs() {
  const features = (state.monetization && state.monetization.features) || {};
  return [
    { id: "keo", on: Boolean(features.open_discovery) }, // Tìm kèo cho người lạ (Đợt 5.5): off until the site owner switches it on
    { id: "giai", on: true },
    { id: "dua", on: Boolean(features.open_discovery) }, // Thi đua giữa các nhóm (Đợt 9), same switch as Tìm kèo
    { id: "tin", on: true },
    { id: "tuvan", on: advisorEnabled() },
    { id: "uu", on: !groupIsPro() },
  ].filter((s) => s.on).map((s) => s.id);
}

function setDiscoverSub(sub) {
  const subs = discoverSubs();
  const before = navState.discoverSub;
  navState.discoverSub = subs.includes(sub) ? sub : subs.includes("keo") ? "keo" : "tin";
  document.querySelectorAll("[data-discover]").forEach((b) => {
    b.classList.toggle("hidden", !subs.includes(b.dataset.discover));
    b.setAttribute("aria-selected", b.dataset.discover === navState.discoverSub ? "true" : "false");
  });
  // Video-app top tabs: the new section slides in from the side it lies on.
  const step = subs.indexOf(navState.discoverSub) - subs.indexOf(before);
  document.querySelectorAll(".discover-pane").forEach((p) => {
    const on = p.id === `discover-pane-${navState.discoverSub}`;
    p.classList.toggle("hidden", !on);
    p.classList.remove("pane-in-left", "pane-in-right");
    p.style.transform = "";
    p.style.opacity = "";
    if (on && before && before !== navState.discoverSub && subs.includes(before)) {
      void p.offsetWidth;
      p.classList.add(step > 0 ? "pane-in-right" : "pane-in-left");
    }
  });
  moveDiscoverInk();
  // Many sections on a narrow phone: keep the open one in the middle of the bar.
  const bar = document.querySelector(".discover-tabs");
  const active = bar?.querySelector(`[data-discover="${navState.discoverSub}"]`);
  if (bar && active && bar.scrollWidth > bar.clientWidth) {
    const left = active.offsetLeft - (bar.clientWidth - active.offsetWidth) / 2;
    bar.scrollTo({ left: Math.max(0, left), behavior: before ? "smooth" : "auto" });
  }
  if (navState.discoverSub === "keo") renderDiscoverKeo();
  if (navState.discoverSub === "giai") renderDiscoverTours();
  if (navState.discoverSub === "dua") renderDiscoverLeague();
  if (navState.discoverSub === "tin") renderDiscoverNews();
  if (navState.discoverSub === "tuvan") renderDiscoverAdvisor();
  if (navState.discoverSub === "uu") renderDiscoverDeals();
}

// The short bar under the open section (like the For You tab of a video app). `pull` is how
// far a swipe has gone towards the neighbouring section: -1 … 1.
function moveDiscoverInk(pull = 0) {
  const bar = document.querySelector(".discover-tabs");
  const ink = bar?.querySelector(".discover-ink");
  if (!ink) return;
  const tabs = [...bar.querySelectorAll("[data-discover]:not(.hidden)")];
  const i = tabs.findIndex((b) => b.dataset.discover === navState.discoverSub);
  if (i < 0 || !tabs[i].offsetWidth) {
    ink.style.opacity = "0";
    return;
  }
  const spot = (b) => ({ x: b.offsetLeft + b.offsetWidth / 2, w: Math.max(18, Math.min(28, b.offsetWidth * 0.42)) });
  const here = spot(tabs[i]);
  const there = tabs[i + Math.sign(pull)] ? spot(tabs[i + Math.sign(pull)]) : here;
  const t = Math.min(1, Math.abs(pull));
  const x = here.x + (there.x - here.x) * t;
  const w = here.w + (there.w - here.w) * t;
  ink.style.opacity = "1";
  ink.style.width = `${w}px`;
  ink.style.transform = `translateX(${x - w / 2}px)`;
  ink.classList.toggle("is-dragging", pull !== 0);
}

function renderDiscoverAdvisor() {
  const pane = document.getElementById("discover-pane-tuvan");
  if (!pane || pane.dataset.ready) return;
  pane.dataset.ready = "1";
  const card = (icon, tab, title, body, tint) => `
    <button type="button" class="advice-card advice-${tint}" data-open-advisor="discover" data-advisor-tab="${tab}">
      <span class="advice-bubble">${iconImg(icon, "ico-lg")}</span>
      <span class="advice-text"><strong>${title}</strong><small>${body}</small></span>
      <span class="advice-go" aria-hidden="true">›</span>
    </button>`;
  pane.innerHTML = `
    <p class="discover-note">Miễn phí, không cần vào nhóm. Trả lời vài câu là có gợi ý hợp tay, hợp túi tiền.</p>
    <div class="advice-list">
      ${card("racket", "racket", "Chọn vợt", "Theo trình độ, lối đánh, sức tay và ngân sách", "mint")}
      ${card("shoe", "gear", "Giày · Cước · Cầu", "Giày hợp bàn chân, cước và độ căng, loại cầu", "peach")}
      ${card("rulebook", "rules", "Luật cầu lông", "Giao cầu, sân và vạch, lỗi hay gặp, luật 3×15", "lilac")}
    </div>`;
}

function renderDiscover() {
  setDiscoverSub(navState.discoverSub);
  // The bar is only measurable once the tab is on screen.
  requestAnimationFrame(() => moveDiscoverInk());
}

// Feed card of Khám phá (15/12/2026): a pastel cover with a cute illustration, a chip for
// where it comes from, the title, two lines of text and one round button.
// tone: mint · sky · peach · lilac · sun · pink. icon: a name in static/img/icons.
function discoverCard({ kicker, title, body, label, attrs, icon = "", tone = "mint", date = "", fresh = false }) {
  return `
    <article class="card discover-card dc-${tone}">
      <div class="dc-cover">
        <div class="dc-meta">
          ${kicker ? `<span class="dc-kicker">${kicker}</span>` : ""}
          ${fresh ? `<span class="dc-new">Mới</span>` : ""}
        </div>
        ${date ? `<span class="dc-date">${date}</span>` : ""}
        <span class="dc-blob" aria-hidden="true"></span>
        <span class="dc-spark dc-spark-1" aria-hidden="true"></span>
        <span class="dc-spark dc-spark-2" aria-hidden="true"></span>
        ${icon ? `<img class="dc-art" src="/static/img/icons/${icon}.svg" alt="" aria-hidden="true" />` : ""}
      </div>
      <div class="dc-body">
        <h4>${title}</h4>
        ${body ? `<p>${body}</p>` : ""}
        ${label ? `<button type="button" class="dc-cta" ${attrs}><span>${label}</span><i aria-hidden="true">›</i></button>` : ""}
      </div>
    </article>`;
}

// Empty state with a picture instead of a dashed box of text.
function discoverEmpty(icon, title, text) {
  return `
    <div class="discover-empty dc-empty">
      <img src="/static/img/icons/${icon}.svg" alt="" aria-hidden="true" />
      <strong>${title}</strong>
      <span>${text}</span>
    </div>`;
}

// News cards: a picture and a colour from what the item leads to (news.json stays text only).
function newsLook(n) {
  const cta = n.cta || {};
  const arg = String(cta.arg || "");
  let icon = { feature: "megaphone", tip: "coach", rules: "rulebook" }[n.kind] || "megaphone";
  if (cta.action === "advisor") icon = arg === "rules" ? "rulebook" : arg === "gear" ? "shoe" : "racket";
  else if (cta.action === "recap") icon = "recap";
  else if (cta.action === "tab") {
    const tab = arg.split(":")[0];
    icon = { session: "bank", stats: "chart", scoreboard: "pairs", members: "piggy", discover: "gift" }[tab] || icon;
  }
  const tone = { feature: "mint", tip: "peach", rules: "lilac" }[n.kind] || "sky";
  return { icon, tone };
}

function newsIsFresh(date) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date || ""))) return false;
  const now = vnNowParts();
  const today = Date.UTC(now.year, now.month, now.day);
  const [y, m, d] = String(date).split("-").map(Number);
  const age = (today - Date.UTC(y, m - 1, d)) / 86400000;
  return age >= 0 && age <= 7;
}

function myOpenTourTokens() {
  try {
    const all = JSON.parse(localStorage.getItem(OPEN_TOUR_MINE_KEY) || "{}") || {};
    return Object.keys(all).filter((t) => /^[A-Za-z0-9_-]{6,40}$/.test(t) && (all[t] || []).length);
  } catch (_) {
    return [];
  }
}

async function loadDiscoverTours() {
  if (discoverState.toursLoading) return;
  discoverState.toursLoading = true;
  const tokens = myOpenTourTokens().slice(0, 10);
  const rows = await Promise.all(
    tokens.map((token) =>
      fetch(`/api/public/open-tours/${encodeURIComponent(token)}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => (d && d.title ? { token, tour: d } : null))
        .catch(() => null)
    )
  );
  discoverState.tours = rows.filter(Boolean);
  discoverState.toursLoading = false;
  if (navState.discoverSub === "giai") renderDiscoverTours();
}

function renderDiscoverTours() {
  const pane = document.getElementById("discover-pane-giai");
  if (!pane) return;
  if (discoverState.tours === null) {
    pane.innerHTML = `<p class="muted small discover-loading">Đang tải…</p>`;
    loadDiscoverTours();
    return;
  }
  const mine = discoverState.tours
    .map(({ token, tour }) =>
      discoverCard({
        kicker: "Bạn đã đăng ký",
        title: escapeHtml(tour.title || "Giải đấu"),
        body: escapeHtml([openTourWhen(tour), tour.venue].filter(Boolean).join(" · ")),
        label: "Xem lịch, nhánh đấu",
        attrs: `data-discover-tour="${escapeHtml(token)}"`,
        icon: "medal",
        tone: "sun",
      })
    )
    .join("");
  const ours = state.group && openTourState.groupId === state.group.id ? openTourState.list || [] : [];
  const ourRows = ours.length
    ? discoverCard({
        kicker: "Nhóm bạn tổ chức",
        title: `${ours.length} giải`,
        body: ours.map((t) => escapeHtml(t.title)).join(" · "),
        label: "Quản lý ở Trên sân",
        attrs: `data-go-court="tour"`,
        icon: "cup",
        tone: "sky",
      })
    : "";
  const host =
    state.group && state.group.role === "owner"
      ? discoverCard({
          kicker: "Ban tổ chức",
          title: "Tổ chức giải mở có lệ phí",
          body: "VĐV mọi CLB tự đăng ký qua link, lệ phí chuyển thẳng vào tài khoản ban tổ chức.",
          label: "Tạo giải",
          attrs: `data-discover-new-tour="1"`,
          icon: "whistle",
          tone: "pink",
        })
      : "";
  const empty =
    !mine && !ourRows
      ? discoverEmpty(
          "medal",
          "Chưa có giải nào ở đây",
          "Đăng ký một giải qua link ban tổ chức gửi, giải đó sẽ hiện ở mục này để xem lịch và trận tới."
        )
      : "";
  pane.innerHTML = mine + ourRows + empty + host;
}

async function loadDiscoverNews() {
  if (discoverState.newsLoading) return;
  discoverState.newsLoading = true;
  try {
    const res = await fetch("/api/news");
    const data = res.ok ? await res.json() : { items: [] };
    discoverState.news = Array.isArray(data.items) ? data.items : [];
  } catch (_) {
    discoverState.news = [];
  } finally {
    discoverState.newsLoading = false;
  }
  if (navState.discoverSub === "tin") renderDiscoverNews();
}

const NEWS_KICKERS = { feature: "SmashPay", tip: "Tư vấn cầu lông", rules: "Luật cầu lông" };

function renderDiscoverNews() {
  const pane = document.getElementById("discover-pane-tin");
  if (!pane) return;
  if (discoverState.news === null) {
    pane.innerHTML = `<p class="muted small discover-loading">Đang tải…</p>`;
    loadDiscoverNews();
    return;
  }
  const cards = [];
  if (state.group && (state.sessions || []).length) {
    const yearTime = [11, 0].includes(vnNowParts().month);
    cards.push(
      discoverCard({
        kicker: escapeHtml(state.group.name || "Nhóm của bạn"),
        title: yearTime ? `Nhìn lại ${recapYearKey()} của nhóm` : "Nhìn lại tháng này của nhóm",
        body: "Ai chăm nhất, cặp nào ăn ý, trận nào kịch tính nhất — kèm ảnh gửi Zalo.",
        label: "Xem thẻ",
        attrs: `data-news-recap="${yearTime ? "year" : "month"}"`,
        icon: "recap",
        tone: "sun",
      })
    );
  }
  discoverState.news.forEach((n, i) =>
    cards.push(
      discoverCard({
        kicker: escapeHtml(NEWS_KICKERS[n.kind] || "Tin"),
        date: n.date ? escapeHtml(shortDateVi(n.date)) : "",
        fresh: newsIsFresh(n.date),
        title: escapeHtml(n.title),
        body: escapeHtml(n.body || ""),
        label: n.cta ? escapeHtml(n.cta.label) : "",
        attrs: `data-news-cta="${i}"`,
        ...newsLook(n),
      })
    )
  );
  pane.innerHTML = cards.join("") || discoverEmpty("megaphone", "Chưa có bản tin", "Tính năng mới và mẹo cầu lông sẽ hiện ở đây.");
}

function runNewsCta(n) {
  const cta = n && n.cta;
  if (!cta) return;
  trackMonetizationEvent("discover_open", `news:${n.id}`);
  if (cta.action === "advisor") openAdvisor("news", cta.arg || "racket");
  else if (cta.action === "recap") openRecap(cta.arg || "month");
  else if (cta.action === "tab") {
    const [tab, sub] = String(cta.arg || "").split(":");
    switchTab(tab);
    if (tab === "scoreboard" && sub) setCourtSub(sub);
    if (tab === "discover" && sub) setDiscoverSub(sub);
    if (tab === "members" && sub) setGroupSub(sub);
  }
}

// ----- Thi đua giữa các nhóm (Đợt 9, công tắc features.open_discovery) -----
// Xếp theo độ chăm chơi, không theo Elo. Bảng chung chỉ có tên nhóm + số tổng.

const leagueState = { board: null, mine: null, month: "", groupId: -1, at: 0, loading: false, error: "", tracked: false };

function leagueMonthLabel(month) {
  const [y, m] = String(month || "").split("-");
  return y && m ? `tháng ${Number(m)}/${y}` : "";
}

function leagueMonths() {
  const now = new Date(Date.now() + 7 * 3600 * 1000); // giờ Việt Nam
  const out = [];
  for (let i = 0; i < 6; i += 1) {
    const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - i, 1));
    out.push(`${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`);
  }
  return out;
}

async function loadLeague() {
  if (leagueState.loading) return;
  leagueState.loading = true;
  leagueState.groupId = state.group ? state.group.id : 0;
  leagueState.at = Date.now();
  const q = leagueState.month ? `?month=${encodeURIComponent(leagueState.month)}` : "";
  try {
    const [board, mine] = await Promise.all([
      fetch(`/api/league${q}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error("league")))),
      state.group ? api(`/api/league/mine${q}`).catch(() => null) : Promise.resolve(null),
    ]);
    leagueState.board = board;
    leagueState.mine = mine;
    leagueState.error = "";
  } catch (_) {
    leagueState.error = "Chưa tải được bảng thi đua. Thử lại sau nhé.";
  }
  leagueState.loading = false;
  if (navState.discoverSub === "dua") renderDiscoverLeague();
}

function leagueMissingText(code, rules) {
  if (code === "sessions") return `Cần ít nhất ${rules.min_sessions} buổi có từ ${rules.min_players} người và có chi tiền`;
  if (code === "regulars") return `Cần ít nhất ${rules.min_regulars} thành viên cố định`;
  return `Cần ít nhất ${rules.min_transfers} lượt chuyển khoản đã tới hạn`;
}

function leagueBar(label, detail, part, max) {
  const pct = max ? Math.max(0, Math.min(100, Math.round((100 * part) / max))) : 0;
  return `
    <div class="league-metric">
      <div class="league-metric-top"><span>${label}</span><small>${detail}</small><strong>${String(part).replace(".", ",")}<small>/${max}</small></strong></div>
      <div class="league-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${max}" aria-valuenow="${part}"><i style="width:${pct}%"></i></div>
    </div>`;
}

function leagueMineHtml(mine, board) {
  if (!mine) {
    return discoverCard({
      kicker: "Nhóm của bạn",
      title: "Vào nhóm để xem nhóm mình đứng thứ mấy",
      body: "Điểm tính từ số buổi chơi, người đi đều và trả tiền đúng hạn.",
      label: "Vào hoặc tạo nhóm",
      attrs: `data-league-gate="1"`,
      icon: "cup",
      tone: "sun",
    });
  }
  const s = mine.stats || {};
  const rules = mine.rules || board.rules || {};
  const w = rules.weights || { sessions: 40, regular: 30, on_time: 30 };
  const parts = s.parts || {};
  const scoreLine = s.ranked
    ? `<span class="league-score">${String(s.score).replace(".", ",")}<small> điểm</small></span>`
    : `<span class="league-score league-score-none">Chưa xếp</span>`;
  let place = "";
  if (s.ranked && mine.rank) place = `<p class="league-place">Hạng <strong>${mine.rank}</strong>/${mine.board_size} trên bảng chung ${leagueMonthLabel(mine.month)}</p>`;
  else if (s.ranked && mine.would_rank) place = `<p class="league-place">Nếu lên bảng: khoảng hạng <strong>${mine.would_rank}</strong>/${mine.board_size}. <small class="muted">Chỉ nhóm bạn thấy dòng này.</small></p>`;
  const missing = (s.missing || []).length
    ? `<ul class="league-missing">${s.missing.map((m) => `<li>${leagueMissingText(m, rules)}</li>`).join("")}</ul>
       <p class="muted small">Thiếu dữ liệu thì app không xếp hạng, không đoán.</p>`
    : "";
  let join = "";
  if (mine.can_join) {
    join = mine.joined
      ? `<div class="league-join on"><p>✅ Nhóm đang có tên trên bảng chung.</p><button type="button" class="btn btn-secondary btn-sm" data-league-join="0">Rời bảng chung</button></div>`
      : `<div class="league-join"><p>Bảng chung chỉ hiện <strong>tên nhóm và số tổng</strong> (buổi, % đi đều, % trả đúng hạn), không có tên ai. Rời bảng lúc nào cũng được.</p>
         <button type="button" class="btn btn-primary btn-sm" data-league-join="1">Cho nhóm lên bảng chung</button></div>`;
  } else if (!mine.joined) {
    join = `<p class="muted small">Nhóm chưa lên bảng chung. Chủ nhóm bấm ở đây để tham gia.</p>`;
  }
  const history = (mine.awards || []).length
    ? `<p class="league-history">${iconImg("tube", "ico")} Đã nhận: ${mine.awards
        .map((a) => `${leagueMonthLabel(a.month)} hạng ${a.rank} · +${a.points} quả`)
        .join(" · ")}</p>`
    : "";
  return `
    <div class="card league-mine">
      <div class="league-mine-head">
        <div><p class="discover-kicker">Nhóm của bạn</p><h4>${escapeHtml(mine.name || "Nhóm")}</h4></div>
        ${scoreLine}
      </div>
      ${place}
      ${leagueBar("Buổi chơi", `${s.sessions || 0}/${s.session_cap || 12} buổi`, parts.sessions || 0, w.sessions)}
      ${leagueBar("Đi đều", `${s.keen || 0}/${s.regulars || 0} người`, parts.regular || 0, w.regular)}
      ${leagueBar("Trả đúng hạn", `${s.on_time || 0}/${s.due || 0} lượt`, parts.on_time || 0, w.on_time)}
      ${missing}
      ${join}
      ${history}
    </div>`;
}

function leagueRowsHtml(board, mineKey) {
  const rules = board.rules || {};
  const awards = rules.awards || {};
  const label = leagueMonthLabel(board.month);
  if (!board.rows || !board.rows.length) {
    return `<div class="card league-empty">${iconImg("cup", "ico-lg")}<p>Chưa có nhóm nào lên bảng ${label}.<br />Nhóm đầu tiên sẽ đứng hạng 1!</p></div>`;
  }
  const rows = board.rows
    .map((r) => {
      const prize = board.awards_ready && awards[r.rank] && board.month >= rules.awards_from ? `<span class="league-prize">+${awards[r.rank]} quả</span>` : "";
      const facts = [`${r.sessions} buổi`, r.keen_pct != null ? `${r.keen_pct}% đi đều` : "", r.on_time_pct != null ? `${r.on_time_pct}% trả đúng hạn` : ""]
        .filter(Boolean)
        .join(" · ");
      return `
        <li class="league-row${r.key === mineKey ? " is-mine" : ""}${r.rank <= 3 ? ` top-${r.rank}` : ""}">
          <span class="league-rank">${r.rank}</span>
          <span class="league-name"><strong>${escapeHtml(r.name)}</strong><small>${facts}</small></span>
          <span class="league-row-score">${String(r.score).replace(".", ",")}${prize}</span>
        </li>`;
    })
    .join("");
  let note = "";
  if (board.month < rules.awards_from) note = `Thưởng tích cầu bắt đầu từ ${leagueMonthLabel(rules.awards_from)}.`;
  else if (!board.awards_ready) note = `Thưởng tích cầu khi bảng có từ ${rules.min_board} nhóm (hiện có ${board.groups}).`;
  else if (!board.final) note = `Chốt thưởng ngày ${formatDateVi(board.closes_on)}, sau khi các lượt chuyển cuối tháng tới hạn.`;
  return `
    <div class="card league-board">
      <ol class="league-list">${rows}</ol>
      ${note ? `<p class="muted small">${note}</p>` : ""}
    </div>`;
}

function renderDiscoverLeague() {
  const pane = document.getElementById("discover-pane-dua");
  if (!pane) return;
  const gid = state.group ? state.group.id : 0;
  const stale = !leagueState.board || leagueState.groupId !== gid || Date.now() - leagueState.at > 120000;
  if (stale && !leagueState.loading) loadLeague();
  if (!leagueState.board || leagueState.groupId !== gid) {
    pane.innerHTML = leagueState.error ? `<p class="discover-empty">${leagueState.error}</p>` : `<p class="muted small discover-loading">Đang tải…</p>`;
    return;
  }
  if (!leagueState.tracked) {
    leagueState.tracked = true;
    trackMonetizationEvent("league_open", gid ? "group" : "guest");
  }
  const board = leagueState.board;
  const mine = leagueState.mine;
  const rules = board.rules || {};
  const awards = rules.awards || {};
  const months = leagueMonths()
    .map((m) => `<option value="${m}"${m === board.month ? " selected" : ""}>${m === leagueMonths()[0] ? "Tháng này" : leagueMonthLabel(m)}</option>`)
    .join("");
  const winners = (board.last_winners || []).length
    ? `<p class="league-winners">${iconImg("medal", "ico")} ${leagueMonthLabel(board.last_month)}: ${board.last_winners
        .map((w) => `${w.rank}. ${escapeHtml(w.name)} (+${w.points} quả)`)
        .join(" · ")}</p>`
    : "";
  const w = rules.weights || {};
  pane.innerHTML = `
    <div class="card league-head">
      <div class="league-head-top">
        ${iconImg("cup", "ico-lg")}
        <div>
          <h4>Nhóm chăm nhất ${leagueMonthLabel(board.month)}</h4>
          <p class="muted small">Xếp theo độ chăm chơi, không theo trình. Bảng làm mới ngày 1 mỗi tháng.</p>
        </div>
      </div>
      <label class="league-month">Xem <select data-league-month="1">${months}</select></label>
      ${winners}
    </div>
    ${leagueMineHtml(mine, board)}
    ${leagueRowsHtml(board, mine ? mine.key : "")}
    <details class="card league-rules">
      <summary>Cách tính điểm</summary>
      <ul>
        <li><strong>Buổi chơi (${w.sessions} điểm):</strong> buổi có từ ${rules.min_players} người và có chi tiền, mỗi ngày 1 buổi, tối đa ${rules.week_cap} buổi/tuần, đủ ${rules.session_cap} buổi là đủ điểm.</li>
        <li><strong>Đi đều (${w.regular} điểm):</strong> tỉ lệ thành viên cố định đi ít nhất nửa số buổi (tính từ lúc vào nhóm). Tính theo tỉ lệ nên nhóm nhỏ không thua nhóm đông.</li>
        <li><strong>Trả đúng hạn (${w.on_time} điểm):</strong> tỉ lệ lượt chuyển khoản được đánh dấu đã trả trong ${rules.on_time_days} ngày sau buổi.</li>
        <li><strong>Thưởng:</strong> hạng 1, 2, 3 được ${awards["1"]}, ${awards["2"]}, ${awards["3"]} quả tích cầu khi bảng có từ ${rules.min_board} nhóm.</li>
        <li>Không dùng Elo: điểm trình chỉ so người trong cùng nhóm. Bảng chung không có tên người, chỉ tên nhóm và số tổng.</li>
      </ul>
    </details>`;
}

function handleLeagueClick(e) {
  const join = e.target.closest("[data-league-join]");
  if (join) {
    const on = join.dataset.leagueJoin === "1";
    join.disabled = true;
    api("/api/league/join", { method: "PUT", body: JSON.stringify({ on }) })
      .then(() => {
        showToast(on ? "🏅 Nhóm đã lên bảng thi đua!" : "Đã rời bảng chung. Nhóm vẫn xem được điểm của mình.");
        leagueState.at = 0;
        loadLeague();
      })
      .catch((err) => {
        join.disabled = false;
        showToast(err.message || "Chưa lưu được.");
      });
    return true;
  }
  if (e.target.closest("[data-league-gate]")) {
    openGroupGate(true);
    return true;
  }
  return false;
}

function handleLeagueMonthChange(e) {
  const select = e.target.closest("[data-league-month]");
  if (!select) return;
  leagueState.month = select.value === leagueMonths()[0] ? "" : select.value;
  leagueState.board = null;
  loadLeague();
  renderDiscoverLeague();
}

function renderDiscoverDeals() {
  const shelf = document.getElementById("monetization-shelf");
  const empty = document.getElementById("discover-uu-empty");
  if (empty) empty.classList.toggle("hidden", Boolean(shelf && !shelf.classList.contains("hidden")));
  if (typeof refreshAffiliateCarousel === "function") refreshAffiliateCarousel();
}

function bindDiscoverEvents() {
  const tab = document.getElementById("tab-discover");
  if (!tab) return;
  tab.addEventListener("click", (e) => {
    const subBtn = e.target.closest("[data-discover]");
    if (subBtn) {
      setDiscoverSub(subBtn.dataset.discover);
      return;
    }
    const tourBtn = e.target.closest("[data-discover-tour]");
    if (tourBtn) {
      openPublicOpenTour(tourBtn.dataset.discoverTour);
      return;
    }
    if (handleLeagueClick(e)) return;
    if (e.target.closest("[data-go-court]")) {
      switchTab("scoreboard");
      setCourtSub("tour");
      return;
    }
    if (e.target.closest("[data-discover-new-tour]")) {
      switchTab("scoreboard");
      setCourtSub("tour");
      clickById("btn-open-tour-new");
      return;
    }
    const recapBtn = e.target.closest("[data-news-recap]");
    if (recapBtn) {
      openRecap(recapBtn.dataset.newsRecap);
      return;
    }
    const newsBtn = e.target.closest("[data-news-cta]");
    if (newsBtn) runNewsCta((discoverState.news || [])[Number(newsBtn.dataset.newsCta)]);
  });
  tab.addEventListener("change", handleLeagueMonthChange);
  // Swipe left / right between the sections, like the top tabs of a video app: the bar and
  // the section follow the finger, then settle on the neighbour or spring back.
  const openPane = () => document.getElementById(`discover-pane-${navState.discoverSub}`);
  const springBack = () => {
    const pane = openPane();
    if (!pane) return;
    pane.style.transition = "transform 0.25s ease, opacity 0.25s ease";
    pane.style.transform = "";
    pane.style.opacity = "";
    setTimeout(() => (pane.style.transition = ""), 260);
    moveDiscoverInk();
  };
  tab.addEventListener(
    "touchstart",
    (e) => {
      const t = e.touches[0];
      const busy = e.target.closest(".aff-carousel, input, textarea, select, .discover-tabs, .ot-bracket, .table-wrap");
      navState.touchX = busy ? null : t.clientX;
      navState.touchY = t.clientY;
      navState.swiping = false;
    },
    { passive: true }
  );
  tab.addEventListener(
    "touchmove",
    (e) => {
      if (navState.touchX === null) return;
      const t = e.touches[0];
      const dx = t.clientX - navState.touchX;
      const dy = t.clientY - navState.touchY;
      if (!navState.swiping && (Math.abs(dx) < 12 || Math.abs(dx) < Math.abs(dy) * 1.2)) return;
      navState.swiping = true;
      const subs = discoverSubs();
      const i = subs.indexOf(navState.discoverSub);
      const edge = (dx > 0 && i === 0) || (dx < 0 && i === subs.length - 1);
      const width = tab.offsetWidth || 360;
      const pull = Math.max(-1, Math.min(1, -dx / width)) * (edge ? 0.25 : 1);
      moveDiscoverInk(pull);
      const pane = openPane();
      if (pane) {
        pane.style.transform = `translateX(${dx * (edge ? 0.15 : 0.45)}px)`;
        pane.style.opacity = String(1 - Math.min(0.35, Math.abs(pull) * 0.6));
      }
    },
    { passive: true }
  );
  tab.addEventListener(
    "touchend",
    (e) => {
      if (navState.touchX === null) return;
      const t = e.changedTouches[0];
      const dx = t.clientX - navState.touchX;
      const dy = t.clientY - navState.touchY;
      navState.touchX = null;
      const swiped = navState.swiping;
      navState.swiping = false;
      if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.5) {
        if (swiped) springBack();
        return;
      }
      const subs = discoverSubs();
      const i = subs.indexOf(navState.discoverSub) + (dx < 0 ? 1 : -1);
      if (i >= 0 && i < subs.length) setDiscoverSub(subs[i]);
      else springBack();
    },
    { passive: true }
  );
  tab.addEventListener("touchcancel", () => {
    if (navState.swiping) springBack();
    navState.touchX = null;
    navState.swiping = false;
  });
  window.addEventListener("resize", () => moveDiscoverInk());
}

function bindNavEvents() {
  document.getElementById("btn-session-back")?.addEventListener("click", showSessionHome);
  document.getElementById("fab-new-session")?.addEventListener("click", () => openNewSessionModal());
  document.querySelectorAll("[data-court-sub]").forEach((b) => b.addEventListener("click", () => setCourtSub(b.dataset.courtSub)));
  bindSubnav();
  document.querySelectorAll("[data-go-discover]").forEach((b) =>
    b.addEventListener("click", () => {
      switchTab("discover");
      setDiscoverSub(b.dataset.goDiscover);
    })
  );
  bindMeTodoEvents();
  bindSessionActbarEvents();
  bindActionSheetEvents();
  bindTopBarEvents();
  bindDiscoverEvents();
}

function closeAllCustomSelects() {
  document.querySelectorAll(".custom-select-menu").forEach((m) => m.classList.add("hidden"));
  document.querySelectorAll(".custom-select-trigger").forEach((t) => {
    t.classList.remove("active");
    t.setAttribute("aria-expanded", "false");
  });
}

function setupCustomSelectEvents() {
  const bankTrigger = document.getElementById("custom-select-bank-trigger");
  const bankMenu = document.getElementById("custom-select-bank-menu");
  const bankSearch = document.getElementById("bank-search-input");

  if (bankTrigger && bankMenu) {
    bankTrigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const isClosed = bankMenu.classList.contains("hidden");
      closeAllCustomSelects();
      if (isClosed) {
        bankMenu.classList.remove("hidden");
        bankTrigger.classList.add("active");
        bankTrigger.setAttribute("aria-expanded", "true");
        if (bankSearch) {
          bankSearch.value = "";
          renderCustomBankOptions("");
          setTimeout(() => bankSearch.focus(), 60);
        }
      }
    });

    if (bankSearch) {
      bankSearch.addEventListener("input", (e) => {
        renderCustomBankOptions(e.target.value);
      });
      bankSearch.addEventListener("click", (e) => e.stopPropagation());
    }
  }

  const payerTrigger = document.getElementById("custom-select-payer-trigger");
  const payerMenu = document.getElementById("custom-select-payer-menu");

  if (payerTrigger && payerMenu) {
    payerTrigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const isClosed = payerMenu.classList.contains("hidden");
      closeAllCustomSelects();
      if (isClosed) {
        payerMenu.classList.remove("hidden");
        payerTrigger.classList.add("active");
        payerTrigger.setAttribute("aria-expanded", "true");
      }
    });
  }

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".custom-select")) {
      closeAllCustomSelects();
    }
  });
}

// ---------- Data Loading ----------

async function initApp() {
  registerServiceWorker();
  renderInstallCard();
  populateBankSelect();
  setupCustomSelectEvents();
  bindEvents();
  bindGroupEvents();
  bindMonetizationEvents();
  bindLoginEvents();
  initScoreboard();
  renderTabPlaceholders();
  loadMonetizationConfig();
  loadLoginState().then(handleLoginReturn);
  checkAdminStatsHash();
  checkAdvisorHash();
  captureReferralFromUrl();
  const signupToken = new URLSearchParams(window.location.search).get("dk");
  if (signupToken) openPublicSignup(signupToken);
  const tourToken = new URLSearchParams(window.location.search).get("giai");
  if (tourToken) openPublicOpenTour(tourToken);
  const refToken = new URLSearchParams(window.location.search).get("trongtai");
  if (refToken) openRefereePage(refToken);
  const fundToken = new URLSearchParams(window.location.search).get("quy");
  if (fundToken) openPublicFund(fundToken);
  const payToken = new URLSearchParams(window.location.search).get("tra");
  if (payToken) openPublicPay(payToken);
  const checkinToken = new URLSearchParams(window.location.search).get("diemdanh");
  if (checkinToken) openPublicCheckin(checkinToken);
  const joinCode = new URLSearchParams(window.location.search).get("join");
  if (joinCode) {
    await enterWithJoinCode(joinCode);
    return;
  }
  if (groupToken()) {
    try {
      await enterGroup();
      openTurnFromPush();
      return;
    } catch (_) {}
  }
  if (localStorage.getItem(JOIN_CLAIM_KEY)) {
    await openGroupGate();
    beginJoinWait(localStorage.getItem(JOIN_CLAIM_KEY), "nhóm", "bạn");
    return;
  }
  await openGroupGate();
}

async function loadMembers() {
  const all = await api("/api/members?include_inactive=true");
  state.members = all.filter((m) => Number(m.is_active) === 1);
  state.hiddenMembers = all.filter((m) => Number(m.is_active) !== 1);
  renderMembers();
  renderGroupSummary();
  renderSessionHome();
  if (rankingState.data) renderRanking();
}

async function loadSessions() {
  state.sessions = await api("/api/sessions");
  renderHistory();
  renderSessionHome();
  if (currentActiveTab === "session") loadDebts();
}

async function openSession(sessionId) {
  state.current = await api(`/api/sessions/${sessionId}`);
  const url = new URL(window.location.href);
  url.searchParams.set("session", sessionId);
  window.history.replaceState({}, "", url.pathname + url.search);
  navState.sessionView = "detail";
  tabScrollPositions["session:detail"] = 0;
  renderCurrentSession();
  switchTab("session");
  setSessionView("detail");
}

// Load a session for the home cards (host to-dos) without leaving the home screen.
async function loadSessionQuietly(sessionId) {
  state.current = await api(`/api/sessions/${sessionId}`);
  renderCurrentSession();
}

// ---------- Mini tournament (Giải mini) ----------

const tournamentState = {
  data: null,
  groupId: null,
  loading: false,
  busy: false,
  editing: new Set(),
  showFinishedId: null, // a just-finished tournament stays on screen until "Tạo giải mới"
  form: null, // { title, mode, format, members:Set, points, with_final, third_place, save_elo }
  koSelected: null, // knockout: match number open in the editor under the bracket
};

function tournamentForm() {
  if (!tournamentState.form) {
    const pairing = typeof readPairing === "function" ? readPairing() : { present: [] };
    const present = (pairing.present || []).length
      ? pairing.present
      : (state.members || []).filter((m) => m.is_regular).map((m) => Number(m.id));
    tournamentState.form = {
      title: "",
      mode: "doubles",
      format: "round_robin",
      members: new Set(present.map(Number)),
      points: 21,
      with_final: true,
      third_place: true,
      save_elo: true,
    };
  }
  const known = new Set((state.members || []).map((m) => Number(m.id)));
  tournamentState.form.members = new Set([...tournamentState.form.members].filter((id) => known.has(id)));
  return tournamentState.form;
}

async function openTournamentModal() {
  if (!state.group) return openGroupGate(true);
  tournamentState.editing.clear();
  tournamentState.koSelected = null; // knockout: open on the next match to play
  document.getElementById("tournament-body").innerHTML = `<p class="muted small">Đang tải giải…</p>`;
  openModal("modal-tournament");
  trackMonetizationEvent("tournament_open", "scoreboard");
  await loadTournament();
}

async function loadTournament() {
  if (!state.group) return;
  const groupId = state.group.id;
  try {
    const data = await api("/api/tournaments");
    if (!state.group || state.group.id !== groupId) return;
    tournamentState.data = data;
    tournamentState.groupId = groupId;
  } catch (err) {
    document.getElementById("tournament-body").innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  renderTournament();
}

const KO_MAX_TEAMS = 16;

function koRoundNames(teams) {
  let size = 2;
  while (size < teams) size *= 2;
  const names = [];
  for (let left = size; left >= 2; left /= 2) {
    names.push(left === 2 ? "Chung kết" : left === 4 ? "Bán kết" : left === 8 ? "Tứ kết" : `Vòng 1/${left / 2}`);
  }
  return { size, names };
}

function tournamentPreview(form) {
  const count = form.members.size;
  const perTeam = form.mode === "doubles" ? 2 : 1;
  if (form.mode === "doubles" && count % 2) return { ok: false, text: `Đang chọn ${count} người — đánh đôi cần số người chẵn.` };
  const teams = Math.floor(count / perTeam);
  if (teams < 3) return { ok: false, text: `Cần ít nhất 3 đội (${3 * perTeam} người).` };
  if (form.format === "knockout") {
    if (teams > KO_MAX_TEAMS) return { ok: false, text: `Loại trực tiếp tối đa ${KO_MAX_TEAMS} đội — đang ${teams} đội.` };
    const { size, names } = koRoundNames(teams);
    const byes = size - teams;
    const third = form.third_place && teams >= 4;
    return {
      ok: true,
      text: `${count} người → ${teams} đội: ${names.join(" → ")} · ${teams - 1} trận${third ? " + tranh hạng ba" : ""}.${
        byes ? ` ${byes} đội mạnh nhất (theo Elo) được miễn vòng đầu.` : ""
      }${form.mode === "doubles" ? " Đội được ghép cân sức (mạnh + yếu)." : ""}`,
    };
  }
  if (teams > 10) return { ok: false, text: `Vòng tròn tối đa 10 đội — đang ${teams} đội. Chọn “Loại trực tiếp” nhé.` };
  const games = (teams * (teams - 1)) / 2;
  return {
    ok: true,
    text: `${count} người → ${teams} đội, ${games} trận vòng tròn${form.with_final ? " + chung kết" : ""}. ${
      form.mode === "doubles" ? "Đội được ghép cân sức theo điểm Elo (mạnh + yếu)." : ""
    }`,
  };
}

function renderTournamentSetup() {
  const form = tournamentForm();
  const preview = tournamentPreview(form);
  const recent = tournamentState.data?.recent || [];
  const chip = (attr, value, label, on) =>
    `<button type="button" class="advisor-chip ${on ? "active" : ""}" ${attr}="${value}" aria-pressed="${on}">${label}</button>`;
  return `
    <p class="muted small tournament-intro">Chọn người chơi — app ghép đội cân sức, xếp lịch, tính bảng xếp hạng hoặc nhánh đấu. Mọi máy trong nhóm cùng nhập tỷ số được.</p>
    <div class="tour-format" role="group" aria-label="Thể thức">
      <button type="button" class="tour-format-opt ${form.format !== "knockout" ? "active" : ""}" data-tour-format="round_robin" aria-pressed="${form.format !== "knockout"}">
        <strong>Vòng tròn</strong><small>Ai cũng gặp nhau, xếp hạng theo số trận thắng · 3–10 đội</small>
      </button>
      <button type="button" class="tour-format-opt ${form.format === "knockout" ? "active" : ""}" data-tour-format="knockout" aria-pressed="${form.format === "knockout"}">
        <strong>Loại trực tiếp</strong><small>Thua là dừng, nhanh gọn cho nhóm đông · 3–${KO_MAX_TEAMS} đội</small>
      </button>
    </div>
    <div class="form-group">
      <label for="input-tournament-title">Tên giải</label>
      <input type="text" id="input-tournament-title" maxlength="80" placeholder="VD: Giải mini cuối năm" value="${escapeHtml(form.title)}" />
    </div>
    <div class="tournament-options">
      <div role="group" aria-label="Kiểu đánh">${chip("data-tour-mode", "doubles", "Đánh đôi", form.mode === "doubles")}${chip("data-tour-mode", "singles", "Đánh đơn", form.mode === "singles")}</div>
      <div role="group" aria-label="Số điểm mỗi trận">${[11, 15, 21].map((p) => chip("data-tour-points", p, `${p} điểm`, form.points === p)).join("")}</div>
    </div>
    <div class="label-row"><label>Người tham gia (${form.members.size})</label></div>
    <div class="chip-container tournament-chips">${
      (state.members || [])
        .map((m) => {
          const on = form.members.has(Number(m.id));
          return `<button type="button" class="chip ${on ? "selected" : ""}" data-tour-member="${m.id}" aria-pressed="${on}">${escapeHtml(m.name)}</button>`;
        })
        .join("") || `<span class="muted small">Nhóm chưa có thành viên.</span>`
    }</div>
    ${
      form.format === "knockout"
        ? `<label class="checkbox-inline"><input type="checkbox" data-tour-flag="third_place" ${form.third_place ? "checked" : ""} /> <span>Có trận tranh hạng ba (2 đội thua bán kết)</span></label>`
        : `<label class="checkbox-inline"><input type="checkbox" data-tour-flag="with_final" ${form.with_final ? "checked" : ""} /> <span>Có trận chung kết (nhất bảng gặp nhì bảng)</span></label>`
    }
    <label class="checkbox-inline"><input type="checkbox" data-tour-flag="save_elo" ${form.save_elo ? "checked" : ""} /> <span>Tính kết quả vào điểm Elo của nhóm</span></label>
    <p class="tournament-preview ${preview.ok ? "" : "is-warn"}">${escapeHtml(preview.text)}</p>
    <button type="button" class="btn btn-primary" data-tour-create ${preview.ok ? "" : "disabled"}>Tạo lịch thi đấu</button>
    ${
      recent.length
        ? `<h4 class="tournament-sub">Giải đã xong</h4><ul class="tournament-recent">${recent
            .map(
              (t) =>
                `<li><strong>${escapeHtml(t.title)}</strong><span>${t.champion ? `🏆 ${escapeHtml(t.champion.name)}` : "Chưa có vô địch"}</span></li>`
            )
            .join("")}</ul>`
        : ""
    }`;
}

function tournamentMatchHtml(t, m) {
  const scored = m.score_a !== null && m.score_b !== null;
  const editing = t.status === "open" && (!scored || tournamentState.editing.has(m.no));
  const aWin = scored && m.score_a > m.score_b;
  const bWin = scored && m.score_b > m.score_a;
  if (editing) {
    return `
      <li class="tour-match is-editing" data-tour-match="${m.no}">
        <span class="tour-team">${escapeHtml(m.a_name)}</span>
        <span class="tour-score-inputs">
          <input type="number" min="0" max="60" inputmode="numeric" aria-label="Điểm ${escapeHtml(m.a_name)}" value="${scored ? m.score_a : ""}" data-tour-score="a" />
          <span>–</span>
          <input type="number" min="0" max="60" inputmode="numeric" aria-label="Điểm ${escapeHtml(m.b_name)}" value="${scored ? m.score_b : ""}" data-tour-score="b" />
        </span>
        <span class="tour-team tour-team-b">${escapeHtml(m.b_name)}</span>
        <span class="tour-actions">
          <button type="button" class="btn btn-primary btn-xs" data-tour-save="${m.no}">Lưu</button>
          ${
            scored
              ? `<button type="button" class="btn btn-ghost btn-xs" data-tour-clear="${m.no}">Xóa tỷ số</button>`
              : `<button type="button" class="btn btn-secondary btn-xs" data-tour-play="${m.no}" title="Mở Bảng điểm cho trận này, đánh xong tỷ số tự vào giải">Đánh trên Bảng điểm</button>`
          }
        </span>
      </li>`;
  }
  return `
    <li class="tour-match ${scored ? "is-done" : ""}">
      <span class="tour-team ${aWin ? "is-win" : ""}">${escapeHtml(m.a_name)}</span>
      <span class="tour-score">${scored ? `${m.score_a} – ${m.score_b}` : "–"}</span>
      <span class="tour-team tour-team-b ${bWin ? "is-win" : ""}">${escapeHtml(m.b_name)}</span>
      <span class="tour-actions">${t.status === "open" ? `<button type="button" class="btn btn-ghost btn-xs" data-tour-edit="${m.no}">Sửa</button>` : ""}</span>
    </li>`;
}

function koPickMatch(t, selectedNo = tournamentState.koSelected) {
  const byNo = new Map(t.matches.map((m) => [m.no, m]));
  if (selectedNo && byNo.has(selectedNo)) return byNo.get(selectedNo);
  const ready = (m) => m.a !== null && m.b !== null;
  const order = [...t.matches].sort((x, y) => x.round - y.round || x.no - y.no);
  return order.find((m) => ready(m) && m.score_a === null) || t.matches.find((m) => m.stage === "final") || t.matches[0];
}

function koCardHtml(t, m, selectedNo) {
  const scored = m.score_a !== null && m.score_b !== null;
  const side = (key) => {
    const name = m[`${key}_name`];
    const score = m[`score_${key}`];
    const other = m[`score_${key === "a" ? "b" : "a"}`];
    const cls = !name ? "is-tbd" : scored ? (score > other ? "is-win" : "is-lose") : "";
    return `<span class="ko-team ${cls}"><span class="ko-name">${escapeHtml(name || m[`${key}_hint`] || "Chờ xác định")}</span>${
      scored ? `<b class="ko-score">${score}</b>` : ""
    }</span>`;
  };
  const ready = m.a !== null && m.b !== null;
  const live = ready && !scored && m.called_court;
  return `<button type="button" class="ko-match${scored ? " is-done" : ""}${ready && !scored ? " is-ready" : ""}${live ? " is-live" : ""}${
    m.no === selectedNo ? " is-selected" : ""
  }" data-ko-select="${m.no}" aria-pressed="${m.no === selectedNo}">
      <span class="ko-no">Trận ${m.no}${
        live ? ` · <b class="ko-live">Đang đánh S${m.called_court}</b>` : m.court ? ` · ${escapeHtml(m.time || `L${m.turn + 1}`)} · S${m.court}` : ""
      }${ready && !scored && !live ? ` <i>chưa đánh</i>` : ""}</span>
      ${side("a")}${side("b")}
    </button>`;
}

function renderKnockoutBracket(t, selectedNo = tournamentState.koSelected) {
  const rounds = t.rounds || 1;
  const size = 2 ** rounds;
  const selected = selectedNo === 0 ? null : koPickMatch(t, selectedNo);
  const bracket = t.matches.filter((m) => m.stage !== "third");
  const third = t.matches.find((m) => m.stage === "third");
  const byRound = new Map();
  bracket.forEach((m) => {
    if (!byRound.has(m.round)) byRound.set(m.round, new Map());
    byRound.get(m.round).set(m.slot, m);
  });
  const cols = [];
  for (let r = 1; r <= rounds; r += 1) {
    const slots = size >> r;
    const cells = [];
    let name = "";
    for (let s = 0; s < slots; s += 1) {
      const m = byRound.get(r)?.get(s);
      if (m) {
        name = m.round_name;
        cells.push(koCardHtml(t, m, selected?.no));
      } else if (r === 1) {
        // A bye: that team starts in round 2.
        const next = byRound.get(2)?.get(Math.floor(s / 2));
        const side = s % 2 === 0 ? "a" : "b";
        const who = next ? next[`${side}_name`] : "";
        const hint = next && !who ? next[`${side}_hint`] : "";
        cells.push(
          `<div class="ko-bye"><span class="ko-name${who ? "" : " is-tbd"}">${escapeHtml(who || hint || "—")}</span><small>miễn vòng đầu</small></div>`
        );
      }
    }
    if (!name) name = [...(byRound.get(r)?.values() || [])][0]?.round_name || "";
    const isFinal = r === rounds;
    cols.push(`
      <div class="ko-col${isFinal ? " is-final" : ""}">
        <div class="ko-col-head">${escapeHtml(name)}</div>
        <div class="ko-col-body">${cells.join("")}</div>
        ${
          isFinal && third
            ? `<div class="ko-col-head is-third">${escapeHtml(third.round_name)}</div>${koCardHtml(t, third, selected?.no)}`
            : ""
        }
      </div>`);
  }
  return `<div class="ko-bracket-wrap"><div class="ko-bracket" style="--ko-rounds:${rounds}">${cols.join("")}</div></div>`;
}

function renderKnockoutEditor(t) {
  const m = koPickMatch(t);
  if (!m) return "";
  const ready = m.a !== null && m.b !== null;
  const head = `<div class="ko-editor-head"><strong>${escapeHtml(m.round_name)} · Trận ${m.no}</strong>${
    m.score_a === null && ready && t.status === "open" ? `<small>Nhập tỷ số hoặc đánh trên Bảng điểm</small>` : ""
  }</div>`;
  if (!ready) {
    const waits = [m.a_hint, m.b_hint]
      .filter(Boolean)
      .map((h) => h.replace(/^Thắng/, "đội thắng").replace(/^Thua/, "đội thua"))
      .join(" và ");
    return `<div class="ko-editor">${head}<p class="muted small">Chưa đủ 2 đội — chờ ${escapeHtml(waits || "vòng trước")}.</p></div>`;
  }
  return `<div class="ko-editor">${head}<ul class="tour-matches">${tournamentMatchHtml(t, m)}</ul></div>`;
}

function renderKnockoutPlaces(t) {
  const places = (t.placements || []).filter((p) => p.place <= 4 && p.place > 1);
  if (!places.length) return "";
  const medal = (p) => (p.place === 2 ? "🥈" : p.place === 3 ? "🥉" : "🎖️");
  return `<ul class="ko-places">${places
    .map((p) => `<li><span>${medal(p)} ${escapeHtml(p.label)}</span><strong>${escapeHtml(p.name)}</strong></li>`)
    .join("")}</ul>`;
}

function renderKnockoutActive(t) {
  const pct = t.progress.total ? Math.round((t.progress.done / t.progress.total) * 100) : 0;
  return `
    <div class="tour-head">
      <div>
        <strong>${escapeHtml(t.title)}</strong>
        <small>Loại trực tiếp · ${t.mode === "doubles" ? "Đánh đôi" : "Đánh đơn"} · ${t.points} điểm · ${t.teams.length} đội${t.save_elo ? " · tính Elo" : ""}${
          t.status === "finished" ? " · đã kết thúc" : ""
        }</small>
      </div>
      <span class="tour-progress"><span style="width:${pct}%"></span></span>
      <small class="tour-progress-text">${t.progress.done}/${t.progress.total} trận</small>
    </div>
    ${
      t.champion
        ? `<div class="tour-champion">${iconImg("cup", "ico-lg")}<div><small>Vô địch</small><strong>${escapeHtml(t.champion.name)}</strong></div></div>`
        : ""
    }
    ${renderKnockoutPlaces(t)}
    <h4 class="tournament-sub">Nhánh đấu</h4>
    <p class="muted small ko-tip">Bấm vào một trận để nhập tỷ số. Đội thắng tự vào vòng sau.</p>
    ${renderKnockoutBracket(t)}
    ${renderKnockoutEditor(t)}
    <div class="tour-footer">
      <button type="button" class="btn btn-secondary btn-sm" data-tour-image>${iconImg("picture")} Ảnh gửi nhóm</button>
      <button type="button" class="btn btn-secondary btn-sm" data-tour-share>Copy kết quả gửi Zalo</button>
      ${
        t.status === "open"
          ? `<button type="button" class="btn btn-primary btn-sm" data-tour-finish>Kết thúc giải</button>`
          : `<button type="button" class="btn btn-primary btn-sm" data-tour-new>Tạo giải mới</button>`
      }
      <button type="button" class="btn btn-ghost-danger btn-xs" data-tour-delete>Xóa giải</button>
    </div>`;
}

function renderTournamentActive(t) {
  if (t.format === "knockout") return renderKnockoutActive(t);
  const rounds = new Map();
  t.matches.forEach((m) => {
    const key = m.stage === "final" ? "final" : m.round;
    if (!rounds.has(key)) rounds.set(key, []);
    rounds.get(key).push(m);
  });
  const pct = t.progress.total ? Math.round((t.progress.done / t.progress.total) * 100) : 0;
  const nextFinalNote =
    t.with_final && !t.group_done ? `<p class="muted small">Xong vòng tròn, trận chung kết (nhất – nhì) tự hiện ra.</p>` : "";
  return `
    <div class="tour-head">
      <div>
        <strong>${escapeHtml(t.title)}</strong>
        <small>${t.mode === "doubles" ? "Đánh đôi" : "Đánh đơn"} · ${t.points} điểm · ${t.teams.length} đội${t.save_elo ? " · tính Elo" : ""}${
          t.status === "finished" ? " · đã kết thúc" : ""
        }</small>
      </div>
      <span class="tour-progress"><span style="width:${pct}%"></span></span>
      <small class="tour-progress-text">${t.progress.done}/${t.progress.total} trận</small>
    </div>
    ${
      t.champion
        ? `<div class="tour-champion">${iconImg("cup", "ico-lg")}<div><small>Vô địch</small><strong>${escapeHtml(t.champion.name)}</strong></div></div>`
        : ""
    }
    <h4 class="tournament-sub">Bảng xếp hạng</h4>
    <div class="tour-table-wrap">
      <table class="tour-table">
        <thead><tr><th>#</th><th>Đội</th><th title="Số trận">Tr</th><th title="Thắng">T</th><th title="Thua">B</th><th title="Hiệu số điểm">HS</th></tr></thead>
        <tbody>${t.standings
          .map(
            (r) =>
              `<tr class="${r.rank === 1 && r.played ? "is-top" : ""}"><td>${r.rank}</td><td class="tour-table-name">${escapeHtml(r.name)}</td><td>${r.played}</td><td><strong>${r.won}</strong></td><td>${r.lost}</td><td>${
                r.diff > 0 ? "+" : ""
              }${r.diff}</td></tr>`
          )
          .join("")}</tbody>
      </table>
    </div>
    ${tieNotesHtml(t.standings, t.group_done)}
    <p class="muted small">${TIE_RULE_TEXT}</p>
    <h4 class="tournament-sub">Lịch thi đấu</h4>
    ${nextFinalNote}
    ${[...rounds.entries()]
      .map(
        ([key, list]) =>
          `<div class="tour-round"><span class="tour-round-label ${key === "final" ? "is-final" : ""}">${key === "final" ? "Chung kết" : `Lượt ${key}`}</span><ul class="tour-matches">${list
            .map((m) => tournamentMatchHtml(t, m))
            .join("")}</ul></div>`
      )
      .join("")}
    <div class="tour-footer">
      <button type="button" class="btn btn-secondary btn-sm" data-tour-image>${iconImg("picture")} Ảnh gửi nhóm</button>
      <button type="button" class="btn btn-secondary btn-sm" data-tour-share>Copy kết quả gửi Zalo</button>
      ${
        t.status === "open"
          ? `<button type="button" class="btn btn-primary btn-sm" data-tour-finish>Kết thúc giải</button>`
          : `<button type="button" class="btn btn-primary btn-sm" data-tour-new>Tạo giải mới</button>`
      }
      <button type="button" class="btn btn-ghost-danger btn-xs" data-tour-delete>Xóa giải</button>
    </div>`;
}

function currentTournament() {
  const d = tournamentState.groupId === state.group?.id ? tournamentState.data : null;
  if (!d) return null;
  return d.active || (tournamentState.showFinishedId ? d.recent.find((t) => t.id === tournamentState.showFinishedId) : null) || null;
}

function renderTournament() {
  const body = document.getElementById("tournament-body");
  if (!body) return;
  const t = currentTournament();
  document.getElementById("tournament-modal-title").textContent = t ? "Giải mini" : "Tạo giải mini trong nhóm";
  const scrollLeft = body.querySelector(".ko-bracket-wrap")?.scrollLeft || 0;
  body.innerHTML = t ? renderTournamentActive(t) : renderTournamentSetup();
  const wrap = body.querySelector(".ko-bracket-wrap");
  if (wrap) {
    // Keep the bracket where it was, but bring the selected match's round into view
    // sideways only (never scroll the popup up and away from the score editor).
    wrap.scrollLeft = scrollLeft;
    const col = wrap.querySelector(".ko-match.is-selected")?.closest(".ko-col");
    if (col && (col.offsetLeft < wrap.scrollLeft || col.offsetLeft + col.offsetWidth > wrap.scrollLeft + wrap.clientWidth)) {
      wrap.scrollLeft = Math.max(0, col.offsetLeft - 8);
    }
  }
}

function tournamentShareText(t) {
  const ko = t.format === "knockout";
  const lines = [
    `🏆 ${t.title} — ${state.group?.name || ""} (${ko ? "loại trực tiếp · " : ""}${t.mode === "doubles" ? "đánh đôi" : "đánh đơn"} · ${t.points} điểm)`,
  ];
  if (t.champion) lines.push(`🥇 Vô địch: ${t.champion.name}`);
  if (ko) {
    (t.placements || [])
      .filter((p) => p.place > 1 && p.place <= 4)
      .forEach((p) => lines.push(`${p.place === 2 ? "🥈" : p.place === 3 ? "🥉" : "🎖️"} ${p.label}: ${p.name}`));
    const played = t.matches.filter((m) => m.score_a !== null && m.score_b !== null);
    if (played.length) {
      lines.push("", "Kết quả:");
      played.forEach((m) => lines.push(`• ${m.round_name}: ${m.a_name} ${m.score_a}–${m.score_b} ${m.b_name}`));
    }
    lines.push("", `Xếp nhánh đấu & tính điểm bằng SmashPay: ${window.location.origin}`);
    return lines.join("\n");
  }
  lines.push("", "Bảng xếp hạng:");
  t.standings.forEach((r) => lines.push(`${r.rank}. ${r.name} — ${r.won} thắng, HS ${r.diff > 0 ? "+" : ""}${r.diff}`));
  const played = t.matches.filter((m) => m.score_a !== null && m.score_b !== null);
  if (played.length) {
    lines.push("", "Kết quả:");
    played.forEach((m) => lines.push(`• ${m.stage === "final" ? "[CK] " : ""}${m.a_name} ${m.score_a}–${m.score_b} ${m.b_name}`));
  }
  lines.push("", `Xếp lịch & tính điểm bằng SmashPay: ${window.location.origin}`);
  return lines.join("\n");
}

async function tournamentCall(fn, okText) {
  if (tournamentState.busy) return;
  tournamentState.busy = true;
  try {
    const result = await fn();
    if (result && result.id) {
      const d = tournamentState.data || { active: null, recent: [] };
      if (result.status === "open") d.active = result;
      tournamentState.data = d;
    }
    if (okText) showToast(okText);
    return result;
  } catch (err) {
    showToast(err.message);
    return null;
  } finally {
    tournamentState.busy = false;
  }
}

function activeTournamentLink() {
  const link = scoreState.tournamentLink;
  return link && state.group && link.groupId === state.group.id ? link : null;
}

function playTournamentMatch(no) {
  const t = currentTournament();
  const m = t?.matches.find((x) => x.no === no);
  if (!t || !m || t.status !== "open") return;
  const hasScore = scoreState.history.length > 0 || scoreState.setScores.length > 0;
  if (hasScore && !currentMatchSaved() && !confirm("Bảng điểm đang có tỷ số. Bắt đầu trận giải này?")) return;
  const old = scoreState.tournamentLink;
  const prev = old?.prev || {
    maxPoints: scoreState.maxPoints,
    targetSets: scoreState.targetSets,
    a: scoreState.teamA.name,
    b: scoreState.teamB.name,
  };
  scoreState.tournamentLink = null; // resetMatch must not hand the board back mid-switch
  if (hasScore) resetMatch();
  scoreState.tournamentLink = {
    tid: t.id,
    no: m.no,
    groupId: state.group.id,
    label: `${t.title} · ${m.round_name || (m.stage === "final" ? "Chung kết" : `Lượt ${m.round}`)}`,
    saved: false,
    prev,
  };
  scoreState.maxPoints = t.points;
  scoreState.targetSets = 1;
  scoreState.teamA.name = m.a_name.slice(0, 30);
  scoreState.teamB.name = m.b_name.slice(0, 30);
  renderScoreboard();
  renderMatchSaveButtons();
  closeModal("modal-tournament");
  showScoreboardPane();
  showToast(`Trận giải ${t.points} điểm, 1 ván. Đánh xong bấm "Lưu vào giải mini".`);
}

// "Đánh … trên Bảng điểm" from Giải mini (it lives under Trên sân → Giải đấu) or from Chia cặp
// (also opened from Buổi chơi): the board is under Trên sân → Trận đấu, so go there.
function showScoreboardPane() {
  if (currentActiveTab !== "scoreboard") switchTab("scoreboard");
  setCourtSub("match");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function unlinkTournamentMatch(render = true) {
  const link = scoreState.tournamentLink;
  if (!link) return;
  scoreState.tournamentLink = null;
  scoreState.maxPoints = link.prev.maxPoints;
  scoreState.targetSets = link.prev.targetSets;
  scoreState.teamA.name = link.prev.a;
  scoreState.teamB.name = link.prev.b;
  scoreState.savedSignature = "";
  if (render) {
    renderScoreboard();
    renderMatchSaveButtons();
  }
}

function renderTournamentBanner() {
  const banner = document.getElementById("sb-tour-banner");
  if (!banner) return;
  const link = activeTournamentLink();
  banner.classList.toggle("hidden", !link);
  if (!link) return;
  const text = document.getElementById("sb-tour-text");
  if (text) {
    text.textContent = link.saved
      ? `${link.label} · đã lưu vào giải`
      : `${link.label} · ${scoreState.maxPoints} điểm, 1 ván`;
  }
  const unlink = document.getElementById("btn-sb-tour-unlink");
  if (unlink) unlink.classList.toggle("hidden", link.saved);
}

function renderTournamentSaveButtons() {
  const saved = currentMatchSaved();
  const over = scoreState.setScores.length > 0;
  const winBtn = document.getElementById("btn-sb-win-save");
  const setBtn = document.getElementById("btn-sb-set-save");
  const resetBtn = document.getElementById("btn-sb-win-reset");
  if (winBtn) {
    winBtn.classList.toggle("hidden", !over);
    winBtn.textContent = saved ? "🏆 Xem bảng giải" : "💾 Lưu vào giải mini";
    winBtn.classList.toggle("btn-primary", !saved);
    winBtn.classList.toggle("btn-gradient", !saved);
    winBtn.classList.toggle("btn-secondary", saved);
  }
  if (setBtn) setBtn.classList.add("hidden");
  if (resetBtn) {
    resetBtn.classList.toggle("btn-primary", saved);
    resetBtn.classList.toggle("btn-gradient", saved);
    resetBtn.classList.toggle("btn-secondary", !saved);
  }
}

async function saveTournamentFromScoreboard() {
  const link = activeTournamentLink();
  if (!link || tournamentState.busy) return;
  if (scoreState.setScores.length !== 1) {
    showToast("Trận giải chỉ tính 1 ván — hãy nhập tỷ số trong Giải mini.");
    return;
  }
  const [a, b] = scoreState.setScores[0];
  tournamentState.busy = true;
  try {
    const res = await api(`/api/tournaments/${link.tid}/matches/${link.no}`, {
      method: "PUT",
      body: JSON.stringify({ score_a: a, score_b: b }),
    });
    link.saved = true;
    scoreState.savedSignature = JSON.stringify(scoreState.setScores);
    tournamentState.koSelected = null;
    if (tournamentState.data && tournamentState.groupId === state.group?.id) tournamentState.data.active = res.status === "open" ? res : null;
    renderTournamentBanner();
    renderTournamentSaveButtons();
    if (res.save_elo) loadRanking();
    const left = res.progress.total - res.progress.done;
    showToast(
      res.champion
        ? `🏆 ${res.champion.name} vô địch ${res.title}!`
        : `Đã lưu vào giải: ${scoreState.teamA.name} ${a}–${b} ${scoreState.teamB.name}${left ? ` · còn ${left} trận` : ""}`
    );
  } catch (err) {
    showToast(err.message);
  } finally {
    tournamentState.busy = false;
  }
}

function bindTournamentEvents() {
  document.getElementById("btn-open-tournament")?.addEventListener("click", openTournamentModal);
  document.getElementById("btn-sb-tour-open")?.addEventListener("click", () => {
    if (scoreState.isFullscreen) toggleScoreboardFullscreen();
    openTournamentModal();
  });
  document.getElementById("btn-sb-tour-unlink")?.addEventListener("click", () => {
    unlinkTournamentMatch(true);
    showToast("Đã bỏ liên kết. Bảng điểm quay về trận thường.");
  });
  const body = document.getElementById("tournament-body");
  if (!body) return;
  body.addEventListener("input", (e) => {
    if (e.target.id === "input-tournament-title") tournamentForm().title = e.target.value;
  });
  body.addEventListener("change", (e) => {
    const flag = e.target.closest("[data-tour-flag]");
    if (flag) {
      tournamentForm()[flag.dataset.tourFlag] = flag.checked;
      renderTournament();
    }
  });
  body.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    const row = e.target.closest("[data-tour-match]");
    if (row) {
      e.preventDefault();
      row.querySelector("[data-tour-save]")?.click();
    }
  });
  body.addEventListener("click", async (e) => {
    const form = tournamentForm();
    const t = currentTournament();
    const pick = (attr) => e.target.closest(`[${attr}]`);
    let el;
    if ((el = pick("data-tour-mode"))) {
      form.mode = el.dataset.tourMode;
      return renderTournament();
    }
    if ((el = pick("data-tour-format"))) {
      form.format = el.dataset.tourFormat;
      return renderTournament();
    }
    if ((el = pick("data-tour-points"))) {
      form.points = Number(el.dataset.tourPoints);
      return renderTournament();
    }
    if ((el = pick("data-tour-member"))) {
      const id = Number(el.dataset.tourMember);
      if (form.members.has(id)) form.members.delete(id);
      else form.members.add(id);
      return renderTournament();
    }
    if (pick("data-tour-create")) {
      const res = await tournamentCall(() =>
        api("/api/tournaments", {
          method: "POST",
          body: JSON.stringify({
            title: form.title.trim(),
            mode: form.mode,
            member_ids: [...form.members],
            points: form.points,
            with_final: form.with_final,
            save_elo: form.save_elo,
            format: form.format,
            third_place: form.third_place,
          }),
        })
      );
      if (res) {
        tournamentState.showFinishedId = null;
        tournamentState.koSelected = null;
        renderTournament();
        showToast(`Đã tạo ${res.matches.length} trận. Chúc cả nhà đánh vui! 🏸`);
      }
      return;
    }
    if (!t) return;
    if ((el = pick("data-ko-select"))) {
      tournamentState.koSelected = Number(el.dataset.koSelect);
      renderTournament();
      body.querySelector(".ko-editor")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    if ((el = pick("data-tour-play"))) {
      playTournamentMatch(Number(el.dataset.tourPlay));
      return;
    }
    if ((el = pick("data-tour-edit"))) {
      tournamentState.editing.add(Number(el.dataset.tourEdit));
      renderTournament();
      body.querySelector(`[data-tour-match="${el.dataset.tourEdit}"] input`)?.focus();
      return;
    }
    if ((el = pick("data-tour-save"))) {
      const no = Number(el.dataset.tourSave);
      const row = body.querySelector(`[data-tour-match="${no}"]`);
      const a = row?.querySelector('[data-tour-score="a"]').value;
      const b = row?.querySelector('[data-tour-score="b"]').value;
      if (a === "" || b === "") return showToast("Nhập điểm của cả hai đội.");
      const res = await tournamentCall(() =>
        api(`/api/tournaments/${t.id}/matches/${no}`, { method: "PUT", body: JSON.stringify({ score_a: Number(a), score_b: Number(b) }) })
      );
      if (res) {
        tournamentState.editing.delete(no);
        // Knockout: move on to the next match that is ready.
        if (tournamentState.koSelected === no) tournamentState.koSelected = null;
        renderTournament();
        if (res.save_elo) loadRanking();
        if (res.champion && !t.champion) showToast(`🏆 ${res.champion.name} vô địch!`);
      }
      return;
    }
    if ((el = pick("data-tour-clear"))) {
      const no = Number(el.dataset.tourClear);
      const res = await tournamentCall(() => api(`/api/tournaments/${t.id}/matches/${no}`, { method: "DELETE" }));
      if (res) {
        tournamentState.editing.delete(no);
        renderTournament();
        if (res.save_elo) loadRanking();
      }
      return;
    }
    if (pick("data-tour-image")) return openTournamentImage(t);
    if (pick("data-tour-share")) {
      const text = tournamentShareText(t);
      trackMonetizationEvent("tournament_share", "copy");
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
        .then(() => showToast("Đã copy kết quả giải. Dán vào nhóm Zalo nhé!"))
        .catch(() => window.prompt("Copy kết quả giải:", text));
      return;
    }
    if (pick("data-tour-finish")) {
      const left = t.progress.total - t.progress.done;
      if (!confirm(left ? `Còn ${left} trận chưa có tỷ số. Vẫn kết thúc giải?` : "Kết thúc giải? Sau đó không sửa tỷ số được nữa.")) return;
      const res = await tournamentCall(() => api(`/api/tournaments/${t.id}/finish`, { method: "POST" }), "Đã kết thúc giải.");
      if (res) {
        tournamentState.showFinishedId = res.id;
        await loadTournament();
      }
      return;
    }
    if (pick("data-tour-new")) {
      tournamentState.showFinishedId = null;
      return renderTournament();
    }
    if (pick("data-tour-delete")) {
      if (!confirm("Xóa giải này? Các trận đã tính vào Elo vẫn được giữ.")) return;
      const res = await tournamentCall(() => api(`/api/tournaments/${t.id}`, { method: "DELETE" }), "Đã xóa giải.");
      if (res) {
        tournamentState.showFinishedId = null;
        await loadTournament();
      }
    }
  });
}

// ---------- Group fund (Quỹ nhóm) ----------

const fundState = {
  data: null,
  groupId: null,
  showAll: false,
  historyOpen: false,
  entryKind: "deposit",
  sessionSig: "",
  sessionStatus: null,
  busy: false,
};
const FUND_PREVIEW = 8;

function fundData() {
  return state.group && fundState.groupId === state.group.id ? fundState.data : null;
}

function signedVnd(n) {
  const v = Math.round(Number(n) || 0);
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${vnd(Math.abs(v))}`;
}

function localIsoDate(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

async function loadFund() {
  if (!state.group) {
    fundState.data = null;
    fundState.groupId = null;
    fundState.sessionStatus = null;
    renderFundCard();
    renderSessionFund();
    return;
  }
  const groupId = state.group.id;
  try {
    const data = await api("/api/fund");
    if (!state.group || state.group.id !== groupId) return;
    fundState.data = data;
    fundState.groupId = groupId;
  } catch (_) {}
  renderFundCard();
  refreshSessionFund(true);
}

function fundLockHtml() {
  return `<div class="fund-lock">
    <span>Quỹ nhóm là quyền lợi của nhóm PRO (xem vẫn được, ghi thêm cần PRO).</span>
    ${
      state.group?.role === "owner"
        ? `<button type="button" class="btn btn-secondary btn-xs" data-fund-pro>Xem gói PRO</button>`
        : `<small>Nhờ trưởng nhóm nâng cấp nhé.</small>`
    }
  </div>`;
}

function fundHistoryHtml(f) {
  if (!f.history.length) return `<p class="muted small fund-history-empty">Chưa có khoản nào.</p>`;
  return `<ul class="fund-history">${f.history
    .map((h) => {
      if (h.type === "session") {
        return `<li>
          <span class="fund-h-date">${escapeHtml(shortDateVi(h.entry_date))}</span>
          <span class="fund-h-main">
            <button type="button" class="btn-link-tip" data-fund-open-session="${h.session_id}">${escapeHtml(h.title)}</button>
            <small>Trừ quỹ ${h.people} người${h.cash ? ` · thủ quỹ chi ${vnd(-h.cash)}` : ""}</small>
          </span>
          <span class="fund-h-amt is-neg">−${vnd(h.charged)}</span>
        </li>`;
      }
      const deposit = h.type === "deposit";
      return `<li>
        <span class="fund-h-date">${escapeHtml(shortDateVi(h.entry_date))}</span>
        <span class="fund-h-main">
          <strong>${escapeHtml(h.member_name)}</strong> ${deposit ? "nộp quỹ" : "rút / nhận lại"}
          ${h.note ? `<small>${escapeHtml(h.note)}</small>` : ""}
        </span>
        <span class="fund-h-amt ${deposit ? "is-pos" : "is-neg"}">${deposit ? "+" : "−"}${vnd(h.amount)}</span>
        ${f.can_edit ? `<button type="button" class="btn btn-ghost btn-xs" data-fund-delete="${h.id}" aria-label="Xóa khoản này">Xóa</button>` : ""}
      </li>`;
    })
    .join("")}</ul>`;
}

// "đủ khoảng 3 buổi nữa" / "chưa đủ 1 buổi" from the server's fund outlook.
function fundSessionsLeftText(o) {
  if (!o || o.sessions_left === null || o.sessions_left === undefined) return "";
  return o.sessions_left < 1 ? "chưa đủ 1 buổi" : `đủ khoảng ${o.sessions_left} buổi nữa`;
}

function fundNeedsTopup(f) {
  return (f?.members || []).filter((m) => m.status === "owing" || m.status === "low");
}

function fundOutlookHtml(f) {
  const o = f.outlook;
  if (!o || !o.sessions_counted || !o.avg_session_cost) return "";
  const needs = fundNeedsTopup(f);
  if (o.low) {
    return `<div class="fund-low" role="status">
      ${iconImg("piggy")}
      <div class="fund-low-text">
        <strong>Quỹ sắp cạn</strong>
        <span>Còn ${f.cash < 0 ? "−" : ""}${vnd(Math.abs(f.cash))}, mỗi buổi ~${vnd(o.avg_session_cost)} → ${fundSessionsLeftText(o)}.${
          needs.length ? ` ${needs.length} người nên nộp thêm.` : ""
        }</span>
      </div>
      <button type="button" class="btn btn-primary btn-xs" data-fund-remind="low">Kêu gọi nộp quỹ</button>
    </div>`;
  }
  return `<p class="fund-outlook">Mỗi buổi ~${vnd(o.avg_session_cost)} · quỹ ${fundSessionsLeftText(o)}${
    o.sessions_counted < 3 ? ` <small>(tính từ ${o.sessions_counted} buổi gần đây)</small>` : ""
  }</p>`;
}

function fundClaimsHtml(f) {
  const claims = f.claims || [];
  if (!claims.length) return "";
  return `<div class="fund-claims" role="status">
    <div class="fund-claims-head">
      <strong>Báo đã chuyển${claims.length > 1 ? ` (${claims.length})` : ""}</strong>
      <small>Kiểm tra tài khoản thủ quỹ rồi bấm “Đã nhận” — app tự ghi khoản nộp.</small>
    </div>
    <ul>${claims
      .map(
        (c) => `<li>
          <span class="avatar-sm" style="${getAvatarStyle(c.name, c.member_id)}">${getInitials(c.name)}</span>
          <span class="fund-claim-who"><strong>${escapeHtml(c.name)}</strong> báo đã chuyển <b>${vnd(c.amount)}</b><small>${fundClaimTime(c.created_at)}</small></span>
          <span class="fund-claim-actions">
            ${f.can_edit ? `<button type="button" class="btn btn-primary btn-xs" data-fund-claim-ok="${c.id}">Đã nhận</button>` : ""}
            <button type="button" class="btn btn-ghost btn-xs" data-fund-claim-no="${c.id}">Chưa thấy</button>
          </span>
        </li>`
      )
      .join("")}</ul>
  </div>`;
}

function renderFundCard() {
  const card = document.getElementById("fund-card");
  if (!card) return;
  if (!state.group) {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  const f = fundData();
  if (!f || !f.has_fund) {
    card.innerHTML = `
      <div class="fund-head">
        ${iconImg("piggy", "ico-lg")}
        <div class="fund-head-text">
          <h3>Quỹ nhóm</h3>
          <p class="muted small">Nhóm góp quỹ trước, mỗi buổi app tự trừ phần của từng người — khỏi chuyển khoản lắt nhắt sau mỗi buổi.</p>
        </div>
      </div>
      <ol class="fund-steps">
        <li>Chọn thủ quỹ và ghi các khoản nộp quỹ.</li>
        <li>Đánh xong, nhập chi phí như thường rồi bấm <strong>Trừ quỹ cho buổi này</strong> ở mục chuyển khoản.</li>
        <li>Ai âm quỹ thì gửi lời nhắc nộp thêm qua Zalo.</li>
      </ol>
      ${
        f && !f.can_edit
          ? fundLockHtml()
          : `<div class="fund-actions">
              <button type="button" class="btn btn-primary btn-sm" data-fund-add="deposit">+ Ghi nộp quỹ</button>
              <button type="button" class="btn btn-secondary btn-sm" data-fund-settings>Chọn thủ quỹ</button>
            </div>`
      }`;
    return;
  }
  if (f.private_view) {
    card.innerHTML = fundPrivateHtml(f);
    return;
  }
  const owing = f.members.filter((m) => m.balance < 0);
  const runningLow = f.members.filter((m) => m.status === "low");
  const fundLow = Boolean(f.outlook && f.outlook.low && f.outlook.avg_session_cost);
  const alertParts = [];
  if (owing.length) alertParts.push(`${owing.length} người đang âm quỹ, tổng ${vnd(owing.reduce((s, m) => s - m.balance, 0))}`);
  if (runningLow.length) alertParts.push(`${runningLow.length} người sắp hết (không đủ buổi tới)`);
  const shown = fundState.showAll ? f.members : f.members.slice(0, FUND_PREVIEW);
  const more = f.members.length - shown.length;
  card.innerHTML = `
    <div class="fund-head">
      ${iconImg("piggy", "ico-lg")}
      <div class="fund-head-text">
        <h3>Quỹ nhóm</h3>
        <p class="muted small">${
          f.holder ? `Thủ quỹ: <strong>${escapeHtml(f.holder.name)}</strong>` : "Chưa chọn thủ quỹ"
        }${f.monthly_amount ? ` · nộp ${vnd(f.monthly_amount)}/lần` : ""}${
          f.can_edit ? ` · <button type="button" class="btn-link-tip" data-fund-settings>Cài đặt</button>` : ""
        }</p>
      </div>
      <div class="fund-cash">
        <small>Quỹ đang giữ</small>
        <strong class="${f.cash < 0 ? "is-neg" : ""}">${f.cash < 0 ? "−" : ""}${vnd(Math.abs(f.cash))}</strong>
      </div>
    </div>
    ${fundClaimsHtml(f)}
    ${fundOutlookHtml(f)}
    ${!fundLow && alertParts.length ? `<p class="fund-alert">${alertParts.join(" · ")} — gửi lời nhắc nộp thêm nhé.</p>` : ""}
    <ul class="fund-members">${shown
      .map((m) => {
        const low = m.status === "low";
        const tip =
          (m.status === "owing" || low) && m.suggest
            ? `<small class="fund-suggest"${m.avg_cost ? ` title="Mỗi buổi người này tốn khoảng ${vnd(m.avg_cost)}"` : ""}>${low ? "sắp hết · " : ""}nên nộp ${vnd(m.suggest)}</small>`
            : "";
        return `<li class="${m.balance < 0 ? "is-neg" : low ? "is-low" : m.balance === 0 ? "is-zero" : ""}">
          <span class="avatar-sm" style="${getAvatarStyle(m.name, m.member_id)}">${getInitials(m.name)}</span>
          <span class="fund-name">${escapeHtml(m.name)}${m.is_active ? "" : ` <small>(đã ẩn)</small>`}${tip}</span>
          <span class="fund-bal">${signedVnd(m.balance)}</span>
          ${
            f.can_edit
              ? `<button type="button" class="btn btn-ghost btn-xs" data-fund-add="deposit" data-member="${m.member_id}"${
                  m.suggest ? ` data-amount="${Number(m.suggest)}"` : ""
                }>+ Nộp</button>`
              : ""
          }
        </li>`;
      })
      .join("")}</ul>
    ${
      more > 0
        ? `<button type="button" class="btn btn-ghost btn-sm fund-more" data-fund-more>Xem thêm ${more} người</button>`
        : f.members.length > FUND_PREVIEW
        ? `<button type="button" class="btn btn-ghost btn-sm fund-more" data-fund-more>Thu gọn</button>`
        : ""
    }
    <div class="fund-actions">
      ${f.can_edit ? `<button type="button" class="btn btn-primary btn-sm" data-fund-add="deposit">+ Ghi nộp quỹ</button>` : ""}
      <button type="button" class="btn btn-secondary btn-sm" data-fund-remind>Nhắc nộp quỹ</button>
      <button type="button" class="btn btn-ghost btn-sm" data-fund-remind="link">Link sổ quỹ</button>
      <button type="button" class="btn btn-ghost btn-sm" data-fund-history aria-expanded="${fundState.historyOpen}">${fundState.historyOpen ? "Ẩn lịch sử" : "Lịch sử quỹ"}</button>
    </div>
    ${fundState.historyOpen ? fundHistoryHtml(f) : ""}
    ${f.can_edit ? "" : fundLockHtml()}`;
}

// 8.1: a member phone sees the fund total and its own balance; hosts and the holder see all.
function fundPrivateHtml(f) {
  const mine = f.members[0];
  const head = `
    <div class="fund-head">
      ${iconImg("piggy", "ico-lg")}
      <div class="fund-head-text">
        <h3>Quỹ nhóm</h3>
        <p class="muted small">${f.holder ? `Thủ quỹ: <strong>${escapeHtml(f.holder.name)}</strong>` : "Chưa chọn thủ quỹ"}${
          f.monthly_amount ? ` · nộp ${vnd(f.monthly_amount)}/lần` : ""
        }</p>
      </div>
      <div class="fund-cash">
        <small>Quỹ đang giữ</small>
        <strong class="${f.cash < 0 ? "is-neg" : ""}">${f.cash < 0 ? "−" : ""}${vnd(Math.abs(f.cash))}</strong>
      </div>
    </div>`;
  if (!mine) {
    const options = (f.names || [])
      .map((n) => `<option value="${Number(n.member_id)}" ${n.taken ? "disabled" : ""}>${escapeHtml(n.name)}${n.taken ? " (đã có máy mở)" : ""}</option>`)
      .join("");
    return `${head}
      <div class="fund-pick">
        <p><strong>Bạn là ai trong nhóm?</strong> Chọn tên để xem số dư quỹ của bạn. Số dư từng người chỉ host và thủ quỹ xem hết; mỗi tên mở trên 1 máy.</p>
        <div class="fund-pick-row">
          <select id="fund-pick-name" aria-label="Tên của bạn"><option value="">Chọn tên…</option>${options}</select>
          <button type="button" class="btn btn-primary btn-sm" data-fund-me>Đây là mình</button>
        </div>
        <p class="muted small">Chọn nhầm thì nhờ thủ quỹ bấm “Mở lại” ở Link sổ quỹ.</p>
      </div>`;
  }
  const short = mine.balance < 0 ? -mine.balance : 0;
  const advice = mine.suggest && (mine.status === "owing" || mine.status === "low")
    ? `Nên nộp ${vnd(mine.suggest)}${mine.status === "low" ? " (sắp hết, chưa đủ buổi tới)" : ""}.`
    : short
    ? `Bạn đang thiếu ${vnd(short)}.`
    : "Quỹ của bạn còn đủ.";
  return `${head}
    <div class="fund-mine ${mine.balance < 0 ? "is-neg" : ""}">
      <small>Số dư của ${escapeHtml(mine.name)}</small>
      <strong>${signedVnd(mine.balance)}</strong>
      <p class="small">${advice}</p>
      ${
        f.share_token
          ? `<button type="button" class="btn btn-primary btn-sm" data-fund-open-book>${short || mine.suggest ? "Nộp quỹ bằng mã QR" : "Xem sổ quỹ của bạn"}</button>`
          : f.holder && f.holder.account_no
          ? `<p class="muted small">Nộp cho thủ quỹ: ${escapeHtml(f.holder.bank_id || "")} ${escapeHtml(f.holder.account_no)}</p>`
          : ""
      }
    </div>
    <div class="fund-actions">
      <button type="button" class="btn btn-ghost btn-sm" data-fund-history aria-expanded="${fundState.historyOpen}">${fundState.historyOpen ? "Ẩn lịch sử" : "Lịch sử của bạn"}</button>
    </div>
    ${fundState.historyOpen ? fundHistoryHtml(f) : ""}`;
}

async function pickMyFundName() {
  const id = Number(document.getElementById("fund-pick-name")?.value) || 0;
  if (!id) return showToast("Chọn tên của bạn trước nhé");
  try {
    fundState.data = await api("/api/fund/me", { method: "POST", body: JSON.stringify({ member_id: id, device_key: signupDeviceKey() }) });
    renderFundCard();
    showToast("Đã mở quỹ của bạn ✓");
  } catch (err) {
    showToast(err.message);
  }
}

function fundMemberOptions(selectedId) {
  const f = fundData();
  const seen = new Set();
  const list = [];
  for (const m of state.members || []) {
    seen.add(Number(m.id));
    list.push({ id: Number(m.id), name: m.name });
  }
  for (const m of f?.members || []) {
    if (!seen.has(Number(m.member_id))) list.push({ id: Number(m.member_id), name: `${m.name} (đã ẩn)` });
  }
  return list
    .map((m) => `<option value="${m.id}" ${Number(selectedId) === m.id ? "selected" : ""}>${escapeHtml(m.name)}</option>`)
    .join("");
}

function renderFundKind() {
  const kind = fundState.entryKind;
  document.querySelectorAll("[data-fund-kind]").forEach((btn) => btn.classList.toggle("active", btn.dataset.fundKind === kind));
  document.getElementById("fund-entry-title").textContent = kind === "deposit" ? "Nộp quỹ" : "Rút / trả lại tiền quỹ";
  const f = fundData();
  const amounts = [...new Set([f?.monthly_amount || 0, 100000, 200000, 500000].filter((a) => a > 0))].sort((a, b) => a - b);
  document.getElementById("fund-quick-amounts").innerHTML = amounts
    .map((a) => `<button type="button" class="advisor-chip" data-fund-amount="${a}">${vnd(a)}</button>`)
    .join("");
}

function openFundEntry(kind = "deposit", memberId = null, amount = 0) {
  if (!state.group) return openGroupGate(true);
  const f = fundData();
  if (f && !f.can_edit) return openProModal("fund");
  fundState.entryKind = kind;
  const now = new Date();
  document.getElementById("input-fund-member").innerHTML = fundMemberOptions(memberId);
  const presetAmount = kind === "deposit" ? Number(amount) || f?.monthly_amount || 0 : 0;
  document.getElementById("input-fund-amount").value = presetAmount ? presetAmount : "";
  document.getElementById("input-fund-date").value = localIsoDate(now);
  document.getElementById("input-fund-note").value = kind === "deposit" ? `Quỹ tháng ${now.getMonth() + 1}/${now.getFullYear()}` : "";
  renderFundKind();
  trackMonetizationEvent("fund_open", "entry");
  openModal("modal-fund-entry");
}

async function submitFundEntry(e) {
  e.preventDefault();
  const amount = readMoneyInput("input-fund-amount", 0);
  if (!(amount > 0)) return showToast("Nhập số tiền.");
  const select = document.getElementById("input-fund-member");
  const memberId = Number(select.value);
  if (!memberId) return showToast("Chọn thành viên.");
  const name = (select.selectedOptions[0]?.textContent || "").replace(" (đã ẩn)", "");
  const kind = fundState.entryKind;
  const btn = document.getElementById("btn-fund-entry-save");
  btn.disabled = true;
  try {
    fundState.data = await api("/api/fund/entries", {
      method: "POST",
      body: JSON.stringify({
        member_id: memberId,
        kind,
        amount,
        entry_date: document.getElementById("input-fund-date").value || "",
        note: document.getElementById("input-fund-note").value.trim(),
      }),
    });
    fundState.groupId = state.group.id;
    closeModal("modal-fund-entry");
    renderFundCard();
    refreshSessionFund(true);
    showToast(kind === "deposit" ? `Đã ghi ${name} nộp ${vnd(amount)} vào quỹ.` : `Đã ghi ${name} rút ${vnd(amount)} khỏi quỹ.`);
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
  }
}

function openFundSettings() {
  if (!state.group) return openGroupGate(true);
  const f = fundData();
  if (f && !f.can_edit) return openProModal("fund");
  document.getElementById("input-fund-holder").innerHTML =
    `<option value="">— Chưa chọn —</option>` + fundMemberOptions(f?.holder?.member_id || 0);
  document.getElementById("input-fund-monthly").value = f?.monthly_amount || "";
  trackMonetizationEvent("fund_open", "settings");
  openModal("modal-fund-settings");
}

async function submitFundSettings(e) {
  e.preventDefault();
  const holder = document.getElementById("input-fund-holder").value;
  try {
    fundState.data = await api("/api/fund/settings", {
      method: "PUT",
      body: JSON.stringify({
        holder_member_id: holder ? Number(holder) : null,
        monthly_amount: readMoneyInput("input-fund-monthly", 0),
      }),
    });
    fundState.groupId = state.group.id;
    closeModal("modal-fund-settings");
    renderFundCard();
    refreshSessionFund(true);
    showToast("Đã lưu cài đặt quỹ.");
  } catch (err) {
    showToast(err.message);
  }
}

// ----- Nhắc nộp quỹ, 2 tầng -----
// Naming people with what they owe in a 30-person Zalo group costs them face, and shame
// makes people pay less, not more. So the group message only shows progress
// ("9/12 bạn đã đủ quỹ", a descriptive norm), and each person who should top up gets
// a private message with a QR for their own amount, written as the app's summary.

const FUND_REMINDED_KEY = "smashpay.fundReminded"; // { "<groupId>:<memberId>": ms }
const FUND_TONES = [
  ["gentle", "Nhẹ nhàng"],
  ["fun", "Vui vẻ"],
  ["short", "Ngắn gọn"],
];
const fundRemindState = { tone: "gentle", source: "copy", privateOpen: false };

function fundRemindedMap() {
  try {
    return JSON.parse(localStorage.getItem(FUND_REMINDED_KEY) || "{}") || {};
  } catch (_) {
    return {};
  }
}

function fundRemindedAgo(memberId) {
  const at = Number(fundRemindedMap()[`${state.group?.id}:${memberId}`] || 0);
  if (!at) return "";
  const days = Math.floor((Date.now() - at) / 86400000);
  return days <= 0 ? "đã nhắc hôm nay" : `đã nhắc ${days} ngày trước`;
}

function markFundReminded(memberId) {
  const all = fundRemindedMap();
  all[`${state.group?.id}:${memberId}`] = Date.now();
  // Keep the newest 200 marks.
  const kept = Object.entries(all).sort((a, b) => b[1] - a[1]).slice(0, 200);
  try {
    localStorage.setItem(FUND_REMINDED_KEY, JSON.stringify(Object.fromEntries(kept)));
  } catch (_) {}
}

function fundPayLines(f, amount, payerName, memberId = 0) {
  const h = f.holder;
  if (!h) return [];
  if (!(h.bank_id && h.account_no)) return [`Gửi tiền cho thủ quỹ ${h.name} nhé.`];
  const lines = [`🏦 ${h.bank_id} ${h.account_no}${h.account_name ? ` (${h.account_name})` : ""} — thủ quỹ ${h.name}`];
  if (amount > 0) {
    const qr = buildVietQrUrl({
      bankId: h.bank_id,
      accountNo: h.account_no,
      accountName: h.account_name || removeVietnameseTones(h.name).toUpperCase(),
      amount,
      addInfo: withPayCode(
        memberId ? f.pay_codes?.[memberId] : "",
        removeVietnameseTones(memberId ? `QUY${memberId} ${payerName}` : `Nop quy ${payerName || state.group?.name || ""}`)
          .toUpperCase()
          .slice(0, 25),
        40
      ),
    }).replace("-compact2.svg?", "-compact2.png?");
    lines.push(`📲 Mã QR ${vnd(amount)}: ${qr}`);
  }
  return lines;
}

function fundRemindPeople(f) {
  return fundNeedsTopup(f).filter((m) => m.is_active);
}

function fundGroupText(f) {
  const o = f.outlook || {};
  const people = (f.members || []).filter((m) => m.is_active);
  const needs = fundRemindPeople(f);
  const lines = [`💰 Quỹ nhóm ${state.group?.name || ""}: đang giữ ${f.cash < 0 ? "−" : ""}${vnd(Math.abs(f.cash))}`];
  if (o.sessions_counted && o.avg_session_cost) {
    lines.push(`Mỗi buổi tốn khoảng ${vnd(o.avg_session_cost)} → quỹ ${fundSessionsLeftText(o)}`);
  }
  const link = fundLinkUrl(f);
  if (!needs.length) {
    lines.push("✅ Cả nhóm đều đủ quỹ cho buổi tới — cảm ơn mọi người! 👍");
    if (link) lines.push(`👉 Xem sổ quỹ của riêng bạn: ${link}`);
    return lines.concat("🏸").join("\n");
  }
  const ok = people.length - needs.length;
  lines.push(ok > 0 ? `✅ ${ok}/${people.length} bạn đã đủ quỹ cho buổi tới — cảm ơn mọi người!` : "Quỹ cần thêm một chút cho các buổi tới.");
  if (link) {
    // One message for everyone: each person opens their own fund from the link.
    lines.push(`👉 Bấm link, chọn tên mình để xem số dư và mã QR đúng số tiền của bạn:`);
    lines.push(link);
    lines.push("(Mỗi người chỉ xem được phần của mình 🔒)");
    lines.push(...fundPayLines(f, 0, ""));
    lines.push("Chuyển xong bấm “Mình đã chuyển” trong link là được. Cảm ơn cả nhà! 🏸");
    return lines.join("\n");
  }
  lines.push(`Ai chưa kịp nộp thì chuyển giúp nhé${f.monthly_amount ? ` (mức gợi ý ${vnd(f.monthly_amount)})` : ""}:`);
  lines.push(...fundPayLines(f, f.monthly_amount || 0, ""));
  lines.push("Mình sẽ nhắn riêng từng bạn số cần nộp. Cảm ơn cả nhà! 🏸");
  return lines.join("\n");
}

function fundPrivateText(f, m, tone) {
  const group = state.group?.name || "";
  const where =
    m.balance < 0 ? `đang âm ${vnd(-m.balance)}` : m.balance === 0 ? "đã hết" : `còn ${vnd(m.balance)}, chưa đủ buổi tới`;
  const amount = Number(m.suggest) || Number(f.monthly_amount) || 0;
  const pay = fundPayLines(f, amount, m.name, m.member_id);
  if (tone === "fun") {
    return [
      `🐷 ${m.name} ơi, heo đất quỹ cầu lông ${group} kêu đói rồi!`,
      `Phần quỹ của ${m.name} ${where}.`,
      amount ? `Cho heo ăn ${vnd(amount)} là no căng tới mấy buổi nữa 😄` : "Cho heo ăn thêm chút là no căng 😄",
      ...pay,
      "Hẹn gặp ở sân! 🏸",
    ].join("\n");
  }
  if (tone === "short") {
    return [`Quỹ ${group} — ${m.name}: ${where}.${amount ? ` Nộp ${vnd(amount)}.` : ""}`, ...pay].join("\n");
  }
  return [
    `📒 SmashPay tổng hợp quỹ cầu lông ${group}:`,
    `Phần quỹ của ${m.name} ${where}.`,
    amount ? `Khi tiện ${m.name} nộp thêm ${vnd(amount)} giúp nhóm nhé.` : `Khi tiện ${m.name} nộp thêm giúp nhóm nhé.`,
    ...pay,
    "Cảm ơn nhiều! 🏸",
  ].join("\n");
}

function remindFund(source = "copy") {
  const f = fundData();
  if (!f) return;
  fundRemindState.source = source;
  trackMonetizationEvent("fund_remind", `open_${source}`);
  renderFundRemind();
  openModal("modal-fund-remind");
  if (!f.share_token) ensureFundLink().then((token) => token && renderFundRemind());
}

function renderFundRemind() {
  const f = fundData();
  const body = document.getElementById("fund-remind-body");
  if (!f || !body) return;
  const people = fundRemindPeople(f);
  const holderId = Number(f.holder?.member_id || 0);
  const tone = fundRemindState.tone;
  const firstPayer = people.find((m) => Number(m.member_id) !== holderId);
  const noBank = f.holder && !(f.holder.bank_id && f.holder.account_no);
  const link = fundLinkUrl(f);
  const active = (f.members || []).filter((m) => m.is_active).sort((x, y) => x.name.localeCompare(y.name, "vi"));
  const opened = active.filter((m) => m.viewed_at);
  const openedHtml = link
    ? `<div class="fund-link-opened">
        <div class="fund-link-opened-head">
          <strong>Đã mở sổ của mình: ${opened.length}/${active.length}</strong>
          <button type="button" class="btn-link-tip" data-fund-link-reset>Đổi link</button>
        </div>
        <ul>${active
          .map(
            (m) => `<li class="${m.viewed_at ? "is-open" : ""}">
              <span>${m.viewed_at ? "✓ " : ""}${escapeHtml(m.name)}</span>
              ${
                m.viewed_at
                  ? `<button type="button" class="btn btn-ghost btn-xs" data-fund-reopen="${m.member_id}" title="Chọn nhầm tên hoặc đổi điện thoại">Mở lại</button>`
                  : `<small>chưa mở</small>`
              }
            </li>`
          )
          .join("")}</ul>
        <small class="muted">Mỗi máy chỉ giữ 1 tên. Ai chọn nhầm tên hoặc đổi điện thoại thì bấm “Mở lại” cho người đó.</small>
      </div>`
    : `<p class="muted small">Đang tạo link sổ quỹ…</p>`;
  body.innerHTML = `
    <section class="fund-remind-step">
      <div class="fund-remind-step-head">
        <span class="fund-remind-num">1</span>
        <div><strong>Một tin cho cả nhóm</strong><small>Không nêu tên ai. Mỗi người bấm link, chọn tên mình rồi chỉ thấy số dư và mã QR của riêng mình.</small></div>
      </div>
      <pre class="fund-remind-preview">${escapeHtml(fundGroupText(f))}</pre>
      <div class="fund-remind-row">
        <button type="button" class="btn btn-primary btn-sm" data-fund-remind-copy="group">Copy tin nhóm</button>
        ${link ? `<button type="button" class="btn btn-ghost btn-sm" data-fund-link-copy>Copy riêng link</button>` : ""}
      </div>
      ${openedHtml}
    </section>
    <details class="fund-remind-step fund-remind-private" ${fundRemindState.privateOpen ? "open" : ""}>
      <summary class="fund-remind-step-head">
        <span class="fund-remind-num">2</span>
        <div><strong>Nhắn riêng (khi cần)${people.length ? ` · ${people.length} người` : ""}</strong><small>Ai chưa mở link sau vài ngày thì nhắn riêng — tin có sẵn mã QR đúng số nên nộp.</small></div>
      </summary>
      ${
        people.length
          ? `<div class="fund-remind-tones" role="radiogroup" aria-label="Giọng tin nhắn">
              ${FUND_TONES.map(
                ([id, label]) =>
                  `<button type="button" class="advisor-chip ${tone === id ? "active" : ""}" role="radio" aria-checked="${tone === id}" data-fund-tone="${id}">${label}</button>`
              ).join("")}
            </div>
            <ul class="fund-remind-people">
              ${people
                .map((m) => {
                  const isHolder = Number(m.member_id) === holderId;
                  const ago = fundRemindedAgo(m.member_id);
                  return `<li>
                    <span class="avatar-sm" style="${getAvatarStyle(m.name, m.member_id)}">${getInitials(m.name)}</span>
                    <span class="fund-remind-who">
                      <strong>${escapeHtml(m.name)}</strong>
                      <small>${m.balance < 0 ? `âm ${vnd(-m.balance)}` : m.balance === 0 ? "đã hết" : "sắp hết"}${m.suggest ? ` · nên nộp ${vnd(m.suggest)}` : ""}${ago ? ` · <em>${ago}</em>` : ""}</small>
                    </span>
                    ${
                      isHolder
                        ? `<small class="muted">thủ quỹ — tự ghi nộp</small>`
                        : `<button type="button" class="btn ${ago ? "btn-ghost" : "btn-secondary"} btn-xs" data-fund-remind-copy="member" data-member="${m.member_id}">${ago ? "Copy lại" : "Copy tin riêng"}</button>`
                    }
                  </li>`;
                })
                .join("")}
            </ul>
            ${
              firstPayer
                ? `<details class="fund-remind-sample"><summary>Xem mẫu tin gửi ${escapeHtml(firstPayer.name)}</summary><pre class="fund-remind-preview">${escapeHtml(
                    fundPrivateText(f, firstPayer, tone)
                  )}</pre></details>`
                : ""
            }`
          : `<p class="muted small">Chưa ai cần nộp thêm 👍</p>`
      }
      ${noBank ? `<p class="fund-remind-hint">Thủ quỹ ${escapeHtml(f.holder.name)} chưa có số tài khoản — thêm STK ở danh sách thành viên để tin nhắn có mã QR.</p>` : ""}
      ${!f.holder ? `<p class="fund-remind-hint">Chưa chọn thủ quỹ — chọn trong Cài đặt quỹ để tin nhắn có số tài khoản và mã QR.</p>` : ""}
    </details>
    <p class="muted small fund-remind-tip">Mẹo: 1 tin chung + link là đủ cho hầu hết mọi người. Nhắn riêng chỉ khi cần, mỗi người không quá 1 lần trong vài ngày.</p>`;
}

function copyFundRemind(kind, memberId) {
  const f = fundData();
  if (!f) return;
  let text;
  let done;
  if (kind === "group") {
    text = fundGroupText(f);
    done = "Đã copy tin nhóm (không nêu tên). Dán vào nhóm Zalo nhé!";
    trackMonetizationEvent("fund_remind", "group");
  } else {
    const m = fundRemindPeople(f).find((x) => Number(x.member_id) === Number(memberId));
    if (!m) return;
    text = fundPrivateText(f, m, fundRemindState.tone);
    done = `Đã copy tin riêng cho ${m.name}. Dán vào Zalo của ${m.name} nhé!`;
    markFundReminded(m.member_id);
    trackMonetizationEvent("fund_remind", `private_${fundRemindState.tone}`);
  }
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast(done))
    .catch(() => window.prompt("Copy tin nhắn:", text))
    .finally(() => renderFundRemind());
}

// ----- Sổ quỹ link: /?quy=<token> -----
// One message for the whole Zalo group. Whoever opens the link picks their own name once;
// that phone then shows only that member's balance, history and a QR for their amount.
// A phone keeps one name and a name opens on one phone (server rules, routes_fund_link).

const fundPublic = { token: "", data: null, amount: 0, busy: false };

function fundLinkUrl(f) {
  return f?.share_token ? `${window.location.origin}/?quy=${encodeURIComponent(f.share_token)}` : "";
}

async function ensureFundLink(reset = false) {
  const f = fundData();
  if (!f) return "";
  if (f.share_token && !reset) return f.share_token;
  try {
    const data = await api("/api/fund/share", { method: "POST", body: JSON.stringify({ reset }) });
    fundState.data = data;
    renderFundCard();
    return data.share_token || "";
  } catch (err) {
    showToast(err.message);
    return "";
  }
}

function fundClaimTime(at) {
  const m = String(at || "").match(/^\d{4}-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
  return m ? `lúc ${m[3]}:${m[4]} · ${m[2]}/${m[1]}` : "";
}

async function fundPublicApi(path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", "X-Device-Key": signupDeviceKey(), ...(options.headers || {}) },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(errorDetail(data, "Có lỗi xảy ra, thử lại nhé."));
  return data;
}

function fundPublicDefaultAmount() {
  const d = fundPublic.data;
  const me = d?.me;
  if (!me) return 0;
  return Number(me.suggest) || (me.status !== "ok" ? Number(d.monthly_amount) || 0 : 0);
}

async function openPublicFund(token) {
  fundPublic.token = String(token || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!fundPublic.token) return;
  openModal("modal-fund-public");
  const body = document.getElementById("fund-public-body");
  body.innerHTML = `<p class="muted small">Đang mở sổ quỹ…</p>`;
  try {
    fundPublic.data = await fundPublicApi(`/api/public/fund/${fundPublic.token}`);
    trackMonetizationEvent("fund_link_view", fundPublic.data.me ? "statement" : "pick");
  } catch (err) {
    fundPublic.data = null;
    body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  fundPublic.amount = fundPublicDefaultAmount();
  renderPublicFund();
}

function fundPublicSummaryHtml(d) {
  const s = d.summary || {};
  const parts = [`Quỹ nhóm đang có <strong>${s.cash < 0 ? "−" : ""}${vnd(Math.abs(s.cash || 0))}</strong>`];
  if (s.avg_session_cost) parts.push(`mỗi buổi ~${vnd(s.avg_session_cost)} · ${fundSessionsLeftText(s)}`);
  return `<div class="fundpub-summary">
    <span>${parts.join(" · ")}</span>
    ${s.people ? `<span>✅ ${s.ready}/${s.people} bạn đã đủ quỹ cho buổi tới</span>` : ""}
  </div>`;
}

function fundPublicFootHtml() {
  if (state.group) return "";
  return `<div class="signup-cta">
    <p>Nhóm bạn cũng chia tiền sân, cầu, quỹ… bằng <strong>SmashPay</strong> — miễn phí.</p>
    <div class="signup-cta-actions"><button type="button" class="btn btn-secondary btn-sm" data-fundpub-cta>Tạo nhóm của bạn</button></div>
  </div>`;
}

function fundPublicPayDynHtml() {
  const d = fundPublic.data;
  const me = d.me;
  const h = d.holder;
  const amt = Number(fundPublic.amount) || 0;
  const bank = h.bank_id && h.account_no;
  const qr =
    bank && amt >= 1000
      ? `<img class="fundpub-qr" alt="Mã VietQR ${vnd(amt)}" src="${escapeHtml(
          buildVietQrUrl({
            bankId: h.bank_id,
            accountNo: h.account_no,
            accountName: h.account_name || removeVietnameseTones(h.name).toUpperCase(),
            amount: amt,
            addInfo: me.transfer_note,
          })
        )}" />`
      : "";
  const acc = bank
    ? `<div class="fundpub-acc">
        <span><strong>${escapeHtml(h.bank_id)} · ${escapeHtml(h.account_no)}</strong>${h.account_name ? ` · ${escapeHtml(h.account_name)}` : ""}
          <small>Thủ quỹ ${escapeHtml(h.name)} · nội dung: ${escapeHtml(me.transfer_note)}</small></span>
        <button type="button" class="btn btn-ghost btn-xs" data-fundpub-copy="acc">Copy STK</button>
      </div>`
    : `<p class="muted small">Chuyển cho thủ quỹ ${escapeHtml(h.name)} như mọi khi nhé (thủ quỹ chưa có số tài khoản trong app).</p>`;
  const claims = [
    ...(me.confirmed || []).map((c) => `<li class="is-done">✅ ${escapeHtml(h.name)} đã nhận <strong>${vnd(c.amount)}</strong></li>`),
    ...(me.pending || []).map(
      (c) => `<li>⏳ Đã báo chuyển <strong>${vnd(c.amount)}</strong> ${fundClaimTime(c.created_at)} · chờ ${escapeHtml(h.name)} xác nhận
        <button type="button" class="btn-link-tip" data-fundpub-cancel="${c.id}">Hủy</button></li>`
    ),
  ];
  return `${qr}${acc}
    <button type="button" class="btn btn-primary fundpub-paid" data-fundpub-paid ${amt >= 1000 ? "" : "disabled"}>Mình đã chuyển${amt >= 1000 ? ` ${vnd(amt)}` : ""}</button>
    <small class="muted fundpub-paid-hint">Bấm sau khi chuyển xong — ${escapeHtml(h.name)} kiểm tra tài khoản rồi xác nhận, số dư của bạn tự cập nhật.</small>
    ${claims.length ? `<ul class="fundpub-claims">${claims.join("")}</ul>` : ""}`;
}

function renderPublicFund() {
  const d = fundPublic.data;
  const body = document.getElementById("fund-public-body");
  if (!d || !body) return;
  if (!d.me) {
    body.innerHTML = `
      <div class="fundpub-hello">
        ${iconImg("piggy", "ico-lg")}
        <div><h4>Quỹ cầu lông ${escapeHtml(d.group_name)}</h4><p>Bạn là ai? Chọn tên mình để xem số dư quỹ và mã QR đúng số tiền của bạn.</p></div>
      </div>
      ${
        d.names.length
          ? `<div class="fundpub-names">${d.names
              .map(
                (n) => `<button type="button" class="fundpub-name" data-fundpub-pick="${n.id}" ${n.taken ? "disabled" : ""}>
                  <span class="avatar-sm" style="${getAvatarStyle(n.name, n.id)}">${getInitials(n.name)}</span>
                  <span>${escapeHtml(n.name)}${n.taken ? `<small>đã có máy mở</small>` : ""}</span>
                </button>`
              )
              .join("")}</div>`
          : `<p class="muted small">Nhóm chưa có thành viên.</p>`
      }
      <p class="fundpub-privacy">🔒 Mỗi máy chỉ mở được sổ của <strong>1 người</strong>, và sổ của bạn chỉ mở được trên máy của bạn — không ai xem được số tiền của người khác. Chọn nhầm thì nhờ thủ quỹ bấm “Mở lại”.</p>
      ${fundPublicSummaryHtml(d)}
      ${fundPublicFootHtml()}`;
    return;
  }
  const me = d.me;
  const tone = me.balance < 0 ? "owing" : me.status === "low" ? "low" : "ok";
  let msg;
  if (me.balance < 0) msg = `Bạn đang thiếu quỹ ${vnd(-me.balance)} — nộp thêm giúp nhóm nhé.`;
  else if (me.status === "low")
    msg = me.balance > 0
      ? `Còn ${vnd(me.balance)}, chưa đủ cho buổi tới (phần của bạn mỗi buổi ~${vnd(me.avg_cost)}).`
      : "Phần quỹ của bạn đã hết — nộp thêm để đánh buổi tới nhé.";
  else if (me.balance > 0 && me.avg_cost > 0) msg = `Đủ khoảng ${Math.floor(me.balance / me.avg_cost)} buổi nữa. Cảm ơn bạn! 🙌`;
  else if (me.balance > 0) msg = "Cảm ơn bạn đã góp quỹ! 🙌";
  else msg = "Bạn chưa có khoản quỹ nào.";

  const options = [];
  if (me.suggest) options.push([Number(me.suggest), `Nên nộp ${vnd(me.suggest)}`]);
  if (d.monthly_amount && Number(d.monthly_amount) !== Number(me.suggest)) options.push([Number(d.monthly_amount), `Mức của nhóm ${vnd(d.monthly_amount)}`]);
  const custom = fundPublic.amount && !options.some((o) => o[0] === fundPublic.amount) ? fundPublic.amount : "";
  const pay = d.holder
    ? `<section class="fundpub-pay">
        <h5>${tone === "ok" ? "Nộp thêm quỹ" : "Nộp quỹ"}</h5>
        <div class="fundpub-amounts">
          ${options
            .map(([a, label]) => `<button type="button" class="advisor-chip ${a === fundPublic.amount ? "active" : ""}" data-fundpub-amount="${a}">${label}</button>`)
            .join("")}
          <label class="fundpub-custom"><span>Số khác</span><input id="fundpub-amount" type="number" inputmode="numeric" min="1000" step="1000" placeholder="VD 200000" value="${custom}" /></label>
        </div>
        <div id="fundpub-pay-dyn" class="fundpub-pay-dyn">${fundPublicPayDynHtml()}</div>
      </section>`
    : `<p class="fund-remind-hint">Nhóm chưa chọn thủ quỹ — hỏi trưởng nhóm nộp cho ai nhé.</p>`;
  const hist = me.history.length
    ? `<ul class="fund-history fundpub-history">${me.history
        .map((x) => {
          const label = x.kind === "deposit" ? "Nộp quỹ" : x.kind === "withdraw" ? "Rút / nhận lại" : x.title || "Buổi chơi";
          const sub = x.kind === "session" ? (x.amount < 0 ? "phần của bạn trong buổi" : "bạn đã ứng tiền buổi này") : x.note;
          return `<li>
            <span class="fund-h-date">${escapeHtml(shortDateVi(x.date))}</span>
            <span class="fund-h-main"><strong>${escapeHtml(label)}</strong>${sub ? `<small>${escapeHtml(sub)}</small>` : ""}</span>
            <span class="fund-h-amt ${x.amount < 0 ? "is-neg" : "is-pos"}">${signedVnd(x.amount)}</span>
          </li>`;
        })
        .join("")}</ul>`
    : `<p class="muted small">Chưa có khoản nào.</p>`;
  body.innerHTML = `
    <div class="fundpub-me">
      <span class="avatar-sm" style="${getAvatarStyle(me.name, me.member_id)}">${getInitials(me.name)}</span>
      <div><small>Sổ quỹ ${escapeHtml(d.group_name)}</small><h4>${escapeHtml(me.name)}</h4></div>
    </div>
    <div class="fundpub-balance is-${tone}">
      <small>Số dư quỹ của bạn</small>
      <strong>${signedVnd(me.balance)}</strong>
      <span>${msg}</span>
    </div>
    ${pay}
    <section class="fundpub-hist-wrap"><h5>Các khoản của bạn</h5>${hist}</section>
    ${fundPublicSummaryHtml(d)}
    <p class="fundpub-privacy">🔒 Chỉ máy này xem được sổ quỹ của ${escapeHtml(me.name)}. Không phải bạn? Nhờ thủ quỹ bấm “Mở lại”.</p>
    ${fundPublicFootHtml()}`;
}

function refreshFundPublicPay() {
  const dyn = document.getElementById("fundpub-pay-dyn");
  if (dyn && fundPublic.data?.me && fundPublic.data.holder) dyn.innerHTML = fundPublicPayDynHtml();
}

function bindPublicFundEvents() {
  const body = document.getElementById("fund-public-body");
  if (!body) return;
  body.addEventListener("input", (e) => {
    if (e.target.id !== "fundpub-amount") return;
    fundPublic.amount = Math.max(0, Math.round(Number(e.target.value) || 0));
    body.querySelectorAll("[data-fundpub-amount]").forEach((b) => b.classList.toggle("active", Number(b.dataset.fundpubAmount) === fundPublic.amount));
    refreshFundPublicPay();
  });
  body.addEventListener("click", async (e) => {
    const d = fundPublic.data;
    const pick = e.target.closest("[data-fundpub-pick]");
    if (pick && d) {
      const n = d.names.find((x) => x.id === Number(pick.dataset.fundpubPick));
      if (!n || !confirm(`Bạn là ${n.name}?\nSau khi chọn, máy này chỉ xem được sổ quỹ của ${n.name} — không đổi sang tên khác được.`)) return;
      try {
        fundPublic.data = await fundPublicApi(`/api/public/fund/${fundPublic.token}/me`, {
          method: "POST",
          body: JSON.stringify({ member_id: n.id, device_key: signupDeviceKey() }),
        });
        fundPublic.amount = fundPublicDefaultAmount();
        renderPublicFund();
      } catch (err) {
        showToast(err.message);
        openPublicFund(fundPublic.token);
      }
      return;
    }
    const amount = e.target.closest("[data-fundpub-amount]");
    if (amount) {
      fundPublic.amount = Number(amount.dataset.fundpubAmount) || 0;
      const input = document.getElementById("fundpub-amount");
      if (input) input.value = "";
      body.querySelectorAll("[data-fundpub-amount]").forEach((b) => b.classList.toggle("active", b === amount));
      return refreshFundPublicPay();
    }
    if (e.target.closest("[data-fundpub-copy]") && d?.holder?.account_no) {
      trackMonetizationEvent("fund_link_copy", "acc");
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(d.holder.account_no) : Promise.reject())
        .then(() => showToast("Đã copy số tài khoản"))
        .catch(() => window.prompt("Số tài khoản:", d.holder.account_no));
      return;
    }
    if (e.target.closest("[data-fundpub-paid]")) {
      const amt = Number(fundPublic.amount) || 0;
      if (amt < 1000 || fundPublic.busy) return;
      fundPublic.busy = true;
      try {
        fundPublic.data = await fundPublicApi(`/api/public/fund/${fundPublic.token}/me/paid`, {
          method: "POST",
          body: JSON.stringify({ device_key: signupDeviceKey(), amount: amt }),
        });
        renderPublicFund();
        showToast(`Đã báo thủ quỹ ${fundPublic.data.holder?.name || ""}. Cảm ơn bạn! 🙏`);
      } catch (err) {
        showToast(err.message);
      } finally {
        fundPublic.busy = false;
      }
      return;
    }
    const cancel = e.target.closest("[data-fundpub-cancel]");
    if (cancel) {
      try {
        fundPublic.data = await fundPublicApi(`/api/public/fund/${fundPublic.token}/me/paid/${cancel.dataset.fundpubCancel}/cancel`, {
          method: "POST",
          body: JSON.stringify({ device_key: signupDeviceKey() }),
        });
        renderPublicFund();
      } catch (err) {
        showToast(err.message);
      }
      return;
    }
    if (e.target.closest("[data-fundpub-cta]")) {
      trackMonetizationEvent("fund_link_view", "cta_group");
      closeModal("modal-fund-public");
      openGroupGate();
    }
  });
}

// ----- One session paid through the fund -----

function sessionFundSig() {
  const c = state.current;
  if (!c) return "";
  const f = fundData();
  return JSON.stringify([
    c.session.id,
    c.session.fund_applied_at || "",
    (c.summary?.member_summaries || []).map((m) => [m.member_id, m.net, m.paid]),
    f?.holder?.member_id || 0,
    Boolean(f?.has_fund),
    Boolean(f?.can_edit),
  ]);
}

async function refreshSessionFund(force = false) {
  if (!state.current || !fundData()?.has_fund) {
    fundState.sessionStatus = null;
    renderSessionFund();
    return;
  }
  const sig = sessionFundSig();
  if (!force && sig === fundState.sessionSig && fundState.sessionStatus?.session_id === state.current.session.id) {
    renderSessionFund();
    return;
  }
  fundState.sessionSig = sig;
  const sessionId = state.current.session.id;
  try {
    const status = await api(`/api/sessions/${sessionId}/fund`);
    if (state.current?.session.id === sessionId) fundState.sessionStatus = status;
  } catch (_) {
    fundState.sessionStatus = null;
  }
  renderSessionFund();
}

function renderSessionFund() {
  const box = document.getElementById("session-fund-box");
  if (!box) return;
  const f = fundData();
  const c = state.current;
  const hide = () => {
    box.classList.add("hidden");
    box.innerHTML = "";
  };
  if (!c || !f) return hide();
  const settlements = c.settlements || [];
  if (!f.has_fund) {
    if (!settlements.some((s) => !s.is_paid)) return hide();
    box.innerHTML = `<button type="button" class="fund-hint" data-fund-goto>${iconImg("piggy")} <span>Nhóm có quỹ chung? Trừ quỹ thay vì chuyển khoản từng người</span> <span aria-hidden="true">→</span></button>`;
    box.classList.remove("hidden");
    return;
  }
  const st = fundState.sessionStatus;
  if (!st || st.session_id !== c.session.id) return hide();
  if (st.applied) {
    box.innerHTML = `
      <div class="fund-applied ${st.outdated ? "is-outdated" : ""}">
        ${iconImg("piggy", "ico-lg")}
        <div class="fund-applied-text">
          <strong>${st.outdated ? "Chi phí đã đổi sau khi trừ quỹ" : "Buổi này đã trừ quỹ nhóm"}</strong>
          <small>${
            st.outdated
              ? "Bấm cập nhật để trừ lại theo số mới."
              : "Không ai cần chuyển khoản — số dư quỹ của từng người đã được cập nhật."
          }</small>
        </div>
        <div class="fund-applied-actions">
          ${st.outdated && st.can_edit ? `<button type="button" class="btn btn-primary btn-xs" data-fund-apply>Cập nhật trừ quỹ</button>` : ""}
          <button type="button" class="btn btn-ghost btn-xs" data-fund-undo>Hoàn tác</button>
        </div>
      </div>
      ${
        !st.outdated && f.outlook && f.outlook.low && f.outlook.avg_session_cost
          ? `<div class="fund-low fund-low-session" role="status">
              ${iconImg("piggy")}
              <div class="fund-low-text">
                <strong>Quỹ còn ${f.cash < 0 ? "−" : ""}${vnd(Math.abs(f.cash))} — ${fundSessionsLeftText(f.outlook)}</strong>
                <span>${fundNeedsTopup(f).length} người nên nộp thêm trước buổi tới.</span>
              </div>
              <button type="button" class="btn btn-primary btn-xs" data-fund-remind="session">Nhắc nộp quỹ</button>
            </div>`
          : ""
      }`;
    box.classList.remove("hidden");
    return;
  }
  // Transfers already ticked off by hand: the session was settled outside the fund.
  if (settlements.length && settlements.every((s) => s.is_paid)) return hide();
  if (!st.changes.length && !st.cash_change) return hide();
  box.innerHTML = `
    <div class="fund-plan">
      <div class="fund-plan-head">
        ${iconImg("piggy", "ico-lg")}
        <div>
          <strong>Trừ quỹ nhóm thay vì chuyển khoản</strong>
          <small>Mỗi người bị trừ phần của mình vào số dư quỹ${
            st.holder && st.cash_change
              ? `; thủ quỹ ${escapeHtml(st.holder.name)} chi ${vnd(-st.cash_change)} từ tiền quỹ`
              : "; ai đã ứng tiền được cộng lại vào số dư quỹ"
          }.</small>
        </div>
      </div>
      <ul class="fund-plan-list">${st.changes
        .map((x) => `<li><span>${escapeHtml(x.name)}</span><span class="${x.change < 0 ? "is-neg" : "is-pos"}">${signedVnd(x.change)}</span></li>`)
        .join("")}</ul>
      ${st.balanced ? "" : `<p class="warning-banner">Số tiền buổi này chưa cân — xem cảnh báo phía trên trước khi trừ quỹ.</p>`}
      ${
        st.can_edit
          ? `<button type="button" class="btn btn-primary btn-sm" data-fund-apply ${st.balanced ? "" : "disabled"}>Trừ quỹ cho buổi này</button>`
          : fundLockHtml()
      }
    </div>`;
  box.classList.remove("hidden");
}

async function applySessionFund() {
  const st = fundState.sessionStatus;
  if (!st || !state.current || fundState.busy) return;
  const ask = st.applied
    ? "Trừ quỹ lại theo chi phí mới của buổi này?"
    : "Trừ quỹ cho buổi này? Các lượt chuyển khoản sẽ được đánh dấu xong vì mọi người trả qua quỹ.";
  if (!confirm(ask)) return;
  fundState.busy = true;
  try {
    const res = await api(`/api/sessions/${state.current.session.id}/fund`, { method: "POST" });
    state.current = res.session;
    fundState.sessionStatus = res.fund;
    fundState.sessionSig = sessionFundSig();
    renderCurrentSession();
    showToast("Đã trừ quỹ — buổi này không ai cần chuyển khoản.");
    await Promise.all([loadSessions(), loadFund()]);
  } catch (err) {
    showToast(err.message);
  } finally {
    fundState.busy = false;
  }
}

async function undoSessionFund() {
  if (!state.current || fundState.busy) return;
  if (!confirm("Hoàn tác trừ quỹ của buổi này? Số dư quỹ trở lại như trước, các lượt chuyển khoản mở lại.")) return;
  fundState.busy = true;
  try {
    const res = await api(`/api/sessions/${state.current.session.id}/fund`, { method: "DELETE" });
    state.current = res.session;
    fundState.sessionStatus = res.fund;
    fundState.sessionSig = sessionFundSig();
    renderCurrentSession();
    showToast("Đã hoàn tác trừ quỹ.");
    await Promise.all([loadSessions(), loadFund()]);
  } catch (err) {
    showToast(err.message);
  } finally {
    fundState.busy = false;
  }
}

// =========================================
// SHUTTLE STOCK (KHO CẦU)
// =========================================

const shuttleState = {
  data: null,
  groupId: null,
  session: null, // GET /api/sessions/{id}/shuttles for state.current
  sessionSig: "",
  draft: null, // count typed in the session box, before saving
  editing: false,
  busy: false,
  historyOpen: false,
};
const SHUTTLE_PAYER_KEY = "smashpay.shuttlePayer";

function shuttleData() {
  return state.group && shuttleState.groupId === state.group.id ? shuttleState.data : null;
}

async function loadShuttles() {
  if (!state.group) {
    shuttleState.data = null;
    shuttleState.groupId = null;
    shuttleState.session = null;
    renderShuttleCard();
    renderSessionShuttles();
    return;
  }
  const groupId = state.group.id;
  try {
    const data = await api("/api/shuttles");
    if (!state.group || state.group.id !== groupId) return;
    shuttleState.data = data;
    shuttleState.groupId = groupId;
  } catch (_) {}
  renderShuttleCard();
  refreshSessionShuttles(true);
}

function shuttleCostOfFirst(count, price, perTube) {
  if (count <= 0 || perTube <= 0) return 0;
  return Math.floor((2 * count * price + perTube) / (2 * perTube));
}

// Same rule as shuttle_stock.allocate on the server: oldest tube first, priced on the
// running count of each tube.
function shuttlePreview(batches, count) {
  let left = Math.max(0, Math.floor(Number(count) || 0));
  const lines = [];
  for (const b of batches || []) {
    if (left <= 0) break;
    const take = Math.min(left, Math.max(0, b.remaining));
    if (take <= 0) continue;
    const used = Number(b.used_before) || 0;
    lines.push({
      ...b,
      count: take,
      amount: shuttleCostOfFirst(used + take, b.price_per_tube, b.per_tube) - shuttleCostOfFirst(used, b.price_per_tube, b.per_tube),
    });
    left -= take;
  }
  return { lines, short: left, amount: lines.reduce((sum, l) => sum + l.amount, 0) };
}

function shuttlePayersText(lines) {
  const byName = new Map();
  for (const l of lines) {
    const name = l.payer_name || "người mua";
    byName.set(name, (byName.get(name) || 0) + l.amount);
  }
  return [...byName.entries()].map(([name, amount]) => `${escapeHtml(name)} được hoàn ${vnd(amount)}`).join(" · ");
}

function shuttleTubesText(count, perTube = 12) {
  const tubes = Math.floor(count / perTube);
  const rest = count % perTube;
  if (!tubes) return "";
  return `≈ ${tubes} ống${rest ? ` ${rest} quả` : ""}`;
}

function shuttleShopAffiliate() {
  const list = Array.isArray(state.monetization?.affiliates) ? state.monetization.affiliates : [];
  return list.find((a) => a && a.id === "shuttle" && a.url) || null;
}

function renderShuttleCard() {
  const card = document.getElementById("shuttle-card");
  if (!card) return;
  if (!state.group) {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  const d = shuttleData();
  const head = (sub) => `
    <div class="fund-head">
      ${iconImg("tube", "ico-lg")}
      <div class="fund-head-text">
        <h3>Kho cầu</h3>
        <p class="muted small">${sub}</p>
      </div>
    </div>`;
  if (!d || !d.batches.length) {
    card.innerHTML = `
      ${head("Nhóm mua cầu theo ống? Ghi vào kho — mỗi buổi chỉ cần nhập số quả đã dùng, app tự tính tiền cầu và trả lại cho người bỏ tiền mua.")}
      <ol class="fund-steps">
        <li>Ghi lần mua: loại cầu, số ống, giá mỗi ống, ai trả tiền.</li>
        <li>Đánh xong, trong buổi chơi chọn <strong>số quả đã dùng</strong> → app thêm khoản tiền cầu chia đều.</li>
        <li>Kho sắp hết, app nhắc mua thêm.</li>
      </ol>
      <div class="fund-actions">
        <button type="button" class="btn btn-primary btn-sm" data-shuttle-add>+ Ghi lần mua cầu</button>
      </div>`;
    return;
  }
  const shop = shuttleShopAffiliate();
  const low = d.low
    ? `<div class="shuttle-low">
        <strong>${d.stock ? `Kho chỉ còn ${d.stock} quả` : "Kho cầu đã hết"}</strong>
        <span>Mua thêm cho buổi tới nhé.</span>
        <span class="shuttle-low-actions">
          ${
            shop
              ? `<a class="btn btn-primary btn-xs" href="${escapeHtml(shop.url)}" target="_blank" rel="noopener noreferrer sponsored" data-monetize-event="affiliate_click" data-monetize-target="shuttle">${escapeHtml(shop.cta_text || "Mua cầu")} ↗</a><small class="ad-label">Link tiếp thị</small>`
              : ""
          }
          ${advisorEnabled() ? `<button type="button" class="btn btn-secondary btn-xs" data-shuttle-advice>Nên mua cầu nào?</button>` : ""}
        </span>
      </div>`
    : "";
  const batches = d.batches
    .map((b) => {
      const pct = b.quantity ? Math.round((100 * b.remaining) / b.quantity) : 0;
      return `
        <li class="shuttle-batch${b.closed ? " is-closed" : ""}">
          <div class="shuttle-batch-top">
            <strong>${escapeHtml(b.brand || "Cầu")}</strong>
            <span class="muted small">${escapeHtml(shortDateVi(b.bought_on))} · ${b.tubes} ống × ${vnd(b.price_per_tube)} · ${escapeHtml(b.payer_name || "?")} trả</span>
          </div>
          <div class="shuttle-batch-bar" title="Còn ${b.remaining}/${b.quantity} quả"><i style="width:${pct}%"></i></div>
          <div class="shuttle-batch-bottom">
            <span>${b.closed ? "Đã hết" : `Còn <b>${b.remaining}</b>/${b.quantity} quả`} · ~${vnd(b.unit_price)}/quả</span>
            <span class="shuttle-batch-actions">
              ${
                b.closed
                  ? `<button type="button" class="btn btn-ghost btn-xs" data-shuttle-close="${b.id}" data-closed="0">Mở lại</button>`
                  : b.remaining
                  ? `<button type="button" class="btn btn-ghost btn-xs" data-shuttle-close="${b.id}" data-closed="1" title="Phần còn lại bị hỏng / thất lạc">Đã hết</button>`
                  : ""
              }
              ${b.used ? "" : `<button type="button" class="btn btn-ghost-danger btn-xs" data-shuttle-delete="${b.id}">Xóa</button>`}
            </span>
          </div>
        </li>`;
    })
    .join("");
  const recent = d.recent.length
    ? `<details class="shuttle-history"${shuttleState.historyOpen ? " open" : ""} data-shuttle-history>
        <summary>Các buổi đã dùng (${d.used_total} quả · ${vnd(d.spent_total)})</summary>
        <ul>${d.recent
          .map(
            (r) => `<li>
              <button type="button" class="btn-link-tip" data-shuttle-open-session="${r.session_id}">${escapeHtml(r.title)}</button>
              <span class="muted small">${escapeHtml(shortDateVi(String(r.played_at).slice(0, 10)))}</span>
              <span>${r.count} quả · ${vnd(r.amount)}</span>
            </li>`
          )
          .join("")}</ul>
      </details>`
    : "";
  const outlook = d.avg_per_session
    ? `Mỗi buổi ~${String(d.avg_per_session).replace(".", ",")} quả${
        d.sessions_left == null ? "" : d.sessions_left ? ` · đủ khoảng <strong>${d.sessions_left} buổi</strong>` : " · <strong>chưa đủ 1 buổi</strong>"
      }`
    : "Dùng thử 1 buổi để app ước tính còn đủ bao nhiêu buổi.";
  card.innerHTML = `
    ${head(outlook)}
    <div class="shuttle-stock${d.low ? " is-low" : ""}">
      <span class="shuttle-stock-num">${d.stock}</span>
      <span class="shuttle-stock-unit">quả còn trong kho<br /><small>${shuttleTubesText(d.stock)}</small></span>
      <button type="button" class="btn btn-primary btn-sm" data-shuttle-add>+ Mua thêm</button>
    </div>
    ${low}
    <ul class="shuttle-batches">${batches}</ul>
    ${recent}`;
}

function sessionShuttleSig() {
  const c = state.current;
  if (!c) return "";
  const d = shuttleData();
  return JSON.stringify([c.session.id, c.session.updated_at || "", d ? d.stock : -1, d ? d.batches.length : -1]);
}

async function refreshSessionShuttles(force = false) {
  const c = state.current;
  const d = shuttleData();
  if (!c || !d || !d.batches.length) {
    shuttleState.session = null;
    renderSessionShuttles();
    return;
  }
  const sig = sessionShuttleSig();
  if (!force && sig === shuttleState.sessionSig && shuttleState.session?.session_id === c.session.id) {
    renderSessionShuttles();
    return;
  }
  if (shuttleState.session?.session_id !== c.session.id) {
    shuttleState.draft = null;
    shuttleState.editing = false;
  }
  shuttleState.sessionSig = sig;
  const sessionId = c.session.id;
  try {
    const st = await api(`/api/sessions/${sessionId}/shuttles`);
    if (state.current?.session.id === sessionId) shuttleState.session = st;
  } catch (_) {
    shuttleState.session = null;
  }
  renderSessionShuttles();
  renderQuickSplit(); // the "Chia tiền nhanh" card shows the shuttle count box once the stock is known
}

function shuttleDraftCount(st) {
  if (shuttleState.draft != null) return shuttleState.draft;
  return st.applied ? st.applied.count : Math.min(st.suggested || 0, st.available);
}

function shuttlePreviewHtml(st, count) {
  if (!count) return `<span class="muted">Chọn số quả cầu trong kho đã dùng ở buổi này.</span>`;
  const p = shuttlePreview(st.batches, count);
  if (p.short) return `<span class="shuttle-warn">Kho chỉ còn ${st.available} quả.</span>`;
  const people = st.participants || 0;
  return `<strong>${vnd(p.amount)}</strong>${
    people ? ` · chia đều ${people} người (~${vnd(Math.round(p.amount / people))}/người)` : ""
  }<br /><small>${shuttlePayersText(p.lines)}</small>`;
}

function renderSessionShuttles() {
  const box = document.getElementById("session-shuttle-box");
  if (!box) return;
  const c = state.current;
  const d = shuttleData();
  const hide = () => {
    box.classList.add("hidden");
    box.innerHTML = "";
  };
  if (!c || !state.group) return hide();
  if (!d || !d.batches.length) {
    const hasShuttle = (c.expenses || []).some((e) => e.category === "shuttle");
    if (!d || hasShuttle || !(c.participants || []).length) return hide();
    box.innerHTML = `<button type="button" class="fund-hint shuttle-hint" data-shuttle-goto>${iconImg("tube")} <span>Nhóm mua cầu theo ống? Ghi vào Kho cầu để mỗi buổi chỉ cần chọn số quả</span> <span aria-hidden="true">→</span></button>`;
    box.classList.remove("hidden");
    return;
  }
  const st = shuttleState.session;
  if (!st || st.session_id !== c.session.id) return hide();
  if (st.applied && !shuttleState.editing) {
    box.innerHTML = `
      <div class="shuttle-applied">
        ${iconImg("tube", "ico-lg")}
        <div class="shuttle-applied-text">
          <strong>Đã lấy ${st.applied.count} quả trong kho · ${vnd(st.applied.amount)}</strong>
          <small>${shuttlePayersText(st.applied.lines)} · kho còn ${st.available - st.applied.count} quả</small>
        </div>
        <div class="shuttle-applied-actions">
          <button type="button" class="btn btn-secondary btn-xs" data-shuttle-edit>Sửa số quả</button>
          <button type="button" class="btn btn-ghost btn-xs" data-shuttle-clear>Bỏ</button>
        </div>
      </div>`;
    box.classList.remove("hidden");
    return;
  }
  if (!st.available && !st.applied) {
    box.innerHTML = `
      <div class="shuttle-applied is-empty">
        ${iconImg("tube", "ico-lg")}
        <div class="shuttle-applied-text">
          <strong>Kho cầu đã hết</strong>
          <small>Ghi lần mua mới để tính tiền cầu theo số quả.</small>
        </div>
        <div class="shuttle-applied-actions">
          <button type="button" class="btn btn-secondary btn-xs" data-shuttle-goto>Mở Kho cầu</button>
        </div>
      </div>`;
    box.classList.remove("hidden");
    return;
  }
  const count = shuttleDraftCount(st);
  box.innerHTML = `
    <div class="shuttle-use">
      <div class="shuttle-use-head">
        ${iconImg("tube", "ico-lg")}
        <div>
          <strong>Buổi này dùng bao nhiêu quả cầu trong kho?</strong>
          <small>Kho còn ${st.available} quả${st.suggested ? ` · mọi lần khoảng ${st.suggested} quả` : ""}</small>
        </div>
      </div>
      <div class="shuttle-stepper">
        <button type="button" class="btn btn-secondary" data-shuttle-step="-1" aria-label="Bớt 1 quả">−</button>
        <input type="number" id="input-shuttle-count" min="0" max="300" inputmode="numeric" value="${count}" aria-label="Số quả đã dùng" />
        <button type="button" class="btn btn-secondary" data-shuttle-step="1" aria-label="Thêm 1 quả">+</button>
        <span>quả</span>
      </div>
      <p class="shuttle-preview" id="shuttle-preview">${shuttlePreviewHtml(st, count)}</p>
      <div class="shuttle-use-actions">
        <button type="button" class="btn btn-primary btn-sm" data-shuttle-apply>${st.applied ? "Cập nhật tiền cầu" : "Ghi tiền cầu vào buổi"}</button>
        ${st.applied ? `<button type="button" class="btn btn-ghost btn-sm" data-shuttle-cancel>Hủy</button>` : ""}
      </div>
    </div>`;
  syncShuttleApplyButton();
  box.classList.remove("hidden");
}

function syncShuttleApplyButton() {
  const st = shuttleState.session;
  const btn = document.querySelector("#session-shuttle-box [data-shuttle-apply]");
  if (!st || !btn) return;
  const count = shuttleDraftCount(st);
  const short = shuttlePreview(st.batches, count).short;
  btn.disabled = shuttleState.busy || short > 0 || (!count && !st.applied) || (st.applied && count === st.applied.count);
}

function setShuttleDraft(value, rerenderInput = false) {
  const st = shuttleState.session;
  if (!st) return;
  // The +/− buttons stay inside the stock; a typed number above it shows a warning.
  let n = Math.max(0, Math.floor(Number(value) || 0));
  if (rerenderInput) n = Math.min(st.available, n);
  shuttleState.draft = n;
  if (rerenderInput) {
    const input = document.getElementById("input-shuttle-count");
    if (input) input.value = String(n);
  }
  const preview = document.getElementById("shuttle-preview");
  if (preview) preview.innerHTML = shuttlePreviewHtml(st, n);
  syncShuttleApplyButton();
}

async function saveSessionShuttles(count) {
  const c = state.current;
  if (!c || shuttleState.busy) return;
  shuttleState.busy = true;
  syncShuttleApplyButton();
  try {
    const res = await api(`/api/sessions/${c.session.id}/shuttles`, {
      method: "PUT",
      body: JSON.stringify(withSessionStamp({ count })),
    });
    state.current = res.session;
    shuttleState.session = res.shuttles;
    shuttleState.draft = null;
    shuttleState.editing = false;
    renderCurrentSession();
    showToast(count ? `Đã ghi ${count} quả cầu trong kho vào buổi.` : "Đã bỏ cầu trong kho khỏi buổi này.");
    await Promise.all([loadSessions(), loadShuttles()]);
  } catch (err) {
    showToast(err.message);
  } finally {
    shuttleState.busy = false;
    syncShuttleApplyButton();
  }
}

function openShuttleBatchModal() {
  if (!state.group) return openGroupGate(true);
  const members = (state.members || []).filter((m) => Number(m.is_active ?? 1) === 1);
  if (!members.length) {
    showToast("Thêm thành viên trước khi ghi kho cầu.");
    return;
  }
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem(SHUTTLE_PAYER_KEY) || "null");
  } catch (_) {}
  const lastBatch = shuttleData()?.batches?.[0];
  const preferred =
    (saved && saved.groupId === state.group.id && saved.payerId) ||
    lastBatch?.payer_id ||
    fundData()?.holder?.member_id ||
    members[0].id;
  const select = document.getElementById("input-shuttle-payer");
  select.innerHTML = members
    .map((m) => `<option value="${m.id}"${Number(m.id) === Number(preferred) ? " selected" : ""}>${escapeHtml(m.name)}</option>`)
    .join("");
  document.getElementById("input-shuttle-brand").value = lastBatch?.brand || "";
  document.getElementById("input-shuttle-tubes").value = "1";
  document.getElementById("input-shuttle-per-tube").value = String(lastBatch?.per_tube || 12);
  document.getElementById("input-shuttle-price").value = lastBatch ? String(lastBatch.price_per_tube) : "";
  document.getElementById("input-shuttle-date").value = localIsoDate();
  document.getElementById("input-shuttle-date").max = localIsoDate();
  document.getElementById("shuttle-batch-error").classList.add("hidden");
  updateShuttleBatchHint();
  openModal("modal-shuttle-batch");
}

function updateShuttleBatchHint() {
  const hint = document.getElementById("shuttle-batch-hint");
  if (!hint) return;
  const tubes = Number(document.getElementById("input-shuttle-tubes").value) || 0;
  const per = Number(document.getElementById("input-shuttle-per-tube").value) || 0;
  const price = Number(document.getElementById("input-shuttle-price").value) || 0;
  hint.textContent =
    tubes && per && price ? `${tubes * per} quả · tổng ${vnd(tubes * price)} · ~${vnd(Math.round(price / per))}/quả` : "";
}

async function submitShuttleBatch(e) {
  e.preventDefault();
  const err = document.getElementById("shuttle-batch-error");
  const payerId = Number(document.getElementById("input-shuttle-payer").value);
  const body = {
    brand: document.getElementById("input-shuttle-brand").value.trim(),
    tubes: Number(document.getElementById("input-shuttle-tubes").value) || 0,
    per_tube: Number(document.getElementById("input-shuttle-per-tube").value) || 12,
    price_per_tube: Number(document.getElementById("input-shuttle-price").value) || 0,
    payer_id: payerId,
    bought_on: document.getElementById("input-shuttle-date").value || "",
  };
  if (body.tubes < 1) {
    err.textContent = "Nhập số ống (ít nhất 1).";
    err.classList.remove("hidden");
    return;
  }
  if (!body.price_per_tube) {
    err.textContent = "Nhập giá mỗi ống để app tính tiền cầu mỗi buổi.";
    err.classList.remove("hidden");
    return;
  }
  const btn = document.getElementById("btn-shuttle-batch-save");
  btn.disabled = true;
  try {
    const data = await api("/api/shuttles/batches", { method: "POST", body: JSON.stringify(body) });
    try {
      localStorage.setItem(SHUTTLE_PAYER_KEY, JSON.stringify({ groupId: state.group.id, payerId }));
    } catch (_) {}
    shuttleState.data = data;
    shuttleState.groupId = state.group.id;
    closeModal("modal-shuttle-batch");
    renderShuttleCard();
    refreshSessionShuttles(true);
    showToast(`Đã thêm ${body.tubes * body.per_tube} quả vào kho cầu.`);
  } catch (ex) {
    err.textContent = ex.message;
    err.classList.remove("hidden");
  } finally {
    btn.disabled = false;
  }
}

async function shuttleCardAction(path, method, body) {
  try {
    const data = await api(path, { method, body: body ? JSON.stringify(body) : undefined });
    shuttleState.data = data;
    shuttleState.groupId = state.group.id;
    renderShuttleCard();
    refreshSessionShuttles(true);
  } catch (err) {
    showToast(err.message);
  }
}

function goToShuttleCard() {
  goToGroupCard("shuttle-card", "start");
}

function bindShuttleEvents() {
  document.getElementById("shuttle-card")?.addEventListener("click", (e) => {
    if (e.target.closest("[data-shuttle-add]")) return openShuttleBatchModal();
    if (e.target.closest("[data-shuttle-advice]")) return openAdvisor("shuttle_stock", "gear");
    const close = e.target.closest("[data-shuttle-close]");
    if (close) {
      const closing = close.dataset.closed === "1";
      if (closing && !confirm("Đánh dấu lần mua này đã hết? Số quả còn lại (hỏng / thất lạc) sẽ không tính vào kho nữa.")) return;
      return shuttleCardAction(`/api/shuttles/batches/${close.dataset.shuttleClose}/close`, "POST", { closed: closing });
    }
    const del = e.target.closest("[data-shuttle-delete]");
    if (del) {
      if (!confirm("Xóa lần mua cầu này khỏi kho?")) return;
      return shuttleCardAction(`/api/shuttles/batches/${del.dataset.shuttleDelete}`, "DELETE");
    }
    const open = e.target.closest("[data-shuttle-open-session]");
    if (open) {
      openSession(Number(open.dataset.shuttleOpenSession))
        .then(() => switchTab("session"))
        .catch((err) => showToast(err.message));
    }
  });
  document.getElementById("shuttle-card")?.addEventListener(
    "toggle",
    (e) => {
      if (e.target.matches?.("[data-shuttle-history]")) shuttleState.historyOpen = e.target.open;
    },
    true
  );
  const box = document.getElementById("session-shuttle-box");
  box?.addEventListener("click", (e) => {
    if (e.target.closest("[data-shuttle-goto]")) return goToShuttleCard();
    const step = e.target.closest("[data-shuttle-step]");
    if (step) return setShuttleDraft(shuttleDraftCount(shuttleState.session) + Number(step.dataset.shuttleStep), true);
    if (e.target.closest("[data-shuttle-apply]")) return saveSessionShuttles(shuttleDraftCount(shuttleState.session));
    if (e.target.closest("[data-shuttle-edit]")) {
      shuttleState.editing = true;
      shuttleState.draft = null;
      return renderSessionShuttles();
    }
    if (e.target.closest("[data-shuttle-cancel]")) {
      shuttleState.editing = false;
      shuttleState.draft = null;
      return renderSessionShuttles();
    }
    if (e.target.closest("[data-shuttle-clear]")) {
      if (!confirm("Bỏ tiền cầu trong kho khỏi buổi này? Số quả được trả lại kho.")) return;
      return saveSessionShuttles(0);
    }
  });
  box?.addEventListener("input", (e) => {
    if (e.target.id === "input-shuttle-count") setShuttleDraft(e.target.value);
  });
  box?.addEventListener("keydown", (e) => {
    if (e.target.id === "input-shuttle-count" && e.key === "Enter") {
      e.preventDefault();
      const btn = box.querySelector("[data-shuttle-apply]");
      if (btn && !btn.disabled) btn.click();
    }
  });
  document.getElementById("form-shuttle-batch")?.addEventListener("submit", submitShuttleBatch);
  ["input-shuttle-tubes", "input-shuttle-per-tube", "input-shuttle-price"].forEach((id) =>
    document.getElementById(id)?.addEventListener("input", updateShuttleBatchHint)
  );
}

// ---------- Tự đánh dấu khi tiền về (SePay webhook, api/routes_autopay.py) ----------
// The owner links the bank account of whoever receives the money; notes the app writes for
// money going there start with a code "SP" + 8 digits, and SePay reports each transfer.

const autopayState = { data: null, groupId: null, busy: false, guideOpen: {} };
const SEPAY_URL = "https://my.sepay.vn";

function autopayData() {
  return state.group && autopayState.groupId === state.group.id ? autopayState.data : null;
}

async function loadAutopay() {
  if (!state.group) {
    autopayState.data = null;
    autopayState.groupId = null;
    renderAutopayCard();
    return;
  }
  const groupId = state.group.id;
  try {
    const data = await api("/api/autopay");
    if (!state.group || state.group.id !== groupId) return;
    autopayState.data = data;
    autopayState.groupId = groupId;
  } catch (_) {}
  renderAutopayCard();
}

// Server times are Vietnam time "YYYY-MM-DD HH:MM:SS" → "21:30 12/12".
function vnStamp(str) {
  const m = String(str || "").match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
  return m ? `${m[4]}:${m[5]} ${m[3]}/${m[2]}` : "";
}

function withPayCode(code, note, limit = 50) {
  const text = String(note || "").trim();
  return (code ? `${code} ${text}` : text).slice(0, limit).trim();
}

const AUTOPAY_RESULTS = {
  matched: { cls: "is-ok", label: "Đã tự đánh dấu" },
  partial: { cls: "is-warn", label: "Chưa đủ tiền" },
  already: { cls: "is-muted", label: "Đã trả trước đó" },
  wrong_account: { cls: "is-warn", label: "Nhầm tài khoản" },
  locked: { cls: "is-warn", label: "Cần PRO" },
  unmatched: { cls: "is-muted", label: "Không khớp" },
};

function autopayCopyRow(label, value, kind) {
  return `<div class="autopay-copy">
      <span class="autopay-copy-label">${label}</span>
      <code>${escapeHtml(value)}</code>
      <button type="button" class="btn btn-secondary btn-xs" data-autopay-copy="${kind}" data-value="${escapeHtml(value)}">Copy</button>
    </div>`;
}

function autopayGuideHtml(h) {
  const open = autopayState.guideOpen[h.id] ?? !h.last_event_at;
  return `<details class="autopay-guide" data-autopay-guide="${h.id}" ${open ? "open" : ""}>
      <summary>Cài trên SePay — 5 phút, làm 1 lần</summary>
      <ol class="autopay-steps">
        <li>Vào <a href="${SEPAY_URL}" target="_blank" rel="noopener noreferrer">my.sepay.vn</a>, đăng ký gói <strong>Miễn phí</strong>, thêm tài khoản ngân hàng <strong>${escapeHtml(h.bank_id)} ••••${escapeHtml(h.account_tail)}</strong> của ${escapeHtml(h.name)}. Bước liên kết ngân hàng do chính chủ tài khoản làm trên SePay — SmashPay không hỏi mật khẩu ngân hàng.</li>
        <li>Ở phần cấu hình <strong>mã thanh toán</strong> (Cấu hình công ty): tiền tố <code>SP</code>, hậu tố <strong>8 ký tự số</strong>.</li>
        <li>Vào <strong>WebHooks → Thêm webhooks</strong>: sự kiện <strong>Có tiền vào</strong>, chọn tài khoản ở bước 1, bật <strong>Bỏ qua nếu nội dung giao dịch không có Code thanh toán</strong>.
          ${autopayCopyRow("Gọi đến URL", h.webhook_url, "url")}
          <span class="autopay-step-note">Kiểu chứng thực <strong>API Key</strong> · Request Content type <strong>application/json</strong></span>
          ${autopayCopyRow("API Key", h.api_key, "key")}
        </li>
        <li>Chuyển thử 2.000đ vào tài khoản đó. Thẻ này hiện <strong>“Đã nhận tín hiệu”</strong> là xong.</li>
      </ol>
      <p class="muted small">Từ đó, mã QR và tin nhắn app tạo cho tiền chuyển tới ${escapeHtml(h.name)} có thêm mã <code>SP…</code> ở đầu nội dung. Người chuyển cứ quét QR như mọi khi, không phải gõ gì thêm.</p>
    </details>`;
}

function autopayPickHtml(d, label) {
  const options = d.receivers
    .map((r) => `<option value="${r.member_id}">${escapeHtml(r.name)} · ${escapeHtml(r.bank_id)} ••••${escapeHtml(r.account_tail)}</option>`)
    .join("");
  return `<div class="autopay-pick">
      <label class="autopay-pick-label" for="autopay-member">${label}</label>
      <div class="autopay-pick-row">
        <select id="autopay-member" class="autopay-select">${options}</select>
        <button type="button" class="btn btn-primary btn-sm" data-autopay-create ${autopayState.busy ? "disabled" : ""}>Tạo kết nối</button>
      </div>
    </div>`;
}

function autopayEventsHtml(d) {
  if (!d.events.length) return "";
  const rows = d.events
    .slice(0, 8)
    .map((e) => {
      const r = AUTOPAY_RESULTS[e.result] || AUTOPAY_RESULTS.unmatched;
      return `<li class="autopay-event ${r.cls}">
          <span class="autopay-event-when">${escapeHtml(vnStamp(e.received_at))}</span>
          <span class="autopay-event-main"><strong>${vnd(e.amount)}</strong> · ${escapeHtml(e.detail || r.label)}</span>
          <span class="autopay-event-tag">${r.label}</span>
        </li>`;
    })
    .join("");
  return `<div class="autopay-events"><p class="autopay-sub">Tiền về gần đây</p><ul>${rows}</ul></div>`;
}

function renderAutopayCard() {
  const card = document.getElementById("autopay-card");
  if (!card) return;
  if (!state.group) {
    card.classList.add("hidden");
    return;
  }
  const d = autopayData();
  const isOwner = state.group.role === "owner";
  const hooks = d?.hooks || [];
  if (d && !d.enabled && !hooks.length) {
    // Đợt 8.10: off until the site owner switches it on; connected groups keep it.
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  const head = `
    <div class="fund-head">
      ${iconImg("autopay", "ico-lg")}
      <div class="fund-head-text">
        <h3>Tự đánh dấu khi tiền về</h3>
        <p class="muted small">${
          hooks.length
            ? "Chuyển khoản có mã <code>SP…</code> ở đầu nội dung → tiền vào là app tự đánh dấu đã trả, máy nào trong nhóm cũng thấy."
            : "Khỏi mở app ngân hàng dò từng khoản rồi bấm “Đã trả”: tiền vào tài khoản là app tự đánh dấu buổi chơi, công nợ, quỹ và tiền cọc."
        }</p>
      </div>
    </div>`;
  const privacy = `<p class="autopay-privacy">🔒 App chỉ lưu số tiền, giờ và mã <code>SP…</code> của giao dịch có mã — không lưu nội dung, số dư hay tài khoản người gửi. SePay thấy được giao dịch của tài khoản đã liên kết, nên dùng tài khoản riêng cho tiền cầu nếu được.</p>`;
  const lock =
    d && !d.can_use
      ? `<div class="fund-lock"><span>Tự đánh dấu khi tiền về dành cho nhóm PRO (có dùng thử).</span>${
          isOwner ? `<button type="button" class="btn btn-secondary btn-xs" data-autopay-pro>Xem gói PRO</button>` : ""
        }</div>`
      : "";
  if (!hooks.length) {
    let action = "";
    if (!d) action = "";
    else if (!isOwner) action = `<p class="muted small">Trưởng nhóm bật được ở thẻ này.</p>`;
    else if (!d.can_use) action = "";
    else if (!d.receivers.length)
      action = `<p class="muted small">Thêm <strong>số tài khoản</strong> cho người hay nhận tiền (thủ quỹ, người ứng tiền sân) ở danh sách thành viên trước.</p>`;
    else action = autopayPickHtml(d, "Ai hay nhận tiền của nhóm?");
    card.innerHTML = `${head}
      <ol class="fund-steps">
        <li>Chọn người hay nhận tiền (thủ quỹ, người ứng tiền sân).</li>
        <li>Người đó liên kết tài khoản ngân hàng với <strong>SePay</strong> (có gói miễn phí) và dán link app đưa.</li>
        <li>Mã QR của app có thêm mã <code>SP…</code> — tiền về là tự đánh dấu.</li>
      </ol>
      ${lock}${action}${privacy}`;
    return;
  }
  const hookRows = hooks
    .map((h) => {
      const status = h.last_event_at
        ? `<span class="autopay-status is-on">Đã nhận tín hiệu · ${escapeHtml(vnStamp(h.last_event_at))}</span>`
        : `<span class="autopay-status is-wait">Chờ cài trên SePay</span>`;
      return `<div class="autopay-hook">
          <div class="autopay-hook-head">
            <span class="autopay-hook-name"><strong>${escapeHtml(h.name)}</strong> · ${escapeHtml(h.bank_id)} ••••${escapeHtml(h.account_tail)}</span>
            ${status}
          </div>
          ${
            isOwner && h.webhook_url
              ? `${autopayGuideHtml(h)}
                 <div class="autopay-hook-actions">
                   <button type="button" class="btn btn-ghost btn-xs" data-autopay-rotate="${h.id}">Đổi API Key</button>
                   <button type="button" class="btn btn-ghost btn-xs btn-danger-text" data-autopay-delete="${h.id}" data-name="${escapeHtml(h.name)}">Ngắt kết nối</button>
                 </div>`
              : ""
          }
        </div>`;
    })
    .join("");
  const more = isOwner && d.can_use && d.receivers.length ? autopayPickHtml(d, "Thêm người nhận tiền khác") : "";
  const month = d.month_count
    ? `<p class="muted small">Tháng này: ${d.month_count} lần tiền về có mã. Gói miễn phí của SePay giới hạn số giao dịch mỗi tháng.</p>`
    : "";
  card.innerHTML = `${head}${lock}${hookRows}${autopayEventsHtml(d)}${month}${more}${privacy}`;
}

async function autopayAction(path, method, body) {
  if (autopayState.busy) return;
  autopayState.busy = true;
  try {
    const data = await api(path, { method, body: body ? JSON.stringify(body) : undefined });
    autopayState.data = data;
    autopayState.groupId = state.group?.id || null;
    return data;
  } catch (err) {
    showToast(err.message);
  } finally {
    autopayState.busy = false;
    renderAutopayCard();
  }
}

function goToAutopayCard() {
  closeModal("modal-qr");
  goToGroupCard("autopay-card", "start");
}

function bindAutopayEvents() {
  const card = document.getElementById("autopay-card");
  card?.addEventListener("click", async (e) => {
    if (e.target.closest("[data-autopay-pro]")) return openProModal("autopay");
    if (e.target.closest("[data-autopay-create]")) {
      const memberId = Number(document.getElementById("autopay-member")?.value || 0);
      if (!memberId) return;
      const data = await autopayAction("/api/autopay/hooks", "POST", { member_id: memberId });
      const hook = data?.hooks.find((h) => h.member_id === memberId);
      if (hook) {
        autopayState.guideOpen[hook.id] = true;
        renderAutopayCard();
        trackMonetizationEvent("autopay_open", "created");
        showToast(`Đã tạo kết nối cho ${hook.name}. Làm tiếp các bước trên SePay nhé.`);
      }
      return;
    }
    const rotate = e.target.closest("[data-autopay-rotate]");
    if (rotate) {
      if (!confirm("Đổi API Key? Nhớ dán khóa mới vào webhook trên SePay, khóa cũ ngừng dùng ngay.")) return;
      await autopayAction(`/api/autopay/hooks/${rotate.dataset.autopayRotate}/rotate`, "POST");
      autopayState.guideOpen[rotate.dataset.autopayRotate] = true;
      renderAutopayCard();
      return showToast("Đã đổi API Key — dán khóa mới vào SePay.");
    }
    const del = e.target.closest("[data-autopay-delete]");
    if (del) {
      if (!confirm(`Ngắt kết nối tài khoản của ${del.dataset.name}? Từ giờ phải tự bấm "Đã trả" như trước. Nhớ xóa webhook trên SePay.`)) return;
      await autopayAction(`/api/autopay/hooks/${del.dataset.autopayDelete}`, "DELETE");
      loadSessions();
      return;
    }
    const copy = e.target.closest("[data-autopay-copy]");
    if (copy) {
      const value = copy.dataset.value || "";
      trackMonetizationEvent("autopay_copy", copy.dataset.autopayCopy);
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(value) : Promise.reject())
        .then(() => {
          showToast(copy.dataset.autopayCopy === "key" ? "Đã copy API Key." : "Đã copy link webhook.");
          animateCopyButtonSuccess(copy);
        })
        .catch(() => window.prompt("Copy:", value));
    }
  });
  card?.addEventListener(
    "toggle",
    (e) => {
      const guide = e.target.closest?.("[data-autopay-guide]");
      if (!guide) return;
      autopayState.guideOpen[guide.dataset.autopayGuide] = guide.open;
      if (guide.open) trackMonetizationEvent("autopay_open", "guide");
    },
    true
  );
  document.getElementById("qr-autopay")?.addEventListener("click", (e) => {
    if (e.target.closest("[data-autopay-goto]")) {
      trackMonetizationEvent("autopay_open", "qr");
      goToAutopayCard();
    }
  });
}

// While a QR with a payment code is open, look every few seconds whether the money arrived.
const qrWatch = { timer: null, until: 0 };

function stopQrWatch() {
  clearTimeout(qrWatch.timer);
  qrWatch.timer = null;
}

async function qrTargetPaid(t) {
  if (t.debtIds) {
    const data = await api("/api/debts");
    const open = new Set();
    (data.pairs || []).forEach((p) => p.items.forEach((it) => open.add(it.settlement_id)));
    return !t.debtIds.some((id) => open.has(id));
  }
  const sid = state.current?.session.id;
  if (!sid) return false;
  const full = await api(`/api/sessions/${sid}`);
  const st =
    full.settlements.find((x) => x.id === t.id) ||
    full.settlements.find((x) => x.from_member_id === t.from_member_id && x.to_member_id === t.to_member_id);
  if (!st || !st.is_paid) return false;
  if (state.current?.session.id === sid) {
    state.current = full;
    renderCurrentSession();
  }
  return true;
}

function startQrWatch() {
  stopQrWatch();
  const t = state.qrTarget;
  if (!t || t.is_paid || !t.pay_code) return;
  qrWatch.until = Date.now() + 3 * 60 * 1000;
  const tick = async () => {
    qrWatch.timer = null;
    const modal = document.getElementById("modal-qr");
    if (!modal || modal.classList.contains("hidden") || state.qrTarget !== t || Date.now() > qrWatch.until) return;
    if (document.visibilityState === "visible") {
      try {
        if (await qrTargetPaid(t)) {
          if (state.qrTarget !== t) return;
          closeModal("modal-qr");
          showToast(`✅ Tiền đã về! ${t.from_name} → ${t.to_name} đã được tự đánh dấu.`);
          loadSessions();
          if (t.debtIds) loadDebts();
          return;
        }
      } catch (_) {}
    }
    qrWatch.timer = setTimeout(tick, 6000);
  };
  qrWatch.timer = setTimeout(tick, 6000);
}

function renderQrAutopay(s) {
  const box = document.getElementById("qr-autopay");
  if (!box) return;
  let html = "";
  if (s.pay_code && !s.is_paid) {
    html = `<span class="qr-autopay-dot" aria-hidden="true"></span><span>Nội dung có mã <strong>${escapeHtml(s.pay_code)}</strong> — tiền về là app tự đánh dấu. Giữ nguyên nội dung khi chuyển nhé.</span>`;
  } else if (!s.is_paid && state.group?.role === "owner" && autopayData() && autopayData().enabled && !autopayData().hooks.length && autopayData().can_use) {
    html = `<span>Mệt vì phải tự bấm “Đã chuyển”?</span> <button type="button" class="btn-link" data-autopay-goto>Cho app tự đánh dấu khi tiền về</button>`;
  }
  box.innerHTML = html;
  box.classList.toggle("hidden", !html);
  box.classList.toggle("is-waiting", Boolean(s.pay_code && !s.is_paid));
}

function bindFundEvents() {
  document.getElementById("fund-card")?.addEventListener("click", (e) => {
    const add = e.target.closest("[data-fund-add]");
    if (add) {
      return openFundEntry(
        add.dataset.fundAdd,
        add.dataset.member ? Number(add.dataset.member) : null,
        Number(add.dataset.amount) || 0
      );
    }
    if (e.target.closest("[data-fund-settings]")) return openFundSettings();
    if (e.target.closest("[data-fund-me]")) return pickMyFundName();
    if (e.target.closest("[data-fund-open-book]")) {
      const token = fundData()?.share_token;
      if (token) return openPublicFund(token);
      return;
    }
    const claimOk = e.target.closest("[data-fund-claim-ok]");
    const claimNo = e.target.closest("[data-fund-claim-no]");
    if (claimOk || claimNo) {
      const id = Number((claimOk || claimNo).dataset[claimOk ? "fundClaimOk" : "fundClaimNo"]);
      const c = (fundData()?.claims || []).find((x) => x.id === id);
      if (claimNo && !confirm(`Bỏ lần báo của ${c?.name || "bạn này"}? (Tiền chưa về tài khoản thủ quỹ)`)) return;
      api(`/api/fund/claims/${id}/${claimOk ? "confirm" : "dismiss"}`, { method: "POST", body: JSON.stringify({}) })
        .then((data) => {
          fundState.data = data;
          renderFundCard();
          refreshSessionFund(true);
          showToast(claimOk ? `Đã ghi ${c?.name || ""} nộp ${vnd(c?.amount || 0)} vào quỹ.` : "Đã bỏ lần báo này.");
        })
        .catch((err) => showToast(err.message));
      return;
    }
    const remind = e.target.closest("[data-fund-remind]");
    if (remind) return remindFund(remind.dataset.fundRemind || "copy");
    if (e.target.closest("[data-fund-pro]")) return openProModal("fund");
    if (e.target.closest("[data-fund-more]")) {
      fundState.showAll = !fundState.showAll;
      return renderFundCard();
    }
    if (e.target.closest("[data-fund-history]")) {
      fundState.historyOpen = !fundState.historyOpen;
      return renderFundCard();
    }
    const open = e.target.closest("[data-fund-open-session]");
    if (open) {
      return openSession(Number(open.dataset.fundOpenSession))
        .then(() => switchTab("session"))
        .catch((err) => showToast(err.message));
    }
    const del = e.target.closest("[data-fund-delete]");
    if (del) {
      if (!confirm("Xóa khoản nộp/rút này?")) return;
      api(`/api/fund/entries/${del.dataset.fundDelete}`, { method: "DELETE" })
        .then((data) => {
          fundState.data = data;
          renderFundCard();
          refreshSessionFund(true);
          showToast("Đã xóa.");
        })
        .catch((err) => showToast(err.message));
    }
  });
  document.getElementById("fund-remind-body")?.addEventListener("click", (e) => {
    const tone = e.target.closest("[data-fund-tone]");
    if (tone) {
      fundRemindState.tone = tone.dataset.fundTone;
      return renderFundRemind();
    }
    const copy = e.target.closest("[data-fund-remind-copy]");
    if (copy) return copyFundRemind(copy.dataset.fundRemindCopy, Number(copy.dataset.member) || 0);
    if (e.target.closest("[data-fund-link-copy]")) {
      const link = fundLinkUrl(fundData());
      if (!link) return;
      trackMonetizationEvent("fund_remind", "link");
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(link) : Promise.reject())
        .then(() => showToast("Đã copy link sổ quỹ"))
        .catch(() => window.prompt("Link sổ quỹ:", link));
      return;
    }
    const reopen = e.target.closest("[data-fund-reopen]");
    if (reopen) {
      const m = (fundData()?.members || []).find((x) => Number(x.member_id) === Number(reopen.dataset.fundReopen));
      if (!m || !confirm(`Mở lại sổ quỹ của ${m.name}?\nMáy đang giữ tên này sẽ phải chọn tên lại (dùng khi chọn nhầm tên hoặc đổi điện thoại).`)) return;
      api(`/api/fund/viewers/${m.member_id}`, { method: "DELETE" })
        .then((data) => {
          fundState.data = data;
          renderFundCard();
          renderFundRemind();
          showToast(`Đã mở lại — ${m.name} chọn tên lại trên link là xong.`);
        })
        .catch((err) => showToast(err.message));
      return;
    }
    if (e.target.closest("[data-fund-link-reset]")) {
      if (!confirm("Đổi link sổ quỹ mới?\nLink cũ sẽ không mở được nữa, mọi người phải chọn tên lại trên link mới.")) return;
      ensureFundLink(true).then((token) => {
        if (!token) return;
        renderFundRemind();
        showToast("Đã đổi link — gửi tin nhóm mới nhé.");
      });
    }
  });
  document.getElementById("fund-remind-body")?.addEventListener(
    "toggle",
    (e) => {
      if (e.target.matches?.(".fund-remind-private")) fundRemindState.privateOpen = e.target.open;
    },
    true
  );
  bindPublicFundEvents();
  bindPublicPayEvents();
  document.getElementById("session-fund-box")?.addEventListener("click", (e) => {
    if (e.target.closest("[data-fund-apply]")) return applySessionFund();
    if (e.target.closest("[data-fund-undo]")) return undoSessionFund();
    if (e.target.closest("[data-fund-remind]")) return remindFund("session");
    if (e.target.closest("[data-fund-pro]")) return openProModal("fund");
    if (e.target.closest("[data-fund-goto]")) {
      goToGroupCard("fund-card", "center");
    }
  });
  document.getElementById("form-fund-entry")?.addEventListener("submit", submitFundEntry);
  document.getElementById("form-fund-settings")?.addEventListener("submit", submitFundSettings);
  document.getElementById("modal-fund-entry")?.addEventListener("click", (e) => {
    const kind = e.target.closest("[data-fund-kind]");
    if (kind) {
      fundState.entryKind = kind.dataset.fundKind;
      return renderFundKind();
    }
    const amount = e.target.closest("[data-fund-amount]");
    if (amount) document.getElementById("input-fund-amount").value = amount.dataset.fundAmount;
  });
}

// ---------- Sign-up sheets for the next session (Đăng ký buổi tới) ----------

const SIGNUP_DEVICE_KEY = "smashpay.signupDevice"; // random id so this phone can cancel its own names
const SIGNUP_MINE_KEY = "smashpay.signupMine"; // { [token]: [entry ids signed up from this phone] }
const signupState = { list: [], groupId: null, manageId: null, publicToken: "", publicData: null, busy: false, gaveUp: null, mineInfo: {}, askConfirm: false };
const CANCEL_HOUR_CHOICES = [2, 6, 12, 24, 48];

function signupDeviceKey() {
  let key = localStorage.getItem(SIGNUP_DEVICE_KEY) || "";
  if (key.length < 16) {
    const bytes = new Uint8Array(12);
    (window.crypto || {}).getRandomValues?.(bytes);
    key = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("") || String(Math.random()).slice(2);
    localStorage.setItem(SIGNUP_DEVICE_KEY, key);
  }
  return key;
}

function signupMine(token) {
  try {
    const all = JSON.parse(localStorage.getItem(SIGNUP_MINE_KEY) || "{}");
    return Array.isArray(all[token]) ? all[token].map(Number) : [];
  } catch (_) {
    return [];
  }
}

function setSignupMine(token, ids) {
  try {
    const all = JSON.parse(localStorage.getItem(SIGNUP_MINE_KEY) || "{}") || {};
    if (ids.length) all[token] = ids;
    else delete all[token];
    localStorage.setItem(SIGNUP_MINE_KEY, JSON.stringify(all));
  } catch (_) {}
}

const WEEKDAYS_VI = ["Chủ nhật", "Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"];

function signupWhen(startsAt) {
  const [day, time] = String(startsAt || "").split(" ");
  const [y, m, d] = (day || "").split("-").map(Number);
  if (!y || !m || !d) return String(startsAt || "");
  const weekday = WEEKDAYS_VI[new Date(y, m - 1, d).getDay()];
  return `${weekday}, ${String(d).padStart(2, "0")}/${String(m).padStart(2, "0")}${time ? ` · ${time}` : ""}`;
}

// src marks where the link was shared from (tuyen = recruit post, conslot = "còn 2 chỗ"),
// so the owner can see which post brings people (signup_view src_<src>).
function signupLink(token, src = "") {
  return `${window.location.origin}/?dk=${encodeURIComponent(token)}${src ? `&src=${encodeURIComponent(src)}` : ""}`;
}

function signupSeatsText(s) {
  const going = (s.going || []).length;
  if (!s.slots) return `${going} người đăng ký`;
  const left = Math.max(0, s.slots - going);
  return `${going}/${s.slots} chỗ${left ? ` · còn ${left}` : " · đã đủ"}${(s.waitlist || []).length ? ` · ${s.waitlist.length} chờ` : ""}`;
}

const SIGNUP_NOTIFIED_KEY = "smashpay.signupNotified"; // entry ids this phone already announced as "có chỗ"

function signupNotified() {
  try {
    const ids = JSON.parse(localStorage.getItem(SIGNUP_NOTIFIED_KEY) || "[]");
    return new Set(Array.isArray(ids) ? ids.map(Number) : []);
  } catch (_) {
    return new Set();
  }
}

function markSignupNotified(ids) {
  const all = [...signupNotified(), ...ids].slice(-300);
  try {
    localStorage.setItem(SIGNUP_NOTIFIED_KEY, JSON.stringify(all));
  } catch (_) {}
}

function signupFreshPromotions(s) {
  // Names that moved up from the waiting list and nobody told yet from this phone.
  if (!s || s.status !== "open" || s.session_id) return [];
  const told = signupNotified();
  return (s.going || []).filter((e) => e.promoted && !told.has(e.id));
}

function signupPromotionText(s, people) {
  const names = people.map((e) => e.name).join(", ");
  return [
    `📣 ${names} ơi — đã có chỗ cho ${s.title} (${signupWhen(s.starts_at)}${s.venue ? ` · ${s.venue}` : ""}) rồi nhé! Hẹn gặp ở sân 🏸`,
    `👉 ${signupLink(s.token)}`,
  ].join("\n");
}

function notifySignupPromotions(s) {
  const people = signupFreshPromotions(s);
  if (!people.length) return;
  const text = signupPromotionText(s, people);
  trackMonetizationEvent("signup_notify", String(people.length));
  markSignupNotified(people.map((e) => e.id));
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast("Đã copy lời báo có chỗ. Dán vào nhóm Zalo nhé!"))
    .catch(() => window.prompt("Copy lời báo có chỗ:", text));
  renderSignupsCard();
  renderSignupManage();
}

function signupCalendarDates(startsAt) {
  // Google Calendar wants UTC; Vietnam is UTC+7 all year. No time → an all-day event.
  const [day, time] = String(startsAt || "").split(" ");
  const [y, m, d] = (day || "").split("-").map(Number);
  if (!y || !m || !d) return "";
  const pad = (n) => String(n).padStart(2, "0");
  const match = /^(\d{1,2}):(\d{2})/.exec(time || "");
  if (!match) {
    const next = new Date(Date.UTC(y, m - 1, d + 1));
    return `${y}${pad(m)}${pad(d)}/${next.getUTCFullYear()}${pad(next.getUTCMonth() + 1)}${pad(next.getUTCDate())}`;
  }
  const start = new Date(Date.UTC(y, m - 1, d, Number(match[1]) - 7, Number(match[2])));
  const end = new Date(start.getTime() + 2 * 3600 * 1000);
  const fmt = (t) => `${t.getUTCFullYear()}${pad(t.getUTCMonth() + 1)}${pad(t.getUTCDate())}T${pad(t.getUTCHours())}${pad(t.getUTCMinutes())}00Z`;
  return `${fmt(start)}/${fmt(end)}`;
}

function signupGoogleCalendarUrl(s) {
  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: `🏸 ${s.title}`,
    dates: signupCalendarDates(s.starts_at),
    details: [s.group_name, s.note, `Danh sách: ${signupLink(s.token)}`].filter(Boolean).join("\n"),
    location: s.venue || "",
  });
  return `https://calendar.google.com/calendar/render?${params.toString()}`;
}

// ----- Cọc giữ chỗ (deposit per place) -----

function renderSessionDeposits() {
  const box = document.getElementById("session-deposit-box");
  if (!box) return;
  const list = state.current?.prepayments || [];
  const passes = sessionPassesHtml();
  if (!list.length && !passes) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  if (!list.length) {
    box.innerHTML = `${iconImg("ticket", "session-deposit-ico")}<div class="session-deposit-main">${passes}</div>`;
    box.classList.remove("hidden");
    return;
  }
  const total = list.reduce((sum, p) => sum + Number(p.amount || 0), 0);
  box.innerHTML = `
    ${iconImg("piggy", "session-deposit-ico")}
    <div class="session-deposit-main">
      ${passes}
      <strong>Đã cọc trước ${vnd(total)}</strong>
      <span class="muted small">Đã trừ vào tiền phải chuyển của từng người bên dưới.</span>
      <ul>
        ${list
          .map(
            (p) => `<li><span>${escapeHtml(p.from_name)} → ${escapeHtml(p.to_name)}: <b>${vnd(p.amount)}</b></span>
              <button type="button" class="btn btn-ghost btn-xs" data-prepayment-remove="${p.id}" aria-label="Bỏ khoản cọc của ${escapeHtml(p.from_name)}">Bỏ</button></li>`
          )
          .join("")}
      </ul>
    </div>`;
  box.classList.remove("hidden");
}

async function removeSessionDeposit(id) {
  const sess = state.current?.session;
  const item = (state.current?.prepayments || []).find((p) => Number(p.id) === Number(id));
  if (!sess || !item) return;
  if (!confirm(`Bỏ khoản cọc ${vnd(item.amount)} của ${item.from_name}? (VD đã trả lại cọc ngoài app) — ${item.from_name} sẽ phải chuyển đủ phần của mình.`)) return;
  try {
    state.current = await api(`/api/sessions/${sess.id}/prepayments/${id}`, { method: "DELETE" });
    renderCurrentSession();
    showToast("Đã bỏ khoản cọc.");
  } catch (err) {
    showToast(err.message);
  }
}

function signupDepositLocked() {
  // state.monetization.pro only exists while PRO is on sale.
  return Boolean(state.monetization?.pro?.deposit_pro_only && !groupIsPro());
}

function signupIsDepositReceiver(s, e) {
  // The receiver does not pay a deposit to themselves (names compared like the server does).
  const key = (name) => removeVietnameseTones(name).toLowerCase().replace(/\s+/g, " ").trim();
  return Boolean(s.deposit_to && key(e.name) === key(s.deposit_to.name));
}

function signupDepositReceivers() {
  return (state.members || []).filter((m) => String(m.account_no || "").trim());
}

function signupDepositReceiverOptions(selectedId) {
  const people = signupDepositReceivers();
  if (!people.length) return `<option value="">Chưa ai có STK — thêm ở tab Thành viên</option>`;
  const pick = people.some((m) => Number(m.id) === Number(selectedId)) ? Number(selectedId) : Number(people[0].id);
  return people
    .map(
      (m) =>
        `<option value="${m.id}" ${Number(m.id) === pick ? "selected" : ""}>${escapeHtml(m.name)} · ${escapeHtml(m.bank_id || "")} •••${escapeHtml(
          String(m.account_no).trim().slice(-4)
        )}</option>`
    )
    .join("");
}

function openDepositUpgrade() {
  trackMonetizationEvent("signup_deposit", "locked");
  if (state.group?.role === "owner") return openProModal("signup_deposit");
  showToast("Cọc giữ chỗ dành cho nhóm PRO — nhờ trưởng nhóm nâng cấp (có dùng thử).");
}

function signupDepositNote(s, names, code = "") {
  const who = removeVietnameseTones(names.join(" ")).toUpperCase().replace(/\s+/g, " ").trim();
  return withPayCode(code, `COC ${String(s.token || "").slice(0, 6)} ${who}`);
}

function signupDepositQr(s, names, amount, format = "svg", code = "") {
  const to = s.deposit_to;
  if (!to || !to.account_no) return "";
  const url = buildVietQrUrl({
    bankId: to.bank_id,
    accountNo: to.account_no,
    accountName: to.account_name || removeVietnameseTones(to.name).toUpperCase(),
    amount,
    addInfo: signupDepositNote(s, names, code),
  });
  return format === "png" ? url.replace("-compact2.svg?", "-compact2.png?") : url;
}

function signupDepositRemindText(s) {
  const unpaid = (s.going || []).filter((e) => !e.paid && !signupIsDepositReceiver(s, e));
  const to = s.deposit_to || {};
  const lines = [
    `🎟️ Cọc giữ chỗ ${s.title} (${signupWhen(s.starts_at)}${s.venue ? ` · ${s.venue}` : ""}): ${vnd(s.deposit)}/người`,
    `⏳ Chưa cọc: ${unpaid.map((e) => e.name).join(", ")}`,
    `🏦 ${to.bank_id || ""} ${to.account_no || ""}${to.account_name ? ` (${to.account_name})` : ""} — nội dung "COC ${String(s.token || "").slice(0, 6)} <tên>"`,
    "Đến buổi, tiền cọc trừ vào tiền sân. Bùng kèo thì mất cọc nhé!",
    `👉 Mở link để quét mã QR: ${signupLink(s.token)}`,
  ];
  return lines.join("\n");
}

async function loadSignups() {
  if (!state.group) {
    signupState.list = [];
    signupState.groupId = null;
    renderSignupsCard();
    return;
  }
  const groupId = state.group.id;
  try {
    const list = await api("/api/signups");
    if (!state.group || state.group.id !== groupId) return;
    signupState.list = list;
    signupState.groupId = groupId;
  } catch (_) {}
  renderSignupsCard();
  if (signupState.manageId) renderSignupManage();
  if (keoOn() && state.group?.role === "owner") loadKeoHost();
}

function renderSignupsCard() {
  const card = document.getElementById("signups-card");
  if (!card) return;
  if (!state.group) {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  const list = signupState.groupId === state.group.id ? signupState.list : [];
  const rows = list
    .map(
      (s) => `
      <button type="button" class="signup-row ${s.status !== "open" ? "is-closed" : ""}" data-signup-manage="${s.id}">
        <span class="signup-row-main">
          <strong>${escapeHtml(s.title)}${s.repeat_weekly ? ` <span class="signup-weekly-pill">Hằng tuần</span>` : ""}</strong>
          <small>${escapeHtml(signupWhen(s.starts_at))}${s.venue ? ` · ${escapeHtml(s.venue)}` : ""}</small>
        </span>
        <span class="signup-row-seats">${escapeHtml(signupSeatsText(s))}${s.session_id ? " · đã tạo buổi" : s.status !== "open" ? " · đã đóng" : ""}${
          signupFreshPromotions(s).length ? ` <span class="signup-promo-pill">${signupFreshPromotions(s).length} vừa có chỗ</span>` : ""
        }${keoPendingPill(s)}</span>
      </button>`
    )
    .join("");
  document.getElementById("signups-list").innerHTML = rows;
  // Thiếu người cho buổi chưa bắt đầu ("YYYY-MM-DD HH:MM" giờ VN, so như chuỗi).
  const nowVn = new Date(Date.now() + 7 * 3600000).toISOString().slice(0, 16).replace("T", " ");
  const short =
    state.group.role === "owner" &&
    list.some((s) => s.status === "open" && !s.session_id && signupSeatsLeft(s) > 0 && String(s.starts_at || "") > nowVn);
  document.getElementById("signups-list").insertAdjacentHTML(
    "beforeend",
    short ? `<button type="button" class="link-btn signup-invite-guests" data-guest-book="invite">Thiếu người? Mời lại khách quen →</button>` : ""
  );
  renderNavDot();
}

function openSignupCreate() {
  if (!state.group) return openGroupGate(true);
  const next = new Date();
  next.setDate(next.getDate() + 1);
  const iso = `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, "0")}-${String(next.getDate()).padStart(2, "0")}`;
  const last = signupState.list[signupState.list.length - 1];
  document.getElementById("input-signup-date").value = iso;
  document.getElementById("input-signup-time").value = (last?.starts_at || "").split(" ")[1] || "19:00";
  beState.plan = null;
  signupState.autoTitle = signupAutoTitle(iso);
  document.getElementById("input-signup-title").value = signupState.autoTitle;
  document.getElementById("input-signup-venue").value = last?.venue || "";
  document.getElementById("input-signup-slots").value = last?.slots || 12;
  document.getElementById("input-signup-fee").value = last?.guest_fee || "";
  document.getElementById("input-signup-fee-female").value = last?.fee_female || "";
  document.getElementById("input-signup-courts").value = last?.courts || "";
  document.getElementById("select-signup-cancel-hours").value = String(CANCEL_HOUR_CHOICES.includes(last?.cancel_hours) ? last.cancel_hours : 6);
  document.getElementById("input-signup-deposit-strikes").checked = Boolean(last?.deposit_strikes);
  document.getElementById("input-signup-includes").value = last?.includes || "";
  document.getElementById("input-signup-shuttle").value = last?.shuttle || "";
  fillLevelSelect("select-signup-level-min", last?.level_min || "", "Mọi trình");
  fillLevelSelect("select-signup-level-max", last?.level_max || "", "Mọi trình");
  document.getElementById("signup-recruit-fields").open = Boolean(last?.level_min || last?.level_max || last?.includes || last?.shuttle);
  document.getElementById("input-signup-note").value = "";
  document.getElementById("signup-vibe-new").innerHTML = signupVibeInputsHtml(last?.level || "", last?.tags || [], "select-signup");
  document.getElementById("input-signup-repeat").checked = Boolean(last?.repeat_weekly);
  const locked = signupDepositLocked();
  document.getElementById("signup-deposit-field").classList.toggle("hidden", locked);
  document.getElementById("btn-signup-deposit-lock").classList.toggle("hidden", !locked);
  document.getElementById("input-signup-deposit").value = !locked && last?.deposit ? last.deposit : "";
  document.getElementById("select-signup-deposit-to").innerHTML = signupDepositReceiverOptions(last?.deposit_member_id);
  openModal("modal-signup-new");
}

// ----- Tuyển vãng lai (Đợt 3.2–3.3) -----
// Levels on the scale groups already use in their Zalo posts, weakest first.
const LEVEL_SCALE = ["Y", "TBY", "TB", "TB+", "TBK", "K"];
const LEVEL_NAMES = { Y: "Yếu", TBY: "Trung bình yếu", TB: "Trung bình", "TB+": "Trung bình +", TBK: "Trung bình khá", K: "Khá" };
const SIGNUP_PROFILE_KEY = "smashpay.signupProfile"; // {gender, level} the player picked last time

function levelOptions(value, emptyLabel) {
  return (
    `<option value="">${escapeHtml(emptyLabel)}</option>` +
    LEVEL_SCALE.map((l) => `<option value="${l}" ${l === value ? "selected" : ""}>${l} · ${escapeHtml(LEVEL_NAMES[l])}</option>`).join("")
  );
}

function fillLevelSelect(id, value, emptyLabel) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = levelOptions(value, emptyLabel);
}

function recruitLevelText(s) {
  const lo = s.level_min || "";
  const hi = s.level_max || "";
  if (!lo && !hi) return "";
  if (lo && hi) return lo === hi ? lo : `${lo} → ${hi}`;
  return lo ? `từ ${lo}` : `đến ${hi}`;
}

// Free places from the list itself (never a typed number), so the post can't promise a place that is gone.
function signupSeatsLeft(s) {
  if (!s.slots) return null;
  return Math.max(0, s.slots - (s.going || []).length);
}

function signupWantsProfile(s) {
  return Boolean(Number(s.fee_female) > 0 || s.level_min || s.level_max);
}

function signupPriceText(s, short = true) {
  return guestPriceText({ fee: s.guest_fee, fee_female: s.fee_female }, short);
}

function recruitIsLastCall(s) {
  const left = signupSeatsLeft(s);
  return left !== null && left > 0 && left <= 2;
}

function recruitText(s) {
  const left = signupSeatsLeft(s);
  const lastCall = recruitIsLastCall(s);
  const price = signupPriceText(s);
  const place = [s.venue, Number(s.courts) > 0 ? `${s.courts} sân` : ""].filter(Boolean).join(" · ");
  const lines = [
    lastCall ? `🔥 CÒN ${left} CHỖ · ${s.title}` : `🏸 TUYỂN VÃNG LAI · ${s.title}`,
    `🗓️ ${signupWhen(s.starts_at)}`,
    ...(place ? [`📍 ${place}`] : []),
    ...(recruitLevelText(s) ? [`🎯 Trình: ${recruitLevelText(s)}`] : []),
    ...(price ? [`💰 ${price}${s.includes ? ` (gồm ${s.includes})` : ""}`] : s.includes ? [`💰 Gồm ${s.includes}`] : []),
    ...(s.shuttle ? [`🪶 Cầu: ${s.shuttle}`] : []),
    left === null
      ? `👥 Đã có ${(s.going || []).length} người — ai đánh ghi tên nhé`
      : left > 0
        ? `👥 Còn ${left} chỗ (đã có ${(s.going || []).length}/${s.slots})`
        : `👥 Đã đủ ${s.slots} người — ghi tên vào danh sách chờ, ai nhường chỗ là bạn được lên`,
    ...(s.deposit ? [`🎟️ Cọc giữ chỗ ${vndShort(s.deposit)} — trừ vào tiền buổi`] : []),
    `👉 Ghi tên giữ chỗ: ${signupLink(s.token, lastCall ? "conslot" : "tuyen")}`,
  ];
  return lines.join("\n");
}

async function drawRecruitImage(canvas, s) {
  const W = 1080;
  const PAD = 72;
  const ROW = 88;
  const left = signupSeatsLeft(s);
  const lastCall = recruitIsLastCall(s);
  const [racket, cal, court, chart, piggy, tube, ticket] = await Promise.all(
    ["racket", "calendar", "scorecard", "chart", "piggy", "tube", "ticket"].map(storyIcon)
  );
  const place = [s.venue, Number(s.courts) > 0 ? `${s.courts} sân` : ""].filter(Boolean).join(" · ");
  const rows = [
    [cal, signupWhen(s.starts_at), false],
    [court, place, false],
    [chart, recruitLevelText(s) ? `Trình ${recruitLevelText(s)}` : "", false],
    [piggy, signupPriceText(s), true],
    [ticket, s.includes ? `Gồm ${s.includes}` : "", false],
    [tube, s.shuttle ? `Cầu ${s.shuttle}` : "", false],
  ].filter(([, text]) => text);

  // Lay out first, then size the canvas (4:5 at least, taller only when the post needs it).
  const ctx = canvas.getContext("2d");
  ctx.font = `800 70px ${SHARE_FONT}`;
  const titleLines = wrapLines(ctx, s.title || "Buổi cầu lông", W - PAD * 2).slice(0, 2);
  const TITLE_Y = 280;
  const cardY = TITLE_Y + (titleLines.length - 1) * 80 + 56;
  const cardH = rows.length * ROW + 40;
  const badgeY = cardY + cardH + 44;
  const subY = badgeY + 166;
  const FOOT_H = 116;
  const H = Math.max(1350, subY + 46 + FOOT_H + 40);
  const footY = H - FOOT_H - 40;
  canvas.width = W;
  canvas.height = H;

  const bg = ctx.createLinearGradient(0, 0, W, H);
  bg.addColorStop(0, lastCall ? "#fff1f2" : "#ecfdf5");
  bg.addColorStop(1, lastCall ? "#fef3c7" : "#fdf2f8");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  // Soft blobs and sparkles, like the rest of the app's art.
  [["#bbf7d0", 960, 150, 190], ["#fbcfe8", 90, H - 170, 220], ["#fde68a", 1000, H - 130, 120]].forEach(([c, x, y, r]) => {
    ctx.fillStyle = c;
    ctx.globalAlpha = 0.55;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.globalAlpha = 1;
  const sparkle = (x, y, r) => {
    ctx.fillStyle = "#facc15";
    ctx.beginPath();
    ctx.moveTo(x, y - r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.quadraticCurveTo(x, y, x, y + r);
    ctx.quadraticCurveTo(x, y, x - r, y);
    ctx.quadraticCurveTo(x, y, x, y - r);
    ctx.fill();
  };
  sparkle(900, 90, 22);
  sparkle(980, 300, 14);
  sparkle(140, footY - 60, 16);

  // Header: kicker + group, then the title.
  if (racket) ctx.drawImage(racket, PAD, 64, 120, 120);
  ctx.fillStyle = lastCall ? "#be123c" : "#047857";
  ctx.font = `800 44px ${SHARE_FONT}`;
  ctx.fillText(lastCall ? `CÒN ${left} CHỖ!` : "TUYỂN VÃNG LAI", PAD + 144, 112);
  ctx.fillStyle = "#475569";
  ctx.font = `600 32px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, state.group?.name || "Nhóm cầu lông", W - PAD * 2 - 144), PAD + 144, 162);
  ctx.fillStyle = "#0f172a";
  ctx.font = `800 70px ${SHARE_FONT}`;
  titleLines.forEach((line, i) => ctx.fillText(fitText(ctx, line, W - PAD * 2), PAD, TITLE_Y + i * 80));

  // Facts card.
  roundRect(ctx, PAD - 8, cardY, W - PAD * 2 + 16, cardH, 40);
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  ctx.fill();
  ctx.strokeStyle = lastCall ? "#fecdd3" : "#a7f3d0";
  ctx.lineWidth = 4;
  ctx.stroke();
  rows.forEach(([icon, text, strong], i) => {
    const ry = cardY + 20 + i * ROW;
    if (icon) ctx.drawImage(icon, PAD + 20, ry + 10, 64, 64);
    ctx.fillStyle = "#1e293b";
    ctx.font = `${strong ? 800 : 650} ${strong ? 44 : 38}px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, text, W - PAD * 2 - 140), PAD + 108, ry + 56);
  });

  // Seats badge: counted from the list, never typed.
  const going = (s.going || []).length;
  const seatText = left === null ? `Đã có ${going} người` : left > 0 ? `Còn ${left} chỗ` : "Đã đủ — ghi tên chờ";
  const sub = left === null ? "ghi tên giữ chỗ" : `${going}/${s.slots} đã ghi tên`;
  ctx.font = `800 64px ${SHARE_FONT}`;
  const bw = Math.min(W - PAD * 2, ctx.measureText(seatText).width + 120);
  roundRect(ctx, (W - bw) / 2, badgeY, bw, 120, 60);
  const warm = lastCall || left === 0;
  const badge = ctx.createLinearGradient(0, badgeY, 0, badgeY + 120);
  badge.addColorStop(0, warm ? "#fb7185" : "#34d399");
  badge.addColorStop(1, warm ? "#e11d48" : "#059669");
  ctx.fillStyle = badge;
  ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.textAlign = "center";
  ctx.fillText(seatText, W / 2, badgeY + 82);
  ctx.fillStyle = "#475569";
  ctx.font = `600 32px ${SHARE_FONT}`;
  ctx.fillText(sub, W / 2, subY);
  ctx.textAlign = "left";

  // Footer: where to sign up.
  roundRect(ctx, PAD - 8, footY, W - PAD * 2 + 16, FOOT_H, 32);
  ctx.fillStyle = "#0f766e";
  ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.font = `700 34px ${SHARE_FONT}`;
  ctx.fillText("Ghi tên giữ chỗ tại link trong tin nhắn", PAD + 28, footY + 50);
  ctx.font = `500 28px ${SHARE_FONT}`;
  ctx.fillStyle = "rgba(255,255,255,0.85)";
  ctx.fillText(fitText(ctx, `${window.location.host}/?dk=${s.token} · SmashPay`, W - PAD * 2 - 56), PAD + 28, footY + 92);
}

async function openRecruitPost(s) {
  const lastCall = recruitIsLastCall(s);
  const text = recruitText(s);
  trackMonetizationEvent("signup_share", lastCall ? "recruit_last" : "recruit");
  try {
    const canvas = document.createElement("canvas");
    await drawRecruitImage(canvas, s);
    await presentShareImage(canvas, {
      fileName: `tuyen-vang-lai-${String(s.starts_at || "").slice(0, 10)}.png`,
      text,
      title: lastCall ? `Báo còn ${signupSeatsLeft(s)} chỗ` : "Bài tuyển vãng lai",
      hint: "Gửi ảnh vào nhóm Zalo / Facebook tuyển giao lưu, kèm chữ có link ghi tên. Số chỗ còn lấy từ danh sách đăng ký lúc này.",
      source: lastCall ? "recruit_last" : "recruit",
    });
  } catch (err) {
    showToast(err.message || "Không tạo được ảnh.");
  }
}

function signupProfile() {
  try {
    const p = JSON.parse(localStorage.getItem(SIGNUP_PROFILE_KEY) || "{}");
    return { gender: ["m", "f"].includes(p.gender) ? p.gender : "", level: LEVEL_SCALE.includes(p.level) ? p.level : "" };
  } catch (_) {
    return { gender: "", level: "" };
  }
}

// Đợt 8.10: sign up with friends — a seat each, their money goes onto your share.
const MAX_SIGNUP_FRIENDS = 3;

function signupFriendsHtml(count = 0, names = []) {
  const inputs = Array.from(
    { length: count },
    (_, i) =>
      `<input type="text" maxlength="40" data-friend-name value="${escapeHtml(names[i] || "")}" placeholder="Tên bạn ${i + 1} (để trống = “Bạn của …”)" aria-label="Tên bạn đi cùng ${i + 1}" />`
  ).join("");
  return `<div class="signup-friends" data-signup-friends data-count="${count}">
      <div class="signup-friends-row">
        <span>Đi cùng bạn bè?</span>
        <button type="button" class="pick-chip" data-friends-step="-1" aria-label="Bớt 1 bạn" ${count ? "" : "disabled"}>−</button>
        <b>${count}</b>
        <button type="button" class="pick-chip" data-friends-step="1" aria-label="Thêm 1 bạn" ${count >= MAX_SIGNUP_FRIENDS ? "disabled" : ""}>+</button>
      </div>
      ${inputs}
      ${count ? `<small class="muted">Mỗi bạn giữ 1 chỗ. Tiền sân / cầu của bạn ấy tính vào phần của bạn.</small>` : ""}
    </div>`;
}

function handleSignupFriendsClick(e) {
  const btn = e.target instanceof Element ? e.target.closest("[data-friends-step]") : null;
  if (!btn) return;
  const box = btn.closest("[data-signup-friends]");
  if (!box) return;
  const names = [...box.querySelectorAll("[data-friend-name]")].map((el) => el.value);
  const count = Math.max(0, Math.min(MAX_SIGNUP_FRIENDS, Number(box.dataset.count || 0) + Number(btn.dataset.friendsStep)));
  box.outerHTML = signupFriendsHtml(count, names);
  if (Number(btn.dataset.friendsStep) > 0) document.querySelectorAll("[data-signup-friends] [data-friend-name]")[count - 1]?.focus();
}
document.addEventListener("click", handleSignupFriendsClick);

function signupProfileHtml(s) {
  if (!signupWantsProfile(s)) return "";
  const p = signupProfile();
  const chip = (attr, value, label, on) =>
    `<button type="button" class="pick-chip ${on ? "active" : ""}" data-${attr}="${value}" aria-pressed="${on ? "true" : "false"}">${label}</button>`;
  return `<div class="signup-profile">
      <div class="pick-row" data-profile-gender>${chip("pg", "m", "Nam", p.gender === "m")}${chip("pg", "f", "Nữ", p.gender === "f")}</div>
      <div class="pick-row pick-row-scroll" data-profile-level>${LEVEL_SCALE.map((l) => chip("pl", l, l, p.level === l)).join("")}</div>
      <small class="muted">Trình của bạn (tự chọn, chỉ trưởng nhóm thấy) · ${escapeHtml(
        recruitLevelText(s) ? `buổi này tuyển ${recruitLevelText(s)}` : "chọn để nhóm chia cặp cân sức"
      )}</small>
    </div>`;
}

// ----- Đợt 3.4: giá hòa vốn và dư / bù của host -----
const BREAKEVEN_KEY = "smashpay.breakeven"; // last inputs on this phone
const beState = { buffer: 5000, femaleOff: 0, target: "" };

// Court + shuttles → break-even per person, then a price rounded up to 5.000đ with the
// buffer hosts usually add (5–15k). Female price = male price minus the chosen discount.
function breakEvenPrice({ courts, hours, hourPrice, tubes, tubePrice, people, buffer = 0, femaleOff = 0, step = 5000, courtTotal = null }) {
  const court = courtTotal != null ? Math.round(courtTotal) : Math.round(Math.max(0, courts) * Math.max(0, hours) * Math.max(0, hourPrice));
  const shuttle = Math.round(Math.max(0, tubes) * Math.max(0, tubePrice));
  const cost = court + shuttle;
  const n = Math.max(0, Math.floor(people || 0));
  if (!n || !cost) return { court, shuttle, cost, breakEven: 0, price: 0, priceF: 0, minPeople: 0, surplus: 0 };
  const breakEven = Math.ceil(cost / n);
  const price = Math.ceil((breakEven + Math.max(0, buffer)) / step) * step;
  const priceF = Math.max(0, price - Math.max(0, femaleOff));
  return { court, shuttle, cost, breakEven, price, priceF, minPeople: Math.ceil(cost / price), surplus: price * n - cost };
}

function beRead() {
  const num = (id) => Number(document.getElementById(id).value) || 0;
  const input = {
    courts: num("be-courts"),
    hours: num("be-hours"),
    hourPrice: num("be-hour-price"),
    tubes: num("be-tubes"),
    tubePrice: num("be-tube-price"),
    people: num("be-people"),
    buffer: beState.buffer,
    femaleOff: beState.femaleOff,
    start: document.getElementById("be-start").value || "",
  };
  const rates = courtRatesState.rates;
  if (rates?.normal) {
    // Đợt 8.10: the saved court prices decide the court cost by the minutes in each band.
    beState.cost = courtCost(rates, document.getElementById("be-day").value, document.getElementById("be-start").value, input.hours, input.courts);
    input.courtTotal = beState.cost.total;
  } else {
    beState.cost = null;
  }
  return input;
}

// ----- Đợt 8.10: giá sân theo khung giờ (same sums as court_rates.py) -----
const courtRatesState = { rates: null, groupId: null };

function clockMinutes(v) {
  const m = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(String(v || ""));
  return m ? Number(m[1]) * 60 + Number(m[2]) : null;
}

function courtIsPeak(rates, weekday, minute) {
  if (!rates.peak) return false;
  if (rates.weekend_peak && (weekday === 0 || weekday === 6)) return true;
  const a = clockMinutes(rates.peak_from);
  const b = clockMinutes(rates.peak_to);
  if (a == null || b == null) return false;
  return a < b ? minute >= a && minute < b : minute >= a || minute < b;
}

// Cost of the courts from `start` on `dayIso`; no start time → normal price, timed: false.
function courtCost(rates, dayIso, start, hours, courts) {
  const minutes = Math.max(0, Math.round((Number(hours) || 0) * 60));
  const n = Math.max(0, Math.floor(Number(courts) || 0));
  if (!rates?.normal || !minutes || !n) return { total: 0, peakHours: 0, normalHours: 0, timed: false };
  const begin = clockMinutes(start);
  const day = /^\d{4}-\d{2}-\d{2}$/.test(dayIso || "") ? new Date(`${dayIso}T00:00:00Z`).getUTCDay() : null;
  if (begin == null || day == null) return { total: Math.round((rates.normal * minutes * n) / 60), peakHours: 0, normalHours: minutes / 60, timed: false };
  let peak = 0;
  for (let i = 0; i < minutes; i++) {
    const m = begin + i;
    if (courtIsPeak(rates, (day + Math.floor(m / 1440)) % 7, m % 1440)) peak++;
  }
  const normal = minutes - peak;
  return { total: Math.round(((rates.normal * normal + (rates.peak || rates.normal) * peak) / 60) * n), peakHours: peak / 60, normalHours: normal / 60, timed: true };
}

async function loadCourtRates() {
  if (!state.group) return null;
  if (courtRatesState.groupId === state.group.id) return courtRatesState.rates;
  try {
    const res = await api("/api/group/court-rates");
    courtRatesState.rates = res.rates && res.rates.normal ? res.rates : null;
    courtRatesState.groupId = state.group.id;
  } catch (_) {}
  return courtRatesState.rates;
}

function fillCourtRatesForm() {
  const r = courtRatesState.rates || {};
  const set = (id, v) => (document.getElementById(id).value = v || "");
  set("be-rate-normal", r.normal);
  set("be-rate-peak", r.peak);
  set("be-rate-from", r.peak_from);
  set("be-rate-to", r.peak_to);
  document.getElementById("be-rate-weekend").checked = Boolean(r.weekend_peak);
  const owner = state.group?.role === "owner";
  document.getElementById("be-rates").classList.toggle("hidden", !state.group || (!owner && !r.normal));
  document.querySelectorAll("#be-rates input").forEach((el) => (el.disabled = !owner));
  document.getElementById("btn-be-rates-save").classList.toggle("hidden", !owner);
  document.getElementById("be-rates-state").textContent = r.normal
    ? `· ${vndShort(r.normal)}${r.peak ? ` / vàng ${vndShort(r.peak)}` : ""}`
    : "· chưa lưu";
  document.getElementById("be-hour-price").closest(".form-group").classList.toggle("hidden", Boolean(r.normal));
}

async function saveCourtRates() {
  const num = (id) => Number(document.getElementById(id).value) || 0;
  const btn = document.getElementById("btn-be-rates-save");
  btn.disabled = true;
  try {
    const res = await api("/api/group/court-rates", {
      method: "PUT",
      body: JSON.stringify({
        normal: num("be-rate-normal"),
        peak: num("be-rate-peak"),
        peak_from: document.getElementById("be-rate-from").value || "",
        peak_to: document.getElementById("be-rate-to").value || "",
        weekend_peak: document.getElementById("be-rate-weekend").checked,
      }),
    });
    courtRatesState.rates = res.rates && res.rates.normal ? res.rates : null;
    courtRatesState.groupId = state.group?.id || null;
    fillCourtRatesForm();
    renderBreakEven();
    showToast(courtRatesState.rates ? "Đã lưu giá sân cho nhóm." : "Đã xóa giá sân đã lưu.");
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
  }
}

function bePickChips() {
  document.querySelectorAll("#be-buffer [data-be-buffer]").forEach((b) => b.classList.toggle("active", Number(b.dataset.beBuffer) === beState.buffer));
  document.querySelectorAll("#be-female-off [data-be-off]").forEach((b) => b.classList.toggle("active", Number(b.dataset.beOff) === beState.femaleOff));
}

function renderBreakEven() {
  const input = beRead();
  const r = breakEvenPrice(input);
  const box = document.getElementById("be-result");
  if (!box) return;
  bePickChips();
  try {
    localStorage.setItem(BREAKEVEN_KEY, JSON.stringify(input));
  } catch (_) {}
  if (!r.cost || !input.people) {
    box.innerHTML = `<p class="muted small">Nhập tiền sân, cầu và số người dự kiến để xem giá mỗi người.</p>`;
    document.getElementById("btn-be-use").disabled = true;
    return;
  }
  document.getElementById("btn-be-use").disabled = false;
  const fewer = Math.max(1, input.people - 2);
  const fewerResult = r.price * fewer - r.cost;
  const c = beState.cost;
  const band = c
    ? c.timed
      ? c.peakHours && c.normalHours
        ? ` (${String(c.normalHours).replace(".", ",")} giờ thường + ${String(c.peakHours).replace(".", ",")} giờ vàng)`
        : c.peakHours
        ? " (giờ vàng)"
        : " (giờ thường)"
      : " (giá giờ thường — chọn giờ bắt đầu để tính giờ vàng)"
    : "";
  box.innerHTML = `
    <div class="be-cost">Chi phí dự kiến <strong>${vnd(r.cost)}</strong> <span>sân ${vnd(r.court)}${escapeHtml(band)}${r.shuttle ? ` · cầu ${vnd(r.shuttle)}` : ""}</span></div>
    <div class="be-price">
      <span>Giá gợi ý</span>
      <strong>${r.priceF !== r.price ? `Nam ${vndShort(r.price)} · Nữ ${vndShort(r.priceF)}` : `${vndShort(r.price)}/người`}</strong>
      <small>hòa vốn ${vnd(r.breakEven)}/người · làm tròn lên 5k</small>
    </div>
    <ul class="be-lines">
      <li>Đủ ${input.people} người (giá nam): ${r.surplus >= 0 ? `dư ~${vnd(r.surplus)}` : `bù ${vnd(-r.surplus)}`}</li>
      <li>Hòa vốn khi có từ <strong>${r.minPeople} người</strong></li>
      ${fewer < input.people ? `<li>Chỉ ${fewer} người: ${fewerResult >= 0 ? `vẫn dư ${vnd(fewerResult)}` : `bù ${vnd(-fewerResult)}`}</li>` : ""}
    </ul>`;
}

function openBreakEven(target = "") {
  beState.target = target; // "signup" fills the sheet form's prices
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem(BREAKEVEN_KEY) || "{}") || {};
  } catch (_) {}
  const fromForm = target === "signup";
  const set = (id, v) => (document.getElementById(id).value = v || v === 0 ? v : "");
  set("be-courts", (fromForm && Number(document.getElementById("input-signup-courts").value)) || saved.courts || 2);
  set("be-hours", saved.hours || 2);
  set("be-hour-price", saved.hourPrice || "");
  set("be-tubes", saved.tubes || 1);
  set("be-tube-price", saved.tubePrice || lastTubePrice() || "");
  set("be-people", (fromForm && Number(document.getElementById("input-signup-slots").value)) || saved.people || 12);
  const todayIso = new Date(Date.now() + 7 * 3600 * 1000).toISOString().slice(0, 10);
  set("be-day", (fromForm && document.getElementById("input-signup-date").value) || todayIso);
  set("be-start", (fromForm && document.getElementById("input-signup-time").value) || saved.start || "19:00");
  fillCourtRatesForm();
  loadCourtRates().then(() => {
    fillCourtRatesForm();
    renderBreakEven();
  });
  beState.buffer = Number.isFinite(saved.buffer) ? saved.buffer : 5000;
  beState.femaleOff = Number.isFinite(saved.femaleOff) ? saved.femaleOff : 0;
  document.getElementById("btn-be-use").textContent = fromForm ? "Dùng giá này" : "Sao chép giá";
  renderBreakEven();
  trackMonetizationEvent("host_tool", `breakeven_${target || "card"}`);
  openModal("modal-breakeven");
}

// Price of one tube from the shuttle stock, when the group keeps one.
function lastTubePrice() {
  const batches = shuttleState.data?.batches || [];
  const b = batches.find((x) => Number(x.price_per_tube) > 0);
  return b ? Number(b.price_per_tube) : 0;
}

function useBreakEven(e) {
  e.preventDefault();
  const r = breakEvenPrice(beRead());
  if (!r.price) return;
  if (beState.target === "signup") {
    document.getElementById("input-signup-fee").value = r.price;
    document.getElementById("input-signup-fee-female").value = r.priceF !== r.price ? r.priceF : "";
    // Kept with the sheet so a weekly sheet is priced again from the saved court prices.
    const p = beRead();
    beState.plan = courtRatesState.rates
      ? { price: r.price, courts: p.courts, hours: p.hours, tubes: p.tubes, tube_price: p.tubePrice, people: p.people, buffer: p.buffer, female_off: p.femaleOff }
      : null;
    closeModal("modal-breakeven");
    showToast(`Đã điền giá ${r.priceF !== r.price ? `nam ${vndShort(r.price)}, nữ ${vndShort(r.priceF)}` : vndShort(r.price)}.`);
    return;
  }
  const text = `Giá mỗi người: ${r.priceF !== r.price ? `Nam ${vndShort(r.price)} · Nữ ${vndShort(r.priceF)}` : vndShort(r.price)} (chi phí ${vnd(r.cost)})`;
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast("Đã sao chép giá."))
    .catch(() => window.prompt("Giá mỗi người:", text));
}

const hostPnlState = { month: "", data: null, loading: false };

async function loadHostPnl() {
  const card = document.getElementById("host-pnl-card");
  if (!card) return;
  if (!state.group || state.group.role !== "owner") {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  const me = getMe();
  if (!me) {
    hostPnlState.data = null;
    return renderHostPnl();
  }
  hostPnlState.loading = true;
  try {
    const q = new URLSearchParams({ member_id: String(me) });
    if (hostPnlState.month) q.set("month", hostPnlState.month);
    hostPnlState.data = await api(`/api/host/pnl?${q}`);
  } catch (err) {
    hostPnlState.data = { error: err.message };
  } finally {
    hostPnlState.loading = false;
  }
  renderHostPnl();
}

function pnlWord(n) {
  if (n > 0) return `Dư ${vnd(n)}`;
  if (n < 0) return `Bù ${vnd(-n)}`;
  return "Hòa vốn";
}

function renderHostPnl() {
  const card = document.getElementById("host-pnl-card");
  if (!card || card.classList.contains("hidden")) return;
  const head = `<div class="section-head"><h3>${iconImg("piggy", "ico-title")} Dư / bù của bạn</h3></div>`;
  const me = getMe();
  if (!me) {
    const options = state.members
      .filter((m) => m.is_active !== 0)
      .map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`)
      .join("");
    card.innerHTML = `${head}
      <p class="muted small">Bạn đặt sân, mua cầu rồi thu tiền mọi người? Chọn tên bạn để xem mỗi buổi dư hay bù, cộng theo tháng. Chỉ máy chủ nhóm thấy.</p>
      <div class="host-pnl-me"><select id="host-pnl-me-select" aria-label="Bạn là ai trong nhóm"><option value="">Bạn là ai?</option>${options}</select>
      <button type="button" class="btn btn-ghost btn-sm" data-host-breakeven>Tính giá hòa vốn</button></div>`;
    return;
  }
  const d = hostPnlState.data;
  if (!d) {
    card.innerHTML = `${head}<p class="muted small">Đang tính…</p>`;
    return;
  }
  if (d.error) {
    card.innerHTML = `${head}<p class="warning-banner">${escapeHtml(d.error)}</p>`;
    return;
  }
  const months = d.months && d.months.length ? d.months : [d.month];
  const monthSel = `<select id="host-pnl-month" aria-label="Tháng">${[...new Set([d.month, ...months])]
    .sort()
    .reverse()
    .map((m) => `<option value="${m}" ${m === d.month ? "selected" : ""}>Tháng ${Number(m.slice(5))}/${m.slice(0, 4)}</option>`)
    .join("")}</select>`;
  const rows = d.sessions
    .map(
      (r) => `<li>
        <button type="button" class="host-pnl-row" data-host-session="${r.session_id}">
          <span class="host-pnl-title">${escapeHtml(r.title)} <small>${escapeHtml(r.played_at.split("-").reverse().slice(0, 2).join("/"))} · ${r.players} người</small></span>
          <span class="host-pnl-nums">chi ${vndShort(r.spent)} · thu ${vndShort(r.collected)}${r.pending > 0 ? ` · chờ ${vndShort(r.pending)}` : ""}</span>
          <strong class="${r.projected > 0 ? "is-pos" : r.projected < 0 ? "is-neg" : ""}">${escapeHtml(pnlWord(r.projected))}</strong>
        </button>
      </li>`
    )
    .join("");
  card.innerHTML = `${head}
    <div class="host-pnl-top">${monthSel}<button type="button" class="btn btn-ghost btn-sm" data-host-breakeven>Tính giá hòa vốn</button></div>
    ${
      d.count
        ? `<div class="host-pnl-big ${d.projected > 0 ? "is-pos" : d.projected < 0 ? "is-neg" : ""}">
            <strong>${escapeHtml(pnlWord(d.projected))}</strong>
            <span>${d.count} buổi bạn ứng tiền${d.pending > 0 ? ` · tính cả ${vnd(d.pending)} còn chờ thu` : " · đã thu đủ"}</span>
          </div>
          <div class="host-pnl-stats">
            <span>Đã chi <b>${vnd(d.spent)}</b></span>
            <span>Đã thu <b>${vnd(d.collected)}</b></span>
            <span>${d.pnl < 0 ? `Bạn đang ứng <b>${vnd(-d.pnl)}</b>` : d.pnl > 0 ? `Đã dư <b>${vnd(d.pnl)}</b>` : "Đã hòa vốn"}</span>
          </div>
          <ul class="host-pnl-list">${rows}</ul>`
        : `<p class="muted small">Tháng này ${escapeHtml(d.member_name)} chưa ứng tiền buổi nào.</p>`
    }
    <p class="muted small host-pnl-foot">${escapeHtml(d.member_name)} · đã chi = tiền bạn trả sân, cầu… + tiền bạn chuyển cho người khác; đã thu = lượt chuyển cho bạn đã đánh dấu + tiền cọc. Bạn cũng chơi thì phần của bạn nằm trong số bù. <button type="button" class="link-btn" data-host-me-reset>Không phải bạn?</button></p>`;
}

function bindHostPnlEvents() {
  const card = document.getElementById("host-pnl-card");
  card?.addEventListener("click", (e) => {
    if (e.target.closest("[data-host-breakeven]")) return openBreakEven("card");
    if (e.target.closest("[data-host-me-reset]")) {
      setMe(0);
      hostPnlState.data = null;
      renderSessionHome();
      return loadHostPnl();
    }
    const row = e.target.closest("[data-host-session]");
    if (row) openSession(Number(row.dataset.hostSession));
  });
  card?.addEventListener("change", (e) => {
    if (e.target.id === "host-pnl-me-select" && e.target.value) {
      setMe(Number(e.target.value));
      renderSessionHome();
      return loadHostPnl();
    }
    if (e.target.id === "host-pnl-month") {
      hostPnlState.month = e.target.value;
      return loadHostPnl();
    }
  });
  document.getElementById("form-breakeven")?.addEventListener("submit", useBreakEven);
  document.getElementById("btn-be-rates-save")?.addEventListener("click", saveCourtRates);
  document.getElementById("form-breakeven")?.addEventListener("input", renderBreakEven);
  document.getElementById("form-breakeven")?.addEventListener("click", (e) => {
    const buf = e.target.closest("[data-be-buffer]");
    if (buf) {
      beState.buffer = Number(buf.dataset.beBuffer);
      return renderBreakEven();
    }
    const off = e.target.closest("[data-be-off]");
    if (off) {
      beState.femaleOff = Number(off.dataset.beOff);
      return renderBreakEven();
    }
  });
  document.getElementById("btn-signup-breakeven")?.addEventListener("click", () => openBreakEven("signup"));
}

function signupAutoTitle(iso) {
  return `Cầu lông ${signupWhen(iso).split(" · ")[0]}`;
}

function signupDateChanged() {
  // Keep the suggested title in step with the date, unless the organiser typed their own.
  const title = document.getElementById("input-signup-title");
  const date = document.getElementById("input-signup-date").value;
  if (!date || title.value.trim() !== (signupState.autoTitle || "")) return;
  signupState.autoTitle = signupAutoTitle(date);
  title.value = signupState.autoTitle;
}

function signupDepositPayload() {
  if (signupDepositLocked()) return {};
  const deposit = readMoneyInput("input-signup-deposit", 0);
  const to = Number(document.getElementById("select-signup-deposit-to").value) || null;
  const strikes = document.getElementById("input-signup-deposit-strikes").checked ? 2 : 0;
  return deposit > 0 ? { deposit, deposit_member_id: to, deposit_strikes: strikes } : {};
}

// The calculator's inputs go with the sheet only while the fee is still the one it gave.
function signupPricePlan() {
  const plan = beState.plan;
  if (!plan || readMoneyInput("input-signup-fee", 0) !== plan.price) return {};
  const { price, ...rest } = plan;
  return { price_plan: rest };
}

async function submitSignupCreate(e) {
  e.preventDefault();
  const date = document.getElementById("input-signup-date").value;
  if (!date) return showToast("Chọn ngày đánh.");
  const btn = document.getElementById("btn-signup-create");
  btn.disabled = true;
  try {
    const sheet = await api("/api/signups", {
      method: "POST",
      body: JSON.stringify({
        title: document.getElementById("input-signup-title").value.trim() || `Cầu lông ${signupWhen(date)}`,
        date,
        time: document.getElementById("input-signup-time").value || "",
        venue: document.getElementById("input-signup-venue").value.trim(),
        slots: readMoneyInput("input-signup-slots", 0),
        guest_fee: readMoneyInput("input-signup-fee", 0),
        fee_female: readMoneyInput("input-signup-fee-female", 0),
        courts: readMoneyInput("input-signup-courts", 0),
        cancel_hours: Number(document.getElementById("select-signup-cancel-hours").value) || 6,
        level_min: document.getElementById("select-signup-level-min").value,
        level_max: document.getElementById("select-signup-level-max").value,
        includes: document.getElementById("input-signup-includes").value.trim(),
        shuttle: document.getElementById("input-signup-shuttle").value.trim(),
        note: document.getElementById("input-signup-note").value.trim(),
        repeat_weekly: document.getElementById("input-signup-repeat").checked,
        ...signupPricePlan(),
        ...readSignupVibe(document.getElementById("signup-vibe-new")),
        ...signupDepositPayload(),
      }),
    });
    closeModal("modal-signup-new");
    await loadSignups();
    openSignupManage(sheet.id);
    shareSignup(sheet);
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
  }
}

// ----- Không khí nhóm (helps newcomers dare to come) -----
// Fear of being judged keeps beginners and guests away. The organiser can say what
// the evening is like; the public page shows it and welcomes first-timers.

const SIGNUP_LEVELS = [
  ["", "— Không ghi —"],
  ["any", "Mọi trình độ"],
  ["new", "Mới chơi · vui là chính"],
  ["mid", "Trung bình"],
  ["good", "Khá · đánh có kỹ thuật"],
];
const SIGNUP_TAGS = [
  ["welcome", "Đón người mới"],
  ["balanced", "Chia cặp cân sức"],
  ["shuttles", "Có cầu sẵn"],
  ["rackets", "Có vợt cho mượn"],
];

function signupLevelText(level) {
  return level ? (SIGNUP_LEVELS.find(([id]) => id === level) || [])[1] || "" : "";
}

function signupVibeParts(s) {
  const parts = [];
  if (s?.level) parts.push(signupLevelText(s.level));
  for (const [id, label] of SIGNUP_TAGS) if ((s?.tags || []).includes(id)) parts.push(label);
  return parts.filter(Boolean);
}

function signupVibeInputsHtml(level, tags, prefix) {
  const set = new Set(tags || []);
  return `<select id="${prefix}-level" class="form-select" data-signup-vibe="level" aria-label="Trình độ của nhóm">
      ${SIGNUP_LEVELS.map(([id, label]) => `<option value="${id}" ${id === (level || "") ? "selected" : ""}>${id ? `Trình độ: ${label}` : label}</option>`).join("")}
    </select>
    <div class="signup-vibe-tags">
      ${SIGNUP_TAGS.map(
        ([id, label]) =>
          `<label class="signup-vibe-chip"><input type="checkbox" value="${id}" data-signup-vibe="tag" ${set.has(id) ? "checked" : ""} /><span>${label}</span></label>`
      ).join("")}
    </div>`;
}

function readSignupVibe(root) {
  return {
    level: root.querySelector("[data-signup-vibe='level']")?.value || "",
    tags: [...root.querySelectorAll("[data-signup-vibe='tag']:checked")].map((i) => i.value),
  };
}

function signupWelcomeHtml(s, mine) {
  if (s.status !== "open" || [...s.going, ...s.waitlist].some((e) => mine.has(e.id))) return "";
  const tags = new Set(s.tags || []);
  if (!tags.has("welcome") && s.level !== "any" && s.level !== "new") return "";
  const extras = [];
  if (tags.has("balanced")) extras.push("có chia cặp cân sức nên không lo lệch trình");
  if (tags.has("rackets")) extras.push("có vợt cho mượn");
  if (tags.has("shuttles")) extras.push("cầu nhóm lo");
  return `<div class="signup-welcome">
      ${iconImg("pairs", "signup-welcome-ico")}
      <span><strong>Lần đầu tới?</strong> Cứ ghi tên nhé — nhóm đón người mới${extras.length ? `, ${extras.join(", ")}` : ""}. Tới sân hỏi tên trưởng nhóm là được!</span>
    </div>`;
}

// "Đã có 9/12 người" only once enough people signed up for it to help, not "1/12".
function signupSocialProof(s) {
  const going = (s.going || []).length;
  if (s.slots) {
    if (going < Math.max(3, Math.ceil(s.slots / 3))) return "";
    const left = Math.max(0, s.slots - going);
    return left
      ? `👥 Đã có ${going}/${s.slots} người — còn ${left} chỗ, ai đánh ghi tên nhanh nhé`
      : `👥 Đã đủ ${s.slots} người — ai muốn đi vẫn ghi tên vào danh sách chờ nhé`;
  }
  return going >= 3 ? `👥 Đã có ${going} người ghi tên — ai đánh ghi tên nhé` : "";
}

// ----- Ghi tên là lời hứa · Nhường chỗ -----
// Signing up is framed as a small promise to the group, with a clear deadline to give the
// place up. Giving it up is a kind act ("nhường chỗ"), thanked and turned into a message
// that hands the place to the next waiting player, never a public "bùng kèo" mark.

function signupNoticeHours(s) {
  return Number(s?.notice_hours) || 6;
}

// "13:00, Thứ 5 17/12" — when to give the place up by; null without a start time.
function signupGiveUpDeadline(s) {
  const [day, time] = String(s?.starts_at || "").split(" ");
  const [y, m, d] = (day || "").split("-").map(Number);
  const [hh, mm] = (time || "").split(":").map(Number);
  if (!y || !m || !d || !Number.isFinite(hh) || !Number.isFinite(mm)) return null;
  // Start in Vietnam time (UTC+7), whatever the phone's own time zone.
  const startMs = Date.UTC(y, m - 1, d, hh - 7, mm);
  const at = new Date(startMs - signupNoticeHours(s) * 3600000);
  const vn = new Date(at.getTime() + 7 * 3600000);
  const pad = (n) => String(n).padStart(2, "0");
  const text = `${pad(vn.getUTCHours())}:${pad(vn.getUTCMinutes())}, ${WEEKDAYS_VI[vn.getUTCDay()]} ${pad(vn.getUTCDate())}/${pad(vn.getUTCMonth() + 1)}`;
  return { text, passed: Date.now() > at.getTime(), started: Date.now() > startMs };
}

function signupPromiseHtml(s, mine) {
  if (s.status !== "open") return "";
  const notice = signupNoticeHours(s);
  const myPlaces = s.going.filter((e) => mine.has(e.id) && !e.paid);
  if (myPlaces.length) {
    const dl = signupGiveUpDeadline(s);
    if (dl?.started) return "";
    const when = !dl
      ? "càng sớm càng tốt"
      : dl.passed
      ? "ngay khi biết — sát giờ rồi, nhớ báo nhóm nữa nhé"
      : `trước <strong>${escapeHtml(dl.text)}</strong>`;
    return `<div class="signup-promise is-mine">
        ${iconImg("ticket", "signup-promise-ico")}
        <span>Bạn đã giữ chỗ — cả nhóm tính cả bạn rồi! Nếu bận, bấm <strong>Nhường chỗ</strong> ${when}${
          s.waitlist.length ? " để bạn đang chờ vào thay" : ""
        }.</span>
      </div>`;
  }
  if (s.going.some((e) => mine.has(e.id))) return "";
  return `<p class="signup-promise">
      ${iconImg("ticket", "signup-promise-ico")}
      <span>Ghi tên là hứa với nhóm. Bận thì bấm <strong>Nhường chỗ</strong> trước ${notice} tiếng để ${
        s.slots ? "bạn đang chờ vào thay" : "nhóm biết số người"
      }.</span>
    </p>`;
}

function signupGaveUpText(s, g) {
  const when = signupWhen(s.starts_at);
  const link = signupLink(s.token);
  if (g.moved_up.length) {
    const names = g.moved_up.join(", ");
    return `Mình bận buổi ${when} nên đã nhường chỗ cho ${names} 🙏 ${names} vào sân nhé! 🏸\n👉 ${link}`;
  }
  const left = s.slots ? Math.max(0, s.slots - s.going.length) : 0;
  return `Mình bận buổi ${when} nên nhường lại chỗ 🙏 ${
    left ? `Còn ${left} chỗ trống — ai đi thì ghi tên giúp nhé:` : "Ai đi thay thì ghi tên giúp nhé:"
  }\n👉 ${link}`;
}

function signupGaveUpHtml(s) {
  const g = signupState.gaveUp;
  if (!g || g.token !== s.token || !g.was_going) return "";
  return `<div class="signup-gaveup" role="status">
      <div class="signup-gaveup-text">
        <strong>${g.late ? "Cảm ơn bạn đã báo!" : "Cảm ơn bạn đã báo sớm!"} 🙏</strong>
        <span>${
          g.moved_up.length
            ? `<b>${escapeHtml(g.moved_up.join(", "))}</b> đã vào thay chỗ của bạn.`
            : "Chỗ của bạn đã mở lại cho người khác."
        }${g.late ? ` Lần sau báo trước ${signupNoticeHours(s)} tiếng để nhóm kịp tìm người nhé.` : ""}</span>
      </div>
      <button type="button" class="btn btn-primary btn-sm" data-signup-gaveup-share>${
        g.moved_up.length ? "Báo trong nhóm Zalo" : "Báo nhóm: còn chỗ trống"
      }</button>
    </div>`;
}

function shareSignupGaveUp() {
  const s = signupState.publicData;
  const g = signupState.gaveUp;
  if (!s || !g) return;
  const text = signupGaveUpText(s, g);
  trackMonetizationEvent("signup_cancel", "share");
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast("Đã copy lời báo. Dán vào nhóm Zalo nhé!"))
    .catch(() => window.prompt("Copy lời báo:", text));
}

function signupShareText(s) {
  const vibe = signupVibeParts(s);
  const lines = [
    `🏸 ${s.title}`,
    `🕖 ${signupWhen(s.starts_at)}${s.venue ? ` · ${s.venue}` : ""}`,
    signupSocialProof(s) ||
      (s.slots ? `👥 ${s.slots} chỗ — ai đánh ghi tên giữ chỗ nhé, hết chỗ vào danh sách chờ` : "👥 Ai đánh ghi tên nhé"),
    ...(vibe.length ? [`🌱 ${vibe.join(" · ")}`] : []),
    s.slots
      ? `🤝 Ghi tên là đi nhé — bận thì vào link bấm "Nhường chỗ" trước ${signupNoticeHours(s)} tiếng để bạn đang chờ vào thay`
      : `🤝 Ghi tên là đi nhé — bận thì vào link bấm "Nhường chỗ" sớm để nhóm biết số người`,
  ];
  if (s.guest_fee || s.fee_female) lines.push(`🎟️ Khách vãng lai: ${signupPriceText(s, false)}`);
  if (s.note) lines.push(`📝 ${s.note}`);
  lines.push(`👉 ${signupLink(s.token)}`);
  if (s.repeat_weekly) lines.push("🔁 Lịch hằng tuần — link này dùng được mọi tuần, ghim lại nhé!");
  return lines.join("\n");
}

async function shareSignup(s) {
  const text = signupShareText(s);
  trackMonetizationEvent("signup_share", navigator.share ? "native" : "copy");
  if (navigator.share) {
    try {
      await navigator.share({ title: s.title, text });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast("Đã copy lời mời kèm link đăng ký. Dán vào nhóm Zalo nhé!"))
    .catch(() => window.prompt("Copy lời mời đăng ký:", text));
}

function currentSignup() {
  return signupState.list.find((s) => s.id === signupState.manageId) || null;
}

// ----- Hạn báo bận, "Mình vẫn đi", sổ độ tin cậy (Đợt 4.1–4.2) -----

function signupRemindText(s) {
  const dl = signupGiveUpDeadline(s);
  const going = s.going.length;
  return [
    `⏰ Nhắc buổi ${s.title} — ${signupWhen(s.starts_at)}${s.venue ? ` · ${s.venue}` : ""}`,
    `Ai đã ghi tên bấm link báo giúp nhóm nhé: "Mình vẫn đi ✅" hoặc "Mình xin hủy" 👇`,
    `${signupLink(s.token, "nhac")}&xn=1`,
    dl && !dl.passed ? `⏳ Hạn báo bận: trước ${dl.text} — để bạn đang chờ kịp vào thay.` : "",
    going ? `✅ Đã xác nhận ${s.confirmed_count || 0}/${going}` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

function signupTrustHtml(e) {
  const t = e.trust;
  if (!t) return "";
  const parts = [];
  if (t.promised) parts.push(`đúng hẹn ${t.kept}/${t.promised}`);
  if (t.late) parts.push(`hủy muộn ${t.late}`);
  if (t.no_show) parts.push(`vắng ${t.no_show}`);
  if (!parts.length) return "";
  const warn = t.late + t.no_show > 0;
  return ` <span class="signup-trust-pill ${warn ? "is-warn" : ""}" title="Sổ tin cậy: hủy muộn và vắng không báo tính 30 ngày — chỉ bạn thấy">${escapeHtml(parts.join(" · "))}</span>`;
}

function signupBookHtml(s) {
  if (!s.is_owner || !(s.marks || []).length) return "";
  const kind = { late_cancel: "Hủy muộn", no_show: "Không đến" };
  return `<details class="signup-book">
      <summary><strong>Sổ tin cậy</strong> <span>${s.marks.length} ghi chú · chỉ bạn thấy</span></summary>
      <ul>${s.marks
        .map(
          (m) => `<li>
            <span><strong>${escapeHtml(m.name)}</strong> · ${kind[m.kind] || ""}<br /><small>${escapeHtml(
              m.starts_at ? signupWhen(m.starts_at) : m.created_at.slice(0, 10)
            )}${m.kind === "late_cancel" && m.hours_before != null && m.hours_before >= 0 ? ` · báo trước ${Math.round(m.hours_before * 10) / 10} giờ` : ""}</small></span>
            <button type="button" class="btn btn-ghost btn-xs" data-signup-unmark="${m.id}">Bỏ ghi</button>
          </li>`
        )
        .join("")}</ul>
      <p class="muted small">Bỏ ghi khi bạn ấy có lý do chính đáng (ốm, việc gấp…). Hủy muộn và vắng không báo đều tự hết sau 30 ngày. Sổ không bao giờ hiện cho người khác.</p>
    </details>`;
}

function signupRuleRowHtml(s) {
  if (s.session_id) return "";
  const dl = signupGiveUpDeadline(s);
  const options = CANCEL_HOUR_CHOICES.map(
    (h) => `<option value="${h}" ${Number(s.cancel_hours || 6) === h ? "selected" : ""}>${h} giờ</option>`
  ).join("");
  const canRemind = s.status === "open" && s.going.length && dl && !dl.started;
  return `<div class="signup-rule-row">
      <label>Hạn báo bận: trước <select data-signup-cancel-hours aria-label="Hạn báo bận">${options}</select> giờ chơi${
        dl ? ` <small class="muted">(${dl.passed ? "đã qua hạn" : escapeHtml(dl.text)})</small>` : ""
      }</label>
      ${
        s.going.length
          ? `<span class="signup-confirm-count">✅ Đã xác nhận ${s.confirmed_count || 0}/${s.going.length}</span>`
          : ""
      }
      ${canRemind ? `<button type="button" class="btn btn-secondary btn-xs" data-signup-remind>Nhắc xác nhận</button>` : ""}
    </div>`;
}

function openSignupManage(id) {
  signupState.manageId = id;
  refreshKeoHost(true);
  signupState.depositEdit = false;
  signupState.vibeOpen = false;
  signupState.recruitOpen = false;
  renderSignupManage();
  openModal("modal-signup-manage");
}

function renderSignupManage() {
  const s = currentSignup();
  const body = document.getElementById("signup-manage-body");
  if (!body) return;
  if (!s) {
    body.innerHTML = `<p class="muted small">Lịch này không còn nữa.</p>`;
    return;
  }
  const paidBtn = (e) =>
    s.deposit && signupIsDepositReceiver(s, e)
      ? `<span class="signup-paid-pill is-receiver">nhận cọc</span>`
      : s.deposit
      ? `<button type="button" class="signup-paid-btn ${e.paid ? "is-paid" : ""}" data-signup-paid="${e.id}" data-paid="${e.paid ? 1 : 0}" ${
          s.session_id ? "disabled" : ""
        } aria-label="${e.paid ? "Bỏ đánh dấu đã cọc" : "Đánh dấu đã nhận cọc"} ${escapeHtml(e.name)}">${e.paid ? "✓ Đã cọc" : "Chưa cọc"}</button>`
      : "";
  const person = (e, i, waiting) => `
    <li>
      <span class="signup-num ${waiting ? "is-wait" : ""}">${i + 1}</span>
      <span class="signup-person">${escapeHtml(e.name)}${e.with ? ` <small class="signup-with">· đi cùng ${escapeHtml(e.with)}</small>` : ""}${
        e.promoted ? ` <span class="signup-promo-pill">vừa có chỗ</span>` : ""
      }${
        e.gender || e.level
          ? ` <span class="signup-level-pill ${e.off_level ? "is-off" : ""}" title="${e.off_level ? "Lệch trình buổi này" : "Trình tự chọn"}">${escapeHtml(
              [e.gender === "f" ? "Nữ" : e.gender === "m" ? "Nam" : "", e.level].filter(Boolean).join(" · ")
            )}${e.off_level ? " · lệch trình" : ""}</span>`
          : ""
      }${e.confirmed && !waiting ? ` <span class="signup-confirm-pill" title="Đã bấm Mình vẫn đi">✓ đi</span>` : ""}${
        s.is_owner ? signupTrustHtml(e) : ""
      }${s.deposit_strikes && e.needs_deposit && !e.paid && !waiting ? ` <span class="signup-trust-pill is-warn">cần cọc</span>` : ""}</span>
      ${s.deposit_strikes && !e.needs_deposit && !e.paid ? "" : paidBtn(e)}
      ${e.checked_in ? `<span class="signup-confirm-pill" title="Đã quét mã QR tại sân">✓ điểm danh</span>` : ""}
      ${
        s.is_owner && !waiting && !e.checked_in && signupGiveUpDeadline(s)?.started
          ? `<button type="button" class="btn btn-ghost btn-xs ${e.no_show ? "is-on" : ""}" data-signup-noshow="${e.id}" data-on="${e.no_show ? 1 : 0}" aria-pressed="${
              e.no_show ? "true" : "false"
            }">${e.no_show ? "✗ Vắng" : "Vắng?"}</button>`
          : ""
      }
      <button type="button" class="btn btn-ghost btn-xs" data-signup-remove="${e.id}" aria-label="Xóa ${escapeHtml(e.name)}">Xóa</button>
    </li>`;
  const payers = s.deposit
    ? s.going.filter((e) => !signupIsDepositReceiver(s, e) && (!s.deposit_strikes || e.needs_deposit || e.paid))
    : [];
  const unpaid = payers.filter((e) => !e.paid).length;
  let depositBox;
  if (signupState.depositEdit) {
    depositBox = `<form class="signup-deposit-edit" data-signup-deposit-form>
        <div class="form-row">
          <div class="form-group">
            <label>Cọc giữ chỗ (đ/người)</label>
            <input type="number" name="deposit" min="0" max="5000000" step="1000" inputmode="numeric" value="${s.deposit || ""}" placeholder="VD: 50000" />
          </div>
          <div class="form-group">
            <label>Người nhận cọc</label>
            <select name="to">${signupDepositReceiverOptions(s.deposit_member_id)}</select>
          </div>
        </div>
        <label class="checkbox-inline"><input type="checkbox" name="strikes" ${s.deposit_strikes ? "checked" : ""} /> <span>Chỉ người đã hủy muộn / vắng (30 ngày) từ 2 lần</span></label>
        <div class="signup-deposit-edit-actions">
          <button type="submit" class="btn btn-primary btn-xs">Lưu</button>
          ${s.deposit ? `<button type="button" class="btn btn-ghost btn-xs" data-signup-deposit-off>Tắt cọc</button>` : ""}
          <button type="button" class="btn btn-ghost btn-xs" data-signup-deposit-cancel>Hủy</button>
        </div>
      </form>`;
  } else if (s.deposit) {
    depositBox = `<div class="signup-deposit-head">
        ${iconImg("piggy", "signup-deposit-ico")}
        <span><strong>Cọc ${vnd(s.deposit)}/chỗ${s.deposit_strikes ? ` · chỉ người hủy muộn / vắng từ ${s.deposit_strikes} lần` : ""}</strong> → ${escapeHtml(s.deposit_to?.name || "")}<br /><small>Đã cọc ${payers.filter((e) => e.paid).length}/${payers.length}${
          s.session_id ? " · đã chuyển vào buổi chơi" : " · bấm \"Chưa cọc\" khi thấy tiền về"
        }</small></span>
        <span class="signup-deposit-actions">
          ${unpaid && !s.session_id ? `<button type="button" class="btn btn-secondary btn-xs" data-signup-deposit-remind>Nhắc cọc (${unpaid})</button>` : ""}
          ${s.session_id ? "" : `<button type="button" class="btn btn-ghost btn-xs" data-signup-deposit-edit>Sửa</button>`}
        </span>
      </div>`;
  } else if (!s.session_id) {
    depositBox = signupDepositLocked()
      ? `<button type="button" class="signup-deposit-lock" data-signup-deposit-lock><span>🔒 Thu cọc giữ chỗ chống bùng kèo</span><span class="signup-pro-chip">PRO</span></button>`
      : `<button type="button" class="btn btn-ghost btn-xs signup-deposit-add" data-signup-deposit-edit>+ Thu cọc giữ chỗ (chống bùng kèo)</button>`;
  } else {
    depositBox = "";
  }
  const fresh = signupFreshPromotions(s);
  const promoBox = fresh.length
    ? `<div class="signup-promo-box">
        ${iconImg("megaphone", "signup-promo-ico")}
        <span><strong>Có chỗ cho người chờ:</strong> ${escapeHtml(fresh.map((e) => e.name).join(", "))}. Báo cho họ trong nhóm Zalo để kịp đi nhé.</span>
        <button type="button" class="btn btn-primary btn-xs" data-signup-notify>Báo trong Zalo</button>
      </div>`
    : "";
  body.innerHTML = `
    <div class="signup-head">
      <strong>${escapeHtml(s.title)}</strong>
      <span>${escapeHtml(signupWhen(s.starts_at))}${s.venue ? ` · ${escapeHtml(s.venue)}` : ""}</span>
      <span class="signup-seats-pill">${escapeHtml(signupSeatsText(s))}</span>
    </div>
    ${
      s.off_level
        ? `<p class="signup-off-note">${s.off_level} người ghi trình ngoài khoảng ${escapeHtml(recruitLevelText(s))} — xem trước khi chốt danh sách.</p>`
        : ""
    }
    <div class="signup-actions">
      <button type="button" class="btn btn-primary btn-sm" data-signup-share>Gửi link vào Zalo</button>
      ${
        s.status === "open" && !s.session_id
          ? `<button type="button" class="btn ${recruitIsLastCall(s) ? "btn-danger-soft" : "btn-secondary"} btn-sm" data-signup-recruit>${
              recruitIsLastCall(s) ? `Báo còn ${signupSeatsLeft(s)} chỗ` : "Tạo bài tuyển"
            }</button>`
          : ""
      }
      ${
        s.session_id
          ? `<button type="button" class="btn btn-secondary btn-sm" onclick="openSession(${s.session_id}); closeModal('modal-signup-manage')">Mở buổi đã tạo</button>`
          : `<button type="button" class="btn btn-secondary btn-sm" data-signup-session ${s.going.length ? "" : "disabled"}>Tạo buổi chơi từ danh sách</button>`
      }
      <button type="button" class="btn btn-ghost btn-sm" data-signup-toggle>${s.status === "open" ? "Đóng đăng ký" : "Mở lại đăng ký"}</button>
    </div>
    ${signupRuleRowHtml(s)}
    ${keoManageHtml(s)}
    <div class="signup-weekly">
      <label class="checkbox-inline">
        <input type="checkbox" data-signup-repeat ${s.repeat_weekly ? "checked" : ""} />
        <span>Lặp lại hằng tuần <small class="muted">— qua buổi tự mở lịch tuần sau, link cũ vẫn dùng được</small></span>
      </label>
      ${
        s.next
          ? `<button type="button" class="btn btn-ghost btn-xs" data-signup-open="${s.next.id}">Lịch tuần sau: ${escapeHtml(signupWhen(s.next.starts_at))} ›</button>`
          : `<button type="button" class="btn btn-ghost btn-xs" data-signup-next>+ Tạo lịch tuần sau</button>`
      }
    </div>
    ${
      s.session_id
        ? ""
        : `<details class="signup-vibe" ${signupState.vibeOpen || !signupVibeParts(s).length ? "open" : ""}>
            <summary><strong>Không khí nhóm</strong> <span>${
              signupVibeParts(s).length ? escapeHtml(signupVibeParts(s).join(" · ")) : "chưa ghi — giúp người mới dám đến"
            }</span></summary>
            <div class="signup-vibe-inputs" data-signup-vibe-box>${signupVibeInputsHtml(s.level, s.tags, "signup-manage")}</div>
          </details>`
    }
    ${
      s.session_id
        ? ""
        : `<details class="signup-recruit-edit" ${signupState.recruitOpen ? "open" : ""}>
            <summary><strong>Giá và thông tin tuyển</strong> <span>${escapeHtml(
              [signupPriceText(s), recruitLevelText(s) ? `trình ${recruitLevelText(s)}` : "", s.shuttle ? `cầu ${s.shuttle}` : ""].filter(Boolean).join(" · ") ||
                "chưa ghi — hiện trên ảnh tuyển"
            )}</span></summary>
            <form data-signup-recruit-form>
              <div class="form-row form-row-3">
                <div class="form-group"><label>Giá nam</label><input type="number" name="guest_fee" min="0" step="1000" inputmode="numeric" value="${s.guest_fee || ""}" placeholder="Trống = chia đều" /></div>
                <div class="form-group"><label>Giá nữ</label><input type="number" name="fee_female" min="0" step="1000" inputmode="numeric" value="${s.fee_female || ""}" placeholder="Như nam" /></div>
                <div class="form-group"><label>Số sân</label><input type="number" name="courts" min="0" max="20" inputmode="numeric" value="${s.courts || ""}" /></div>
              </div>
              <div class="form-row">
                <div class="form-group"><label>Trình từ</label><select name="level_min">${levelOptions(s.level_min, "Mọi trình")}</select></div>
                <div class="form-group"><label>đến</label><select name="level_max">${levelOptions(s.level_max, "Mọi trình")}</select></div>
              </div>
              <div class="form-row">
                <div class="form-group"><label>Giá gồm</label><input type="text" name="includes" maxlength="80" value="${escapeHtml(s.includes || "")}" placeholder="sân + cầu + nước" /></div>
                <div class="form-group"><label>Loại cầu</label><input type="text" name="shuttle" maxlength="60" value="${escapeHtml(s.shuttle || "")}" list="signup-shuttle-names" /></div>
              </div>
              <button type="submit" class="btn btn-primary btn-xs">Lưu</button>
            </form>
          </details>`
    }
    ${depositBox ? `<div class="signup-deposit">${depositBox}</div>` : ""}
    ${promoBox}
    ${signupBookHtml(s)}
    <h4 class="signup-sub">Đã đăng ký (${s.going.length}${s.slots ? `/${s.slots}` : ""})</h4>
    ${s.going.length ? `<ol class="signup-people">${s.going.map((e, i) => person(e, i, false)).join("")}</ol>` : `<p class="muted small">Chưa có ai. Gửi link để mọi người tự ghi tên.</p>`}
    ${
      s.waitlist.length
        ? `<h4 class="signup-sub">Danh sách chờ (${s.waitlist.length})</h4><ol class="signup-people">${s.waitlist.map((e, i) => person(e, i, true)).join("")}</ol>`
        : ""
    }
    <form class="signup-add" data-signup-add>
      <input type="text" maxlength="40" placeholder="Thêm tên người báo qua Zalo..." aria-label="Tên người chơi" />
      <button type="submit" class="btn btn-secondary btn-sm">+ Thêm</button>
    </form>
    <p class="muted small">Tạo buổi chơi: người đã đăng ký (không gồm danh sách chờ) thành người tham gia; tên trùng thành viên thì dùng thành viên đó, tên mới thêm vào nhóm dạng khách vãng lai.</p>
    <button type="button" class="btn btn-ghost-danger btn-xs" data-signup-delete>Xóa lịch này</button>`;
}

async function signupAction(fn, okText) {
  if (signupState.busy) return;
  signupState.busy = true;
  try {
    await fn();
    if (okText) showToast(okText);
  } catch (err) {
    showToast(err.message);
  } finally {
    signupState.busy = false;
    await loadSignups();
  }
}

function bindSignupEvents() {
  document.getElementById("btn-signup-new")?.addEventListener("click", openSignupCreate);
  document.getElementById("form-signup-new")?.addEventListener("submit", submitSignupCreate);
  document.getElementById("input-signup-date")?.addEventListener("change", signupDateChanged);
  document.getElementById("session-deposit-box")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-prepayment-remove]");
    if (btn) removeSessionDeposit(Number(btn.dataset.prepaymentRemove));
  });
  document.getElementById("btn-signup-deposit-lock")?.addEventListener("click", () => {
    closeModal("modal-signup-new");
    openDepositUpgrade();
  });
  document.getElementById("signups-list")?.addEventListener("click", (e) => {
    const row = e.target.closest("[data-signup-manage]");
    if (row) openSignupManage(Number(row.dataset.signupManage));
  });
  const manage = document.getElementById("signup-manage-body");
  manage?.addEventListener("click", (e) => {
    const s = currentSignup();
    if (!s) return;
    if (e.target.closest("[data-signup-share]")) return shareSignup(s);
    if (e.target.closest("[data-signup-recruit]")) return openRecruitPost(s);
    if (e.target.closest("[data-signup-notify]")) return notifySignupPromotions(s);
    if (e.target.closest("[data-signup-deposit-lock]")) return openDepositUpgrade();
    if (e.target.closest("[data-signup-deposit-edit]")) {
      if (signupDepositLocked()) return openDepositUpgrade();
      if (!signupDepositReceivers().length) return showToast("Chưa ai trong nhóm có số tài khoản. Thêm STK ở tab Thành viên trước nhé.");
      signupState.depositEdit = true;
      return renderSignupManage();
    }
    if (e.target.closest("[data-signup-deposit-cancel]")) {
      signupState.depositEdit = false;
      return renderSignupManage();
    }
    if (e.target.closest("[data-signup-deposit-off]")) {
      signupState.depositEdit = false;
      return signupAction(() => api(`/api/signups/${s.id}`, { method: "PATCH", body: JSON.stringify({ deposit: 0 }) }), "Đã tắt cọc giữ chỗ.");
    }
    if (e.target.closest("[data-signup-deposit-remind]")) {
      const text = signupDepositRemindText(s);
      trackMonetizationEvent("signup_deposit", "remind");
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
        .then(() => showToast("Đã copy lời nhắc cọc. Dán vào nhóm Zalo nhé!"))
        .catch(() => window.prompt("Copy lời nhắc cọc:", text));
      return;
    }
    const paid = e.target.closest("[data-signup-paid]");
    if (paid) {
      const on = paid.dataset.paid !== "1";
      return signupAction(() =>
        api(`/api/signups/${s.id}/entries/${paid.dataset.signupPaid}/paid`, { method: "POST", body: JSON.stringify({ paid: on }) })
      );
    }
    const openOther = e.target.closest("[data-signup-open]");
    if (openOther) {
      signupState.manageId = Number(openOther.dataset.signupOpen);
      signupState.depositEdit = false;
      return renderSignupManage();
    }
    if (e.target.closest("[data-signup-next]")) {
      return signupAction(async () => {
        const nxt = await api(`/api/signups/${s.id}/next`, { method: "POST" });
        signupState.manageId = nxt.id;
        showToast(`Đã tạo lịch ${signupWhen(nxt.starts_at)}. Bấm "Gửi link vào Zalo" để mời mọi người.`);
      });
    }
    const remove = e.target.closest("[data-signup-remove]");
    if (remove) {
      const id = Number(remove.dataset.signupRemove);
      const entry = s.going.find((x) => x.id === id);
      const dl = signupGiveUpDeadline(s);
      let late = false;
      if (s.is_owner && entry && dl?.passed && !dl.started) {
        // After the deadline the owner says whether this was a late give-up (goes in the book).
        late = confirm(`${entry.name} báo bận sau hạn?\nOK = ghi "hủy muộn" vào sổ tin cậy (chỉ bạn thấy) · Hủy = chỉ xóa tên.`);
      }
      return signupAction(() =>
        api(`/api/signups/${s.id}/entries/${id}${late ? "?late=1" : ""}`, { method: "DELETE" })
      );
    }
    const noshow = e.target.closest("[data-signup-noshow]");
    if (noshow) {
      const on = noshow.dataset.on !== "1";
      return signupAction(
        () =>
          api(`/api/signups/${s.id}/entries/${noshow.dataset.signupNoshow}/no-show`, {
            method: "POST",
            body: JSON.stringify({ no_show: on }),
          }),
        on ? "Đã ghi vắng vào sổ tin cậy — chỉ bạn thấy." : "Đã bỏ ghi vắng."
      );
    }
    const unmark = e.target.closest("[data-signup-unmark]");
    if (unmark) {
      const note = window.prompt("Lý do bỏ ghi (VD: ốm, việc gấp) — không bắt buộc:", "");
      if (note === null) return;
      return signupAction(
        () => api(`/api/reliability/marks/${unmark.dataset.signupUnmark}/remove`, { method: "POST", body: JSON.stringify({ note }) }),
        "Đã bỏ ghi chú này."
      );
    }
    if (e.target.closest("[data-signup-remind]")) {
      const text = signupRemindText(s);
      trackMonetizationEvent("signup_remind", "copy");
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
        .then(() => showToast("Đã copy lời nhắc — dán vào nhóm Zalo nhé."))
        .catch(() => window.prompt("Copy lời nhắc:", text));
      return;
    }
    if (e.target.closest("[data-signup-toggle]")) {
      const status = s.status === "open" ? "closed" : "open";
      return signupAction(
        () => api(`/api/signups/${s.id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
        status === "open" ? "Đã mở lại đăng ký." : "Đã đóng đăng ký — link vẫn xem được danh sách."
      );
    }
    if (e.target.closest("[data-signup-delete]")) {
      if (!confirm("Xóa lịch đăng ký này? Link đã gửi sẽ không mở được nữa.")) return;
      signupState.manageId = null;
      closeModal("modal-signup-manage");
      return signupAction(() => api(`/api/signups/${s.id}`, { method: "DELETE" }), "Đã xóa lịch đăng ký.");
    }
    if (e.target.closest("[data-signup-session]")) {
      if (!confirm(`Tạo buổi chơi với ${s.going.length} người đã đăng ký?`)) return;
      return signupAction(async () => {
        const res = await api(`/api/signups/${s.id}/session`, { method: "POST" });
        closeModal("modal-signup-manage");
        signupState.manageId = null;
        await loadMembers();
        await loadSessions();
        state.current = res.session;
        renderCurrentSession();
        switchTab("session");
        const nextNote =
          (res.deposits?.count ? ` ${res.deposits.count} khoản cọc (${vnd(res.deposits.total)}) đã trừ vào tiền phải chuyển.` : "") +
          (res.next ? ` Lịch tuần sau (${signupWhen(res.next.starts_at)}) đã mở sẵn, link cũ vẫn dùng được.` : "");
        showToast(
          (res.new_members.length
            ? `Đã tạo buổi. Thêm ${res.new_members.length} khách mới: ${res.new_members.join(", ")}. Giờ nhập tiền sân, cầu nhé!`
            : "Đã tạo buổi từ danh sách đăng ký. Giờ nhập tiền sân, cầu nhé!") + nextNote
        );
      });
    }
  });
  manage?.addEventListener("submit", (e) => {
    const form = e.target.closest("[data-signup-recruit-form]");
    const s = currentSignup();
    if (!form || !s) return;
    e.preventDefault();
    const f = new FormData(form);
    const num = (k) => Math.max(0, Number(f.get(k)) || 0);
    signupState.recruitOpen = true;
    signupAction(
      () =>
        api(`/api/signups/${s.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            guest_fee: num("guest_fee"),
            fee_female: num("fee_female"),
            courts: num("courts"),
            level_min: String(f.get("level_min") || ""),
            level_max: String(f.get("level_max") || ""),
            includes: String(f.get("includes") || "").trim(),
            shuttle: String(f.get("shuttle") || "").trim(),
          }),
        }),
      "Đã lưu — trang đăng ký và ảnh tuyển dùng thông tin mới."
    );
  });
  manage?.addEventListener("change", (e) => {
    const vibeBox = e.target.closest("[data-signup-vibe-box]");
    if (vibeBox && currentSignup()) {
      const s = currentSignup();
      signupState.vibeOpen = true; // keep it open while the organiser ticks more tags
      return signupAction(
        () => api(`/api/signups/${s.id}`, { method: "PATCH", body: JSON.stringify(readSignupVibe(vibeBox)) }),
        "Đã lưu không khí nhóm — trang đăng ký hiện ngay."
      );
    }
    const hoursSel = e.target.closest("[data-signup-cancel-hours]");
    if (hoursSel && currentSignup()) {
      const sheet = currentSignup();
      return signupAction(
        () => api(`/api/signups/${sheet.id}`, { method: "PATCH", body: JSON.stringify({ cancel_hours: Number(hoursSel.value) }) }),
        `Đã đổi hạn báo bận: trước ${hoursSel.value} giờ — trang đăng ký hiện ngay.`
      );
    }
    const box = e.target.closest("[data-signup-repeat]");
    const s = currentSignup();
    if (!box || !s) return;
    signupAction(
      () => api(`/api/signups/${s.id}`, { method: "PATCH", body: JSON.stringify({ repeat_weekly: box.checked }) }),
      box.checked ? "Đã bật lặp hằng tuần — link này dùng được mọi tuần." : "Đã tắt lặp hằng tuần."
    );
  });
  manage?.addEventListener("submit", (e) => {
    const depositForm = e.target.closest("[data-signup-deposit-form]");
    if (depositForm) {
      e.preventDefault();
      const s = currentSignup();
      const deposit = Math.max(0, Math.round(Number(depositForm.elements.deposit.value) || 0));
      const to = Number(depositForm.elements.to.value) || null;
      const strikes = depositForm.elements.strikes?.checked ? 2 : 0;
      if (!s) return;
      if (deposit && !to) return showToast("Chọn người nhận cọc.");
      return signupAction(async () => {
        await api(`/api/signups/${s.id}`, {
          method: "PATCH",
          body: JSON.stringify({ deposit, deposit_member_id: to, deposit_strikes: deposit ? strikes : 0 }),
        });
        signupState.depositEdit = false;
      }, deposit ? `Đã bật cọc ${vnd(deposit)}/chỗ. Gửi lại link để mọi người quét QR cọc nhé.` : "Đã tắt cọc giữ chỗ.");
    }
    const form = e.target.closest("[data-signup-add]");
    if (!form) return;
    e.preventDefault();
    const s = currentSignup();
    const input = form.querySelector("input");
    const name = input.value.trim();
    if (!s || !name) return;
    signupAction(async () => {
      await api(`/api/signups/${s.id}/entries`, { method: "POST", body: JSON.stringify({ name }) });
      input.value = "";
    });
  });

  const pub = document.getElementById("signup-public-body");
  pub?.addEventListener("submit", (e) => {
    if (!e.target.closest("[data-signup-public-add]")) return;
    e.preventDefault();
    submitPublicSignup(e.target.querySelector("input"));
  });
  pub?.addEventListener("click", (e) => {
    const pick = e.target.closest("[data-pg], [data-pl]");
    if (pick) {
      // One choice per row; tapping the chosen one again clears it.
      const row = pick.parentElement;
      const was = pick.classList.contains("active");
      row.querySelectorAll(".pick-chip").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-pressed", "false");
      });
      if (!was) {
        pick.classList.add("active");
        pick.setAttribute("aria-pressed", "true");
      }
      return;
    }
    const confirmBtn = e.target.closest("[data-signup-confirm]");
    if (confirmBtn) return confirmPublicSignup(confirmBtn.dataset.signupConfirm.split(",").map(Number).filter(Boolean));
    const cancel = e.target.closest("[data-signup-cancel]");
    if (cancel) return cancelPublicSignup(Number(cancel.dataset.signupCancel));
    if (e.target.closest("[data-signup-gaveup-share]")) return shareSignupGaveUp();
    const acc = e.target.closest("[data-signup-copy-acc]");
    if (acc) {
      trackMonetizationEvent("signup_deposit", "copy_acc");
      (navigator.clipboard?.writeText ? navigator.clipboard.writeText(acc.dataset.signupCopyAcc) : Promise.reject())
        .then(() => showToast("Đã copy số tài khoản."))
        .catch(() => window.prompt("Số tài khoản:", acc.dataset.signupCopyAcc));
      return;
    }
    const cal = e.target.closest("[data-signup-calendar]");
    if (cal) return trackMonetizationEvent("signup_calendar", cal.dataset.signupCalendar);
    const cta = e.target.closest("[data-signup-cta]");
    if (!cta) return;
    trackMonetizationEvent("signup_view", `cta_${cta.dataset.signupCta}`);
    closeModal("modal-signup-public");
    if (cta.dataset.signupCta === "advisor") openAdvisor("signup");
    else openGroupGate();
  });
}

// ---------- Giải đấu mở có lệ phí: organiser card + /?giai=<token> public page ----------

const OPEN_TOUR_MINE_KEY = "smashpay.openTourMine"; // { [token]: [entry ids registered from this phone] }
const OPEN_TOUR_CLUB_KEY = "smashpay.openTourClub"; // last club typed on this phone (never the contact)
const OT_STATUS = {
  open: { label: "Đang nhận đăng ký", suffix: "" },
  closed: { label: "Đã đóng đăng ký", suffix: " · đã đóng ĐK" },
  finished: { label: "Đã kết thúc", suffix: " · đã xong" },
};
const openTourState = {
  list: [],
  groupId: null,
  current: null,
  eventId: null,
  koSelected: null,
  scoreEdit: null,
  editId: null,
  showUnlock: false,
  busy: false,
  publicToken: "",
  publicData: null,
  publicEventId: null,
  publicKo: null,
  publicPayId: null,
  view: null, // "schedule" shows the court schedule instead of an event
  draw: null, // { evId, format, groups, advance } chosen before the draw
  publicView: null,
  publicMineOnly: false,
  selling: true, // last known: does the site owner sell "Mở khóa giải lớn"?
  publicTimer: null, // refreshes the public page while matches are being called
  manageTimer: null, // refreshes the organiser view while referees work
  seenCalls: null, // "event:match:court" calls this phone was already told about
};
const OT_GROUP_MIN = 3;
const OT_GROUP_MAX = 8;
const OT_MAX_GROUPS = 16;
const OT_SPONSORS_MAX = 6;

function openTourLink(token) {
  return `${window.location.origin}/?giai=${encodeURIComponent(token)}`;
}

function openTourWhen(t) {
  return signupWhen(`${t.starts_on}${t.start_time ? ` ${t.start_time}` : ""}`);
}

function otIsoDate(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function otUnit(ev) {
  return ev.kind === "doubles" ? "cặp" : "VĐV";
}

function otFeeText(ev) {
  return ev.fee ? `${vnd(ev.fee)}/${otUnit(ev)}` : "miễn lệ phí";
}

function otSlotsText(ev) {
  return `${ev.count}${ev.max_entries ? `/${ev.max_entries}` : ""} ${otUnit(ev)}${ev.waiting ? ` · ${ev.waiting} chờ` : ""}`;
}

async function loadOpenTours() {
  if (!state.group) {
    openTourState.list = [];
    openTourState.groupId = null;
    renderOpenToursCard();
    return;
  }
  const groupId = state.group.id;
  try {
    const list = await api("/api/open-tours");
    if (!state.group || state.group.id !== groupId) return;
    openTourState.list = list;
    openTourState.groupId = groupId;
  } catch (_) {}
  renderOpenToursCard();
}

function renderOpenToursCard() {
  const card = document.getElementById("open-tours-card");
  const intro = document.getElementById("btn-open-tour-intro");
  if (!card) return;
  const loaded = Boolean(state.group) && openTourState.groupId === state.group.id;
  const list = loaded ? openTourState.list : [];
  card.classList.toggle("hidden", !list.length);
  intro?.classList.toggle("hidden", !loaded || list.length > 0);
  document.getElementById("open-tours-list").innerHTML = list
    .map(
      (t) => `
      <button type="button" class="signup-row ${t.status !== "open" ? "is-closed" : ""}" data-ot-manage="${t.id}">
        <span class="signup-row-main">
          <strong>${escapeHtml(t.title)}</strong>
          <small>${escapeHtml(openTourWhen(t))}${t.venue ? ` · ${escapeHtml(t.venue)}` : ""}</small>
        </span>
        <span class="signup-row-seats">${t.entries} đăng ký${t.paid ? ` · ${t.paid} đã đóng` : ""}${(OT_STATUS[t.status] || {}).suffix || ""}</span>
      </button>`
    )
    .join("");
}

// ----- Create / edit form -----

function otEventRowHtml(ev = {}) {
  return `<div class="ot-event-row" data-ot-event-row${ev.id ? ` data-id="${ev.id}"` : ""}>
      <input type="text" class="ot-ev-name" maxlength="40" placeholder="Tên nội dung" value="${escapeHtml(ev.name || "")}" aria-label="Tên nội dung" />
      <select class="ot-ev-kind" aria-label="Đánh đơn hay đánh đôi">
        <option value="doubles"${ev.kind !== "singles" ? " selected" : ""}>Đôi</option>
        <option value="singles"${ev.kind === "singles" ? " selected" : ""}>Đơn</option>
      </select>
      <label class="ot-ev-cell ot-ev-fee-cell"><span class="ot-ev-lbl">Lệ phí (đ)</span><input type="number" class="ot-ev-fee" min="0" max="10000000" step="10000" inputmode="numeric" placeholder="0" value="${ev.fee || ""}" aria-label="Lệ phí (đồng)" /></label>
      <label class="ot-ev-cell ot-ev-max-cell"><span class="ot-ev-lbl">Suất</span><input type="number" class="ot-ev-max" min="0" max="64" inputmode="numeric" placeholder="∞" value="${ev.max_entries || ""}" aria-label="Số suất tối đa" /></label>
      <button type="button" class="ot-x" data-ot-event-remove aria-label="Bỏ nội dung này">&times;</button>
    </div>`;
}

function renderOtEventRows(events) {
  const box = document.getElementById("ot-events");
  box.innerHTML = `<div class="ot-event-head" aria-hidden="true"><span>Nội dung</span><span>Loại</span><span>Lệ phí (đ)</span><span>Suất</span><span></span></div>${events
    .map(otEventRowHtml)
    .join("")}`;
}

function otAddEventRow(name, kind) {
  const box = document.getElementById("ot-events");
  const rows = box.querySelectorAll("[data-ot-event-row]");
  if (rows.length >= 8) return showToast("Mỗi giải tối đa 8 nội dung.");
  const last = rows[rows.length - 1];
  const fee = Number(last?.querySelector(".ot-ev-fee").value) || 0;
  const max = Number(last?.querySelector(".ot-ev-max").value) || 0;
  box.insertAdjacentHTML("beforeend", otEventRowHtml({ name, kind, fee, max_entries: max }));
  const added = box.lastElementChild.querySelector(".ot-ev-name");
  if (!name) added.focus();
}

function openOpenTourForm(t = null) {
  if (!state.group) return openGroupGate(true);
  openTourState.editId = t ? t.id : null;
  document.getElementById("open-tour-edit-title").textContent = t ? "Sửa giải đấu" : "Tạo giải đấu mở";
  document.getElementById("btn-ot-save").textContent = t ? "Lưu thay đổi" : "Tạo giải & lấy link";
  const later = new Date();
  later.setDate(later.getDate() + 14);
  document.getElementById("input-ot-title").value = t?.title || "";
  document.getElementById("input-ot-date").value = t?.starts_on || otIsoDate(later);
  document.getElementById("input-ot-time").value = t ? t.start_time || "" : "07:30";
  document.getElementById("input-ot-venue").value = t?.venue || "";
  document.getElementById("input-ot-deadline").value = t?.reg_deadline || "";
  document.getElementById("input-ot-note").value = t?.note || "";
  document.getElementById("select-ot-points").value = String(t?.points || 21);
  document.getElementById("input-ot-third").checked = Boolean(t?.third_place);
  const receivers = signupDepositReceivers();
  document.getElementById("select-ot-receiver").innerHTML = receivers.length
    ? signupDepositReceiverOptions(t?.receiver_member_id)
    : `<option value="">Chưa ai có STK — thêm ở tab Thành viên</option>`;
  renderOtEventRows(t ? t.events : [{ name: "Đôi nam", kind: "doubles", fee: 200000, max_entries: 32 }]);
  document.getElementById("input-ot-courts").value = t?.courts ? String(t.courts) : "";
  document.getElementById("input-ot-minutes").value = String(t?.match_minutes || 20);
  renderOtSponsorRows(t?.sponsors || [], otSponsorLimit(t));
  openModal("modal-open-tour-edit");
}

function otSponsorLimit(t) {
  if (t) return t.sponsor_limit || 1;
  return openTourState.selling ? 1 : OT_SPONSORS_MAX;
}

function otSponsorRowHtml(sp = {}) {
  return `<div class="ot-sponsor-row" data-ot-sponsor-row>
      <input type="text" class="ot-sp-name" maxlength="60" placeholder="Tên shop / sân / hãng" value="${escapeHtml(sp.name || "")}" aria-label="Tên nhà tài trợ" />
      <input type="text" inputmode="url" autocapitalize="off" spellcheck="false" class="ot-sp-url" maxlength="300" placeholder="Link (https://…) — tùy chọn" value="${escapeHtml(sp.url || "")}" aria-label="Link nhà tài trợ" />
      <input type="text" class="ot-sp-note" maxlength="80" placeholder="Ưu đãi / lời nhắn — tùy chọn" value="${escapeHtml(sp.note || "")}" aria-label="Lời nhắn của nhà tài trợ" />
      <button type="button" class="ot-x" data-ot-sponsor-remove aria-label="Bỏ nhà tài trợ này">&times;</button>
    </div>`;
}

function renderOtSponsorRows(list, limit) {
  const box = document.getElementById("ot-sponsors");
  box.dataset.limit = String(limit);
  box.innerHTML = list.map(otSponsorRowHtml).join("");
  otSponsorHint();
}

function otSponsorHint() {
  const box = document.getElementById("ot-sponsors");
  const limit = Number(box.dataset.limit) || 1;
  const count = box.querySelectorAll("[data-ot-sponsor-row]").length;
  document.getElementById("btn-ot-sponsor-add").disabled = count >= limit;
  document.getElementById("ot-sponsor-hint").textContent = `Hiện trên trang đăng ký và ảnh nhánh đấu, luôn kèm nhãn “Tài trợ”. Ban tổ chức tự thỏa thuận với nhà tài trợ.${
    limit < OT_SPONSORS_MAX ? ` Giải chưa mở khóa hiện ${limit} nhà tài trợ — mở khóa giải lớn để hiện tới ${OT_SPONSORS_MAX}.` : ` Tối đa ${limit}.`
  }`;
}

function readOpenTourForm() {
  const events = [...document.querySelectorAll("#ot-events [data-ot-event-row]")]
    .map((row) => ({
      ...(row.dataset.id ? { id: Number(row.dataset.id) } : {}),
      name: row.querySelector(".ot-ev-name").value.trim(),
      kind: row.querySelector(".ot-ev-kind").value,
      fee: Math.min(10000000, Math.max(0, Math.round(Number(row.querySelector(".ot-ev-fee").value) || 0))),
      max_entries: Math.min(64, Math.max(0, Math.round(Number(row.querySelector(".ot-ev-max").value) || 0))),
    }))
    .filter((ev) => ev.name || ev.id);
  return {
    title: document.getElementById("input-ot-title").value.trim(),
    date: document.getElementById("input-ot-date").value,
    time: document.getElementById("input-ot-time").value || "",
    venue: document.getElementById("input-ot-venue").value.trim(),
    reg_deadline: document.getElementById("input-ot-deadline").value || "",
    note: document.getElementById("input-ot-note").value.trim(),
    receiver_member_id: Number(document.getElementById("select-ot-receiver").value) || null,
    points: Number(document.getElementById("select-ot-points").value) || 21,
    third_place: document.getElementById("input-ot-third").checked,
    events,
    courts: Math.min(20, Math.max(0, Math.round(Number(document.getElementById("input-ot-courts").value) || 0))),
    match_minutes: Math.min(90, Math.max(5, Math.round(Number(document.getElementById("input-ot-minutes").value) || 20))),
    sponsors: [...document.querySelectorAll("#ot-sponsors [data-ot-sponsor-row]")]
      .map((row) => ({
        name: row.querySelector(".ot-sp-name").value.trim(),
        url: row.querySelector(".ot-sp-url").value.trim(),
        note: row.querySelector(".ot-sp-note").value.trim(),
      }))
      .filter((sp) => sp.name),
  };
}

async function submitOpenTourForm(e) {
  e.preventDefault();
  const body = readOpenTourForm();
  if (!body.title) return showToast("Đặt tên cho giải nhé.");
  if (!body.date) return showToast("Chọn ngày thi đấu.");
  if (!body.events.length) return showToast("Thêm ít nhất 1 nội dung thi đấu (VD Đôi nam).");
  if (body.events.some((ev) => !ev.name)) return showToast("Đặt tên cho mỗi nội dung.");
  if (body.events.some((ev) => ev.fee > 0) && !body.receiver_member_id) {
    return showToast("Có lệ phí thì cần người nhận có số tài khoản (thêm STK ở tab Thành viên).");
  }
  const badLink = body.sponsors.find((sp) => sp.url && !/^https?:\/\//i.test(sp.url));
  if (badLink) return showToast(`Link của ${badLink.name} phải bắt đầu bằng https://`);
  const btn = document.getElementById("btn-ot-save");
  btn.disabled = true;
  try {
    const editing = openTourState.editId;
    const res = await api(editing ? `/api/open-tours/${editing}` : "/api/open-tours", {
      method: editing ? "PUT" : "POST",
      body: JSON.stringify(body),
    });
    closeModal("modal-open-tour-edit");
    openTourState.current = res;
    if (!editing) {
      openTourState.eventId = null;
      openTourState.koSelected = null;
      openTourState.showUnlock = false;
    }
    renderOpenTourManage();
    openModal("modal-open-tour");
    showToast(editing ? "Đã lưu giải." : "Đã tạo giải! Bấm “Gửi link mời các CLB” để nhận đăng ký.");
    loadOpenTours();
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
  }
}

// ----- Organiser: manage one tournament -----

async function openOpenTourManage(id) {
  openTourState.current = null;
  openTourState.eventId = null;
  openTourState.koSelected = null;
  openTourState.scoreEdit = null;
  openTourState.showUnlock = false;
  openTourState.view = null;
  openTourState.draw = null;
  const body = document.getElementById("open-tour-body");
  body.innerHTML = `<p class="muted small">Đang mở giải…</p>`;
  openModal("modal-open-tour");
  try {
    openTourState.current = await api(`/api/open-tours/${id}`);
  } catch (err) {
    body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  renderOpenTourManage();
  clearInterval(openTourState.manageTimer);
  openTourState.manageTimer = setInterval(otManageTick, 20000);
}

// While referees call matches and enter scores, keep the organiser's view current.
async function otManageTick() {
  const modal = document.getElementById("modal-open-tour");
  const t = openTourState.current;
  if (!modal || modal.classList.contains("hidden") || !t) {
    clearInterval(openTourState.manageTimer);
    openTourState.manageTimer = null;
    return;
  }
  if (!t.ref_token || t.status === "finished" || document.hidden || openTourState.busy) return;
  if (otTyping(modal) || !document.getElementById("modal-open-tour-edit")?.classList.contains("hidden")) return;
  try {
    const fresh = await api(`/api/open-tours/${t.id}`);
    if (openTourState.current?.id !== fresh.id || otTyping(modal) || openTourState.busy) return;
    openTourState.current = fresh;
    renderOpenTourManage();
  } catch (_) {}
}

function otTyping(scope) {
  const el = document.activeElement;
  return Boolean(el && scope.contains(el) && el.matches("input, select, textarea"));
}

function refereeLink(token) {
  return `${window.location.origin}/?trongtai=${encodeURIComponent(token)}`;
}

function otLiveMatches(t) {
  return t.events
    .flatMap((ev) => (ev.bracket ? otAllMatches(ev).map((m) => ({ ...m, event_name: ev.name, event_id: ev.id })) : []))
    .filter((m) => m.called_court && m.score_a === null)
    .sort((x, y) => x.called_court - y.called_court);
}

function otRefBoxHtml(t) {
  const drawn = t.events.some((e) => e.drawn);
  if (t.status === "finished" || (!drawn && !t.ref_token)) return "";
  if (!t.ref_token) {
    return `<div class="ot-ref-box">
        ${iconImg("whistle", "ico-lg")}
        <div class="ot-ref-text">
          <strong>Trọng tài sân tự nhập tỷ số</strong>
          <span>Gửi 1 link cho người cầm điện thoại ở mỗi sân: gọi trận vào sân, đếm điểm, lưu tỷ số — không cần vào nhóm. VĐV mở trang giải thấy ngay “Mời bạn vào Sân 2”.</span>
        </div>
        <div class="ot-ref-actions"><button type="button" class="btn btn-secondary btn-sm" data-ot-ref="make">Tạo link trọng tài</button></div>
      </div>`;
  }
  const live = otLiveMatches(t);
  return `<div class="ot-ref-box is-on">
      ${iconImg("whistle", "ico-lg")}
      <div class="ot-ref-text">
        <strong>Link trọng tài${live.length ? ` · <span class="ot-ref-live">${live.length} trận đang đánh</span>` : ""}</strong>
        <span>Chỉ gửi cho trọng tài / thư ký sân — ai có link đều nhập được tỷ số. Lộ link thì bấm “Đổi link”.</span>
        ${
          live.length
            ? `<ul class="ot-ref-courts">${live
                .map(
                  (m) =>
                    `<li><b>Sân ${m.called_court}</b> <span>${escapeHtml(m.a_name)} – ${escapeHtml(m.b_name)}</span> <small>${escapeHtml(m.event_name)}${
                      m.called_by ? ` · ${escapeHtml(m.called_by)}` : ""
                    }</small></li>`
                )
                .join("")}</ul>`
            : ""
        }
      </div>
      <div class="ot-ref-actions">
        <button type="button" class="btn btn-primary btn-sm" data-ot-ref="share">Gửi cho trọng tài</button>
        <a class="btn btn-ghost btn-sm" href="${escapeHtml(refereeLink(t.ref_token))}" target="_blank" rel="noopener">Mở trang trọng tài</a>
        <button type="button" class="btn btn-ghost btn-sm" data-ot-ref="rotate">Đổi link</button>
        <button type="button" class="btn btn-ghost btn-sm" data-ot-ref="off">Tắt</button>
      </div>
    </div>`;
}

async function otRefAction(t, what) {
  if (what === "share") {
    const url = refereeLink(t.ref_token);
    const text = `Link trọng tài — ${t.title}\n${url}\nMở link → nhập tên → chọn sân bạn phụ trách → gọi trận, đếm điểm, lưu tỷ số. Link chỉ dành cho trọng tài, đừng gửi vào nhóm VĐV nhé.`;
    trackMonetizationEvent("open_tour_ref", "share");
    if (navigator.share) {
      try {
        await navigator.share({ title: `Trọng tài · ${t.title}`, text });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    return otCopy(text, "Đã copy link trọng tài — gửi riêng cho từng trọng tài.", "Copy link trọng tài:");
  }
  if (what === "rotate" && !confirm("Đổi link trọng tài? Link cũ ngừng hoạt động ngay — gửi lại link mới cho các trọng tài.")) return;
  if (what === "off" && !confirm("Tắt link trọng tài? Trọng tài không nhập tỷ số được nữa (bạn vẫn nhập ở đây).")) return;
  const done = { make: "Đã tạo link trọng tài.", rotate: "Đã đổi link — link cũ không dùng được nữa.", off: "Đã tắt link trọng tài." }[what];
  await otAction(
    () =>
      what === "off"
        ? api(`/api/open-tours/${t.id}/referee`, { method: "DELETE" })
        : api(`/api/open-tours/${t.id}/referee`, { method: "POST", body: JSON.stringify({ rotate: what === "rotate" }) }),
    done
  );
}

function currentOtEvent(t = openTourState.current, id = openTourState.eventId) {
  if (!t) return null;
  return t.events.find((ev) => ev.id === id) || t.events[0] || null;
}

function otShareText(t) {
  const lines = [`🏸 ${t.title}`, `📅 ${openTourWhen(t)}${t.venue ? ` · ${t.venue}` : ""}`, "🎯 Nội dung:"];
  t.events.forEach((ev) => {
    lines.push(`• ${ev.name}: ${otFeeText(ev)}${ev.max_entries ? ` (${ev.max_entries} suất)` : ""}`);
  });
  if (t.reg_deadline) lines.push(`⏰ Hạn đăng ký: ${signupWhen(t.reg_deadline)}`);
  if (t.events.some((ev) => ev.fee)) lines.push("💳 Lệ phí chuyển thẳng cho ban tổ chức qua mã QR trong link (đúng số tiền, đúng nội dung).");
  if (t.sponsors?.length) lines.push(`🤝 Tài trợ: ${t.sponsors.map((sp) => sp.name).join(", ")}`);
  lines.push(`👉 Đăng ký: ${openTourLink(t.token)}`);
  return lines.join("\n");
}

function otRemindText(t) {
  const lines = [`⏳ ${t.title} — nhắc đóng lệ phí`];
  t.events
    .filter((ev) => ev.fee && !ev.drawn)
    .forEach((ev) => lines.push(`• ${ev.name}: đã xác nhận ${ev.paid}/${ev.count} ${otUnit(ev)}`));
  lines.push(
    `Ai chưa chuyển: mở link, bấm “Đóng lệ phí” cạnh tên mình để quét mã QR (${t.reg_deadline ? `trước ${signupWhen(t.reg_deadline)}` : "trước ngày bốc thăm"}). Chỉ đăng ký đã đóng lệ phí mới được bốc thăm vào nhánh đấu.`
  );
  lines.push(`👉 ${openTourLink(t.token)}`);
  return lines.join("\n");
}

function otResultText(t, ev) {
  const b = ev.bracket;
  const lines = [`🏆 ${t.title} — ${ev.name}`];
  const medal = { 1: "🥇", 2: "🥈", 3: "🥉" };
  (b.placements || [])
    .filter((p) => p.place <= 4)
    .forEach((p) => lines.push(`${medal[p.place] || "🎖️"} ${p.label}: ${p.name}`));
  if (b.groups) {
    lines.push("", `Vòng bảng (lấy ${b.advance === 2 ? "nhất, nhì" : "đội nhất"} mỗi bảng):`);
    b.groups.forEach((g) =>
      lines.push(`Bảng ${g.name}${g.done ? "" : " (đang đánh)"}: ${g.rows.map((r) => `${r.rank}. ${r.name} ${r.won}T`).join(" · ")}`)
    );
  }
  const scored = b.matches.filter((m) => m.score_a !== null && m.score_b !== null);
  if (scored.length) {
    lines.push("", b.groups ? "Vòng loại trực tiếp:" : "Kết quả:");
    scored.forEach((m) => lines.push(`${m.round_name}: ${m.a_name} ${m.score_a}–${m.score_b} ${m.b_name}`));
  }
  if (t.sponsors?.length) lines.push("", `🤝 Tài trợ: ${t.sponsors.map((sp) => sp.name).join(", ")}`);
  lines.push("", `👉 Nhánh đấu: ${openTourLink(t.token)}`);
  return lines.join("\n");
}

function otCopy(text, okText, promptText) {
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast(okText))
    .catch(() => window.prompt(promptText, text));
}

async function shareOpenTour(t) {
  const text = otShareText(t);
  trackMonetizationEvent("open_tour_share", navigator.share ? "native" : "copy");
  if (navigator.share) {
    try {
      await navigator.share({ title: t.title, text });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  otCopy(text, "Đã copy lời mời kèm link đăng ký. Dán vào các nhóm Zalo / Facebook nhé!", "Copy lời mời:");
}

function renderOpenTourCap(t) {
  const cap = t.cap || {};
  if (t.unlocked) return `<p class="ot-unlocked">${iconImg("medal")} Giải lớn đã mở khóa — không giới hạn số đăng ký.</p>`;
  if (!cap.selling) return "";
  const used = `${cap.count}/${cap.limit} đăng ký miễn phí`;
  if (!cap.near && !cap.blocked && !openTourState.showUnlock) {
    return `<p class="muted small ot-cap-line">Đã dùng ${used} · <button type="button" class="ot-link" data-ot-unlock-show>Giải đông hơn?</button></p>`;
  }
  const req = t.unlock?.request;
  const pay = t.unlock?.payment;
  let action = `<button type="button" class="btn btn-primary btn-sm" data-ot-unlock-request>Mở khóa giải lớn · ${vnd(cap.price)}</button>`;
  if (req && pay) {
    const qr = buildVietQrUrl({
      bankId: pay.bank_id,
      accountNo: pay.account_no,
      accountName: pay.account_name,
      amount: req.price,
      addInfo: req.transfer_note,
    });
    action = `<div class="signup-deposit-pay ot-unlock-pay">
        <div class="signup-deposit-pay-text">
          <strong>Chuyển ${vnd(req.price)} để mở khóa</strong>
          <span>${escapeHtml(pay.bank_id)} <b>${escapeHtml(pay.account_no)}</b> · ${escapeHtml(pay.account_name || "")}
            <button type="button" class="bank-offer-code" data-ot-copy-acc="${escapeHtml(pay.account_no)}" title="Bấm để sao chép">${COPY_ICON_SVG}</button></span>
          <span>Nội dung: <b>${escapeHtml(req.transfer_note)}</b></span>
          <small>Chủ SmashPay xác nhận khi tiền về (thường trong ngày), giải tự mở khóa — không cần làm gì thêm.</small>
        </div>
        <img class="signup-deposit-qr" src="${escapeHtml(qr)}" alt="Mã VietQR mở khóa giải ${escapeHtml(vnd(req.price))}" loading="lazy" />
      </div>`;
  } else if (req) {
    action = `<p class="muted small">Đã gửi yêu cầu — nhắn chủ SmashPay để nhận thông tin chuyển khoản (nội dung <b>${escapeHtml(req.transfer_note)}</b>).</p>`;
  }
  return `<div class="ot-unlock${cap.blocked ? " is-blocked" : ""}">
      <strong>${cap.blocked ? `Đã đủ ${cap.limit} đăng ký miễn phí` : `Đã dùng ${used}`}</strong>
      <span>Mở khóa giải lớn ${vnd(cap.price)} (trả 1 lần cho giải này): nhận không giới hạn đăng ký. Lệ phí của VĐV vẫn vào thẳng tài khoản ban tổ chức.</span>
      ${action}
    </div>`;
}

function otEntryRowHtml(t, ev, e, index) {
  const locked = t.status === "finished";
  const meta = [e.club, e.contact].filter(Boolean).map(escapeHtml).join(" · ");
  return `<li class="ot-entry${e.paid ? " is-paid" : ""}">
      <span class="signup-num${e.waiting ? " is-wait" : ""}">${index + 1}</span>
      <span class="ot-entry-main"><strong>${escapeHtml(e.name)}</strong>${meta ? `<small>${meta}</small>` : ""}</span>
      ${
        e.waiting
          ? ""
          : `<label class="ot-seed" title="Hạt giống: 1 = mạnh nhất. Để trống = bốc thăm.">HG<input type="number" min="0" max="64" inputmode="numeric" value="${
              e.seed || ""
            }" data-ot-seed="${e.id}" aria-label="Hạt giống của ${escapeHtml(e.name)}"${locked ? " disabled" : ""} /></label>`
      }
      ${
        ev.fee
          ? `<button type="button" class="ot-paid-btn${e.paid ? " is-on" : ""}" data-ot-paid="${e.id}" data-paid="${e.paid ? 1 : 0}"${locked ? " disabled" : ""}>${
              e.paid ? "✓ Đã đóng" : "Chưa đóng"
            }</button>`
          : ""
      }
      ${locked ? "" : `<button type="button" class="ot-x" data-ot-remove="${e.id}" aria-label="Xóa ${escapeHtml(e.name)}">&times;</button>`}
    </li>`;
}

function otDrawable(ev) {
  const paid = ev.entries.filter((e) => e.paid).length;
  return ev.fee ? Math.min(paid, ev.max_entries || paid) : ev.entries.filter((e) => !e.waiting).length;
}

function otGroupChoices(n, advance) {
  const out = [];
  for (let g = 1; g <= OT_MAX_GROUPS; g += 1) if (OT_GROUP_MIN * g <= n && n <= OT_GROUP_MAX * g && g * advance >= 2) out.push(g);
  return out;
}

function otSuggestGroups(n, advance) {
  // About 4 a group, preferring 2/4/8/16 groups (no byes in the knockout) — same as open_tour.py.
  const key = (g) => [Math.abs(n / g - 4), (g & (g - 1)) !== 0 ? 1 : 0, g];
  const fits = otGroupChoices(n, advance).sort((x, y) => {
    const a = key(x);
    const b = key(y);
    return a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
  });
  return fits[0] || 0;
}

function otDrawSetup(ev, n) {
  let d = openTourState.draw;
  if (!d || d.evId !== ev.id || (!d.touched && d.n !== n)) {
    // Paying players want more than one match: from 8 entries, groups first is the default.
    d = { evId: ev.id, n, touched: false, format: n >= 8 ? "groups" : "knockout", advance: 2, groups: 0 };
    openTourState.draw = d;
  }
  const choices = otGroupChoices(n, d.advance);
  if (!choices.includes(d.groups)) d.groups = otSuggestGroups(n, d.advance);
  if (d.format === "groups" && !choices.length) d.format = "knockout";
  return { ...d, choices };
}

function otDuration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return h ? `${h} giờ${m ? ` ${m} phút` : ""}` : `${m} phút`;
}

function otDrawPreview(t, ev, n, d) {
  const unit = otUnit(ev);
  if (n < 2) return `Cần ít nhất 2 ${unit}${ev.fee ? " đã đóng lệ phí" : ""} để bốc thăm.`;
  const pow2 = (x) => 2 ** Math.ceil(Math.log2(Math.max(2, x)));
  let text;
  let total;
  if (d.format === "groups") {
    const g = d.groups;
    const sizes = Array.from({ length: g }, (_, i) => Math.floor(n / g) + (i < n % g ? 1 : 0));
    const groupMatches = sizes.reduce((sum, k) => sum + (k * (k - 1)) / 2, 0);
    const q = g * d.advance;
    const byes = pow2(q) - q;
    total = groupMatches + q - 1 + (t.third_place && q >= 4 ? 1 : 0);
    const per = [...new Set(sizes)].sort((a, b) => b - a).join(" hoặc ");
    text = `${n} ${unit} → ${g} bảng × ${per} ${unit}; mỗi ${unit} đánh ít nhất ${Math.min(...sizes) - 1} trận vòng bảng. ${q} ${unit} vào vòng loại trực tiếp${
      byes ? ` (${byes} đội nhất bảng miễn vòng đầu)` : ""
    }, đội cùng bảng gặp lại muộn nhất có thể.`;
  } else {
    const byes = pow2(n) - n;
    total = n - 1 + (t.third_place && n >= 4 ? 1 : 0);
    text = `${n} ${unit} → nhánh ${pow2(n)}${byes ? `, ${byes} ${unit} hạt giống miễn vòng đầu` : ""}; thua là dừng.`;
  }
  const eta = t.courts ? ` Khoảng ${otDuration(Math.ceil(total / t.courts) * t.match_minutes)} trên ${t.courts} sân.` : "";
  return `${text} Tổng ${total} trận.${eta}`;
}

function otDrawBoxHtml(t, ev) {
  const n = otDrawable(ev);
  const d = otDrawSetup(ev, n);
  const unit = otUnit(ev);
  const unpaid = ev.fee ? ev.entries.filter((e) => !e.waiting && !e.paid).length : 0;
  const groupsOk = d.choices.length > 0;
  const opt = (value, title, sub, enabled = true) => `<label class="ot-format-opt${d.format === value ? " is-on" : ""}${enabled ? "" : " is-off"}">
      <input type="radio" name="ot-format" value="${value}"${d.format === value ? " checked" : ""}${enabled ? "" : " disabled"} data-ot-format />
      <span><b>${title}</b><small>${sub}</small></span></label>`;
  return `<div class="ot-draw" data-ot-drawbox>
      <p class="muted small">Bốc thăm: điền <b>HG</b> 1, 2, 3… cho các ${unit} mạnh để họ được xếp xa nhau, còn lại bốc ngẫu nhiên.${
        ev.fee ? " Chỉ đăng ký đã đóng lệ phí được bốc thăm." : ""
      }</p>
      <div class="ot-format" role="radiogroup" aria-label="Thể thức thi đấu">
        ${opt("knockout", "Loại trực tiếp", "Nhanh, ít trận · thua là dừng")}
        ${opt("groups", "Vòng bảng → loại trực tiếp", `Ai cũng đánh ít nhất ${OT_GROUP_MIN - 1} trận · đáng tiền lệ phí`, groupsOk)}
      </div>
      ${
        d.format === "groups"
          ? `<div class="ot-group-opts">
          <label>Số bảng <select data-ot-groups>${d.choices.map((g) => `<option value="${g}"${g === d.groups ? " selected" : ""}>${g} bảng</option>`).join("")}</select></label>
          <label>Mỗi bảng lấy <select data-ot-advance>
            <option value="2"${d.advance === 2 ? " selected" : ""}>nhất + nhì</option>
            <option value="1"${d.advance === 1 ? " selected" : ""}>chỉ đội nhất</option>
          </select></label>
        </div>`
          : ""
      }
      <p class="ot-draw-preview">${escapeHtml(otDrawPreview(t, ev, n, d))}</p>
      <div class="ot-draw-actions">
        <button type="button" class="btn btn-primary btn-sm" data-ot-draw${n < 2 ? " disabled" : ""}>Bốc thăm (${n} ${unit})</button>
        ${unpaid ? `<button type="button" class="btn btn-secondary btn-sm" data-ot-remind>Nhắc đóng lệ phí</button>` : ""}
      </div>
    </div>`;
}

function otRefreshDrawBox() {
  const t = openTourState.current;
  const ev = currentOtEvent(t);
  const box = document.querySelector("#open-tour-body [data-ot-drawbox]");
  if (t && ev && box) box.outerHTML = otDrawBoxHtml(t, ev);
}

function renderOtEntriesPanel(t, ev) {
  const going = ev.entries.filter((e) => !e.waiting);
  const waiting = ev.entries.filter((e) => e.waiting);
  const locked = t.status === "finished";
  const club = localStorage.getItem(OPEN_TOUR_CLUB_KEY) || "";
  return `
    <p class="ot-event-sum">${escapeHtml(otSlotsText(ev))} · ${ev.fee ? `${ev.paid} đã đóng ${escapeHtml(vnd(ev.fee))}` : "miễn lệ phí"}</p>
    ${going.length ? `<ol class="ot-entries">${going.map((e, i) => otEntryRowHtml(t, ev, e, i)).join("")}</ol>` : `<p class="muted small">Chưa có đăng ký — gửi link vào các nhóm Zalo, hoặc thêm tay bên dưới.</p>`}
    ${waiting.length ? `<h4 class="signup-sub">Danh sách chờ (${waiting.length})</h4><ol class="ot-entries">${waiting.map((e, i) => otEntryRowHtml(t, ev, e, i)).join("")}</ol>` : ""}
    ${
      locked
        ? ""
        : `<form class="ot-add" data-ot-add>
        <input type="text" name="player1" maxlength="40" placeholder="${ev.kind === "doubles" ? "VĐV 1" : "Tên VĐV"}" aria-label="${ev.kind === "doubles" ? "VĐV 1" : "Tên VĐV"}" required />
        ${ev.kind === "doubles" ? `<input type="text" name="player2" maxlength="40" placeholder="VĐV 2" aria-label="VĐV 2" required />` : ""}
        <input type="text" name="club" maxlength="40" placeholder="CLB (tùy chọn)" aria-label="Câu lạc bộ" value="${escapeHtml(club)}" />
        <button type="submit" class="btn btn-secondary btn-sm">+ Thêm</button>
      </form>
      ${otDrawBoxHtml(t, ev)}`
    }`;
}

function otScoreEditorHtml(t, ev, m) {
  if (!m) return "";
  const ready = m.a !== null && m.b !== null;
  const by = m.score_a !== null && m.scored_by ? ` <small>· ghi bởi ${escapeHtml(m.scored_by)}</small>` : "";
  const live =
    m.called_court && m.score_a === null
      ? ` <small class="ko-live">· đang đánh sân ${m.called_court}${m.called_by ? ` (${escapeHtml(m.called_by)} gọi lúc ${escapeHtml(m.called_at)})` : ""}</small>`
      : "";
  const head = `<div class="ko-editor-head"><strong>${escapeHtml(m.round_name)} · Trận ${m.no}</strong>${live}${by}</div>`;
  if (!ready) {
    const waits = [m.a_hint, m.b_hint]
      .filter(Boolean)
      .map((h) => h.replace(/^Thắng/, "đội thắng").replace(/^Thua/, "đội thua"))
      .join(" và ");
    return `<div class="ko-editor">${head}<p class="muted small">Chưa đủ 2 đội — chờ ${escapeHtml(waits || "vòng trước")}.</p></div>`;
  }
  const scored = m.score_a !== null && m.score_b !== null;
  const editing = t.status !== "finished" && (!scored || openTourState.scoreEdit === m.no);
  if (!editing) {
    return `<div class="ko-editor">${head}<ul class="tour-matches"><li class="tour-match is-done">
        <span class="tour-team${m.score_a > m.score_b ? " is-win" : ""}">${escapeHtml(m.a_name)}</span>
        <span class="tour-score">${m.score_a} – ${m.score_b}</span>
        <span class="tour-team tour-team-b${m.score_b > m.score_a ? " is-win" : ""}">${escapeHtml(m.b_name)}</span>
        <span class="tour-actions">${t.status !== "finished" ? `<button type="button" class="btn btn-ghost btn-xs" data-ot-score-edit="${m.no}">Sửa</button>` : ""}</span>
      </li></ul></div>`;
  }
  return `<div class="ko-editor">${head}<ul class="tour-matches"><li class="tour-match is-editing" data-ot-match="${m.no}">
      <span class="tour-team">${escapeHtml(m.a_name)}</span>
      <span class="tour-score-inputs">
        <input type="number" min="0" max="60" inputmode="numeric" aria-label="Điểm ${escapeHtml(m.a_name)}" value="${scored ? m.score_a : ""}" data-ot-score="a" />
        <span>–</span>
        <input type="number" min="0" max="60" inputmode="numeric" aria-label="Điểm ${escapeHtml(m.b_name)}" value="${scored ? m.score_b : ""}" data-ot-score="b" />
      </span>
      <span class="tour-team tour-team-b">${escapeHtml(m.b_name)}</span>
      <span class="tour-actions">
        <button type="button" class="btn btn-primary btn-xs" data-ot-score-save="${m.no}">Lưu</button>
        ${scored ? `<button type="button" class="btn btn-ghost btn-xs" data-ot-score-clear="${m.no}">Xóa tỷ số</button>` : ""}
      </span>
    </li></ul></div>`;
}

function otBracketShape(t, ev) {
  return { rounds: ev.bracket.rounds, matches: ev.bracket.matches, placements: ev.bracket.placements, status: t.status === "finished" ? "finished" : "open" };
}

function otChampionHtml(ev) {
  const b = ev.bracket;
  return b.champion
    ? `<div class="tour-champion">${iconImg("cup", "ico-lg")}<div><small>Vô địch ${escapeHtml(ev.name)}</small><strong>${escapeHtml(b.champion.name)}</strong></div></div>`
    : "";
}

function otAllMatches(ev) {
  const b = ev?.bracket;
  if (!b) return [];
  return [...(b.groups || []).flatMap((g) => g.matches), ...b.matches];
}

function otPickMatch(ev, selectedNo) {
  const all = otAllMatches(ev);
  const chosen = all.find((m) => m.no === selectedNo);
  if (chosen) return chosen;
  const when = (m) => (m.order != null ? m.order : 100000 + m.no);
  const ready = all.filter((m) => m.a !== null && m.b !== null && m.score_a === null).sort((x, y) => when(x) - when(y));
  return ready[0] || ev.bracket.matches.find((m) => m.stage === "final") || all[0] || null;
}

function otWhenText(m) {
  if (m.called_court && m.score_a === null) return `Đang đánh · Sân ${m.called_court}`;
  if (!m.court) return `Trận ${m.no}`;
  return `${m.time || `Lượt ${m.turn + 1}`} · Sân ${m.court}`;
}

function otGroupMatchHtml(m, selectedNo) {
  const scored = m.score_a !== null && m.score_b !== null;
  const win = (k) => (scored && m[`score_${k}`] > m[`score_${k === "a" ? "b" : "a"}`] ? " is-win" : "");
  return `<li><button type="button" class="ot-gm${scored ? " is-done" : ""}${m.no === selectedNo ? " is-selected" : ""}" data-ko-select="${m.no}">
      <span class="ot-gm-when">${escapeHtml(otWhenText(m))}</span>
      <span class="ot-gm-team${win("a")}">${escapeHtml(m.a_name)}</span>
      <span class="ot-gm-score">${scored ? `${m.score_a}–${m.score_b}` : "gặp"}</span>
      <span class="ot-gm-team is-b${win("b")}">${escapeHtml(m.b_name)}</span>
    </button></li>`;
}

function otGroupsHtml(ev, selectedNo, organiser) {
  const b = ev.bracket;
  if (!b.groups) return "";
  const cards = b.groups
    .map((g) => {
      const played = g.matches.filter((m) => m.score_a !== null && m.score_b !== null).length;
      const rows = g.rows
        .map((r) => {
          const lead = !g.done && r.played > 0 && r.rank <= b.advance;
          return `<tr class="${r.qualified ? "is-q" : lead ? "is-lead" : ""}"><td>${r.rank}</td><td class="tour-table-name">${escapeHtml(r.name)}${
            r.qualified ? ` <span class="ot-q">đi tiếp</span>` : ""
          }</td><td>${r.played}</td><td><strong>${r.won}</strong></td><td>${r.diff > 0 ? "+" : ""}${r.diff}</td></tr>`;
        })
        .join("");
      return `<div class="ot-group${g.done ? " is-done" : ""}">
          <div class="ot-group-head"><strong>Bảng ${escapeHtml(g.name)}</strong><small>${g.done ? "Đã xong" : `${played}/${g.matches.length} trận`}${
            organiser && g.locked_by.length ? " · đã khóa" : ""
          }</small></div>
          <div class="tour-table-wrap"><table class="tour-table ot-group-table">
            <thead><tr><th>#</th><th>${ev.kind === "doubles" ? "Cặp" : "VĐV"}</th><th>Tr</th><th>T</th><th>HS</th></tr></thead>
            <tbody>${rows}</tbody>
          </table></div>
          ${tieNotesHtml(g.rows, g.done)}
          <ul class="ot-gm-list">${g.matches.map((m) => otGroupMatchHtml(m, selectedNo)).join("")}</ul>
        </div>`;
    })
    .join("");
  return `<h4 class="signup-sub ot-stage-head">Vòng bảng <small>· mỗi bảng lấy ${b.advance === 2 ? "nhất + nhì" : "đội nhất"} vào vòng trong</small></h4>
    <div class="ot-groups">${cards}</div>
    <p class="muted small ot-tie-rule">${TIE_RULE_TEXT}</p>
    <h4 class="signup-sub ot-stage-head">Vòng loại trực tiếp <small>· ô trống tự điền khi bảng đánh xong</small></h4>`;
}

// Group tables use the BWF tie-break order (tournament.standings): each row's ahead_by says
// why it sits above the next row although both won as many matches.
const TIE_RULE_TEXT =
  "Xếp theo số trận thắng. Bằng nhau: 2 đội thì đội thắng trận gặp nhau xếp trên; 3 đội trở lên thì xét hiệu số điểm, còn 2 đội bằng thì xét trận gặp nhau; vẫn bằng hoàn toàn thì app bốc thăm (luật BWF).";

function tieNotesHtml(rows, done) {
  if (!done || !rows?.length) return "";
  const sign = (n) => `${n > 0 ? "+" : ""}${n}`;
  const notes = [];
  rows.forEach((r, i) => {
    const next = rows[i + 1];
    if (!r.ahead_by || !next) return;
    const a = `<strong>${escapeHtml(r.name)}</strong>`;
    const b = escapeHtml(next.name);
    if (r.ahead_by === "h2h") notes.push(`${a} xếp trên ${b} vì thắng trận gặp nhau.`);
    else if (r.ahead_by === "points") notes.push(`${a} xếp trên ${b} nhờ hiệu số điểm (${sign(r.diff)} so với ${sign(next.diff)}).`);
    else if (r.ahead_by === "games") notes.push(`${a} xếp trên ${b} nhờ hiệu số trận.`);
    else if (r.ahead_by === "scored") notes.push(`${a} xếp trên ${b} nhờ ghi nhiều điểm hơn.`);
    else if (r.ahead_by === "lots") notes.push(`${a} và ${b} bằng nhau hoàn toàn (thắng, hiệu số, trận gặp nhau) — app bốc thăm: ${a} xếp trên.`);
  });
  return notes.length ? `<ul class="tour-tie-notes">${notes.map((n) => `<li>${n}</li>`).join("")}</ul>` : "";
}

function otGroupLockNote(ev, m) {
  const g = (ev.bracket.groups || []).find((x) => x.name === m.group);
  return g?.locked_by?.length
    ? `<p class="muted small ot-lock-note">Bảng ${escapeHtml(g.name)} đã khóa vì vòng loại trực tiếp có tỷ số trận ${g.locked_by.join(", ")} — xóa tỷ số các trận đó trước nếu cần sửa vòng bảng.</p>`
    : "";
}

function renderOtBracketPanel(t, ev) {
  const b = ev.bracket;
  const shape = otBracketShape(t, ev);
  const selected = otPickMatch(ev, openTourState.koSelected);
  const inGroups = selected?.stage === "group";
  const editor = otScoreEditorHtml(t, ev, selected);
  return `
    <p class="ot-event-sum">${b.teams} ${otUnit(ev)}${b.groups ? ` · ${b.groups.length} bảng` : ""} · ${b.progress.done}/${b.progress.total} trận đã có tỷ số</p>
    ${otChampionHtml(ev)}
    ${renderKnockoutPlaces(shape)}
    ${
      t.status !== "finished"
        ? `<p class="muted small ko-tip">Bấm một trận để nhập tỷ số. ${b.groups ? "Bảng đánh xong thì đội đi tiếp tự vào nhánh loại trực tiếp." : "Đội thắng tự vào vòng sau."}</p>`
        : ""
    }
    ${
      !t.courts && t.status !== "finished"
        ? `<p class="muted small ot-sched-hint">Muốn app xếp <b>giờ và sân</b> cho từng trận? <button type="button" class="ot-link" data-ot-edit>Sửa giải</button> → nhập số sân.</p>`
        : ""
    }
    ${otGroupsHtml(ev, selected?.no, true)}
    ${inGroups ? `${editor}${otGroupLockNote(ev, selected)}` : ""}
    <div data-ot-bracket>${renderKnockoutBracket(shape, inGroups ? 0 : selected?.no)}</div>
    ${inGroups ? "" : editor}
    <div class="ot-draw-actions">
      <button type="button" class="btn btn-primary btn-sm" data-ot-image>${iconImg("picture")} Ảnh gửi nhóm</button>
      <button type="button" class="btn btn-secondary btn-sm" data-ot-results>Copy kết quả gửi Zalo</button>
      ${b.progress.done === 0 && t.status !== "finished" ? `<button type="button" class="btn btn-ghost btn-sm" data-ot-undraw>Bốc thăm lại</button>` : ""}
    </div>`;
}

function otAddMinutes(hhmm, minutes) {
  const [h, m] = String(hhmm || "").split(":").map(Number);
  if (!Number.isFinite(h) || !Number.isFinite(m)) return "";
  const total = h * 60 + m + minutes;
  return `${String(Math.floor(total / 60) % 24).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

function otScheduleHtml(t, { mine = null, mineOnly = false, organiser = false } = {}) {
  const all = t.schedule || [];
  if (!all.length) return `<p class="muted small">Bốc thăm xong, app tự xếp giờ và sân cho từng trận.</p>`;
  const isMine = (r) => Boolean(mine) && (mine.has(r.a) || mine.has(r.b));
  const rows = mineOnly ? all.filter(isMine) : all;
  const slots = new Map();
  rows.forEach((r) => {
    if (!slots.has(r.turn)) slots.set(r.turn, []);
    slots.get(r.turn).push(r);
  });
  const lastSlot = Math.max(...all.map((r) => r.turn));
  const end = t.start_time ? otAddMinutes(t.start_time, (lastSlot + 1) * t.match_minutes) : "";
  const done = all.filter((r) => r.score_a !== null && r.score_b !== null).length;
  const tag = organiser ? "button" : "div";
  const body = [...slots.entries()]
    .map(
      ([slot, list]) => `<li class="ot-sched-slot">
        <div class="ot-sched-time">${escapeHtml(list[0].time || `Lượt ${slot + 1}`)}</div>
        <div class="ot-sched-list">${list
          .map((r) => {
            const scored = r.score_a !== null && r.score_b !== null;
            const side = (k) =>
              `<span class="${r[`${k}_name`] ? "" : "is-tbd"}">${escapeHtml(r[`${k}_name`] || r[`${k}_hint`] || "Chờ xác định")}</span>`;
            const live = !scored && r.called_court;
            return `<${tag}${organiser ? ` type="button" data-ot-goto="${r.event_id}:${r.no}"` : ""} class="ot-sched-m${scored ? " is-done" : ""}${
              isMine(r) ? " is-mine" : ""
            }${live ? " is-live" : ""}">
                <span class="ot-sched-court">${live ? `Sân ${r.called_court} · đang đánh` : `Sân ${r.court}`}</span>
                <span class="ot-sched-ev">${escapeHtml(r.event_name)} · ${escapeHtml(r.round_name)} · Trận ${r.no}</span>
                <span class="ot-sched-teams">${side("a")} <i>${scored ? `${r.score_a}–${r.score_b}` : "gặp"}</i> ${side("b")}</span>
              </${tag}>`;
          })
          .join("")}</div>
      </li>`
    )
    .join("");
  return `<p class="ot-event-sum">${t.courts} sân · ~${t.match_minutes} phút/trận · ${done}/${all.length} trận đã đánh${end ? ` · dự kiến xong khoảng ${end}` : ""}</p>
    <p class="muted small">Lịch dự kiến — trận trước xong sớm thì gọi trận sau vào sân sớm. Không ai phải đánh 2 sân cùng lúc; khi được, ai cũng có ít nhất 1 lượt nghỉ giữa 2 trận.</p>
    ${
      mine && mine.size
        ? `<label class="checkbox-inline ot-mine-only"><input type="checkbox" data-ot-mine-only${mineOnly ? " checked" : ""} /> <span>Chỉ trận của tôi</span></label>`
        : ""
    }
    ${mineOnly && !rows.length ? `<p class="muted small">Chưa thấy trận nào của bạn — trận vòng sau hiện khi đã rõ đội.</p>` : ""}
    <ol class="ot-sched">${body}</ol>
    ${organiser ? `<div class="ot-draw-actions"><button type="button" class="btn btn-secondary btn-sm" data-ot-export="schedule">Tải lịch thi đấu (Excel)</button></div>` : ""}`;
}

function otSponsorsHtml(t) {
  const list = t.sponsors || [];
  if (!list.length) return "";
  return `<div class="ot-sponsors-box">
      <span class="ot-sponsor-tag">Tài trợ</span>
      <ul>${list
        .map(
          (sp) => `<li>${
            sp.url
              ? `<a href="${escapeHtml(sp.url)}" target="_blank" rel="sponsored nofollow noopener" data-ot-sponsor>${escapeHtml(sp.name)}</a>`
              : `<strong>${escapeHtml(sp.name)}</strong>`
          }${sp.note ? `<small>${escapeHtml(sp.note)}</small>` : ""}</li>`
        )
        .join("")}</ul>
    </div>`;
}

async function otDownload(t, what) {
  try {
    const res = await fetch(`/api/open-tours/${t.id}/export.csv?what=${what}`, { headers: authHeaders() });
    if (res.status === 401) {
      dropGroupAccess();
      return;
    }
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      showToast(errorDetail(data, "Không tải được file."));
      return;
    }
    const blob = await res.blob();
    const link = document.createElement("a");
    const named = (res.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/);
    link.href = URL.createObjectURL(blob);
    link.download = named ? named[1] : `giai-${what}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
    showToast(what === "schedule" ? "Đã tải lịch thi đấu — mở bằng Excel." : "Đã tải danh sách VĐV — mở bằng Excel.");
  } catch (_) {
    showToast("Không tải được file. Kiểm tra mạng rồi thử lại.");
  }
}

function renderOpenTourManage() {
  const t = openTourState.current;
  const body = document.getElementById("open-tour-body");
  if (!t || !body) return;
  const ev = currentOtEvent(t);
  if (ev) openTourState.eventId = ev.id;
  if (t.cap) openTourState.selling = Boolean(t.cap.selling);
  const showSchedule = openTourState.view === "schedule" && (t.schedule || []).length > 0;
  const status = OT_STATUS[t.status] || OT_STATUS.open;
  const r = t.receiver;
  const needsReceiver = t.events.some((e) => e.fee) && !r;
  const why = t.status === "open" && !t.reg_open ? (t.full ? " · đã đủ suất miễn phí" : " · quá hạn đăng ký") : "";
  body.innerHTML = `
    <div class="signup-hero">
      ${iconImg("medal", "ico-lg")}
      <div>
        <strong>${escapeHtml(t.title)}</strong>
        <span>${escapeHtml(openTourWhen(t))}${t.venue ? ` · ${escapeHtml(t.venue)}` : ""}</span>
        <small><span class="ot-status is-${escapeHtml(t.status)}">${escapeHtml(status.label)}${escapeHtml(why)}</span>${
          t.reg_deadline ? ` · hạn ĐK ${escapeHtml(signupWhen(t.reg_deadline))}` : ""
        }</small>
      </div>
    </div>
    <div class="ot-actions">
      <button type="button" class="btn btn-primary btn-sm" data-ot-share>Gửi link mời các CLB</button>
      <button type="button" class="btn btn-secondary btn-sm" data-ot-copy-link>Copy link</button>
      <a class="btn btn-ghost btn-sm" href="${escapeHtml(openTourLink(t.token))}" target="_blank" rel="noopener">Xem trang đăng ký</a>
      ${t.status !== "finished" ? `<button type="button" class="btn btn-ghost btn-sm" data-ot-edit>Sửa</button>` : ""}
      ${t.total_entries ? `<button type="button" class="btn btn-ghost btn-sm" data-ot-export="entries">Tải danh sách (Excel)</button>` : ""}
    </div>
    ${
      needsReceiver
        ? `<p class="warning-banner">Chưa có người nhận lệ phí (thành viên có STK) — bấm Sửa để chọn, VĐV mới thấy mã QR.</p>`
        : r
          ? `<p class="muted small ot-receiver">Lệ phí chuyển vào: <b>${escapeHtml(r.name)}</b> · ${escapeHtml(r.bank_id)} •••${escapeHtml(String(r.account_no).slice(-4))}</p>`
          : ""
    }
    ${
      t.sponsors?.length
        ? `<p class="muted small ot-receiver">Nhà tài trợ: <b>${t.sponsors.map((sp) => escapeHtml(sp.name)).join(", ")}</b> · hiện trên trang đăng ký với nhãn “Tài trợ”</p>`
        : ""
    }
    ${renderOpenTourCap(t)}
    ${otRefBoxHtml(t)}
    <div class="ot-tabs" role="tablist">${t.events
      .map((e) => {
        const on = !showSchedule && e.id === ev?.id;
        return `<button type="button" role="tab" class="ot-tab${on ? " is-active" : ""}" aria-selected="${on}" data-ot-tab="${e.id}">
          ${escapeHtml(e.name)} <small>${e.drawn ? (e.bracket?.groups ? "vòng bảng" : "nhánh đấu") : `${e.count}${e.max_entries ? `/${e.max_entries}` : ""}`}</small></button>`;
      })
      .join("")}${
      (t.schedule || []).length
        ? `<button type="button" role="tab" class="ot-tab ot-tab-sched${showSchedule ? " is-active" : ""}" aria-selected="${showSchedule}" data-ot-view="schedule">${iconImg(
            "calendar"
          )} Lịch thi đấu</button>`
        : ""
    }</div>
    <div class="ot-panel">${
      showSchedule ? otScheduleHtml(t, { organiser: true }) : ev ? (ev.drawn ? renderOtBracketPanel(t, ev) : renderOtEntriesPanel(t, ev)) : ""
    }</div>
    <div class="tour-footer ot-footer">
      ${
        t.status === "open"
          ? `<button type="button" class="btn btn-secondary btn-xs" data-ot-status="closed">Đóng đăng ký</button>`
          : t.status === "closed"
            ? `<button type="button" class="btn btn-secondary btn-xs" data-ot-status="open">Mở lại đăng ký</button>`
            : `<button type="button" class="btn btn-secondary btn-xs" data-ot-status="closed">Mở lại để sửa tỷ số</button>`
      }
      ${t.status !== "finished" ? `<button type="button" class="btn btn-secondary btn-xs" data-ot-status="finished">Kết thúc giải</button>` : ""}
      <button type="button" class="btn btn-ghost-danger btn-xs" data-ot-delete>Xóa giải</button>
    </div>`;
}

async function otAction(fn, okText) {
  if (openTourState.busy) return null;
  openTourState.busy = true;
  try {
    const res = await fn();
    if (res && res.events) openTourState.current = res;
    if (okText) showToast(okText);
    renderOpenTourManage();
    return res;
  } catch (err) {
    showToast(err.message);
    return null;
  } finally {
    openTourState.busy = false;
    loadOpenTours();
  }
}

function otSaveScore(t, ev, no) {
  const li = document.querySelector(`#open-tour-body [data-ot-match="${no}"]`);
  const a = li?.querySelector('[data-ot-score="a"]').value;
  const b = li?.querySelector('[data-ot-score="b"]').value;
  if (a === "" || b === "") return showToast("Nhập điểm của cả 2 bên.");
  if (Number(a) === Number(b)) return showToast("Một trận không thể hòa — nhập tỷ số có đội thắng.");
  return otAction(async () => {
    const res = await api(`/api/open-tours/${t.id}/events/${ev.id}/matches/${no}`, {
      method: "PUT",
      body: JSON.stringify({ score_a: Number(a), score_b: Number(b) }),
    });
    openTourState.scoreEdit = null;
    // Move on to the next match that has both sides and no score yet.
    const fresh = res.events.find((x) => x.id === ev.id);
    const next = fresh?.bracket ? otPickMatch(fresh, -1) : null;
    openTourState.koSelected = next && next.score_a === null ? next.no : no;
    return res;
  }, "Đã lưu tỷ số.");
}

function onOpenTourBodyClick(e) {
  const t = openTourState.current;
  if (!t) return;
  const ev = currentOtEvent(t);
  const tab = e.target.closest("[data-ot-tab]");
  if (tab) {
    openTourState.eventId = Number(tab.dataset.otTab);
    openTourState.view = null;
    openTourState.koSelected = null;
    openTourState.scoreEdit = null;
    return renderOpenTourManage();
  }
  if (e.target.closest("[data-ot-view]")) {
    openTourState.view = "schedule";
    return renderOpenTourManage();
  }
  const go = e.target.closest("[data-ot-goto]");
  if (go) {
    const [evId, no] = go.dataset.otGoto.split(":").map(Number);
    openTourState.view = null;
    openTourState.eventId = evId;
    openTourState.koSelected = no;
    openTourState.scoreEdit = null;
    renderOpenTourManage();
    document.querySelector("#open-tour-body .ko-editor")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return;
  }
  const exp = e.target.closest("[data-ot-export]");
  if (exp) return otDownload(t, exp.dataset.otExport);
  const refBtn = e.target.closest("[data-ot-ref]");
  if (refBtn) return otRefAction(t, refBtn.dataset.otRef);
  if (e.target.closest("[data-ot-image]") && ev?.bracket) return openOpenTourImage(t, ev);
  if (e.target.closest("[data-ot-share]")) return shareOpenTour(t);
  if (e.target.closest("[data-ot-copy-link]")) return otCopy(openTourLink(t.token), "Đã copy link đăng ký giải.", "Copy link:");
  if (e.target.closest("[data-ot-edit]")) {
    closeModal("modal-open-tour");
    return openOpenTourForm(t);
  }
  const acc = e.target.closest("[data-ot-copy-acc]");
  if (acc) return otCopy(acc.dataset.otCopyAcc, "Đã copy số tài khoản.", "Copy số tài khoản:");
  if (e.target.closest("[data-ot-unlock-show]")) {
    openTourState.showUnlock = true;
    return renderOpenTourManage();
  }
  if (e.target.closest("[data-ot-unlock-request]")) {
    return otAction(() => api(`/api/open-tours/${t.id}/unlock-request`, { method: "POST" }), "Quét mã QR để chuyển phí mở khóa.");
  }
  const paid = e.target.closest("[data-ot-paid]");
  if (paid) {
    return otAction(() =>
      api(`/api/open-tours/${t.id}/entries/${paid.dataset.otPaid}/paid`, { method: "POST", body: JSON.stringify({ paid: paid.dataset.paid !== "1" }) })
    );
  }
  const remove = e.target.closest("[data-ot-remove]");
  if (remove) {
    const entry = ev?.entries.find((x) => x.id === Number(remove.dataset.otRemove));
    if (!entry || !confirm(`Xóa đăng ký “${entry.name}”?${entry.paid ? "\n\nĐăng ký này đã đóng lệ phí — nhớ hoàn tiền cho họ." : ""}`)) return;
    return otAction(() => api(`/api/open-tours/${t.id}/entries/${entry.id}`, { method: "DELETE" }), "Đã xóa đăng ký.");
  }
  if (e.target.closest("[data-ot-remind]")) {
    trackMonetizationEvent("open_tour_share", "remind");
    return otCopy(otRemindText(t), "Đã copy lời nhắc. Dán vào nhóm Zalo của giải nhé!", "Copy lời nhắc:");
  }
  if (e.target.closest("[data-ot-draw]") && ev) {
    const n = otDrawable(ev);
    const d = otDrawSetup(ev, n);
    const how = d.format === "groups" ? `${d.groups} bảng, mỗi bảng lấy ${d.advance === 2 ? "nhất + nhì" : "đội nhất"}` : "loại trực tiếp";
    if (!confirm(`Bốc thăm ${ev.name}: ${n} ${otUnit(ev)}, ${how}? Sau khi bốc thăm, nội dung này không nhận thêm đăng ký.`)) return;
    openTourState.koSelected = null;
    return otAction(
      () =>
        api(`/api/open-tours/${t.id}/events/${ev.id}/draw`, {
          method: "POST",
          body: JSON.stringify({ only_paid: true, format: d.format, groups: d.format === "groups" ? d.groups : 0, advance: d.advance }),
        }),
      `Đã bốc thăm ${ev.name}!`
    );
  }
  if (e.target.closest("[data-ot-undraw]") && ev) {
    if (!confirm("Hủy nhánh đấu hiện tại để bốc thăm lại?")) return;
    openTourState.koSelected = null;
    return otAction(() => api(`/api/open-tours/${t.id}/events/${ev.id}/draw`, { method: "DELETE" }), "Đã hủy nhánh đấu.");
  }
  if (e.target.closest("[data-ot-results]") && ev?.bracket) {
    trackMonetizationEvent("open_tour_share", "results");
    return otCopy(otResultText(t, ev), "Đã copy kết quả. Dán vào nhóm Zalo nhé!", "Copy kết quả:");
  }
  const ko = e.target.closest("[data-ko-select]");
  if (ko) {
    openTourState.koSelected = Number(ko.dataset.koSelect);
    openTourState.scoreEdit = null;
    renderOpenTourManage();
    document.querySelector("#open-tour-body .ko-editor")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return;
  }
  const edit = e.target.closest("[data-ot-score-edit]");
  if (edit) {
    openTourState.scoreEdit = Number(edit.dataset.otScoreEdit);
    return renderOpenTourManage();
  }
  const save = e.target.closest("[data-ot-score-save]");
  if (save && ev) return otSaveScore(t, ev, Number(save.dataset.otScoreSave));
  const clear = e.target.closest("[data-ot-score-clear]");
  if (clear && ev) {
    return otAction(async () => {
      const res = await api(`/api/open-tours/${t.id}/events/${ev.id}/matches/${clear.dataset.otScoreClear}`, { method: "DELETE" });
      openTourState.scoreEdit = null;
      return res;
    }, "Đã xóa tỷ số.");
  }
  const status = e.target.closest("[data-ot-status]");
  if (status) {
    const next = status.dataset.otStatus;
    if (next === "finished" && !confirm("Kết thúc giải? Tỷ số sẽ khóa lại (mở lại được nếu cần sửa).")) return;
    return otAction(
      () => api(`/api/open-tours/${t.id}`, { method: "PATCH", body: JSON.stringify({ status: next }) }),
      next === "open" ? "Đã mở lại đăng ký." : next === "closed" ? "Đã đóng đăng ký." : "Đã kết thúc giải. Chúc mừng các nhà vô địch! 🏆"
    );
  }
  if (e.target.closest("[data-ot-delete]")) {
    const paidCount = t.events.reduce((sum, x) => sum + x.entries.filter((y) => y.paid).length, 0);
    const question = `Xóa giải “${t.title}”? Danh sách đăng ký và nhánh đấu sẽ mất hẳn.${
      paidCount ? `\n\n${paidCount} đăng ký đã đóng lệ phí — nhớ hoàn tiền cho họ.` : ""
    }`;
    if (!confirm(question)) return;
    api(`/api/open-tours/${t.id}`, { method: "DELETE" })
      .then(() => {
        closeModal("modal-open-tour");
        openTourState.current = null;
        showToast("Đã xóa giải.");
        loadOpenTours();
      })
      .catch((err) => showToast(err.message));
  }
}

function onOpenTourBodySubmit(e) {
  const form = e.target.closest("[data-ot-add]");
  const t = openTourState.current;
  const ev = currentOtEvent(t);
  if (!form || !t || !ev) return;
  e.preventDefault();
  const player1 = form.player1.value.trim();
  const player2 = form.player2 ? form.player2.value.trim() : "";
  const club = form.club.value.trim();
  if (!player1 || (ev.kind === "doubles" && !player2)) return showToast(ev.kind === "doubles" ? "Nhập tên cả 2 VĐV." : "Nhập tên VĐV.");
  if (club) localStorage.setItem(OPEN_TOUR_CLUB_KEY, club);
  otAction(async () => {
    const res = await api(`/api/open-tours/${t.id}/entries`, {
      method: "POST",
      body: JSON.stringify({ event_id: ev.id, player1, player2, club }),
    });
    if (res.duplicate) showToast("Đăng ký này đã có trong danh sách.");
    return res;
  }).then((res) => {
    if (res && !res.duplicate) document.querySelector("#open-tour-body [data-ot-add] input[name=player1]")?.focus();
  });
}

function onOpenTourBodyChange(e) {
  const t = openTourState.current;
  if (!t) return;
  const d = openTourState.draw;
  if (d && e.target.closest("[data-ot-format], [data-ot-groups], [data-ot-advance]")) d.touched = true;
  if (d && e.target.closest("[data-ot-format]")) {
    d.format = e.target.value;
    return otRefreshDrawBox();
  }
  if (d && e.target.closest("[data-ot-groups]")) {
    d.groups = Number(e.target.value);
    return otRefreshDrawBox();
  }
  if (d && e.target.closest("[data-ot-advance]")) {
    d.advance = Number(e.target.value);
    return otRefreshDrawBox();
  }
  const seed = e.target.closest("[data-ot-seed]");
  if (!seed) return;
  const value = Math.max(0, Math.min(64, Math.round(Number(seed.value) || 0)));
  otAction(() => api(`/api/open-tours/${t.id}/entries/${seed.dataset.otSeed}`, { method: "PUT", body: JSON.stringify({ seed: value }) }));
}

function onOpenTourBodyKeydown(e) {
  if (e.key !== "Enter") return;
  const input = e.target.closest("[data-ot-score]");
  const t = openTourState.current;
  if (!input || !t) return;
  e.preventDefault();
  const li = input.closest("[data-ot-match]");
  otSaveScore(t, currentOtEvent(t), Number(li.dataset.otMatch));
}

function bindOpenTourEvents() {
  document.getElementById("btn-open-tour-new")?.addEventListener("click", () => openOpenTourForm());
  document.getElementById("btn-open-tour-intro")?.addEventListener("click", () => {
    trackMonetizationEvent("open_tour_open", "intro");
    openOpenTourForm();
  });
  document.getElementById("open-tours-list")?.addEventListener("click", (e) => {
    const row = e.target.closest("[data-ot-manage]");
    if (row) openOpenTourManage(Number(row.dataset.otManage));
  });
  document.getElementById("form-open-tour")?.addEventListener("submit", submitOpenTourForm);
  document.getElementById("ot-event-presets")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-ot-preset]");
    if (!btn) return;
    const [name, kind] = btn.dataset.otPreset.split("|");
    otAddEventRow(name, kind);
  });
  document.getElementById("btn-ot-sponsor-add")?.addEventListener("click", () => {
    const box = document.getElementById("ot-sponsors");
    if (box.querySelectorAll("[data-ot-sponsor-row]").length >= (Number(box.dataset.limit) || 1)) return otSponsorHint();
    box.insertAdjacentHTML("beforeend", otSponsorRowHtml());
    box.lastElementChild.querySelector(".ot-sp-name").focus();
    otSponsorHint();
  });
  document.getElementById("ot-sponsors")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-ot-sponsor-remove]");
    if (!btn) return;
    btn.closest("[data-ot-sponsor-row]").remove();
    otSponsorHint();
  });
  document.getElementById("ot-events")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-ot-event-remove]");
    if (!btn) return;
    const rows = document.querySelectorAll("#ot-events [data-ot-event-row]");
    if (rows.length <= 1) return showToast("Giải cần ít nhất 1 nội dung.");
    btn.closest("[data-ot-event-row]").remove();
  });
  const body = document.getElementById("open-tour-body");
  body?.addEventListener("click", onOpenTourBodyClick);
  body?.addEventListener("submit", onOpenTourBodySubmit);
  body?.addEventListener("change", onOpenTourBodyChange);
  body?.addEventListener("keydown", onOpenTourBodyKeydown);
  const pub = document.getElementById("open-tour-public-body");
  pub?.addEventListener("click", onPublicOpenTourClick);
  pub?.addEventListener("submit", onPublicOpenTourSubmit);
  const refBody = document.getElementById("open-tour-ref-body");
  refBody?.addEventListener("click", onRefereeClick);
  refBody?.addEventListener("change", onRefereeChange);
  refBody?.addEventListener("input", onRefereeInput);
  refBody?.addEventListener("keydown", onRefereeKeydown);
  pub?.addEventListener("change", (e) => {
    if (e.target.matches("[name=event]")) renderPublicOpenTourForm();
    if (e.target.matches("[data-ot-mine-only]")) {
      openTourState.publicMineOnly = e.target.checked;
      otRenderPublicPanel();
    }
  });
}

// ----- Public page /?giai=<token> -----

function otMine(token) {
  try {
    const all = JSON.parse(localStorage.getItem(OPEN_TOUR_MINE_KEY) || "{}");
    return Array.isArray(all[token]) ? all[token].map(Number) : [];
  } catch (_) {
    return [];
  }
}

function setOtMine(token, ids) {
  let all = {};
  try {
    all = JSON.parse(localStorage.getItem(OPEN_TOUR_MINE_KEY) || "{}") || {};
  } catch (_) {}
  all[token] = [...new Set(ids.map(Number))];
  try {
    localStorage.setItem(OPEN_TOUR_MINE_KEY, JSON.stringify(all));
  } catch (_) {}
}

async function openPublicOpenTour(token) {
  openTourState.publicToken = String(token || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!openTourState.publicToken) return;
  openModal("modal-open-tour-public");
  const body = document.getElementById("open-tour-public-body");
  body.innerHTML = `<p class="muted small">Đang mở giải…</p>`;
  try {
    openTourState.publicData = await api(`/api/public/open-tours/${openTourState.publicToken}`);
    trackMonetizationEvent("open_tour_view", "link");
  } catch (err) {
    openTourState.publicData = null;
    body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  openTourState.seenCalls = new Set(otMyCalls(openTourState.publicData).map((c) => c.key));
  renderPublicOpenTour();
  clearInterval(openTourState.publicTimer);
  openTourState.publicTimer = setInterval(otPublicTick, 30000);
}

// Matches of this phone's registrations that a referee has called to a court.
function otMyCalls(t) {
  const mine = new Set(otMine(t.token));
  const out = [];
  t.events.forEach((ev) => {
    if (!ev.bracket) return;
    otAllMatches(ev).forEach((m) => {
      if (!m.called_court || m.score_a !== null) return;
      const id = mine.has(m.a) ? m.a : mine.has(m.b) ? m.b : null;
      if (id !== null) out.push({ key: `${ev.id}:${m.no}:${m.called_court}`, ev, m, id });
    });
  });
  return out;
}

function otKeepPublicForm() {
  const form = document.querySelector("#open-tour-public-body [data-ot-register]");
  const keep = form ? { event: form.event.value, p1: form.player1.value, p2: form.player2.value, club: form.club.value, contact: form.contact.value } : null;
  return () => {
    const fresh = document.querySelector("#open-tour-public-body [data-ot-register]");
    if (!keep || !fresh) return;
    if ([...fresh.event.options].some((o) => o.value === keep.event)) fresh.event.value = keep.event;
    fresh.player1.value = keep.p1;
    fresh.player2.value = keep.p2;
    fresh.club.value = keep.club;
    fresh.contact.value = keep.contact;
    renderPublicOpenTourForm();
  };
}

async function otPublicTick() {
  const modal = document.getElementById("modal-open-tour-public");
  if (!modal || modal.classList.contains("hidden")) {
    clearInterval(openTourState.publicTimer);
    openTourState.publicTimer = null;
    return;
  }
  const t = openTourState.publicData;
  if (!t || document.hidden || openTourState.busy || t.status === "finished" || !t.events.some((ev) => ev.drawn) || otTyping(modal)) return;
  let fresh;
  try {
    fresh = await api(`/api/public/open-tours/${openTourState.publicToken}`);
  } catch (_) {
    return;
  }
  if (fresh.token !== openTourState.publicData?.token || otTyping(modal) || openTourState.busy) return;
  openTourState.publicData = fresh;
  const restore = otKeepPublicForm();
  renderPublicOpenTour();
  restore();
  const seen = openTourState.seenCalls || new Set();
  const news = otMyCalls(fresh).filter((c) => !seen.has(c.key));
  news.forEach((c) => seen.add(c.key));
  openTourState.seenCalls = seen;
  if (news.length) {
    try {
      navigator.vibrate?.([250, 120, 250]);
    } catch (_) {}
    showToast(`Tới lượt bạn: mời vào Sân ${news[0].m.called_court} ngay!`);
    document.getElementById("ot-called")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
}

function otAllEntries(t) {
  return t.events.flatMap((ev) => ev.entries.map((e) => ({ ...e, event: ev })));
}

function otFeeNote(t, entry, code = "") {
  const who = removeVietnameseTones(`${entry.player1} ${entry.player2 || ""}`).toUpperCase().replace(/\s+/g, " ").trim();
  return withPayCode(code, `LP ${String(t.token).slice(0, 6)} ${who}`);
}

function otPayBoxHtml(t, entries, id = "") {
  const r = t.receiver;
  if (!r || !entries.length) return "";
  const amount = entries.reduce((sum, e) => sum + e.fee, 0);
  const code = entries[0].pay_code || "";
  const note = otFeeNote(t, entries[0], code);
  const qr = buildVietQrUrl({
    bankId: r.bank_id,
    accountNo: r.account_no,
    accountName: r.account_name || removeVietnameseTones(r.name).toUpperCase(),
    amount,
    addInfo: note,
  });
  const who = entries.length === 1 ? ` · ${escapeHtml(entries[0].name)}` : ` (${entries.length} đăng ký)`;
  return `<div class="signup-deposit-pay ot-fee-pay"${id ? ` id="${id}"` : ""}>
      <div class="signup-deposit-pay-text">
        <strong>Đóng lệ phí ${vnd(amount)}${who}</strong>
        <span>${escapeHtml(r.name)} · ${escapeHtml(r.bank_id)} <b>${escapeHtml(r.account_no)}</b>
          <button type="button" class="bank-offer-code" data-ot-copy-acc="${escapeHtml(r.account_no)}" title="Bấm để sao chép">${COPY_ICON_SVG}</button></span>
        <span>Nội dung: <b>${escapeHtml(note)}</b></span>
        <small>${
          code ? "Giữ nguyên nội dung — tiền về là đăng ký tự chuyển sang “Đã đóng lệ phí”." : "Ban tổ chức thấy tiền về sẽ xác nhận cho bạn."
        } Tiền vào thẳng tài khoản ban tổ chức.</small>
      </div>
      <img class="signup-deposit-qr" src="${escapeHtml(qr)}" alt="Mã VietQR đóng lệ phí ${escapeHtml(vnd(amount))}" loading="lazy" />
    </div>`;
}

function otMyEntriesHtml(t, mine) {
  const entries = otAllEntries(t).filter((e) => mine.has(e.id));
  if (!entries.length) return "";
  const calls = otMyCalls(t);
  const called = new Set(calls.map((c) => c.id));
  const banner = calls.length
    ? `<div class="ot-called" id="ot-called" role="status">${calls
        .map(({ ev, m, id }) => {
          const me = m.a === id ? m.a_name : m.b_name;
          const rival = m.a === id ? m.b_name : m.a_name;
          return `<div class="ot-called-row">
              ${iconImg("whistle", "ico-lg")}
              <div><strong>Mời bạn vào Sân ${m.called_court} ngay!</strong>
                <span>${escapeHtml(me)} gặp ${escapeHtml(rival)}</span>
                <small>${escapeHtml(ev.name)} · ${escapeHtml(m.round_name)} · trọng tài gọi lúc ${escapeHtml(m.called_at || "")}</small></div>
            </div>`;
        })
        .join("")}</div>`
    : "";
  const finished = t.status === "finished";
  const unpaid = entries.filter((e) => !e.paid && !e.waiting && e.fee > 0 && !e.event.drawn);
  const rows = entries
    .map((e) => {
      const status = e.paid
        ? `<span class="signup-paid-pill">✓ Đã đóng lệ phí</span>`
        : e.waiting
          ? `<span class="ot-wait-pill">Danh sách chờ</span>`
          : e.fee
            ? `<span class="ot-due-pill">Chờ đóng ${escapeHtml(vnd(e.fee))}</span>`
            : `<span class="signup-paid-pill">✓ Đã ghi danh</span>`;
      const canWithdraw = !e.paid && !e.event.drawn && !finished;
      const sched = t.schedule || [];
      const next = sched.find((r) => (r.a === e.id || r.b === e.id) && r.score_a === null && !r.called_court);
      const rival = next ? (next.a === e.id ? next.b_name || next.b_hint : next.a_name || next.a_hint) : "";
      // How many matches still go on court before this one: a known wait feels shorter.
      const ahead = next ? sched.filter((r) => r.order < next.order && r.score_a === null && !r.called_court).length : 0;
      const wait = next
        ? ahead
          ? ` · còn ${ahead} trận trước bạn${t.courts ? ` (~${Math.ceil(ahead / t.courts) * t.match_minutes} phút)` : ""}`
          : " · bạn là trận kế tiếp, khởi động nhé!"
        : "";
      const nextText =
        next && !called.has(e.id) ? `Trận tới: ${next.time || `lượt ${next.turn + 1}`} · dự kiến Sân ${next.court}${rival ? ` · gặp ${rival}` : ""}${wait}` : "";
      return `<li>
          <span class="ot-entry-main"><strong>${escapeHtml(e.name)}</strong><small>${escapeHtml(e.event.name)}${e.club ? ` · ${escapeHtml(e.club)}` : ""}</small>${
            nextText ? `<small class="ot-next">${escapeHtml(nextText)}</small>` : ""
          }</span>
          ${status}
          ${canWithdraw ? `<button type="button" class="btn btn-ghost btn-xs" data-ot-withdraw="${e.id}">Rút tên</button>` : ""}
        </li>`;
    })
    .join("");
  const pay = unpaid.length && !finished ? otPayBoxHtml(t, unpaid, "ot-fee-pay") : "";
  return `<div class="ot-mine">${banner}<h4 class="signup-sub">Đăng ký của bạn</h4><ul class="ot-mine-list">${rows}</ul>${pay}</div>`;
}

function renderPublicOpenTourForm() {
  const t = openTourState.publicData;
  const form = document.querySelector("#open-tour-public-body [data-ot-register]");
  if (!t || !form) return;
  const ev = t.events.find((x) => x.id === Number(form.event.value));
  const doubles = ev?.kind === "doubles";
  form.querySelector("[data-ot-p2]")?.classList.toggle("hidden", !doubles);
  if (form.player2) form.player2.required = doubles;
  const p1 = form.querySelector("[data-ot-p1-label]");
  if (p1) p1.textContent = doubles ? "VĐV 1" : "Tên VĐV";
  const fee = form.querySelector("[data-ot-form-fee]");
  if (fee && ev) {
    const full = ev.max_entries && ev.count >= ev.max_entries;
    fee.textContent = full
      ? `${ev.name} đã đủ ${ev.max_entries} suất — đăng ký bây giờ sẽ vào danh sách chờ.`
      : ev.fee
        ? `Đăng ký xong, quét mã QR để chuyển ${vnd(ev.fee)} cho ban tổ chức.`
        : `${ev.name} miễn lệ phí.`;
  }
}

function otPublicEventHtml(t, ev, mine, highlightId) {
  if (ev.drawn && ev.bracket) {
    const shape = otBracketShape(t, ev);
    const sel = openTourState.publicKo;
    const inGroups = otAllMatches(ev).find((m) => m.no === sel)?.stage === "group";
    return `${otChampionHtml(ev)}${renderKnockoutPlaces(shape)}
      <p class="muted small ko-tip">${ev.bracket.teams} ${otUnit(ev)}${ev.bracket.groups ? ` · ${ev.bracket.groups.length} bảng` : ""} · ${ev.bracket.progress.done}/${
        ev.bracket.progress.total
      } trận đã đánh</p>
      ${otGroupsHtml(ev, sel, false)}
      ${renderKnockoutBracket(shape, inGroups ? 0 : sel || -1)}
      <div class="ot-draw-actions"><button type="button" class="btn btn-secondary btn-sm" data-ot-image>${iconImg("picture")} Ảnh nhánh đấu</button></div>`;
  }
  const going = ev.entries.filter((e) => !e.waiting);
  const waiting = ev.entries.filter((e) => e.waiting);
  const row = (e, i) => `<li class="${e.id === highlightId ? "is-new" : ""}">
      <span class="signup-num${e.waiting ? " is-wait" : ""}">${i + 1}</span>
      <span class="signup-person">${escapeHtml(e.name)}${e.club ? ` <small>· ${escapeHtml(e.club)}</small>` : ""}${mine.has(e.id) ? ` <small>(bạn)</small>` : ""}</span>
      ${
        ev.fee
          ? e.paid
            ? `<span class="signup-paid-pill">✓ đã xác nhận</span>`
            : e.waiting || !t.receiver || t.status === "finished"
              ? ""
              : `<button type="button" class="ot-due-pill ot-pay-btn" data-ot-pay="${e.id}">Đóng lệ phí</button>`
          : ""
      }
    </li>${openTourState.publicPayId === e.id && !e.paid && !e.waiting ? `<li class="ot-pay-row">${otPayBoxHtml(t, [e], "ot-entry-pay")}</li>` : ""}`;
  return `<p class="ot-event-sum">${escapeHtml(otSlotsText(ev))} · ${escapeHtml(otFeeText(ev))}</p>
    ${going.length ? `<ol class="signup-people">${going.map(row).join("")}</ol>` : `<p class="muted small">Chưa có đăng ký — bạn là người đầu tiên!</p>`}
    ${waiting.length ? `<h4 class="signup-sub">Danh sách chờ (${waiting.length})</h4><ol class="signup-people">${waiting.map(row).join("")}</ol>` : ""}`;
}

function otPublicPanelHtml(t, ev, mine, highlightId = 0) {
  if (openTourState.publicView === "schedule" && (t.schedule || []).length) {
    return otScheduleHtml(t, { mine, mineOnly: openTourState.publicMineOnly });
  }
  return ev ? otPublicEventHtml(t, ev, mine, highlightId) : "";
}

function otRenderPublicPanel() {
  const t = openTourState.publicData;
  const panel = document.querySelector("#open-tour-public-body .ot-panel");
  if (!t || !panel) return;
  panel.innerHTML = otPublicPanelHtml(t, currentOtEvent(t, openTourState.publicEventId), new Set(otMine(t.token)), 0);
}

function renderPublicOpenTour(highlightId = 0) {
  const t = openTourState.publicData;
  const body = document.getElementById("open-tour-public-body");
  if (!t || !body) return;
  const known = new Set(otAllEntries(t).map((e) => e.id));
  const mineIds = otMine(t.token);
  const stillMine = mineIds.filter((id) => known.has(id));
  if (stillMine.length !== mineIds.length) setOtMine(t.token, stillMine);
  const mine = new Set(stillMine);
  const ev = currentOtEvent(t, openTourState.publicEventId);
  if (ev) openTourState.publicEventId = ev.id;
  const showSchedule = openTourState.publicView === "schedule" && (t.schedule || []).length > 0;
  const openEvents = t.events.filter((x) => !x.drawn);
  const club = localStorage.getItem(OPEN_TOUR_CLUB_KEY) || "";
  const firstOpen = openEvents.find((x) => x.id === openTourState.publicEventId) || openEvents[0];
  const closedText =
    t.status === "finished" ? "Giải đã kết thúc." : t.full ? "Giải đã nhận đủ số đăng ký — liên hệ ban tổ chức nếu muốn tham gia." : "Giải đã đóng đăng ký.";
  const form =
    t.reg_open && openEvents.length
      ? `<form class="ot-register" data-ot-register>
          <h4 class="signup-sub">Đăng ký thi đấu</h4>
          <label class="ot-field"><span>Nội dung</span>
            <select name="event">${openEvents
              .map((x) => `<option value="${x.id}"${x.id === firstOpen?.id ? " selected" : ""}>${escapeHtml(x.name)} · ${escapeHtml(otFeeText(x))}</option>`)
              .join("")}</select>
          </label>
          <p class="muted small" data-ot-form-fee></p>
          <div class="ot-register-names">
            <label class="ot-field"><span data-ot-p1-label>VĐV 1</span><input type="text" name="player1" maxlength="40" autocomplete="name" required /></label>
            <label class="ot-field" data-ot-p2><span>VĐV 2</span><input type="text" name="player2" maxlength="40" /></label>
          </div>
          <div class="ot-register-names">
            <label class="ot-field"><span>CLB / nhóm (tùy chọn)</span><input type="text" name="club" maxlength="40" value="${escapeHtml(club)}" /></label>
            <label class="ot-field"><span>Zalo / SĐT (chỉ ban tổ chức thấy)</span><input type="text" name="contact" maxlength="40" inputmode="tel" autocomplete="tel" /></label>
          </div>
          <button type="submit" class="btn btn-primary">Đăng ký</button>
        </form>`
      : `<p class="warning-banner">${escapeHtml(closedText)}</p>`;
  body.innerHTML = `
    <div class="signup-hero">
      ${iconImg("medal", "ico-lg")}
      <div>
        <strong>${escapeHtml(t.title)}</strong>
        <span>${escapeHtml(openTourWhen(t))}</span>
        ${t.venue ? `<span>${escapeHtml(t.venue)}</span>` : ""}
        <small>Ban tổ chức: ${escapeHtml(t.group_name)}</small>
      </div>
    </div>
    <div class="signup-facts">
      ${t.events.map((x) => `<span class="signup-fee-pill">${escapeHtml(x.name)} · ${escapeHtml(otFeeText(x))}</span>`).join("")}
      ${t.reg_deadline ? `<span class="signup-seats-pill">Hạn đăng ký ${escapeHtml(signupWhen(t.reg_deadline))}</span>` : ""}
      <span class="signup-seats-pill">${t.points} điểm/trận${t.courts ? ` · ${t.courts} sân` : ""}</span>
    </div>
    ${t.note ? `<p class="signup-note ot-note">${escapeHtml(t.note)}</p>` : ""}
    ${otSponsorsHtml(t)}
    ${otMyEntriesHtml(t, mine)}
    ${form}
    <div class="ot-tabs" role="tablist">${t.events
      .map((x) => {
        const on = !showSchedule && x.id === ev?.id;
        return `<button type="button" role="tab" class="ot-tab${on ? " is-active" : ""}" aria-selected="${on}" data-ot-public-tab="${x.id}">
          ${escapeHtml(x.name)} <small>${x.drawn ? (x.bracket?.groups ? "vòng bảng" : "nhánh đấu") : `${x.count}${x.max_entries ? `/${x.max_entries}` : ""}`}</small></button>`;
      })
      .join("")}${
      (t.schedule || []).length
        ? `<button type="button" role="tab" class="ot-tab ot-tab-sched${showSchedule ? " is-active" : ""}" aria-selected="${showSchedule}" data-ot-public-view="schedule">${iconImg(
            "calendar"
          )} Lịch thi đấu</button>`
        : ""
    }</div>
    <div class="ot-panel">${otPublicPanelHtml(t, ev, mine, highlightId)}</div>
    <div class="signup-cta">
      <p>Tổ chức giải, chia tiền sân cầu cho nhóm bằng <strong>SmashPay</strong> — miễn phí.</p>
      <div class="signup-cta-actions">
        ${state.group ? "" : `<button type="button" class="btn btn-secondary btn-sm" data-ot-cta="group">Tạo nhóm của bạn</button>`}
        ${advisorEnabled() ? `<button type="button" class="btn btn-ghost btn-sm" data-ot-cta="advisor">${iconImg("racket")} Tư vấn chọn vợt</button>` : ""}
      </div>
    </div>`;
  renderPublicOpenTourForm();
}

async function onPublicOpenTourSubmit(e) {
  const form = e.target.closest("[data-ot-register]");
  const t = openTourState.publicData;
  if (!form || !t) return;
  e.preventDefault();
  if (openTourState.busy) return;
  const ev = t.events.find((x) => x.id === Number(form.event.value));
  const player1 = form.player1.value.trim();
  const player2 = ev?.kind === "doubles" ? form.player2.value.trim() : "";
  if (!ev || !player1 || (ev.kind === "doubles" && !player2)) {
    return showToast(ev?.kind === "doubles" ? "Nhập tên cả 2 VĐV nhé." : "Nhập tên VĐV nhé.");
  }
  const club = form.club.value.trim();
  if (club) localStorage.setItem(OPEN_TOUR_CLUB_KEY, club);
  openTourState.busy = true;
  try {
    const res = await api(`/api/public/open-tours/${t.token}/entries`, {
      method: "POST",
      body: JSON.stringify({ event_id: ev.id, player1, player2, club, contact: form.contact.value.trim(), device_key: signupDeviceKey() }),
    });
    openTourState.publicData = res;
    openTourState.publicEventId = ev.id;
    if (!res.duplicate) setOtMine(t.token, [...otMine(t.token), res.entry_id]);
    else if (!otMine(t.token).includes(res.entry_id)) setOtMine(t.token, [...otMine(t.token), res.entry_id]);
    renderPublicOpenTour(res.entry_id);
    const mineEntry = otAllEntries(res).find((x) => x.id === res.entry_id);
    showToast(
      res.duplicate
        ? "Đăng ký này đã có trong danh sách rồi."
        : mineEntry?.waiting
          ? "Đã đủ suất — bạn đang ở danh sách chờ, có suất ban tổ chức sẽ báo."
          : mineEntry?.fee
            ? "Đã đăng ký! Quét mã QR để đóng lệ phí nhé."
            : "Đã đăng ký! Hẹn gặp ở giải 🏸"
    );
    document.getElementById("ot-fee-pay")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  } catch (err) {
    showToast(err.message);
  } finally {
    openTourState.busy = false;
  }
}

async function onPublicOpenTourClick(e) {
  const t = openTourState.publicData;
  if (!t) return;
  const tab = e.target.closest("[data-ot-public-tab]");
  const viewBtn = e.target.closest("[data-ot-public-view]");
  if (tab || viewBtn) {
    if (tab) openTourState.publicEventId = Number(tab.dataset.otPublicTab);
    openTourState.publicView = viewBtn ? "schedule" : null;
    openTourState.publicKo = null;
    if (viewBtn) trackMonetizationEvent("open_tour_view", "schedule");
    const form = document.querySelector("#open-tour-public-body [data-ot-register]");
    const keep = form ? { p1: form.player1.value, p2: form.player2.value, club: form.club.value, contact: form.contact.value } : null;
    renderPublicOpenTour();
    const fresh = document.querySelector("#open-tour-public-body [data-ot-register]");
    if (keep && fresh) {
      fresh.player1.value = keep.p1;
      fresh.player2.value = keep.p2;
      fresh.club.value = keep.club;
      fresh.contact.value = keep.contact;
    }
    return;
  }
  const ko = e.target.closest("[data-ko-select]");
  if (ko) {
    openTourState.publicKo = Number(ko.dataset.koSelect);
    return otRenderPublicPanel();
  }
  if (e.target.closest("[data-ot-image]")) {
    const ev = currentOtEvent(t, openTourState.publicEventId);
    if (ev?.bracket) openOpenTourImage(t, ev);
    return;
  }
  if (e.target.closest("[data-ot-sponsor]")) {
    trackMonetizationEvent("open_tour_view", "sponsor");
    return;
  }
  const acc = e.target.closest("[data-ot-copy-acc]");
  if (acc) return otCopy(acc.dataset.otCopyAcc, "Đã copy số tài khoản.", "Copy số tài khoản:");
  const payBtn = e.target.closest("[data-ot-pay]");
  if (payBtn) {
    const id = Number(payBtn.dataset.otPay);
    openTourState.publicPayId = openTourState.publicPayId === id ? null : id;
    otRenderPublicPanel();
    if (openTourState.publicPayId) trackMonetizationEvent("open_tour_view", "pay_qr");
    document.getElementById("ot-entry-pay")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return;
  }
  const withdraw = e.target.closest("[data-ot-withdraw]");
  if (withdraw) {
    const entry = otAllEntries(t).find((x) => x.id === Number(withdraw.dataset.otWithdraw));
    if (!entry || !confirm(`Rút đăng ký “${entry.name}” khỏi ${entry.event.name}?`)) return;
    try {
      const res = await api(`/api/public/open-tours/${t.token}/entries/${entry.id}/cancel`, {
        method: "POST",
        body: JSON.stringify({ device_key: signupDeviceKey() }),
      });
      openTourState.publicData = res;
      setOtMine(t.token, otMine(t.token).filter((id) => id !== entry.id));
      renderPublicOpenTour();
      showToast("Đã rút tên. Cảm ơn bạn đã báo sớm cho ban tổ chức 🙏");
    } catch (err) {
      showToast(err.message);
    }
    return;
  }
  const cta = e.target.closest("[data-ot-cta]");
  if (cta) {
    trackMonetizationEvent("open_tour_view", `cta_${cta.dataset.otCta}`);
    closeModal("modal-open-tour-public");
    if (cta.dataset.otCta === "advisor") openAdvisor("open_tour");
    else openGroupGate();
  }
}

// ----- Referee page /?trongtai=<ref_token> -----
// A court referee (no group needed) calls the next match to their court, counts the points
// and saves the score; players see "Mời bạn vào Sân 2" on the public page.

const REF_NAME_KEY = "smashpay.refName";
const REF_COURT_KEY = "smashpay.refCourt";
const REF_COUNTER_KEY = "smashpay.refCounter";
const REF_REFRESH_MS = 15000;
const REF_NEXT_SHOWN = 5;
const refState = { token: "", data: null, court: 0, edit: "", counter: null, timer: null, busy: false, more: false };

function refKey(m) {
  return `${m.event_id}:${m.no}`;
}

function refFind(key) {
  return refState.data?.matches.find((m) => refKey(m) === key) || null;
}

function refName() {
  return String(localStorage.getItem(REF_NAME_KEY) || "").trim();
}

function refStored(key) {
  try {
    return JSON.parse(localStorage.getItem(key) || "{}") || {};
  } catch (_) {
    return {};
  }
}

function refStore(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (_) {}
}

function refSaveCounter() {
  refStore(REF_COUNTER_KEY, refState.counter ? { ...refState.counter, token: refState.token } : {});
}

async function openRefereePage(token) {
  refState.token = String(token || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!refState.token) return;
  refState.court = Number(refStored(REF_COURT_KEY)[refState.token]) || 0;
  const counter = refStored(REF_COUNTER_KEY);
  refState.counter = counter.token === refState.token && counter.key ? { key: counter.key, a: counter.a || 0, b: counter.b || 0, log: counter.log || [] } : null;
  refState.edit = "";
  refState.more = false;
  refState.data = null;
  openModal("modal-open-tour-ref");
  document.getElementById("open-tour-ref-body").innerHTML = `<p class="muted small">Đang mở trang trọng tài…</p>`;
  if (await refLoad()) trackMonetizationEvent("open_tour_ref", "open");
  clearInterval(refState.timer);
  refState.timer = setInterval(refTick, REF_REFRESH_MS);
}

async function refLoad(quiet = false) {
  const body = document.getElementById("open-tour-ref-body");
  try {
    refState.data = await api(`/api/ref/open-tours/${refState.token}`, { headers: { "X-Device-Key": signupDeviceKey() } });
  } catch (err) {
    if (!quiet || !refState.data) {
      refState.data = null;
      body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    }
    return false;
  }
  renderReferee();
  return true;
}

function refTick() {
  const modal = document.getElementById("modal-open-tour-ref");
  if (!modal || modal.classList.contains("hidden")) {
    clearInterval(refState.timer);
    refState.timer = null;
    return;
  }
  if (document.hidden || refState.busy || otTyping(modal)) return;
  refLoad(true);
}

function refCourts(d) {
  const used = d.matches.map((m) => m.called_court || 0);
  const n = d.courts || Math.max(6, ...used);
  return Array.from({ length: Math.min(n, 20) }, (_, i) => i + 1);
}

function refTitle(m) {
  return `${m.event_name} · ${m.round_name} · Trận ${m.no}`;
}

function refTeamsHtml(m) {
  const scored = m.score_a !== null && m.score_b !== null;
  const name = (k) => {
    const other = k === "a" ? "b" : "a";
    const win = scored && m[`score_${k}`] > m[`score_${other}`];
    return `<span class="ref-team${k === "b" ? " is-b" : ""}${win ? " is-win" : ""}">${escapeHtml(m[`${k}_name`] || m[`${k}_hint`] || "Chờ xác định")}</span>`;
  };
  return `<div class="ref-teams">${name("a")}<span class="ref-vs">${scored ? `<b>${m.score_a}–${m.score_b}</b>` : "gặp"}</span>${name("b")}</div>`;
}

function refScoreFormHtml(m) {
  const key = refKey(m);
  const scored = m.score_a !== null && m.score_b !== null;
  return `<div class="ref-score-form" data-ref-form="${key}">
      <input type="number" min="0" max="60" inputmode="numeric" data-ref-score="a" aria-label="Điểm ${escapeHtml(m.a_name)}" placeholder="0" value="${scored ? m.score_a : ""}" />
      <span>–</span>
      <input type="number" min="0" max="60" inputmode="numeric" data-ref-score="b" aria-label="Điểm ${escapeHtml(m.b_name)}" placeholder="0" value="${scored ? m.score_b : ""}" />
      <button type="button" class="btn btn-primary btn-sm" data-ref-save="${key}">Lưu tỷ số</button>
    </div>`;
}

function refCounterWinner(c, points) {
  const cap = gameCap(points);
  for (const k of ["a", "b"]) {
    const s = c[k];
    const o = c[k === "a" ? "b" : "a"];
    if (s >= cap || (s >= points && s - o >= 2)) return k;
  }
  return "";
}

function refCounterHtml(m, c) {
  const points = refState.data.points;
  const win = refCounterWinner(c, points);
  const lead = c.a === c.b ? "" : c.a > c.b ? "a" : "b";
  const last = c.log[c.log.length - 1];
  const mid = gameInterval(points);
  const note = win
    ? `<strong>${escapeHtml(m[`${win}_name`])} thắng ${c[win]}–${c[win === "a" ? "b" : "a"]}</strong>`
    : lead && last === lead && c[lead] === mid && c[lead === "a" ? "b" : "a"] < mid
      ? `Nghỉ giữa ván — ${escapeHtml(m[`${lead}_name`])} chạm ${mid} điểm.`
      : lead && isPointPotentialWin(c[lead], c[lead === "a" ? "b" : "a"], points)
        ? `Điểm quyết định cho ${escapeHtml(m[`${lead}_name`])}.`
        : `Chạm vào bên vừa ghi điểm. ${points} điểm (hơn 2) là thắng, chạm ${gameCap(points)} thắng luôn.`;
  const side = (k) => `<button type="button" class="ref-tap${win === k ? " is-win" : ""}${last === k && !win ? " is-last" : ""}" data-ref-tap="${k}"${win ? " disabled" : ""}>
      <span class="ref-tap-name">${escapeHtml(m[`${k}_name`])}</span>
      <b class="ref-tap-score">${c[k]}</b>
    </button>`;
  return `<div class="ref-counter">
      <div class="ref-taps">${side("a")}${side("b")}</div>
      <p class="ref-counter-note">${note}</p>
      <div class="ref-counter-actions">
        <button type="button" class="btn btn-ghost btn-sm" data-ref-undo${c.log.length ? "" : " disabled"}>↶ Hoàn tác</button>
        ${win ? `<button type="button" class="btn btn-primary btn-sm" data-ref-counter-save>Lưu tỷ số ${c.a}–${c.b}</button>` : ""}
      </div>
    </div>`;
}

function renderReferee() {
  const d = refState.data;
  const body = document.getElementById("open-tour-ref-body");
  if (!d || !body) return;
  const name = refName();
  const courts = refCourts(d);
  if (refState.court && !courts.includes(refState.court)) refState.court = 0;
  const court = refState.court;
  const finished = d.status === "finished";
  const live = d.matches.filter((m) => m.called_court).sort((x, y) => x.called_court - y.called_court);
  const onCourt = new Map(live.map((m) => [m.called_court, m]));
  const counted = refState.counter && refFind(refState.counter.key);
  if (refState.counter && (!counted || counted.scored || !counted.called_court)) {
    refState.counter = null;
    refSaveCounter();
  }
  const liveShown = court ? live.filter((m) => m.called_court === court) : live;
  const next = d.matches.filter((m) => m.ready && !m.scored && !m.called_court);
  const waiting = d.matches.filter((m) => !m.ready && !m.scored).length;
  const recent = d.matches
    .filter((m) => m.scored)
    .sort((x, y) => (y.scored_ts || 0) - (x.scored_ts || 0))
    .slice(0, 6);
  const drawn = d.events.some((ev) => ev.drawn);
  const pickCourt = (m) => {
    if (court && !onCourt.has(court)) return court;
    if (m.court && !onCourt.has(m.court)) return m.court;
    return courts.find((c) => !onCourt.has(c)) || court || m.court || 1;
  };
  const liveCard = (m) => {
    const key = refKey(m);
    const c = refState.counter?.key === key ? refState.counter : null;
    const free = courts.filter((x) => !onCourt.has(x));
    return `<li class="ref-card is-live" data-ref-live="${key}">
        <div class="ref-card-top"><span class="ref-court-badge">Sân ${m.called_court}</span><small>${escapeHtml(refTitle(m))}<br />gọi lúc ${escapeHtml(m.called_at || "")}${
          m.called_by ? ` · ${escapeHtml(m.called_by)}` : ""
        }</small></div>
        ${c ? refCounterHtml(m, c) : `${refTeamsHtml(m)}${finished ? "" : refScoreFormHtml(m)}`}
        ${
          finished
            ? ""
            : `<div class="ref-card-actions">
          ${
            c
              ? `<button type="button" class="btn btn-ghost btn-sm" data-ref-counter-close>Nhập tay</button>`
              : `<button type="button" class="btn btn-secondary btn-sm" data-ref-counter="${key}">${iconImg("scorecard")} Đếm điểm</button>`
          }
          <button type="button" class="btn btn-ghost btn-sm" data-ref-copy-call="${key}">Copy lời gọi</button>
          ${
            free.length
              ? `<label class="ref-move"><span>Đổi sân</span><select data-ref-move="${key}"><option value="">—</option>${free
                  .map((x) => `<option value="${x}">Sân ${x}</option>`)
                  .join("")}</select></label>`
              : ""
          }
          <button type="button" class="btn btn-ghost btn-sm" data-ref-uncall="${key}">Bỏ gọi</button>
        </div>`
        }
      </li>`;
  };
  const nextCard = (m, i) => {
    const key = refKey(m);
    const pick = pickCourt(m);
    const plan = m.court ? `${m.time ? `${m.time} · ` : ""}dự kiến sân ${m.court}` : i === 0 ? "Trận kế tiếp" : `Thứ tự ${i + 1}`;
    return `<li class="ref-card${i === 0 ? " is-first" : ""}">
        <div class="ref-card-top"><span class="ref-when">${escapeHtml(plan)}</span><small>${escapeHtml(refTitle(m))}</small></div>
        ${refTeamsHtml(m)}
        ${
          m.busy
            ? `<p class="ref-busy">${escapeHtml(m.busy.who)} đang đánh ở sân ${m.busy.court} — gọi trận khác trước.</p>`
            : finished
              ? ""
              : `<div class="ref-call-row">
            <select data-ref-court-pick="${key}" aria-label="Chọn sân cho trận ${m.no}">${courts
              .map((x) => `<option value="${x}"${x === pick ? " selected" : ""}>Sân ${x}${onCourt.has(x) ? " · đang có trận" : ""}</option>`)
              .join("")}</select>
            <button type="button" class="btn btn-primary btn-sm" data-ref-call="${key}">Gọi vào sân</button>
          </div>`
        }
      </li>`;
  };
  const recentCard = (m) => {
    const key = refKey(m);
    const editing = refState.edit === key && m.edit_seconds && !finished;
    const mins = Math.max(1, Math.ceil((m.edit_seconds || 0) / 60));
    return `<li class="ref-card is-done">
        <div class="ref-card-top"><span class="ref-when">${escapeHtml(refTitle(m))}</span><small>${m.scored_by ? `ghi bởi ${escapeHtml(m.scored_by)}` : ""}</small></div>
        ${refTeamsHtml(m)}
        ${editing ? refScoreFormHtml(m) : ""}
        ${
          m.edit_seconds && !finished
            ? `<div class="ref-card-actions"><button type="button" class="btn btn-ghost btn-sm" data-ref-edit="${key}">${editing ? "Thôi sửa" : `Sửa (còn ${mins}′)`}</button></div>`
            : ""
        }
      </li>`;
  };
  const shownNext = refState.more ? next : next.slice(0, REF_NEXT_SHOWN);
  body.innerHTML = `
    <div class="signup-hero">
      ${iconImg("whistle", "ico-lg")}
      <div>
        <strong>${escapeHtml(d.title)}</strong>
        <span>${escapeHtml(openTourWhen(d))}${d.venue ? ` · ${escapeHtml(d.venue)}` : ""}</span>
        <small>Trang trọng tài · ${escapeHtml(d.group_name)} · ${d.points} điểm/trận</small>
      </div>
    </div>
    <div class="ref-me${name ? "" : " is-missing"}">
      <label class="ot-field"><span>Tên bạn (ban tổ chức thấy ai gọi trận, ai ghi tỷ số)</span>
        <input type="text" maxlength="30" data-ref-name value="${escapeHtml(name)}" placeholder="VD: Hùng – sân 2" autocomplete="name" /></label>
    </div>
    <div class="ref-courts" role="group" aria-label="Sân bạn phụ trách">
      <button type="button" class="ref-chip${court ? "" : " is-active"}" data-ref-court="0" aria-pressed="${!court}">Tất cả sân</button>
      ${courts
        .map(
          (x) =>
            `<button type="button" class="ref-chip${court === x ? " is-active" : ""}${onCourt.has(x) ? " is-busy" : ""}" data-ref-court="${x}" aria-pressed="${court === x}">Sân ${x}</button>`
        )
        .join("")}
    </div>
    ${finished ? `<p class="warning-banner">Giải đã kết thúc — tỷ số đã khóa.</p>` : ""}
    ${
      !drawn
        ? `<p class="muted small">Ban tổ chức chưa bốc thăm — bốc thăm xong, các trận hiện ở đây.</p>`
        : `<h4 class="signup-sub">${court ? `Đang đánh ở sân ${court}` : `Đang đánh (${live.length})`}</h4>
    ${
      liveShown.length
        ? `<ul class="ref-list">${liveShown.map(liveCard).join("")}</ul>`
        : `<p class="muted small ref-empty">${court ? `Sân ${court} đang trống — gọi trận tiếp theo bên dưới.` : "Chưa gọi trận nào. Chọn sân rồi bấm “Gọi vào sân” ở trận bên dưới."}</p>`
    }
    <h4 class="signup-sub">Trận tiếp theo${next.length ? ` (${next.length})` : ""}</h4>
    ${
      next.length
        ? `<ul class="ref-list">${shownNext.map(nextCard).join("")}</ul>${
            next.length > shownNext.length ? `<button type="button" class="ot-link" data-ref-more>Xem thêm ${next.length - shownNext.length} trận</button>` : ""
          }`
        : `<p class="muted small">${waiting ? "Chưa có trận nào đủ 2 đội — chờ các sân đang đánh xong." : "Hết trận để gọi."}</p>`
    }
    ${waiting ? `<p class="muted small">Còn ${waiting} trận chờ kết quả trận trước — vòng sau tự hiện khi đã rõ đội.</p>` : ""}
    ${recent.length ? `<h4 class="signup-sub">Vừa xong</h4><ul class="ref-list">${recent.map(recentCard).join("")}</ul>` : ""}`
    }
    <p class="muted small ref-foot">Link này chỉ dành cho trọng tài / thư ký sân — đừng gửi vào nhóm VĐV. Tỷ số bạn nhập sửa được trong ${Math.round(
      d.edit_window / 60
    )} phút, sau đó nhờ ban tổ chức. VĐV mở trang giải thấy ngay mình được gọi vào sân nào. Trang tự cập nhật mỗi ${REF_REFRESH_MS / 1000} giây.</p>`;
}

function refNeedName() {
  const name = refName();
  if (name) return name;
  showToast("Nhập tên bạn trước — ban tổ chức cần biết ai gọi trận, ai ghi tỷ số.");
  const input = document.querySelector("#open-tour-ref-body [data-ref-name]");
  input?.closest(".ref-me")?.classList.add("is-missing");
  input?.focus();
  return "";
}

async function refWrite(path, method, payload, okText) {
  if (refState.busy) return false;
  refState.busy = true;
  try {
    refState.data = await api(path, { method, body: JSON.stringify({ ...payload, device_key: signupDeviceKey() }) });
    if (okText) showToast(okText);
    renderReferee();
    return true;
  } catch (err) {
    showToast(err.message);
    refState.busy = false;
    refLoad(true);
    return false;
  } finally {
    refState.busy = false;
  }
}

function refMatchPath(m) {
  return `/api/ref/open-tours/${refState.token}/events/${m.event_id}/matches/${m.no}`;
}

async function refCall(m, court, move = false) {
  const name = refNeedName();
  if (!name || !m || !court) return;
  const ok = await refWrite(
    `${refMatchPath(m)}/call`,
    "POST",
    { court, referee: name, move },
    move ? `Đã chuyển sang sân ${court}.` : `Đã gọi vào sân ${court} — VĐV thấy ngay trên trang giải.`
  );
  if (ok) document.querySelector(`#open-tour-ref-body [data-ref-live="${refKey(m)}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

async function refSaveScore(m, a, b) {
  const name = refNeedName();
  if (!name || !m) return;
  if (!Number.isInteger(a) || !Number.isInteger(b) || a < 0 || b < 0) return showToast("Nhập điểm của cả 2 bên.");
  if (a === b) return showToast("Một trận không thể hòa — nhập tỷ số có đội thắng.");
  const points = refState.data.points;
  if (Math.max(a, b) < points && !confirm(`Tỷ số ${a}–${b} chưa đủ ${points} điểm. Vẫn lưu (VD một bên bỏ cuộc)?`)) return;
  const court = m.called_court;
  const ok = await refWrite(refMatchPath(m), "PUT", { score_a: a, score_b: b, referee: name }, court ? `Đã lưu ${a}–${b}. Sân ${court} trống — gọi trận tiếp theo.` : `Đã lưu ${a}–${b}.`);
  if (!ok) return;
  if (refState.counter?.key === refKey(m)) {
    refState.counter = null;
    refSaveCounter();
  }
  refState.edit = "";
  renderReferee();
  // The court is free now: bring the empty court / next match into view.
  if (court) document.querySelector("#open-tour-ref-body .ref-empty, #open-tour-ref-body .ref-card.is-first")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function refCallText(m) {
  return `📣 Mời ${m.a_name} và ${m.b_name} vào Sân ${m.called_court} — ${m.event_name} · ${m.round_name} (${refState.data?.points || 21} điểm).`;
}

function onRefereeClick(e) {
  const d = refState.data;
  if (!d) return;
  const chip = e.target.closest("[data-ref-court]");
  if (chip) {
    refState.court = Number(chip.dataset.refCourt) || 0;
    const all = refStored(REF_COURT_KEY);
    all[refState.token] = refState.court;
    refStore(REF_COURT_KEY, all);
    return renderReferee();
  }
  if (e.target.closest("[data-ref-more]")) {
    refState.more = true;
    return renderReferee();
  }
  const call = e.target.closest("[data-ref-call]");
  if (call) {
    const pick = document.querySelector(`#open-tour-ref-body [data-ref-court-pick="${call.dataset.refCall}"]`);
    return refCall(refFind(call.dataset.refCall), Number(pick?.value) || 0);
  }
  const uncall = e.target.closest("[data-ref-uncall]");
  if (uncall) {
    const m = refFind(uncall.dataset.refUncall);
    if (!m || !confirm(`Bỏ gọi trận ${m.no} khỏi sân ${m.called_court}? Trận quay lại danh sách chờ gọi.`)) return;
    return refWrite(`${refMatchPath(m)}/uncall`, "POST", {}, "Đã bỏ gọi trận.");
  }
  const counter = e.target.closest("[data-ref-counter]");
  if (counter) {
    refState.counter = { key: counter.dataset.refCounter, a: 0, b: 0, log: [] };
    refSaveCounter();
    trackMonetizationEvent("open_tour_ref", "counter");
    return renderReferee();
  }
  if (e.target.closest("[data-ref-counter-close]")) {
    refState.counter = null;
    refSaveCounter();
    return renderReferee();
  }
  const tap = e.target.closest("[data-ref-tap]");
  if (tap && refState.counter) {
    const side = tap.dataset.refTap;
    refState.counter[side] += 1;
    refState.counter.log.push(side);
    refSaveCounter();
    try {
      navigator.vibrate?.(20);
    } catch (_) {}
    return renderReferee();
  }
  if (e.target.closest("[data-ref-undo]") && refState.counter) {
    const side = refState.counter.log.pop();
    if (side) refState.counter[side] = Math.max(0, refState.counter[side] - 1);
    refSaveCounter();
    return renderReferee();
  }
  if (e.target.closest("[data-ref-counter-save]") && refState.counter) {
    return refSaveScore(refFind(refState.counter.key), refState.counter.a, refState.counter.b);
  }
  const save = e.target.closest("[data-ref-save]");
  if (save) {
    const form = save.closest("[data-ref-form]");
    const read = (k) => {
      const v = form?.querySelector(`[data-ref-score="${k}"]`)?.value;
      return v === "" || v === undefined ? NaN : Number(v);
    };
    return refSaveScore(refFind(save.dataset.refSave), read("a"), read("b"));
  }
  const edit = e.target.closest("[data-ref-edit]");
  if (edit) {
    refState.edit = refState.edit === edit.dataset.refEdit ? "" : edit.dataset.refEdit;
    return renderReferee();
  }
  const copy = e.target.closest("[data-ref-copy-call]");
  if (copy) {
    const m = refFind(copy.dataset.refCopyCall);
    if (!m) return;
    trackMonetizationEvent("open_tour_ref", "copy_call");
    return otCopy(refCallText(m), "Đã copy lời gọi — dán vào nhóm Zalo hoặc đọc qua loa.", "Copy lời gọi:");
  }
}

function onRefereeChange(e) {
  const move = e.target.closest("[data-ref-move]");
  if (move && move.value) refCall(refFind(move.dataset.refMove), Number(move.value), true);
}

function onRefereeInput(e) {
  if (!e.target.matches("[data-ref-name]")) return;
  try {
    localStorage.setItem(REF_NAME_KEY, e.target.value.trim().slice(0, 30));
  } catch (_) {}
  e.target.closest(".ref-me")?.classList.toggle("is-missing", !e.target.value.trim());
}

function onRefereeKeydown(e) {
  if (e.key !== "Enter") return;
  if (e.target.matches("[data-ref-score]")) {
    e.preventDefault();
    e.target.closest("[data-ref-form]")?.querySelector("[data-ref-save]")?.click();
  } else if (e.target.matches("[data-ref-name]")) {
    e.preventDefault();
    e.target.blur();
  }
}

// ----- Public page: /?dk=<token> -----

async function openPublicSignup(token) {
  signupState.publicToken = String(token || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!signupState.publicToken) return;
  signupState.gaveUp = null;
  signupState.mineInfo = {};
  // ?xn=1 comes from the organiser's "Nhắc xác nhận" message: ask "Bạn vẫn đi chứ?" first.
  signupState.askConfirm = new URLSearchParams(window.location.search).get("xn") === "1";
  openModal("modal-signup-public");
  document.getElementById("signup-public-body").innerHTML = `<p class="muted small">Đang mở danh sách…</p>`;
  try {
    signupState.publicData = await api(`/api/public/signups/${signupState.publicToken}`);
    const src = (new URLSearchParams(window.location.search).get("src") || "").replace(/[^a-z0-9_-]/gi, "").slice(0, 16);
    trackMonetizationEvent("signup_view", src ? `src_${src.toLowerCase()}` : "link");
  } catch (err) {
    signupState.publicData = null;
    document.getElementById("signup-public-body").innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  renderPublicSignup();
  loadSignupMine();
}

// This phone's own places: confirmed?, deposit owed (the "2 lần thì phải cọc" rule is only
// ever told to the phone it applies to), pay code. The device key travels in the body.
async function loadSignupMine() {
  const s = signupState.publicData;
  if (!s || !signupMine(s.token).length) return;
  try {
    const res = await api(`/api/public/signups/${s.token}/mine`, {
      method: "POST",
      body: JSON.stringify({ device_key: signupDeviceKey() }),
    });
    setSignupMineInfo(res.mine);
    renderPublicSignup();
  } catch (_) {}
}

function setSignupMineInfo(list) {
  signupState.mineInfo = {};
  for (const item of list || []) signupState.mineInfo[item.id] = item;
}

function signupConfirmHtml(s, mine) {
  if (s.status !== "open") return "";
  const dl = signupGiveUpDeadline(s);
  if (dl?.started) return "";
  const places = s.going.filter((e) => mine.has(e.id));
  if (!places.length) return "";
  const soon = signupHoursToStart(s) <= 48;
  if (!signupState.askConfirm && !soon) return "";
  const open = places.filter((e) => !signupState.mineInfo[e.id]?.confirmed);
  if (!open.length) {
    return `<div class="signup-confirm-done" role="status">✅ <span>Bạn đã xác nhận đi${
      places.length > 1 ? ` (${places.length} người)` : ""
    } — hẹn gặp ở sân!</span></div>`;
  }
  return `<div class="signup-confirm-box">
      <strong>⏰ Bạn vẫn đi buổi này chứ?</strong>
      <span>${escapeHtml(open.map((e) => e.name).join(", "))}${
        dl && !dl.passed ? ` · hạn báo bận trước <b>${escapeHtml(dl.text)}</b>` : ""
      }</span>
      <span class="signup-confirm-actions">
        <button type="button" class="btn btn-primary" data-signup-confirm="${open.map((e) => e.id).join(",")}">Mình vẫn đi ✅</button>
        <button type="button" class="btn btn-ghost" data-signup-cancel="${open[0].id}">Mình xin hủy</button>
      </span>
    </div>`;
}

function signupHoursToStart(s) {
  const [day, time] = String(s?.starts_at || "").split(" ");
  const [y, m, d] = (day || "").split("-").map(Number);
  const [hh, mm] = (time || "").split(":").map(Number);
  if (!y || !m || !d || !Number.isFinite(hh)) return Infinity;
  return (Date.UTC(y, m - 1, d, hh - 7, mm || 0) - Date.now()) / 3600000;
}

async function confirmPublicSignup(ids) {
  const s = signupState.publicData;
  if (!s || signupState.busy) return;
  signupState.busy = true;
  try {
    let res = null;
    for (const id of ids) {
      res = await api(`/api/public/signups/${s.token}/entries/${id}/confirm`, {
        method: "POST",
        body: JSON.stringify({ device_key: signupDeviceKey() }),
      });
    }
    if (res) {
      signupState.publicData = res;
      setSignupMineInfo(res.mine);
    }
    renderPublicSignup();
    showToast("Đã báo nhóm: bạn vẫn đi. Hẹn gặp ở sân! 🏸");
  } catch (err) {
    showToast(err.message);
  } finally {
    signupState.busy = false;
  }
}

function renderPublicSignup(highlightId = 0) {
  const s = signupState.publicData;
  const body = document.getElementById("signup-public-body");
  if (!s || !body) return;
  const mine = new Set(signupMine(s.token));
  const known = new Set([...s.going, ...s.waitlist].map((e) => e.id));
  const stillMine = [...mine].filter((id) => known.has(id));
  if (stillMine.length !== mine.size) setSignupMine(s.token, stillMine);
  // With the "2 lần thì phải cọc" rule the server leaves deposits out of the list: own places only.
  const paidOf = (e) => (s.deposit_strikes ? Boolean(signupState.mineInfo[e.id]?.paid) : Boolean(e.paid));
  const row = (e, i, waiting) => `
    <li class="${e.id === highlightId ? "is-new" : ""}">
      <span class="signup-num ${waiting ? "is-wait" : ""}">${i + 1}</span>
      <span class="signup-person">${escapeHtml(e.name)}${mine.has(e.id) && !e.with ? ` <small>(bạn)</small>` : ""}${
        e.with ? ` <small class="signup-with">· đi cùng ${escapeHtml(e.with)}</small>` : ""
      }${e.promoted ? ` <span class="signup-promo-pill">vừa có chỗ</span>` : ""}</span>
      ${paidOf(e) ? `<span class="signup-paid-pill">✓ đã cọc</span>` : ""}
      ${
        mine.has(e.id) && s.status === "open" && !paidOf(e)
          ? `<button type="button" class="btn btn-ghost btn-xs signup-giveup-btn" data-signup-cancel="${e.id}">${waiting ? "Rời hàng chờ" : "Nhường chỗ"}</button>`
          : ""
      }
    </li>`;
  const full = s.slots && s.going.length >= s.slots;
  const myPromoted = s.going.filter((e) => mine.has(e.id) && e.promoted);
  const myWaiting = s.waitlist.filter((e) => mine.has(e.id));
  const promoted = myPromoted.length
    ? `<div class="signup-promoted">🎉 <span><strong>${escapeHtml(myPromoted.map((e) => e.name).join(", "))}</strong> đã có chỗ — vừa lên từ danh sách chờ. Hẹn gặp ở sân!</span></div>`
    : "";
  const calendar =
    mine.size && s.status === "open"
      ? `<div class="signup-calendar">
          ${iconImg("calendar", "signup-calendar-ico")}
          <span>${myWaiting.length && !s.going.some((e) => mine.has(e.id)) ? "Đang chờ chỗ — thêm vào lịch để không lỡ nếu có chỗ." : "Thêm vào lịch điện thoại để được nhắc trước 2 tiếng."}</span>
          <span class="signup-calendar-actions">
            <a class="btn btn-secondary btn-xs" href="${escapeHtml(signupGoogleCalendarUrl(s))}" target="_blank" rel="noopener noreferrer" data-signup-calendar="google">Lịch Google</a>
            <a class="btn btn-secondary btn-xs" href="/api/public/signups/${encodeURIComponent(s.token)}/calendar.ics" data-signup-calendar="ics">iPhone / khác</a>
          </span>
        </div>`
      : "";
  const myUnpaid = s.deposit
    ? s.going.filter(
        (e) =>
          mine.has(e.id) &&
          !paidOf(e) &&
          !signupIsDepositReceiver(s, e) &&
          (!s.deposit_strikes || signupState.mineInfo[e.id]?.needs_deposit)
      )
    : [];
  let deposit = "";
  if (s.deposit && myUnpaid.length && s.status === "open") {
    const names = myUnpaid.map((e) => e.name);
    const amount = s.deposit * myUnpaid.length;
    const to = s.deposit_to || {};
    const code = myUnpaid[0].pay_code || signupState.mineInfo[myUnpaid[0].id]?.pay_code || "";
    deposit = `<div class="signup-deposit-pay">
        <div class="signup-deposit-pay-text">
          <strong>Chuyển cọc ${vnd(amount)} để giữ chỗ${myUnpaid.length > 1 ? ` (${myUnpaid.length} người)` : ""}</strong>
          <span>${escapeHtml(to.name || "")} · ${escapeHtml(to.bank_id || "")} <b>${escapeHtml(to.account_no || "")}</b>
            <button type="button" class="bank-offer-code" data-signup-copy-acc="${escapeHtml(to.account_no || "")}" title="Bấm để sao chép">${COPY_ICON_SVG}</button></span>
          <span>Nội dung: <b>${escapeHtml(signupDepositNote(s, names, code))}</b></span>
          <small>${
            code ? "Giữ nguyên nội dung — tiền về là app tự đánh dấu “đã cọc”." : "Trưởng nhóm thấy tiền về sẽ đánh dấu “đã cọc”."
          } Đến buổi, cọc được trừ vào tiền sân — bùng kèo thì mất cọc.</small>
        </div>
        <img class="signup-deposit-qr" src="${escapeHtml(signupDepositQr(s, names, amount, "svg", code))}" alt="Mã VietQR chuyển cọc ${escapeHtml(vnd(amount))}" loading="lazy" />
      </div>`;
  } else if (s.deposit && s.deposit_strikes && s.going.some((e) => mine.has(e.id)) && s.status === "open") {
    deposit = `<p class="muted small signup-deposit-wait">✅ Bạn không cần cọc buổi này — cảm ơn bạn luôn đúng hẹn!</p>`;
  } else if (s.deposit && s.waitlist.some((e) => mine.has(e.id))) {
    deposit = `<p class="muted small signup-deposit-wait">Đang ở danh sách chờ — có chỗ rồi mới cần chuyển cọc.</p>`;
  }
  body.innerHTML = `
    <div class="signup-hero">
      ${iconImg("calendar", "ico-lg")}
      <div>
        <strong>${escapeHtml(s.title)}</strong>
        <span>${escapeHtml(signupWhen(s.starts_at))}</span>
        ${s.venue ? `<span>${escapeHtml(s.venue)}</span>` : ""}
        <small>${escapeHtml(s.group_name)}</small>
      </div>
    </div>
    <div class="signup-facts">
      <span class="signup-seats-pill">${escapeHtml(signupSeatsText(s))}</span>
      ${s.guest_fee || s.fee_female ? `<span class="signup-fee-pill">Khách vãng lai: ${escapeHtml(signupPriceText(s, false))}</span>` : ""}
      ${recruitLevelText(s) ? `<span class="signup-fee-pill">Trình ${escapeHtml(recruitLevelText(s))}</span>` : ""}
      ${Number(s.courts) > 0 ? `<span class="signup-vibe-pill">${s.courts} sân</span>` : ""}
      ${s.includes ? `<span class="signup-vibe-pill">Gồm ${escapeHtml(s.includes)}</span>` : ""}
      ${s.shuttle ? `<span class="signup-vibe-pill">Cầu ${escapeHtml(s.shuttle)}</span>` : ""}
      ${
        s.deposit
          ? `<span class="signup-fee-pill">${
              s.deposit_strikes ? `Cọc ${vnd(s.deposit)} với ai đã hủy muộn / vắng từ ${s.deposit_strikes} lần` : `Cọc giữ chỗ: ${vnd(s.deposit)}`
            }</span>`
          : ""
      }
      ${signupVibeParts(s).map((p) => `<span class="signup-vibe-pill">${escapeHtml(p)}</span>`).join("")}
    </div>
    ${signupGaveUpHtml(s)}
    ${signupConfirmHtml(s, mine)}
    ${signupWelcomeHtml(s, mine)}
    ${promoted}
    ${deposit}
    ${s.note ? `<p class="signup-note">${escapeHtml(s.note)}</p>` : ""}
    ${calendar}
    ${s.repeat_weekly ? `<p class="muted small signup-weekly-note">Lịch hằng tuần — link này luôn mở buổi gần nhất, lưu lại để tuần sau đăng ký tiếp.</p>` : ""}
    ${
      s.status === "open"
        ? `<form class="signup-add signup-add-public" data-signup-public-add>
            <input type="text" maxlength="40" placeholder="Tên của bạn" aria-label="Tên của bạn" autocomplete="nickname" />
            <button type="submit" class="btn btn-primary">${full ? "Vào danh sách chờ" : "Mình đi!"}</button>
            ${signupProfileHtml(s)}
            ${signupFriendsHtml()}
          </form>`
        : `<p class="warning-banner">Lịch này đã đóng đăng ký.</p>`
    }
    ${signupPromiseHtml(s, mine)}
    <h4 class="signup-sub">Đã đăng ký (${s.going.length}${s.slots ? `/${s.slots}` : ""})</h4>
    ${s.going.length ? `<ol class="signup-people">${s.going.map((e, i) => row(e, i, false)).join("")}</ol>` : `<p class="muted small">Chưa có ai — bạn là người đầu tiên!</p>`}
    ${s.waitlist.length ? `<h4 class="signup-sub">Danh sách chờ (${s.waitlist.length})</h4><ol class="signup-people">${s.waitlist.map((e, i) => row(e, i, true)).join("")}</ol>` : ""}
    <div class="signup-cta">
      <p>Chia tiền sân, cầu sau buổi trong 1 phút bằng <strong>SmashPay</strong> — miễn phí.</p>
      <div class="signup-cta-actions">
        ${state.group ? "" : `<button type="button" class="btn btn-secondary btn-sm" data-signup-cta="group">Tạo nhóm của bạn</button>`}
        ${advisorEnabled() ? `<button type="button" class="btn btn-ghost btn-sm" data-signup-cta="advisor">${iconImg("racket")} Tư vấn chọn vợt</button>` : ""}
      </div>
    </div>`;
}

async function submitPublicSignup(input) {
  const s = signupState.publicData;
  const name = (input?.value || "").trim();
  if (!s || !name || signupState.busy) return;
  const form = input.closest("form");
  const gender = form?.querySelector("[data-pg].active")?.dataset.pg || "";
  const level = form?.querySelector("[data-pl].active")?.dataset.pl || "";
  if (signupWantsProfile(s) && Number(s.fee_female) > 0 && !gender) {
    showToast("Chọn Nam hoặc Nữ giúp nhóm tính đúng giá nhé.");
    return;
  }
  if (gender || level) localStorage.setItem(SIGNUP_PROFILE_KEY, JSON.stringify({ gender, level }));
  signupState.busy = true;
  try {
    const companions = [...(form?.querySelectorAll("[data-friend-name]") || [])].map((el) => el.value.trim());
    const res = await api(`/api/public/signups/${s.token}/entries`, {
      method: "POST",
      body: JSON.stringify({ name, device_key: signupDeviceKey(), gender, level, companions }),
    });
    signupState.publicData = res;
    signupState.gaveUp = null;
    if (!res.duplicate) setSignupMine(s.token, [...signupMine(s.token), res.entry_id, ...(res.companion_ids || [])]);
    setSignupMineInfo(res.mine);
    renderPublicSignup(res.entry_id);
    const friends = (res.companion_ids || []).length;
    const friendsWaiting = friends - (res.companions_going || 0);
    showToast(
      res.duplicate
        ? `Tên "${name}" đã có trong danh sách rồi.`
        : res.place
        ? `Đã giữ chỗ số ${res.place} cho ${name}${friends ? ` + ${friends} bạn đi cùng` : ""}.${
            friendsWaiting ? ` ${friendsWaiting} bạn đang ở danh sách chờ.` : " Hẹn gặp ở sân! 🏸"
          }`
        : `Đã hết chỗ — ${name}${friends ? ` và ${friends} bạn` : ""} vào danh sách chờ (${name} thứ ${res.waitlist_place}).`
    );
  } catch (err) {
    showToast(err.message);
  } finally {
    signupState.busy = false;
  }
}

async function cancelPublicSignup(entryId) {
  const s = signupState.publicData;
  if (!s) return;
  const waiting = s.waitlist.some((e) => e.id === entryId);
  const next = s.waitlist[0];
  const me = [...s.going, ...s.waitlist].find((e) => e.id === entryId);
  const mineIds = new Set(signupMine(s.token));
  const friends = me && !me.with ? [...s.going, ...s.waitlist].filter((e) => e.with === me.name && mineIds.has(e.id)).length : 0;
  const question =
    (waiting
      ? "Rời danh sách chờ?"
      : next
      ? `Nhường chỗ cho ${next.name} (đang chờ số 1)?`
      : "Nhường chỗ của bạn? Chỗ sẽ mở lại cho người khác.") + (friends ? `\n${friends} bạn đi cùng cũng sẽ rời danh sách.` : "");
  if (!confirm(question)) return;
  try {
    const res = await api(`/api/public/signups/${s.token}/entries/${entryId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ device_key: signupDeviceKey() }),
    });
    signupState.publicData = res;
    setSignupMineInfo(res.mine);
    signupState.gaveUp = res.gave_up ? { ...res.gave_up, token: res.token } : null;
    setSignupMine(s.token, signupMine(s.token).filter((id) => id !== entryId));
    renderPublicSignup();
    if (waiting) showToast("Đã rời danh sách chờ.");
    else document.querySelector("#signup-public-body .signup-gaveup")?.scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (err) {
    showToast(err.message);
  }
}

// ---------- Still owed across sessions (Công nợ chưa trả) ----------

const debtsState = { data: null, groupId: null, open: new Set(), loading: false, showAll: false };
const DEBTS_PREVIEW = 4;

async function loadDebts() {
  const card = document.getElementById("debts-card");
  if (!state.group) {
    debtsState.data = null;
    card?.classList.add("hidden");
    return;
  }
  const groupId = state.group.id;
  debtsState.loading = true;
  try {
    const data = await api("/api/debts");
    if (!state.group || state.group.id !== groupId) return;
    debtsState.data = data;
    debtsState.groupId = groupId;
  } catch (_) {
    // Keep the last list; the history list below still works.
  } finally {
    debtsState.loading = false;
    renderDebts();
    renderSessionHome();
  }
}

function shortDateVi(iso) {
  const [, m, d] = String(iso || "").split("-");
  return m && d ? `${d}/${m}` : String(iso || "");
}

function debtPairs() {
  return debtsState.groupId === state.group?.id ? debtsState.data?.pairs || [] : [];
}

function renderDebts() {
  const card = document.getElementById("debts-card");
  const list = document.getElementById("debts-list");
  if (!card || !list) return;
  const data = debtsState.groupId === state.group?.id ? debtsState.data : null;
  const pairs = debtPairs();
  if (!data || !pairs.length) {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  document.getElementById("debts-total").textContent = vnd(data.total_unpaid);
  document.getElementById("debts-sub").textContent = `${data.people_owing} người còn phải chuyển · ${data.sessions} buổi chưa xong. Gửi lời nhắc kèm mã QR, hoặc đánh dấu đã trả cho nhiều buổi một lần.`;
  const shown = debtsState.showAll ? pairs : pairs.slice(0, DEBTS_PREVIEW);
  const more = pairs.length - shown.length;
  list.innerHTML = shown
    .map((p, i) => {
      const open = debtsState.open.has(`${p.from_member_id}-${p.to_member_id}`);
      const dates = p.items.map((it) => shortDateVi(it.played_at)).join(" · ");
      const offset =
        p.reverse_total > 0
          ? `<p class="debt-offset">${escapeHtml(p.to_name)} cũng còn nợ ${escapeHtml(p.from_name)} ${vnd(p.reverse_total)}${
              p.total > p.reverse_total ? ` — bù trừ thì ${escapeHtml(p.from_name)} chỉ cần chuyển ${vnd(p.total - p.reverse_total)}` : ""
            }.</p>`
          : "";
      return `
        <article class="debt-row">
          <button type="button" class="debt-main" data-debt-toggle="${i}" aria-expanded="${open}">
            <span class="debt-people">
              <span class="avatar-sm" style="${getAvatarStyle(p.from_name, p.from_member_id)}">${getInitials(p.from_name)}</span>
              <strong>${escapeHtml(p.from_name)}</strong>
              <span class="debt-arrow" aria-hidden="true">→</span>
              <strong>${escapeHtml(p.to_name)}</strong>
            </span>
            <span class="debt-amount">${vnd(p.total)}</span>
          </button>
          <p class="debt-dates">${p.items.length} buổi: ${escapeHtml(dates)}</p>
          ${
            open
              ? `<ul class="debt-items">${p.items
                  .map(
                    (it) =>
                      `<li><button type="button" class="btn-link-tip" onclick="openSession(${it.session_id})">${escapeHtml(it.session_title)}</button><span>${vnd(
                        it.amount
                      )}</span></li>`
                  )
                  .join("")}</ul>`
              : ""
          }
          ${offset}
          <div class="debt-actions">
            <button type="button" class="btn btn-secondary btn-xs" data-debt-remind="${i}">Nhắc qua Zalo</button>
            <button type="button" class="btn btn-secondary btn-xs" data-debt-qr="${i}">Mã QR ${vnd(p.total)}</button>
            <button type="button" class="btn btn-primary btn-xs" data-debt-paid="${i}">Đã trả hết</button>
          </div>
        </article>`;
    })
    .join("") +
    (more > 0
      ? `<button type="button" class="btn btn-ghost btn-sm debts-more" data-debts-more>Xem thêm ${more} người còn nợ</button>`
      : pairs.length > DEBTS_PREVIEW
      ? `<button type="button" class="btn btn-ghost btn-sm debts-more" data-debts-more>Thu gọn</button>`
      : "");
}

function debtQrUrl(p, format = "svg") {
  if (!p.to_bank_id || !p.to_account_no) return "";
  const url = buildVietQrUrl({
    bankId: p.to_bank_id,
    accountNo: p.to_account_no,
    accountName: p.to_account_name || removeVietnameseTones(p.to_name).toUpperCase(),
    amount: p.total,
    addInfo: debtTransferNote(p),
  });
  return format === "png" ? url.replace("-compact2.svg?", "-compact2.png?") : url;
}

function debtTransferNote(p) {
  return withPayCode(p.pay_code, removeVietnameseTones(`Cau long ${p.items.length} buoi ${p.from_name} chuyen ${p.to_name}`));
}

function remindDebt(p) {
  const lines = [
    `Chào ${p.from_name} 👋 Nhắc nhẹ tiền cầu lông còn chuyển cho ${p.to_name}:`,
    ...p.items.map((it) => `• ${it.session_title} (${shortDateVi(it.played_at)}): ${vnd(it.amount)}`),
    `Tổng: ${vnd(p.total)}`,
  ];
  if (p.to_bank_id && p.to_account_no) {
    lines.push(`STK: ${p.to_bank_id} ${p.to_account_no}${p.to_account_name ? ` (${p.to_account_name})` : ""}`);
    lines.push(`Quét mã QR đúng số tiền: ${debtQrUrl(p, "png")}`);
  }
  lines.push("Cảm ơn bạn nhé! 🏸");
  const text = lines.join("\n");
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast(`Đã copy lời nhắc cho ${p.from_name}. Dán vào Zalo nhé.`))
    .catch(() => window.prompt("Copy lời nhắc:", text));
}

function showDebtQr(p) {
  state.qrTarget = {
    from_name: p.from_name,
    to_name: p.to_name,
    to_bank_id: p.to_bank_id,
    to_account_no: p.to_account_no,
    to_account_name: p.to_account_name,
    amount: p.total,
    is_paid: 0,
    pay_code: p.pay_code || "",
    debtIds: p.items.map((it) => it.settlement_id),
  };
  renderQrModal(state.qrTarget, debtTransferNote(p), `${p.from_name} chuyển cho ${p.to_name} · ${p.items.length} buổi`);
}

async function markDebtPaid(ids, label) {
  try {
    const res = await api("/api/settlements/mark-paid", { method: "POST", body: JSON.stringify({ settlement_ids: ids }) });
    showToast(res.updated ? `Đã đánh dấu ${label} đã trả (${res.updated} khoản).` : "Các khoản này đã được cập nhật trước đó.");
  } catch (err) {
    showToast(err.message);
  }
  await loadSessions();
  if (state.current) {
    try {
      state.current = await api(`/api/sessions/${state.current.session.id}`);
      renderCurrentSession();
    } catch (_) {}
  }
}

function bindDebtEvents() {
  document.getElementById("debts-list")?.addEventListener("click", (e) => {
    const pairs = debtPairs();
    const pick = (attr) => {
      const el = e.target.closest(`[${attr}]`);
      return el ? pairs[Number(el.getAttribute(attr))] : null;
    };
    if (e.target.closest("[data-debts-more]")) {
      debtsState.showAll = !debtsState.showAll;
      renderDebts();
      return;
    }
    let p = pick("data-debt-toggle");
    if (p) {
      const key = `${p.from_member_id}-${p.to_member_id}`;
      if (debtsState.open.has(key)) debtsState.open.delete(key);
      else debtsState.open.add(key);
      renderDebts();
      return;
    }
    if ((p = pick("data-debt-remind"))) return remindDebt(p);
    if ((p = pick("data-debt-qr"))) return showDebtQr(p);
    if ((p = pick("data-debt-paid"))) {
      if (!confirm(`Xác nhận ${p.from_name} đã chuyển ${vnd(p.total)} cho ${p.to_name} (${p.items.length} buổi)?`)) return;
      markDebtPaid(
        p.items.map((it) => it.settlement_id),
        `${p.from_name} → ${p.to_name}`
      );
    }
  });
}

// ---------- Rendering: Current Session ----------

// ----- Đợt 8.3 Tiền cầu theo số trận (tùy chọn từng buổi) -----
function renderShuttleSplit() {
  const box = document.getElementById("session-shuttle-split");
  if (!box) return;
  const cur = state.current;
  const shuttleTotal = Number(cur?.summary?.category_totals?.shuttle) || 0;
  if (!cur || !shuttleTotal) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  box.classList.remove("hidden");
  const on = Boolean(Number(cur.session.shuttle_by_matches));
  const counts = cur.shuttle_matches || {};
  const people = (cur.participants || []).map((p) => ({ name: p.name, n: Number(counts[p.id] ?? counts[String(p.id)]) || 0 }));
  const any = people.some((p) => p.n > 0);
  const detail = on
    ? any
      ? `<p class="small">${people
          .sort((a, b) => b.n - a.n)
          .map((p) => `${escapeHtml(p.name)} ${p.n} trận`)
          .join(" · ")}</p><p class="muted small">Không đánh trận nào thì không trả tiền cầu. Trận lấy từ Bảng điểm / Nhập trận cùng ngày.</p>`
      : `<p class="muted small">Chưa có trận nào được lưu trong ngày của buổi này nên tiền cầu vẫn chia đều. Lưu trận ở tab Trên sân là tự tính lại.</p>`
    : `<p class="muted small">Đang chia đều. Bật để ai đánh nhiều trận trả nhiều tiền cầu hơn (tiền sân vẫn chia đều).</p>`;
  box.innerHTML = `
    <label class="shuttle-split-toggle">
      <input type="checkbox" ${on ? "checked" : ""} data-shuttle-split />
      <span><strong>Tiền cầu chia theo số trận</strong></span>
    </label>
    ${detail}`;
}

async function setShuttleSplit(on) {
  if (!state.current) return;
  try {
    state.current = await api(`/api/sessions/${state.current.session.id}/shuttle-split`, {
      method: "PUT",
      body: JSON.stringify({ by_matches: on }),
    });
    renderCurrentSession();
    showToast(on ? "Tiền cầu giờ chia theo số trận ✓" : "Tiền cầu chia đều như cũ");
  } catch (err) {
    showToast(err.message);
    renderShuttleSplit();
  }
}

document.addEventListener("change", (e) => {
  const box = e.target.closest?.("[data-shuttle-split]");
  if (box) setShuttleSplit(box.checked);
});

// ----- Đợt 8.6 Điểm danh bằng QR tại sân -----
const checkinState = { data: null, timer: null, sessionId: null };
const checkinPublic = { token: "", data: null };

function checkinWindowText(w) {
  if (!w) return "";
  return w.timed ? `Mã dùng được từ ${w.from} tới ${w.to}` : `Mã dùng được cả ngày (tới ${w.to})`;
}

// ----- Đợt 8.8 Trình khách theo số đông -----

const guestLevelState = { sessionId: 0, data: null, busy: false, pickMe: false };
const LEVEL_VOTE_LABELS = { right: "Đúng trình", higher: "Cao hơn", lower: "Thấp hơn" };
const LEVEL_FROM_LABELS = { crowd: "theo số đông", host: "host ghi", sheet: "tự khai", self: "tự khai" };

async function loadGuestLevels(force = false) {
  const s = state.current && state.current.session;
  const box = document.getElementById("session-levels-box");
  if (!box) return;
  const hasGuests = !!(state.current && (state.current.participants || []).some((p) => p.is_guest));
  if (!s || !hasGuests) {
    guestLevelState.sessionId = 0;
    guestLevelState.data = null;
    renderGuestLevels();
    return;
  }
  if (!force && guestLevelState.sessionId === s.id && guestLevelState.data) {
    renderGuestLevels();
    return;
  }
  guestLevelState.sessionId = s.id;
  try {
    guestLevelState.data = await api(`/api/sessions/${s.id}/guest-levels`);
  } catch (_) {
    guestLevelState.data = null;
  }
  if (state.current && state.current.session && state.current.session.id === s.id) renderGuestLevels();
}

function renderGuestLevels() {
  const box = document.getElementById("session-levels-box");
  if (!box) return;
  const d = guestLevelState.data;
  const s = state.current && state.current.session;
  if (!d || !s || guestLevelState.sessionId !== s.id || !d.open || !d.guests.length) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  const people = state.current.participants || [];
  const me = getMe();
  const meHere = people.some((p) => Number(p.id) === me);
  const head = `<div class="session-levels-head">${iconImg("pairs", "session-levels-ico")}
    <div><strong>Trình của khách hôm nay</strong><small>Ẩn danh — không ai thấy bạn chọn gì. Trình hiện theo số đông, không theo tự khai.</small></div></div>`;
  if (!meHere || guestLevelState.pickMe) {
    const chips = people
      .map((p) => `<button type="button" class="chip${Number(p.id) === me ? " selected" : ""}" data-level-me="${p.id}">${escapeHtml(p.name)}</button>`)
      .join("");
    box.innerHTML = `${head}<p class="small">Bạn là ai trong buổi này? Chọn tên để đánh giá (mỗi người 1 lần / khách).</p><div class="chip-container">${chips}</div>`;
    box.classList.remove("hidden");
    return;
  }
  const rows = d.guests
    .filter((g) => Number(g.member_id) !== me)
    .map((g) => {
      const source = g.level
        ? `<span class="guest-level" title="${escapeHtml(LEVEL_NAMES[g.level] || "")}">${escapeHtml(g.level)}</span> <small class="muted">${escapeHtml(
            LEVEL_FROM_LABELS[g.level_from] || ""
          )}${g.level_from === "crowd" ? ` · ${g.crowd_votes} lượt` : ""}</small>`
        : `<small class="muted">chưa rõ trình</small>`;
      const choices = g.level
        ? Object.keys(LEVEL_VOTE_LABELS)
            .map(
              (v) =>
                `<button type="button" class="chip${g.mine === v ? " selected" : ""}" data-level-vote="${g.member_id}" data-vote="${v}" ${
                  guestLevelState.busy ? "disabled" : ""
                }>${LEVEL_VOTE_LABELS[v]}</button>`
            )
            .join("")
        : LEVEL_SCALE.map(
            (l) =>
              `<button type="button" class="chip${g.mine === l ? " selected" : ""}" data-level-vote="${g.member_id}" data-vote="${l}" title="${escapeHtml(
                LEVEL_NAMES[l]
              )}" ${guestLevelState.busy ? "disabled" : ""}>${l}</button>`
          ).join("");
      const count = g.votes_here ? `${g.votes_here} người đã đánh giá buổi này` : "Chưa ai đánh giá buổi này";
      return `<div class="level-vote-row">
        <div class="level-vote-name"><strong>${escapeHtml(g.name)}</strong> ${source}</div>
        <div class="chip-container">${choices}</div>
        <small class="muted">${count}${g.mine ? " · bạn đã chọn, bấm lại để đổi" : ""}</small>
      </div>`;
    })
    .join("");
  const who = people.find((p) => Number(p.id) === me);
  box.innerHTML = `${head}${rows || `<p class="small muted">Buổi này chỉ có bạn là khách 🙂</p>`}
    <p class="small muted">Bạn đang chọn với tên <strong>${escapeHtml(who ? who.name : "")}</strong> · <button type="button" class="link-btn" data-level-me-change>Không phải bạn?</button> · Cần ${
      d.min_votes
    } lượt trở lên mới đổi trình hiển thị.</p>`;
  box.classList.remove("hidden");
}

async function voteGuestLevel(guestId, vote) {
  const s = state.current && state.current.session;
  if (!s || guestLevelState.busy) return;
  guestLevelState.busy = true;
  renderGuestLevels();
  try {
    guestLevelState.data = await api(`/api/sessions/${s.id}/guest-levels/${guestId}`, {
      method: "POST",
      body: JSON.stringify({ voter_member_id: getMe(), vote }),
    });
    showToast("Đã ghi — cảm ơn bạn 🙏");
  } catch (err) {
    showToast(err.message);
  }
  guestLevelState.busy = false;
  renderGuestLevels();
}

function handleGuestLevelClick(e) {
  const t = e.target instanceof Element ? e.target : null;
  if (!t || !t.closest("#session-levels-box")) return;
  const pick = t.closest("[data-level-me]");
  if (pick) {
    guestLevelState.pickMe = false;
    setMe(Number(pick.getAttribute("data-level-me")));
    renderGuestLevels();
    return;
  }
  if (t.closest("[data-level-me-change]")) {
    guestLevelState.pickMe = true;
    renderGuestLevels();
    return;
  }
  const vote = t.closest("[data-level-vote]");
  if (vote) voteGuestLevel(Number(vote.getAttribute("data-level-vote")), vote.getAttribute("data-vote"));
}

document.addEventListener("click", handleGuestLevelClick);

// ----- Đợt 8.7 Nhật ký sửa tiền và khóa buổi cũ -----

const moneyLogState = { scope: "session", entries: [], loading: false, unlocking: false };

function shortStamp(text) {
  const m = String(text || "").match(/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/);
  if (!m) return "";
  return m[4] ? `${m[4]}:${m[5]} ${m[3]}/${m[2]}` : `${m[3]}/${m[2]}/${m[1]}`;
}

function renderSessionLock() {
  const box = document.getElementById("session-lock-box");
  const s = state.current && state.current.session;
  if (!box) return;
  const until = s && s.unlocked_until && !s.locked ? String(s.unlocked_until) : "";
  const open = until && until > new Date(Date.now() + 7 * 3600 * 1000).toISOString().replace("T", " ").slice(0, 19);
  if (!s || (!s.locked && !open)) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  const host = state.group?.role === "owner";
  if (!s.locked) {
    box.innerHTML = `<p>🔓 Buổi cũ đang mở để sửa tới <strong>${escapeHtml(shortStamp(until))}</strong>${
      s.unlock_reason ? ` · lý do: ${escapeHtml(s.unlock_reason)}` : ""
    }. Mọi lần sửa đều ghi vào nhật ký.</p>
      <button type="button" class="link-btn" data-money-log="session">Xem nhật ký</button>`;
  } else {
    box.innerHTML = `<p><img class="ico" src="/static/img/icons/moneylog.svg" alt="" aria-hidden="true" /> <strong>Buổi đã khóa</strong> vì quá ${
      Number(s.lock_days) || 7
    } ngày — số tiền giữ nguyên. Vẫn bấm <em>Đã trả</em> được khi nhận tiền.</p>
      <div class="lock-actions">
        ${host ? `<button type="button" class="btn btn-secondary btn-sm" data-unlock-open>Mở khóa để sửa</button>` : ""}
        <button type="button" class="link-btn" data-money-log="session">Xem nhật ký</button>
      </div>
      ${
        host && moneyLogState.unlocking
          ? `<form class="unlock-form" data-unlock-form>
          <label>Lý do mở khóa (cả nhóm thấy trong nhật ký)
            <input type="text" name="reason" maxlength="200" placeholder="VD: nhập nhầm tiền sân" required />
          </label>
          <button type="submit" class="btn btn-primary btn-sm">Mở khóa 24 giờ</button>
        </form>`
          : ""
      }`;
  }
  box.classList.remove("hidden");
}

async function unlockSession(reason) {
  const s = state.current && state.current.session;
  if (!s) return;
  try {
    const full = await api(`/api/sessions/${s.id}/unlock`, { method: "POST", body: JSON.stringify({ reason }) });
    moneyLogState.unlocking = false;
    state.current = full;
    renderCurrentSession();
    showToast("🔓 Đã mở khóa 24 giờ — sửa xong là được");
  } catch (err) {
    showToast(err.message);
  }
}

async function openMoneyLog(scope) {
  moneyLogState.scope = scope === "group" || !(state.current && state.current.session) ? "group" : "session";
  openModal("modal-money-log");
  await loadMoneyLog();
}

async function loadMoneyLog() {
  const s = state.current && state.current.session;
  const url = moneyLogState.scope === "session" && s ? `/api/sessions/${s.id}/money-log` : "/api/money-log";
  moneyLogState.loading = true;
  renderMoneyLog();
  try {
    moneyLogState.entries = (await api(url)).entries || [];
  } catch (err) {
    moneyLogState.entries = [];
    showToast(err.message);
  }
  moneyLogState.loading = false;
  renderMoneyLog();
}

function renderMoneyLog() {
  const body = document.getElementById("money-log-body");
  if (!body) return;
  const hasSession = !!(state.current && state.current.session);
  const tabs = `<div class="chip-container money-log-tabs">
    ${hasSession ? `<button type="button" class="chip${moneyLogState.scope === "session" ? " selected" : ""}" data-money-log="session">Buổi này</button>` : ""}
    <button type="button" class="chip${moneyLogState.scope === "group" ? " selected" : ""}" data-money-log="group">Cả nhóm</button>
  </div>`;
  const intro = `<p class="muted small">Mỗi lần sửa số tiền, khoản chi, người trong buổi hay đánh dấu đã trả đều ghi ở đây: ai sửa, lúc nào, từ bao nhiêu thành bao nhiêu. Buổi quá 7 ngày tự khóa.</p>`;
  if (moneyLogState.loading) {
    body.innerHTML = tabs + intro + `<p class="muted">Đang tải…</p>`;
    return;
  }
  if (!moneyLogState.entries.length) {
    body.innerHTML =
      tabs +
      intro +
      `<div class="empty-state small"><img class="ico-lg" src="/static/img/icons/moneylog.svg" alt="" aria-hidden="true" /><p>Chưa có lần sửa nào${
        moneyLogState.scope === "session" ? " ở buổi này" : ""
      }. 🙌</p></div>`;
    return;
  }
  const rows = moneyLogState.entries
    .map((e) => {
      const where =
        moneyLogState.scope === "group"
          ? `<span class="money-log-where">${escapeHtml(e.session_title || "")}${e.played_at ? ` · ${escapeHtml(shortStamp(e.played_at))}` : ""}${
              e.session_id ? "" : e.session_title === "Quỹ nhóm" ? "" : " · đã xóa"
            }</span>`
          : "";
      return `<li class="money-log-item">
        <div class="money-log-head"><strong>${escapeHtml(e.actor || "")}</strong><span>${escapeHtml(shortStamp(e.at))}</span></div>
        ${where}
        <ul>${(e.lines || []).map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>
      </li>`;
    })
    .join("");
  body.innerHTML = tabs + intro + `<ol class="money-log-list">${rows}</ol>`;
}

function handleMoneyLogClick(e) {
  const tab = e.target.closest("[data-money-log]");
  if (tab) {
    const scope = tab.getAttribute("data-money-log");
    if (document.getElementById("modal-money-log")?.classList.contains("hidden")) {
      openMoneyLog(scope);
    } else {
      moneyLogState.scope = scope;
      loadMoneyLog();
    }
    return;
  }
  if (e.target.closest("[data-unlock-open]")) {
    moneyLogState.unlocking = !moneyLogState.unlocking;
    renderSessionLock();
    document.querySelector("[data-unlock-form] input")?.focus();
  }
}

function handleUnlockSubmit(e) {
  const form = e.target.closest("[data-unlock-form]");
  if (!form) return;
  e.preventDefault();
  const reason = String(new FormData(form).get("reason") || "").trim();
  if (reason.length < 3) {
    showToast("Ghi lý do mở khóa nhé (VD: nhập nhầm tiền sân)");
    return;
  }
  unlockSession(reason);
}

document.addEventListener("click", handleMoneyLogClick);
document.addEventListener("submit", handleUnlockSubmit);

async function openCheckinModal(rotate = false) {
  if (!state.current) return;
  const sessionId = state.current.session.id;
  checkinState.sessionId = sessionId;
  openModal("modal-checkin");
  const body = document.getElementById("checkin-body");
  if (!checkinState.data || checkinState.data.session_id !== sessionId) body.innerHTML = `<p class="muted small">Đang mở mã…</p>`;
  try {
    checkinState.data = await api(`/api/sessions/${sessionId}/checkin`, {
      method: "POST",
      body: JSON.stringify({ rotate, origin: location.origin }),
    });
    renderCheckin();
    if (rotate) showToast("Đã đổi mã — mã cũ không dùng được nữa");
  } catch (err) {
    body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  clearInterval(checkinState.timer);
  checkinState.timer = setInterval(refreshCheckin, 5000);
}

async function refreshCheckin() {
  const modal = document.getElementById("modal-checkin");
  if (!modal || modal.classList.contains("hidden") || document.hidden) {
    if (modal?.classList.contains("hidden")) clearInterval(checkinState.timer);
    return;
  }
  try {
    const before = checkinState.data?.checkins?.length || 0;
    const fresh = await api(`/api/sessions/${checkinState.sessionId}/checkin?origin=${encodeURIComponent(location.origin)}`);
    checkinState.data = fresh;
    renderCheckin();
    if ((fresh.checkins || []).length !== before && state.current?.session.id === checkinState.sessionId) {
      state.current = await api(`/api/sessions/${checkinState.sessionId}`);
      renderCurrentSession();
    }
  } catch (_) {}
}

function renderCheckin() {
  const d = checkinState.data;
  const body = document.getElementById("checkin-body");
  if (!d || !body) return;
  const w = d.window || {};
  const stateText = w.state === "open" ? "" : w.state === "early" ? " · chưa tới giờ" : " · đã hết giờ";
  const list = (d.checkins || [])
    .map((c) => `<li><span>✅ ${escapeHtml(c.name)}${c.new_name ? ` <small class="muted">(tên mới)</small>` : ""}</span><small class="muted">${escapeHtml(c.at)}</small></li>`)
    .join("");
  body.innerHTML = `
    <p class="checkin-lead">Mọi người mở <strong>camera điện thoại</strong> quét mã → chọn tên mình → xong. Quét lại không tính 2 lần.</p>
    <div class="checkin-qr">${d.svg || ""}</div>
    <p class="checkin-window ${w.state === "open" ? "" : "is-off"}">${escapeHtml(checkinWindowText(w))}${stateText}</p>
    ${
      w.timed
        ? ""
        : `<p class="muted small">Thêm giờ chơi ở <strong>Sửa buổi</strong> để mã chỉ dùng trong giờ đó.</p>`
    }
    <div class="checkin-count"><strong>${(d.checkins || []).length}</strong> người đã điểm danh · buổi có ${d.participants} người</div>
    ${list ? `<ul class="checkin-list">${list}</ul>` : `<p class="muted small">Chưa ai quét. Người quét mã được thêm vào buổi và vào các khoản đang chia đều cho cả buổi.</p>`}
    <p class="muted small">Ai không có điện thoại / quét nhầm: sửa tay ở <strong>Sửa buổi</strong> như mọi khi.</p>
    <div class="checkin-actions">
      <button type="button" class="btn btn-ghost btn-sm" data-checkin-copy>Copy link</button>
      <button type="button" class="btn btn-ghost btn-sm" data-checkin-rotate>Đổi mã</button>
    </div>`;
}

function handleCheckinClick(e) {
  if (e.target.closest?.("[data-checkin-rotate]")) {
    if (confirm("Đổi mã điểm danh? Mã đang dán / chụp sẽ không dùng được nữa.")) openCheckinModal(true);
    return;
  }
  const copyBtn = e.target.closest?.("[data-checkin-copy]");
  if (copyBtn && checkinState.data?.url) return copyPlain(checkinState.data.url, copyBtn, "Đã copy link điểm danh");
  const pick = e.target.closest?.("[data-checkin-me]");
  if (pick) return sendCheckin({ member_id: Number(pick.dataset.checkinMe) });
  if (e.target.closest?.("[data-checkin-typed]")) {
    const name = document.getElementById("checkin-typed-name")?.value.trim();
    if (!name) return showToast("Gõ tên của bạn nhé");
    return sendCheckin({ name });
  }
  if (e.target.closest?.("[data-checkin-cta]")) {
    closeModal("modal-checkin-public");
    if (!state.group) openGroupGate();
  }
}

document.addEventListener("click", handleCheckinClick);

async function checkinPublicApi(path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", "X-Device-Key": signupDeviceKey(), ...(options.headers || {}) },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(errorDetail(data, "Có lỗi xảy ra, thử lại nhé."));
  return data;
}

async function openPublicCheckin(token) {
  checkinPublic.token = String(token || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!checkinPublic.token) return;
  openModal("modal-checkin-public");
  const body = document.getElementById("checkin-public-body");
  body.innerHTML = `<p class="muted small">Đang mở…</p>`;
  try {
    checkinPublic.data = await checkinPublicApi(`/api/public/checkin/${checkinPublic.token}`);
  } catch (err) {
    body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  renderPublicCheckin();
}

async function sendCheckin(choice) {
  try {
    checkinPublic.data = await checkinPublicApi(`/api/public/checkin/${checkinPublic.token}`, {
      method: "POST",
      body: JSON.stringify(choice),
    });
    renderPublicCheckin();
    try {
      navigator.vibrate?.(80);
    } catch (_) {}
  } catch (err) {
    showToast(err.message);
  }
}

function renderPublicCheckin() {
  const d = checkinPublic.data;
  const body = document.getElementById("checkin-public-body");
  if (!d || !body) return;
  const day = String(d.played_at || "").slice(0, 10).split("-").reverse().slice(0, 2).join("/");
  const time = d.start_time ? ` · ${d.start_time}${d.end_time ? `–${d.end_time}` : ""}` : "";
  const head = `<div class="checkin-pub-head"><strong>${escapeHtml(d.title)}</strong><span class="muted">${escapeHtml(d.group_name)} · ${escapeHtml(day)}${escapeHtml(time)}</span></div>`;
  const foot = state.group
    ? ""
    : `<div class="signup-cta"><p>Nhóm bạn cũng chia tiền sân, cầu… bằng <strong>SmashPay</strong> — miễn phí.</p>
        <div class="signup-cta-actions"><button type="button" class="btn btn-secondary btn-sm" data-checkin-cta>Tạo nhóm của bạn</button></div></div>`;
  if (d.mine) {
    body.innerHTML = `${head}
      <div class="checkin-done">${iconImg("qrcheck", "ico-lg")}<p><strong>Đã điểm danh: ${escapeHtml(d.mine.name)}</strong></p>
        <span class="muted">lúc ${escapeHtml(d.mine.at)} · ${d.count} người đã có mặt. Chơi vui nhé! 🏸</span></div>${foot}`;
    return;
  }
  const w = d.window || {};
  if (w.state !== "open") {
    body.innerHTML = `${head}<p class="warning-banner">Mã điểm danh ${w.state === "early" ? "chưa tới giờ" : "đã hết giờ"} — dùng được từ ${escapeHtml(w.from)} tới ${escapeHtml(w.to)}.</p>${foot}`;
    return;
  }
  const chip = (n) =>
    `<button type="button" class="chip checkin-name ${n.here ? "is-here" : ""}" data-checkin-me="${n.member_id}" ${n.here ? "disabled" : ""}>${escapeHtml(n.name)}${n.here ? " ✓" : ""}</button>`;
  const inSession = (d.names || []).filter((n) => n.in_session);
  const others = (d.names || []).filter((n) => !n.in_session);
  body.innerHTML = `${head}
    <p class="checkin-lead">Bạn là ai? Chạm tên của bạn — <strong>mỗi máy điểm danh 1 tên</strong>.</p>
    ${inSession.length ? `<div class="checkin-names">${inSession.map(chip).join("")}</div>` : ""}
    ${others.length ? `<details class="checkin-more" ${inSession.length ? "" : "open"}><summary>Thành viên khác của nhóm</summary><div class="checkin-names">${others.map(chip).join("")}</div></details>` : ""}
    <div class="checkin-typed">
      <input type="text" id="checkin-typed-name" maxlength="40" placeholder="Không có tên? Gõ tên bạn" />
      <button type="button" class="btn btn-secondary btn-sm" data-checkin-typed>Điểm danh</button>
    </div>
    <p class="muted small">${d.count} người đã điểm danh · ${escapeHtml(checkinWindowText(w))}.</p>${foot}`;
}

// ----- Đợt 10: Chia tiền nhanh — host gõ một con số, app điền phần còn lại -----
// Empty session: "Nhập một tổng" (450k → chia đều) or, when the group saved court prices, "Tự điền":
// court cost from the price bands × courts × hours, + shuttles from the Kho cầu (only the count is typed).
// Splitting item by item (the quick-add grid) stays, folded under "Tách từng khoản".
const QUICK_SPLIT_KEY = "smashpay.quickSplit"; // { [group id]: { courts, payer, start, end } }
const quickSplitState = { sessionId: null, courts: 1, start: "", end: "", payer: 0, total: "", shuttles: "", splitOpen: false, busy: false, ratesTried: null };

// "450k", "1tr2", "1,5tr", "450.000", "450" (→ 450.000đ: a session never costs 450đ) → đồng; 0 when unreadable.
function parseMoneyText(raw) {
  const s = String(raw || "").toLowerCase().replace(/\s+/g, "").replace(/(vnđ|vnd|đ|d)$/, "");
  if (!s) return 0;
  let m = /^(\d+)(?:[.,](\d+))?(tr|triệu|trieu|m)(\d*)$/.exec(s);
  if (m) {
    const frac = m[4] ? Number(`0.${m[4]}`) : m[2] ? Number(`0.${m[2]}`) : 0;
    return Math.round((Number(m[1]) + frac) * 1000000);
  }
  m = /^(\d+)(?:[.,](\d+))?(k|nghìn|nghin|ng|n)$/.exec(s);
  if (m) return Math.round(Number(`${m[1]}.${m[2] || 0}`) * 1000);
  if (/^\d{1,3}([.,]\d{3})+$/.test(s)) return Number(s.replace(/[.,]/g, ""));
  if (/^\d+$/.test(s)) {
    const n = Number(s);
    return n < 10000 ? n * 1000 : n;
  }
  return 0;
}

function quickSplitPrefs() {
  try {
    return (JSON.parse(localStorage.getItem(QUICK_SPLIT_KEY) || "{}") || {})[state.group?.id] || {};
  } catch (_) {
    return {};
  }
}

function saveQuickSplitPrefs(patch) {
  if (!state.group) return;
  try {
    const all = JSON.parse(localStorage.getItem(QUICK_SPLIT_KEY) || "{}") || {};
    all[state.group.id] = { ...(all[state.group.id] || {}), ...patch };
    localStorage.setItem(QUICK_SPLIT_KEY, JSON.stringify(all));
  } catch (_) {}
}

function quickHours(start, end) {
  const a = clockMinutes(start);
  const b = clockMinutes(end);
  if (a == null || b == null || a === b) return 0;
  return ((b - a + 1440) % 1440) / 60; // past midnight counts too
}

function quickHoursText(h) {
  return String(Math.round(h * 10) / 10).replace(".", ",");
}

function quickSplitPayerId(people) {
  const ids = people.map((p) => Number(p.id));
  const picked = [quickSplitState.payer, quickSplitPrefs().payer, getMe()].map(Number).find((id) => id && ids.includes(id));
  return picked || ids[0] || 0;
}

function quickCourt() {
  const c = state.current;
  const rates = courtRatesState.groupId === state.group?.id ? courtRatesState.rates : null;
  if (!c || !rates?.normal) return null;
  const start = c.session.start_time || quickSplitState.start;
  const end = c.session.end_time || quickSplitState.end;
  const hours = quickHours(start, end);
  const day = String(c.session.played_at || "").slice(0, 10);
  const cost = hours ? courtCost(rates, day, start, hours, quickSplitState.courts) : { total: 0, peakHours: 0 };
  return { rates, start, end, hours, ...cost };
}

function quickShuttleInfo() {
  const st = shuttleState.session;
  const c = state.current;
  if (!st || !c || st.session_id !== c.session.id || st.applied || !st.available) return null;
  return st;
}

function quickSplitText() {
  const c = state.current;
  const people = c.participants.length;
  const total = parseMoneyText(quickSplitState.total);
  const court = quickCourt();
  const shuttles = Math.max(0, Math.floor(Number(quickSplitState.shuttles) || 0));
  const st = quickShuttleInfo();
  return {
    totalPreview: total
      ? `= ${vnd(total)} · mỗi người khoảng ${vnd(Math.round(total / people))} (đồng lẻ tính vào người ứng tiền)`
      : `Gõ 450k, 1tr2 hay 450.000 — chia đều cho ${people} người.`,
    courtAmount: court && court.total ? vnd(court.total) : "—",
    courtNote: !court
      ? ""
      : !court.hours
      ? "Chọn giờ chơi để tính tiền sân."
      : `${quickSplitState.courts} sân × ${quickHoursText(court.hours)} giờ${court.peakHours ? ` · ${quickHoursText(court.peakHours)} giờ vàng` : ""} · giá đã lưu của nhóm`,
    shuttleNote: st
      ? shuttles > st.available
        ? `Kho chỉ còn ${st.available} quả.`
        : `Kho còn ${st.available} quả${st.suggested ? ` · mọi lần khoảng ${st.suggested} quả` : ""}`
      : "",
    autoLabel: court && court.total ? `Chốt tiền: sân ${vndShort(court.total)}${shuttles ? ` + ${shuttles} quả cầu` : ""}` : "Chốt tiền",
    autoReady: Boolean(court && court.total) && !(st && shuttles > st.available),
    total,
  };
}

function renderQuickSplit() {
  const box = document.getElementById("quick-split");
  const card = document.getElementById("expenses-card");
  if (!box || !card) return;
  const c = state.current;
  const hide = () => {
    box.classList.add("hidden");
    box.innerHTML = "";
    box.dataset.mode = "";
    card.classList.remove("split-collapsed", "qs-shuttles");
  };
  if (!c || !state.group || c.session.locked || !(c.participants || []).length) return hide();
  if (quickSplitState.sessionId !== c.session.id) {
    const prefs = quickSplitPrefs();
    Object.assign(quickSplitState, {
      sessionId: c.session.id,
      courts: Math.min(20, Math.max(1, Number(prefs.courts) || 1)),
      start: prefs.start || "",
      end: prefs.end || "",
      payer: 0,
      total: "",
      shuttles: "",
      splitOpen: false,
    });
  }
  if (courtRatesState.groupId !== state.group.id && quickSplitState.ratesTried !== state.group.id) {
    quickSplitState.ratesTried = state.group.id; // once per group, so a failed load does not loop
    loadCourtRates().then(() => state.current === c && renderQuickSplit());
  }
  const expenses = c.expenses || [];
  const empty = !expenses.length;
  const court = quickCourt();
  const hasCourt = expenses.some((e) => e.category === "court");
  const mode = empty ? "empty" : !hasCourt && court ? "court" : "none";
  if (mode === "none") return hide();
  // Typing inside the card: only refresh the numbers, never steal the focus.
  if (box.dataset.mode === `${mode}:${c.session.id}` && box.contains(document.activeElement)) return updateQuickSplitNumbers();
  box.dataset.mode = `${mode}:${c.session.id}`;

  const people = c.participants;
  const payer = quickSplitPayerId(people);
  const st = empty && court ? quickShuttleInfo() : null; // the count box lives in "Tự điền" only
  const t = quickSplitText();
  const payerSelect = `
    <label class="qs-payer">Ai ứng tiền?
      <select id="qs-payer">${people
        .map((p) => `<option value="${p.id}"${Number(p.id) === payer ? " selected" : ""}>${escapeHtml(p.name)}</option>`)
        .join("")}</select>
    </label>`;
  const timeInputs = c.session.start_time && c.session.end_time
    ? `<span class="qs-times">${escapeHtml(c.session.start_time)}–${escapeHtml(c.session.end_time)}</span>`
    : `<span class="qs-times"><input type="time" id="qs-start" value="${escapeHtml(court?.start || "")}" aria-label="Giờ bắt đầu" />–<input type="time" id="qs-end" value="${escapeHtml(court?.end || "")}" aria-label="Giờ kết thúc" /></span>`;
  const autoBlock = court
    ? `
    <div class="qs-block qs-auto">
      <div class="qs-court">
        <span class="qs-label">Tiền sân</span>
        <div class="qs-stepper">
          <button type="button" class="btn btn-secondary btn-xs" data-qs-courts="-1" aria-label="Bớt 1 sân">−</button>
          <strong id="qs-courts">${quickSplitState.courts}</strong> sân
          <button type="button" class="btn btn-secondary btn-xs" data-qs-courts="1" aria-label="Thêm 1 sân">+</button>
        </div>
        ${timeInputs}
        <strong class="qs-amount" id="qs-court-amount">${t.courtAmount}</strong>
        <small class="qs-note" id="qs-court-note">${escapeHtml(t.courtNote)}</small>
      </div>
      ${
        st
          ? `<label class="qs-shuttles">Số quả cầu trong kho đã dùng
              <input type="number" id="qs-shuttles" min="0" max="300" inputmode="numeric" placeholder="${st.suggested || ""}" value="${escapeHtml(quickSplitState.shuttles)}" />
              <small class="qs-note" id="qs-shuttle-note">${escapeHtml(t.shuttleNote)}</small>
            </label>`
          : ""
      }
      ${empty ? "" : payerSelect}
      <button type="button" class="btn btn-primary" data-qs="auto" id="qs-auto-btn" ${t.autoReady ? "" : "disabled"}>${escapeHtml(empty ? t.autoLabel : `Thêm tiền sân ${t.courtAmount}`)}</button>
    </div>`
    : "";
  box.innerHTML = empty
    ? `
    <div class="qs-head">
      ${iconImg("piggy", "ico-lg")}
      <div><strong>Chia tiền nhanh</strong><small>${people.length} người trong buổi · sửa lại từng khoản lúc nào cũng được</small></div>
    </div>
    ${payerSelect}
    ${autoBlock}
    ${court ? `<div class="qs-or"><span>hoặc</span></div>` : ""}
    <div class="qs-block qs-total">
      <label for="qs-total">Nhập một tổng</label>
      <div class="qs-total-row">
        <input type="text" id="qs-total" inputmode="decimal" autocomplete="off" placeholder="VD 450k" value="${escapeHtml(quickSplitState.total)}" />
        <button type="button" class="btn ${court ? "btn-secondary" : "btn-primary"}" data-qs="total" id="qs-total-btn" ${t.total ? "" : "disabled"}>Chia đều</button>
      </div>
      <small class="qs-note" id="qs-total-preview">${escapeHtml(t.totalPreview)}</small>
    </div>
    ${
      !court && state.group.role === "owner"
        ? `<button type="button" class="qs-link" data-qs="rates">Lưu giá sân của nhóm một lần → lần sau app tự điền tiền sân</button>`
        : ""
    }
    <button type="button" class="qs-items-toggle" data-qs="items" aria-expanded="${quickSplitState.splitOpen}">${quickSplitState.splitOpen ? "Ẩn bảng tách khoản ▴" : "Tách từng khoản (sân, cầu, nước…) ▾"}</button>`
    : autoBlock;
  box.classList.remove("hidden");
  card.classList.toggle("split-collapsed", empty && !quickSplitState.splitOpen);
  card.classList.toggle("qs-shuttles", Boolean(st));
}

function updateQuickSplitNumbers() {
  const t = quickSplitText();
  const set = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };
  set("qs-total-preview", t.totalPreview);
  set("qs-court-amount", t.courtAmount);
  set("qs-court-note", t.courtNote);
  set("qs-shuttle-note", t.shuttleNote);
  set("qs-courts", String(quickSplitState.courts));
  const totalBtn = document.getElementById("qs-total-btn");
  if (totalBtn) totalBtn.disabled = !t.total || quickSplitState.busy;
  const autoBtn = document.getElementById("qs-auto-btn");
  if (autoBtn) {
    autoBtn.disabled = !t.autoReady || quickSplitState.busy;
    if ((state.current?.expenses || []).length) autoBtn.textContent = `Thêm tiền sân ${t.courtAmount}`;
    else autoBtn.textContent = t.autoLabel;
  }
}

function quickExpensePayload(title, total, payerId) {
  return withSessionStamp({
    category: "court",
    title,
    split_type: "equal_split",
    payer_id: payerId,
    total_amount: total,
    parking_mode: null,
    unit_fee: 5000,
    participant_ids: state.current.participants.map((p) => Number(p.id)),
    items: [],
  });
}

async function submitQuickTotal() {
  const c = state.current;
  const total = parseMoneyText(quickSplitState.total);
  if (!c || !total || quickSplitState.busy) return;
  if (total > 50000000) return showToast("Số tiền lớn quá — kiểm tra lại nhé.");
  const payer = quickSplitPayerId(c.participants);
  quickSplitState.busy = true;
  updateQuickSplitNumbers();
  try {
    state.current = await api(`/api/sessions/${c.session.id}/expenses`, {
      method: "POST",
      body: JSON.stringify(quickExpensePayload("Tổng tiền buổi", total, payer)),
    });
    saveQuickSplitPrefs({ payer });
    trackMonetizationEvent("quick_split", "total");
    quickSplitState.total = "";
    renderCurrentSession();
    await loadSessions();
    showToast(`Đã chia đều ${vnd(total)} cho ${c.participants.length} người.`);
  } catch (err) {
    showToast(err.message);
  } finally {
    quickSplitState.busy = false;
    updateQuickSplitNumbers();
  }
}

async function submitQuickAuto() {
  const c = state.current;
  const court = quickCourt();
  if (!c || !court || !court.total || quickSplitState.busy) return;
  const empty = !(c.expenses || []).length;
  const st = empty ? quickShuttleInfo() : null; // court is set here, same rule as the card
  const shuttles = st ? Math.max(0, Math.floor(Number(quickSplitState.shuttles) || 0)) : 0;
  if (st && shuttles > st.available) return showToast(`Kho chỉ còn ${st.available} quả.`);
  const payer = quickSplitPayerId(c.participants);
  quickSplitState.busy = true;
  updateQuickSplitNumbers();
  try {
    // Times typed here are saved on the session too (QR check-in and the sign-up sheet use them).
    if (!c.session.start_time || !c.session.end_time) {
      state.current = await api(`/api/sessions/${c.session.id}`, {
        method: "PUT",
        body: JSON.stringify(withSessionStamp({ start_time: court.start, end_time: court.end })),
      });
    }
    state.current = await api(`/api/sessions/${c.session.id}/expenses`, {
      method: "POST",
      body: JSON.stringify(quickExpensePayload(`Tiền sân · ${quickSplitState.courts} sân ${court.start}–${court.end}`, court.total, payer)),
    });
    if (shuttles) {
      const res = await api(`/api/sessions/${c.session.id}/shuttles`, {
        method: "PUT",
        body: JSON.stringify(withSessionStamp({ count: shuttles })),
      });
      state.current = res.session;
      shuttleState.session = res.shuttles;
      shuttleState.draft = null;
    }
    saveQuickSplitPrefs({ payer, courts: quickSplitState.courts, start: court.start, end: court.end });
    trackMonetizationEvent("quick_split", shuttles ? "auto_shuttle" : "auto");
    renderCurrentSession();
    showToast(`Đã chốt tiền sân ${vnd(court.total)}${shuttles ? ` + ${shuttles} quả cầu` : ""}.`);
    await Promise.all([loadSessions(), shuttles ? loadShuttles() : null]);
  } catch (err) {
    showToast(err.message);
    if (state.current) renderCurrentSession();
  } finally {
    quickSplitState.busy = false;
    updateQuickSplitNumbers();
  }
}

function bindQuickSplit() {
  const box = document.getElementById("quick-split");
  if (!box) return;
  box.addEventListener("input", (e) => {
    const id = e.target.id;
    if (id === "qs-total") quickSplitState.total = e.target.value;
    else if (id === "qs-shuttles") quickSplitState.shuttles = e.target.value;
    else if (id === "qs-start") quickSplitState.start = e.target.value;
    else if (id === "qs-end") quickSplitState.end = e.target.value;
    else if (id === "qs-payer") quickSplitState.payer = Number(e.target.value) || 0;
    updateQuickSplitNumbers();
  });
  box.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    if (e.target.id === "qs-total") {
      e.preventDefault();
      submitQuickTotal();
    } else if (e.target.id === "qs-shuttles") {
      e.preventDefault();
      submitQuickAuto();
    }
  });
  box.addEventListener("click", (e) => {
    const step = e.target.closest("[data-qs-courts]");
    if (step) {
      quickSplitState.courts = Math.min(20, Math.max(1, quickSplitState.courts + Number(step.dataset.qsCourts)));
      return updateQuickSplitNumbers();
    }
    const act = e.target.closest("[data-qs]")?.dataset.qs;
    if (act === "total") return submitQuickTotal();
    if (act === "auto") return submitQuickAuto();
    if (act === "rates") return openBreakEven();
    if (act === "items") {
      quickSplitState.splitOpen = !quickSplitState.splitOpen;
      renderQuickSplit();
    }
  });
}

function renderCurrentSession() {
  renderCurrentSessionInner();
  renderShuttleSplit();
  renderQuickSplit();
  if (!state.current) setSessionView("home");
  renderSessionHome();
  renderSessionChrome();
  renderTopBar();
}

function renderCurrentSessionInner() {
  const emptyEl = document.getElementById("session-empty");
  const wsEl = document.getElementById("session-workspace");

  if (!state.current) {
    wsEl.classList.add("hidden");
    return;
  }

  emptyEl.classList.add("hidden");
  wsEl.classList.remove("hidden");

  const { session, participants, expenses, summary, settlements } = state.current;
  prefetchSessionHighlights(session);
  renderSessionHighlights();
  loadGuestLevels();
  renderSessionKhaiXuan();
  maybeLoadKhaiXuan(session);
  if (!session.is_template) ensurePayLink(session.id);
  renderZaloShortExtras();

  document.getElementById("sess-title").textContent = session.title;
  document.getElementById("sess-date-badge").textContent = session.played_at;
  document.getElementById("sess-notes").textContent = session.notes || "";
  const templateBadge = document.getElementById("sess-template-badge");
  if (templateBadge) templateBadge.classList.toggle("hidden", Number(session.is_template) !== 1);
  const templateBtn = document.getElementById("btn-toggle-template");
  if (templateBtn) {
    const isTemplate = Number(session.is_template) === 1;
    templateBtn.classList.toggle("is-active", isTemplate);
    templateBtn.setAttribute("aria-pressed", isTemplate ? "true" : "false");
    templateBtn.innerHTML = `
      <span class="btn-template-star" aria-hidden="true">${isTemplate ? "⭐" : "☆"}</span>
      <span class="btn-text-full">${isTemplate ? "Bỏ mẫu mặc định" : "Đặt làm mẫu"}</span>
      <span class="btn-text-short">${isTemplate ? "Bỏ mẫu" : "Đặt mẫu"}</span>
    `;
    templateBtn.title = isTemplate
      ? "Buổi này đang là mẫu mặc định. Nhấn để Tắt (Disable)"
      : "Nhấn để Bật buổi này làm mẫu mặc định (Enable)";
  }

  const statusBadge = document.getElementById("sess-status-badge");
  if (session.status === "settled") {
    statusBadge.innerHTML = `<span class="badge-dot badge-dot-settled"></span> Đã hoàn tất`;
    statusBadge.className = "badge badge-settled";
  } else {
    statusBadge.innerHTML = `<span class="badge-dot badge-dot-open"></span> Đang thu tiền`;
    statusBadge.className = "badge badge-open";
  }

  document.getElementById("kpi-total-spent").textContent = vnd(summary.total_spent);
  document.getElementById("kpi-participants").textContent = `${participants.length} người`;
  const paidCount = settlements.filter((s) => s.is_paid).length;
  document.getElementById("kpi-transfers").textContent = `${paidCount} / ${settlements.length} đã trả`;

  const progressFill = document.getElementById("kpi-progress-fill");
  if (progressFill) {
    const pct = settlements.length > 0 ? Math.round((paidCount / settlements.length) * 100) : 0;
    progressFill.style.width = `${pct}%`;
  }

  renderSessionLock();
  const guestNote = document.getElementById("session-guest-note");
  if (guestNote) {
    const gf = summary.guest_fee || {};
    if (gf.applied) {
      const count = (gf.guest_ids || []).length;
      const margin = Number(gf.margin) || 0;
      const keep =
        gf.exact && margin > 0
          ? ` Khách trả dư ${vnd(margin)} so với chia đều — phần này giảm cho ${guestAbsorberNames(gf)}.`
          : gf.exact && margin < 0 && !summaryHasRegulars(gf)
            ? ` Giá khách thấp hơn chi phí ${vnd(-margin)} — ${guestAbsorberNames(gf)} bù phần này.`
            : "";
      guestNote.innerHTML = `${iconImg("ticket", "ico")} <span><strong>Giá khách vãng lai: ${escapeHtml(guestPriceText(gf))}</strong> (sân + cầu) · ${count} khách · thành viên cố định chia phần còn lại.${escapeHtml(keep)}</span>`;
      guestNote.classList.remove("hidden");
    } else {
      guestNote.classList.add("hidden");
    }
  }

  renderSessionDeposits();

  const warnEl = document.getElementById("session-warnings");
  if (summary.warnings && summary.warnings.length > 0) {
    warnEl.innerHTML = summary.warnings.map((w) => `⚠️ ${escapeHtml(w)}`).join("<br/>");
    warnEl.classList.remove("hidden");
  } else {
    warnEl.classList.add("hidden");
  }

  renderExpensesList(expenses, participants);
  renderSettlementsList(settlements);
  refreshSessionFund();
  refreshSessionShuttles();
  renderBreakdownTable(summary.member_summaries);
  renderBreakdownCards(summary.member_summaries);
}

function renderExpensesList(expenses, participants) {
  const container = document.getElementById("expenses-list");
  if (!expenses.length) {
    container.innerHTML = `
      <div class="empty-hint-card">
        <div class="empty-hint-icon">${ICONS.shuttle}</div>
        <p>Chưa có khoản chi nào trong buổi này.</p>
        <small class="muted">Bấm các nút bên trên để nhập nhanh Tiền sân, Tiền cầu, Gửi xe 5k, Bánh hoặc Nước.</small>
      </div>`;
    return;
  }

  const nameById = Object.fromEntries(participants.map((p) => [p.id, p.name]));

  container.innerHTML = expenses
    .map((exp) => {
      const meta = CAT_META[exp.category] || CAT_META.other;
      let detailHtml = "";
      let payerText = exp.payer_name ? `Người ứng: <strong class="text-primary">${escapeHtml(exp.payer_name)}</strong>` : "Chưa chọn người ứng";

      if (exp.split_type === "equal_split") {
        const names = exp.participant_ids.map((id) => nameById[id]).filter(Boolean);
        const allIn = names.length === participants.length;
        const peelNote =
          Number(exp.parking_deducted) > 0
            ? `<div class="expense-meta">Hóa đơn ${vnd(exp.invoice_total)} · đã tách ${vnd(exp.parking_deducted)} gửi xe. Số trên thẻ là phần sân còn lại.</div>`
            : "";
        detailHtml = `<div class="expense-meta">${payerText} · <span class="tag-pill">Chia đều ${names.length} người ${
          allIn ? "(cả nhóm)" : `(${escapeHtml(names.join(", "))})`
        }</span></div>${peelNote}`;
      } else if (exp.split_type === "parking") {
        const names = exp.participant_ids.map((id) => nameById[id]).filter(Boolean);
        let modeText = payerText;
        if (exp.parking_mode === "included_in_court") {
          if (Number(exp.parking_unmatched)) {
            modeText = "<span class='tag-pill tag-pill-blue'>Chưa có hóa đơn sân. Khoản này đang ghi nợ từng người và chưa có người nhận.</span>";
          } else if (Number(exp.parking_unfunded) > 0) {
            modeText = `<span class='tag-pill tag-pill-blue'>Đã tách ${vnd(exp.computed_total)} từ hóa đơn sân. ${vnd(exp.parking_unfunded)} vượt hóa đơn nên không ghi nợ.</span>`;
          } else {
            modeText = "<span class='tag-pill tag-pill-blue'>Đã tách từ hóa đơn sân. Cộng với phần sân còn lại thì bằng hóa đơn.</span>";
          }
        }
        detailHtml = `<div class="expense-meta">${modeText} · ${vnd(exp.unit_fee)}/xe × ${names.length} người (${escapeHtml(
          names.join(", ") || "chưa chọn"
        )})</div>`;
      } else if (exp.split_type === "itemized") {
        const rows = (exp.items || [])
          .map((it) => {
            const names = it.participant_ids.map((id) => nameById[id]).filter(Boolean);
            const sub = names.length === 0 ? 0 : it.pricing_mode === "per_person" ? it.amount * names.length : it.amount;
            const modeLabel =
              it.pricing_mode === "per_person"
                ? `${vnd(it.amount)}/người × ${names.length}`
                : `Chia đều ${vnd(it.amount)}`;
            return `<li><strong>${escapeHtml(it.item_name || "Món")}</strong>: ${modeLabel} = <strong>${vnd(sub)}</strong> <span class="muted small">(${escapeHtml(
              names.join(", ") || "chưa chọn"
            )})</span></li>`;
          })
          .join("");
        detailHtml = `<div class="expense-meta">${payerText}</div><ul class="expense-subitems">${rows}</ul>`;
      }
      // Đợt 10.3: a player added this themselves from the pay link; the host can still edit or delete it.
      if (exp.added_via === "self") {
        const who = nameById[exp.added_by] || "Một bạn";
        const at = String(exp.added_at || "").slice(11, 16);
        detailHtml += `<div class="expense-meta"><span class="tag-pill tag-pill-self">${escapeHtml(who)} tự thêm${at ? ` · ${escapeHtml(at)}` : ""}</span></div>`;
      }

      return `
        <div class="expense-card${exp.added_via === "self" ? " is-self-added" : ""}">
          <div class="expense-main">
            <div class="expense-top">
              <div class="expense-icon-badge ${meta.colorClass}">${meta.iconSvg}</div>
              <div>
                <span class="expense-name">${escapeHtml(exp.title)}</span>
                ${detailHtml}
              </div>
            </div>
          </div>
          <div class="expense-right">
            <span class="expense-amount">${vnd(exp.computed_total)}</span>
            <div class="action-row">
              <button class="btn btn-secondary btn-xs btn-icon-action" onclick="openEditExpense(${exp.id})" title="Sửa">${ICONS.edit} <span>Sửa</span></button>
              <button class="btn btn-danger btn-xs btn-icon-action" onclick="deleteExpense(${exp.id})" title="Xóa">${ICONS.trash} <span>Xóa</span></button>
            </div>
          </div>
        </div>
      `;
    })
    .join("");
}

function sessionFundMarkedIds() {
  const session = state.current?.session;
  if (!session?.fund_applied_at) return new Set();
  try {
    return new Set(JSON.parse(session.fund_marked_ids || "[]").map(Number));
  } catch (_) {
    return new Set();
  }
}

function renderSettlementsList(settlements) {
  const container = document.getElementById("settlements-list");
  const summaries = state.current?.summary?.member_summaries || [];
  const viaFund = sessionFundMarkedIds();
  const leftover = summaries.filter((m) => Number(m.net));
  if (!settlements.length) {
    if (leftover.length) {
      const rows = leftover
        .map(
          (m) =>
            `<li><span>${escapeHtml(m.name)}</span><strong class="${m.net > 0 ? "net-pos" : "net-neg"}">${formatSigned(m.net)}</strong></li>`
        )
        .join("");
      container.innerHTML = `
        <div class="empty-hint-card">
          <div class="empty-hint-icon">${ICONS.other}</div>
          <p>Còn số dư chưa có lệnh chuyển</p>
          <ul class="leftover-list">${rows}</ul>
          <small class="muted">Sổ chưa cân, nên chưa có người nhận cho khoản nợ này.</small>
        </div>`;
    } else {
      container.innerHTML = `
        <div class="empty-hint-card">
          <div class="empty-hint-icon">${ICONS.check}</div>
          <p>Mọi người đã cân bằng thu chi (0đ).</p>
          <small class="muted">Không còn khoản chuyển tiền nào cần thực hiện.</small>
        </div>`;
    }
    return;
  }

  container.innerHTML = settlements
    .map((s) => {
      const hasBank = Boolean(s.to_bank_id && s.to_account_no);
      const fromInit = getInitials(s.from_name);
      const toInit = getInitials(s.to_name);

      return `
        <div class="settlement-card ${s.is_paid ? "is-paid" : ""}">
          <div class="settlement-left">
            <div class="settlement-avatars">
              <div class="avatar-circle" style="${getAvatarStyle(s.from_name, s.from_member_id)}" title="${escapeHtml(s.from_name)}">${fromInit}</div>
              <div class="avatar-arrow-icon">${ICONS.arrowRight}</div>
              <div class="avatar-circle" style="${getAvatarStyle(s.to_name, s.to_member_id)}" title="${escapeHtml(s.to_name)}">${toInit}</div>
            </div>
            <div class="settlement-details">
              <div class="settlement-names">
                <span class="name-from">${escapeHtml(s.from_name)}</span>
                <span class="arrow-text">chuyển cho</span>
                <span class="name-to">${escapeHtml(s.to_name)}</span>
              </div>
              <div class="settlement-subinfo">
                ${
                  s.is_paid && viaFund.has(Number(s.id))
                    ? `<span class="paid-stamp">${ICONS.check} Đã trừ quỹ nhóm</span>`
                    : s.is_paid && s.paid_at
                    ? `<span class="paid-stamp">${ICONS.check} Đã thanh toán lúc ${escapeHtml(formatPaidTime(s.paid_at))}</span>`
                    : hasBank
                    ? `<span class="bank-pill"><span class="bank-badge">${escapeHtml(s.to_bank_id)}</span> ${escapeHtml(s.to_account_no)}</span>${
                        s.pay_code ? `<span class="autopay-pill" title="Chuyển khoản có mã ${escapeHtml(s.pay_code)} sẽ tự đánh dấu">⚡ tự đánh dấu</span>` : ""
                      }`
                    : `<span class="muted small text-amber">Chưa có STK ngân hàng của ${escapeHtml(s.to_name)}</span>`
                }
              </div>
              ${payClaimHtml(s)}
              ${fundDifferenceHtml(s)}
            </div>
          </div>
          <div class="settlement-right">
            <div class="settlement-amount">${vnd(s.amount)}</div>
            <div class="settlement-actions">
              <button class="btn btn-secondary btn-sm btn-qr-action" onclick="openQrModal(${s.id})">
                ${ICONS.qr} <span>Mã QR</span>
              </button>
              <label class="paid-switch-label">
                <input type="checkbox" ${s.is_paid ? "checked" : ""} onchange="toggleSettlementPaid(${s.id}, this.checked)" />
                <span class="paid-custom-check ${s.is_paid ? "checked" : ""}">
                  ${s.is_paid ? ICONS.check : ""}
                </span>
                <span class="paid-label-text">${s.is_paid ? "Đã trả" : "Chưa trả"}</span>
              </label>
            </div>
          </div>
        </div>
      `;
    })
    .join("");
}

// "60.000đ/người" or "Nam 60.000đ · Nữ 50.000đ" from a guest_fee block (summary or sheet).
function guestPriceText(gf, short = false) {
  const money = short ? vndShort : vnd;
  const fee = Number(gf?.fee ?? gf?.guest_fee) || 0;
  const feeF = Number(gf?.fee_female) || 0;
  if (fee && feeF && feeF !== fee) return `Nam ${money(fee)} · Nữ ${money(feeF)}`;
  if (fee) return `${money(fee)}/người`;
  if (feeF) return `Nữ ${money(feeF)}`;
  return "";
}

function guestAbsorberNames(gf) {
  const ids = gf?.absorbed_by || [];
  const rows = state.current?.summary?.member_summaries || [];
  const names = ids.map((id) => rows.find((r) => r.member_id === id)?.name).filter(Boolean);
  if (!names.length) return "thành viên cố định";
  return names.length > 3 ? `${names.slice(0, 3).join(", ")}…` : names.join(", ");
}

// True when the price difference lands on regular players (not on a host who does not play).
function summaryHasRegulars(gf) {
  const playing = new Set((state.current?.participants || []).map((p) => p.id));
  return (gf?.absorbed_by || []).some((id) => playing.has(id));
}

function guestBadgeHtml(row) {
  const gf = state.current?.summary?.guest_fee;
  if (!row.is_guest || !gf || !gf.applied) return "";
  return `<span class="guest-badge" title="Khách vãng lai trả giá cố định">Khách</span>`;
}

function renderBreakdownTable(rows) {
  const tbody = document.getElementById("breakdown-tbody");
  tbody.innerHTML = rows
    .map((r) => {
      const b = r.breakdown;
      const netCls = r.net > 0 ? "net-pos" : r.net < 0 ? "net-neg" : "";
      const netPrefix = r.net > 0 ? "+" : "";
      let coupleBadge = "";
      if (r.couple_cycle) {
        coupleBadge = `<button type="button" class="couple-pill-btn cycle-pill" onclick="openCoupleLinkModal(${r.member_id})" title="Ghép đang bị vòng">${ICONS.linked} Ghép vòng, tự trả</button>`;
      } else if (r.paid_by_name) {
        coupleBadge = `<button type="button" class="couple-pill-btn" onclick="openCoupleLinkModal(${r.member_id})" title="Bấm để chỉnh sửa">${ICONS.linked} ${escapeHtml(r.paid_by_name)} trả</button>`;
      } else if (r.paid_for_names && r.paid_for_names.length) {
        coupleBadge = `<button type="button" class="couple-pill-btn payer-pill" onclick="openCoupleLinkModal(${r.member_id})" title="Bấm để chỉnh sửa">${ICONS.linked} Trả thay (${r.paid_for_names.length})</button>`;
      } else {
        coupleBadge = `<button type="button" class="btn btn-ghost btn-xs text-muted" onclick="openCoupleLinkModal(${r.member_id})">${ICONS.linked} Ghép</button>`;
      }
      return `
        <tr>
          <td>
            <div class="member-td-flex">
              <span class="avatar-sm" style="${getAvatarStyle(r.name, r.member_id)}">${getInitials(r.name)}</span>
              <strong>${escapeHtml(r.name)}</strong>${guestBadgeHtml(r)}
            </div>
          </td>
          <td class="num">${vnd(b.court)}</td>
          <td class="num">${vnd(b.shuttle)}</td>
          <td class="num">${vnd(b.parking)}</td>
          <td class="num">${vnd(b.snack)}</td>
          <td class="num">${vnd(b.drink + b.other)}</td>
          <td class="num"><strong>${vnd(r.consumed)}</strong></td>
          <td class="num">${vnd(r.paid)}</td>
          <td class="num ${netCls}"><strong>${netPrefix}${vnd(r.net)}</strong>${netOriginHtml(r)}</td>
          <td>${coupleBadge}</td>
        </tr>
      `;
    })
    .join("");
}

function renderBreakdownCards(rows) {
  const container = document.getElementById("breakdown-cards");
  if (!container) return;
  container.innerHTML = rows
    .map((r) => {
      const b = r.breakdown;
      const netCls = r.net > 0 ? "net-pos" : r.net < 0 ? "net-neg" : "";
      const netPrefix = r.net > 0 ? "+" : "";
      let coupleBanner = "";
      if (r.couple_cycle) {
        coupleBanner = `<div class="mb-couple-banner note-cycle">${ICONS.linked} Ghép đang bị vòng, nên người này tự giữ số dư.</div>`;
      } else if (r.paid_by_name) {
        coupleBanner = `<div class="mb-couple-banner note-couple">${ICONS.linked} <strong>${escapeHtml(r.paid_by_name)}</strong> sẽ đại diện thanh toán chung cho phần này (đã gộp)</div>`;
      } else if (r.paid_for_names && r.paid_for_names.length) {
        coupleBanner = `<div class="mb-couple-banner note-payer">${ICONS.linked} Nhận trả thay cho: <strong>${escapeHtml(r.paid_for_names.join(", "))}</strong></div>`;
      }
      return `
        <div class="mb-card">
          <div class="mb-card-head">
            <div class="mb-card-title">
              <span class="avatar-sm" style="${getAvatarStyle(r.name, r.member_id)}">${getInitials(r.name)}</span>
              <strong>${escapeHtml(r.name)}</strong>${guestBadgeHtml(r)}
              <button type="button" class="couple-pill-btn ${r.couple_cycle ? "cycle-pill" : r.paid_for_names?.length ? "payer-pill" : ""}" onclick="openCoupleLinkModal(${r.member_id})">
                ${r.couple_cycle ? `${ICONS.linked} Ghép vòng, tự trả` : r.paid_by_name ? `${ICONS.linked} ${escapeHtml(r.paid_by_name)} trả` : r.paid_for_names?.length ? `${ICONS.linked} Trả thay (${r.paid_for_names.length})` : `${ICONS.linked} Trả kèm`}
              </button>
            </div>
            <div class="mb-net-amount ${netCls}">
              ${netPrefix}${vnd(r.net)}
            </div>
          </div>
          ${coupleBanner}
          <div class="mb-chips-row">
            ${b.court ? `<span class="mb-chip chip-court">${ICONS.court} Sân: ${vnd(b.court)}</span>` : ""}
            ${b.shuttle ? `<span class="mb-chip chip-shuttle">${ICONS.shuttle} Cầu: ${vnd(b.shuttle)}</span>` : ""}
            ${b.parking ? `<span class="mb-chip chip-parking">${ICONS.parking} Xe: ${vnd(b.parking)}</span>` : ""}
            ${b.snack ? `<span class="mb-chip chip-snack">${ICONS.snack} Bánh: ${vnd(b.snack)}</span>` : ""}
            ${(b.drink + b.other) ? `<span class="mb-chip chip-drink">${ICONS.drink} Nước: ${vnd(b.drink + b.other)}</span>` : ""}
          </div>
          <div class="mb-card-foot">
            <div class="mb-foot-item">
              <span class="muted small">Thực tiêu:</span>
              <strong>${vnd(r.consumed)}</strong>
            </div>
            <div class="mb-foot-item">
              <span class="muted small">Đã ứng chi:</span>
              <strong>${vnd(r.paid)}</strong>
            </div>
            <div class="mb-foot-item">
              <span class="muted small">Cân đối:</span>
              <strong class="${netCls}">${netPrefix}${vnd(r.net)}</strong>
              ${netOriginHtml(r)}
            </div>
          </div>
        </div>
      `;
    })
    .join("");
}

window.openCoupleLinkModal = function (memberId) {
  if (!state.current) return;
  const member = state.current.participants.find((p) => p.id === memberId);
  if (!member) return;
  document.getElementById("couple-link-member-id").value = memberId;
  document.getElementById("couple-link-desc").textContent = `Thiết lập người trả chung tiền cho "${member.name}" trong buổi này:`;
  const select = document.getElementById("select-couple-payer");
  const currentPayerId = member.payer_member_id;
  select.innerHTML = `
    <option value="">-- Tự thanh toán riêng (Không ghép cặp) --</option>
    ${state.current.participants
      .filter((p) => p.id !== memberId)
      .map((p) => `<option value="${p.id}" ${currentPayerId === p.id ? "selected" : ""}>🔗 ${escapeHtml(p.name)} trả chung</option>`)
      .join("")}
  `;
  openModal("modal-couple-link");
};

// ---------- Rendering: History & Members ----------

function renderHistory() {
  renderRecapCard();
  const container = document.getElementById("history-list");
  // No session yet: the empty card above says so and has the one create button.
  document.getElementById("history-content-box")?.classList.toggle("hidden", Boolean(state.group) && !state.sessions.length);
  renderSessionChrome();
  if (!state.sessions.length) {
    container.innerHTML = `<p class="muted small">Chưa có lịch sử buổi đánh nào.</p>`;
    return;
  }
  container.innerHTML = state.sessions
    .map((s) => {
      const done = s.status === "settled";
      return `
        <div class="history-card" onclick="openSession(${s.id})">
          <div class="history-main">
            <div class="badge-row">
              <span class="badge ${done ? "badge-settled" : "badge-open"}">${
        done ? "Hoàn tất" : `${s.paid_transfers}/${s.total_transfers} đã trả`
      }</span>
              <span class="badge badge-neutral">${escapeHtml(s.played_at)}</span>
              <span class="badge badge-neutral">${s.participant_count} người</span>
              ${Number(s.is_template) === 1 ? `<span class="badge badge-template">Mẫu mặc định</span>` : ""}
            </div>
            <div class="history-title-row">
              <strong class="history-title">${escapeHtml(s.title)}</strong>
              <strong class="history-amount">${vnd(s.total_spent)}</strong>
            </div>
          </div>
          <div class="history-actions" onclick="event.stopPropagation()">
            <button class="btn btn-secondary btn-xs" onclick="cloneSessionFrom(${s.id})">Giống buổi này</button>
            <button class="btn btn-secondary btn-xs owner-only" onclick="toggleSessionTemplate(${s.id}, ${Number(s.is_template) === 1 ? "false" : "true"})">${Number(s.is_template) === 1 ? "Bỏ mẫu" : "Đặt làm mẫu"}</button>
            <button class="btn btn-danger btn-xs" onclick="deleteSession(${s.id})">Xóa</button>
          </div>
        </div>
      `;
    })
    .join("");
}

function memberCardHtml(m, hidden) {
  const bankStr = m.bank_id && m.account_no
    ? `${m.bank_id} · ${m.account_no}${m.account_name ? ` (${m.account_name})` : ""}`
    : "Chưa có STK";
  const initials = getInitials(m.name);
  const actions = hidden
    ? `<button class="btn btn-primary btn-sm owner-only" onclick="restoreMember(${m.id})">Hiện lại</button>`
    : `<button class="btn btn-secondary btn-sm btn-icon-action" onclick="openEditMember(${m.id})">${ICONS.edit} <span>Sửa</span></button>
       <button class="btn btn-danger btn-sm btn-icon-action owner-only" onclick="deleteMember(${m.id})">${ICONS.trash} <span>Ẩn</span></button>`;
  return `
    <div class="member-card ${hidden ? "is-hidden-member" : ""}">
      <div class="member-card-main">
        <div class="avatar-circle avatar-member" style="${getAvatarStyle(m.name, m.id)}">${initials}</div>
        <div class="member-card-text">
          <div class="member-title-row">
            <div class="member-name-wrap">
              <strong class="member-name">${escapeHtml(m.name)}</strong>
              ${hidden ? `<span class="badge badge-neutral">Đã ẩn</span>` : m.is_regular ? `<span class="badge badge-settled">Cố định</span>` : `<span class="badge badge-neutral">Vãng lai</span>`}
            </div>
            ${m.default_payer_name ? `<span class="badge badge-linked" title="Trả kèm cùng ${escapeHtml(m.default_payer_name)}">${ICONS.linked} Kèm ${escapeHtml(m.default_payer_name)}</span>` : ""}
          </div>
          <div class="member-bank-info" title="${escapeHtml(bankStr)}">${ICONS.bank} <span>${escapeHtml(bankStr)}</span></div>
        </div>
      </div>
      <div class="action-row">${actions}</div>
    </div>
  `;
}

function renderMembers() {
  renderGuestBookCard();
  renderPassesCard();
  if (state.group?.role === "owner" && passState.groupId !== state.group.id) loadPasses();
  renderCourtQueue();
  const container = document.getElementById("members-list");
  const hidden = state.hiddenMembers || [];
  if (!state.members.length && !hidden.length) {
    container.innerHTML = `
      <div class="empty-hint-card">
        <div class="empty-hint-icon">${ICONS.shuttle}</div>
        <p>Chưa có thành viên nào.</p>
        <small class="muted">Thêm danh sách thành viên của nhóm để tạo buổi đánh cực nhanh.</small>
      </div>`;
    return;
  }
  const activeHtml = state.members.length
    ? state.members.map((m) => memberCardHtml(m, false)).join("")
    : `<p class="muted small">Không còn thành viên đang hiện.</p>`;
  const hiddenHtml = hidden.length
    ? `<div class="hidden-members-block owner-only">
         <h3>Đã ẩn</h3>
         <p class="muted small">Những người này không hiện khi tạo buổi mới. Bấm Hiện lại để dùng tiếp. Buổi đánh cũ vẫn giữ tên họ.</p>
         ${hidden.map((m) => memberCardHtml(m, true)).join("")}
       </div>`
    : "";
  container.innerHTML = activeHtml + hiddenHtml;
}

function populateBankSelect() {
  renderCustomBankOptions();
}

window.setCustomBankValue = function (code) {
  const hidden = document.getElementById("input-member-bank");
  if (hidden) hidden.value = code || "";
  const b = BANKS.find((x) => x.code === code);
  const badge = document.getElementById("bank-badge-preview");
  const label = document.getElementById("bank-label-preview");
  const accInput = document.getElementById("input-member-accno");
  if (badge && label) {
    if (b && b.code) {
      badge.textContent = b.code;
      badge.className = "bank-trigger-badge active" + (b.code === "MOMO" ? " badge-momo" : "");
      label.textContent = b.label;
    } else {
      badge.innerHTML = iconImg("bank");
      badge.className = "bank-trigger-badge is-empty";
      label.textContent = "-- Chưa chọn ngân hàng --";
    }
  }
  if (accInput) {
    if (code === "MOMO") {
      accInput.placeholder = "VD: PSP2600711000000104 hoặc SĐT MoMo";
    } else if (code === "ZALOPAY" || code === "VTLMONEY") {
      accInput.placeholder = "VD: Số điện thoại ví hoặc số tài khoản";
    } else {
      accInput.placeholder = "VD: 190368686868";
    }
  }
  closeAllCustomSelects();
};

function renderCustomBankOptions(filterText = "") {
  const container = document.getElementById("custom-select-bank-options");
  if (!container) return;
  const currentVal = document.getElementById("input-member-bank")?.value || "";
  const query = filterText.toLowerCase().trim();

  const filtered = BANKS.filter((b) => {
    if (!query) return true;
    const matchCode = b.code && b.code.toLowerCase().includes(query);
    const matchLabel = b.label && b.label.toLowerCase().includes(query);
    const matchKeywords = b.keywords && b.keywords.toLowerCase().includes(query);
    return matchCode || matchLabel || matchKeywords;
  });

  if (filtered.length === 0) {
    container.innerHTML = `<div class="custom-select-empty">Không tìm thấy ngân hàng "${escapeHtml(filterText)}"</div>`;
    return;
  }

  container.innerHTML = filtered
    .map((b) => {
      const isSelected = b.code === currentVal;
      const isMoMo = b.code === "MOMO";
      return `
        <div class="custom-select-option ${isSelected ? "selected" : ""}" onclick="setCustomBankValue('${b.code}')">
          <div class="option-left">
            <span class="bank-option-badge ${isMoMo ? "badge-momo" : ""}">${b.code || "✕"}</span>
            <span class="option-name">${escapeHtml(b.label)}</span>
          </div>
          ${isSelected ? `<span class="option-check">${ICONS.check}</span>` : ""}
        </div>
      `;
    })
    .join("");
}

// ---------- Session Modal ----------

function todaySessionTitle() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  const today = local.toISOString().slice(0, 10);
  return { today, title: `Cầu lông ${today.split("-").reverse().join("/")}` };
}

function applyBlankSessionDefaults() {
  document.getElementById("input-session-parking").value = 5000;
  document.getElementById("input-session-guest-fee").value = "";
  document.getElementById("input-session-guest-fee-female").value = "";
  document.getElementById("input-session-notes").value = "";
  state.sessionParticipantIds = new Set(state.members.filter((m) => m.is_regular).map((m) => m.id));
  state.sessionCouplePairs = new Map();
  state.members.forEach((m) => {
    if (m.default_payer_id && state.sessionParticipantIds.has(m.id) && state.sessionParticipantIds.has(m.default_payer_id)) {
      state.sessionCouplePairs.set(m.id, m.default_payer_id);
    }
  });
}

function applyTemplateSource(full) {
  const activeIds = new Set(state.members.map((m) => m.id));
  state.sessionParticipantIds = new Set(full.participants.map((p) => p.id).filter((id) => activeIds.has(id)));
  state.sessionCouplePairs = new Map();
  full.participants.forEach((p) => {
    if (
      p.payer_member_id &&
      p.payer_member_id !== p.id &&
      state.sessionParticipantIds.has(p.id) &&
      state.sessionParticipantIds.has(p.payer_member_id)
    ) {
      state.sessionCouplePairs.set(p.id, p.payer_member_id);
    }
  });
  document.getElementById("input-session-parking").value = moneyOrFallback(full.session.parking_fee, 5000);
  document.getElementById("input-session-guest-fee").value = Number(full.session.guest_fee) > 0 ? full.session.guest_fee : "";
  document.getElementById("input-session-guest-fee-female").value =
    Number(full.session.guest_fee_female) > 0 ? full.session.guest_fee_female : "";
  document.getElementById("input-session-notes").value = full.session.notes || "";
}

function showTemplateChoice(full) {
  const box = document.getElementById("session-template-box");
  const checkbox = document.getElementById("input-use-template");
  if (!full) {
    box.classList.add("hidden");
    checkbox.checked = false;
    document.getElementById("session-template-id").value = "";
    state.templateSource = null;
    return;
  }
  state.templateSource = full;
  box.classList.remove("hidden");
  document.getElementById("session-template-id").value = full.session.id;
  checkbox.checked = true;
  const count = full.expenses.length;
  document.getElementById("template-box-label").textContent = `Chép form từ “${full.session.title}”`;
  document.getElementById("template-box-help").textContent =
    `Giữ người chơi, ghép cặp và ${count} khoản chi kèm số tiền hiện tại. Bỏ tick người không đi hôm nay. Sau khi tạo, chỉ sửa số tiền nào đổi hoặc thêm khoản mới.`;
}

async function openNewSessionModal(sourceSessionId) {
  document.getElementById("modal-session-title").textContent = "Tạo buổi đánh mới";
  document.getElementById("session-edit-id").value = "";
  const { today, title } = todaySessionTitle();
  document.getElementById("input-session-date").value = today;
  document.getElementById("input-session-title").value = title;
  document.getElementById("input-session-start").value = "";
  document.getElementById("input-session-end").value = "";

  let source = null;
  try {
    if (sourceSessionId) {
      source = await api(`/api/sessions/${sourceSessionId}`);
    } else {
      const marked = state.sessions.find((s) => Number(s.is_template) === 1);
      if (marked) source = await api(`/api/sessions/${marked.id}`);
    }
  } catch (err) {
    showToast(err.message);
    source = null;
  }

  showTemplateChoice(source);
  if (source) applyTemplateSource(source);
  else applyBlankSessionDefaults();
  const kxTitle = khaiXuanTitleSuggestion();
  if (kxTitle) document.getElementById("input-session-title").value = kxTitle;
  renderSessionOccasionHint();

  renderSessionParticipantChips();
  renderSessionCouplePairs();
  openModal("modal-session");
}

window.cloneSessionFrom = function (sessionId) {
  openNewSessionModal(sessionId);
};

window.toggleSessionTemplate = async function (sessionId, makeTemplate) {
  try {
    await api(`/api/sessions/${sessionId}/template`, {
      method: "PUT",
      body: JSON.stringify({ is_template: Boolean(makeTemplate) }),
    });
    await loadSessions();
    if (state.current) {
      const fresh = state.sessions.find((s) => s.id === state.current.session.id);
      if (fresh) state.current.session.is_template = fresh.is_template;
      renderCurrentSession();
    }
    showToast(makeTemplate ? "Đã bật: Buổi này là mẫu mặc định cho các buổi mới." : "Đã tắt mẫu mặc định.");
  } catch (err) {
    showToast(err.message);
  }
};

function openEditSessionModal() {
  if (!state.current) return;
  const { session, participants } = state.current;
  document.getElementById("modal-session-title").textContent = "Sửa thông tin buổi đánh";
  document.getElementById("session-edit-id").value = session.id;
  document.getElementById("session-template-box").classList.add("hidden");
  document.getElementById("input-use-template").checked = false;
  document.getElementById("session-template-id").value = "";
  document.getElementById("input-session-title").value = session.title;
  document.getElementById("input-session-date").value = session.played_at;
  document.getElementById("input-session-start").value = session.start_time || "";
  document.getElementById("input-session-end").value = session.end_time || "";
  renderSessionOccasionHint();
  document.getElementById("input-session-parking").value = session.parking_fee;
  document.getElementById("input-session-guest-fee").value = Number(session.guest_fee) > 0 ? session.guest_fee : "";
  document.getElementById("input-session-guest-fee-female").value =
    Number(session.guest_fee_female) > 0 ? session.guest_fee_female : "";
  document.getElementById("input-session-notes").value = session.notes || "";

  state.sessionParticipantIds = new Set(participants.map((p) => p.id));
  state.sessionCouplePairs = new Map();
  participants.forEach((p) => {
    if (p.payer_member_id && p.payer_member_id !== p.id) {
      state.sessionCouplePairs.set(p.id, p.payer_member_id);
    }
  });

  renderSessionParticipantChips();
  renderSessionCouplePairs();
  openModal("modal-session");
}

function renderSessionParticipantChips() {
  const wrap = document.getElementById("session-participants-chips");
  if (!state.members.length) {
    wrap.innerHTML = `<span class="muted small">Chưa có thành viên nào. Hãy thêm nhanh tên thành viên ở ô bên dưới!</span>`;
    return;
  }
  const guests = sessionFormGuestIds();
  wrap.innerHTML = state.members
    .map((m) => {
      const sel = state.sessionParticipantIds.has(m.id);
      const guestTag = guests.has(m.id) ? `<small class="chip-guest-tag">khách</small>` : "";
      return `<button type="button" class="chip ${sel ? "selected" : ""}" onclick="toggleSessionParticipant(${m.id})">${escapeHtml(
        m.name
      )}${guestTag}</button>`;
    })
    .join("");
  renderGuestFeeHint();
}

// Who counts as a drop-in in the session form: people already in the session keep the
// label they had when they joined (the server stores it); everyone else uses "Vãng lai".
function sessionFormGuestIds() {
  const editId = Number(document.getElementById("session-edit-id")?.value || 0);
  const frozen = new Map();
  if (editId && state.current && state.current.session.id === editId) {
    state.current.participants.forEach((p) => frozen.set(p.id, Boolean(p.is_guest)));
  }
  const out = new Set();
  state.members.forEach((m) => {
    const guest = frozen.has(m.id) ? frozen.get(m.id) : !m.is_regular;
    if (guest) out.add(m.id);
  });
  return out;
}

function renderGuestFeeHint() {
  const hint = document.getElementById("guest-fee-hint");
  if (!hint) return;
  const guests = sessionFormGuestIds();
  const picked = state.members.filter((m) => guests.has(m.id) && state.sessionParticipantIds.has(m.id));
  const fee = readMoneyInput("input-session-guest-fee", 0);
  const feeF = readMoneyInput("input-session-guest-fee-female", 0);
  if (!picked.length) {
    hint.textContent = "Chưa có khách vãng lai trong buổi. Khách là người được đánh dấu \"Vãng lai\" khi thêm thành viên.";
    return;
  }
  const priceOf = (m) => (feeF > 0 && m.gender === "f" ? feeF : fee);
  const names = picked.map((m) => `${m.name}${priceOf(m) ? ` ${vndShort(priceOf(m))}` : ""}`).join(", ");
  const unknown = feeF > 0 ? picked.filter((m) => !m.gender).length : 0;
  hint.textContent =
    fee || feeF
      ? `${picked.length} khách: ${names}. Thành viên cố định chia phần còn lại; khách trả dư thì phần dư về thành viên cố định (hoặc người trả tiền sân nếu buổi toàn khách).` +
        (unknown ? ` ${unknown} khách chưa ghi giới tính, đang tính giá nam — sửa ở thẻ thành viên.` : "")
      : `${picked.length} khách (${names}) đang chia đều như mọi người. Nhập giá nếu nhóm thu khách giá cố định.`;
}

window.toggleSessionParticipant = function (id) {
  if (state.sessionParticipantIds.has(id)) {
    state.sessionParticipantIds.delete(id);
    state.sessionCouplePairs.delete(id);
    for (const [mid, pid] of state.sessionCouplePairs.entries()) {
      if (pid === id) state.sessionCouplePairs.delete(mid);
    }
  } else {
    state.sessionParticipantIds.add(id);
    const m = state.members.find((x) => x.id === id);
    if (m && m.default_payer_id && state.sessionParticipantIds.has(m.default_payer_id)) {
      state.sessionCouplePairs.set(id, m.default_payer_id);
    }
  }
  renderSessionParticipantChips();
  renderSessionCouplePairs();
};

function renderSessionCouplePairs() {
  const wrap = document.getElementById("session-couple-pairs-list");
  if (!wrap) return;
  const pairs = Array.from(state.sessionCouplePairs.entries());
  if (!pairs.length) {
    wrap.innerHTML = `<span class="muted small">Chưa ghép ai. Bấm <strong>+ Thêm ghép cặp</strong> nếu có người trả chung tiền (bạn bè, cặp đôi, đi chung xe).</span>`;
    return;
  }
  wrap.innerHTML = pairs
    .map(([memberId, payerId]) => {
      const mName = state.members.find((m) => m.id === memberId)?.name || `TV #${memberId}`;
      const pName = state.members.find((m) => m.id === payerId)?.name || `TV #${payerId}`;
      return `
        <div class="couple-pair-item">
          <div class="couple-pair-names">
            <span class="couple-tag">${ICONS.linked} ${escapeHtml(mName)}</span>
            <span class="muted small">được</span>
            <span class="couple-tag-payer">${escapeHtml(pName)}</span>
            <span class="muted small">trả chung</span>
          </div>
          <button type="button" class="btn btn-ghost btn-xs text-danger" onclick="removeSessionCouplePair(${memberId})">✕ Bỏ</button>
        </div>
      `;
    })
    .join("");
}

window.removeSessionCouplePair = function (memberId) {
  state.sessionCouplePairs.delete(memberId);
  renderSessionCouplePairs();
};

function showAddCouplePairRow() {
  const wrap = document.getElementById("session-couple-pairs-list");
  if (!wrap) return;
  const selected = state.members.filter((m) => state.sessionParticipantIds.has(m.id));
  if (selected.length < 2) {
    showToast("Cần ít nhất 2 thành viên tham gia để ghép cặp.");
    return;
  }
  if (document.getElementById("couple-select-member")) return;

  const availableMembers = selected.filter((m) => !state.sessionCouplePairs.has(m.id));
  if (!availableMembers.length) {
    showToast("Tất cả thành viên tham gia đã được ghép cặp.");
    return;
  }

  const row = document.createElement("div");
  row.className = "couple-pair-edit-row";
  row.innerHTML = `
    <select id="couple-select-member" class="form-select-sm">
      <option value="">-- Người được trả thay --</option>
      ${availableMembers.map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`).join("")}
    </select>
    <span class="muted small">được</span>
    <select id="couple-select-payer" class="form-select-sm">
      <option value="">-- Người trả chung --</option>
      ${selected.map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`).join("")}
    </select>
    <button type="button" class="btn btn-primary btn-xs" id="btn-confirm-couple-pair">✓ Ghép</button>
    <button type="button" class="btn btn-secondary btn-xs" id="btn-cancel-couple-pair">✕</button>
  `;
  wrap.appendChild(row);

  row.querySelector("#btn-confirm-couple-pair").onclick = () => {
    const mId = Number(row.querySelector("#couple-select-member").value);
    const pId = Number(row.querySelector("#couple-select-payer").value);
    if (!mId || !pId) {
      showToast("Vui lòng chọn cả 2 người trong cặp.");
      return;
    }
    if (mId === pId) {
      showToast("Người trả chung phải khác người được trả.");
      return;
    }
    state.sessionCouplePairs.set(mId, pId);
    renderSessionCouplePairs();
  };

  row.querySelector("#btn-cancel-couple-pair").onclick = () => {
    renderSessionCouplePairs();
  };
}

async function submitSessionForm(e) {
  e.preventDefault();
  const editId = document.getElementById("session-edit-id").value;
  const payload = {
    title: document.getElementById("input-session-title").value.trim(),
    played_at: document.getElementById("input-session-date").value,
    parking_fee: readMoneyInput("input-session-parking", 5000),
    guest_fee: readMoneyInput("input-session-guest-fee", 0),
    guest_fee_female: readMoneyInput("input-session-guest-fee-female", 0),
    notes: document.getElementById("input-session-notes").value.trim(),
    start_time: document.getElementById("input-session-start").value || "",
    end_time: document.getElementById("input-session-end").value || "",
    participant_ids: Array.from(state.sessionParticipantIds),
    participant_payers: Object.fromEntries(state.sessionCouplePairs),
  };
  const sessionPayload = editId ? withSessionStamp(payload) : payload;
  if (!editId) {
    const useTemplate = document.getElementById("input-use-template").checked;
    const templateId = Number(document.getElementById("session-template-id").value);
    payload.template_session_id = useTemplate && templateId ? templateId : null;
  }
  if (payload.participant_ids.length === 0) {
    showToast("Hãy chọn ít nhất 1 thành viên tham gia buổi đánh.");
    return;
  }
  try {
    const res = editId
      ? await api(`/api/sessions/${editId}`, { method: "PUT", body: JSON.stringify(sessionPayload) })
      : await api("/api/sessions", { method: "POST", body: JSON.stringify(payload) });
    state.current = res;
    closeModal("modal-session");
    await loadSessions();
    renderCurrentSession();
    switchTab("session");
    const copied = !editId && payload.template_session_id;
    showToast(editId ? "Đã cập nhật buổi đánh." : copied ? "Đã tạo buổi mới từ mẫu. Sửa số tiền nào đổi, hoặc thêm khoản mới." : "Đã tạo buổi đánh mới.");
  } catch (err) {
    showToast(err.message);
  }
}

window.deleteSession = async function (id) {
  if (!confirm("Bạn chắc chắn muốn xóa buổi đánh này?")) return;
  try {
    const stamp = state.current && state.current.session.id === id ? sessionStamp() : "";
    const query = stamp ? `?base_updated_at=${encodeURIComponent(stamp)}` : "";
    await api(`/api/sessions/${id}${query}`, { method: "DELETE" });
    if (state.current && state.current.session.id === id) {
      state.current = null;
    }
    await loadSessions();
    if (!state.current && state.sessions.length > 0) {
      await openSession(state.sessions[0].id);
    } else {
      renderCurrentSession();
    }
    showToast("Đã xóa buổi đánh.");
  } catch (err) {
    showToast(err.message);
  }
};

// ---------- Expense Modal ----------

function sessionParticipantIdSet() {
  return new Set((state.current?.participants || []).map((p) => p.id));
}

function filterToSessionParticipants(ids, validSet = sessionParticipantIdSet()) {
  return Array.from(ids || []).filter((id) => validSet.has(id));
}

function itemCalcDisplay(item, validSet = sessionParticipantIdSet()) {
  const amt = Number(item.amount) || 0;
  const cnt = filterToSessionParticipants(item.participant_ids, validSet).length;
  const sub = cnt === 0 ? 0 : item.pricing_mode === "per_person" ? amt * cnt : amt;
  const text =
    cnt === 0
      ? "Chưa chọn người"
      : item.pricing_mode === "per_person"
      ? `${vnd(amt)}/người × ${cnt} người = ${vnd(sub)}`
      : `Chia đều ${vnd(amt)} / ${cnt} người ≈ ${vnd(Math.round(amt / cnt))}/người`;
  return { cnt, sub, text };
}

function populatePayerSelect(selectedId = null) {
  const sel = document.getElementById("input-expense-payer");
  const participants = state.current ? state.current.participants : [];
  sel.innerHTML = participants
    .map(
      (p) =>
        `<option value="${p.id}" ${Number(selectedId) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`
    )
    .join("");
}

function openQuickExpense(category) {
  if (!state.current) return;
  const meta = CAT_META[category] || CAT_META.other;
  const participants = state.current.participants;
  const allIds = participants.map((p) => p.id);

  document.getElementById("modal-expense-title").innerHTML = `${meta.iconSvg} <span>Thêm ${escapeHtml(meta.label)}</span>`;
  document.getElementById("expense-edit-id").value = "";
  document.getElementById("expense-category").value = category;
  document.getElementById("expense-split-type").value = meta.defaultSplit;
  document.getElementById("input-expense-title").value = meta.label;
  populatePayerSelect(participants[0]?.id);

  configureExpenseModalBlocks(meta.defaultSplit);

  if (meta.defaultSplit === "equal_split") {
    document.getElementById("input-expense-total").value = "";
    state.expenseDraft.equalIds = new Set(allIds);
    renderEqualChips();
  } else if (meta.defaultSplit === "parking") {
    document.querySelector('input[name="parking_mode"][value="separate_payer"]').checked = true;
    document.getElementById("input-parking-unit").value = moneyOrFallback(state.current.session.parking_fee, 5000);
    state.expenseDraft.parkingIds = new Set(allIds);
    updateParkingModeVisibility();
    renderParkingChips();
  } else if (meta.defaultSplit === "itemized") {
    state.expenseDraft.items = [
      {
        item_name: category === "snack" ? "Bánh loại 1" : "Cà phê / Nước",
        amount: "",
        pricing_mode: "per_person",
        participant_ids: new Set(),
      },
    ];
    renderItemizedRows();
  }

  openModal("modal-expense");
}

window.openEditExpense = function (expenseId) {
  if (!state.current) return;
  const exp = state.current.expenses.find((e) => e.id === expenseId);
  if (!exp) return;

  const meta = CAT_META[exp.category] || CAT_META.other;
  document.getElementById("modal-expense-title").innerHTML = `${meta.iconSvg} <span>Sửa ${escapeHtml(exp.title)}</span>`;
  document.getElementById("expense-edit-id").value = exp.id;
  document.getElementById("expense-category").value = exp.category;
  document.getElementById("expense-split-type").value = exp.split_type;
  document.getElementById("input-expense-title").value = exp.title;
  populatePayerSelect(exp.payer_id);

  configureExpenseModalBlocks(exp.split_type);
  const sessionPids = sessionParticipantIdSet();

  if (exp.split_type === "equal_split") {
    document.getElementById("input-expense-total").value = exp.total_amount;
    state.expenseDraft.equalIds = new Set(filterToSessionParticipants(exp.participant_ids, sessionPids));
    renderEqualChips();
  } else if (exp.split_type === "parking") {
    const mode = exp.parking_mode || "separate_payer";
    document.querySelector(`input[name="parking_mode"][value="${mode}"]`).checked = true;
    document.getElementById("input-parking-unit").value = moneyOrFallback(exp.unit_fee, 5000);
    state.expenseDraft.parkingIds = new Set(filterToSessionParticipants(exp.participant_ids, sessionPids));
    updateParkingModeVisibility();
    renderParkingChips();
  } else if (exp.split_type === "itemized") {
    state.expenseDraft.items = (exp.items || []).map((it) => ({
      item_name: it.item_name,
      amount: it.amount,
      pricing_mode: it.pricing_mode || "per_person",
      participant_ids: new Set(filterToSessionParticipants(it.participant_ids, sessionPids)),
    }));
    if (state.expenseDraft.items.length === 0) {
      state.expenseDraft.items.push({
        item_name: "",
        amount: "",
        pricing_mode: "per_person",
        participant_ids: new Set(),
      });
    }
    renderItemizedRows();
  }

  openModal("modal-expense");
};

function configureExpenseModalBlocks(splitType) {
  document.getElementById("block-equal-split").classList.toggle("hidden", splitType !== "equal_split");
  document.getElementById("block-parking").classList.toggle("hidden", splitType !== "parking");
  document.getElementById("block-itemized").classList.toggle("hidden", splitType !== "itemized");
  document.getElementById("group-expense-payer").classList.remove("hidden");
}

function updateParkingModeVisibility() {
  const mode = document.querySelector('input[name="parking_mode"]:checked')?.value;
  document
    .getElementById("group-expense-payer")
    .classList.toggle("hidden", mode === "included_in_court");
  updateParkingPreview();
}

function updateParkingPreview() {
  const raw = document.getElementById("input-parking-unit").value;
  const unit = String(raw).trim() === "" ? 5000 : Math.max(0, Math.round(Number(raw)) || 0);
  const count = filterToSessionParticipants(state.expenseDraft.parkingIds).length;
  const mode = document.querySelector('input[name="parking_mode"]:checked')?.value;
  const total = unit * count;
  const el = document.getElementById("parking-preview");
  el.textContent =
    mode === "included_in_court"
      ? `Tổng tách từ hóa đơn sân: ${vnd(unit)} × ${count} người = ${vnd(total)}`
      : `Tổng người trả hộ đã ứng: ${vnd(unit)} × ${count} người = ${vnd(total)}`;
}

function renderEqualChips() {
  const wrap = document.getElementById("equal-participants-chips");
  const participants = state.current?.participants || [];
  wrap.innerHTML = participants
    .map((p) => {
      const sel = state.expenseDraft.equalIds.has(p.id);
      return `<button type="button" class="chip ${sel ? "selected" : ""}" onclick="toggleEqualChip(${p.id})">${escapeHtml(
        p.name
      )}</button>`;
    })
    .join("");
}

window.toggleEqualChip = function (id) {
  if (state.expenseDraft.equalIds.has(id)) state.expenseDraft.equalIds.delete(id);
  else state.expenseDraft.equalIds.add(id);
  renderEqualChips();
};

function renderParkingChips() {
  const wrap = document.getElementById("parking-participants-chips");
  const participants = state.current?.participants || [];
  wrap.innerHTML = participants
    .map((p) => {
      const sel = state.expenseDraft.parkingIds.has(p.id);
      return `<button type="button" class="chip ${sel ? "selected" : ""}" onclick="toggleParkingChip(${p.id})">${escapeHtml(
        p.name
      )}</button>`;
    })
    .join("");
  updateParkingPreview();
}

window.toggleParkingChip = function (id) {
  if (state.expenseDraft.parkingIds.has(id)) state.expenseDraft.parkingIds.delete(id);
  else state.expenseDraft.parkingIds.add(id);
  renderParkingChips();
};

// ----- Đợt 8.2 Món lưu sẵn giá: tap a chip, pick who had it -----
const itemPresetState = { groupId: null, items: [], loading: null };

async function loadItemPresets(force = false) {
  if (!state.group) return [];
  if (!force && itemPresetState.groupId === state.group.id) return itemPresetState.items;
  const groupId = state.group.id;
  try {
    const data = await api("/api/item-presets");
    if (state.group && state.group.id === groupId) {
      itemPresetState.groupId = groupId;
      itemPresetState.items = data.items || [];
    }
  } catch (_) {}
  return itemPresetState.items;
}

function renderItemPresets() {
  const box = document.getElementById("item-presets");
  if (!box) return;
  const items = itemPresetState.groupId === state.group?.id ? itemPresetState.items : [];
  const owner = state.group?.role === "owner";
  if (!items.length && !owner) {
    box.innerHTML = "";
    return;
  }
  box.innerHTML = items.length
    ? `<span class="item-presets-label">Món hay dùng:</span>${items
        .map(
          (p) => `<span class="item-preset">
            <button type="button" class="chip" data-item-preset="${Number(p.id)}">+ ${escapeHtml(p.name)} · ${vndShort(p.amount)}${
            p.pricing_mode === "split_total" ? " (chia)" : ""
          }</button>${owner ? `<button type="button" class="item-preset-x" data-item-preset-del="${Number(p.id)}" aria-label="Bỏ ${escapeHtml(p.name)} khỏi món hay dùng">&times;</button>` : ""}
          </span>`
        )
        .join("")}`
    : `<span class="muted small">Mẹo: điền 1 món rồi bấm ☆ để lưu giá, lần sau chỉ cần chạm.</span>`;
}

function addPresetRow(id) {
  const p = itemPresetState.items.find((x) => Number(x.id) === Number(id));
  if (!p) return;
  // A row with no price and nobody ticked yet (even the default name) is free to take.
  const empty = state.expenseDraft.items.findIndex((it) => !it.amount && !it.participant_ids.size);
  const row = { item_name: p.name, amount: Number(p.amount), pricing_mode: p.pricing_mode || "per_person", participant_ids: new Set() };
  if (empty >= 0) state.expenseDraft.items[empty] = row;
  else state.expenseDraft.items.push(row);
  renderItemizedRows();
  showToast(`Đã thêm ${p.name} — chạm tên người dùng món này`);
}

async function savePresetList(list, okText) {
  try {
    const data = await api("/api/item-presets", {
      method: "PUT",
      body: JSON.stringify({ items: list.map((p) => ({ name: p.name, amount: Number(p.amount) || 0, pricing_mode: p.pricing_mode || "per_person" })) }),
    });
    itemPresetState.groupId = state.group.id;
    itemPresetState.items = data.items || [];
    renderItemPresets();
    if (okText) showToast(okText);
  } catch (err) {
    showToast(err.message);
  }
}

window.saveItemAsPreset = function (idx) {
  const it = state.expenseDraft.items[idx];
  const name = String(it?.item_name || "").trim();
  if (!name || !(Number(it.amount) >= 0) || it.amount === "") return showToast("Điền tên món và giá trước nhé");
  const rest = itemPresetState.items.filter((p) => p.name.toLowerCase() !== name.toLowerCase());
  if (rest.length >= 20) return showToast("Đã đủ 20 món hay dùng — bỏ bớt 1 món trước");
  savePresetList([...rest, { name, amount: Number(it.amount), pricing_mode: it.pricing_mode }], `Đã lưu ${name} vào món hay dùng ☆`);
};

function bindItemPresetEvents() {
  const box = document.getElementById("item-presets");
  if (!box || box.dataset.bound) return;
  box.dataset.bound = "1";
  box.addEventListener("click", (e) => {
    const del = e.target.closest("[data-item-preset-del]");
    if (del) {
      const id = Number(del.dataset.itemPresetDel);
      return savePresetList(itemPresetState.items.filter((p) => Number(p.id) !== id), "Đã bỏ khỏi món hay dùng");
    }
    const add = e.target.closest("[data-item-preset]");
    if (add) addPresetRow(add.dataset.itemPreset);
  });
}

function renderItemizedRows() {
  bindItemPresetEvents();
  renderItemPresets();
  if (itemPresetState.groupId !== state.group?.id) loadItemPresets().then(renderItemPresets);
  const wrap = document.getElementById("itemized-rows");
  const participants = state.current?.participants || [];
  const sessionPids = sessionParticipantIdSet();
  let grandTotal = 0;

  wrap.innerHTML = state.expenseDraft.items
    .map((item, idx) => {
      const { sub, text: calcText } = itemCalcDisplay(item, sessionPids);
      grandTotal += sub;

      const chipsHtml = participants
        .map((p) => {
          const sel = item.participant_ids.has(p.id);
          return `<button type="button" class="chip ${sel ? "selected" : ""}" onclick="toggleItemChip(${idx}, ${p.id})">${escapeHtml(
            p.name
          )}</button>`;
        })
        .join("");

      return `
        <div class="item-row-card">
          <div class="item-row-top">
            <input type="text" value="${escapeHtml(item.item_name)}" placeholder="Tên món (VD: Bánh mì, Bạc xỉu)" oninput="updateItemField(${idx}, 'item_name', this.value)" />
            <input type="number" min="0" step="1000" value="${item.amount}" placeholder="Giá (VNĐ)" oninput="updateItemField(${idx}, 'amount', this.value)" />
            ${
              state.group?.role === "owner"
                ? `<button type="button" class="btn btn-ghost btn-sm item-save-preset" onclick="saveItemAsPreset(${idx})" title="Lưu giá món này để lần sau chỉ cần chạm" aria-label="Lưu vào món hay dùng">☆</button>`
                : ""
            }
            <button type="button" class="btn btn-danger btn-sm" onclick="removeItemRow(${idx})" title="Xóa dòng">&times;</button>
          </div>
          <div class="mode-toggle">
            <button type="button" class="mode-btn ${item.pricing_mode === "per_person" ? "active" : ""}" onclick="setItemMode(${idx}, 'per_person')">Đơn giá / người</button>
            <button type="button" class="mode-btn ${item.pricing_mode === "split_total" ? "active" : ""}" onclick="setItemMode(${idx}, 'split_total')">Chia đều tổng</button>
          </div>
          <div class="chip-container">${chipsHtml}</div>
          <div class="item-row-foot">
            <span>${calcText}</span>
            <strong>${vnd(sub)}</strong>
          </div>
        </div>
      `;
    })
    .join("");

  document.getElementById("itemized-grand-total").textContent = vnd(grandTotal);
}

window.updateItemField = function (idx, field, val) {
  state.expenseDraft.items[idx][field] = field === "amount" ? (val === "" ? "" : Number(val)) : val;
  if (field === "amount") {
    // Recompute totals smoothly without losing input focus
    const sessionPids = sessionParticipantIdSet();
    let grandTotal = 0;
    const cards = document.querySelectorAll(".item-row-card");
    state.expenseDraft.items.forEach((item, i) => {
      const { sub, text } = itemCalcDisplay(item, sessionPids);
      grandTotal += sub;
      const foot = cards[i]?.querySelector(".item-row-foot");
      if (foot) {
        foot.children[0].textContent = text;
        foot.children[1].textContent = vnd(sub);
      }
    });
    document.getElementById("itemized-grand-total").textContent = vnd(grandTotal);
  }
};

window.setItemMode = function (idx, mode) {
  state.expenseDraft.items[idx].pricing_mode = mode;
  renderItemizedRows();
};

window.toggleItemChip = function (idx, memberId) {
  const set = state.expenseDraft.items[idx].participant_ids;
  if (set.has(memberId)) set.delete(memberId);
  else set.add(memberId);
  renderItemizedRows();
};

window.removeItemRow = function (idx) {
  if (state.expenseDraft.items.length === 1) {
    state.expenseDraft.items[0] = {
      item_name: "",
      amount: "",
      pricing_mode: "per_person",
      participant_ids: new Set(),
    };
  } else {
    state.expenseDraft.items.splice(idx, 1);
  }
  renderItemizedRows();
};

async function submitExpenseForm(e) {
  e.preventDefault();
  if (!state.current) return;

  const editId = document.getElementById("expense-edit-id").value;
  const category = document.getElementById("expense-category").value;
  const splitType = document.getElementById("expense-split-type").value;
  const title = document.getElementById("input-expense-title").value.trim();
  const payerVal = document.getElementById("input-expense-payer").value;
  let payerId = payerVal ? Number(payerVal) : null;

  const payload = {
    category,
    title,
    split_type: splitType,
    payer_id: payerId,
    total_amount: 0,
    parking_mode: null,
    unit_fee: 5000,
    participant_ids: [],
    items: [],
  };

  const sessionPids = sessionParticipantIdSet();

  if (splitType === "equal_split") {
    payload.total_amount = Number(document.getElementById("input-expense-total").value) || 0;
    payload.participant_ids = filterToSessionParticipants(state.expenseDraft.equalIds, sessionPids);
    if (payload.participant_ids.length === 0) {
      showToast("Hãy chọn ít nhất 1 người chia khoản này.");
      return;
    }
  } else if (splitType === "parking") {
    const mode = document.querySelector('input[name="parking_mode"]:checked')?.value || "separate_payer";
    payload.parking_mode = mode;
    payload.unit_fee = readMoneyInput("input-parking-unit", 5000);
    payload.participant_ids = filterToSessionParticipants(state.expenseDraft.parkingIds, sessionPids);
    if (mode === "included_in_court") {
      payload.payer_id = null;
    }
  } else if (splitType === "itemized") {
    payload.items = state.expenseDraft.items
      .map((it) => ({
        item_name: it.item_name.trim() || "Món",
        amount: Number(it.amount),
        pricing_mode: it.pricing_mode,
        participant_ids: filterToSessionParticipants(it.participant_ids, sessionPids),
      }))
      .filter((it) => it.amount > 0 && it.participant_ids.length > 0);
    if (payload.items.length === 0) {
      showToast("Hãy nhập giá và tích chọn người cho ít nhất 1 dòng món.");
      return;
    }
  }

  try {
    const sessionId = state.current.session.id;
    const stamped = withSessionStamp(payload);
    state.current = editId
      ? await api(`/api/expenses/${editId}`, { method: "PUT", body: JSON.stringify(stamped) })
      : await api(`/api/sessions/${sessionId}/expenses`, { method: "POST", body: JSON.stringify(stamped) });
    closeModal("modal-expense");
    renderCurrentSession();
    await loadSessions();
    showToast(editId ? "Đã cập nhật khoản chi." : "Đã thêm khoản chi.");
  } catch (err) {
    showToast(err.message);
  }
}

window.deleteExpense = async function (expenseId) {
  if (!confirm("Xóa khoản chi này?")) return;
  try {
    const stamp = sessionStamp();
    const query = stamp ? `?base_updated_at=${encodeURIComponent(stamp)}` : "";
    state.current = await api(`/api/expenses/${expenseId}${query}`, { method: "DELETE" });
    renderCurrentSession();
    await loadSessions();
    showToast("Đã xóa khoản chi.");
  } catch (err) {
    showToast(err.message);
  }
};

// ---------- Settlements, VietQR SVG & Copy Zalo ----------

// 8.1: someone paid the fund holder more or less than asked: the difference stays on their
// fund balance (credit for next time, or a negative balance) instead of small change.
function fundDifferenceHtml(s) {
  const f = fundData();
  if (s.is_paid || !f || !f.has_fund || !f.holder || Number(f.holder.member_id) !== Number(s.to_member_id)) return "";
  return `<details class="fund-diff">
    <summary>Nhận số khác?</summary>
    <div class="fund-diff-row">
      <input type="number" inputmode="numeric" min="0" step="1000" placeholder="${Number(s.amount)}" data-fund-diff-input="${s.id}" aria-label="Số tiền thủ quỹ đã nhận" />
      <button type="button" class="btn btn-secondary btn-xs" onclick="markPaidWithDifference(${s.id})">Đã nhận</button>
    </div>
    <small class="muted">Dư thì thành số dư quỹ của ${escapeHtml(s.from_name)} cho buổi sau, thiếu thì ghi âm quỹ — khỏi chuyển lại tiền lẻ.</small>
  </details>`;
}

window.markPaidWithDifference = async function (settlementId) {
  const input = document.querySelector(`[data-fund-diff-input="${settlementId}"]`);
  const received = Math.round(Number(input?.value));
  if (!input || !input.value || !Number.isFinite(received) || received < 0) return showToast("Nhập số tiền thủ quỹ đã nhận");
  try {
    state.current = await api(`/api/settlements/${settlementId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_paid: true, paid_at: new Date().toISOString(), received }),
    });
    renderCurrentSession();
    await loadSessions();
    await loadFund();
    showToast("Đã đánh dấu và ghi phần chênh vào quỹ ✓");
  } catch (err) {
    showToast(err.message);
  }
};

window.toggleSettlementPaid = async function (settlementId, isPaid) {
  try {
    const wasSettled = state.current?.session?.status === "settled";
    const clientTime = isPaid ? new Date().toISOString() : null;
    state.current = await api(`/api/settlements/${settlementId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_paid: isPaid, paid_at: clientTime }),
    });
    renderCurrentSession();
    await loadSessions();
    showToast(isPaid ? "Đã đánh dấu hoàn tất chuyển khoản." : "Đã bỏ đánh dấu chuyển khoản.");
    if (isPaid && !wasSettled && state.current?.session?.status === "settled" && !maybeShowSettleMoment() && !maybeOfferInstall())
      maybeShowTipNudge();
  } catch (err) {
    showToast(err.message);
  }
};

const VIETQR_BANK_CODES = {
  MOMO: "971025",
  ZALOPAY: "971101",
  VTLMONEY: "971005",
};

function buildVietQrUrl({ bankId, accountNo, accountName, amount, addInfo }) {
  const code = VIETQR_BANK_CODES[String(bankId || "").toUpperCase()] || bankId;
  const params = new URLSearchParams({
    amount: String(Math.max(0, Math.round(Number(amount) || 0))),
    addInfo: String(addInfo || ""),
    accountName: String(accountName || ""),
  });
  return `https://img.vietqr.io/image/${encodeURIComponent(code)}-${encodeURIComponent(
    accountNo
  )}-compact2.svg?${params.toString()}`;
}

window.openQrModal = function (settlementId) {
  if (!state.current) return;
  const s = state.current.settlements.find((x) => x.id === settlementId);
  if (!s) return;
  state.qrTarget = s;

  const sessDate = state.current.session.played_at.split("-").reverse().slice(0, 2).join("/");
  // Short note with the evening's code ("CL 1312 Thao"): fits every bank's note box.
  const addInfo = withPayCode(s.pay_code, removeVietnameseTones(`CL ${sessDate.replace("/", "")} ${s.from_name}`), 40);
  renderQrModal(s, addInfo, `${s.from_name} chuyển cho ${s.to_name}`);
};

// Shared by one session's transfer and by a person's total across sessions (s.debtIds).
function renderQrModal(s, addInfo, subtitle) {
  document.getElementById("qr-subtitle").textContent = subtitle;

  const wrap = document.getElementById("qr-image-wrap");
  // No account: text + bank offer do not fit the square QR box (it overflowed over the × button).
  wrap.classList.toggle("no-qr", !(s.to_bank_id && s.to_account_no));
  if (s.to_bank_id && s.to_account_no) {
    const qrUrl = buildVietQrUrl({
      bankId: s.to_bank_id,
      accountNo: s.to_account_no,
      accountName: s.to_account_name || removeVietnameseTones(s.to_name).toUpperCase(),
      amount: s.amount,
      addInfo,
    });
    wrap.innerHTML = `<img src="${qrUrl}" alt="Mã VietQR chuyển khoản" />`;
  } else {
    wrap.innerHTML = `<p class="muted small qr-no-account">Thành viên <strong>${escapeHtml(
      s.to_name
    )}</strong> chưa cập nhật ngân hàng & số tài khoản. Vào tab <strong>Nhóm</strong> để bổ sung và tự động hiện mã VietQR.</p>${bankOfferHtml(
      "qr"
    )}`;
  }

  document.getElementById("qr-details").innerHTML = `
    <div><span>Ngân hàng:</span><strong>${escapeHtml(s.to_bank_id || "Chưa có")}</strong></div>
    <div><span>Số tài khoản:</span><strong>${escapeHtml(s.to_account_no || "Chưa có")}</strong></div>
    <div><span>Chủ tài khoản:</span><strong>${escapeHtml(s.to_account_name || s.to_name)}</strong></div>
    <div><span>Số tiền:</span><strong style="color:var(--primary-dark);">${vnd(s.amount)}</strong></div>
    <div><span>Nội dung:</span><strong>${escapeHtml(addInfo)}</strong></div>
  `;

  const btnPaid = document.getElementById("btn-qr-mark-paid");
  btnPaid.textContent = s.is_paid ? `✓ Đã chuyển (${formatPaidTime(s.paid_at)})` : "✓ Đánh dấu đã chuyển";
  btnPaid.disabled = Boolean(s.is_paid);
  renderQrAutopay(s);
  renderQrQuick(s, addInfo);

  openModal("modal-qr");
  startQrWatch();
}

function copyZaloSummary() {
  if (!state.current) return;
  const { session, summary, settlements } = state.current;
  const c = summary.category_totals;

  const lines = [`🏸 SMASHPAY · TỔNG KẾT ${session.title.toUpperCase()} (${session.played_at})`];
  const greetingLine = document.getElementById("zalo-greeting-check")?.checked === false ? "" : zaloGreetingLine();
  if (greetingLine) lines.push(greetingLine);
  // Peak first, money after: the evening's best moments lead the message.
  const h = cachedSessionHighlights(session.id);
  const moments = sessionHighlightLines(h);
  if (moments.length) lines.push("", `✨ ${highlightsTitle(session).toUpperCase()}:`, ...moments, "");
  lines.push(`💰 Tổng chi: ${vnd(summary.total_spent)}`);

  const catParts = [];
  if (c.court) catParts.push(`Sân ${vnd(c.court)}`);
  if (c.shuttle) catParts.push(`Cầu ${vnd(c.shuttle)}`);
  if (c.parking) catParts.push(`Gửi xe ${vnd(c.parking)}`);
  if (c.snack) catParts.push(`Bánh ${vnd(c.snack)}`);
  if (c.drink) catParts.push(`Nước ${vnd(c.drink)}`);
  if (c.other) catParts.push(`Khác ${vnd(c.other)}`);
  if (catParts.length) lines.push(`📌 Chi tiết: ${catParts.join(" · ")}`);
  if (summary.guest_fee && summary.guest_fee.applied) {
    lines.push(`🎟️ Khách vãng lai: ${guestPriceText(summary.guest_fee)} (sân + cầu), cố định chia phần còn lại`);
  }

  const deposits = state.current?.prepayments || [];
  if (deposits.length) {
    lines.push("", "🎟️ ĐÃ CỌC TRƯỚC (đã trừ vào tiền chuyển):");
    deposits.forEach((p) => lines.push(`• ${p.from_name} → ${p.to_name}: ${vnd(p.amount)}`));
  }

  // Couple / joint payment notes
  const coupleNotes = [];
  summary.member_summaries.forEach((m) => {
    if (m.paid_by_name) {
      coupleNotes.push(`• ${m.name}: ${vnd(m.consumed)} (🔗 ${m.paid_by_name} trả chung)`);
    }
  });
  if (coupleNotes.length) {
    lines.push("", "🔗 THANH TOÁN CHUNG / TRẢ KÈM:");
    lines.push(...coupleNotes);
  }

  lines.push("", "💸 CHUYỂN KHOẢN TỐI ƯU:");
  const leftover = summary.member_summaries.filter((m) => Number(m.net));
  if (!settlements.length && leftover.length) {
    lines.push("• Còn số dư chưa có lệnh chuyển:");
    leftover.forEach((m) => lines.push(`  - ${m.name}: ${formatSigned(m.net)}`));
  } else if (!settlements.length) {
    lines.push("• Mọi người đã cân bằng 0đ.");
  } else {
    settlements.forEach((s) => {
      const tick = s.is_paid ? "✅" : "⏳";
      const bank = s.to_bank_id && s.to_account_no ? ` (${s.to_bank_id} ${s.to_account_no})` : "";
      const code = !s.is_paid && s.pay_code ? ` · ND: ${s.pay_code}` : "";
      lines.push(`${tick} ${s.from_name} → ${s.to_name}: ${vnd(s.amount)}${bank}${code}`);
    });
    if (settlements.some((s) => !s.is_paid && s.pay_code)) {
      lines.push("⚡ Ghi mã SP… (ND) ở đầu nội dung chuyển khoản — tiền về là app tự đánh dấu đã trả.");
    }
  }

  lines.push("");
  if (h?.next_signup) {
    lines.push(`📅 Buổi tới ${signupWhen(h.next_signup.starts_at)} — ghi tên giữ chỗ: ${signupLink(h.next_signup.token)}`);
  }
  const payLink = payLinks[session.id];
  if (payLink) lines.push(`👉 Mỗi bạn bấm vào, chọn tên mình để lấy mã QR: ${payLink}`);
  else lines.push(`🔗 Xem chi tiết & quét mã VietQR: ${window.location.href}`);

  const text = lines.join("\n");
  const btn = document.getElementById("btn-copy-zalo");
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(() => {
      showToast("Đã copy tin nhắn tổng kết gửi Zalo!");
      if (btn) animateCopyButtonSuccess(btn);
    }).catch(() => {
      prompt("Copy tin nhắn bên dưới:", text);
      if (btn) animateCopyButtonSuccess(btn);
    });
  } else {
    prompt("Copy tin nhắn bên dưới:", text);
    if (btn) animateCopyButtonSuccess(btn);
  }
}

// ---------- "Tối nay có gì" (evening highlights) ----------
// People remember an evening by its best moment and its end. The summary leads with the
// closest game, who won most, first-timers and thanks to whoever fronted the money, and
// ends with the link to sign up for next time. Fetched ahead so "Copy" needs no wait.

const HIGHLIGHTS_TTL_MS = 60000;
const highlightsState = { sessionId: 0, stamp: "", at: 0, data: null, loading: null };

function cachedSessionHighlights(sessionId) {
  return highlightsState.sessionId === sessionId ? highlightsState.data : null;
}

function prefetchSessionHighlights(session, force = false) {
  if (!state.group || !session?.id) return Promise.resolve(null);
  const fresh =
    highlightsState.sessionId === session.id &&
    highlightsState.stamp === String(session.updated_at || "") &&
    Date.now() - highlightsState.at < HIGHLIGHTS_TTL_MS;
  if (fresh && !force) return Promise.resolve(highlightsState.data);
  if (highlightsState.loading && highlightsState.loading.id === session.id && !force) return highlightsState.loading.promise;
  if (highlightsState.sessionId !== session.id) highlightsState.data = null;
  const promise = api(`/api/sessions/${session.id}/highlights`)
    .then((data) => {
      if (state.current?.session?.id !== session.id) return data;
      Object.assign(highlightsState, { sessionId: session.id, stamp: String(session.updated_at || ""), at: Date.now(), data });
      renderSessionHighlights();
      return data;
    })
    .catch(() => null)
    .finally(() => {
      if (highlightsState.loading?.promise === promise) highlightsState.loading = null;
    });
  highlightsState.loading = { id: session.id, promise };
  return promise;
}

function highlightsTitle(session) {
  return String(session?.played_at || "") === localIsoDate(new Date()) ? "Tối nay có gì" : "Buổi này có gì";
}

// Short lines, emoji first (used as-is in the Zalo text and the picture).
function sessionHighlightLines(h) {
  if (!h) return [];
  const lines = [];
  if (h.thriller) {
    const [a, b] = h.thriller.score;
    lines.push(`🔥 Trận kịch tính nhất: ${h.thriller.a_name} ${a}–${b} ${h.thriller.b_name}`);
  }
  const streak = h.best_streak;
  if (h.most_wins) {
    const same = streak && streak.member_id === h.most_wins.member_id;
    lines.push(`🏆 ${h.most_wins.name} thắng ${h.most_wins.wins}/${h.most_wins.played} trận${same ? ` · ${streak.best_streak} trận liền` : ""}`);
  }
  if (streak && (!h.most_wins || streak.member_id !== h.most_wins.member_id)) {
    lines.push(`⚡ ${streak.name} thắng ${streak.best_streak} trận liền`);
  }
  if (h.climber) lines.push(`📈 ${h.climber.name} tiến bộ +${h.climber.change} điểm`);
  if (h.newcomers?.length) {
    lines.push(`👋 Chào bạn mới ${h.newcomers.slice(0, 4).join(", ")}${h.newcomers.length > 4 ? "…" : ""}! Hẹn gặp lại buổi sau nhé`);
  }
  if (h.thanks?.length) {
    lines.push(`🙏 Cảm ơn ${h.thanks.map((t) => `${t.name} (${t.items.join(", ")})`).join(" và ")} đã ứng tiền`);
  }
  return lines.slice(0, 5);
}

function renderSessionHighlights() {
  const box = document.getElementById("session-highlights");
  if (!box) return;
  const id = state.current?.session?.id;
  const lines = id ? sessionHighlightLines(cachedSessionHighlights(id)) : [];
  box.classList.toggle("hidden", !lines.length);
  if (!lines.length) {
    box.innerHTML = "";
    return;
  }
  box.innerHTML = `
    <div class="session-highlights-head">
      ${iconImg("cup", "session-highlights-ico")}
      <div><strong>${highlightsTitle(state.current.session)}</strong><small>Có sẵn ở đầu ảnh và tin gửi Zalo</small></div>
    </div>
    <ul>${lines
      .map((line) => {
        const [emoji, ...rest] = line.split(" ");
        return `<li><span class="session-highlights-emoji" aria-hidden="true">${escapeHtml(emoji)}</span><span>${escapeHtml(rest.join(" "))}</span></li>`;
      })
      .join("")}</ul>`;
}

// ---------- Members Modal ----------

let isMemberAccNameManual = false;

function populateDefaultPayerSelect(currentMemberId, selectedPayerId) {
  const hidden = document.getElementById("input-member-default-payer");
  if (hidden) hidden.value = selectedPayerId ? String(selectedPayerId) : "";
  renderCustomPayerOptions(currentMemberId, selectedPayerId);
}

window.setCustomPayerValue = function (payerId, payerName = "") {
  const hidden = document.getElementById("input-member-default-payer");
  if (hidden) hidden.value = payerId ? String(payerId) : "";
  const badge = document.getElementById("payer-badge-preview");
  const label = document.getElementById("payer-label-preview");

  if (badge && label) {
    if (payerId && payerName) {
      badge.innerHTML = ICONS.linked;
      badge.className = "payer-trigger-badge active";
      label.textContent = `🔗 ${payerName} trả chung`;
    } else {
      badge.innerHTML = "•";
      badge.className = "payer-trigger-badge";
      label.textContent = "Tự thanh toán riêng (Không ghép)";
    }
  }
  closeAllCustomSelects();
};

function renderCustomPayerOptions(currentMemberId, selectedPayerId) {
  const container = document.getElementById("custom-select-payer-options");
  if (!container) return;

  const available = state.members.filter((m) => m.id !== currentMemberId);
  const selectedNum = selectedPayerId ? Number(selectedPayerId) : null;

  let html = `
    <div class="custom-select-option ${!selectedNum ? "selected" : ""}" onclick="setCustomPayerValue('', '')">
      <div class="option-left">
        <span class="payer-option-avatar none-avatar">•</span>
        <span class="option-name">Tự thanh toán riêng (Không ghép)</span>
      </div>
      ${!selectedNum ? `<span class="option-check">${ICONS.check}</span>` : ""}
    </div>
  `;

  html += available
    .map((m) => {
      const isSelected = selectedNum === m.id;
      return `
        <div class="custom-select-option ${isSelected ? "selected" : ""}" onclick="setCustomPayerValue(${m.id}, '${escapeHtml(m.name)}')">
          <div class="option-left">
            <span class="payer-option-avatar" style="${getAvatarStyle(m.name, m.id)}">${getInitials(m.name)}</span>
            <span class="option-name"><strong>${escapeHtml(m.name)}</strong> trả chung</span>
          </div>
          ${isSelected ? `<span class="option-check">${ICONS.check}</span>` : ""}
        </div>
      `;
    })
    .join("");

  container.innerHTML = html;

  if (selectedNum) {
    const m = state.members.find((x) => x.id === selectedNum);
    setCustomPayerValue(selectedNum, m ? m.name : `TV #${selectedNum}`);
  } else {
    setCustomPayerValue("", "");
  }
}

function openAddMemberModal() {
  document.getElementById("modal-member-title").textContent = "Thêm thành viên mới";
  document.getElementById("member-edit-id").value = "";
  document.getElementById("input-member-name").value = "";
  setCustomBankValue("");
  document.getElementById("input-member-accno").value = "";
  document.getElementById("input-member-accname").value = "";
  document.getElementById("input-member-regular").checked = true;
  setMemberGender("");
  isMemberAccNameManual = false;
  populateDefaultPayerSelect(0, null);
  updateMemberBankOffer();
  openModal("modal-member");
}

window.openEditMember = function (memberId) {
  const m = state.members.find((x) => x.id === memberId);
  if (!m) return;
  document.getElementById("modal-member-title").textContent = "Sửa thông tin thành viên";
  document.getElementById("member-edit-id").value = m.id;
  document.getElementById("input-member-name").value = m.name;
  setCustomBankValue(m.bank_id || "");
  document.getElementById("input-member-accno").value = m.account_no || "";
  document.getElementById("input-member-accname").value = toVietnameseUpperNoTones(m.account_name || "");
  document.getElementById("input-member-regular").checked = Boolean(m.is_regular);
  setMemberGender(m.gender || "");
  isMemberAccNameManual = Boolean(m.account_name);
  populateDefaultPayerSelect(m.id, m.default_payer_id);
  updateMemberBankOffer();
  openModal("modal-member");
};

function setMemberGender(value) {
  document.querySelectorAll("#member-gender-choice [data-gender]").forEach((btn) => {
    const on = btn.dataset.gender === value;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-checked", on ? "true" : "false");
  });
}

function memberFormGender() {
  return document.querySelector("#member-gender-choice .active")?.dataset.gender || "";
}

async function submitMemberForm(e) {
  e.preventDefault();
  const editId = document.getElementById("member-edit-id").value;
  const defPayerVal = document.getElementById("input-member-default-payer")?.value;
  const payload = {
    name: document.getElementById("input-member-name").value.trim(),
    bank_id: document.getElementById("input-member-bank").value,
    account_no: document.getElementById("input-member-accno").value.trim(),
    account_name: toVietnameseUpperNoTones(document.getElementById("input-member-accname").value).trim(),
    is_regular: document.getElementById("input-member-regular").checked,
    default_payer_id: defPayerVal ? Number(defPayerVal) : null,
    gender: memberFormGender(),
  };
  try {
    if (editId) {
      await api(`/api/members/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
    } else {
      await api("/api/members", { method: "POST", body: JSON.stringify(payload) });
    }
    closeModal("modal-member");
    await loadMembers();
    if (state.current) {
      await openSession(state.current.session.id);
    }
    showToast(editId ? "Đã cập nhật thành viên." : "Đã thêm thành viên.");
  } catch (err) {
    showToast(err.message);
  }
}

window.deleteMember = async function (memberId) {
  if (!confirm("Ẩn thành viên này khỏi danh sách? Họ nằm ở mục Đã ẩn và có thể hiện lại. Buổi đánh cũ vẫn giữ nguyên.")) return;
  try {
    await api(`/api/members/${memberId}`, { method: "DELETE" });
    await loadMembers();
    showToast("Đã ẩn thành viên.");
  } catch (err) {
    showToast(err.message);
  }
};

window.restoreMember = async function (memberId) {
  try {
    await api(`/api/members/${memberId}/restore`, { method: "POST", body: "{}" });
    await loadMembers();
    showToast("Đã hiện lại thành viên.");
  } catch (err) {
    showToast(err.message);
  }
};

// ---------- Event Binding ----------

function bindEvents() {
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      // Tapping Buổi chơi again while a session is open goes back to its home.
      if (btn.dataset.tab === "session" && currentActiveTab === "session" && navState.sessionView === "detail") showSessionHome();
      else if (btn.dataset.tab === currentActiveTab) scrollPageTop();
      else switchTab(btn.dataset.tab);
    });
  });
  bindNavEvents();
  bindHostPnlEvents();

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  document.querySelectorAll(".modal-backdrop").forEach((bd) => {
    bd.addEventListener("click", (e) => {
      if (e.target === bd) closeModal(bd.id);
    });
    bd.addEventListener(
      "touchmove",
      (e) => {
        if (e.target === bd) {
          e.preventDefault();
        }
      },
      { passive: false }
    );
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll(".modal-backdrop:not(.hidden):not(.admin-page)").forEach((bd) => {
        closeModal(bd.id);
      });
    }
  });

  document.getElementById("btn-empty-new-session").addEventListener("click", () => openNewSessionModal());
  document.getElementById("btn-new-session-top").addEventListener("click", () => openNewSessionModal());
  document.getElementById("btn-history-new-session").addEventListener("click", () => openNewSessionModal());
  const btnClone = document.getElementById("btn-clone-session");
  if (btnClone) {
    btnClone.addEventListener("click", () => {
      if (state.current) openNewSessionModal(state.current.session.id);
    });
  }
  document.getElementById("btn-toggle-template").addEventListener("click", () => {
    if (!state.current) return;
    const on = Number(state.current.session.is_template) === 1;
    toggleSessionTemplate(state.current.session.id, !on);
  });
  document.getElementById("btn-edit-session").addEventListener("click", openEditSessionModal);
  document.getElementById("input-use-template").addEventListener("change", (e) => {
    if (e.target.checked && state.templateSource) applyTemplateSource(state.templateSource);
    else if (!e.target.checked) applyBlankSessionDefaults();
    renderSessionParticipantChips();
    renderSessionCouplePairs();
  });
  document.getElementById("btn-goto-members").addEventListener("click", () => {
    switchTab("members");
    setGroupSub("people");
  });
  document.getElementById("btn-add-member").addEventListener("click", openAddMemberModal);
  document.getElementById("btn-copy-zalo").addEventListener("click", copyZaloSummary);
  document.getElementById("btn-zalo-short")?.addEventListener("click", copyZaloShort);
  bindQrQuickEvents();

  const btnAddCouple = document.getElementById("btn-add-session-couple");
  if (btnAddCouple) {
    btnAddCouple.addEventListener("click", showAddCouplePairRow);
  }

  const formCoupleLink = document.getElementById("form-couple-link");
  if (formCoupleLink) {
    formCoupleLink.addEventListener("submit", async (e) => {
      e.preventDefault();
      const mId = Number(document.getElementById("couple-link-member-id").value);
      const payerVal = document.getElementById("select-couple-payer").value;
      const payerId = payerVal ? Number(payerVal) : null;
      try {
        state.current = await api(`/api/sessions/${state.current.session.id}/participants/${mId}/payer`, {
          method: "PUT",
          body: JSON.stringify(withSessionStamp({ payer_member_id: payerId })),
        });
        closeModal("modal-couple-link");
        renderCurrentSession();
        showToast("Đã cập nhật ghép cặp trả chung.");
      } catch (err) {
        showToast(err.message);
      }
    });
  }

  document.querySelectorAll("[data-quick-cat]").forEach((btn) => {
    btn.addEventListener("click", () => openQuickExpense(btn.dataset.quickCat));
  });

  document.getElementById("input-session-guest-fee").addEventListener("input", renderGuestFeeHint);
  document.getElementById("input-session-guest-fee-female").addEventListener("input", renderGuestFeeHint);
  document.getElementById("member-gender-choice").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-gender]");
    if (btn) setMemberGender(btn.dataset.gender);
  });

  document.getElementById("btn-session-select-all").addEventListener("click", () => {
    state.members.forEach((m) => state.sessionParticipantIds.add(m.id));
    renderSessionParticipantChips();
    renderSessionCouplePairs();
  });

  document.getElementById("btn-add-quick-guest").addEventListener("click", async () => {
    const input = document.getElementById("input-quick-guest");
    const name = input.value.trim();
    if (!name) return;
    try {
      const m = await api("/api/members", {
        method: "POST",
        body: JSON.stringify({ name, is_regular: false }),
      });
      input.value = "";
      await loadMembers();
      state.sessionParticipantIds.add(m.id);
      renderSessionParticipantChips();
      renderSessionCouplePairs();
      showToast(`Đã thêm ${m.name}`);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("btn-equal-all").addEventListener("click", () => {
    (state.current?.participants || []).forEach((p) => state.expenseDraft.equalIds.add(p.id));
    renderEqualChips();
  });
  document.getElementById("btn-equal-none").addEventListener("click", () => {
    state.expenseDraft.equalIds.clear();
    renderEqualChips();
  });

  document.getElementById("btn-parking-all").addEventListener("click", () => {
    (state.current?.participants || []).forEach((p) => state.expenseDraft.parkingIds.add(p.id));
    renderParkingChips();
  });
  document.getElementById("btn-parking-none").addEventListener("click", () => {
    state.expenseDraft.parkingIds.clear();
    renderParkingChips();
  });

  document.querySelectorAll('input[name="parking_mode"]').forEach((r) => {
    r.addEventListener("change", updateParkingModeVisibility);
  });
  document.getElementById("input-parking-unit").addEventListener("input", updateParkingPreview);

  document.getElementById("btn-add-item-row").addEventListener("click", () => {
    state.expenseDraft.items.push({
      item_name: "",
      amount: "",
      pricing_mode: "per_person",
      participant_ids: new Set(),
    });
    renderItemizedRows();
  });

  document.getElementById("form-session").addEventListener("submit", submitSessionForm);
  document.getElementById("form-expense").addEventListener("submit", submitExpenseForm);
  document.getElementById("form-member").addEventListener("submit", submitMemberForm);

  const inputMemberName = document.getElementById("input-member-name");
  const inputMemberAccName = document.getElementById("input-member-accname");

  if (inputMemberName && inputMemberAccName) {
    inputMemberName.addEventListener("input", () => {
      if (!isMemberAccNameManual) {
        inputMemberAccName.value = toVietnameseUpperNoTones(inputMemberName.value);
      }
    });

    inputMemberAccName.addEventListener("input", () => {
      if (inputMemberAccName.value.trim() === "") {
        isMemberAccNameManual = false;
      } else {
        isMemberAccNameManual = true;
      }
      inputMemberAccName.value = toVietnameseUpperNoTones(inputMemberAccName.value);
    });
  }

  document.getElementById("btn-copy-stk").addEventListener("click", () => {
    const stk = state.qrTarget?.to_account_no;
    if (!stk) {
      showToast("Chưa có số tài khoản để copy.");
      return;
    }
    const btn = document.getElementById("btn-copy-stk");
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(stk).then(() => {
        showToast(`Đã copy STK: ${stk}`);
        if (btn) animateCopyButtonSuccess(btn);
      }).catch(() => {
        prompt("Copy STK:", stk);
        if (btn) animateCopyButtonSuccess(btn);
      });
    } else {
      prompt("Copy STK:", stk);
      if (btn) animateCopyButtonSuccess(btn);
    }
  });

  document.getElementById("btn-qr-mark-paid").addEventListener("click", async () => {
    if (!state.qrTarget) return;
    if (state.qrTarget.debtIds) {
      const t = state.qrTarget;
      closeModal("modal-qr");
      await markDebtPaid(t.debtIds, `${t.from_name} → ${t.to_name}`);
      return;
    }
    await toggleSettlementPaid(state.qrTarget.id, true);
    closeModal("modal-qr");
  });
}

// =========================================
// SCOREBOARD LOGIC (BẢNG ĐIỂM THI ĐẤU CẦU LÔNG)
// =========================================

const scoreState = {
  teamA: { name: "Đội A", score: 0, sets: 0 },
  teamB: { name: "Đội B", score: 0, sets: 0 },
  currentSet: 1,
  targetSets: 3, // Bo3
  maxPoints: 21,
  serving: "A", // 'A' or 'B'
  history: [],
  isSwapped: false,
  isFullscreen: false,
  isMatchOver: false,
  setScores: [], // finished games of this match: [[scoreA, scoreB], ...] (saved to the group ranking)
  savedSignature: "", // setScores JSON last saved to the group, so one result is not saved twice
  tournamentLink: null, // { tid, no, groupId, label, saved, prev:{maxPoints,targetSets,a,b} } while a Giải mini match is played here
};

function scoreSnapshot() {
  return {
    teamA: { ...scoreState.teamA },
    teamB: { ...scoreState.teamB },
    currentSet: scoreState.currentSet,
    serving: scoreState.serving,
    isSwapped: scoreState.isSwapped,
    isMatchOver: scoreState.isMatchOver,
    setScores: scoreState.setScores.map((pair) => pair.slice()),
  };
}

function syncBoardOrder() {
  const sideA = document.getElementById("sb-side-a");
  const sideB = document.getElementById("sb-side-b");
  const divider = document.getElementById("sb-divider-col");
  if (divider) divider.style.order = "2";
  if (sideA && sideB) {
    if (scoreState.isSwapped) {
      sideA.style.order = "3";
      sideB.style.order = "1";
    } else {
      sideA.style.order = "1";
      sideB.style.order = "3";
    }
  }
}

function initScoreboard() {
  const sideA = document.getElementById("sb-side-a");
  const sideB = document.getElementById("sb-side-b");
  const btnUndo = document.getElementById("btn-sb-undo");
  const btnSwap = document.getElementById("btn-sb-swap");
  const btnNewSet = document.getElementById("btn-sb-new-set");
  const btnReset = document.getElementById("btn-sb-reset");
  const btnFullscreen = document.getElementById("btn-sb-fullscreen");
  const btnSettings = document.getElementById("btn-sb-settings");
  const btnVoice = document.getElementById("btn-sb-voice");
  const formSettings = document.getElementById("form-scoreboard-settings");

  if (!sideA || !sideB) return;

  sideA.addEventListener("click", () => addScore("A"));
  sideB.addEventListener("click", () => addScore("B"));

  if (btnUndo) btnUndo.addEventListener("click", undoScore);
  if (btnSwap) btnSwap.addEventListener("click", swapSides);
  if (btnVoice) btnVoice.addEventListener("click", toggleVoiceListening);
  if (btnNewSet) btnNewSet.addEventListener("click", () => {
    if (confirm("Bắt đầu ván đấu mới? (Điểm số hiện tại sẽ về 0-0, số ván thắng được giữ nguyên)")) {
      resetSet();
    }
  });
  if (btnReset) btnReset.addEventListener("click", () => {
    if (confirm("Tạo lại trận đấu mới từ đầu? (Tất cả điểm số và ván thắng sẽ về 0-0)")) {
      resetMatch();
    }
  });
  const btnWinReset = document.getElementById("btn-sb-win-reset");
  if (btnWinReset) btnWinReset.addEventListener("click", resetMatch);
  if (btnFullscreen) btnFullscreen.addEventListener("click", toggleScoreboardFullscreen);
  if (btnSettings) btnSettings.addEventListener("click", openScoreboardSettings);
  if (formSettings) formSettings.addEventListener("submit", submitScoreboardSettings);

  const btnTestPt = document.getElementById("btn-test-sound-point");
  if (btnTestPt) {
    btnTestPt.addEventListener("click", () => {
      unlockAudio();
      const currentVal = document.getElementById("select-sound-point")?.value || "classic";
      playVoiceChime(currentVal);
    });
  }
  const btnTestWin = document.getElementById("btn-test-sound-win");
  if (btnTestWin) {
    btnTestWin.addEventListener("click", () => {
      unlockAudio();
      const currentVal = document.getElementById("select-sound-win")?.value || "arpeggio";
      playWinSound("Đội A", 2, 1, false, currentVal);
    });
  }

  // First serve radio toggle styles in settings modal
  const pillA = document.getElementById("label-first-serve-a");
  const pillB = document.getElementById("label-first-serve-b");
  const radioA = document.querySelector('input[name="first_serve"][value="A"]');
  const radioB = document.querySelector('input[name="first_serve"][value="B"]');

  document.querySelectorAll('input[name="first_serve"]').forEach((r) => {
    r.addEventListener("change", (e) => {
      pillA?.classList.toggle("active", e.target.value === "A");
      pillB?.classList.toggle("active", e.target.value === "B");
    });
  });

  if (pillA && radioA) {
    pillA.addEventListener("click", () => {
      radioA.checked = true;
      pillA.classList.add("active");
      pillB?.classList.remove("active");
    });
  }
  if (pillB && radioB) {
    pillB.addEventListener("click", () => {
      radioB.checked = true;
      pillB.classList.add("active");
      pillA?.classList.remove("active");
    });
  }

  syncBoardOrder();
  renderScoreboard();
  bindRankingEvents();
}

function renderScoreboard() {
  const scoreAEl = document.getElementById("sb-score-a");
  const scoreBEl = document.getElementById("sb-score-b");
  const nameAEl = document.getElementById("sb-team-a-name");
  const nameBEl = document.getElementById("sb-team-b-name");
  const setsAEl = document.getElementById("sb-sets-a");
  const setsBEl = document.getElementById("sb-sets-b");
  const setsRatioEl = document.getElementById("sb-sets-ratio");
  const setBadgeEl = document.getElementById("sb-set-badge");
  const sideAEl = document.getElementById("sb-side-a");
  const sideBEl = document.getElementById("sb-side-b");
  const serveBadgeA = document.getElementById("sb-serve-badge-a");
  const serveBadgeB = document.getElementById("sb-serve-badge-b");
  const courtTextEl = document.getElementById("sb-service-court-text");
  const pointBannerEl = document.getElementById("sb-point-banner");

  if (!scoreAEl || !scoreBEl) return;

  scoreAEl.textContent = String(scoreState.teamA.score);
  scoreBEl.textContent = String(scoreState.teamB.score);
  if (nameAEl) nameAEl.textContent = scoreState.teamA.name;
  if (nameBEl) nameBEl.textContent = scoreState.teamB.name;
  if (setsAEl) setsAEl.innerHTML = `Ván thắng: <strong>${scoreState.teamA.sets}</strong>`;
  if (setsBEl) setsBEl.innerHTML = `Ván thắng: <strong>${scoreState.teamB.sets}</strong>`;
  if (setsRatioEl) setsRatioEl.textContent = `${scoreState.teamA.sets} - ${scoreState.teamB.sets}`;
  if (setBadgeEl) setBadgeEl.textContent = `Ván ${scoreState.currentSet}`;
  renderTournamentBanner();

  // Serving side styling
  const isAServing = scoreState.serving === "A";
  if (sideAEl) sideAEl.classList.toggle("is-serving", isAServing);
  if (sideBEl) sideBEl.classList.toggle("is-serving", !isAServing);
  if (serveBadgeA) serveBadgeA.classList.toggle("hidden", !isAServing);
  if (serveBadgeB) serveBadgeB.classList.toggle("hidden", isAServing);

  // BWF Service court: even = right court, odd = left court
  const currentServeScore = isAServing ? scoreState.teamA.score : scoreState.teamB.score;
  const isRightCourt = currentServeScore % 2 === 0;
  if (courtTextEl) {
    courtTextEl.textContent = isRightCourt ? "Ô phải (Chẵn)" : "Ô trái (Lẻ)";
  }

  // Game Point / Match Point check
  const neededSetsToWin = Math.ceil(scoreState.targetSets / 2);
  const aCanWinMatch = scoreState.teamA.sets === neededSetsToWin - 1;
  const bCanWinMatch = scoreState.teamB.sets === neededSetsToWin - 1;

  const aIsGamePoint = isPointPotentialWin(scoreState.teamA.score, scoreState.teamB.score, scoreState.maxPoints);
  const bIsGamePoint = isPointPotentialWin(scoreState.teamB.score, scoreState.teamA.score, scoreState.maxPoints);

  if (pointBannerEl) {
    if (scoreState.isMatchOver) {
      const matchWinner = scoreState.teamA.sets >= neededSetsToWin ? scoreState.teamA.name : scoreState.teamB.name;
      pointBannerEl.textContent = `🏆 ${matchWinner.toUpperCase()} THẮNG CHUNG CUỘC`;
      pointBannerEl.classList.remove("hidden");
    } else if (aIsGamePoint && aCanWinMatch) {
      pointBannerEl.textContent = `MATCH POINT - ${scoreState.teamA.name.toUpperCase()}`;
      pointBannerEl.classList.remove("hidden");
    } else if (bIsGamePoint && bCanWinMatch) {
      pointBannerEl.textContent = `MATCH POINT - ${scoreState.teamB.name.toUpperCase()}`;
      pointBannerEl.classList.remove("hidden");
    } else if (aIsGamePoint) {
      pointBannerEl.textContent = `SET POINT - ${scoreState.teamA.name.toUpperCase()}`;
      pointBannerEl.classList.remove("hidden");
    } else if (bIsGamePoint) {
      pointBannerEl.textContent = `SET POINT - ${scoreState.teamB.name.toUpperCase()}`;
      pointBannerEl.classList.remove("hidden");
    } else {
      pointBannerEl.classList.add("hidden");
    }
  }
}

// Hard cap per game length: BWF 3x21 caps at 30, the 3x15 system (from 4 Jan 2027) at 21.
const GAME_CAPS = { 21: 30, 15: 21, 11: 15 };
// Mid-game interval (and change of ends in the deciding game): 11 for 21-point, 8 for 15-point.
const GAME_INTERVALS = { 21: 11, 15: 8, 11: 6 };

function gameCap(maxPoints) {
  return GAME_CAPS[maxPoints] || maxPoints + 9;
}

function gameInterval(maxPoints) {
  return GAME_INTERVALS[maxPoints] || Math.ceil(maxPoints / 2);
}

// True when the next point for the leader would win the game.
function isPointPotentialWin(leaderScore, followerScore, maxPoints) {
  if (leaderScore < followerScore) return false;
  const next = leaderScore + 1;
  return next >= gameCap(maxPoints) || (next >= maxPoints && next - followerScore >= 2);
}

function maybeAnnounceInterval() {
  const at = gameInterval(scoreState.maxPoints);
  const hi = Math.max(scoreState.teamA.score, scoreState.teamB.score);
  const lo = Math.min(scoreState.teamA.score, scoreState.teamB.score);
  if (hi !== at || lo >= at || scoreState.intervalShownSet === scoreState.currentSet) return;
  scoreState.intervalShownSet = scoreState.currentSet;
  const decider = scoreState.targetSets > 1 && scoreState.currentSet === scoreState.targetSets;
  showToast(
    decider
      ? `Ván quyết định: một bên đạt ${at} điểm — nghỉ 60 giây và đổi sân (bấm nút đổi sân).`
      : `Một bên đạt ${at} điểm — được nghỉ tối đa 60 giây.`
  );
}

function addScore(side) {
  if (scoreState.isMatchOver) {
    if (confirm("Trận đấu trước đã kết thúc. Bạn có muốn làm mới bảng điểm (0 - 0) để bắt đầu trận mới không?")) {
      resetMatch();
    }
    return;
  }

  if (
    scoreState.teamA.score === 0 &&
    scoreState.teamB.score === 0 &&
    scoreState.teamA.sets === 0 &&
    scoreState.teamB.sets === 0 &&
    !scoreState.trackedStart
  ) {
    scoreState.trackedStart = true;
    trackMonetizationEvent("scoreboard_start", "match");
  }

  // Push state to history for undo
  scoreState.history.push(scoreSnapshot());

  if (side === "A") {
    scoreState.teamA.score++;
    scoreState.serving = "A";
  } else {
    scoreState.teamB.score++;
    scoreState.serving = "B";
  }

  playVoiceChime();
  if (navigator.vibrate) {
    try {
      navigator.vibrate([80, 40, 100]);
    } catch (e) {}
  }

  // Check Set Win
  maybeAnnounceInterval();
  checkSetWinner();
  renderScoreboard();
}

function checkSetWinner() {
  const sA = scoreState.teamA.score;
  const sB = scoreState.teamB.score;
  const max = scoreState.maxPoints;
  let winner = null;

  // Win condition: reach maxPoints and lead by >= 2, or reach the hard cap (30 for 21, 21 for 15).
  const cap = gameCap(max);
  if ((sA >= max && sA - sB >= 2) || sA >= cap) {
    winner = "A";
  } else if ((sB >= max && sB - sA >= 2) || sB >= cap) {
    winner = "B";
  }

  if (winner) {
    const winningName = winner === "A" ? scoreState.teamA.name : scoreState.teamB.name;
    const finalScore = `${sA} - ${sB}`;
    scoreState.setScores.push([sA, sB]);
    if (winner === "A") scoreState.teamA.sets++;
    else scoreState.teamB.sets++;

    const neededSetsToWin = Math.ceil(scoreState.targetSets / 2);
    const isMatchWon =
      scoreState.teamA.sets >= neededSetsToWin ||
      scoreState.teamB.sets >= neededSetsToWin;

    if (isMatchWon) {
      const matchWinner =
        scoreState.teamA.sets >= neededSetsToWin
          ? scoreState.teamA.name
          : scoreState.teamB.name;
      scoreState.isMatchOver = true;
      renderScoreboard();
      showMatchWin(matchWinner, scoreState.teamA.sets, scoreState.teamB.sets);
    } else {
      renderScoreboard();
      showSetWin(winningName, scoreState.currentSet, finalScore, winner);
    }
  }
}

function undoScore() {
  if (scoreState.history.length === 0) {
    showToast("Chưa có điểm nào để hoàn tác.");
    return;
  }
  const prev = scoreState.history.pop();
  scoreState.teamA = prev.teamA;
  scoreState.teamB = prev.teamB;
  scoreState.currentSet = prev.currentSet;
  scoreState.serving = prev.serving;
  if (prev.isSwapped !== undefined) scoreState.isSwapped = prev.isSwapped;
  scoreState.isMatchOver = prev.isMatchOver || false;
  scoreState.setScores = Array.isArray(prev.setScores) ? prev.setScores : [];
  syncBoardOrder();
  renderScoreboard();
  showToast("Đã hoàn tác 1 điểm.");
}

function swapSides() {
  scoreState.isSwapped = !scoreState.isSwapped;
  syncBoardOrder();
  showToast("Đã đổi sân thi đấu.");
}

function resetSet() {
  if (scoreState.isMatchOver) {
    resetMatch();
    return;
  }
  scoreState.history.push(scoreSnapshot());
  scoreState.teamA.score = 0;
  scoreState.teamB.score = 0;
  renderScoreboard();
  showToast("Đã thiết lập lại ván đấu (0 - 0).");
}

function resetMatch() {
  scoreState.teamA.score = 0;
  scoreState.teamA.sets = 0;
  scoreState.teamB.score = 0;
  scoreState.teamB.sets = 0;
  scoreState.currentSet = 1;
  scoreState.history = [];
  scoreState.serving = "A";
  scoreState.isSwapped = false;
  scoreState.isMatchOver = false;
  scoreState.trackedStart = false;
  scoreState.setScores = [];
  scoreState.savedSignature = "";
  if (scoreState.tournamentLink?.saved) unlinkTournamentMatch(false);
  syncBoardOrder();
  renderScoreboard();
  hideMatchWin();
  showToast("Đã làm mới trận đấu (0 - 0).");
}

function toggleScoreboardFullscreen() {
  const arena = document.getElementById("scoreboard-arena");
  const label = document.getElementById("sb-fullscreen-label");
  if (!arena) return;

  scoreState.isFullscreen = !scoreState.isFullscreen;
  arena.classList.toggle("scoreboard-fullscreen", scoreState.isFullscreen);
  document.body.classList.toggle("in-fullscreen", scoreState.isFullscreen);

  if (label) {
    label.textContent = scoreState.isFullscreen ? "Thu nhỏ ✕" : "Toàn màn hình";
  }

  // Request native fullscreen API if available
  if (scoreState.isFullscreen) {
    if (document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => {});
    }
  } else {
    if (document.exitFullscreen && document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    }
  }
}

document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement && scoreState.isFullscreen) {
    scoreState.isFullscreen = false;
    const arena = document.getElementById("scoreboard-arena");
    if (arena) arena.classList.remove("scoreboard-fullscreen");
    document.body.classList.remove("in-fullscreen");
    const label = document.getElementById("sb-fullscreen-label");
    if (label) label.textContent = "Toàn màn hình";
  }
});

function openScoreboardSettings() {
  const inputA = document.getElementById("input-sb-team-a");
  const inputB = document.getElementById("input-sb-team-b");
  const selectPts = document.getElementById("select-sb-points");
  const selectSets = document.getElementById("select-sb-sets");
  const radioA = document.querySelector('input[name="first_serve"][value="A"]');
  const radioB = document.querySelector('input[name="first_serve"][value="B"]');
  const pillA = document.getElementById("label-first-serve-a");
  const pillB = document.getElementById("label-first-serve-b");

  if (inputA) inputA.value = scoreState.teamA.name;
  if (inputB) inputB.value = scoreState.teamB.name;
  if (selectPts) selectPts.value = String(scoreState.maxPoints);
  if (selectSets) selectSets.value = String(scoreState.targetSets);

  const isA = scoreState.serving === "A";
  if (radioA) radioA.checked = isA;
  if (radioB) radioB.checked = !isA;
  pillA?.classList.toggle("active", isA);
  pillB?.classList.toggle("active", !isA);

  const selPt = document.getElementById("select-sound-point");
  const selWin = document.getElementById("select-sound-win");
  const selVol = document.getElementById("select-sound-volume");
  const selVib = document.getElementById("select-sound-vibrate");

  if (selPt) selPt.value = scoreSoundSettings.pointSound;
  if (selWin) selWin.value = scoreSoundSettings.winSound;
  if (selVol) selVol.value = scoreSoundSettings.volume;
  if (selVib) selVib.value = scoreSoundSettings.vibrate;

  openModal("modal-scoreboard-settings");
}

function submitScoreboardSettings(e) {
  e.preventDefault();
  const inputA = document.getElementById("input-sb-team-a");
  const inputB = document.getElementById("input-sb-team-b");
  const selectPts = document.getElementById("select-sb-points");
  const selectSets = document.getElementById("select-sb-sets");
  const firstServe = document.querySelector('input[name="first_serve"]:checked')?.value || "A";

  if (inputA && inputA.value.trim()) scoreState.teamA.name = inputA.value.trim();
  if (inputB && inputB.value.trim()) scoreState.teamB.name = inputB.value.trim();
  if (selectPts) scoreState.maxPoints = Number(selectPts.value) || 21;
  if (selectSets) scoreState.targetSets = Number(selectSets.value) || 3;
  scoreState.serving = firstServe;

  const selPt = document.getElementById("select-sound-point");
  const selWin = document.getElementById("select-sound-win");
  const selVol = document.getElementById("select-sound-volume");
  const selVib = document.getElementById("select-sound-vibrate");

  if (selPt) scoreSoundSettings.pointSound = selPt.value;
  if (selWin) scoreSoundSettings.winSound = selWin.value;
  if (selVol) scoreSoundSettings.volume = selVol.value;
  if (selVib) scoreSoundSettings.vibrate = selVib.value;
  saveSoundSettings();

  closeModal("modal-scoreboard-settings");
  renderScoreboard();
  showToast("Đã lưu cài đặt trận đấu & âm thanh!");
}

// =========================================
// SCOREBOARD VOICE & AUDIO SYSTEM (HỆ THỐNG ÂM THANH & RUNG)
// =========================================

const scoreSoundSettings = {
  pointSound: "classic", // 'classic' (Ting cũ êm dịu), 'digital' (Ping kỹ thuật số), 'referee' (Còi đanh), 'none'
  winSound: "arpeggio",   // 'arpeggio' (Chuông ngân êm tai), 'fanfare' (Kèn khải hoàn), 'whistle_speech' (Còi & Loa), 'none'
  volume: "medium",      // 'high' (1.0), 'medium' (0.55), 'low' (0.28)
  vibrate: "yes",        // 'yes' / 'no'
};

function loadSoundSettings() {
  try {
    const raw = localStorage.getItem("smashpay_sound_settings");
    if (raw) {
      Object.assign(scoreSoundSettings, JSON.parse(raw));
    }
  } catch (e) {}
}

function saveSoundSettings() {
  try {
    localStorage.setItem("smashpay_sound_settings", JSON.stringify(scoreSoundSettings));
  } catch (e) {}
}

loadSoundSettings();

function getScoreVolumeMultiplier() {
  if (scoreSoundSettings.volume === "high") return 1.0;
  if (scoreSoundSettings.volume === "low") return 0.28;
  return 0.55; // medium default
}

const scoreVoiceState = {
  isListening: false,
  recognition: null,
  reconnectTimer: null,
};

function getScoreAudioCtx() {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  if (!scoreVoiceState.audioCtx) scoreVoiceState.audioCtx = new AudioCtx();
  if (scoreVoiceState.audioCtx.state === "suspended") {
    scoreVoiceState.audioCtx.resume().catch(() => {});
  }
  return scoreVoiceState.audioCtx;
}

function writeAsciiString(view, offset, string) {
  for (let i = 0; i < string.length; i++) {
    view.setUint8(offset + i, string.charCodeAt(i));
  }
}

function samplesToWavBlob(samples, sampleRate, volume = 1) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  writeAsciiString(view, 0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeAsciiString(view, 8, "WAVE");
  writeAsciiString(view, 12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeAsciiString(view, 36, "data");
  view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i] * volume));
    view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}

function generateClassicChimeSamples(sampleRate = 22050) {
  const len = Math.floor(sampleRate * 0.22);
  const samples = new Float32Array(len);
  let phase = 0;
  for (let i = 0; i < len; i++) {
    const t = i / sampleRate;
    const freq = 587.33 + (880 - 587.33) * (t / 0.12);
    phase += (2 * Math.PI * freq) / sampleRate;
    const env = Math.exp(-t * 14);
    samples[i] = Math.sin(phase) * env * 0.85;
  }
  return samples;
}

function generateDigitalChimeSamples(sampleRate = 22050) {
  const len = Math.floor(sampleRate * 0.26);
  const samples = new Float32Array(len);
  let phase1 = 0;
  let phase2 = 0;
  for (let i = 0; i < len; i++) {
    const t = i / sampleRate;
    let s = 0;
    if (t < 0.14) {
      phase1 += (2 * Math.PI * 880) / sampleRate;
      s += Math.sin(phase1) * Math.exp(-t * 18) * 0.75;
    }
    if (t >= 0.05) {
      const t2 = t - 0.05;
      phase2 += (2 * Math.PI * 1318.5) / sampleRate;
      s += Math.sin(phase2) * Math.exp(-t2 * 18) * 0.75;
    }
    samples[i] = s;
  }
  return samples;
}

function generateRefereeChimeSamples(sampleRate = 22050) {
  const len = Math.floor(sampleRate * 0.24);
  const samples = new Float32Array(len);
  let phase1 = 0;
  let phase2 = 0;
  for (let i = 0; i < len; i++) {
    const t = i / sampleRate;
    let s = 0;
    if (t < 0.08) {
      phase1 += (2 * Math.PI * 2093) / sampleRate;
      s += (Math.sin(phase1) + 0.4 * Math.sin(2 * phase1)) * Math.min(1, t * 100) * (1 - t / 0.08) * 0.9;
    } else if (t >= 0.09 && t < 0.20) {
      const t2 = t - 0.09;
      phase2 += (2 * Math.PI * 2637) / sampleRate;
      s += (Math.sin(phase2) + 0.4 * Math.sin(2 * phase2)) * Math.min(1, t2 * 100) * (1 - t2 / 0.11) * 0.9;
    }
    samples[i] = s;
  }
  return samples;
}

function generateArpeggioWinSamples(sampleRate = 22050) {
  const dur = 1.6;
  const len = Math.floor(sampleRate * dur);
  const samples = new Float32Array(len);
  const notes = [
    { freq: 523.25, start: 0.00, end: 0.5 },
    { freq: 659.25, start: 0.12, end: 0.6 },
    { freq: 783.99, start: 0.24, end: 0.7 },
    { freq: 1046.50, start: 0.36, end: 0.8 },
    { freq: 1318.51, start: 0.48, end: 0.9 },
    { freq: 1567.98, start: 0.60, end: 1.55 },
    { freq: 523.25, start: 0.60, end: 1.55 },
    { freq: 659.25, start: 0.60, end: 1.55 },
    { freq: 1046.50, start: 0.60, end: 1.55 },
  ];
  notes.forEach((n) => {
    let phase = 0;
    const sIdx = Math.floor(n.start * sampleRate);
    const eIdx = Math.floor(n.end * sampleRate);
    for (let i = sIdx; i < eIdx && i < len; i++) {
      const t = (i - sIdx) / sampleRate;
      phase += (2 * Math.PI * n.freq) / sampleRate;
      const env = Math.exp(-t * 3.2);
      samples[i] += (Math.sin(phase) + 0.25 * Math.sin(2 * phase)) * env * 0.3;
    }
  });
  return samples;
}

function generateFanfareWinSamples(sampleRate = 22050) {
  const dur = 1.6;
  const len = Math.floor(sampleRate * dur);
  const samples = new Float32Array(len);
  const notes = [
    { freq: 523.25, start: 0.00, dur: 0.14 },
    { freq: 659.25, start: 0.14, dur: 0.14 },
    { freq: 783.99, start: 0.28, dur: 0.14 },
    { freq: 1046.50, start: 0.42, dur: 0.20 },
    { freq: 1318.51, start: 0.64, dur: 0.20 },
    { freq: 1567.98, start: 0.86, dur: 0.65 },
    { freq: 523.25, start: 0.86, dur: 0.65 },
    { freq: 659.25, start: 0.86, dur: 0.65 },
    { freq: 1046.50, start: 0.86, dur: 0.65 },
  ];
  notes.forEach((n) => {
    let phase = 0;
    const sIdx = Math.floor(n.start * sampleRate);
    const eIdx = Math.floor((n.start + n.dur) * sampleRate);
    for (let i = sIdx; i < eIdx && i < len; i++) {
      const t = (i - sIdx) / sampleRate;
      phase += (2 * Math.PI * n.freq) / sampleRate;
      const wave = Math.sin(phase) + 0.45 * Math.sin(2 * phase) + 0.25 * Math.sin(3 * phase);
      const env = Math.min(1, t * 80) * (1 - t / n.dur);
      samples[i] += wave * env * 0.32;
    }
  });
  return samples;
}

function generateWhistleWinSamples(sampleRate = 22050) {
  const len = Math.floor(sampleRate * 0.8);
  const samples = new Float32Array(len);
  [0.0, 0.25, 0.50].forEach((start, idx) => {
    const freq = 1950 + idx * 100;
    let phase = 0;
    const sIdx = Math.floor(start * sampleRate);
    const eIdx = sIdx + Math.floor(0.18 * sampleRate);
    for (let i = sIdx; i < eIdx && i < len; i++) {
      const t = (i - sIdx) / sampleRate;
      phase += (2 * Math.PI * freq) / sampleRate;
      const env = Math.min(1, t * 100) * (1 - t / 0.18);
      samples[i] += Math.sin(phase) * env * 0.75;
    }
  });
  return samples;
}

function playViaWebAudio(samples, volume = 1) {
  try {
    const ctx = getScoreAudioCtx();
    if (!ctx) return;
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    const buffer = ctx.createBuffer(1, samples.length, 22050);
    const channelData = buffer.getChannelData(0);
    for (let i = 0; i < samples.length; i++) {
      channelData[i] = samples[i] * volume;
    }
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);
    source.start(0);
  } catch (e) {}
}

function playSampleSound(samples, volumeMultiplier = 1) {
  // 1. Tell browser this is Media Playback (bypasses iPhone physical Silent Switch in Safari 16.4+)
  if ("audioSession" in navigator) {
    try { navigator.audioSession.type = "playback"; } catch (e) {}
  }

  // 2. Resume WebAudio if available
  const ctx = getScoreAudioCtx();
  if (ctx && ctx.state === "suspended") ctx.resume().catch(() => {});

  // 3. Primary audio route: HTML5 Audio with WAV Blob
  // HTML5 audio elements are mapped to the Media channel on iOS, allowing sound
  // to play even if the user's phone is on silent/vibrate!
  try {
    const blob = samplesToWavBlob(samples, 22050, volumeMultiplier);
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    audio.volume = Math.min(1, Math.max(0, volumeMultiplier));
    const p = audio.play();
    if (p !== undefined) {
      p.catch(() => {
        // Fallback to Web Audio if HTML5 autoplay policy restricts it
        playViaWebAudio(samples, volumeMultiplier);
      });
    }
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) {
    playViaWebAudio(samples, volumeMultiplier);
  }
}

// Wake the sound up once, on a real tap. Before 15/12/2026 this ran on EVERY touchstart,
// touchend, pointerdown and click of the whole app: 4 new silent <audio> players and 4 queued
// speech lines per tap. After a while of use the speech queue and the players piled up and
// the phone stopped answering taps (scrolling still worked). Now: once per page load, and a
// cheap resume when the phone put the sound to sleep (after the app was in the background).
const audioUnlock = { done: false, silent: null };

function unlockAudio() {
  const ctx = scoreVoiceState.audioCtx;
  if (audioUnlock.done) {
    if (ctx && ctx.state === "suspended") ctx.resume().catch(() => {});
    return;
  }
  audioUnlock.done = true;
  if ("audioSession" in navigator) {
    try { navigator.audioSession.type = "playback"; } catch (e) {}
  }
  getScoreAudioCtx();
  // Silent audio trigger to wake up iOS media audio session (one player, reused).
  try {
    audioUnlock.silent = audioUnlock.silent || new Audio("data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA");
    audioUnlock.silent.play().catch(() => {});
  } catch (e) {}
  primeSpeechOutput();
}

// Unlock Web Audio on a real tap (touchend / click count as a gesture on iOS).
["touchend", "click"].forEach((evt) => {
  window.addEventListener(evt, unlockAudio, { passive: true });
});
// Back from the background (iOS may have put the sound to sleep): wake it once more on the next tap.
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) audioUnlock.done = false;
});

function playVoiceChime(previewType) {
  const type = previewType || scoreSoundSettings.pointSound;
  if (type === "none") return;

  const vol = getScoreVolumeMultiplier();
  let samples = null;
  if (type === "classic") {
    samples = generateClassicChimeSamples();
  } else if (type === "digital") {
    samples = generateDigitalChimeSamples();
  } else if (type === "referee") {
    samples = generateRefereeChimeSamples();
  }

  if (samples) {
    playSampleSound(samples, vol);
  }

  if (scoreSoundSettings.vibrate === "yes" && navigator.vibrate) {
    try { navigator.vibrate([60, 30, 80]); } catch (e) {}
  }
}

function primeSpeechOutput() {
  if (!window.speechSynthesis) return;
  // Never stack silent lines behind each other (or behind a score being read out).
  if (window.speechSynthesis.speaking || window.speechSynthesis.pending) return;
  const utter = new SpeechSynthesisUtterance(" ");
  utter.volume = 0;
  utter.lang = "vi-VN";
  window.speechSynthesis.speak(utter);
}

function playWinSound(winnerName, setsA, setsB, isMatchWin, previewType) {
  const type = previewType || scoreSoundSettings.winSound;
  if (type === "none") return;

  const vol = getScoreVolumeMultiplier();
  let samples = null;
  let musicDuration = 1500;

  if (type === "arpeggio") {
    samples = generateArpeggioWinSamples();
    musicDuration = 1600;
  } else if (type === "fanfare") {
    samples = generateFanfareWinSamples();
    musicDuration = 1600;
  } else if (type === "whistle_speech") {
    samples = generateWhistleWinSamples();
    musicDuration = 850;
  }

  if (samples) {
    playSampleSound(samples, vol);
  }

  if (scoreSoundSettings.vibrate === "yes" && navigator.vibrate) {
    try { navigator.vibrate([200, 80, 200, 80, 400]); } catch (e) {}
  }

  // Phổ nhạc trước, đọc chúc mừng sau: delay 1.1s để tiếng nhạc cất lên trước!
  if (window.speechSynthesis && winnerName) {
    setTimeout(() => {
      try {
        const text = isMatchWin
          ? `Chúc mừng ${winnerName} đã chiến thắng chung cuộc!`
          : `Chúc mừng ${winnerName} thắng ván!`;
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = "vi-VN";
        utter.volume = 1;
        utter.rate = 1;
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(utter);
      } catch (e) {}
    }, Math.min(1200, musicDuration * 0.75));
  }
}

function playMatchWinCelebration(winnerName, setsA, setsB) {
  playWinSound(winnerName, setsA, setsB, true);
}

function showSetWin(winningName, setNum, finalScore, winnerSide) {
  const overlay = document.getElementById("sb-set-win-overlay");
  const title = document.getElementById("sb-set-win-title");
  const detail = document.getElementById("sb-set-win-detail");
  if (title) title.textContent = `🎉 Chúc mừng ${winningName}!`;
  if (detail) detail.textContent = `${winningName} thắng Ván ${setNum} với tỷ số ${finalScore}.`;
  if (overlay) overlay.classList.remove("hidden");
  renderMatchSaveButtons();

  // Play celebration sound for set win!
  playWinSound(winningName, scoreState.teamA.sets, scoreState.teamB.sets, false);

  const btnSwap = document.getElementById("btn-sb-set-swap");
  const btnStay = document.getElementById("btn-sb-set-stay");

  const proceedNextSet = (doSwap) => {
    if (overlay) overlay.classList.add("hidden");
    if (doSwap) swapSides();
    scoreState.currentSet++;
    scoreState.teamA.score = 0;
    scoreState.teamB.score = 0;
    scoreState.serving = winnerSide;
    renderScoreboard();
  };

  if (btnSwap) {
    btnSwap.onclick = () => proceedNextSet(true);
  }
  if (btnStay) {
    btnStay.onclick = () => proceedNextSet(false);
  }
}

function showMatchWin(winnerName, setsA, setsB) {
  const overlay = document.getElementById("sb-win-overlay");
  const title = document.getElementById("sb-win-title");
  const detail = document.getElementById("sb-win-detail");
  if (title) title.textContent = `🏆 Chúc mừng ${winnerName}`;
  const single = scoreState.targetSets === 1 && scoreState.setScores.length === 1 ? scoreState.setScores[0] : null;
  if (detail) {
    detail.textContent = single
      ? `${winnerName} thắng ${Math.max(...single)} - ${Math.min(...single)}.`
      : `${winnerName} thắng chung cuộc! Tỷ số ván ${setsA} - ${setsB}.`;
  }
  if (overlay) overlay.classList.remove("hidden");
  renderMatchSaveButtons();
  playMatchWinCelebration(winnerName, setsA, setsB);
}

function hideMatchWin() {
  document.getElementById("sb-win-overlay")?.classList.add("hidden");
  document.getElementById("sb-set-win-overlay")?.classList.add("hidden");
}

// =========================================
// GROUP MATCH RESULTS & ELO RANKING (LƯU KẾT QUẢ & XẾP HẠNG NHÓM)
// =========================================

const MATCH_LINEUP_KEY = "smashpay.matchLineup"; // last saved line-up per group: { [groupId]: { mode, a, b } }
const rankingState = {
  data: null, // GET /api/matches payload for rankingState.groupId
  groupId: null,
  loading: false,
  error: "",
  limit: 30,
  historyOpen: false,
  saveContext: "match", // "match" (match-win overlay) or "set" (stop after a game)
  mode: 2,
  loadedAt: 0, // Date.now() when `data` arrived; undo_seconds count down from here
  undoTimer: null,
  lastSaved: null, // { id, signature, context } of this device's latest save
  view: "", // "progress" (points gained in 30 days) or "elo"; "" = not chosen on this phone yet
};

const RANK_VIEW_KEY = "smashpay.rankView";
try {
  const savedView = localStorage.getItem(RANK_VIEW_KEY);
  if (savedView === "progress" || savedView === "elo") rankingState.view = savedView;
} catch (_) {}

function rankingView(data) {
  const hasProgress = (data?.progress || []).length > 0;
  if (!hasProgress) return "elo";
  return rankingState.view || "progress";
}

function setRankingView(view) {
  rankingState.view = view === "elo" ? "elo" : "progress";
  try {
    localStorage.setItem(RANK_VIEW_KEY, rankingState.view);
  } catch (_) {}
  renderRanking();
}

function currentMatchSummary() {
  const pairs = scoreState.setScores;
  const setsA = pairs.filter(([a, b]) => a > b).length;
  const setsB = pairs.length - setsA;
  return { pairs, setsA, setsB, winner: setsA > setsB ? "A" : setsB > setsA ? "B" : "" };
}

function currentMatchSaved() {
  return scoreState.savedSignature !== "" && scoreState.savedSignature === JSON.stringify(scoreState.setScores);
}

function renderMatchSaveButtons() {
  if (activeTournamentLink()) return renderTournamentSaveButtons();
  const hasGroup = Boolean(state.group);
  const canSave = hasGroup && currentMatchSummary().winner !== "";
  const saved = currentMatchSaved();
  const winBtn = document.getElementById("btn-sb-win-save");
  const setBtn = document.getElementById("btn-sb-set-save");
  const resetBtn = document.getElementById("btn-sb-win-reset");
  const showWinBtn = hasGroup && (canSave || saved);
  if (winBtn) {
    winBtn.classList.toggle("hidden", !showWinBtn);
    winBtn.textContent = saved ? "🏆 Xem xếp hạng nhóm" : "💾 Lưu kết quả cho nhóm";
    winBtn.classList.toggle("btn-primary", !saved);
    winBtn.classList.toggle("btn-gradient", !saved);
    winBtn.classList.toggle("btn-secondary", saved);
  }
  if (setBtn) setBtn.classList.toggle("hidden", !canSave || saved);
  if (resetBtn) {
    // The save step is the main action until it is done; otherwise "new match" is.
    const resetIsMain = !showWinBtn || saved;
    resetBtn.classList.toggle("btn-primary", resetIsMain);
    resetBtn.classList.toggle("btn-gradient", resetIsMain);
    resetBtn.classList.toggle("btn-secondary", !resetIsMain);
  }
}

function readMatchLineup() {
  if (!state.group) return null;
  try {
    const all = JSON.parse(localStorage.getItem(MATCH_LINEUP_KEY) || "{}");
    return all && typeof all === "object" ? all[state.group.id] || null : null;
  } catch (_) {
    return null;
  }
}

function writeMatchLineup(lineup) {
  if (!state.group) return;
  try {
    const all = JSON.parse(localStorage.getItem(MATCH_LINEUP_KEY) || "{}") || {};
    all[state.group.id] = lineup;
    localStorage.setItem(MATCH_LINEUP_KEY, JSON.stringify(all));
  } catch (_) {}
}

function showSaveMatchError(message) {
  const el = document.getElementById("save-match-error");
  if (!el) return;
  el.textContent = message || "";
  el.classList.toggle("hidden", !message);
}

function saveMatchPicks() {
  const pick = (id) => Number(document.getElementById(id)?.value) || 0;
  return {
    a: [pick("select-match-a1"), pick("select-match-a2")],
    b: [pick("select-match-b1"), pick("select-match-b2")],
  };
}

function renderSaveMatchSides(picks) {
  const box = document.getElementById("save-match-sides");
  if (!box) return;
  const mode = rankingState.mode;
  const members = state.members || [];
  const manual = rankingState.saveContext === "manual";
  const summary = manual ? manualMatchSummary() : currentMatchSummary();
  const teamA = manual ? { name: "Đội A" } : scoreState.teamA;
  const teamB = manual ? { name: "Đội B" } : scoreState.teamB;
  const options = (selectedId) =>
    `<option value="">— Chọn người —</option>` +
    members
      .map((m) => `<option value="${m.id}"${Number(selectedId) === Number(m.id) ? " selected" : ""}>${escapeHtml(m.name)}</option>`)
      .join("");
  const side = (key, team, ids) => {
    const won = summary.winner === key.toUpperCase();
    const selects = [0, 1]
      .slice(0, mode)
      .map(
        (i) =>
          `<select id="select-match-${key}${i + 1}" aria-label="${escapeHtml(team.name)} – người ${i + 1}">${options(ids[i])}</select>`
      )
      .join("");
    return `
      <fieldset class="save-match-side save-match-side-${key}${won ? " is-winner" : ""}">
        <legend>${won ? "🏆 " : ""}${escapeHtml(team.name)}${won ? " (thắng)" : ""}</legend>
        ${selects}
      </fieldset>`;
  };
  box.innerHTML = side("a", teamA, picks.a) + side("b", teamB, picks.b);
  document.getElementById("label-match-mode-1")?.classList.toggle("active", mode === 1);
  document.getElementById("label-match-mode-2")?.classList.toggle("active", mode === 2);
  const radio = document.querySelector(`input[name="match_mode"][value="${mode}"]`);
  if (radio) radio.checked = true;
}

// A finished game to `target` points (same rule as rating.game_valid): reach the target with a
// 2-point lead, or win by 2 after deuce, or reach the cap (30 for 21, 21 for 15, 15 for 11).
function gameScoreProblem(a, b, target) {
  const w = Math.max(a, b);
  const l = Math.min(a, b);
  const cap = gameCap(target);
  const ok = (w === target && l <= target - 2) || (w > target && w <= cap && l === w - 2) || (w === cap && l === cap - 1);
  if (ok) return "";
  return `Tỷ số ${a}–${b} không hợp lệ: ván ${target} điểm kết thúc ở ${target} (đội thua tối đa ${target - 2}), hoặc hơn 2 điểm sau ${target - 1}–${target - 1}, chạm ${cap} là thắng.`;
}

function manualMatchTarget() {
  const v = Number(document.getElementById("input-manual-points")?.value);
  return [11, 15, 21].includes(v) ? v : 21;
}

function manualMatchSummary() {
  const pairs = [];
  let invalid = "";
  const target = manualMatchTarget();
  document.querySelectorAll("#save-match-summary [data-manual-game]").forEach((row, i) => {
    const [a, b] = [...row.querySelectorAll("input")].map((input) => input.value.trim());
    if (a === "" && b === "") return;
    if (invalid) return;
    if (a === "" || b === "") invalid = "Mỗi ván cần điểm của cả hai đội.";
    else if (Number(a) === Number(b)) invalid = "Một ván không thể hòa.";
    else {
      const problem = gameScoreProblem(Number(a), Number(b), target);
      if (problem) invalid = `Ván ${i + 1}: ${problem}`;
      else pairs.push([Number(a), Number(b)]);
    }
  });
  const setsA = pairs.filter(([a, b]) => a > b).length;
  const setsB = pairs.length - setsA;
  if (!invalid && pairs.length && setsA === setsB) invalid = "Hai đội đang thắng số ván bằng nhau — thêm ván quyết định.";
  return { pairs, setsA, setsB, winner: invalid || !pairs.length ? "" : setsA > setsB ? "A" : "B", invalid };
}

function renderManualMatchForm() {
  const today = new Date();
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const min = new Date(today);
  min.setDate(min.getDate() - 30);
  const game = (i) => `
    <div class="manual-game" data-manual-game="${i}">
      <span>Ván ${i}</span>
      <input type="number" min="0" max="60" inputmode="numeric" placeholder="A" aria-label="Ván ${i} – điểm đội A" />
      <span>–</span>
      <input type="number" min="0" max="60" inputmode="numeric" placeholder="B" aria-label="Ván ${i} – điểm đội B" />
    </div>`;
  return `
    <div class="manual-match">
      <div class="form-group manual-date">
        <label for="input-manual-date">Ngày đánh</label>
        <input type="date" id="input-manual-date" value="${iso(today)}" min="${iso(min)}" max="${iso(today)}" />
      </div>
      <div class="form-group manual-points">
        <label for="input-manual-points">Ván đến</label>
        <select id="input-manual-points">
          ${[21, 15, 11].map((p) => `<option value="${p}"${p === (GAME_CAPS[scoreState.maxPoints] ? scoreState.maxPoints : 21) ? " selected" : ""}>${p} điểm (chạm ${gameCap(p)})</option>`).join("")}
        </select>
      </div>
      <div class="manual-games">${[1, 2, 3].map(game).join("")}</div>
      <p class="muted small manual-hint" id="manual-match-hint">Nhập điểm từng ván. Đánh 1 ván thì chỉ cần điền Ván 1.</p>
    </div>`;
}

function refreshManualMatchState() {
  const summary = manualMatchSummary();
  const hint = document.getElementById("manual-match-hint");
  if (hint) {
    hint.textContent = summary.invalid
      ? summary.invalid
      : summary.winner
      ? `Đội ${summary.winner} thắng ${Math.max(summary.setsA, summary.setsB)}–${Math.min(summary.setsA, summary.setsB)} ván.`
      : "Nhập điểm từng ván. Đánh 1 ván thì chỉ cần điền Ván 1.";
    hint.classList.toggle("is-warn", Boolean(summary.invalid));
  }
  document.querySelectorAll("#save-match-sides .save-match-side").forEach((box) => {
    const key = box.classList.contains("save-match-side-a") ? "A" : "B";
    const won = summary.winner === key;
    box.classList.toggle("is-winner", won);
    const legend = box.querySelector("legend");
    if (legend) legend.textContent = `${won ? "🏆 " : ""}Đội ${key}${won ? " (thắng)" : ""}`;
  });
}

function openManualMatchModal() {
  if (!state.group) return openGroupGate(true);
  if ((state.members || []).length < 2) {
    showToast("Nhóm cần ít nhất 2 thành viên. Thêm người ở tab Thành viên trước.");
    return;
  }
  openSaveMatchModal("manual");
}

function openSaveMatchModal(context = "match") {
  if (!state.group) {
    openGroupGate(true);
    return;
  }
  if (context === "manual") {
    rankingState.saveContext = "manual";
    const members = state.members || [];
    const lineup = readMatchLineup();
    const known = new Set(members.map((m) => Number(m.id)));
    const keep = (ids) => (Array.isArray(ids) ? ids : []).map((id) => (known.has(Number(id)) ? Number(id) : 0));
    rankingState.mode = members.length >= 4 && (!lineup || Number(lineup.mode) !== 1) ? 2 : 1;
    document.getElementById("save-match-title").textContent = "✍️ Nhập kết quả trận";
    const box = document.getElementById("save-match-summary");
    box.innerHTML = renderManualMatchForm();
    box.classList.add("is-manual");
    showSaveMatchError("");
    renderSaveMatchSides({ a: keep(lineup?.a), b: keep(lineup?.b) });
    openModal("modal-save-match");
    document.querySelector("#save-match-summary [data-manual-game] input")?.focus();
    return;
  }
  document.getElementById("save-match-title").textContent = "💾 Lưu kết quả cho nhóm";
  document.getElementById("save-match-summary")?.classList.remove("is-manual");
  const summary = currentMatchSummary();
  if (!summary.winner) {
    showToast("Trận chưa có đội thắng để lưu.");
    return;
  }
  const members = state.members || [];
  if (members.length < 2) {
    showToast("Nhóm cần ít nhất 2 thành viên. Thêm người ở tab Thành viên trước.");
    return;
  }
  rankingState.saveContext = context;
  const lineup = readMatchLineup();
  const known = new Set(members.map((m) => Number(m.id)));
  const keep = (ids) => (Array.isArray(ids) ? ids : []).map((id) => (known.has(Number(id)) ? Number(id) : 0));
  rankingState.mode = members.length >= 4 && (!lineup || Number(lineup.mode) !== 1) ? 2 : 1;
  const teams = (pairs) => pairs.map(([a, b]) => `${a}–${b}`).join(" · ");
  const summaryEl = document.getElementById("save-match-summary");
  if (summaryEl) {
    summaryEl.innerHTML = `
      <div class="save-match-score">
        <span class="${summary.winner === "A" ? "is-winner" : ""}">${escapeHtml(scoreState.teamA.name)}</span>
        <strong>${summary.setsA} – ${summary.setsB}</strong>
        <span class="${summary.winner === "B" ? "is-winner" : ""}">${escapeHtml(scoreState.teamB.name)}</span>
      </div>
      <div class="save-match-sets">Tỷ số từng ván: ${teams(summary.pairs)}</div>`;
  }
  showSaveMatchError("");
  renderSaveMatchSides({ a: keep(lineup?.a), b: keep(lineup?.b) });
  openModal("modal-save-match");
}

async function submitSaveMatch(e) {
  e.preventDefault();
  const mode = rankingState.mode;
  const picks = saveMatchPicks();
  const sideA = picks.a.slice(0, mode);
  const sideB = picks.b.slice(0, mode);
  const everyone = [...sideA, ...sideB];
  if (everyone.some((id) => !id)) return showSaveMatchError("Hãy chọn đủ người cho cả hai đội.");
  if (new Set(everyone).size !== everyone.length) return showSaveMatchError("Mỗi người chỉ được chọn một lần.");
  const manual = rankingState.saveContext === "manual";
  let setScores = scoreState.setScores.map((pair) => pair.slice());
  let playedOn = "";
  if (manual) {
    const summary = manualMatchSummary();
    if (summary.invalid) return showSaveMatchError(summary.invalid);
    if (!summary.pairs.length) return showSaveMatchError("Nhập điểm ít nhất 1 ván.");
    setScores = summary.pairs;
    playedOn = document.getElementById("input-manual-date")?.value || "";
  }
  const btn = document.getElementById("btn-save-match-submit");
  if (btn) btn.disabled = true;
  showSaveMatchError("");
  try {
    const data = await api("/api/matches", {
      method: "POST",
      body: JSON.stringify({
        side_a: sideA,
        side_b: sideB,
        set_scores: setScores,
        played_on: playedOn,
        points: manual ? manualMatchTarget() : Number(scoreState.maxPoints) || 0,
      }),
    });
    writeMatchLineup({ mode, a: sideA, b: sideB });
    closeModal("modal-save-match");
    if (manual) {
      // The scoreboard is untouched by a match typed in by hand.
    } else if (rankingState.saveContext === "set") {
      // Stopped after a game: clear the board for the next match.
      document.getElementById("sb-set-win-overlay")?.classList.add("hidden");
      resetMatch();
    } else {
      scoreState.savedSignature = JSON.stringify(setScores);
    }
    renderMatchSaveButtons();
    // Khoảnh khắc (Đợt 5.7): a line under "Đã lưu", only after saving, never during play.
    const moment = (data.moments || []).map((m) => m.text).filter(Boolean).slice(0, 2).join("\n");
    const moves = `${(data.players || [])
      .map((p) => `${p.name} ${p.points >= 0 ? "+" : "−"}${Math.abs(p.points)}`)
      .join(" · ")}${moment ? `\n${moment}` : ""}`;
    if (moment) trackMonetizationEvent("match_moment", (data.moments || []).map((m) => m.kind).join("+"));
    const matchId = Number(data.match && data.match.id);
    if (matchId) {
      rankingState.lastSaved = { id: matchId, signature: JSON.stringify(setScores), context: rankingState.saveContext };
    }
    if (!data.duplicate && matchId && Number(data.undo_seconds) > 0) {
      showMatchUndoBar(matchId, `✅ Đã lưu! ${moves}`, Number(data.undo_seconds));
    } else {
      showToast(data.duplicate ? "Trận này đã được lưu rồi." : `✅ Đã lưu! ${moves}`);
    }
    loadRanking();
  } catch (err) {
    showSaveMatchError(err.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}

function goToRanking() {
  if (scoreState.isFullscreen) toggleScoreboardFullscreen();
  const card = document.getElementById("ranking-card");
  if (card) card.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function loadRanking() {
  if (!state.group) {
    rankingState.data = null;
    rankingState.groupId = null;
    renderRanking();
    return;
  }
  const groupId = state.group.id;
  if (rankingState.groupId !== groupId) {
    rankingState.data = null;
    rankingState.groupId = groupId;
    rankingState.limit = 30;
  }
  rankingState.loading = true;
  rankingState.error = "";
  renderRanking();
  try {
    const data = await api(`/api/matches?limit=${rankingState.limit}`);
    if (state.group && state.group.id === groupId) {
      rankingState.data = data;
      rankingState.loadedAt = Date.now();
    }
  } catch (err) {
    if (state.group && state.group.id === groupId) rankingState.error = err.message;
  } finally {
    rankingState.loading = false;
    renderRanking();
  }
}

function loadMoreMatches() {
  rankingState.limit = Math.min(500, rankingState.limit * 2);
  rankingState.historyOpen = true;
  loadRanking();
}

// Right after a save, one tap takes it back (wrong people, wrong score). The
// server allows it for UNDO_WINDOW_SECONDS from the device that saved it.
const MATCH_UNDO_BAR_MS = 12000;

function showMatchUndoBar(matchId, text, seconds) {
  const bar = document.getElementById("match-undo-bar");
  if (!bar) return;
  document.getElementById("toast")?.classList.add("hidden");
  document.getElementById("match-undo-text").textContent = text;
  bar.dataset.matchId = String(matchId);
  bar.classList.remove("hidden", "is-leaving");
  // Restart the shrinking timer line on every show.
  bar.style.setProperty("--undo-ms", `${Math.min(MATCH_UNDO_BAR_MS, seconds * 1000)}ms`);
  bar.classList.remove("is-timing");
  void bar.offsetWidth;
  bar.classList.add("is-timing");
  clearTimeout(showMatchUndoBar._t);
  showMatchUndoBar._t = setTimeout(hideMatchUndoBar, Math.min(MATCH_UNDO_BAR_MS, seconds * 1000));
}

function hideMatchUndoBar() {
  clearTimeout(showMatchUndoBar._t);
  const bar = document.getElementById("match-undo-bar");
  if (!bar || bar.classList.contains("hidden")) return;
  bar.classList.add("hidden");
  bar.classList.remove("is-timing");
  delete bar.dataset.matchId;
}

function matchUndoSecondsLeft(match) {
  const total = Number(match && match.undo_seconds) || 0;
  if (total <= 0 || !rankingState.loadedAt) return 0;
  return Math.max(0, Math.floor(total - (Date.now() - rankingState.loadedAt) / 1000));
}

async function undoSavedMatch(matchId, { fromList = false } = {}) {
  const id = Number(matchId);
  if (!id) return;
  if (fromList && !confirm("Hoàn tác trận máy này vừa lưu? Điểm của những người trong trận sẽ trở lại như trước.")) return;
  const btn = document.getElementById("btn-match-undo");
  if (btn) btn.disabled = true;
  try {
    await api(`/api/matches/${id}`, { method: "DELETE" });
    hideMatchUndoBar();
    const last = rankingState.lastSaved;
    let hint = "";
    if (last && last.id === id) {
      if (last.context === "match" && scoreState.savedSignature === last.signature) {
        // The finished match is back on the board, ready to save with the right people.
        scoreState.savedSignature = "";
        renderMatchSaveButtons();
        hint = " Bấm “Lưu kết quả” để lưu lại cho đúng.";
      } else if (last.context === "set") {
        hint = " Bảng điểm đã về 0–0: dùng “Nhập trận” để nhập lại.";
      } else if (last.context === "manual") {
        hint = " Bấm “Nhập trận” để nhập lại.";
      }
      rankingState.lastSaved = null;
    }
    showToast(`↩ Đã hoàn tác trận vừa lưu.${hint}`);
    loadRanking();
  } catch (err) {
    hideMatchUndoBar();
    showToast(err.message);
    loadRanking();
  } finally {
    if (btn) btn.disabled = false;
  }
}

function bindMatchUndoEvents() {
  document.getElementById("btn-match-undo")?.addEventListener("click", () => {
    const bar = document.getElementById("match-undo-bar");
    undoSavedMatch(bar && bar.dataset.matchId);
  });
  document.getElementById("btn-match-undo-close")?.addEventListener("click", hideMatchUndoBar);
}

async function deleteMatch(matchId) {
  if (!confirm("Xóa trận này khỏi lịch sử? Điểm xếp hạng của cả nhóm sẽ được tính lại từ đầu.")) return;
  try {
    await api(`/api/matches/${matchId}`, { method: "DELETE" });
    showToast("Đã xóa trận và tính lại xếp hạng.");
    loadRanking();
  } catch (err) {
    showToast(err.message);
  }
}

function formatMatchTime(playedAt) {
  const [day, time] = String(playedAt || "").split(" ");
  const [y, m, d] = (day || "").split("-");
  if (!y || !m || !d) return escapeHtml(playedAt || "");
  const thisYear = String(new Date().getFullYear()) === y;
  return `${(time || "").slice(0, 5)} · ${d}/${m}${thisYear ? "" : `/${y}`}`;
}

function rankingPointsHtml(points) {
  const n = Number(points) || 0;
  const cls = n > 0 ? "pts-up" : n < 0 ? "pts-down" : "pts-even";
  const sign = n > 0 ? "+" : n < 0 ? "−" : "±";
  return `<b class="match-pts ${cls}">${sign}${Math.abs(n)}</b>`;
}

// =========================================
// PLAYER PROFILE (HỒ SƠ NGƯỜI CHƠI)
// =========================================

const playerState = { memberId: null, data: null, error: "", seq: 0 };

async function openPlayerProfile(memberId) {
  if (!state.group || !memberId) return;
  const seq = ++playerState.seq;
  playerState.memberId = memberId;
  playerState.data = null;
  playerState.error = "";
  renderPlayerProfile();
  if (document.getElementById("modal-player")?.classList.contains("hidden")) openModal("modal-player");
  document.getElementById("player-body")?.scrollTo?.(0, 0);
  trackMonetizationEvent("player_profile_open", "ranking");
  if (!trainingState.data) {
    loadTraining().then(() => {
      if (seq === playerState.seq && playerState.data) renderPlayerProfile();
    });
  }
  try {
    const data = await api(`/api/matches/players/${memberId}`);
    if (seq === playerState.seq) playerState.data = data;
  } catch (err) {
    if (seq === playerState.seq) playerState.error = err.message;
  }
  if (seq === playerState.seq) renderPlayerProfile();
}

function playerChartSvg(history, base) {
  const points = [{ rating: base, won: null }, ...history];
  if (points.length < 2) return "";
  // Draw at the box's real width so the text keeps its size on a wide screen.
  const boxWidth = document.getElementById("player-body")?.clientWidth || 340;
  const W = Math.round(Math.min(640, Math.max(280, boxWidth - 30)));
  const H = W > 420 ? 190 : 160;
  const padX = 14;
  const padTop = 14;
  const padBottom = 20;
  const values = points.map((p) => p.rating);
  let lo = Math.min(base, ...values);
  let hi = Math.max(base, ...values);
  if (hi - lo < 30) {
    const mid = (hi + lo) / 2;
    lo = mid - 15;
    hi = mid + 15;
  }
  const x = (i) => padX + (i * (W - padX * 2)) / (points.length - 1);
  const y = (v) => padTop + ((hi - v) * (H - padTop - padBottom)) / (hi - lo);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.rating).toFixed(1)}`).join(" ");
  const area = `${line} L${x(points.length - 1).toFixed(1)} ${H - padBottom} L${x(0).toFixed(1)} ${H - padBottom} Z`;
  const showDots = points.length <= 40;
  const dots = showDots
    ? points
        .slice(1)
        .map(
          (p, i) =>
            `<circle cx="${x(i + 1).toFixed(1)}" cy="${y(p.rating).toFixed(1)}" r="3.4" class="${p.won ? "pc-dot-win" : "pc-dot-loss"}"><title>${p.won ? "Thắng" : "Thua"} · ${p.rating}</title></circle>`
        )
        .join("")
    : "";
  const peakIndex = values.lastIndexOf(Math.max(...values));
  const peakX = x(peakIndex);
  const peakAnchor = peakX > W - 40 ? "end" : peakX < 40 ? "start" : "middle";
  const baseY = y(base).toFixed(1);
  return `
    <svg class="player-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Điểm qua ${history.length} trận, từ ${base} đến ${values[values.length - 1]}">
      <defs>
        <linearGradient id="pc-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#34d399" stop-opacity=".45" />
          <stop offset="1" stop-color="#a7f3d0" stop-opacity="0" />
        </linearGradient>
      </defs>
      <line x1="${padX}" x2="${W - padX}" y1="${baseY}" y2="${baseY}" class="pc-base" />
      <text x="${W - padX}" y="${(Number(baseY) - 4).toFixed(1)}" text-anchor="end" class="pc-label">${base}</text>
      <path d="${area}" fill="url(#pc-fill)" />
      <path d="${line}" class="pc-line" />
      ${dots}
      <text x="${(peakAnchor === "end" ? peakX + 4 : peakX).toFixed(1)}" y="${Math.max(10, y(values[peakIndex]) - 7).toFixed(1)}" text-anchor="${peakAnchor}" class="pc-peak">★ ${values[peakIndex]}</text>
      <text x="${padX}" y="${H - 5}" class="pc-label">Bắt đầu</text>
      <text x="${W - padX}" y="${H - 5}" text-anchor="end" class="pc-label">Trận ${history.length}</text>
    </svg>`;
}

function playerPersonChip(row, kind) {
  if (!row) return "";
  const labels = {
    partner: ["Đồng đội hợp nhất", `${row.wins}/${row.played} trận thắng cùng nhau`],
    tough: ["Đối thủ khó chơi", `Mới thắng ${row.wins}/${row.played} trận gặp nhau`],
    easy: ["Hay thắng nhất", `Thắng ${row.wins}/${row.played} trận gặp nhau`],
  }[kind];
  return `
    <button type="button" class="player-chip player-chip-${kind}" data-player-open="${Number(row.member_id)}">
      <span class="avatar-circle player-chip-avatar" style="${getAvatarStyle(row.name, row.member_id)}">${escapeHtml(getInitials(row.name))}</span>
      <span class="player-chip-text">
        <small>${labels[0]}</small>
        <strong>${escapeHtml(row.name)}</strong>
        <span>${labels[1]}</span>
      </span>
    </button>`;
}

// ---------- Góc tập luyện (training corner in the player profile) ----------

const TRAIN_FOCUS_KEY = "smashpay.trainFocus"; // { [groupId:memberId]: focusId }
const trainingState = { data: null, promise: null, error: "" };

function loadTraining() {
  if (trainingState.data) return Promise.resolve(trainingState.data);
  if (!trainingState.promise) {
    trainingState.promise = api("/api/training")
      .then((data) => {
        trainingState.data = data;
        trainingState.error = "";
        return data;
      })
      .catch((err) => {
        trainingState.error = err.message;
        trainingState.promise = null;
        return null;
      });
  }
  return trainingState.promise;
}

function trainFocusKey(memberId) {
  return `${state.group?.id || 0}:${Number(memberId)}`;
}

function readTrainFocus(memberId) {
  try {
    const all = JSON.parse(localStorage.getItem(TRAIN_FOCUS_KEY) || "{}");
    return all && typeof all === "object" ? all[trainFocusKey(memberId)] || "" : "";
  } catch (_) {
    return "";
  }
}

function writeTrainFocus(memberId, focusId) {
  try {
    const all = JSON.parse(localStorage.getItem(TRAIN_FOCUS_KEY) || "{}") || {};
    if (focusId) all[trainFocusKey(memberId)] = focusId;
    else delete all[trainFocusKey(memberId)];
    localStorage.setItem(TRAIN_FOCUS_KEY, JSON.stringify(all));
  } catch (_) {}
}

function playerCoachHtml(d) {
  const coach = d.coach || {};
  const notes = coach.notes || [];
  const training = trainingState.data;
  const focusList = training && training.enabled ? training.focus || [] : [];
  const focusName = (id) => focusList.find((f) => f.id === id)?.name || "";
  const suggested = (coach.suggested || []).filter((id) => focusList.some((f) => f.id === id));
  const noteIcon = { good: "✓", focus: "◎", info: "ⓘ" };
  const notesHtml = notes.length
    ? `<ul class="coach-notes">${notes
        .map(
          (n) => `
          <li class="coach-note is-${escapeHtml(n.tone)}">
            <span class="coach-note-mark" aria-hidden="true">${noteIcon[n.tone] || "•"}</span>
            <div>
              <p>${escapeHtml(n.text)}</p>
              ${n.question ? `<p class="coach-q">Tự hỏi: <em>${escapeHtml(n.question)}</em></p>` : ""}
              ${
                (n.focus || []).filter(focusName).length
                  ? `<div class="coach-note-links"><span class="coach-note-lead">Bài tập:</span>${n.focus
                      .filter(focusName)
                      .map((id) => `<button type="button" class="coach-link" data-coach-focus="${escapeHtml(id)}">${escapeHtml(focusName(id))} ›</button>`)
                      .join("")}</div>`
                  : ""
              }
            </div>
          </li>`
        )
        .join("")}</ul>`
    : `<p class="muted small">Chưa đủ trận để nhận xét. Lưu thêm vài trận có tỷ số từng ván, app sẽ chỉ ra ván nào hay thua và vì sao.</p>`;
  if (!focusList.length) {
    return `
      <section class="coach">
        <h4 class="coach-title"><img class="ico" src="/static/img/icons/coach.svg" alt="" aria-hidden="true" /> Các trận nói gì</h4>
        ${notesHtml}
        ${trainingState.error ? `<p class="muted small">Chưa tải được bài tập (${escapeHtml(trainingState.error)}).</p>` : training ? "" : `<p class="muted small">Đang tải bài tập…</p>`}
      </section>`;
  }
  const saved = readTrainFocus(d.member_id);
  const current = focusList.some((f) => f.id === saved) ? saved : suggested[0] || "";
  const chips = focusList
    .map((f) => {
      const isSuggested = suggested.includes(f.id);
      return `<button type="button" class="coach-chip${f.id === current ? " is-active" : ""}${isSuggested ? " is-suggested" : ""}" data-coach-focus="${escapeHtml(f.id)}" aria-pressed="${f.id === current}"${
        isSuggested ? ` title="Gợi ý từ các trận đã lưu"` : ""
      }>${isSuggested ? `<i class="coach-chip-dot" aria-hidden="true"></i>` : ""}${escapeHtml(f.name)}${isSuggested ? `<span class="sr-only"> (gợi ý)</span>` : ""}</button>`;
    })
    .join("");
  const focus = focusList.find((f) => f.id === current);
  const drills = focus
    ? `<div class="coach-drills" id="coach-drills">
        <p class="coach-why"><strong>${escapeHtml(focus.name)}:</strong> ${escapeHtml(focus.why)}</p>
        ${focus.drills
          .map(
            (dr, i) => `
            <article class="coach-drill">
              <h5><span class="coach-drill-no">${i + 1}</span>${escapeHtml(dr.title)}</h5>
              ${
                dr.term
                  ? `<p class="coach-drill-term"><span>Tên kỹ thuật</span> <strong>${escapeHtml(dr.term)}</strong>${
                      dr.term_en ? ` <em lang="en">${escapeHtml(dr.term_en)}</em>` : ""
                    }</p>`
                  : ""
              }
              <p>${escapeHtml(dr.how)}</p>
              ${coachDrillLinksHtml(dr)}
            </article>`
          )
          .join("")}
        <p class="muted small coach-foot">Không cần biết bài đó tên gì: bấm là TikTok tìm sẵn đúng tên kỹ thuật. Xem 2–3 clip ngắn, chọn người hướng dẫn chậm và rõ nhất. Tập 10–15 phút trước giờ đánh hiệu quả hơn tập dồn một lần.</p>
      </div>`
    : `<p class="muted small coach-pick-hint">Chọn một phần ở trên để xem 2 bài tập ngắn kèm video.</p>`;
  const channel = training.channel
    ? `<a class="coach-channel" href="${escapeHtml(training.channel)}" target="_blank" rel="noopener" data-train-channel="1">Theo dõi kênh mẹo cầu lông của SmashPay ›</a>`
    : "";
  return `
    <section class="coach" id="coach-corner">
      <h4 class="coach-title"><img class="ico" src="/static/img/icons/coach.svg" alt="" aria-hidden="true" /> Góc tập luyện</h4>
      ${notesHtml}
      <p class="coach-label">Muốn cải thiện phần nào?${
        suggested.length ? ` <small><i class="coach-chip-dot" aria-hidden="true"></i>gợi ý từ các trận của ${escapeHtml(d.name)}</small>` : ""
      }</p>
      <div class="coach-chips">${chips}</div>
      ${drills}
      ${channel}
    </section>`;
}

// Ready TikTok searches for one drill: the technique's right name, so a beginner does not
// need to know what it is called. A video the owner pinned (admin) comes first.
function coachDrillLinksHtml(dr) {
  const searches = Array.isArray(dr.searches) && dr.searches.length ? dr.searches : [{ label: "Tìm video", query: "", tiktok: dr.tiktok_search || dr.tiktok }];
  const pinned = dr.tiktok_chosen
    ? `<a class="btn btn-xs coach-tiktok" href="${escapeHtml(dr.tiktok)}" target="_blank" rel="noopener" data-train-video="tiktok_pin">
        <span class="coach-tiktok-mark" aria-hidden="true">♪</span> Video nhóm chọn</a>`
    : "";
  const chips = searches
    .map((s, k) => {
      const primary = k === 0 && !dr.tiktok_chosen;
      return `<a class="${primary ? "btn btn-xs coach-tiktok" : "coach-search-chip"}" href="${escapeHtml(s.tiktok)}" target="_blank" rel="noopener" data-train-video="tiktok_${k}"${
        s.query ? ` title="Tìm trên TikTok: ${escapeHtml(s.query)}"` : ""
      }>${primary ? `<span class="coach-tiktok-mark" aria-hidden="true">♪</span> ` : ""}${escapeHtml(s.label)}</a>`;
    })
    .join("");
  return `<div class="coach-drill-links">
      <span class="coach-search-lead">Tìm sẵn trên TikTok</span>
      ${pinned}${chips}
      <a class="coach-yt" href="${escapeHtml(dr.youtube)}" target="_blank" rel="noopener" data-train-video="youtube">▶ ${dr.youtube_chosen ? "Video YouTube" : "YouTube"}</a>
    </div>`;
}

function selectCoachFocus(focusId, scroll) {
  const memberId = playerState.data?.member_id;
  if (!memberId) return;
  writeTrainFocus(memberId, focusId);
  trackMonetizationEvent("training_open", String(focusId).slice(0, 40));
  renderPlayerProfile();
  if (scroll) {
    requestAnimationFrame(() => document.getElementById("coach-drills")?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  }
}

function renderPlayerProfile() {
  const body = document.getElementById("player-body");
  const title = document.getElementById("player-modal-title");
  if (!body) return;
  const d = playerState.data;
  if (!d) {
    if (title) title.textContent = "Hồ sơ người chơi";
    body.innerHTML = playerState.error
      ? `<div class="ranking-empty"><p>${escapeHtml(playerState.error)}</p><button type="button" class="btn btn-secondary btn-sm" onclick="openPlayerProfile(playerState.memberId)">Thử lại</button></div>`
      : `<p class="muted small">Đang tải hồ sơ…</p>`;
    return;
  }
  if (title) title.textContent = d.name;
  const rankRow = (rankingState.data?.ratings || []).find((r) => Number(r.member_id) === Number(d.member_id));
  if (!d.matches) {
    body.innerHTML = `
      <div class="ranking-empty">
        <p><strong>${escapeHtml(d.name)}</strong> chưa có trận nào được lưu.</p>
        <p class="muted small">Lưu kết quả từ Bảng điểm, bấm "Nhập trận" hoặc đánh Giải mini để bắt đầu có điểm (mọi người bắt đầu từ ${d.base_rating}).</p>
      </div>`;
    return;
  }
  const change = d.rating - d.base_rating;
  const streak = d.streak || {};
  // A losing run is told by the notes below (with a reason and drills), not by a slogan.
  const streakText = streak.length >= 2 && streak.kind === "W" ? `🔥 Đang thắng ${streak.length} trận liền` : "";
  const rec = d.records || {};
  const recLine = (label, r) =>
    r && r.played ? `<span><b>${label}</b> ${r.wins}/${r.played} thắng (${Math.round((100 * r.wins) / r.played)}%)</span>` : "";
  const chips = [
    playerPersonChip(d.best_partner, "partner"),
    playerPersonChip(d.toughest_opponent, "tough"),
    playerPersonChip(d.favourite_opponent, "easy"),
  ].join("");
  const pairTable = (rows, label) =>
    rows && rows.length
      ? `<div class="player-table">
          <h4>${label}</h4>
          <ul>${rows
            .map(
              (r) => `
              <li data-player-open="${Number(r.member_id)}" role="button" tabindex="0">
                <span>${escapeHtml(r.name)}</span>
                <span class="player-bar"><i style="width:${Math.max(4, r.win_rate)}%"></i></span>
                <b>${r.wins}/${r.played}</b>
              </li>`
            )
            .join("")}</ul>
        </div>`
      : "";
  const names = (side) => side.map((p) => escapeHtml(p.name)).join(" & ");
  const recent = (d.recent || [])
    .map((m) => {
      const onA = m.side_a.some((p) => Number(p.id) === Number(d.member_id));
      const won = (m.winner === "A") === onA;
      const pts = onA ? m.points_a : m.points_b;
      const mine = onA ? m.side_a : m.side_b;
      const theirs = onA ? m.side_b : m.side_a;
      const partner = mine.filter((p) => Number(p.id) !== Number(d.member_id));
      return `
        <li class="player-recent-row ${won ? "is-win" : "is-loss"}">
          <span class="player-recent-badge">${won ? "T" : "B"}</span>
          <span class="player-recent-main">
            <span>${partner.length ? `cùng ${names(partner)} ` : ""}gặp ${names(theirs)}</span>
            <small>${formatMatchTime(m.played_at)} · ${(m.set_scores || []).map(([a, b]) => (onA ? `${a}–${b}` : `${b}–${a}`)).join(", ")}</small>
          </span>
          ${rankingPointsHtml(pts)}
        </li>`;
    })
    .join("");
  body.innerHTML = `
    <div class="player-hero">
      <span class="avatar-circle player-avatar" style="${getAvatarStyle(d.name, d.member_id)}">${escapeHtml(getInitials(d.name))}</span>
      <div class="player-hero-main">
        <div class="player-hero-name">${escapeHtml(d.name)}${rankRow ? ` <span class="player-rank">#${rankRow.rank}</span>` : ""}${
          d.provisional ? ` <span class="badge badge-neutral rank-new">Mới</span>` : ""
        }</div>
        <div class="player-hero-stats">
          <span><strong>${d.rating}</strong> điểm${rankRow?.level ? ` · trình ~${escapeHtml(rankRow.level)}` : ""}</span>
          <span class="${change >= 0 ? "pts-up" : "pts-down"}">${change >= 0 ? "+" : "−"}${Math.abs(change)} từ đầu</span>
          <span>Cao nhất ${d.peak}</span>
        </div>
        <div class="player-hero-sub">${d.matches} trận · ${d.win_rate}% thắng${d.best_win_streak >= 2 ? ` · chuỗi thắng dài nhất ${d.best_win_streak}` : ""}</div>
      </div>
    </div>
    ${streakText ? `<div class="player-streak ${streak.kind === "W" ? "is-hot" : ""}">${streakText}</div>` : ""}
    <div class="player-chart-wrap">
      ${playerChartSvg(d.history || [], d.base_rating)}
      ${d.history_trimmed ? `<p class="muted small">Biểu đồ hiện các trận trong 30 ngày gần đây.</p>` : ""}
    </div>
    <div class="player-records">${recLine("Đánh đôi", rec.doubles)}${recLine("Đánh đơn", rec.singles)}</div>
    ${playerCoachHtml(d)}
    ${chips ? `<div class="player-chips">${chips}</div>` : `<p class="muted small">Đánh thêm vài trận (mỗi cặp từ ${d.min_pair_matches} trận) để app tìm ra đồng đội hợp nhất và đối thủ khó chơi.</p>`}
    <div class="player-tables">
      ${pairTable(d.partners, "Đánh cùng")}
      ${pairTable(d.opponents, "Đối đầu (thắng/gặp)")}
    </div>
    ${recent ? `<h4 class="player-recent-title">Trận gần đây</h4><ol class="player-recent">${recent}</ol>` : ""}`;
}

// Đợt 8.10: the level next to Elo. Elo is relative to the group (everyone starts at 1000),
// so 1000 stands for the group's usual level; each 100 points is one step on the scale.
function rankLevelNoteHtml(data) {
  const a = data.level_anchor;
  if (!a || !(data.ratings || []).some((r) => r.level)) return "";
  const from = a.from === "host" ? "trưởng nhóm chọn" : a.from === "sheet" ? "theo phiếu đăng ký gần nhất" : "mặc định";
  const bands = (a.bands || [])
    .map((b) => `${escapeHtml(b.level)} ${b.from == null ? `< ${b.to + 1}` : b.to == null ? `≥ ${b.from}` : `${b.from}–${b.to}`}`)
    .join(" · ");
  const pick =
    state.group?.role === "owner"
      ? `<label class="rank-anchor-pick">Trình chuẩn của nhóm
          <select data-level-anchor>
            <option value="" ${a.from !== "host" ? "selected" : ""}>Tự động${a.from !== "host" ? ` (${escapeHtml(a.level)})` : ""}</option>
            ${LEVEL_SCALE.map((l) => `<option value="${l}" ${a.from === "host" && a.level === l ? "selected" : ""}>${l}</option>`).join("")}
          </select></label>`
      : "";
  return `<div class="rank-level-note">
      <p class="muted small">Nhãn <strong>~${escapeHtml(a.level)}</strong> là trình ước theo Elo: 1000 điểm = trình chuẩn của nhóm (<strong>${escapeHtml(a.level)}</strong>, ${from}), mỗi 100 điểm lên / xuống một bậc. Chỉ hiện sau ${data.provisional_matches} trận.</p>
      <p class="muted small rank-bands">${bands}</p>
      ${pick}
    </div>`;
}

async function handleLevelAnchorChange(e) {
  const sel = e.target instanceof Element ? e.target.closest("[data-level-anchor]") : null;
  if (!sel) return;
  sel.disabled = true;
  try {
    await api("/api/group/level-anchor", { method: "PUT", body: JSON.stringify({ level: sel.value }) });
    showToast("Đã đổi trình chuẩn của nhóm");
    await loadRanking();
  } catch (err) {
    showToast(err.message);
    sel.disabled = false;
  }
}
document.addEventListener("change", handleLevelAnchorChange);

function renderRanking() {
  const body = document.getElementById("ranking-body");
  const refreshBtn = document.getElementById("btn-ranking-refresh");
  if (!body) return;
  if (refreshBtn) refreshBtn.classList.toggle("hidden", !state.group);
  if (!state.group) {
    body.innerHTML = `
      <div class="ranking-empty">
        <p>Vào nhóm để lưu kết quả các trận và xem bảng xếp hạng Elo của cả nhóm: ai đang lên phong độ, ai thắng nhiều nhất.</p>
        <button type="button" class="btn btn-primary btn-sm btn-gradient" onclick="openGroupGate(true)">🔑 Vào hoặc tạo nhóm</button>
      </div>`;
    return;
  }
  const data = rankingState.groupId === state.group.id ? rankingState.data : null;
  if (!data) {
    body.innerHTML = rankingState.error
      ? `<div class="ranking-empty"><p>${escapeHtml(rankingState.error)}</p><button type="button" class="btn btn-secondary btn-sm" onclick="loadRanking()">Thử lại</button></div>`
      : `<p class="muted small">Đang tải xếp hạng…</p>`;
    return;
  }
  if (!data.total_matches) {
    body.innerHTML = `
      <div class="ranking-empty">
        <div class="ranking-empty-icon">🏸</div>
        <p><strong>Chưa có trận nào được lưu.</strong></p>
        <p class="muted small">Đánh xong một trận trên Bảng điểm ở trên → bấm <strong>💾 Lưu kết quả cho nhóm</strong> → chọn ai đánh cho mỗi đội. Mọi người bắt đầu từ ${data.base_rating} điểm.</p>
      </div>`;
    return;
  }
  const medals = ["🥇", "🥈", "🥉"];
  const rows = (data.ratings || [])
    .map((r) => {
      const form = (r.form || [])
        .map((f) => `<i class="form-dot ${f === "W" ? "form-win" : "form-loss"}" title="${f === "W" ? "Thắng" : "Thua"}"></i>`)
        .join("");
      return `
        <li class="rank-row${r.rank <= 3 ? ` rank-top rank-top-${r.rank}` : ""}" data-player="${Number(r.member_id)}" role="button" tabindex="0" title="Xem hồ sơ ${escapeHtml(r.name)}">
          <span class="rank-pos">${r.rank <= 3 ? medals[r.rank - 1] : `#${r.rank}`}</span>
          <span class="avatar-circle rank-avatar" style="${getAvatarStyle(r.name, r.member_id)}">${escapeHtml(getInitials(r.name))}</span>
          <span class="rank-main">
            <span class="rank-name">${escapeHtml(r.name)}${khaiXuanBadgeHtml(r.member_id)}${
              r.provisional ? ` <span class="badge badge-neutral rank-new" title="Chưa đủ ${data.provisional_matches} trận, điểm còn dao động">Mới</span>` : ""
            }</span>
            <span class="rank-meta">${r.matches} trận · ${r.win_rate}% thắng <span class="rank-form" title="Phong độ ${(r.form || []).length} trận gần nhất (mới nhất bên phải)">${form}</span></span>
          </span>
          <span class="rank-score"><strong class="rank-rating" title="Điểm cao nhất: ${r.peak}">${r.rating}</strong>${
            r.level ? `<span class="rank-level" title="Trình ước theo điểm Elo, so với trình chuẩn của nhóm">~${escapeHtml(r.level)}</span>` : ""
          }</span>
          <span class="rank-chevron" aria-hidden="true">›</span>
        </li>`;
    })
    .join("");
  const view = rankingView(data);
  const progressRows = (data.progress || [])
    .map((r) => {
      const up = r.change > 0;
      return `
        <li class="rank-row prog-row${up && r.rank <= 3 ? ` rank-top rank-top-${r.rank}` : ""}" data-player="${Number(r.member_id)}" role="button" tabindex="0" title="Xem hồ sơ và góc tập luyện của ${escapeHtml(r.name)}">
          <span class="rank-pos">${up && r.rank <= 3 ? medals[r.rank - 1] : `#${r.rank}`}</span>
          <span class="avatar-circle rank-avatar" style="${getAvatarStyle(r.name, r.member_id)}">${escapeHtml(getInitials(r.name))}</span>
          <span class="rank-main">
            <span class="rank-name">${escapeHtml(r.name)}${khaiXuanBadgeHtml(r.member_id)}</span>
            <span class="rank-meta">${r.matches} trận · thắng ${r.wins}</span>
          </span>
          <strong class="prog-change ${up ? "is-up" : "is-flat"}" title="Điểm cộng/trừ trong ${data.progress_days} ngày qua">${up ? "+" : r.change < 0 ? "−" : "±"}${Math.abs(r.change)}</strong>
          <span class="rank-chevron" aria-hidden="true">›</span>
        </li>`;
    })
    .join("");
  const idleCount = Math.max(0, (data.ratings || []).length - (data.progress || []).length);
  const viewToggle = (data.progress || []).length
    ? `<div class="rank-view-toggle" role="tablist" aria-label="Chọn bảng xếp hạng">
        <button type="button" role="tab" class="${view === "progress" ? "is-active" : ""}" aria-selected="${view === "progress"}" onclick="setRankingView('progress')">🌱 Tiến bộ ${data.progress_days} ngày</button>
        <button type="button" role="tab" class="${view === "elo" ? "is-active" : ""}" aria-selected="${view === "elo"}" onclick="setRankingView('elo')">🏆 Điểm Elo</button>
      </div>`
    : `<p class="muted small rank-view-note">${data.progress_days} ngày qua chưa có trận nào được lưu, nên bảng Tiến bộ đang trống.</p>`;
  const board =
    view === "progress"
      ? `<p class="muted small prog-note">Ai cũng bắt đầu từ 0 trong ${data.progress_days} ngày này: người mới và người đánh lâu năm so với nhau bằng mức <strong>tiến bộ</strong>, không phải trình độ. Thắng đội mạnh hơn mình được cộng nhiều nhất.</p>
        <ol class="rank-list prog-list">${progressRows}</ol>
        ${idleCount > 0 ? `<p class="muted small ranking-unranked">${idleCount} người chưa đánh trận nào trong ${data.progress_days} ngày qua.</p>` : ""}`
      : `<ol class="rank-list">${rows}</ol>${rankLevelNoteHtml(data)}`;
  const names = (side) => side.map((p) => escapeHtml(p.name)).join(" & ");
  let nextUndoExpiry = 0;
  const matchAction = (m) => {
    const left = matchUndoSecondsLeft(m);
    if (left > 0) {
      nextUndoExpiry = nextUndoExpiry ? Math.min(nextUndoExpiry, left) : left;
      const minutes = Math.max(1, Math.ceil(left / 60));
      return `<button type="button" class="btn btn-secondary btn-xs match-undo-btn" onclick="undoSavedMatch(${Number(m.id)}, { fromList: true })" title="Máy này vừa lưu trận này. Hoàn tác được trong ${minutes} phút nữa.">↩ Hoàn tác <span class="match-undo-left">${minutes}′</span></button>`;
    }
    return `<button type="button" class="btn btn-ghost-danger btn-xs owner-only" onclick="deleteMatch(${Number(m.id)})">Xóa</button>`;
  };
  const matchRows = (data.matches || [])
    .map(
      (m) => `
        <li class="match-row${matchUndoSecondsLeft(m) > 0 ? " is-undoable" : ""}">
          <div class="match-line">
            <span class="match-side${m.winner === "A" ? " is-winner" : ""}">${m.winner === "A" ? "🏆 " : ""}${names(m.side_a)} ${rankingPointsHtml(m.points_a)}</span>
            <span class="match-score">${m.sets_a}–${m.sets_b}</span>
            <span class="match-side match-side-b${m.winner === "B" ? " is-winner" : ""}">${rankingPointsHtml(m.points_b)} ${names(m.side_b)}${m.winner === "B" ? " 🏆" : ""}</span>
          </div>
          <div class="match-sub">
            <span>${formatMatchTime(m.played_at)} · ${(m.set_scores || []).map(([a, b]) => `${a}–${b}`).join(", ")}</span>
            ${matchAction(m)}
          </div>
        </li>`
    )
    .join("");
  const more =
    data.visible_matches > (data.matches || []).length
      ? `<button type="button" class="btn btn-secondary btn-xs ranking-more" onclick="loadMoreMatches()">Xem thêm trận cũ</button>`
      : "";
  const isOwner = state.group.role === "owner";
  const locked = data.older_hidden
    ? `<div class="ranking-locked">🔒 ${data.older_hidden} trận cũ hơn ${data.history_days} ngày chỉ hiện với nhóm PRO. Điểm xếp hạng vẫn tính đủ mọi trận.${
        isOwner && typeof openProModal === "function"
          ? ` <button type="button" class="btn btn-secondary btn-xs" onclick="openProModal('ranking')">⭐ Xem gói PRO</button>`
          : ""
      }</div>`
    : "";
  const unranked = (state.members || []).length - (data.ratings || []).length;
  const latestUndo = (data.matches || []).find((m) => matchUndoSecondsLeft(m) > 0);
  const undoStrip = latestUndo
    ? `<div class="ranking-undo">
        <span>↩ Máy này vừa lưu <strong>${names(latestUndo.side_a)}</strong> ${latestUndo.sets_a}–${latestUndo.sets_b} <strong>${names(latestUndo.side_b)}</strong>. Lưu nhầm? Hoàn tác được trong ${Math.max(1, Math.ceil(matchUndoSecondsLeft(latestUndo) / 60))} phút.</span>
        <button type="button" class="btn btn-secondary btn-xs" onclick="undoSavedMatch(${Number(latestUndo.id)}, { fromList: true })">Hoàn tác</button>
      </div>`
    : "";
  body.innerHTML = `
    ${undoStrip}
    ${viewToggle}
    ${board}
    <p class="muted small ranking-tip">Bấm vào một người để xem biểu đồ điểm, nhận xét từ các trận và bài tập gợi ý.</p>
    ${unranked > 0 ? `<p class="muted small ranking-unranked">${unranked} thành viên chưa có trận nào được lưu.</p>` : ""}
    <details class="ranking-history"${rankingState.historyOpen ? " open" : ""} ontoggle="rankingState.historyOpen = this.open">
      <summary>📜 Lịch sử trận (${data.visible_matches})</summary>
      <ol class="match-list">${matchRows}</ol>
      ${more}
      ${locked}
    </details>
    <details class="ranking-help">
      <summary>ⓘ Điểm Elo tính thế nào?</summary>
      <p><strong>Tiến bộ ${data.progress_days} ngày</strong> cộng các điểm Elo được/mất trong ${data.progress_days} ngày gần nhất, nên ai đánh nhiều và thắng được đội mạnh hơn mình sẽ lên cao, dù điểm Elo tổng còn thấp.</p>
      <p>Ai cũng bắt đầu ${data.base_rating} điểm. Sau mỗi trận, đội thắng được cộng và đội thua bị trừ cùng số điểm (tối đa ${data.k_factor}). Thắng đội mạnh hơn mình được cộng nhiều, thắng đội yếu hơn chỉ được ít. Đánh đôi tính theo điểm trung bình của cặp, hai người cùng lên/xuống như nhau. “Mới” = chưa đủ ${data.provisional_matches} trận nên điểm còn dao động. Xóa một trận thì cả bảng được tính lại từ đầu. Lưu nhầm thì máy vừa lưu hoàn tác được trong ${Math.round((data.undo_window_seconds || 600) / 60)} phút; sau đó chỉ chủ nhóm xóa được.</p>
    </details>`;
  // Refresh the "còn N′" labels each minute and drop the undo once it runs out.
  clearTimeout(rankingState.undoTimer);
  if (nextUndoExpiry > 0) {
    rankingState.undoTimer = setTimeout(renderRanking, Math.min(60, nextUndoExpiry) * 1000 + 250);
  }
}

function bindRankingEvents() {
  document.getElementById("btn-sb-win-save")?.addEventListener("click", () => {
    if (activeTournamentLink()) {
      if (!currentMatchSaved()) return saveTournamentFromScoreboard();
      if (scoreState.isFullscreen) toggleScoreboardFullscreen();
      openTournamentModal();
      return;
    }
    if (currentMatchSaved()) goToRanking();
    else openSaveMatchModal("match");
  });
  document.getElementById("btn-sb-set-save")?.addEventListener("click", () => openSaveMatchModal("set"));
  document.getElementById("form-save-match")?.addEventListener("submit", submitSaveMatch);
  document.getElementById("btn-ranking-refresh")?.addEventListener("click", () => loadRanking());
  document.querySelectorAll('input[name="match_mode"]').forEach((radio) => {
    radio.addEventListener("change", (e) => {
      const picks = saveMatchPicks();
      rankingState.mode = Number(e.target.value) === 1 ? 1 : 2;
      renderSaveMatchSides(picks);
    });
  });
  document.getElementById("btn-open-manual-match")?.addEventListener("click", openManualMatchModal);
  const rankingBody = document.getElementById("ranking-body");
  rankingBody?.addEventListener("click", (e) => {
    const row = e.target.closest("[data-player]");
    if (row) openPlayerProfile(Number(row.dataset.player));
  });
  rankingBody?.addEventListener("keydown", (e) => {
    const row = e.target.closest("[data-player]");
    if (row && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      openPlayerProfile(Number(row.dataset.player));
    }
  });
  document.getElementById("player-body")?.addEventListener("click", (e) => {
    const other = e.target.closest("[data-player-open]");
    if (other) return openPlayerProfile(Number(other.dataset.playerOpen));
    const focusBtn = e.target.closest("[data-coach-focus]");
    if (focusBtn) return selectCoachFocus(focusBtn.dataset.coachFocus, focusBtn.classList.contains("coach-link"));
    const video = e.target.closest("[data-train-video]");
    if (video) {
      const kind = video.dataset.trainVideo;
      return trackMonetizationEvent("training_video", /^(youtube|tiktok_pin|tiktok_[0-2])$/.test(kind) ? kind : "tiktok");
    }
    if (e.target.closest("[data-train-channel]")) trackMonetizationEvent("social_click", "training");
  });
  document.getElementById("save-match-summary")?.addEventListener("input", () => {
    if (rankingState.saveContext === "manual") refreshManualMatchState();
  });
  renderMatchSaveButtons();
  renderRanking();
  bindPairingEvents();
}

// =========================================
// BALANCED PAIRING & COURT ROTATION (CHIA CẶP CÂN SỨC)
// =========================================

const PAIRING_KEY = "smashpay.pairing"; // per group: { day, present, courts, mode, round, sat_out, played, partners, plan, locked }
const pairingState = { busy: false, error: "" };

function pairingDay() {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 10);
}

function readPairing() {
  const blank = { day: pairingDay(), present: [], courts: 1, mode: "doubles", round: 0, sat_out: {}, played: {}, partners: [], plan: null, locked: false };
  if (!state.group) return blank;
  let saved = null;
  try {
    const all = JSON.parse(localStorage.getItem(PAIRING_KEY) || "{}");
    saved = all && typeof all === "object" ? all[state.group.id] : null;
  } catch (_) {}
  if (!saved || typeof saved !== "object") return blank;
  const known = new Set((state.members || []).map((m) => Number(m.id)));
  const out = { ...blank, ...saved };
  out.present = (Array.isArray(saved.present) ? saved.present : []).map(Number).filter((id) => known.has(id));
  out.courts = Math.min(8, Math.max(1, Number(saved.courts) || 1));
  out.mode = saved.mode === "singles" ? "singles" : "doubles";
  if (saved.day !== blank.day) {
    // A new evening: keep who usually comes and the court count, clear the rotation.
    Object.assign(out, { day: blank.day, round: 0, sat_out: {}, played: {}, partners: [], plan: null, locked: false });
  }
  return out;
}

function writePairing(data, opts = {}) {
  if (!state.group) return;
  try {
    const all = JSON.parse(localStorage.getItem(PAIRING_KEY) || "{}") || {};
    all[state.group.id] = data;
    localStorage.setItem(PAIRING_KEY, JSON.stringify(all));
  } catch (_) {}
  if (!opts.fromServer) pushPairingBoard();
}

// ----- Đợt 8.5 Hàng chờ chung trên mọi máy, "Đến lượt bạn" -----
const boardState = { groupId: null, version: 0, timer: null, pushTimer: null, busy: false, told: "" };

function boardHeaders() {
  // The device key lets the server skip pushing "Đến lượt bạn" to the phone that made the change.
  return authHeaders({ "Content-Type": "application/json", "X-Device-Key": signupDeviceKey() });
}

function pushPairingBoard() {
  if (!state.group) return;
  clearTimeout(boardState.pushTimer);
  boardState.pushTimer = setTimeout(sendPairingBoard, 300);
}

async function sendPairingBoard() {
  if (!state.group) return;
  const groupId = state.group.id;
  const data = readPairing();
  try {
    const res = await fetch("/api/pairing-board", {
      method: "PUT",
      headers: boardHeaders(),
      body: JSON.stringify({ data, base_version: boardState.groupId === groupId ? boardState.version : 0 }),
    });
    const body = await res.json().catch(() => ({}));
    if (!state.group || state.group.id !== groupId) return;
    if (res.ok) {
      boardState.groupId = groupId;
      boardState.version = Number(body.version) || boardState.version;
    } else if (res.status === 409 && body.board) {
      adoptPairingBoard(body.board);
      showToast("Máy khác vừa đổi hàng chờ — đã cập nhật theo máy đó");
    }
  } catch (_) {}
}

function adoptPairingBoard(board) {
  if (!state.group || !board) return;
  boardState.groupId = state.group.id;
  boardState.version = Number(board.version) || 0;
  if (board.data && typeof board.data === "object") {
    writePairing({ ...readPairing(), ...board.data }, { fromServer: true });
    renderCourtQueue();
    if (!document.getElementById("modal-pairing")?.classList.contains("hidden")) renderPairing();
    tellMyTurn();
  }
}

async function syncPairingBoard() {
  if (!state.group || boardState.busy || document.hidden) return;
  const groupId = state.group.id;
  boardState.busy = true;
  try {
    const res = await fetch("/api/pairing-board", { headers: boardHeaders() });
    if (!res.ok) return;
    const board = await res.json();
    if (!state.group || state.group.id !== groupId) return;
    const fresh = boardState.groupId !== groupId;
    if (board.data && (fresh || Number(board.version) > boardState.version)) {
      adoptPairingBoard(board);
    } else if (fresh) {
      boardState.groupId = groupId;
      boardState.version = Number(board.version) || 0;
      // This phone ran tonight's rotation before the queue was shared: share it now.
      const local = readPairing();
      if (!board.data && (local.round || local.plan)) pushPairingBoard();
    }
  } catch (_) {
  } finally {
    boardState.busy = false;
  }
}

// "Đến lượt bạn lên Sân 2": in the app, for the name this phone chose (Bạn là ai).
// Phones that are closed get nothing until Web Push is approved (pywebpush, Đợt 4.8).
function tellMyTurn() {
  const me = getMe();
  const data = readPairing();
  if (!me || !data.locked || !data.plan) return;
  const court = (data.plan.courts || []).find((c) => [...c.side_a, ...c.side_b].some((p) => Number(p.id) === me));
  if (!court) return;
  const key = `${state.group.id}:${data.day}:${data.round}:${court.court}`;
  if (boardState.told === key || sessionStorage.getItem("smashpay.toldTurn") === key) return;
  boardState.told = key;
  sessionStorage.setItem("smashpay.toldTurn", key);
  showToast(`🏸 Đến lượt bạn lên Sân ${court.court}!`);
  try {
    navigator.vibrate?.([120, 60, 120]);
  } catch (_) {}
}

// ----- Đợt 8.5 Web Push: "Đến lượt bạn" kể cả khi đã tắt app -----
// The browser asks for permission ONLY after "Bật báo" is tapped. The server sends the push
// when the shared queue puts this phone's name (Bạn là ai) on a court; push stays hidden
// until the site owner sets the VAPID key on the server.
const pushState = { groupId: null, enabled: false, publicKey: "", subscribed: false, memberId: null, busy: false, note: "" };

function pushHeaders() {
  return authHeaders({ "Content-Type": "application/json", "X-Device-Key": signupDeviceKey() });
}

function pushSupport() {
  if ("serviceWorker" in navigator && "PushManager" in window && "Notification" in window) return "ok";
  const ua = navigator.userAgent || "";
  const ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const standalone = window.matchMedia?.("(display-mode: standalone)").matches || navigator.standalone === true;
  return ios && !standalone ? "ios-install" : "no";
}

function vapidKeyBytes(key) {
  const pad = "=".repeat((4 - (key.length % 4)) % 4);
  const raw = atob((key + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

function sameServerKey(sub, key) {
  const have = sub?.options?.applicationServerKey;
  if (!have) return true;
  const a = new Uint8Array(have);
  const b = vapidKeyBytes(key);
  return a.length === b.length && a.every((v, i) => v === b[i]);
}

async function loadPushState() {
  if (!state.group) return;
  const groupId = state.group.id;
  try {
    const res = await fetch("/api/push/me", { headers: pushHeaders() });
    if (!res.ok) return;
    const body = await res.json();
    if (!state.group || state.group.id !== groupId) return;
    Object.assign(pushState, {
      groupId,
      enabled: Boolean(body.enabled),
      publicKey: body.public_key || "",
      subscribed: Boolean(body.subscribed),
      memberId: body.member_id || null,
    });
    // Permission taken back in the browser settings: show it as off, not as a dead "on".
    if (pushState.subscribed && pushSupport() === "ok" && Notification.permission !== "granted") pushState.subscribed = false;
  } catch (_) {}
  renderPushCard();
}

function pushMeSelect() {
  const options = (state.members || [])
    .slice()
    .sort((a, b) => String(a.name).localeCompare(String(b.name), "vi"))
    .map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`)
    .join("");
  return `<select id="push-me-select" aria-label="Bạn là ai trong nhóm"><option value="">Chọn tên của bạn…</option>${options}</select>`;
}

function renderPushCard() {
  const box = document.getElementById("pairing-push");
  if (!box) return;
  const support = pushSupport();
  if (!state.group || !pushState.enabled || pushState.groupId !== state.group.id || support === "no") {
    box.classList.add("hidden");
    return;
  }
  box.classList.remove("hidden");
  const bell = iconImg("bell", "ico");
  const me = getMe();
  let html;
  if (support === "ios-install") {
    html = `<p>${bell} <strong>Báo “Đến lượt bạn” kể cả khi tắt app:</strong> trên iPhone bấm Chia sẻ → <em>Thêm vào MH chính</em>, rồi mở SmashPay từ biểu tượng đó để bật.</p>`;
  } else if (pushState.subscribed) {
    html = `<p>${bell} Máy này được báo khi <strong>${escapeHtml(pairingMemberName(pushState.memberId))}</strong> tới lượt, kể cả khi đã tắt app.</p>
      <div class="pairing-push-actions"><button type="button" class="pill-btn-action" data-push="test">Thử báo</button><button type="button" class="pill-btn-action" data-push="off">Tắt báo</button></div>`;
  } else if (Notification.permission === "denied") {
    html = `<p>${bell} Trình duyệt đang chặn thông báo của SmashPay. Mở cài đặt trang (ổ khóa cạnh địa chỉ) → cho phép <em>Thông báo</em>, rồi tải lại trang.</p>`;
  } else if (!me) {
    html = `<p>${bell} <strong>Báo “Đến lượt bạn” kể cả khi tắt app</strong> — chọn tên của bạn trước:</p>${pushMeSelect()}`;
  } else {
    html = `<p>${bell} <strong>Báo khi ${escapeHtml(pairingMemberName(me))} tới lượt</strong>, kể cả khi đã tắt app. Máy sẽ hỏi cho phép thông báo một lần.</p>
      <div class="pairing-push-actions"><button type="button" class="pill-btn-action is-primary" data-push="on" ${pushState.busy ? "disabled" : ""}>Bật báo</button></div>`;
  }
  box.innerHTML = html + (pushState.note ? `<p class="small muted">${escapeHtml(pushState.note)}</p>` : "");
}

async function enablePush() {
  const me = getMe();
  if (!me || pushState.busy) return;
  pushState.busy = true;
  pushState.note = "";
  try {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
      pushState.note = "Chưa cho phép thông báo nên chưa bật được.";
      trackMonetizationEvent("push", "denied");
      return;
    }
    const reg = await navigator.serviceWorker.ready;
    let sub = await reg.pushManager.getSubscription();
    if (sub && !sameServerKey(sub, pushState.publicKey)) {
      await sub.unsubscribe().catch(() => {});
      sub = null;
    }
    if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: vapidKeyBytes(pushState.publicKey) });
    const json = sub.toJSON();
    const res = await fetch("/api/push/subscribe", {
      method: "POST",
      headers: pushHeaders(),
      body: JSON.stringify({ member_id: me, endpoint: json.endpoint, keys: json.keys }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.detail || "Chưa bật được báo.");
    pushState.subscribed = true;
    pushState.memberId = me;
    showToast("🔔 Đã bật báo khi tới lượt bạn.");
    trackMonetizationEvent("push", "on");
  } catch (err) {
    pushState.note = err.message || "Chưa bật được báo.";
  } finally {
    pushState.busy = false;
    renderPushCard();
  }
}

async function disablePush() {
  if (pushState.busy) return;
  pushState.busy = true;
  try {
    // The browser subscription stays (this phone may be told for another group); the server
    // simply stops sending for this group.
    await fetch("/api/push/subscribe", { method: "DELETE", headers: pushHeaders(), body: JSON.stringify({ endpoint: "" }) });
    Object.assign(pushState, { subscribed: false, memberId: null, note: "" });
    showToast("Đã tắt báo trên máy này.");
    trackMonetizationEvent("push", "off");
  } catch (_) {
  } finally {
    pushState.busy = false;
    renderPushCard();
  }
}

async function testPush() {
  try {
    const res = await fetch("/api/push/test", { method: "POST", headers: pushHeaders() });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.detail || "Chưa gửi thử được.");
    if (body.result === "ok") showToast("Đã gửi thử — xem thông báo trên máy nhé.");
    else if (body.result === "gone") {
      pushState.subscribed = false;
      showToast("Máy này đã thôi nhận báo — bấm Bật báo lại.");
    } else showToast("Chưa gửi được, thử lại sau ít phút.");
    trackMonetizationEvent("push", "test");
  } catch (err) {
    showToast(err.message);
  }
  renderPushCard();
}

function handlePushAction(action) {
  if (action === "on") return enablePush();
  if (action === "off") return disablePush();
  if (action === "test") return testPush();
}

// The notification opens /?luot=1: land on Trên sân, where the queue is.
function openTurnFromPush() {
  const params = new URLSearchParams(location.search);
  if (!params.has("luot")) return;
  params.delete("luot");
  const q = params.toString();
  history.replaceState(null, "", location.pathname + (q ? `?${q}` : "") + location.hash);
  switchTab("scoreboard");
}

function boardPollDelay() {
  const onCourtTab = document.getElementById("tab-scoreboard")?.classList.contains("active");
  const popupOpen = !document.getElementById("modal-pairing")?.classList.contains("hidden");
  return onCourtTab || popupOpen ? 4000 : 20000;
}

function startBoardPolling() {
  clearTimeout(boardState.timer);
  // A tick still waiting on the network when this runs again must not start a second loop.
  const run = (boardState.run = (boardState.run || 0) + 1);
  const tick = async () => {
    await syncPairingBoard();
    if (run !== boardState.run) return;
    boardState.timer = setTimeout(tick, boardPollDelay());
  };
  boardState.timer = setTimeout(tick, 600);
}

function openPairingModal() {
  if (!state.group) {
    openGroupGate(true);
    return;
  }
  const data = readPairing();
  if (!data.present.length) {
    data.present = (state.members || []).filter((m) => m.is_regular).map((m) => Number(m.id));
    writePairing(data);
  }
  pairingState.error = "";
  renderPairing();
  renderPushCard();
  loadPushState();
  openModal("modal-pairing");
  trackMonetizationEvent("pairing_open", "scoreboard");
}

function pairingMemberName(id) {
  return (state.members || []).find((m) => Number(m.id) === Number(id))?.name || `TV #${id}`;
}

// ----- Đợt 8.4 Ghim cặp / tách người (luật của nhóm, lưu ở máy chủ) -----
const pairingRuleState = { groupId: null, rules: [] };

async function loadPairingRules() {
  if (!state.group) return;
  const groupId = state.group.id;
  try {
    const data = await api("/api/matches/pairing-rules");
    if (state.group && state.group.id === groupId) {
      pairingRuleState.groupId = groupId;
      pairingRuleState.rules = data.rules || [];
      renderPairingRules();
    }
  } catch (_) {}
}

function renderPairingRules() {
  const body = document.getElementById("pairing-rules-body");
  if (!body) return;
  const rules = pairingRuleState.groupId === state.group?.id ? pairingRuleState.rules : [];
  const owner = state.group?.role === "owner";
  const count = document.getElementById("pairing-rules-count");
  if (count) count.textContent = rules.length ? `· ${rules.length}` : "";
  const list = rules.length
    ? `<ul class="pairing-rule-list">${rules
        .map(
          (r) => `<li class="rule-chip rule-${r.kind === "together" ? "together" : "apart"}">${iconImg(r.kind === "together" ? "together" : "apart", "rule-chip-ico")}<span><b>${escapeHtml(r.a_name)}</b> ${
            r.kind === "together" ? "luôn chung đội với" : "không chung đội với"
          } <b>${escapeHtml(r.b_name)}</b></span>${
            owner ? `<button type="button" class="rule-chip-x" data-pairing-rule-del="${r.a_id}-${r.b_id}" aria-label="Bỏ luật này">&times;</button>` : ""
          }</li>`
        )
        .join("")}</ul>`
    : `<p class="muted small">Chưa có luật nào. VD: vợ chồng luôn chung đội, hai tay vợt mạnh nhất không chung đội.</p>`;
  // Singles has no teammates: pinned / split pairs simply don't apply (owner report 15/12/2026).
  const singlesNote =
    rules.length && readPairing().mode === "singles"
      ? `<p class="rule-singles-note">Đang chọn <b>Đánh đơn</b> nên luật ghim / tách không dùng. Chọn <b>Đánh đôi</b> để app giữ đúng các cặp này.</p>`
      : "";
  const options = (state.members || [])
    .filter((m) => m.is_active !== 0)
    .map((m) => `<option value="${Number(m.id)}">${escapeHtml(m.name)}</option>`)
    .join("");
  body.innerHTML = `${singlesNote}${list}${
    owner
      ? `<div class="pairing-rule-form">
          <div class="rule-pick">
            <select id="pairing-rule-a" aria-label="Người thứ nhất"><option value="">Người 1</option>${options}</select>
            <span class="rule-and" aria-hidden="true">&amp;</span>
            <select id="pairing-rule-b" aria-label="Người thứ hai"><option value="">Người 2</option>${options}</select>
          </div>
          <div class="rule-choices">
            <button type="button" class="rule-choice rule-choice-together" data-pairing-rule-add="together">
              ${iconImg("together", "rule-choice-ico")}<span><strong>Luôn chung đội</strong><small>Cùng lên sân, cùng chờ</small></span>
            </button>
            <button type="button" class="rule-choice rule-choice-apart" data-pairing-rule-add="apart">
              ${iconImg("apart", "rule-choice-ico")}<span><strong>Không chung đội</strong><small>Luôn ở hai phe</small></span>
            </button>
          </div>
        </div>
        <p class="muted small">Chỉ áp cho đánh đôi. Cặp đã ghim cùng lên sân hoặc cùng chờ. Không giữ được luật thì app báo ngay dưới kết quả.</p>`
      : `<p class="muted small">Host đặt luật; khi xếp lượt app tự giữ.</p>`
  }`;
}

async function changePairingRule(method, path, body) {
  try {
    const data = await api(path, { method, body: body ? JSON.stringify(body) : undefined });
    pairingRuleState.groupId = state.group.id;
    pairingRuleState.rules = data.rules || [];
    renderPairingRules();
    showToast(method === "DELETE" ? "Đã bỏ luật" : "Đã lưu luật — lượt sau app giữ ✓");
  } catch (err) {
    showToast(err.message);
  }
}

document.addEventListener("click", (e) => {
  const add = e.target.closest?.("[data-pairing-rule-add]");
  if (add) {
    const a = Number(document.getElementById("pairing-rule-a")?.value) || 0;
    const b = Number(document.getElementById("pairing-rule-b")?.value) || 0;
    if (!a || !b || a === b) return showToast("Chọn 2 người khác nhau");
    return changePairingRule("POST", "/api/matches/pairing-rules", { a_id: a, b_id: b, kind: add.dataset.pairingRuleAdd });
  }
  const del = e.target.closest?.("[data-pairing-rule-del]");
  if (del) {
    const [a, b] = del.dataset.pairingRuleDel.split("-");
    changePairingRule("DELETE", `/api/matches/pairing-rules/${Number(a)}/${Number(b)}`);
  }
});

function renderPairing() {
  const data = readPairing();
  renderPairingRules();
  if (pairingRuleState.groupId !== state.group?.id) loadPairingRules();
  const chips = document.getElementById("pairing-chips");
  if (chips) {
    const present = new Set(data.present);
    chips.innerHTML = (state.members || [])
      .map((m) => {
        const on = present.has(Number(m.id));
        return `<button type="button" class="chip ${on ? "selected" : ""}" data-pairing-member="${m.id}" aria-pressed="${on}">${escapeHtml(m.name)}</button>`;
      })
      .join("") || `<span class="muted small">Nhóm chưa có thành viên. Thêm người ở tab Thành viên trước.</span>`;
  }
  const count = document.getElementById("pairing-count");
  if (count) count.textContent = `${data.present.length} người`;
  const courts = document.getElementById("pairing-courts");
  if (courts) courts.textContent = String(data.courts);
  document.querySelectorAll("[data-pairing-mode]").forEach((btn) => {
    const on = btn.dataset.pairingMode === data.mode;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  renderPairingResult(data);
}

// ----- Hàng chờ lên sân + số trận mỗi người (Đợt 5.2) -----
// The same order the planner uses: on court now last, then who waited most rounds,
// then who played fewest matches tonight.
function pairingQueue(data) {
  const onCourt = new Set(
    data.locked && data.plan ? data.plan.courts.flatMap((c) => [...c.side_a, ...c.side_b].map((p) => Number(p.id))) : []
  );
  return data.present
    .map((id) => ({
      id,
      name: pairingMemberName(id),
      played: Number(data.played[id]) || 0,
      waited: Number(data.sat_out[id]) || 0,
      on: onCourt.has(id),
    }))
    .sort((a, b) => a.on - b.on || b.waited - a.waited || a.played - b.played || a.name.localeCompare(b.name, "vi"));
}

function pairingCountsHtml(queue) {
  if (!queue.length) return "";
  const least = Math.min(...queue.map((p) => p.played));
  const most = Math.max(...queue.map((p) => p.played));
  const chips = [...queue]
    .sort((a, b) => a.name.localeCompare(b.name, "vi"))
    .map(
      (p) =>
        `<span class="cq-chip ${most - least >= 2 && p.played === least ? "is-low" : ""} ${p.on ? "is-on" : ""}">${escapeHtml(p.name)} <b>${p.played}</b></span>`
    )
    .join("");
  const gap =
    most - least >= 2
      ? `<p class="cq-note">Chênh ${most - least} trận: lượt sau app ưu tiên người đánh ít.</p>`
      : `<p class="cq-note muted">Số trận mỗi người tối nay. Người chờ lâu, đánh ít lên sân trước.</p>`;
  return `<div class="cq-counts">${chips}</div>${gap}`;
}

function renderCourtQueue() {
  const box = document.getElementById("court-queue");
  if (!box) return;
  const data = readPairing();
  if (!state.group || (!data.round && !data.plan)) {
    box.classList.add("hidden");
    return;
  }
  const queue = pairingQueue(data);
  const perCourt = data.mode === "singles" ? 2 : 4;
  const who = (side) => side.map((p) => escapeHtml(p.name || pairingMemberName(p.id))).join(" + ");
  const courts = data.locked && data.plan ? data.plan.courts : [];
  const next = queue.filter((p) => !p.on).slice(0, perCourt);
  box.classList.remove("hidden");
  box.innerHTML = `
    <div class="cq-head"><strong>Tối nay · ${data.round ? `đã chốt ${data.round} lượt` : "chưa chốt lượt nào"}</strong>
      <button type="button" class="link-btn" data-open-pairing>Chia cặp →</button></div>
    ${courts.map((c) => `<p class="cq-line"><span>Sân ${c.court}</span>${who(c.side_a)} <em>vs</em> ${who(c.side_b)}</p>`).join("")}
    ${
      next.length
        ? `<p class="cq-line cq-next"><span>Lên tiếp</span>${next
            .map((p) => `${escapeHtml(p.name)}${p.waited ? ` <small>(chờ ${p.waited} lượt)</small>` : ""}`)
            .join(", ")}</p>`
        : ""
    }
    ${pairingCountsHtml(queue)}`;
}

function renderPairingResult(data) {
  renderCourtQueue();
  const box = document.getElementById("pairing-result");
  const planBtn = document.getElementById("btn-pairing-plan");
  if (planBtn) {
    planBtn.disabled = pairingState.busy;
    // An unlocked plan is on screen: its own buttons (re-roll / lock) take over.
    planBtn.classList.toggle("hidden", Boolean(data.plan && !data.locked && !pairingState.error));
    planBtn.textContent = pairingState.busy ? "Đang xếp…" : data.round ? `Xếp lượt ${data.round + 1}` : "Xếp lượt đầu";
  }
  document.getElementById("btn-pairing-reset")?.classList.toggle("hidden", !data.round && !data.plan);
  if (!box) return;
  if (pairingState.error) {
    box.innerHTML = `<p class="warning-banner">${escapeHtml(pairingState.error)}</p>`;
    return;
  }
  const plan = data.plan;
  if (!plan) {
    box.innerHTML = `<p class="muted small pairing-empty">Chọn người có mặt, số sân rồi bấm <strong>Xếp lượt đầu</strong>. App dùng điểm Elo của nhóm (người chưa có trận tính 1000 điểm).</p>`;
    return;
  }
  if (!plan.courts.length) {
    box.innerHTML = `<p class="warning-banner">${escapeHtml(plan.note || "Chưa đủ người để xếp sân.")}</p>`;
    return;
  }
  const name = (p) =>
    `<span class="pairing-name">${escapeHtml(p.name || pairingMemberName(p.id))}${
      Number(p.matches) === 0 ? `<small title="Chưa có trận nào, tạm tính 1000 điểm">mới</small>` : ""
    }</span>`;
  const label = data.locked ? `Lượt ${data.round}` : `Lượt ${data.round + 1} · chưa chốt`;
  box.innerHTML = `
    <div class="pairing-round-head">
      <strong>${label}</strong>
      <span class="muted small">${plan.courts_used} sân · ${plan.per_court === 2 ? "đánh đơn" : "đánh đôi"}</span>
    </div>
    <div class="pairing-courts">
      ${plan.courts
        .map(
          (c, i) => `
        <article class="pairing-court">
          <div class="pairing-court-head"><span>Sân ${c.court}</span><small>${c.win_a}% – ${c.win_b}%</small></div>
          <div class="pairing-sides">
            <div class="pairing-side side-a">${c.side_a.map(name).join("")}<em>${c.rating_a}</em></div>
            <div class="pairing-vs">vs</div>
            <div class="pairing-side side-b">${c.side_b.map(name).join("")}<em>${c.rating_b}</em></div>
          </div>
          <div class="pairing-bar" aria-hidden="true"><span style="width:${c.win_a}%"></span></div>
          <button type="button" class="btn btn-secondary btn-xs" data-pairing-play="${i}">Đánh trận này trên Bảng điểm</button>
        </article>`
        )
        .join("")}
    </div>
    ${plan.note ? `<p class="warning-banner">${escapeHtml(plan.note)}</p>` : ""}
    ${pairingRuleStatusHtml(plan, data)}
    ${
      plan.bench.length
        ? `<p class="pairing-bench"><strong>Ngồi chờ:</strong> ${plan.bench.map((p) => escapeHtml(p.name || pairingMemberName(p.id))).join(", ")} <span class="muted">— lượt sau được ưu tiên vào sân.</span></p>`
        : ""
    }
    <div class="pairing-actions">
      ${
        data.locked
          ? `<span class="pairing-locked">Đã chốt lượt ${data.round}</span>`
          : `<button type="button" class="btn btn-secondary btn-sm" id="btn-pairing-reroll">Xếp kiểu khác</button>
             <button type="button" class="btn btn-primary btn-sm" id="btn-pairing-lock">Chốt lượt này</button>`
      }
      <button type="button" class="btn btn-ghost btn-sm" id="btn-pairing-copy">Copy gửi Zalo</button>
    </div>
    ${data.round ? `<div class="pairing-tonight"><strong>Số trận tối nay</strong>${pairingCountsHtml(pairingQueue(data))}</div>` : ""}`;
}

// One line per group rule under the plan: kept, both waiting, someone absent, or not used in
// singles, so nobody has to guess whether "Xếp kiểu khác" respected it.
function pairingRuleStatusHtml(plan, data) {
  const rules = pairingRuleState.groupId === state.group?.id ? pairingRuleState.rules : [];
  if (!rules.length || !plan || !plan.courts) return "";
  const side = {};
  plan.courts.forEach((c) => {
    c.side_a.forEach((p) => (side[Number(p.id)] = `${c.court}a`));
    c.side_b.forEach((p) => (side[Number(p.id)] = `${c.court}b`));
  });
  const present = new Set((data.present || []).map(Number));
  const singles = plan.per_court === 2;
  const rows = rules.map((r) => {
    const a = Number(r.a_id);
    const b = Number(r.b_id);
    const who = `${escapeHtml(r.a_name)} + ${escapeHtml(r.b_name)}`;
    let ok = true;
    let text;
    if (!present.has(a) || !present.has(b)) text = `${who}: có người vắng hôm nay`;
    else if (singles) {
      ok = null;
      text = `${who}: đánh đơn nên không áp dụng`;
    } else if (r.kind === "together") {
      if (side[a] && side[a] === side[b]) text = `${who} chung đội`;
      else if (!side[a] && !side[b]) text = `${who} cùng ngồi chờ`;
      else {
        ok = false;
        text = `${who} chưa được xếp chung`;
      }
    } else if (side[a] && side[a] === side[b]) {
      ok = false;
      text = `${who} đang chung đội`;
    } else text = `${who} không chung đội`;
    return `<li class="${ok === false ? "is-broken" : ok === null ? "is-off" : "is-kept"}">${ok === false ? "!" : ok === null ? "–" : "✓"} ${text}</li>`;
  });
  return `<ul class="pairing-rule-status" aria-label="Luật ghim cặp của nhóm">${rows.join("")}</ul>`;
}

async function requestPairing(seed) {
  const data = readPairing();
  const need = data.mode === "singles" ? 2 : 4;
  if (data.present.length < need) {
    const n = data.present.length;
    pairingState.error =
      data.mode === "singles"
        ? `Đánh đơn cần ít nhất 2 người có mặt (đang chọn ${n}).`
        : `Đánh đôi cần ít nhất 4 người có mặt (đang chọn ${n}). Chọn thêm người${n >= 2 ? " hoặc chuyển sang Đánh đơn" : ""}.`;
    renderPairingResult(data);
    return;
  }
  pairingState.busy = true;
  pairingState.error = "";
  renderPairingResult(data);
  try {
    const plan = await api("/api/matches/pairing", {
      method: "POST",
      body: JSON.stringify({
        player_ids: data.present,
        courts: data.courts,
        mode: data.mode,
        sat_out: data.sat_out,
        played: data.played,
        partners: data.partners.slice(-300),
        seed: seed == null ? null : seed,
      }),
    });
    const next = readPairing();
    next.plan = plan;
    next.locked = false;
    writePairing(next);
  } catch (err) {
    pairingState.error = err.message || "Chưa xếp được, thử lại nhé.";
  } finally {
    pairingState.busy = false;
    renderPairing();
  }
}

function lockPairingRound() {
  const data = readPairing();
  if (!data.plan || data.locked) return;
  data.plan.bench.forEach((p) => (data.sat_out[p.id] = (Number(data.sat_out[p.id]) || 0) + 1));
  data.plan.courts.forEach((c) => {
    [c.side_a, c.side_b].forEach((side) => {
      side.forEach((p) => (data.played[p.id] = (Number(data.played[p.id]) || 0) + 1));
      if (side.length === 2) data.partners.push([side[0].id, side[1].id]);
    });
  });
  data.round += 1;
  data.locked = true;
  writePairing(data);
  renderPairing();
  showToast(`Đã chốt lượt ${data.round}. Bấm "Xếp lượt ${data.round + 1}" khi các sân đánh xong.`);
}

function playPairingCourt(index) {
  const data = readPairing();
  const court = data.plan?.courts?.[index];
  if (!court) return;
  const label = (side) => side.map((p) => p.name || pairingMemberName(p.id)).join(" & ").slice(0, 30);
  const hasScore = scoreState.history.length > 0 || scoreState.setScores.length > 0;
  if (hasScore && !confirm("Bảng điểm đang có tỷ số. Bắt đầu trận mới cho cặp này?")) return;
  writeMatchLineup({ mode: court.side_a.length, a: court.side_a.map((p) => p.id), b: court.side_b.map((p) => p.id) });
  scoreState.teamA.name = label(court.side_a);
  scoreState.teamB.name = label(court.side_b);
  if (hasScore) resetMatch();
  else renderScoreboard();
  closeModal("modal-pairing");
  showScoreboardPane();
  showToast("Đã đặt tên hai đội. Đánh xong bấm Lưu kết quả — người chơi đã được chọn sẵn.");
}

function copyPairingText() {
  const data = readPairing();
  const plan = data.plan;
  if (!plan || !plan.courts.length) return;
  const who = (side) => side.map((p) => p.name || pairingMemberName(p.id)).join(" + ");
  const lines = [`🏸 ${state.group?.name || "Nhóm"} · Lượt ${data.locked ? data.round : data.round + 1}`];
  plan.courts.forEach((c) => lines.push(`Sân ${c.court}: ${who(c.side_a)} vs ${who(c.side_b)}`));
  if (plan.bench.length) lines.push(`Ngồi chờ: ${plan.bench.map((p) => p.name || pairingMemberName(p.id)).join(", ")}`);
  lines.push("", "Chia cặp cân sức bằng SmashPay");
  const text = lines.join("\n");
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast("Đã copy danh sách sân, dán vào nhóm Zalo nhé."))
    .catch(() => window.prompt("Copy danh sách sân:", text));
}

function bindPairingEvents() {
  document.getElementById("btn-open-pairing")?.addEventListener("click", openPairingModal);
  document.getElementById("court-queue")?.addEventListener("click", (e) => {
    if (e.target.closest("[data-open-pairing]")) openPairingModal();
  });
  document.getElementById("modal-pairing")?.addEventListener("change", (e) => {
    if (e.target.id === "push-me-select" && e.target.value) {
      setMe(Number(e.target.value));
      renderPushCard();
    }
  });
  document.getElementById("modal-pairing")?.addEventListener("click", (e) => {
    const pushBtn = e.target.closest("[data-push]");
    if (pushBtn) return handlePushAction(pushBtn.dataset.push);
    const member = e.target.closest("[data-pairing-member]");
    if (member) {
      const data = readPairing();
      const id = Number(member.dataset.pairingMember);
      data.present = data.present.includes(id) ? data.present.filter((x) => x !== id) : [...data.present, id];
      if (!data.locked) data.plan = null; // the line-up on screen no longer matches who is here
      pairingState.error = "";
      writePairing(data);
      renderPairing();
      return;
    }
    const mode = e.target.closest("[data-pairing-mode]");
    if (mode) {
      const data = readPairing();
      data.mode = mode.dataset.pairingMode === "singles" ? "singles" : "doubles";
      if (!data.locked) data.plan = null;
      pairingState.error = "";
      writePairing(data);
      renderPairing();
      return;
    }
    const step = e.target.closest("[data-pairing-courts]");
    if (step) {
      const data = readPairing();
      data.courts = Math.min(8, Math.max(1, data.courts + Number(step.dataset.pairingCourts)));
      if (!data.locked) data.plan = null;
      pairingState.error = "";
      writePairing(data);
      renderPairing();
      return;
    }
    const play = e.target.closest("[data-pairing-play]");
    if (play) return playPairingCourt(Number(play.dataset.pairingPlay));
    if (e.target.closest("#btn-pairing-plan")) return requestPairing(null);
    if (e.target.closest("#btn-pairing-reroll")) return requestPairing(Math.floor(Math.random() * 2147483647));
    if (e.target.closest("#btn-pairing-lock")) return lockPairingRound();
    if (e.target.closest("#btn-pairing-copy")) return copyPairingText();
    if (e.target.closest("#btn-pairing-all")) {
      const data = readPairing();
      data.present = (state.members || []).map((m) => Number(m.id));
      if (!data.locked) data.plan = null;
      pairingState.error = "";
      writePairing(data);
      renderPairing();
      return;
    }
    if (e.target.closest("#btn-pairing-reset")) {
      if (!confirm("Bắt đầu lại từ lượt 1? Số lượt đã chơi / ngồi chờ tối nay sẽ được xóa.")) return;
      const data = readPairing();
      Object.assign(data, { round: 0, sat_out: {}, played: {}, partners: [], plan: null, locked: false });
      writePairing(data);
      renderPairing();
    }
  });
}

// Group entered, switched or left: drop the other group's table and refresh what is on screen.
function onRankingGroupChange() {
  rankingState.historyOpen = false;
  if (scoreState.tournamentLink && scoreState.tournamentLink.groupId !== state.group?.id) unlinkTournamentMatch(false);
  renderMatchSaveButtons();
  if (state.group && (currentActiveTab === "scoreboard" || currentActiveTab === "stats")) loadRanking();
  else {
    rankingState.data = null;
    rankingState.groupId = null;
    renderRanking();
  }
}

function foldVi(str) {
  return String(str || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
}

function expandSpokenScore(spoken, current) {
  if (spoken > 9) return spoken;
  if (current >= 10) {
    const base = Math.floor(current / 10) * 10;
    let value = base + spoken;
    if (value < current) value += 10;
    return value <= 30 ? value : spoken;
  }
  if (current === 9 && spoken === 0) return 10;
  return spoken;
}

function interpretScorePair(n1, n2, curA, curB) {
  const candidates = [
    { scoreA: expandSpokenScore(n1, curA), scoreB: expandSpokenScore(n2, curB) },
    { scoreA: expandSpokenScore(n2, curA), scoreB: expandSpokenScore(n1, curB) },
  ];
  const ranked = [];
  for (const opt of candidates) {
    const dA = opt.scoreA - curA;
    const dB = opt.scoreB - curB;
    const oneStep = (dA === 1 && dB === 0) || (dA === 0 && dB === 1);
    if (dA === 0 && dB === 0) {
      ranked.push({ ...opt, winnerSide: null, exact: false, unchanged: true });
      continue;
    }
    if (!oneStep) continue;
    ranked.push({
      ...opt,
      winnerSide: dA === 1 ? "A" : "B",
      exact: true,
      unchanged: false,
    });
  }
  const changed = ranked.filter((item) => !item.unchanged);
  const unique = [];
  changed.forEach((item) => {
    if (!unique.some((kept) => kept.scoreA === item.scoreA && kept.scoreB === item.scoreB)) unique.push(item);
  });
  if (unique.length > 1) {
    return { ambiguous: true, heardFirst: n1, heardSecond: n2 };
  }
  if (unique.length === 1) return unique[0];
  return ranked.find((item) => item.unchanged) || null;
}

function applySpokenDeuce(n, curA, curB) {
  if (n < 0 || n > 30) return null;
  let target = n;
  if (curA >= 10 && curB >= 10 && n <= 9) {
    target = expandSpokenScore(n, Math.max(curA, curB));
  }
  const dA = target - curA;
  const dB = target - curB;
  const onePoint = (dA === 1 && dB === 0) || (dA === 0 && dB === 1);
  const firstDeuce = curA === 0 && curB === 0 && target === 1;
  if (!onePoint && !firstDeuce && !(dA === 0 && dB === 0)) return null;
  return {
    action: "set_score",
    scoreA: target,
    scoreB: target,
    winnerSide: dA === 1 ? "A" : "B",
    unchanged: dA === 0 && dB === 0,
    desc: `${target} đều`,
  };
}

function parseVoiceScore(rawText, curA, curB, nameA, nameB) {
  const folded = foldVi(rawText).replace(/[^a-z0-9\s]/g, " ").replace(/\s+/g, " ").trim();
  if (!folded) return null;

  if (/\b(hoan tac|quan tac|hoan lai|quay lai|lui lai|lui diem|lui|tru diem|tru mot|bo diem|xoa diem|xoa di|undo|sai roi|sai diem|nham roi|nham)\b/.test(folded)) {
    return { action: "undo", desc: "Hoàn tác 1 điểm" };
  }
  if (/\b(doi san|sang san|doi ben|sang ben|doi cho|xoay|quay san|swap)\b/.test(folded)) {
    return { action: "swap", desc: "Đổi sân thi đấu" };
  }
  if (
    /\b(ket thuc|het tran|het roi|xong roi|xong tran|choi lai|lam lai|bat dau lai|dau lai|choi moi|moi lai|lam moi|reset)\b/.test(folded) ||
    /\btran\s*(dau\s*)?moi\b/.test(folded) ||
    /\b(trang|chan|tra)\s*moi\b/.test(folded) ||
    /\bve\s*(khong|ko|0)\b/.test(folded) ||
    /\bxoa\s*het\b/.test(folded)
  ) {
    return { action: "reset", desc: "Làm mới trận đấu" };
  }

  const numberWords = new Set([
    "khong", "ko", "mot", "hai", "ba", "bon", "tu", "nam", "lam", "sau", "bay", "tam", "chin", "muoi",
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
  ]);
  const cleanA = foldVi(nameA);
  const cleanB = foldVi(nameB);
  const nameHit = (clean) => {
    if (!clean || clean.length < 2 || numberWords.has(clean) || clean === "doi a" || clean === "doi b") return false;
    const escaped = clean.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp("\\b" + escaped + "\\b").test(folded);
  };
  const matchA =
    /\b(doi a|ben a|diem a|cho a|cong a|a thang|a diem|a an|a len|team a)\b/.test(folded) ||
    /^(a|e|ay)$/.test(folded) ||
    nameHit(cleanA);
  const matchB =
    /\b(doi b|ben b|diem b|cho b|cong b|b thang|b diem|b an|b len|team b|doi be|ben be)\b/.test(folded) ||
    /^(b|be|bi)$/.test(folded) ||
    nameHit(cleanB);
  if (matchA && !matchB) return { action: "add_A", desc: `Điểm cho ${nameA || "Đội A"}` };
  if (matchB && !matchA) return { action: "add_B", desc: `Điểm cho ${nameB || "Đội B"}` };

  let s = folded.replace(
    /\b(ty so|ti so|diem la|diem|la|bang|thang|thua|giao|roi|nha|nhe|voi|hon|cham|phay|set|van|hien tai|dang|qua|duoc)\b/g,
    " "
  );
  s = s.replace(/\s+/g, " ").trim();

  const bothInDoubleDigits = curA >= 10 && curB >= 10;
  if (!bothInDoubleDigits) {
    s = s.replace(/\bmuoi\s+(khong|ko|mot|hai|ba|bon|tu|nam|lam|sau|bay|tam|chin|\d)\b/g, "10 $1");
  }

  const compounds = [
    [/\b(ba muoi|ba chuc)\b/g, "30"],
    [/\bhai muoi chin\b/g, "29"],
    [/\bhai muoi tam\b/g, "28"],
    [/\bhai muoi bay\b/g, "27"],
    [/\bhai muoi sau\b/g, "26"],
    [/\b(hai muoi lam|hai muoi nam)\b/g, "25"],
    [/\b(hai muoi bon|hai muoi tu)\b/g, "24"],
    [/\bhai muoi ba\b/g, "23"],
    [/\bhai muoi hai\b/g, "22"],
    [/\bhai muoi mot\b/g, "21"],
    [/\b(hai muoi|hai chuc|twenty)\b/g, "20"],
    [/\b(muoi chin|nineteen)\b/g, "19"],
    [/\b(muoi tam|eighteen)\b/g, "18"],
    [/\b(muoi bay|seventeen)\b/g, "17"],
    [/\b(muoi sau|sixteen)\b/g, "16"],
    [/\b(muoi lam|muoi nam|fifteen)\b/g, "15"],
    [/\b(muoi bon|muoi tu|fourteen)\b/g, "14"],
    [/\b(muoi ba|thirteen)\b/g, "13"],
    [/\b(muoi hai|twelve)\b/g, "12"],
    [/\b(muoi mot|eleven)\b/g, "11"],
    [/\bmuoi\b/g, "10"],
  ];
  compounds.forEach(([re, value]) => {
    s = s.replace(re, value);
  });

  const wordNum = {
    zero: "0", one: "1", two: "2", three: "3", four: "4", five: "5", six: "6", seven: "7", eight: "8", nine: "9", ten: "10",
    khong: "0", ko: "0", zezo: "0", dero: "0", dzero: "0", mot: "1", nhat: "1", hai: "2", ba: "3", bon: "4", tu: "4",
    nam: "5", lam: "5", sau: "6", bay: "7", tam: "8", chin: "9",
    dieu: "deu", deo: "deu", dau: "deu", hoa: "deu", deuce: "deu",
  };
  s = s.replace(/\b([a-z]+)\b/g, (word) => (wordNum[word] != null ? wordNum[word] : word));
  s = s.replace(/(\d)\s*deu/g, "$1 deu");

  const deu = s.match(/\b(\d+)\s+deu\b/);
  if (deu) {
    const deuce = applySpokenDeuce(parseInt(deu[1], 10), curA, curB);
    if (deuce) return deuce;
  }

  let nums = (s.match(/\d+/g) || []).map((n) => parseInt(n, 10));
  if (nums.length === 1 && nums[0] >= 10 && nums[0] <= 99 && nums[0] > 30) {
    nums = [Math.floor(nums[0] / 10), nums[0] % 10];
  } else if (nums.length === 1 && nums[0] >= 10 && nums[0] <= 30) {
    const glued = interpretScorePair(Math.floor(nums[0] / 10), nums[0] % 10, curA, curB);
    const asWhole = interpretScorePair(nums[0], curB, curA, curB);
    if (glued && (!asWhole || glued.exact)) nums = [Math.floor(nums[0] / 10), nums[0] % 10];
  }
  nums = nums.filter((n) => n >= 0 && n <= 30);
  if (nums.length >= 2) {
    const reading = interpretScorePair(nums[0], nums[1], curA, curB);
    if (reading && reading.ambiguous) {
      return {
        action: "clarify",
        heardFirst: reading.heardFirst,
        heardSecond: reading.heardSecond,
        nameA,
        nameB,
      };
    }
    if (reading) {
      return {
        action: "set_score",
        scoreA: reading.scoreA,
        scoreB: reading.scoreB,
        winnerSide: reading.winnerSide,
        unchanged: reading.unchanged,
      };
    }
  }

  if (nums.length === 1) {
    const n = nums[0];
    const aHit = n === curA + 1;
    const bHit = n === curB + 1;
    if (aHit && !bHit) return { action: "set_score", scoreA: n, scoreB: curB, winnerSide: "A" };
    if (bHit && !aHit) return { action: "set_score", scoreA: curA, scoreB: n, winnerSide: "B" };
    if (n >= 10 && n <= 19 && curA === 9 && curB === n % 10) {
      return { action: "set_score", scoreA: 10, scoreB: n % 10, winnerSide: "A" };
    }
    if (n >= 10 && n <= 19 && curB === 9 && curA === n % 10) {
      return { action: "set_score", scoreA: n % 10, scoreB: 10, winnerSide: "B" };
    }
  }

  return null;
}

function handleVoiceTranscript(rawText) {
  const bannerText = document.getElementById("sb-voice-text");
  if (!rawText || !rawText.trim()) return;

  const parsed = parseVoiceScore(
    rawText,
    scoreState.teamA.score,
    scoreState.teamB.score,
    scoreState.teamA.name,
    scoreState.teamB.name
  );

  if (!parsed) {
    if (bannerText) bannerText.textContent = `Đã nghe: "${rawText}" (chưa nhận diện được điểm)`;
    return;
  }

  if (scoreState.isMatchOver && parsed.action !== "reset") {
    if (bannerText) bannerText.textContent = `Trận đấu đã kết thúc. Hãy nói "Trận mới" để làm mới.`;
    return;
  }

  if (parsed.action === "undo") {
    undoScore();
    showVoiceBannerNotice(`Đã hoàn tác (-1 điểm) qua giọng nói`);
    return;
  }

  if (parsed.action === "swap") {
    swapSides();
    showVoiceBannerNotice(`Đã đổi sân qua giọng nói`);
    return;
  }

  if (parsed.action === "reset") {
    resetMatch();
    showVoiceBannerNotice(`Đã làm mới trận đấu qua giọng nói`);
    return;
  }

  if (parsed.action === "clarify") {
    const sideA = parsed.nameA || "Đội A";
    const sideB = parsed.nameB || "Đội B";
    showVoiceBannerNotice(`Nghe ${parsed.heardFirst} rồi ${parsed.heardSecond}, đang hòa. Nói thêm ${sideA} hoặc ${sideB}.`);
    return;
  }

  if (parsed.action === "add_A") {
    addScore("A");
    showVoiceBannerNotice(`🎙️ "${rawText}" → +1 cho ${scoreState.teamA.name} (${scoreState.teamA.score} - ${scoreState.teamB.score})`);
    return;
  }

  if (parsed.action === "add_B") {
    addScore("B");
    showVoiceBannerNotice(`🎙️ "${rawText}" → +1 cho ${scoreState.teamB.name} (${scoreState.teamA.score} - ${scoreState.teamB.score})`);
    return;
  }

  if (parsed.action === "set_score" && (parsed.unchanged || (parsed.scoreA === scoreState.teamA.score && parsed.scoreB === scoreState.teamB.score))) {
    showVoiceBannerNotice(`Đã nghe ${parsed.scoreA} - ${parsed.scoreB}. Bảng đang đúng tỷ số này.`);
    playVoiceChime();
    return;
  }

  if (parsed.action === "set_score") {
    // Push state to history for undo
    scoreState.history.push(scoreSnapshot());

    scoreState.teamA.score = parsed.scoreA;
    scoreState.teamB.score = parsed.scoreB;
    if (parsed.winnerSide) {
      scoreState.serving = parsed.winnerSide;
    }

    showVoiceBannerNotice(`🎙️ "${rawText}" → Cập nhật: ${scoreState.teamA.score} - ${scoreState.teamB.score}`);
    playVoiceChime();
    if (navigator.vibrate) navigator.vibrate([40, 50, 40]);

    checkSetWinner();
    renderScoreboard();
  }
}

function showVoiceBannerNotice(msg) {
  const banner = document.getElementById("sb-voice-banner");
  const bannerText = document.getElementById("sb-voice-text");
  if (!banner || !bannerText) return;

  banner.classList.remove("hidden");
  banner.classList.add("sb-voice-updated");
  bannerText.textContent = msg;

  setTimeout(() => {
    banner.classList.remove("sb-voice-updated");
    if (scoreVoiceState.isListening) {
      bannerText.textContent = `Đang lắng nghe: "3 2", "1 đều", "nhầm", "sang bên", "kết thúc"...`;
    }
  }, 2600);
}

function speechRecognitionApi() {
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

function isHomeScreenApp() {
  return window.navigator.standalone === true || window.matchMedia("(display-mode: standalone)").matches;
}

function isIosDevice() {
  return /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
}

function shouldRecordForSpeech() {
  return !speechRecognitionApi() || (isIosDevice() && isHomeScreenApp());
}

function markVoiceListening(on) {
  const btnVoice = document.getElementById("btn-sb-voice");
  const label = document.getElementById("sb-voice-label");
  const banner = document.getElementById("sb-voice-banner");
  const bannerText = document.getElementById("sb-voice-text");
  if (btnVoice) btnVoice.classList.toggle("is-listening", on);
  if (label) label.textContent = on ? "🎙️ Micro: BẬT" : "🎙️ Micro: Tắt";
  if (banner) banner.classList.toggle("hidden", !on);
  if (on && bannerText) {
    bannerText.textContent = `Đang lắng nghe: "3 2", "1 đều", "nhầm", "sang bên", "kết thúc"...`;
  }
}

function startWebSpeech() {
  const SpeechRecognition = speechRecognitionApi();
  if (!scoreVoiceState.recognition) {
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 5;
    recognition.lang = "vi-VN";
    recognition.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        const texts = [];
        for (let alt = 0; alt < result.length; alt++) texts.push(result[alt].transcript);
        if (!result.isFinal) {
          const live = document.getElementById("sb-voice-text");
          if (live && texts[0]) live.textContent = `Đang nghe: "${texts[0]}"`;
          continue;
        }
        let chosen = texts[0] || "";
        for (const text of texts) {
          const trial = parseVoiceScore(
            text,
            scoreState.teamA.score,
            scoreState.teamB.score,
            scoreState.teamA.name,
            scoreState.teamB.name
          );
          if (trial) {
            chosen = text;
            break;
          }
        }
        if (chosen) handleVoiceTranscript(chosen);
      }
    };
    recognition.onerror = (event) => {
      if (event.error === "not-allowed") {
        alert("Quyền micro bị từ chối. Hãy cho phép Micro trong cài đặt, rồi bật lại.");
        stopVoiceListening();
        return;
      }
      if (event.error === "service-not-allowed" && scoreVoiceState.isListening) {
        stopVoiceEngine();
        navigator.mediaDevices.getUserMedia({ audio: true }).then((stream) => startRecorderFallback(stream)).catch(() => {
          stopVoiceListening();
        });
      }
    };
    recognition.onend = () => {
      if (!scoreVoiceState.isListening || scoreVoiceState.recorderMode) return;
      clearTimeout(scoreVoiceState.reconnectTimer);
      scoreVoiceState.reconnectTimer = setTimeout(() => {
        try {
          scoreVoiceState.recognition.start();
        } catch (err) {}
      }, 250);
    };
    scoreVoiceState.recognition = recognition;
  }
  scoreVoiceState.recorderMode = false;
  scoreVoiceState.recognition.start();
}

function downsampleBuffer(buffer, inputRate, outputRate) {
  if (outputRate >= inputRate) return buffer;
  const ratio = inputRate / outputRate;
  const length = Math.round(buffer.length / ratio);
  const result = new Float32Array(length);
  for (let i = 0; i < length; i++) {
    const index = i * ratio;
    const left = Math.floor(index);
    const right = Math.min(left + 1, buffer.length - 1);
    const mix = index - left;
    result[i] = buffer[left] * (1 - mix) + buffer[right] * mix;
  }
  return result;
}

function floatToPcm16(samples) {
  const pcm = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    pcm[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
  }
  return pcm;
}

function startRecorderFallback(stream) {
  const ctx = getScoreAudioCtx();
  if (!ctx) {
    alert("Máy không mở được micro trong ứng dụng này.");
    stopVoiceListening();
    return;
  }
  scoreVoiceState.recorderMode = true;
  scoreVoiceState.micStream = stream;
  const source = ctx.createMediaStreamSource(stream);
  const processor = ctx.createScriptProcessor(4096, 1, 1);
  const mute = ctx.createGain();
  mute.gain.value = 0;
  const chunks = [];
  let speaking = false;
  let silenceMs = 0;
  let speechMs = 0;
  scoreVoiceState.sendingVoice = false;

  processor.onaudioprocess = (event) => {
    if (!scoreVoiceState.isListening) return;
    const input = event.inputBuffer.getChannelData(0);
    let sum = 0;
    for (let i = 0; i < input.length; i++) sum += input[i] * input[i];
    const rms = Math.sqrt(sum / input.length);
    const frameMs = (input.length / ctx.sampleRate) * 1000;
    if (rms > 0.018) {
      speaking = true;
      silenceMs = 0;
      speechMs += frameMs;
      chunks.push(new Float32Array(input));
    } else if (speaking) {
      silenceMs += frameMs;
      chunks.push(new Float32Array(input));
      if (silenceMs > 650 || speechMs > 4000) {
        const captured = chunks.splice(0, chunks.length);
        const saidMs = speechMs;
        speaking = false;
        silenceMs = 0;
        speechMs = 0;
        if (saidMs > 280) sendRecordedSpeech(captured, ctx.sampleRate);
      }
    }
  };

  source.connect(processor);
  processor.connect(mute);
  mute.connect(ctx.destination);
  scoreVoiceState.recorderNodes = { source, processor, mute };
  showToast("Micro của ứng dụng ngoài màn hình chính đang ghi âm từng câu.");
}

async function sendRecordedSpeech(chunks, sampleRate) {
  if (scoreVoiceState.sendingVoice) return;
  const total = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const merged = new Float32Array(total);
  let offset = 0;
  chunks.forEach((chunk) => {
    merged.set(chunk, offset);
    offset += chunk.length;
  });
  const samples = downsampleBuffer(merged, sampleRate, 16000);
  const pcm = floatToPcm16(samples);
  scoreVoiceState.sendingVoice = true;
  try {
    const res = await fetch("/api/voice/transcribe", {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/octet-stream" }),
      body: pcm.buffer,
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401) {
      dropGroupAccess();
      return;
    }
    if (!res.ok) {
      if (document.getElementById("sb-voice-text")) {
        document.getElementById("sb-voice-text").textContent = data.detail || "Chưa nghe rõ. Nói lại tỷ số.";
      }
      return;
    }
    if (data.text) handleVoiceTranscript(data.text);
  } catch (err) {
    showToast("Không gửi được câu nói. Kiểm tra mạng rồi nói lại.");
  } finally {
    scoreVoiceState.sendingVoice = false;
  }
}

async function toggleVoiceListening() {
  if (scoreVoiceState.isListening) {
    stopVoiceListening();
    showToast("Đã tắt nhận diện giọng nói qua Micro.");
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    alert("Máy này chưa cho trang dùng micro. Hãy mở bằng Chrome hoặc Safari và cho phép micro.");
    return;
  }
  primeSpeechOutput();
  getScoreAudioCtx();
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (err) {
    alert("Cần cho phép micro thì SmashPay mới nghe được điểm. Hãy bật quyền Micro rồi thử lại.");
    return;
  }

  scoreVoiceState.isListening = true;
  markVoiceListening(true);
  playVoiceChime();
  try {
    if (shouldRecordForSpeech()) {
      startRecorderFallback(stream);
    } else {
      startWebSpeech();
      stream.getTracks().forEach((track) => track.stop());
      showToast("Đã bật nhận diện giọng nói qua Micro!");
    }
  } catch (err) {
    startRecorderFallback(stream);
  }
}

function stopVoiceEngine() {
  clearTimeout(scoreVoiceState.reconnectTimer);
  if (scoreVoiceState.recognition) {
    try {
      scoreVoiceState.recognition.stop();
    } catch (e) {}
  }
  if (scoreVoiceState.recorderNodes) {
    try {
      scoreVoiceState.recorderNodes.processor.onaudioprocess = null;
      scoreVoiceState.recorderNodes.source.disconnect();
      scoreVoiceState.recorderNodes.processor.disconnect();
      scoreVoiceState.recorderNodes.mute.disconnect();
    } catch (e) {}
    scoreVoiceState.recorderNodes = null;
  }
  if (scoreVoiceState.micStream) {
    scoreVoiceState.micStream.getTracks().forEach((track) => track.stop());
    scoreVoiceState.micStream = null;
  }
  scoreVoiceState.recorderMode = false;
}

function stopVoiceListening() {
  scoreVoiceState.isListening = false;
  stopVoiceEngine();
  markVoiceListening(false);
}

// ---------- Monetization: Coffee Tip, Affiliate/Sponsor & Admin Stats ----------


function trackMonetizationEvent(eventType, targetId = "") {
  try {
    fetch("/api/monetization/events", {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ event_type: eventType, target_id: String(targetId || "") }),
      keepalive: true,
    }).catch(() => {});
  } catch (_) {}
}

async function loadMonetizationConfig() {
  try {
    const res = await fetch("/api/monetization/config");
    if (!res.ok) return;
    state.monetization = await res.json();
    renderMonetizationUi();
  } catch (_) {}
}

const AFFILIATE_PLATFORM_LABELS = { shopee: "Shopee", tiktok: "TikTok Shop", lazada: "Lazada", tiki: "Tiki" };
const SOCIAL_LINKS = [
  { field: "tiktok_url", id: "tiktok", label: "🎵 TikTok" },
  { field: "facebook_url", id: "facebook", label: "📘 Facebook" },
  { field: "youtube_url", id: "youtube", label: "▶️ YouTube" },
];

function hasAdvertiseSlot(cfg) {
  const ad = cfg?.advertise;
  return Boolean(ad && ((Array.isArray(ad.packages) && ad.packages.length) || ad.contact_url));
}

function renderSupportFooter(cfg, hasTip) {
  const footer = document.getElementById("app-support-footer");
  if (!footer) return;
  const hasAds = hasAdvertiseSlot(cfg);
  const social = cfg.social || {};
  const socialLinks = SOCIAL_LINKS.filter((s) => social[s.field]);

  document.getElementById("footer-tip-wrap")?.classList.toggle("hidden", !hasTip);
  document.getElementById("footer-advisor-wrap")?.classList.toggle("hidden", !advisorEnabled());
  document.getElementById("footer-ads-wrap")?.classList.toggle("hidden", !hasAds);
  const socialEl = document.getElementById("footer-social");
  if (socialEl) {
    socialEl.classList.toggle("hidden", socialLinks.length === 0);
    socialEl.innerHTML = socialLinks.length
      ? `<span>Mẹo &amp; video cầu lông:</span> ${socialLinks
          .map(
            (s) =>
              `<a href="${escapeHtml(social[s.field])}" target="_blank" rel="noopener noreferrer" data-social="${s.id}">${s.label}</a>`
          )
          .join(" · ")}`
      : "";
  }
  // The "giới thiệu cho nhóm khác" link is always useful, so the footer stays visible.
  footer.classList.remove("hidden");
}

function renderMonetizationUi() {
  const cfg = state.monetization || {};
  const tipBtn = document.getElementById("btn-tip-coffee");
  const hasTip = Boolean(cfg.tip && cfg.tip.bank_id && cfg.tip.account_no);

  if (tipBtn) tipBtn.classList.toggle("hidden", !hasTip);
  renderSupportFooter(cfg, hasTip);

  renderProCard();
  if (currentActiveTab === "discover") setTimeout(renderDiscover, 0);

  const shelf = document.getElementById("monetization-shelf");
  const sponsorWrap = document.getElementById("monetization-sponsor-wrap");
  const affGrid = document.getElementById("monetization-affiliates-grid");
  if (!shelf || !sponsorWrap || !affGrid) return;
  if (groupIsPro()) {
    // PRO perk: no shopping/sponsor shelf for anyone in the group.
    shelf.classList.add("hidden");
    return;
  }

  const hasSponsor = Boolean(cfg.sponsor && cfg.sponsor.url && cfg.sponsor.title);
  const hasAds = hasAdvertiseSlot(cfg);
  const affiliates = Array.isArray(cfg.affiliates) ? cfg.affiliates : [];

  if (hasSponsor) {
    const sp = cfg.sponsor;
    sponsorWrap.classList.remove("hidden");
    sponsorWrap.innerHTML = `
      <div class="sponsor-banner-card">
        <div class="sponsor-banner-main">
          <div class="sponsor-banner-top">
            <span class="sponsor-badge">${escapeHtml(sponsorBadgeText(sp.badge))}</span>
            ${
              sp.promo_code
                ? `<button type="button" class="sponsor-promo-code" data-promo-code="${escapeHtml(sp.promo_code)}" title="Bấm để sao chép mã">Mã: ${escapeHtml(sp.promo_code)} 📋</button>`
                : ""
            }
          </div>
          <h4 class="sponsor-title">${escapeHtml(sp.title)}</h4>
          ${sp.description ? `<p class="sponsor-desc">${escapeHtml(sp.description)}</p>` : ""}
        </div>
        <a class="btn btn-primary btn-sm" href="${escapeHtml(sp.url)}" target="_blank" rel="noopener noreferrer sponsored" data-monetize-event="sponsor_click" data-monetize-target="sponsor">
          ${escapeHtml(sp.cta_text || "Xem ưu đãi")} →
        </a>
      </div>
    `;
  } else if (hasAds) {
    // Empty sponsor slot doubles as an ad for itself: courts/shops can buy it from the app.
    const ad = cfg.advertise;
    const pkgs = Array.isArray(ad.packages) ? ad.packages : [];
    const cheapest = pkgs.reduce((min, p) => (!min || p.price < min.price ? p : min), null);
    sponsorWrap.classList.remove("hidden");
    sponsorWrap.innerHTML = `
      <div class="sponsor-banner-card ad-slot-card">
        <div class="sponsor-banner-main">
          <div class="sponsor-banner-top">
            <span class="sponsor-badge ad-slot-badge">Vị trí còn trống</span>
          </div>
          <h4 class="sponsor-title">${iconImg("megaphone")} ${escapeHtml(ad.title || "Quảng cáo sân / shop của bạn tại đây")}</h4>
          <p class="sponsor-desc">${
            cheapest
              ? `Chỉ từ <strong>${vnd(cheapest.price)}</strong> / ${cheapest.days} ngày · hiện cho mọi nhóm đang chia tiền bằng SmashPay`
              : "Hiện cho mọi nhóm đang chia tiền bằng SmashPay"
          }</p>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" data-open-advertise="shelf">Xem gói →</button>
      </div>
    `;
  } else {
    sponsorWrap.classList.add("hidden");
    sponsorWrap.innerHTML = "";
  }

  const hasAdvisor = advisorEnabled();
  document.getElementById("advisor-promo")?.classList.toggle("hidden", !hasAdvisor);

  const carousel = document.getElementById("aff-carousel");
  document.getElementById("aff-disclosure")?.classList.toggle("hidden", affiliates.length === 0);
  if (affiliates.length > 0) {
    carousel?.classList.remove("hidden");
    affGrid.classList.remove("hidden");
    affGrid.innerHTML = affiliates.map(affiliateCardHtml).join("");
    affGrid.querySelectorAll("img[data-fallback]").forEach((img) => {
      img.addEventListener(
        "error",
        () => {
          img.src = img.dataset.fallback;
          img.closest(".affiliate-media")?.classList.remove("is-photo");
        },
        { once: true }
      );
    });
    affGrid.scrollLeft = 0;
    requestAnimationFrame(refreshAffiliateCarousel);
  } else {
    carousel?.classList.add("hidden");
    affGrid.classList.add("hidden");
    affGrid.innerHTML = "";
    refreshAffiliateCarousel();
  }

  shelf.classList.toggle("hidden", !hasSponsor && !hasAds && !hasAdvisor && affiliates.length === 0);
}

// Cute pastel icons (static/img/icons/*.svg) used in place of emoji in the money/growth UI.
function iconImg(name, cls = "ico") {
  return `<img${cls ? ` class="${cls}"` : ""} src="/static/img/icons/${name}.svg" alt="" aria-hidden="true" />`;
}

// ---------- Affiliate cards: picture + auto-playing carousel ----------

// Built-in pastel illustrations (static/img/aff/*.svg), picked from the product text when
// the owner has not pasted a product photo. Order matters: "quấn cán vợt" is a grip, not a racket.
const AFF_ILLUSTRATIONS = [
  ["grip", /quấn cán|cuốn cán|grip|quan can/i, "#fdf2f8"],
  ["string", /cước|đan vợt|string|cuoc/i, "#f0f9ff"],
  ["bag", /túi|balo|ba lô|bag/i, "#fffbeb"],
  ["shoe", /giày|giay|shoe/i, "#f0fdf4"],
  ["socks", /tất|vớ|bó gối|bó cổ|băng|sock/i, "#fff1f2"],
  ["drink", /nước|điện giải|sủi|drink|nuoc/i, "#ecfeff"],
  ["shuttle", /ống cầu|quả cầu|cầu lông hải|shuttle|ong cau/i, "#ecfdf5"],
  ["racket", /vợt|racket|vot/i, "#f5f3ff"],
];
const AFF_BG_BY_KEY = Object.fromEntries(AFF_ILLUSTRATIONS.map(([key, , bg]) => [key, bg]));

function affiliateIllustration(item) {
  const text = `${item.id || ""} ${item.title || ""} ${item.category_tag || ""}`;
  const hit = AFF_ILLUSTRATIONS.find(([, re]) => re.test(text));
  return hit ? hit[0] : "gift";
}

function affiliateCardHtml(item) {
  const key = affiliateIllustration(item);
  const fallback = `/static/img/aff/${key}.svg`;
  const own = String(item.image_url || "");
  const localArt = own.match(/^\/static\/img\/aff\/([a-z]+)\.svg$/);
  const isPhoto = Boolean(own) && !localArt;
  const bg = isPhoto ? "#ffffff" : AFF_BG_BY_KEY[localArt ? localArt[1] : key] || "#faf5ff";
  const platform = AFFILIATE_PLATFORM_LABELS[item.platform];
  return `
    <a class="affiliate-card" role="listitem" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer sponsored" data-monetize-event="affiliate_click" data-monetize-target="${escapeHtml(item.id)}">
      <div class="affiliate-media ${isPhoto ? "is-photo" : ""}" style="--aff-bg:${bg}">
        <img src="${escapeHtml(own || fallback)}" data-fallback="${fallback}" alt="" loading="lazy" decoding="async" draggable="false" />
        <span class="affiliate-tags">
          ${platform ? `<span class="affiliate-platform is-${escapeHtml(item.platform)}">${platform}</span>` : "<span></span>"}
          ${item.badge ? `<span class="affiliate-badge">${escapeHtml(item.badge)}</span>` : ""}
        </span>
        ${item.price_hint ? `<span class="affiliate-price">${escapeHtml(item.price_hint)}</span>` : ""}
      </div>
      <div class="affiliate-body">
        <span class="affiliate-cat">${escapeHtml(item.category_tag || "Gợi ý")}</span>
        <h4 class="affiliate-title">${escapeHtml(item.title)}</h4>
        ${item.subtitle ? `<p class="affiliate-sub">${escapeHtml(item.subtitle)}</p>` : ""}
        <div class="affiliate-card-foot">
          <span class="affiliate-cta">${escapeHtml(item.cta_text || "Xem ngay")} →</span>
        </div>
      </div>
    </a>`;
}

const affCarousel = { timer: null, holdUntil: 0, hovering: false, bound: false };
const AFF_AUTOPLAY_MS = 4200;

function affiliateStep(track) {
  const card = track.querySelector(".affiliate-card");
  if (!card) return 0;
  const gap = parseFloat(getComputedStyle(track).columnGap || getComputedStyle(track).gap) || 0;
  return card.getBoundingClientRect().width + gap;
}

function affiliatePositions(track) {
  const step = affiliateStep(track);
  if (!step || track.scrollWidth - track.clientWidth < 4) return 1;
  return Math.round((track.scrollWidth - track.clientWidth) / step) + 1;
}

function updateAffiliateDots() {
  const track = document.getElementById("monetization-affiliates-grid");
  const dots = document.getElementById("aff-dots");
  if (!track || !dots) return;
  const step = affiliateStep(track);
  const count = affiliatePositions(track);
  const active = step ? Math.min(count - 1, Math.round(track.scrollLeft / step)) : 0;
  const max = track.scrollWidth - track.clientWidth;
  const atEnd = track.scrollLeft >= max - 4;
  dots.classList.toggle("hidden", count <= 1);
  if (dots.childElementCount !== count) {
    dots.innerHTML = Array.from({ length: count }, (_, i) => `<button type="button" data-aff-dot="${i}" aria-label="Sản phẩm ${i + 1}"></button>`).join("");
  }
  [...dots.children].forEach((dot, i) => dot.classList.toggle("active", i === (atEnd ? count - 1 : active)));
}

function scrollAffiliates(direction) {
  const track = document.getElementById("monetization-affiliates-grid");
  if (!track) return;
  const step = affiliateStep(track);
  const max = track.scrollWidth - track.clientWidth;
  if (!step || max < 4) return;
  let target = track.scrollLeft + direction * step;
  if (direction > 0 && track.scrollLeft >= max - 4) target = 0; // loop back to the first card
  if (direction < 0 && track.scrollLeft <= 4) target = max;
  track.scrollTo({ left: target, behavior: "smooth" });
}

function affiliateShelfOnScreen() {
  const shelf = document.getElementById("monetization-shelf");
  if (!shelf || shelf.classList.contains("hidden") || !shelf.offsetParent) return false;
  const rect = shelf.getBoundingClientRect();
  return rect.bottom > 0 && rect.top < window.innerHeight;
}

function refreshAffiliateCarousel() {
  const track = document.getElementById("monetization-affiliates-grid");
  const carousel = document.getElementById("aff-carousel");
  if (!track || !carousel) return;
  const scrollable = affiliatePositions(track) > 1;
  carousel.classList.toggle("is-static", !scrollable);
  updateAffiliateDots();
  clearInterval(affCarousel.timer);
  affCarousel.timer = null;
  const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (!scrollable || reduceMotion) return;
  affCarousel.timer = setInterval(() => {
    if (document.hidden || affCarousel.hovering || Date.now() < affCarousel.holdUntil) return;
    if (!affiliateShelfOnScreen()) return;
    scrollAffiliates(1);
  }, AFF_AUTOPLAY_MS);
}

function bindAffiliateCarousel() {
  if (affCarousel.bound) return;
  const track = document.getElementById("monetization-affiliates-grid");
  const carousel = document.getElementById("aff-carousel");
  if (!track || !carousel) return;
  affCarousel.bound = true;
  const hold = (ms) => {
    affCarousel.holdUntil = Date.now() + ms;
  };
  let raf = 0;
  track.addEventListener(
    "scroll",
    () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(updateAffiliateDots);
    },
    { passive: true }
  );
  carousel.addEventListener("pointerenter", (e) => {
    if (e.pointerType === "mouse") affCarousel.hovering = true;
  });
  carousel.addEventListener("pointerleave", () => {
    affCarousel.hovering = false;
  });
  track.addEventListener("touchstart", () => hold(8000), { passive: true });
  track.addEventListener("focusin", () => hold(8000));
  document.getElementById("aff-prev")?.addEventListener("click", () => {
    hold(8000);
    scrollAffiliates(-1);
  });
  document.getElementById("aff-next")?.addEventListener("click", () => {
    hold(8000);
    scrollAffiliates(1);
  });
  document.getElementById("aff-dots")?.addEventListener("click", (e) => {
    const dot = e.target.closest("[data-aff-dot]");
    if (!dot) return;
    hold(8000);
    track.scrollTo({ left: Number(dot.dataset.affDot) * affiliateStep(track), behavior: "smooth" });
  });
  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(refreshAffiliateCarousel, 200);
  });
}

// ---------- Ad slot sales: courts / racket shops buy the sponsor banner ----------

function selectedAdsPackage() {
  const pkgs = state.monetization?.advertise?.packages || [];
  return pkgs.find((p) => p.id === state.adsPackageId) || null;
}

function renderAdsPackages() {
  const wrap = document.getElementById("ads-packages");
  const pkgs = state.monetization?.advertise?.packages || [];
  if (!wrap) return;
  wrap.classList.toggle("hidden", pkgs.length === 0);
  wrap.innerHTML = pkgs
    .map((p) => {
      const active = p.id === state.adsPackageId;
      const perDay = p.days > 0 ? Math.round(p.price / p.days / 1000) : 0;
      return `
        <button type="button" class="ads-package ${active ? "active" : ""}" role="radio" aria-checked="${active}" data-ads-package="${escapeHtml(p.id)}">
          <span class="ads-package-name">${escapeHtml(p.name)}</span>
          <strong class="ads-package-price">${vnd(p.price)}</strong>
          <span class="ads-package-meta">${p.days} ngày${perDay ? ` · ~${perDay}k/ngày` : ""}</span>
          ${p.description ? `<span class="ads-package-desc">${escapeHtml(p.description)}</span>` : ""}
        </button>`;
    })
    .join("");
}

function openAdvertiseModal(source = "") {
  const ad = state.monetization?.advertise;
  if (!ad) return;
  const pkgs = Array.isArray(ad.packages) ? ad.packages : [];
  if (!pkgs.some((p) => p.id === state.adsPackageId)) {
    // Preselect the middle package (usually the monthly one) as the natural default.
    state.adsPackageId = pkgs.length ? pkgs[Math.min(1, pkgs.length - 1)].id : "";
  }
  document.getElementById("ads-modal-title").innerHTML = `${iconImg("megaphone", "ico ico-title")} ${escapeHtml(ad.title || "Quảng cáo trên SmashPay")}`;
  document.getElementById("ads-modal-desc").textContent = ad.description || "";
  const contactBtn = document.getElementById("btn-ads-contact");
  if (contactBtn) {
    contactBtn.classList.toggle("hidden", !ad.contact_url);
    contactBtn.href = ad.contact_url || "#";
    contactBtn.textContent = `💬 ${ad.contact_label || "Nhắn Zalo"}`;
  }
  document.getElementById("form-advertise")?.classList.remove("hidden");
  document.getElementById("ads-done")?.classList.add("hidden");
  renderAdsPackages();
  openModal("modal-advertise");
  trackMonetizationEvent("ads_open", source);
}

async function submitAdRequest(e) {
  e.preventDefault();
  const ad = state.monetization?.advertise;
  if (!ad) return;
  const shop = document.getElementById("input-ads-shop").value.trim();
  const contact = document.getElementById("input-ads-contact").value.trim();
  if (shop.length < 2) return showToast("Nhập tên sân / shop.");
  if (contact.length < 6) return showToast("Nhập SĐT hoặc Zalo để chủ web liên hệ.");
  const btn = document.getElementById("btn-ads-submit");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/monetization/ad-requests", {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        shop_name: shop,
        contact,
        package_id: state.adsPackageId || "",
        message: document.getElementById("input-ads-message").value.trim(),
        website: document.getElementById("input-ads-website").value,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(errorDetail(data, "Chưa gửi được yêu cầu. Thử lại sau."));
    document.getElementById("form-advertise").reset();
    renderAdRequestDone(data);
  } catch (err) {
    showToast(err.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderAdRequestDone(data) {
  const ad = state.monetization?.advertise || {};
  const pay = ad.payment;
  const pkg = data.package || null;
  document.getElementById("form-advertise")?.classList.add("hidden");
  document.getElementById("ads-packages")?.classList.add("hidden");
  document.getElementById("ads-done")?.classList.remove("hidden");
  document.getElementById("ads-done-id").textContent = data.id ? `#${data.id}` : "";

  const qrWrap = document.getElementById("ads-qr-image-wrap");
  const details = document.getElementById("ads-qr-details");
  const hint = document.getElementById("ads-done-hint");
  if (!pay || !pkg || !data.transfer_note) {
    hint.textContent = "Chủ web sẽ liên hệ bạn sớm để chốt gói và nội dung banner.";
    qrWrap.innerHTML = "";
    details.innerHTML = "";
    return;
  }
  hint.textContent =
    "Chủ web sẽ liên hệ bạn sớm. Muốn giữ chỗ ngay, chuyển khoản theo mã QR dưới đây và giữ nguyên nội dung chuyển khoản.";
  const qrUrl = buildVietQrUrl({
    bankId: pay.bank_id,
    accountNo: pay.account_no,
    accountName: pay.account_name || "",
    amount: pkg.price,
    addInfo: data.transfer_note,
  });
  qrWrap.innerHTML = `<img src="${qrUrl}" alt="Mã VietQR thanh toán gói quảng cáo" />`;
  details.innerHTML = `
    <div><span>Gói:</span><strong>${escapeHtml(pkg.name)} (${pkg.days} ngày)</strong></div>
    <div><span>Ngân hàng:</span><strong>${escapeHtml(pay.bank_id)}</strong></div>
    <div><span>Số tài khoản:</span><strong>${escapeHtml(pay.account_no)}</strong></div>
    ${pay.account_name ? `<div><span>Chủ tài khoản:</span><strong>${escapeHtml(pay.account_name)}</strong></div>` : ""}
    <div><span>Số tiền:</span><strong style="color:var(--primary-dark);">${vnd(pkg.price)}</strong></div>
    <div><span>Nội dung:</span><strong>${escapeHtml(data.transfer_note)}</strong></div>
  `;
}

// ---------- PRO plan per group: owner card, VietQR payment, monthly CSV report ----------

function groupIsPro() {
  return Boolean(state.group && state.group.is_pro);
}

function applyProGroupUi() {
  const isPro = groupIsPro();
  document.body.classList.toggle("is-pro-group", isPro);
  document.getElementById("group-bar-pro")?.classList.toggle("hidden", !isPro);
  renderMonetizationUi();
}

function formatDateVi(iso) {
  const [y, m, d] = String(iso || "").split("-");
  return y && m && d ? `${d}/${m}/${y}` : String(iso || "");
}

function daysFromTo(fromIso, toIso) {
  const a = Date.parse(`${fromIso}T00:00:00Z`);
  const b = Date.parse(`${toIso}T00:00:00Z`);
  return Number.isFinite(a) && Number.isFinite(b) ? Math.round((b - a) / 86400000) : 0;
}

function proMonthOptions(count = 12) {
  // Calendar months in Vietnam time (UTC+7), newest first.
  const now = new Date(Date.now() + 7 * 3600 * 1000);
  let y = now.getUTCFullYear();
  let m = now.getUTCMonth() + 1;
  const out = [];
  for (let i = 0; i < count; i += 1) {
    out.push({ value: `${y}-${String(m).padStart(2, "0")}`, label: `Tháng ${m}/${y}` });
    m -= 1;
    if (m === 0) {
      m = 12;
      y -= 1;
    }
  }
  return out;
}

async function refreshProCard() {
  const group = state.group;
  if (!group || group.role !== "owner") {
    state.pro = null;
    renderProCard();
    return;
  }
  try {
    const data = await api("/api/group/pro");
    if (!state.group || state.group.id !== group.id) return; // switched group meanwhile
    state.pro = { ...data, groupId: group.id };
    if (Boolean(data.is_pro) !== groupIsPro() || (data.pro_until || "") !== (state.group.pro_until || "")) {
      state.group.is_pro = Boolean(data.is_pro);
      state.group.pro_until = data.pro_until || "";
      applyProGroupUi();
      return; // applyProGroupUi → renderMonetizationUi → renderProCard
    }
  } catch (_) {
    if (!state.group || state.group.id !== group.id) return;
  }
  renderProCard();
}

function renderProCard() {
  const card = document.getElementById("group-pro-card");
  if (!card) return;
  const owner = Boolean(state.group && state.group.role === "owner");
  const cfgPro = state.monetization?.pro || null;
  const isPro = groupIsPro();
  if (!owner || (!isPro && !cfgPro)) {
    card.classList.add("hidden");
    card.innerHTML = "";
    return;
  }
  const plans = Array.isArray(cfgPro?.plans) ? cfgPro.plans : [];
  const entry = plans.find((p) => p.id === "month") || plans[0] || null;
  const pending = state.pro?.pending || null;
  const months = proMonthOptions();
  if (!months.some((mo) => mo.value === state.proMonth)) state.proMonth = months[0].value;

  const trial = state.pro?.groupId === state.group?.id ? state.pro?.trial || null : null;
  const onTrial = Boolean(isPro && trial?.active);
  const canTrial = Boolean(!isPro && trial?.available && trial.days > 0);
  let statusHtml;
  if (isPro) {
    const until = state.group.pro_until || "";
    const left = state.pro?.today && until ? daysFromTo(state.pro.today, until) + 1 : null;
    const soon = left !== null && left <= 7;
    statusHtml = onTrial
      ? `<p class="group-pro-status ${soon ? "is-warn" : "is-on"}">${iconImg("gift", "ico")} Nhóm đang <strong>dùng thử PRO</strong> tới hết <strong>${escapeHtml(
          formatDateVi(until)
        )}</strong>${left !== null ? ` (còn ${left} ngày)` : ""}. Nâng cấp trước khi hết hạn để giữ quyền lợi cho cả nhóm.</p>`
      : `<p class="group-pro-status ${soon ? "is-warn" : "is-on"}">${
          soon ? "⏳" : "✅"
        } Nhóm đang dùng PRO tới hết <strong>${escapeHtml(formatDateVi(until))}</strong>${
          left !== null ? ` (còn ${left} ngày)` : ""
        }.${soon && cfgPro ? " Gia hạn để không bị gián đoạn." : ""}</p>`;
  } else {
    statusHtml = `<p class="group-pro-status">${escapeHtml(cfgPro.description || "")}</p>`;
  }
  const actionBtn = canTrial
    ? `<button type="button" class="btn btn-primary btn-gradient btn-sm" data-pro-trial>Dùng thử ${trial.days} ngày miễn phí</button>`
    : cfgPro && entry
    ? `<button type="button" class="btn ${isPro && !onTrial ? "btn-secondary" : "btn-primary btn-gradient"} btn-sm" data-open-pro="card">${
        isPro && !onTrial
          ? "Gia hạn"
          : `Nâng cấp · ${vnd(entry.price)}/${entry.id === "year" ? "năm" : "tháng"}${entry.full_price ? ` (giảm ${cfgPro.promo?.percent || ""}%)` : ""}`
      }</button>`
    : "";
  const trialNote = canTrial && cfgPro && entry
    ? `<p class="muted small group-pro-trial-note">Không cần chuyển khoản, bật ngay cho cả nhóm. Muốn mua luôn? <button type="button" class="btn-link-tip" data-open-pro="card">Xem giá ${vnd(
        entry.price
      )}/${entry.id === "year" ? "năm" : "tháng"}</button></p>`
    : "";
  const refDays = state.pro?.groupId === state.group?.id ? Number(state.pro?.referral_days) || 0 : 0;
  const ref = state.pro?.groupId === state.group?.id ? state.pro?.referral || null : null;
  let referralHtml = "";
  if (ref?.gift_sessions && ref.gift_days) {
    // Đợt 5.6: both groups get the gift once the invited group has played a few real evenings.
    const mine = ref.mine;
    const mineHtml =
      mine && !mine.rewarded
        ? `<div class="group-pro-referral is-progress">${iconImg("gift", "ico")}<span>Nhóm bạn đến từ lời mời của <strong>${escapeHtml(mine.from_name)}</strong>. Chơi đủ <strong>${
            mine.need
          } buổi</strong> (từ 4 người) là <strong>cả 2 nhóm được ${mine.days} ngày PRO</strong> — ${
            mine.done ? `đã ${mine.done}/${mine.need}, ` : ""
          }còn ${mine.need - mine.done} buổi.</span><span class="pro-gift-bar" aria-hidden="true"><span style="width:${Math.round((mine.done / mine.need) * 100)}%"></span></span></div>`
        : "";
    referralHtml = `${mineHtml}<div class="group-pro-referral">${iconImg("gift", "ico")}<span>Mời nhóm khác dùng SmashPay: khi nhóm đó chơi đủ ${
      ref.gift_sessions
    } buổi, <strong>cả 2 nhóm được ${ref.gift_days} ngày PRO</strong>. Không cần ai trả tiền.${
      ref.invited ? ` <small class="muted">Đã mời ${ref.invited} nhóm${ref.gifts ? ` · nhận quà ${ref.gifts} lần` : ""}.</small>` : ""
    }</span><button type="button" class="btn btn-secondary btn-xs" data-pro-referral>Gửi link</button></div>`;
  } else if (refDays) {
    referralHtml = `<div class="group-pro-referral">${iconImg("gift", "ico")}<span>Giới thiệu nhóm khác dùng SmashPay: khi nhóm đó lên PRO, nhóm bạn được <strong>tặng ${refDays} ngày PRO</strong>.</span><button type="button" class="btn btn-secondary btn-xs" data-pro-referral>Gửi link</button></div>`;
  }
  const pendingHtml = pending
    ? `<p class="group-pro-pending">⏳ Đã gửi yêu cầu <strong>#${pending.id}</strong> (${escapeHtml(pending.plan_label || "")} · ${vnd(
        pending.price
      )}). PRO bật sau khi chủ web nhận được chuyển khoản. <button type="button" class="btn-link-tip" data-pro-show-qr>Xem lại mã QR</button></p>`
    : "";

  card.innerHTML = `
    <div class="group-pro-head">
      <div class="group-action-info">
        <span class="group-action-label">Gói của nhóm</span>
        <strong class="group-pro-title">${isPro ? "⭐ Nhóm PRO" : "⭐ Nâng cấp PRO"}</strong>
      </div>
      ${actionBtn}
    </div>
    ${statusHtml}
    ${trialNote}
    ${
      isPro
        ? ""
        : `<ul class="pro-perks pro-perks-compact">
            <li>🚫 Ẩn khu vực gợi ý mua sắm &amp; quảng cáo cho cả nhóm</li>
            <li>📊 Xuất báo cáo chi tiêu từng tháng (CSV / Excel), kèm sổ quỹ nhóm</li>
            ${state.monetization?.pro?.fund_pro_only ? "<li>💰 Quỹ nhóm: nộp quỹ, mỗi buổi tự trừ</li>" : ""}
            ${state.monetization?.pro?.deposit_pro_only ? "<li>🎟️ Cọc giữ chỗ chống bùng kèo</li>" : ""}
          </ul>`
    }
    ${pendingHtml}
    ${referralHtml}
    <div class="group-pro-export">
      <label for="select-pro-month" class="group-action-label">📊 Báo cáo tháng (CSV)</label>
      <div class="group-pro-export-row">
        <select id="select-pro-month" aria-label="Chọn tháng báo cáo">${months
          .map((mo) => `<option value="${mo.value}" ${mo.value === state.proMonth ? "selected" : ""}>${mo.label}</option>`)
          .join("")}</select>
        <button type="button" id="btn-pro-export" class="btn btn-secondary btn-sm">${isPro ? "⬇️ Tải báo cáo" : "🔒 Tải báo cáo"}</button>
      </div>
      ${isPro ? "" : `<p class="muted small group-pro-lock-hint">Mở khóa khi nhóm lên PRO.</p>`}
    </div>`;
  card.classList.remove("hidden");
}

async function startProTrial() {
  const days = Number(state.pro?.trial?.days) || 0;
  if (!days || !state.group) return;
  if (!confirm(`Bật dùng thử PRO ${days} ngày cho cả nhóm? Mỗi nhóm chỉ dùng thử được 1 lần, hết hạn tự về miễn phí.`)) return;
  try {
    const data = await api("/api/group/pro-trial", { method: "POST" });
    state.group.is_pro = true;
    state.group.pro_until = data.pro_until || "";
    state.pro = { ...(state.pro || {}), groupId: state.group.id, today: data.today, is_pro: true, pro_until: data.pro_until, trial: { days, available: false, active: true } };
    applyProGroupUi();
    closeModal("modal-pro");
    showToast(`🎁 Đã bật PRO dùng thử tới hết ${formatDateVi(data.pro_until)} cho cả nhóm!`);
  } catch (err) {
    showToast(err.message);
    refreshProCard();
  }
}

function renderProPlans() {
  const wrap = document.getElementById("pro-plans");
  const plans = state.monetization?.pro?.plans || [];
  if (!wrap) return;
  const month = plans.find((p) => p.id === "month");
  wrap.classList.toggle("hidden", plans.length === 0);
  wrap.innerHTML = plans
    .map((p) => {
      const active = p.id === state.proPlanId;
      const perMonth = p.id === "year" ? `~${vnd(Math.round(p.price / 12 / 1000) * 1000)}/tháng` : "Trả theo tháng";
      const saving =
        p.id === "year" && month && month.price * 12 > p.price
          ? `Tiết kiệm ${Math.round((1 - p.price / (month.price * 12)) * 100)}%`
          : "";
      return `
        <button type="button" class="ads-package ${active ? "active" : ""}" role="radio" aria-checked="${active}" data-pro-plan="${escapeHtml(p.id)}">
          <span class="ads-package-name">${escapeHtml(p.name)}</span>
          ${p.full_price ? `<s class="ads-package-was">${vnd(p.full_price)}</s>` : ""}
          <strong class="ads-package-price">${vnd(p.price)}</strong>
          ${p.promo ? `<span class="ads-package-promo">${escapeHtml(p.promo)}</span>` : ""}
          <span class="ads-package-meta">${p.days} ngày · ${perMonth}</span>
          ${saving ? `<span class="ads-package-desc">${saving}</span>` : ""}
        </button>`;
    })
    .join("");
}

function openProModal(source = "") {
  const pro = state.monetization?.pro;
  if (!pro || !state.group || state.group.role !== "owner") return;
  const plans = Array.isArray(pro.plans) ? pro.plans : [];
  if (!plans.some((p) => p.id === state.proPlanId)) {
    state.proPlanId = (plans.find((p) => p.id === "month") || plans[0] || {}).id || "";
  }
  document.getElementById("pro-modal-title").textContent = `⭐ ${pro.title || "SmashPay PRO cho nhóm"}`;
  document.getElementById("pro-perk-fund")?.classList.toggle("hidden", !pro.fund_pro_only);
  document.getElementById("pro-perk-deposit")?.classList.toggle("hidden", !pro.deposit_pro_only);
  document.getElementById("pro-perk-autopay")?.classList.toggle("hidden", !pro.autopay_pro_only);
  const desc = document.getElementById("pro-modal-desc");
  desc.textContent = pro.description || "";
  desc.classList.remove("hidden");
  document.getElementById("pro-modal-perks")?.classList.remove("hidden");
  document.getElementById("form-pro")?.classList.remove("hidden");
  document.getElementById("pro-done")?.classList.add("hidden");
  const trialBox = document.getElementById("pro-trial-box");
  const trial = state.pro?.groupId === state.group?.id ? state.pro?.trial : null;
  if (trialBox) {
    const canTrial = Boolean(!groupIsPro() && trial?.available && trial.days > 0);
    trialBox.classList.toggle("hidden", !canTrial);
    if (canTrial) {
      trialBox.innerHTML = `${iconImg("gift", "ico-lg")}<div><strong>Dùng thử ${trial.days} ngày miễn phí</strong><span class="muted small">Không cần chuyển khoản · bật ngay cho cả nhóm · mỗi nhóm 1 lần</span></div><button type="button" class="btn btn-primary btn-sm" data-pro-trial>Dùng thử</button>`;
    }
  }
  renderProPlans();
  openModal("modal-pro");
  trackMonetizationEvent("pro_open", source);
}

function showPendingProPayment() {
  const pending = state.pro?.pending;
  if (!pending) return;
  document.getElementById("pro-modal-title").textContent = `⭐ ${state.monetization?.pro?.title || "SmashPay PRO cho nhóm"}`;
  renderProPayment(pending, state.monetization?.pro?.payment || null);
  openModal("modal-pro");
}

async function submitProRequest(e) {
  e.preventDefault();
  if (!state.monetization?.pro) return;
  if (!state.proPlanId) return showToast("Chọn gói PRO trước.");
  const btn = document.getElementById("btn-pro-submit");
  if (btn) btn.disabled = true;
  try {
    const data = await api("/api/group/pro-requests", {
      method: "POST",
      body: JSON.stringify({
        plan_id: state.proPlanId,
        contact: document.getElementById("input-pro-contact")?.value.trim() || "",
      }),
    });
    state.pro = { ...(state.pro || {}), groupId: state.group?.id, pending: data.request };
    renderProPayment(data.request, data.payment);
    renderProCard();
  } catch (err) {
    showToast(err.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderProPayment(req, pay) {
  // Keep the QR above the fold on phones: the pitch is no longer needed here.
  document.getElementById("pro-modal-desc")?.classList.add("hidden");
  document.getElementById("pro-modal-perks")?.classList.add("hidden");
  document.getElementById("form-pro")?.classList.add("hidden");
  document.getElementById("pro-plans")?.classList.add("hidden");
  document.getElementById("pro-done")?.classList.remove("hidden");
  document.getElementById("pro-done-id").textContent = req?.id ? `#${req.id}` : "";
  const qrWrap = document.getElementById("pro-qr-image-wrap");
  const details = document.getElementById("pro-qr-details");
  const hint = document.getElementById("pro-done-hint");
  const rows = `
    <div><span>Gói:</span><strong>${escapeHtml(req.plan_label || "")}</strong></div>
    ${pay ? `<div><span>Ngân hàng:</span><strong>${escapeHtml(pay.bank_id)}</strong></div>` : ""}
    ${pay ? `<div><span>Số tài khoản:</span><strong>${escapeHtml(pay.account_no)}</strong></div>` : ""}
    ${pay?.account_name ? `<div><span>Chủ tài khoản:</span><strong>${escapeHtml(pay.account_name)}</strong></div>` : ""}
    <div><span>Số tiền:</span><strong style="color:var(--primary-dark);">${vnd(req.price)}</strong></div>
    <div><span>Nội dung:</span><strong>${escapeHtml(req.transfer_note || "")}</strong></div>`;
  details.innerHTML = rows;
  if (!pay) {
    hint.textContent = "Chủ web sẽ liên hệ bạn để hướng dẫn thanh toán và bật PRO cho nhóm.";
    qrWrap.innerHTML = "";
    return;
  }
  hint.textContent =
    "Quét mã để chuyển khoản và giữ nguyên nội dung chuyển khoản. PRO bật cho cả nhóm khi chủ web nhận được tiền (thường trong ngày).";
  const qrUrl = buildVietQrUrl({
    bankId: pay.bank_id,
    accountNo: pay.account_no,
    accountName: pay.account_name || "",
    amount: req.price,
    addInfo: req.transfer_note || "",
  });
  qrWrap.innerHTML = `<img src="${qrUrl}" alt="Mã VietQR thanh toán gói PRO" />`;
}

async function downloadMonthReport(monthOverride = "") {
  if (!groupIsPro()) {
    if (state.monetization?.pro) openProModal("export");
    else showToast("Báo cáo tháng dành cho nhóm PRO.");
    return;
  }
  const month = monthOverride || document.getElementById("select-pro-month")?.value || state.proMonth || "";
  const [y, m] = month.split("-");
  const label = y && m ? `tháng ${Number(m)}/${y}` : "tháng này";
  if (Array.isArray(state.sessions) && !state.sessions.some((s) => String(s.played_at || "").startsWith(month))) {
    showToast(`Nhóm chưa có buổi chơi nào trong ${label}.`);
    return;
  }
  const btn = document.getElementById("btn-pro-export");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch(`/api/group/report.csv?month=${encodeURIComponent(month)}`, { headers: authHeaders() });
    if (res.status === 401) {
      dropGroupAccess();
      return;
    }
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      if (res.status === 402) refreshProCard();
      showToast(errorDetail(data, "Không tải được báo cáo."));
      return;
    }
    const blob = await res.blob();
    const link = document.createElement("a");
    const named = (res.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/);
    link.href = URL.createObjectURL(blob);
    link.download = named ? named[1] : `smashpay-${month}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
    showToast(`Đã tải báo cáo ${label}.`);
  } catch (_) {
    showToast("Không tải được báo cáo. Kiểm tra mạng rồi thử lại.");
  } finally {
    if (btn) btn.disabled = false;
  }
}

// ---------- Coffee nudge right after a session is fully paid (moment of value) ----------

const TIP_NUDGE_KEY = "smashpay.tipNudgeAt";
const TIP_OPENED_KEY = "smashpay.tipOpenedAt";
const TIP_NUDGE_EVERY_MS = 14 * 24 * 60 * 60 * 1000;
const TIP_OPENED_QUIET_MS = 30 * 24 * 60 * 60 * 1000;

function msSinceStored(key) {
  const at = Number(localStorage.getItem(key) || 0);
  return at > 0 ? Date.now() - at : Infinity;
}

function hideTipNudge() {
  clearTimeout(hideTipNudge._t);
  document.getElementById("tip-nudge")?.classList.add("hidden");
}

function maybeShowTipNudge() {
  try {
    if (!state.monetization?.tip || groupIsPro()) return;
    // Lowest priority: not in the same app open as a greeting or milestone.
    if (typeof noticeShownThisLoad === "function" && noticeShownThisLoad()) return;
    if (msSinceStored(TIP_NUDGE_KEY) < TIP_NUDGE_EVERY_MS) return;
    if (msSinceStored(TIP_OPENED_KEY) < TIP_OPENED_QUIET_MS) return;
    const el = document.getElementById("tip-nudge");
    if (!el) return;
    localStorage.setItem(TIP_NUDGE_KEY, String(Date.now()));
    el.classList.remove("hidden");
    trackMonetizationEvent("tip_nudge_show", "settled");
    clearTimeout(hideTipNudge._t);
    hideTipNudge._t = setTimeout(hideTipNudge, 15000);
  } catch (_) {}
}

function openTipCoffeeModal() {
  const tip = state.monetization?.tip;
  if (!tip) return;
  const amounts = Array.isArray(tip.amounts) && tip.amounts.length ? tip.amounts : [15000, 30000, 50000];
  state.tipAmount = amounts.includes(state.tipAmount) ? state.tipAmount : amounts[Math.min(1, amounts.length - 1)];

  document.getElementById("tip-modal-title").innerHTML = `${iconImg("coffee", "ico ico-title")} ${escapeHtml(tip.title || "Mời tác giả ly cà phê")}`;
  document.getElementById("tip-modal-subtitle").textContent = tip.subtitle || "";
  const customInput = document.getElementById("input-tip-custom-amount");
  if (customInput) customInput.value = "";

  renderTipModalQr(amounts);
  hideTipNudge();
  openModal("modal-tip-coffee");
  trackMonetizationEvent("tip_open", String(state.tipAmount));
  try {
    localStorage.setItem(TIP_OPENED_KEY, String(Date.now()));
  } catch (_) {}
}

function renderTipModalQr(amountsOverride = null) {
  const tip = state.monetization?.tip;
  if (!tip) return;
  const amounts = amountsOverride || (Array.isArray(tip.amounts) && tip.amounts.length ? tip.amounts : [15000, 30000, 50000]);
  const chipsWrap = document.getElementById("tip-amount-chips");
  if (chipsWrap) {
    chipsWrap.innerHTML = amounts
      .map(
        (amt) =>
          `<button type="button" class="tip-chip ${Number(state.tipAmount) === amt ? "active" : ""}" data-tip-amount="${amt}">${vnd(amt)}</button>`
      )
      .join("");
  }

  const amount = Math.max(0, Math.round(Number(state.tipAmount) || 0));
  const addInfo = removeVietnameseTones(tip.note_prefix || "Ung ho SmashPay").slice(0, 50);
  const qrUrl = buildVietQrUrl({
    bankId: tip.bank_id,
    accountNo: tip.account_no,
    accountName: tip.account_name || "",
    amount,
    addInfo,
  });

  const qrWrap = document.getElementById("tip-qr-image-wrap");
  if (qrWrap) {
    qrWrap.innerHTML = `<img src="${qrUrl}" alt="Mã VietQR ủng hộ SmashPay" />`;
  }

  const detailsWrap = document.getElementById("tip-qr-details");
  if (detailsWrap) {
    detailsWrap.innerHTML = `
      <div><span>Ngân hàng:</span><strong>${escapeHtml(tip.bank_id)}</strong></div>
      <div><span>Số tài khoản:</span><strong>${escapeHtml(tip.account_no)}</strong></div>
      ${tip.account_name ? `<div><span>Chủ tài khoản:</span><strong>${escapeHtml(tip.account_name)}</strong></div>` : ""}
      <div><span>Số tiền:</span><strong style="color:var(--primary-dark);">${amount > 0 ? vnd(amount) : "Tùy tâm"}</strong></div>
      <div><span>Nội dung:</span><strong>${escapeHtml(addInfo)}</strong></div>
    `;
  }
}

function copyTipStk() {
  const stk = state.monetization?.tip?.account_no;
  if (!stk) return;
  const btn = document.getElementById("btn-copy-tip-stk");
  trackMonetizationEvent("tip_copy_stk", stk);
  copyGroupText(stk, `Đã copy STK ủng hộ: ${stk}`, btn);
}

// Admin code lives in static/admin.js and is fetched only when #admin-stats is opened.
const APP_ASSET_VERSION = (() => {
  try {
    return new URL(document.currentScript.src).searchParams.get("v") || "";
  } catch (_) {
    return "";
  }
})();
let adminScriptPromise = null;

function loadAdminScript() {
  if (window.SmashAdmin) return Promise.resolve(window.SmashAdmin);
  if (!adminScriptPromise) {
    adminScriptPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = `/static/admin.js?v=${encodeURIComponent(APP_ASSET_VERSION)}`;
      script.onload = () =>
        window.SmashAdmin ? resolve(window.SmashAdmin) : reject(new Error("Không tải được trang quản trị."));
      script.onerror = () => {
        adminScriptPromise = null;
        reject(new Error("Không tải được trang quản trị. Kiểm tra mạng rồi thử lại."));
      };
      document.head.appendChild(script);
    });
  }
  return adminScriptPromise;
}

// The badminton advisor lives in static/advisor.js and is fetched the first time it is opened.
let advisorScriptPromise = null;

// One try of the lazy advisor script; `retry` adds a cache-buster so a broken first answer is not reused.
function injectAdvisorScript(retry) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `/static/advisor.js?v=${encodeURIComponent(APP_ASSET_VERSION)}${retry ? `&r=${Date.now()}` : ""}`;
    script.onload = () => (window.SmashAdvisor ? resolve(window.SmashAdvisor) : reject(new Error("bad")));
    script.onerror = () => {
      script.remove();
      reject(new Error("net"));
    };
    document.head.appendChild(script);
  });
}

function loadAdvisorScript() {
  if (window.SmashAdvisor) return Promise.resolve(window.SmashAdvisor);
  if (!advisorScriptPromise) {
    // The first tap used to fail on a slow / dropped first load and only the second tap worked:
    // try once more by itself before telling the person.
    advisorScriptPromise = injectAdvisorScript(false)
      .catch(() => new Promise((r) => setTimeout(r, 700)).then(() => injectAdvisorScript(true)))
      .catch(() => {
        advisorScriptPromise = null;
        throw new Error("Không tải được mục tư vấn. Kiểm tra mạng rồi bấm Thử lại.");
      });
  }
  return advisorScriptPromise;
}

function advisorEnabled() {
  const cfg = state.monetization;
  // Before the config arrives (or on an old server) keep the advisor available.
  return !cfg || !cfg.advisor || cfg.advisor.enabled !== false;
}

function openAdvisor(source = "", tab = "") {
  if (!advisorEnabled()) {
    showToast("Mục tư vấn đang tạm tắt.");
    return;
  }
  openModal("modal-advisor");
  trackMonetizationEvent("advisor_open", source);
  const body = document.getElementById("advisor-body");
  if (!window.SmashAdvisor && body) body.innerHTML = `<p class="muted small">Đang tải…</p>`;
  loadAdvisorScript()
    .then((advisor) => advisor.open(tab))
    .catch((err) => {
      // Say it inside the popup (not only a toast) and offer a retry right there.
      if (!body) return showToast(err.message);
      body.innerHTML = `<div class="advisor-load-error"><p>${escapeHtml(err.message)}</p><button type="button" class="btn btn-primary btn-sm" id="btn-advisor-retry">Thử lại</button></div>`;
      document.getElementById("btn-advisor-retry")?.addEventListener("click", () => openAdvisor(source, tab));
    });
}

const ADVISOR_HASHES = { "#tu-van": "", "#tu-van-vot": "racket", "#luat": "rules", "#luat-cau-long": "rules" };

function checkAdvisorHash() {
  const hash = window.location.hash;
  if (!(hash in ADVISOR_HASHES)) return;
  // Clear the hash so the same shared link opens the advisor again next time.
  try {
    history.replaceState(null, "", window.location.pathname + window.location.search);
  } catch (_) {}
  openAdvisor("link", ADVISOR_HASHES[hash]);
}

// Trang quản trị riêng (Đợt 6.1): /quan-tri. Địa chỉ cũ /#admin-stats chuyển về đây.
const ADMIN_PATH = "/quan-tri";

function checkAdminStatsHash() {
  const onPath = window.location.pathname.replace(/\/+$/, "") === ADMIN_PATH;
  if (!onPath && window.location.hash !== "#admin-stats") return;
  if (!onPath) {
    try {
      history.replaceState(null, "", ADMIN_PATH);
    } catch (_) {}
  }
  document.body.classList.add("admin-open");
  openModal("modal-admin-stats");
  loadAdminScript()
    .then((admin) => admin.open())
    .catch((err) => showToast(err.message));
}

function bindMonetizationEvents() {
  document.getElementById("btn-tip-coffee")?.addEventListener("click", openTipCoffeeModal);
  document.getElementById("btn-footer-tip-coffee")?.addEventListener("click", openTipCoffeeModal);
  document.getElementById("btn-copy-tip-stk")?.addEventListener("click", copyTipStk);

  document.getElementById("tip-amount-chips")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-tip-amount]");
    if (!btn) return;
    state.tipAmount = Number(btn.dataset.tipAmount) || 0;
    const customInput = document.getElementById("input-tip-custom-amount");
    if (customInput) customInput.value = "";
    renderTipModalQr();
    trackMonetizationEvent("tip_amount", String(state.tipAmount));
  });

  document.getElementById("input-tip-custom-amount")?.addEventListener("input", (e) => {
    const raw = Number(e.target.value);
    if (Number.isFinite(raw) && raw > 0) {
      state.tipAmount = Math.round(raw);
      renderTipModalQr();
    }
  });

  document.getElementById("monetization-shelf")?.addEventListener("click", (e) => {
    const promo = e.target.closest("[data-promo-code]");
    if (promo) {
      copyGroupText(promo.dataset.promoCode, `Đã copy mã ưu đãi: ${promo.dataset.promoCode}`);
      return;
    }
    const adsBtn = e.target.closest("[data-open-advertise]");
    if (adsBtn) {
      openAdvertiseModal(adsBtn.dataset.openAdvertise || "shelf");
      return;
    }
    const link = e.target.closest("[data-monetize-event]");
    if (link) {
      trackMonetizationEvent(link.dataset.monetizeEvent, link.dataset.monetizeTarget || "");
    }
  });

  document.getElementById("btn-footer-advertise")?.addEventListener("click", () => openAdvertiseModal("footer"));
  document.getElementById("footer-social")?.addEventListener("click", (e) => {
    const link = e.target.closest("[data-social]");
    if (link) trackMonetizationEvent("social_click", link.dataset.social);
  });
  document.getElementById("ads-packages")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-ads-package]");
    if (!btn) return;
    state.adsPackageId = btn.dataset.adsPackage;
    renderAdsPackages();
    trackMonetizationEvent("ads_package", state.adsPackageId);
  });
  document.getElementById("form-advertise")?.addEventListener("submit", submitAdRequest);
  document.getElementById("btn-ads-contact")?.addEventListener("click", () => trackMonetizationEvent("ads_contact", "zalo"));

  document.getElementById("btn-tip-nudge-open")?.addEventListener("click", () => {
    trackMonetizationEvent("tip_nudge_open", "settled");
    openTipCoffeeModal();
  });
  document.getElementById("btn-tip-nudge-close")?.addEventListener("click", hideTipNudge);
  document.getElementById("btn-moment-nudge-close")?.addEventListener("click", hideMomentNudge);

  const proCard = document.getElementById("group-pro-card");
  proCard?.addEventListener("click", (e) => {
    const openBtn = e.target.closest("[data-open-pro]");
    if (openBtn) {
      openProModal(openBtn.dataset.openPro || "card");
      return;
    }
    if (e.target.closest("[data-pro-show-qr]")) {
      showPendingProPayment();
      return;
    }
    if (e.target.closest("[data-pro-trial]")) {
      startProTrial();
      return;
    }
    if (e.target.closest("[data-pro-referral]")) {
      shareReferral();
      return;
    }
    if (e.target.closest("#btn-pro-export")) downloadMonthReport();
  });
  proCard?.addEventListener("change", (e) => {
    if (e.target.id === "select-pro-month") state.proMonth = e.target.value;
  });
  document.getElementById("pro-plans")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-pro-plan]");
    if (!btn) return;
    state.proPlanId = btn.dataset.proPlan;
    renderProPlans();
    trackMonetizationEvent("pro_plan", state.proPlanId);
  });
  document.getElementById("form-pro")?.addEventListener("submit", submitProRequest);
  document.getElementById("pro-trial-box")?.addEventListener("click", (e) => {
    if (e.target.closest("[data-pro-trial]")) startProTrial();
  });

  window.addEventListener("hashchange", checkAdminStatsHash);
  window.addEventListener("hashchange", checkAdvisorHash);
  bindGrowthEvents();
}

// ---------- Growth: bank-account offer, ?ref= referrals, session summary image ----------

const REFERRAL_KEY = "smashpay.ref";
const REFERRAL_MAX_AGE_MS = 60 * 24 * 3600 * 1000;

// Luật Quảng cáo sửa đổi (hiệu lực 1/1/2026): người xem phải nhận ra đâu là quảng cáo,
// so a custom badge ("Ưu đãi", "Hot"…) still carries the word "Tài trợ".
function sponsorBadgeText(badge) {
  const text = String(badge || "").trim();
  if (!text) return "Tài trợ";
  return /tài trợ|quảng cáo/i.test(text) ? text : `Tài trợ · ${text}`;
}

function bankOfferHtml(placement) {
  const offer = state.monetization?.bank_offer;
  if (!offer || !offer.url) return "";
  const label = `${offer.cta_text || "Mở tài khoản"}${offer.bank_name ? ` ${offer.bank_name}` : ""}`;
  return `
    <div class="bank-offer-card">
      <span class="bank-offer-icon">${iconImg("bank", "")}</span>
      <div class="bank-offer-text">
        <strong>${escapeHtml(offer.title || "Chưa có tài khoản nhận tiền?")}</strong>
        ${offer.description ? `<span>${escapeHtml(offer.description)}</span>` : ""}
        ${offer.bonus_text ? `<span class="bank-offer-bonus">${iconImg("gift")} ${escapeHtml(offer.bonus_text)}</span>` : ""}
        ${
          offer.ref_code
            ? `<span class="bank-offer-ref">Nhập mã giới thiệu <button type="button" class="bank-offer-code" data-copy-ref="${escapeHtml(
                offer.ref_code
              )}" title="Bấm để sao chép">${escapeHtml(offer.ref_code)} ${COPY_ICON_SVG}</button> khi mở tài khoản</span>`
            : ""
        }
        <small class="ad-label">Liên kết giới thiệu · SmashPay có thể nhận thưởng từ ngân hàng</small>
      </div>
      <a class="btn btn-secondary btn-sm" href="${escapeHtml(offer.url)}" target="_blank" rel="noopener noreferrer sponsored" data-bank-offer="${escapeHtml(placement)}">${escapeHtml(label)} →</a>
    </div>`;
}

// Only people without an account number see the offer: the ones who need one to get paid.
function updateMemberBankOffer() {
  const box = document.getElementById("bank-offer-member");
  if (!box) return;
  const accNo = document.getElementById("input-member-accno")?.value.trim();
  const html = accNo ? "" : bankOfferHtml("member");
  box.innerHTML = html;
  box.classList.toggle("hidden", !html);
}

function captureReferralFromUrl() {
  const url = new URL(window.location.href);
  const ref = (url.searchParams.get("ref") || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!url.searchParams.has("ref")) return;
  const src = (url.searchParams.get("src") || "").replace(/[^a-z_]/gi, "").toLowerCase().slice(0, 16);
  if (ref.length >= 4 && ref.length <= 12) {
    localStorage.setItem(REFERRAL_KEY, JSON.stringify({ code: ref, at: Date.now(), src }));
    trackMonetizationEvent("ref_open", src || "link");
  }
  url.searchParams.delete("ref");
  url.searchParams.delete("src");
  window.history.replaceState(null, "", url.pathname + url.search + url.hash);
}

function pendingReferralCode() {
  try {
    const saved = JSON.parse(localStorage.getItem(REFERRAL_KEY) || "null");
    if (saved && saved.code && Date.now() - Number(saved.at || 0) < REFERRAL_MAX_AGE_MS) return saved.code;
  } catch (_) {}
  localStorage.removeItem(REFERRAL_KEY);
  return "";
}

function pendingReferralSource() {
  try {
    const saved = JSON.parse(localStorage.getItem(REFERRAL_KEY) || "null");
    return (saved && saved.src) || "";
  } catch (_) {
    return "";
  }
}

async function loadReferral() {
  if (!state.group) return null;
  if (state.referral && state.referral.groupId === state.group.id) return state.referral;
  try {
    const data = await api("/api/group/referral");
    state.referral = { ...data, groupId: state.group.id };
    return state.referral;
  } catch (_) {
    return null;
  }
}

function referralUrl(ref) {
  return ref && ref.ref_code ? `${window.location.origin}/?ref=${encodeURIComponent(ref.ref_code)}` : window.location.origin;
}

async function shareReferral() {
  if (!state.group) {
    showToast("Vào nhóm trước rồi mới lấy được link giới thiệu.");
    return;
  }
  const ref = await loadReferral();
  const link = referralUrl(ref);
  const text =
    "Nhóm mình chia tiền cầu lông bằng SmashPay: tạo buổi, tự chia tiền sân/cầu/nước, mỗi người có mã VietQR để chuyển. Miễn phí, không cần cài app 👉 " +
    link;
  trackMonetizationEvent("referral_share", navigator.share ? "native" : "copy");
  const thanks = ref && ref.referred_groups ? ` · ${ref.referred_groups} nhóm đã dùng nhờ bạn 🎉` : "";
  if (navigator.share) {
    try {
      await navigator.share({ title: "SmashPay", text });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  copyGroupText(text, `Đã copy link giới thiệu${thanks}`);
}

// ----- Session summary image (canvas) -----

const SHARE_FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';

function fitText(ctx, text, maxWidth) {
  if (ctx.measureText(text).width <= maxWidth) return text;
  let cut = text;
  while (cut.length > 1 && ctx.measureText(`${cut}…`).width > maxWidth) cut = cut.slice(0, -1);
  return `${cut}…`;
}

function wrapLines(ctx, text, maxWidth) {
  const lines = [];
  let line = "";
  text.split(" ").forEach((word) => {
    const next = line ? `${line} ${word}` : word;
    if (line && ctx.measureText(next).width > maxWidth) {
      lines.push(line);
      line = word;
    } else {
      line = next;
    }
  });
  if (line) lines.push(line);
  return lines;
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function drawSessionSummary(canvas, data, refLink, moments = []) {
  const { session, summary, settlements } = data;
  const W = 1080;
  const PAD = 64;
  const ROW_H = 112;
  const MAX_ROWS = 12;
  const c = summary.category_totals || {};
  const cats = [
    ["Sân", c.court],
    ["Cầu", c.shuttle],
    ["Gửi xe", c.parking],
    ["Bánh", c.snack],
    ["Nước", c.drink],
    ["Khác", c.other],
  ]
    .filter(([, v]) => Number(v) > 0)
    .map(([k, v]) => `${k} ${vnd(v)}`)
    .join(" · ");
  const rows = settlements.slice(0, MAX_ROWS);
  const extra = settlements.length - rows.length;

  const ctx = canvas.getContext("2d");
  ctx.font = `500 34px ${SHARE_FONT}`;
  const catLines = cats ? wrapLines(ctx, cats, W - PAD * 2) : [];
  const listH = rows.length ? rows.length * (ROW_H + 16) + (extra > 0 ? 56 : 0) : 120;
  const MOMENT_H = 56;
  const momentsH = moments.length ? 48 + 70 + moments.length * MOMENT_H + 24 : 0;
  const H = 300 + momentsH + 210 + catLines.length * 46 + 90 + listH + 190;
  canvas.width = W;
  canvas.height = H;

  ctx.fillStyle = "#f8fafc";
  ctx.fillRect(0, 0, W, H);

  // Header band
  const grad = ctx.createLinearGradient(0, 0, W, 300);
  grad.addColorStop(0, "#10b981");
  grad.addColorStop(1, "#047857");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, 300);
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  ctx.font = `700 36px ${SHARE_FONT}`;
  ctx.fillText("🏸 SmashPay · Tổng kết buổi chơi", PAD, 92);
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 64px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, session.title || "Buổi cầu lông", W - PAD * 2), PAD, 182);
  ctx.font = `500 34px ${SHARE_FONT}`;
  ctx.fillStyle = "rgba(255,255,255,0.88)";
  const dateText = String(session.played_at || "").split("-").reverse().join("/");
  const people = (summary.member_summaries || []).length;
  ctx.fillText(`${dateText}${people ? ` · ${people} người` : ""}`, PAD, 246);

  // "Tối nay có gì": the evening's best moments before the money.
  let y = 300;
  if (moments.length) {
    const boxY = y + 48;
    const boxH = 70 + moments.length * MOMENT_H + 24;
    roundRect(ctx, PAD, boxY, W - PAD * 2, boxH, 32);
    const mg = ctx.createLinearGradient(PAD, boxY, W - PAD, boxY + boxH);
    mg.addColorStop(0, "#fdf2f8");
    mg.addColorStop(1, "#ecfdf5");
    ctx.fillStyle = mg;
    ctx.fill();
    ctx.strokeStyle = "#fbcfe8";
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = "#9d174d";
    ctx.font = `800 38px ${SHARE_FONT}`;
    ctx.fillText(`✨ ${highlightsTitle(session)}`, PAD + 32, boxY + 60);
    ctx.fillStyle = "#1e293b";
    ctx.font = `600 32px ${SHARE_FONT}`;
    moments.forEach((line, i) => {
      ctx.fillText(fitText(ctx, line, W - PAD * 2 - 64), PAD + 32, boxY + 70 + (i + 1) * MOMENT_H - 8);
    });
    y = boxY + boxH;
  }

  // Total
  y += 80;
  ctx.fillStyle = "#64748b";
  ctx.font = `600 32px ${SHARE_FONT}`;
  ctx.fillText("Tổng chi", PAD, y);
  y += 84;
  ctx.fillStyle = "#047857";
  ctx.font = `800 76px ${SHARE_FONT}`;
  ctx.fillText(vnd(summary.total_spent), PAD, y);
  y += 46;
  ctx.fillStyle = "#475569";
  ctx.font = `500 34px ${SHARE_FONT}`;
  catLines.forEach((line) => {
    ctx.fillText(line, PAD, y + 10);
    y += 46;
  });

  // Transfers
  y += 70;
  ctx.fillStyle = "#0f172a";
  ctx.font = `800 40px ${SHARE_FONT}`;
  ctx.fillText(rows.length ? "💸 Ai chuyển cho ai" : "✅ Mọi người đã cân bằng", PAD, y);
  y += 30;
  rows.forEach((s) => {
    roundRect(ctx, PAD, y, W - PAD * 2, ROW_H, 24);
    ctx.fillStyle = s.is_paid ? "#ecfdf5" : "#ffffff";
    ctx.fill();
    ctx.strokeStyle = s.is_paid ? "#a7f3d0" : "#e2e8f0";
    ctx.lineWidth = 2;
    ctx.stroke();
    const amount = vnd(s.amount);
    ctx.font = `800 40px ${SHARE_FONT}`;
    const amountW = ctx.measureText(amount).width;
    ctx.fillStyle = s.is_paid ? "#047857" : "#0f172a";
    ctx.textAlign = "right";
    ctx.fillText(amount, W - PAD - 28, y + 70);
    ctx.textAlign = "left";
    const nameMax = W - PAD * 2 - 56 - amountW - 40;
    ctx.fillStyle = "#0f172a";
    ctx.font = `700 36px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, `${s.is_paid ? "✅" : "⏳"} ${s.from_name} → ${s.to_name}`, nameMax), PAD + 28, y + 52);
    ctx.fillStyle = "#64748b";
    ctx.font = `500 28px ${SHARE_FONT}`;
    const sub = s.is_paid
      ? "Đã chuyển"
      : s.to_bank_id && s.to_account_no
      ? `${s.to_bank_id} · ${s.to_account_no}`
      : "Chưa có STK người nhận";
    ctx.fillText(fitText(ctx, sub, nameMax), PAD + 28, y + 92);
    y += ROW_H + 16;
  });
  if (extra > 0) {
    ctx.fillStyle = "#64748b";
    ctx.font = `600 32px ${SHARE_FONT}`;
    ctx.fillText(`+ ${extra} lượt chuyển khác — xem trong app`, PAD, y + 36);
    y += 56;
  }
  if (!rows.length) y += 90;

  // Footer: every shared image doubles as an invite to SmashPay.
  const footY = H - 150;
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, footY, W, 150);
  ctx.fillStyle = "#ffffff";
  ctx.font = `700 34px ${SHARE_FONT}`;
  ctx.fillText("Chia tiền cầu lông trong 1 phút · miễn phí", PAD, footY + 62);
  ctx.fillStyle = "#6ee7b7";
  ctx.font = `600 30px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, refLink.replace(/^https?:\/\//, ""), W - PAD * 2), PAD, footY + 112);
}

async function openShareImage() {
  if (!state.current || !state.current.session) return;
  const btn = document.getElementById("btn-share-image");
  if (btn) btn.disabled = true;
  try {
    const [ref, highlights] = await Promise.all([loadReferral(), prefetchSessionHighlights(state.current.session, true)]);
    const link = referralUrl(ref);
    const canvas = document.createElement("canvas");
    drawSessionSummary(canvas, state.current, link, sessionHighlightLines(highlights));
    await presentShareImage(canvas, {
      fileName: `smashpay-${state.current.session.played_at || "buoi-choi"}.png`,
      text: `🏸 ${state.current.session.title} — chi tiết & mã VietQR: ${window.location.origin}`,
      title: "Ảnh tổng kết buổi chơi",
      hint: "Gửi ảnh vào nhóm Zalo để mọi người thấy ai chuyển cho ai. Trên điện thoại có thể nhấn giữ ảnh để lưu hoặc chuyển tiếp.",
      source: "open",
    });
  } catch (err) {
    showToast(err.message || "Không tạo được ảnh.");
  } finally {
    if (btn) btn.disabled = false;
  }
}

// Shared by the session summary and the Giải mini result image.
async function presentShareImage(canvas, { fileName, text, title, hint, source }) {
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) throw new Error("Trình duyệt không tạo được ảnh.");
  if (state.shareImageUrl) URL.revokeObjectURL(state.shareImageUrl);
  state.shareImageUrl = URL.createObjectURL(blob);
  state.shareImageFile = new File([blob], fileName, { type: "image/png" });
  state.shareImageText = text;
  document.getElementById("share-image-title").textContent = title;
  document.getElementById("share-image-hint").textContent = hint;
  const preview = document.getElementById("share-image-preview");
  preview.src = state.shareImageUrl;
  preview.alt = title;
  const download = document.getElementById("btn-share-image-download");
  download.href = state.shareImageUrl;
  download.download = fileName;
  const canShareFile = Boolean(navigator.canShare && navigator.canShare({ files: [state.shareImageFile] }));
  document.getElementById("btn-share-image-native").classList.toggle("hidden", !canShareFile);
  // The text carries the link: a separate copy button, since Zalo on iPhone often drops text sent with a photo.
  const hasText = Boolean(text && /https?:\/\//.test(text));
  document.getElementById("btn-share-image-copy").classList.toggle("hidden", !hasText);
  document.getElementById("share-image-text-note").classList.toggle("hidden", !hasText);
  trackMonetizationEvent("share_image", source);
  openModal("modal-share-image");
}

const KO_SHORT = { "Chung kết": "CK", "Bán kết": "BK", "Tứ kết": "TK", "Tranh hạng ba": "H3" };

function drawTournamentImage(canvas, t, refLink) {
  const W = 1080;
  const PAD = 64;
  const ko = t.format === "knockout";
  const standings = ko ? [] : t.standings.slice(0, 10);
  const places = ko ? (t.placements || []).filter((p) => p.place <= 4) : [];
  const played = t.matches.filter((m) => m.score_a !== null && m.score_b !== null);
  const results = played.slice(-12);
  const ROW = 64;
  const champH = t.champion ? 190 : 0;
  const tableH = ko ? ROW * Math.max(1, places.length) : ROW * (standings.length + 1);
  const H = 300 + champH + 110 + tableH + 110 + (results.length ? results.length * 58 : 70) + 60 + 150;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fffbeb";
  ctx.fillRect(0, 0, W, H);

  // Header band: warm trophy colours.
  const grad = ctx.createLinearGradient(0, 0, W, 300);
  grad.addColorStop(0, "#f59e0b");
  grad.addColorStop(1, "#db2777");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, 300);
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  ctx.font = `700 36px ${SHARE_FONT}`;
  ctx.fillText("🏆 SmashPay · Giải mini", PAD, 92);
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 64px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, t.title || "Giải mini", W - PAD * 2), PAD, 182);
  ctx.font = `500 34px ${SHARE_FONT}`;
  ctx.fillStyle = "rgba(255,255,255,0.9)";
  const sub = [state.group?.name, ko ? "Loại trực tiếp" : "", t.mode === "doubles" ? "Đánh đôi" : "Đánh đơn", `${t.points} điểm`, `${t.teams.length} đội`]
    .filter(Boolean)
    .join(" · ");
  ctx.fillText(fitText(ctx, sub, W - PAD * 2), PAD, 246);

  let y = 300;
  if (t.champion) {
    y += 40;
    roundRect(ctx, PAD, y, W - PAD * 2, 130, 28);
    const g2 = ctx.createLinearGradient(PAD, y, W - PAD, y + 130);
    g2.addColorStop(0, "#fef3c7");
    g2.addColorStop(1, "#fce7f3");
    ctx.fillStyle = g2;
    ctx.fill();
    ctx.strokeStyle = "#fcd34d";
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = "#b45309";
    ctx.font = `700 30px ${SHARE_FONT}`;
    ctx.fillText("🥇 Vô địch", PAD + 32, y + 50);
    ctx.fillStyle = "#78350f";
    ctx.font = `800 48px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, t.champion.name, W - PAD * 2 - 64), PAD + 32, y + 106);
    y += 150;
  }

  if (ko) {
    // Places instead of a table: champion, runner-up, third (or shared thirds), fourth.
    y += 70;
    ctx.fillStyle = "#0f172a";
    ctx.font = `800 40px ${SHARE_FONT}`;
    ctx.fillText("Thứ hạng", PAD, y);
    y += 24;
    if (!places.length) {
      ctx.fillStyle = "#64748b";
      ctx.font = `500 30px ${SHARE_FONT}`;
      ctx.fillText("Giải đang diễn ra.", PAD, y + 44);
      y += ROW;
    }
    places.forEach((p, i) => {
      if (i === 0 && p.place === 1) {
        roundRect(ctx, PAD, y - 8, W - PAD * 2, ROW - 4, 16);
        ctx.fillStyle = "#fef9c3";
        ctx.fill();
      }
      const medal = p.place === 1 ? "🥇" : p.place === 2 ? "🥈" : p.place === 3 ? "🥉" : "🎖️";
      ctx.fillStyle = "#b45309";
      ctx.font = `700 30px ${SHARE_FONT}`;
      ctx.fillText(`${medal} ${p.label}`, PAD + 16, y + 38);
      ctx.fillStyle = "#0f172a";
      ctx.font = `700 32px ${SHARE_FONT}`;
      ctx.textAlign = "right";
      ctx.fillText(fitText(ctx, p.name, W - PAD * 2 - 360), W - PAD - 16, y + 38);
      ctx.textAlign = "left";
      y += ROW;
    });
  } else {
    // Standings
    y += 70;
    ctx.fillStyle = "#0f172a";
    ctx.font = `800 40px ${SHARE_FONT}`;
    ctx.fillText("Bảng xếp hạng", PAD, y);
    y += 24;
    const cols = [W - PAD - 300, W - PAD - 200, W - PAD - 100, W - PAD];
    ctx.font = `700 26px ${SHARE_FONT}`;
    ctx.fillStyle = "#64748b";
    ctx.textAlign = "right";
    ["Trận", "Thắng", "Thua", "HS"].forEach((label, i) => ctx.fillText(label, cols[i] - 12, y + 42));
    ctx.textAlign = "left";
    y += ROW;
    standings.forEach((r, i) => {
      if (i === 0 && r.played) {
        roundRect(ctx, PAD, y - 8, W - PAD * 2, ROW - 4, 16);
        ctx.fillStyle = "#fef9c3";
        ctx.fill();
      }
      ctx.fillStyle = "#0f172a";
      ctx.font = `700 32px ${SHARE_FONT}`;
      ctx.fillText(`${r.rank}.`, PAD + 16, y + 38);
      ctx.font = `600 32px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, r.name, cols[0] - PAD - 170), PAD + 70, y + 38);
      ctx.textAlign = "right";
      [r.played, r.won, r.lost, `${r.diff > 0 ? "+" : ""}${r.diff}`].forEach((v, k) => {
        ctx.font = `${k === 1 ? 800 : 600} 32px ${SHARE_FONT}`;
        ctx.fillStyle = k === 1 ? "#047857" : "#0f172a";
        ctx.fillText(String(v), cols[k] - 12, y + 38);
      });
      ctx.textAlign = "left";
      y += ROW;
    });
  }

  // Results
  y += 70;
  ctx.fillStyle = "#0f172a";
  ctx.font = `800 40px ${SHARE_FONT}`;
  ctx.fillText("Kết quả", PAD, y);
  y += 20;
  if (!results.length) {
    ctx.fillStyle = "#64748b";
    ctx.font = `500 30px ${SHARE_FONT}`;
    ctx.fillText("Chưa có trận nào kết thúc.", PAD, y + 44);
    y += 70;
  }
  results.forEach((m) => {
    const score = `${m.score_a} – ${m.score_b}`;
    ctx.font = `800 32px ${SHARE_FONT}`;
    const scoreW = ctx.measureText(score).width;
    const center = W / 2;
    const half = (W - PAD * 2 - scoreW) / 2 - 24;
    ctx.fillStyle = "#0f172a";
    ctx.textAlign = "center";
    ctx.fillText(score, center, y + 42);
    ctx.font = `${m.score_a > m.score_b ? 800 : 500} 30px ${SHARE_FONT}`;
    ctx.fillStyle = m.score_a > m.score_b ? "#047857" : "#334155";
    ctx.textAlign = "right";
    const prefix = ko ? `${KO_SHORT[m.round_name] || m.round_name.replace("Vòng ", "V")} · ` : m.stage === "final" ? "CK · " : "";
    ctx.fillText(fitText(ctx, prefix + m.a_name, half), center - scoreW / 2 - 24, y + 42);
    ctx.font = `${m.score_b > m.score_a ? 800 : 500} 30px ${SHARE_FONT}`;
    ctx.fillStyle = m.score_b > m.score_a ? "#047857" : "#334155";
    ctx.textAlign = "left";
    ctx.fillText(fitText(ctx, m.b_name, half), center + scoreW / 2 + 24, y + 42);
    y += 58;
  });
  ctx.textAlign = "left";

  // Footer: the image is also an invite.
  const footY = H - 150;
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, footY, W, 150);
  ctx.fillStyle = "#ffffff";
  ctx.font = `700 34px ${SHARE_FONT}`;
  ctx.fillText("Xếp lịch giải & chia tiền cầu lông · miễn phí", PAD, footY + 62);
  ctx.fillStyle = "#fcd34d";
  ctx.font = `600 30px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, refLink.replace(/^https?:\/\//, ""), W - PAD * 2), PAD, footY + 112);
}

async function openTournamentImage(t) {
  try {
    const ref = await loadReferral();
    const canvas = document.createElement("canvas");
    drawTournamentImage(canvas, t, referralUrl(ref));
    await presentShareImage(canvas, {
      fileName: `smashpay-giai-mini-${t.id}.png`,
      text: `🏆 ${t.title}${t.champion ? ` — vô địch: ${t.champion.name}` : ""}. Xếp lịch & tính điểm bằng SmashPay: ${referralUrl(ref)}`,
      title: "Ảnh kết quả giải",
      hint: "Gửi ảnh vào nhóm Zalo để cả nhóm xem bảng xếp hạng và kết quả. Trên điện thoại có thể nhấn giữ ảnh để lưu hoặc chuyển tiếp.",
      source: "tournament",
    });
  } catch (err) {
    showToast(err.message || "Không tạo được ảnh.");
  }
}

// ----- Giải mở: ảnh bảng đấu + nhánh đấu gửi Zalo -----

function otLoadImage(src) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

const OT_IMG = { W: 1080, PAD: 56, GAP: 30, CELL: 116, BOX: 96, GROW: 44 };

function otImageGroupCardH(g) {
  return 64 + g.rows.length * OT_IMG.GROW + 18;
}

function drawOtGroupCard(ctx, g, x, y, w, advance) {
  const { GROW } = OT_IMG;
  const h = otImageGroupCardH(g);
  roundRect(ctx, x, y, w, h, 22);
  ctx.fillStyle = "#ffffff";
  ctx.fill();
  ctx.strokeStyle = g.done ? "#86efac" : "#d1fae5";
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.fillStyle = "#065f46";
  ctx.font = `800 30px ${SHARE_FONT}`;
  ctx.fillText(`Bảng ${g.name}`, x + 22, y + 44);
  ctx.fillStyle = "#64748b";
  ctx.font = `600 22px ${SHARE_FONT}`;
  ctx.textAlign = "right";
  ctx.fillText(g.done ? "Đã xong" : "Đang đánh", x + w - 22, y + 44);
  ctx.textAlign = "left";
  let ry = y + 64;
  g.rows.forEach((r) => {
    const top = g.done ? r.qualified : r.played > 0 && r.rank <= advance;
    if (top) {
      roundRect(ctx, x + 10, ry + 2, w - 20, GROW - 4, 12);
      ctx.fillStyle = g.done ? "#dcfce7" : "#f0fdf4";
      ctx.fill();
    }
    ctx.fillStyle = "#0f172a";
    ctx.font = `700 24px ${SHARE_FONT}`;
    ctx.fillText(`${r.rank}.`, x + 22, ry + 30);
    ctx.font = `${top ? 700 : 500} 24px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, r.name, w - 64 - 150), x + 58, ry + 30);
    ctx.textAlign = "right";
    ctx.fillStyle = "#047857";
    ctx.font = `800 24px ${SHARE_FONT}`;
    ctx.fillText(`${r.won}T`, x + w - 96, ry + 30);
    ctx.fillStyle = "#475569";
    ctx.font = `600 22px ${SHARE_FONT}`;
    ctx.fillText(`${r.diff > 0 ? "+" : ""}${r.diff}`, x + w - 22, ry + 30);
    ctx.textAlign = "left";
    ry += GROW;
  });
}

function drawOtMatchBox(ctx, m, x, y, w, fs) {
  const { BOX } = OT_IMG;
  const scored = m.score_a !== null && m.score_b !== null;
  roundRect(ctx, x, y, w, BOX, 14);
  ctx.fillStyle = "#ffffff";
  ctx.fill();
  ctx.strokeStyle = scored ? "#6ee7b7" : "#cbd5e1";
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.strokeStyle = "#e2e8f0";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(x + 10, y + BOX / 2);
  ctx.lineTo(x + w - 10, y + BOX / 2);
  ctx.stroke();
  ["a", "b"].forEach((k, i) => {
    const name = m[`${k}_name`];
    const score = m[`score_${k}`];
    const other = m[`score_${k === "a" ? "b" : "a"}`];
    const win = scored && score > other;
    const baseY = y + (i === 0 ? BOX / 2 - 14 : BOX - 14);
    ctx.font = name ? `${win ? 800 : 500} ${fs}px ${SHARE_FONT}` : `italic 500 ${fs - 2}px ${SHARE_FONT}`;
    ctx.fillStyle = !name ? "#94a3b8" : win ? "#047857" : scored ? "#64748b" : "#0f172a";
    ctx.fillText(fitText(ctx, name || m[`${k}_hint`] || "Chờ xác định", w - (scored ? 70 : 24)), x + 12, baseY);
    if (scored) {
      ctx.textAlign = "right";
      ctx.font = `800 ${fs}px ${SHARE_FONT}`;
      ctx.fillStyle = win ? "#047857" : "#64748b";
      ctx.fillText(String(score), x + w - 12, baseY);
      ctx.textAlign = "left";
    }
  });
}

function drawOpenTourImage(canvas, t, ev, medal) {
  const { W, PAD, GAP, CELL, BOX } = OT_IMG;
  const b = ev.bracket;
  const groups = b.groups || [];
  const places = (b.placements || []).filter((p) => p.place > 1 && p.place <= 4); // the champion has its own box
  const sponsors = t.sponsors || [];
  const rounds = b.rounds || 1;
  const first = Math.max(1, rounds - 3); // at most 4 columns: from the last 16 on
  const shown = rounds - first + 1;
  const size = 2 ** rounds;
  const ko = b.matches.filter((m) => m.stage !== "third");
  const third = b.matches.find((m) => m.stage === "third");
  const at = new Map(ko.map((m) => [`${m.round}:${m.slot}`, m]));
  const firstCount = size >> first;
  const colW = (W - PAD * 2 - GAP * (shown - 1)) / shown;
  const fs = colW >= 300 ? 28 : colW >= 220 ? 24 : 21;

  const cardW = (W - PAD * 2 - 24) / 2;
  const groupRows = [];
  for (let i = 0; i < groups.length; i += 2) {
    groupRows.push(Math.max(...groups.slice(i, i + 2).map(otImageGroupCardH)) + 24);
  }
  const champH = b.champion ? 160 : 0;
  const placesH = places.length ? 20 + places.length * 54 : 0;
  const groupsH = groups.length ? 80 + groupRows.reduce((a, c) => a + c, 0) : 0;
  const koH = 90 + (first > 1 ? 40 : 0) + firstCount * CELL + (third ? 170 : 0);
  const sponsorH = sponsors.length ? 110 : 0;
  const H = 280 + champH + placesH + groupsH + koH + sponsorH + 40 + 150;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#f0fdf4";
  ctx.fillRect(0, 0, W, H);

  // Header: mint → violet, the medal mascot on the right.
  const grad = ctx.createLinearGradient(0, 0, W, 280);
  grad.addColorStop(0, "#10b981");
  grad.addColorStop(1, "#8b5cf6");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, 280);
  const textW = W - PAD * 2 - (medal ? 170 : 0);
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  ctx.font = `700 32px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, `SmashPay · ${t.title}`, textW), PAD, 82);
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 62px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, ev.name, textW), PAD, 166);
  ctx.font = `500 30px ${SHARE_FONT}`;
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  const sub = [
    groups.length ? `Vòng bảng → loại trực tiếp` : "Loại trực tiếp",
    `${b.teams} ${otUnit(ev)}`,
    openTourWhen(t),
  ].join(" · ");
  ctx.fillText(fitText(ctx, sub, textW), PAD, 222);
  if (t.venue) {
    ctx.font = `500 26px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, t.venue, textW), PAD, 258);
  }
  if (medal) ctx.drawImage(medal, W - PAD - 150, 64, 150, 150);

  let y = 280;
  if (b.champion) {
    y += 30;
    roundRect(ctx, PAD, y, W - PAD * 2, 118, 28);
    const g2 = ctx.createLinearGradient(PAD, y, W - PAD, y + 118);
    g2.addColorStop(0, "#fef3c7");
    g2.addColorStop(1, "#fce7f3");
    ctx.fillStyle = g2;
    ctx.fill();
    ctx.strokeStyle = "#fcd34d";
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = "#b45309";
    ctx.font = `700 28px ${SHARE_FONT}`;
    ctx.fillText("🥇 Vô địch", PAD + 30, y + 44);
    ctx.fillStyle = "#78350f";
    ctx.font = `800 44px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, b.champion.name, W - PAD * 2 - 60), PAD + 30, y + 96);
    y += 130;
  }
  if (places.length) {
    y += 20;
    places.forEach((p) => {
      const icon = p.place === 2 ? "🥈" : p.place === 3 ? "🥉" : "🎖️";
      ctx.fillStyle = "#b45309";
      ctx.font = `700 28px ${SHARE_FONT}`;
      ctx.fillText(`${icon} ${p.label}`, PAD + 12, y + 36);
      ctx.fillStyle = "#0f172a";
      ctx.font = `700 30px ${SHARE_FONT}`;
      ctx.textAlign = "right";
      ctx.fillText(fitText(ctx, p.name, W - PAD * 2 - 340), W - PAD - 12, y + 36);
      ctx.textAlign = "left";
      y += 54;
    });
  }

  if (groups.length) {
    y += 70;
    ctx.fillStyle = "#0f172a";
    ctx.font = `800 38px ${SHARE_FONT}`;
    ctx.fillText(`Vòng bảng · lấy ${b.advance === 2 ? "nhất, nhì" : "đội nhất"} mỗi bảng`, PAD, y);
    y += 10;
    groupRows.forEach((rowH, i) => {
      groups.slice(i * 2, i * 2 + 2).forEach((g, k) => drawOtGroupCard(ctx, g, PAD + k * (cardW + 24), y + 14, cardW, b.advance));
      y += rowH;
    });
  }

  // Knockout bracket: one column per round, lines from each match to the next.
  y += 70;
  ctx.fillStyle = "#0f172a";
  ctx.font = `800 38px ${SHARE_FONT}`;
  ctx.fillText(groups.length ? "Vòng loại trực tiếp" : "Nhánh đấu", PAD, y);
  if (first > 1) {
    y += 40;
    ctx.fillStyle = "#64748b";
    ctx.font = `500 24px ${SHARE_FONT}`;
    ctx.fillText(`Ảnh hiện từ ${b.matches.find((m) => m.round === first)?.round_name || `vòng ${first}`} — xem đủ nhánh trong link.`, PAD, y);
  }
  const top = y + 56;
  ctx.font = `700 24px ${SHARE_FONT}`;
  ctx.fillStyle = "#64748b";
  for (let r = first; r <= rounds; r += 1) {
    const name = b.matches.find((m) => m.round === r && m.stage !== "third")?.round_name || "";
    ctx.fillText(fitText(ctx, name, colW), PAD + (r - first) * (colW + GAP), top - 14);
  }
  for (let r = first; r <= rounds; r += 1) {
    const c = r - first;
    const x = PAD + c * (colW + GAP);
    const block = CELL * 2 ** c;
    for (let s = 0; s < size >> r; s += 1) {
      const cy = top + (s + 0.5) * block;
      const m = at.get(`${r}:${s}`);
      if (r < rounds) {
        const ny = top + ((s >> 1) + 0.5) * block * 2;
        ctx.strokeStyle = "#a7f3d0";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(x + colW, cy);
        ctx.lineTo(x + colW + GAP / 2, cy);
        ctx.lineTo(x + colW + GAP / 2, ny);
        ctx.lineTo(x + colW + GAP, ny);
        ctx.stroke();
      }
      if (m) {
        drawOtMatchBox(ctx, m, x, cy - BOX / 2, colW, fs);
      } else if (r === 1) {
        const next = at.get(`2:${s >> 1}`);
        const who = next ? next[s % 2 === 0 ? "a_name" : "b_name"] || next[s % 2 === 0 ? "a_hint" : "b_hint"] : "";
        roundRect(ctx, x, cy - 34, colW, 68, 14);
        ctx.fillStyle = "#f8fafc";
        ctx.fill();
        ctx.fillStyle = "#64748b";
        ctx.font = `italic 600 ${fs - 3}px ${SHARE_FONT}`;
        ctx.fillText(fitText(ctx, who || "—", colW - 20), x + 12, cy - 4);
        ctx.fillStyle = "#94a3b8";
        ctx.font = `500 ${fs - 8}px ${SHARE_FONT}`;
        ctx.fillText("miễn vòng đầu", x + 12, cy + 22);
      }
    }
  }
  if (third) {
    const x = PAD + (shown - 1) * (colW + GAP);
    const ty = top + firstCount * CELL + 30;
    ctx.fillStyle = "#64748b";
    ctx.font = `700 24px ${SHARE_FONT}`;
    ctx.fillText(third.round_name || "Tranh hạng ba", x, ty);
    drawOtMatchBox(ctx, third, x, ty + 16, colW, fs);
  }
  y = top + firstCount * CELL + (third ? 170 : 0);

  if (sponsors.length) {
    y += 30;
    roundRect(ctx, PAD, y, W - PAD * 2, 80, 20);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.strokeStyle = "#fbcfe8";
    ctx.lineWidth = 3;
    ctx.stroke();
    roundRect(ctx, PAD + 18, y + 20, 116, 40, 12);
    ctx.fillStyle = "#fce7f3";
    ctx.fill();
    ctx.fillStyle = "#be185d";
    ctx.font = `800 24px ${SHARE_FONT}`;
    ctx.fillText("Tài trợ", PAD + 34, y + 49);
    ctx.fillStyle = "#0f172a";
    ctx.font = `700 28px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, sponsors.map((sp) => sp.name).join(" · "), W - PAD * 2 - 170), PAD + 152, y + 50);
  }

  const footY = H - 150;
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, footY, W, 150);
  ctx.fillStyle = "#ffffff";
  ctx.font = `700 32px ${SHARE_FONT}`;
  ctx.fillText("Lịch thi đấu, nhánh đấu & kết quả trực tiếp:", PAD, footY + 60);
  ctx.fillStyle = "#6ee7b7";
  ctx.font = `600 30px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, openTourLink(t.token).replace(/^https?:\/\//, ""), W - PAD * 2), PAD, footY + 110);
}

async function openOpenTourImage(t, ev) {
  if (!ev?.bracket) return;
  try {
    const medal = await otLoadImage("/static/img/icons/medal.svg");
    const canvas = document.createElement("canvas");
    drawOpenTourImage(canvas, t, ev, medal);
    const champ = ev.bracket.champion;
    await presentShareImage(canvas, {
      fileName: `smashpay-giai-${t.token}-${ev.id}.png`,
      text: `🏆 ${t.title} — ${ev.name}${champ ? ` — vô địch: ${champ.name}` : ""}. Lịch thi đấu & nhánh đấu: ${openTourLink(t.token)}`,
      title: "Ảnh nhánh đấu",
      hint: "Gửi ảnh vào nhóm Zalo của giải để VĐV xem bảng đấu, nhánh đấu và kết quả. Trên điện thoại có thể nhấn giữ ảnh để lưu hoặc chuyển tiếp.",
      source: "open_tour",
    });
  } catch (err) {
    showToast(err.message || "Không tạo được ảnh.");
  }
}

async function shareImageNative() {
  if (!state.shareImageFile) return;
  try {
    await navigator.share({ files: [state.shareImageFile], text: state.shareImageText, title: "SmashPay" });
    trackMonetizationEvent("share_image", "native");
  } catch (err) {
    if (!err || err.name !== "AbortError") showToast("Máy này chưa chia sẻ ảnh được, hãy bấm Tải ảnh.");
  }
}

// ---------- Nhìn lại tháng / năm của nhóm (recap + ảnh gửi Zalo) ----------

const recapState = { period: "", data: null, loading: false };

function vnNowParts() {
  // The calendar in Vietnam (UTC+7), whatever time zone the phone is set to.
  const vn = new Date(Date.now() + 7 * 3600 * 1000);
  return { year: vn.getUTCFullYear(), month: vn.getUTCMonth(), day: vn.getUTCDate() };
}

function recapYearKey() {
  // In January the year worth looking back on is the one that just ended.
  const now = vnNowParts();
  return String(now.month === 0 ? now.year - 1 : now.year);
}

function recapMonthKey() {
  const now = vnNowParts();
  return `${now.year}-${String(now.month + 1).padStart(2, "0")}`;
}

function renderRecapCard() {
  const card = document.getElementById("recap-card");
  if (!card) return;
  const show = Boolean(state.group) && Array.isArray(state.sessions) && state.sessions.length > 0;
  card.classList.toggle("hidden", !show);
  if (!show) return;
  const month = vnNowParts().month;
  const yearBtn = document.getElementById("btn-recap-year");
  if (yearBtn) yearBtn.textContent = `Năm ${recapYearKey()}`;
  // December and January: the year in review is the star of the card.
  const yearTime = month === 11 || month === 0;
  card.classList.toggle("is-year-time", yearTime);
  const title = document.getElementById("recap-card-title");
  if (title) title.textContent = yearTime ? `Tổng kết năm ${recapYearKey()} của nhóm` : "Nhìn lại cùng nhóm";
}

async function openRecap(kind) {
  if (!state.group) return openGroupGate(true);
  const period = kind === "year" ? recapYearKey() : kind === "month" ? recapMonthKey() : String(kind || "");
  trackMonetizationEvent("recap_open", period.length === 4 ? "year" : "month");
  openModal("modal-recap");
  await loadRecap(period);
}

async function loadRecap(period) {
  recapState.period = period;
  recapState.loading = true;
  const body = document.getElementById("recap-body");
  if (body && !recapState.data) body.innerHTML = `<p class="muted small recap-loading">Đang tổng kết…</p>`;
  body?.classList.add("is-loading");
  try {
    const data = await api(`/api/group/recap?period=${encodeURIComponent(period)}`);
    if (recapState.period !== period) return; // a newer choice is on its way
    recapState.data = data;
    renderRecap();
  } catch (err) {
    if (body) body.innerHTML = `<p class="muted small">${escapeHtml(err.message || "Không tải được tổng kết.")}</p>`;
  } finally {
    recapState.loading = false;
    body?.classList.remove("is-loading");
  }
}

function recapPeriodOptions(d) {
  const opt = (o) => `<option value="${escapeHtml(o.key)}"${o.key === d.period.key ? " selected" : ""}>${escapeHtml(o.label)}</option>`;
  const years = d.available?.years || [];
  const months = d.available?.months || [];
  const known = [...years, ...months].some((o) => o.key === d.period.key);
  return `
    ${known ? "" : `<option value="${escapeHtml(d.period.key)}" selected>${escapeHtml(d.period.label)}</option>`}
    ${years.length ? `<optgroup label="Cả năm">${years.map(opt).join("")}</optgroup>` : ""}
    ${months.length ? `<optgroup label="Từng tháng">${months.map(opt).join("")}</optgroup>` : ""}`;
}

function recapHighlights(d) {
  const m = d.money;
  const g = d.matches;
  const items = [];
  if (m.top_backer) {
    items.push({ icon: "piggy", label: "Ứng tiền nhiều nhất", value: m.top_backer.name, note: `${vnd(m.top_backer.paid)} trả trước cho cả nhóm` });
  }
  if (g.most_wins) {
    items.push({ icon: "cup", label: "Thắng nhiều nhất", value: g.most_wins.name, note: `${g.most_wins.wins}/${g.most_wins.played} trận · ${g.most_wins.win_rate}%` });
  }
  if (g.climber) {
    items.push({ icon: "chart", label: "Tiến bộ nhất", value: g.climber.name, note: `+${g.climber.change} điểm Elo` });
  }
  if (g.best_pair) {
    items.push({ icon: "pairs", label: "Cặp đôi ăn ý", value: g.best_pair.name, note: `thắng ${g.best_pair.wins}/${g.best_pair.played} trận đánh cùng` });
  }
  if (g.best_streak) {
    items.push({ icon: "scorecard", label: "Chuỗi thắng dài nhất", value: g.best_streak.name, note: `${g.best_streak.best_streak} trận liền` });
  }
  if (g.thriller) {
    const t = g.thriller;
    items.push({
      icon: "scorecard",
      label: "Trận kịch tính nhất",
      value: `${t.score[0]}–${t.score[1]}`,
      note: `${t.a_name} gặp ${t.b_name}${t.played_at ? ` · ${formatDateVi(String(t.played_at).slice(0, 10))}` : ""}`,
    });
  }
  (d.tournaments || []).slice(-3).forEach((t) => {
    items.push({ icon: "cup", label: `Vô địch ${t.title}`, value: t.champion, note: t.format === "knockout" ? "Giải loại trực tiếp" : "Giải vòng tròn" });
  });
  if (m.busiest_month) {
    items.push({ icon: "calendar", label: "Tháng sôi động nhất", value: m.busiest_month.label, note: `${m.busiest_month.sessions} buổi chơi` });
  }
  if (m.favourite_weekday) {
    items.push({ icon: "calendar", label: "Ngày hay đánh nhất", value: m.favourite_weekday.label, note: `${m.favourite_weekday.sessions}/${m.sessions} buổi` });
  }
  return items;
}

function recapShuttleSpend(d) {
  const row = (d.money.categories || []).find((c) => c.category === "shuttle");
  return row ? row.amount : 0;
}

function renderRecap() {
  const body = document.getElementById("recap-body");
  const d = recapState.data;
  if (!body || !d) return;
  const m = d.money;
  const g = d.matches;
  document.getElementById("recap-modal-title").textContent = d.period.kind === "year" ? `Tổng kết ${d.period.label.toLowerCase()}` : `Nhìn lại ${d.period.label.toLowerCase()}`;
  const stats = [
    { value: m.sessions, label: "buổi chơi" },
    { value: vnd(m.total), label: m.sessions ? `tổng chi · ~${vnd(m.avg_session)}/buổi` : "tổng chi" },
  ];
  if (g.matches) stats.push({ value: g.matches, label: `trận đã lưu · ${g.players} người` });
  if (m.hours?.minutes) stats.push({ value: playHoursText(m.hours.minutes), label: "trên sân" });
  if (d.shuttles) stats.push({ value: d.shuttles, label: "quả cầu trong kho" });
  const hero = `
    <div class="recap-hero">
      <div class="recap-hero-head">
        <div>
          <small>${escapeHtml(d.group_name || state.group?.name || "")}</small>
          <h4>${escapeHtml(d.period.label)}</h4>
        </div>
        <select id="recap-period" class="recap-period" aria-label="Chọn tháng hoặc năm">${recapPeriodOptions(d)}</select>
      </div>
      <div class="recap-stats">
        ${stats.map((s) => `<div class="recap-stat"><strong>${escapeHtml(String(s.value))}</strong><span>${escapeHtml(s.label)}</span></div>`).join("")}
      </div>
    </div>`;
  if (!d.has_data) {
    body.innerHTML = `${hero}
      <div class="recap-empty">
        ${iconImg("recap", "recap-empty-ico")}
        <p>Chưa có buổi chơi hay trận đấu nào trong ${escapeHtml(d.period.label.toLowerCase())}.</p>
        <p class="muted small">Chọn tháng khác ở trên, hoặc ghi buổi chơi và lưu kết quả trận để cuối tháng có tổng kết nhé.</p>
      </div>`;
    return;
  }
  const most = m.most_present || [];
  const present = most.length
    ? `<section class="recap-section">
        <h5>Chăm đi nhất</h5>
        <ol class="recap-present">
          ${most
            .map(
              (p, i) => `
            <li>
              <span class="recap-rank rank-${i + 1}">${i + 1}</span>
              <span class="recap-present-name">${escapeHtml(p.name)}</span>
              <span class="recap-present-bar" aria-hidden="true"><i style="width:${Math.max(6, p.rate)}%"></i></span>
              <span class="recap-present-count">${p.sessions}/${m.sessions} buổi${p.minutes ? ` · ${playHoursText(p.minutes)}` : ""}</span>
            </li>`
            )
            .join("")}
        </ol>
      </section>`
    : "";
  const highlights = recapHighlights(d);
  const highlightHtml = highlights.length
    ? `<section class="recap-section">
        <h5>Điểm nhấn</h5>
        <div class="recap-highlights">
          ${highlights
            .map(
              (h) => `
            <div class="recap-hl">
              ${iconImg(h.icon, "recap-hl-ico")}
              <div>
                <small>${escapeHtml(h.label)}</small>
                <strong>${escapeHtml(h.value)}</strong>
                <span>${escapeHtml(h.note)}</span>
              </div>
            </div>`
            )
            .join("")}
        </div>
      </section>`
    : "";
  const maxCat = Math.max(1, ...m.categories.map((c) => c.amount));
  const shuttleSpend = recapShuttleSpend(d);
  const shop = shuttleSpend > 0 ? shuttleShopAffiliate() : null;
  const money = m.sessions
    ? `<section class="recap-section">
        <h5>Tiền bạc</h5>
        <ul class="recap-cats">
          ${m.categories
            .map(
              (c) => `
            <li>
              <span>${escapeHtml(CAT_META[c.category]?.label || c.category)}</span>
              <span class="recap-cat-bar" aria-hidden="true"><i style="width:${Math.max(4, Math.round((100 * c.amount) / maxCat))}%"></i></span>
              <strong>${vnd(c.amount)}</strong>
            </li>`
            )
            .join("")}
        </ul>
        ${
          shop
            ? `<div class="recap-tip">
                ${iconImg("tube", "recap-tip-ico")}
                <span>Tiền cầu ${escapeHtml(d.period.label.toLowerCase())}: <b>${vnd(shuttleSpend)}</b>. Mua theo ống / thùng thường rẻ hơn mua lẻ ở sân.</span>
                <span class="recap-tip-cta">
                  <a class="btn btn-secondary btn-xs" href="${escapeHtml(shop.url)}" target="_blank" rel="noopener noreferrer sponsored" data-monetize-event="affiliate_click" data-monetize-target="shuttle">${escapeHtml(shop.cta_text || "Xem giá cầu")} ↗</a>
                  <small class="ad-label">Link tiếp thị</small>
                </span>
              </div>`
            : ""
        }
        <details class="recap-members">
          <summary>Từng người (${m.members.length})</summary>
          <table>
            <thead><tr><th>Tên</th><th>Buổi</th><th>Phần chịu</th><th>TB/buổi</th></tr></thead>
            <tbody>
              ${m.members
                .map(
                  (p) => `<tr><td>${escapeHtml(p.name)}</td><td>${p.sessions}</td><td>${vnd(p.consumed)}</td><td>${p.sessions ? vnd(p.avg) : "—"}</td></tr>`
                )
                .join("")}
            </tbody>
          </table>
        </details>
      </section>`
    : "";
  const isOwner = state.group?.role === "owner";
  const report =
    d.period.kind === "month" && isOwner && m.sessions && (groupIsPro() || state.monetization?.pro)
      ? `<button type="button" class="btn btn-secondary" data-recap-report>${groupIsPro() ? "Tải báo cáo Excel" : "🔒 Báo cáo Excel (PRO)"}</button>`
      : "";
  body.innerHTML = `${hero}${present}${recapHoursHtml(d)}${highlightHtml}${money}
    <div class="recap-actions">
      ${m.sessions ? `<button type="button" class="btn btn-primary" data-recap-story>${iconImg("recap")} Bộ thẻ ${d.period.kind === "year" ? `Nhìn lại ${escapeHtml(d.period.key)}` : "gửi Zalo"}</button>` : ""}
      <button type="button" class="btn ${m.sessions ? "btn-secondary" : "btn-primary"}" data-recap-image>${iconImg("picture")} Ảnh gửi nhóm</button>
      <button type="button" class="btn btn-secondary" data-recap-copy>Copy gửi Zalo</button>
      ${report}
    </div>`;
}

// Đợt 8.10: hours on court, only from sessions with a start and an end time.
function playHoursText(minutes) {
  const n = Number(minutes) || 0;
  if (n < 60) return `${n} phút`;
  const h = Math.round((n / 60) * 2) / 2;
  return `${String(h).replace(".", ",")} giờ`;
}

function recapHoursHtml(d) {
  const h = d.money?.hours;
  if (!h || !d.money.sessions) return "";
  const missing = h.untimed_sessions
    ? `<p class="muted small">${h.untimed_sessions} buổi chưa ghi giờ kết thúc nên chưa tính${
        state.group?.role === "owner" ? " — mở buổi → Sửa buổi → Giờ bắt đầu / kết thúc" : ""
      }.</p>`
    : "";
  if (!h.minutes) {
    return `<section class="recap-section"><h5>Giờ trên sân</h5><p class="muted small">Chưa buổi nào có đủ giờ bắt đầu và kết thúc, nên app chưa tính giờ chơi (không đoán).</p>${
      state.group?.role === "owner" ? `<p class="muted small">Ghi giờ ở Sửa buổi → Giờ bắt đầu / kết thúc.</p>` : ""
    }</section>`;
  }
  const top = Math.max(...h.by.map((b) => b.minutes), 1);
  return `<section class="recap-section">
      <h5>Giờ trên sân · ${playHoursText(h.minutes)}</h5>
      <ol class="recap-hours">
        ${h.by
          .map(
            (b) => `<li><span>${escapeHtml(d.period.kind === "year" ? b.label : `Tuần ${b.label}`)}</span><span class="recap-present-bar" aria-hidden="true"><i style="width:${Math.max(
              6,
              Math.round((100 * b.minutes) / top)
            )}%"></i></span><span>${playHoursText(b.minutes)} · ${b.sessions} buổi</span></li>`
          )
          .join("")}
      </ol>
      ${missing}
    </section>`;
}

function recapShareLines(d) {
  const m = d.money;
  const lines = [`✨ ${d.period.kind === "year" ? "Tổng kết" : "Nhìn lại"} ${d.period.label.toLowerCase()} · ${d.group_name || state.group?.name || ""}`];
  if (m.sessions) lines.push(`🏸 ${m.sessions} buổi · tổng chi ${vnd(m.total)} (~${vnd(m.avg_session)}/buổi)`);
  if (m.hours?.minutes) lines.push(`⏱️ ${playHoursText(m.hours.minutes)} trên sân${m.hours.untimed_sessions ? ` (${m.hours.timed_sessions} buổi có ghi giờ)` : ""}`);
  if (m.most_present?.length) lines.push(`🙋 Chăm nhất: ${m.most_present.map((p) => `${p.name} ${p.sessions}/${m.sessions}`).join(", ")}`);
  recapHighlights(d).forEach((h) => lines.push(`• ${h.label}: ${h.value} (${h.note})`));
  return lines;
}

async function copyRecapText() {
  const d = recapState.data;
  if (!d) return;
  const ref = await loadReferral().catch(() => null);
  const text = [...recapShareLines(d), "", `Chia tiền & tổng kết cầu lông bằng SmashPay: ${referralUrl(ref)}`].join("\n");
  trackMonetizationEvent("recap_share", "copy");
  (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
    .then(() => showToast("Đã copy tổng kết. Dán vào nhóm Zalo nhé!"))
    .catch(() => window.prompt("Copy tổng kết:", text));
}

function shortVnd(n) {
  const v = Number(n) || 0;
  if (Math.abs(v) >= 1e6) return `${(v / 1e6).toLocaleString("vi-VN", { maximumFractionDigits: v >= 1e8 ? 0 : 2 })} triệu`;
  if (Math.abs(v) >= 1e3) return `${Math.round(v / 1e3)}k`;
  return vnd(v);
}

function drawSparkle(ctx, x, y, r, color) {
  ctx.beginPath();
  ctx.moveTo(x, y - r);
  ctx.quadraticCurveTo(x + r * 0.2, y - r * 0.2, x + r, y);
  ctx.quadraticCurveTo(x + r * 0.2, y + r * 0.2, x, y + r);
  ctx.quadraticCurveTo(x - r * 0.2, y + r * 0.2, x - r, y);
  ctx.quadraticCurveTo(x - r * 0.2, y - r * 0.2, x, y - r);
  ctx.fillStyle = color;
  ctx.fill();
}

function drawRecapImage(canvas, d, refLink) {
  const W = 1080;
  const PAD = 64;
  const m = d.money;
  const g = d.matches;
  const most = (m.most_present || []).slice(0, 3);
  const highlights = recapHighlights(d).slice(0, 7);
  const ROW = 78;
  const HL = 112;
  const H = 330 + 230 + (most.length ? 90 + most.length * ROW : 0) + (highlights.length ? 90 + highlights.length * HL : 0) + 60 + 150;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#f0fdfa";
  ctx.fillRect(0, 0, W, H);

  // Header: the app's mint → teal, with a few sparkles.
  const grad = ctx.createLinearGradient(0, 0, W, 330);
  grad.addColorStop(0, "#059669");
  grad.addColorStop(0.5, "#10b981");
  grad.addColorStop(1, "#2dd4bf");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, 330);
  drawSparkle(ctx, W - 120, 92, 30, "#fde68a");
  drawSparkle(ctx, W - 64, 168, 16, "#fbcfe8");
  drawSparkle(ctx, W - 190, 236, 12, "#ffffff");
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  ctx.font = `700 36px ${SHARE_FONT}`;
  ctx.fillText(`✨ SmashPay · ${d.period.kind === "year" ? "Tổng kết năm" : "Nhìn lại tháng"}`, PAD, 96);
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 76px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, d.period.label, W - PAD * 2), PAD, 194);
  ctx.font = `600 36px ${SHARE_FONT}`;
  ctx.fillStyle = "rgba(255,255,255,0.92)";
  ctx.fillText(fitText(ctx, d.group_name || state.group?.name || "", W - PAD * 2), PAD, 262);

  // Big numbers.
  let y = 370;
  const tiles = [
    { value: String(m.sessions), label: "buổi chơi", bg: "#d1fae5", fg: "#047857" },
    { value: shortVnd(m.total), label: "tổng chi", bg: "#fce7f3", fg: "#be185d" },
    g.matches ? { value: String(g.matches), label: "trận đã lưu", bg: "#e0f2fe", fg: "#0369a1" } : { value: shortVnd(m.avg_session), label: "mỗi buổi", bg: "#e0f2fe", fg: "#0369a1" },
  ];
  const gap = 24;
  const tw = (W - PAD * 2 - gap * 2) / 3;
  tiles.forEach((t, i) => {
    const x = PAD + i * (tw + gap);
    roundRect(ctx, x, y, tw, 170, 28);
    ctx.fillStyle = t.bg;
    ctx.fill();
    ctx.fillStyle = t.fg;
    ctx.font = `800 52px ${SHARE_FONT}`;
    ctx.textAlign = "center";
    ctx.fillText(fitText(ctx, t.value, tw - 30), x + tw / 2, y + 88);
    ctx.font = `600 28px ${SHARE_FONT}`;
    ctx.fillStyle = "#334155";
    ctx.fillText(t.label, x + tw / 2, y + 136);
    ctx.textAlign = "left";
  });
  y += 230;

  if (most.length) {
    ctx.fillStyle = "#0f172a";
    ctx.font = `800 40px ${SHARE_FONT}`;
    ctx.fillText("Chăm đi nhất", PAD, y + 40);
    y += 90;
    const medals = ["#fbbf24", "#cbd5e1", "#fdba74"];
    most.forEach((p, i) => {
      ctx.beginPath();
      ctx.arc(PAD + 26, y + 18, 26, 0, Math.PI * 2);
      ctx.fillStyle = medals[i];
      ctx.fill();
      ctx.fillStyle = "#0f172a";
      ctx.font = `800 28px ${SHARE_FONT}`;
      ctx.textAlign = "center";
      ctx.fillText(String(i + 1), PAD + 26, y + 28);
      ctx.textAlign = "left";
      ctx.font = `700 34px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, p.name, 330), PAD + 72, y + 30);
      const barX = PAD + 420;
      const barW = W - PAD - barX - 190;
      roundRect(ctx, barX, y + 6, barW, 26, 13);
      ctx.fillStyle = "#e2e8f0";
      ctx.fill();
      roundRect(ctx, barX, y + 6, Math.max(26, (barW * p.rate) / 100), 26, 13);
      ctx.fillStyle = "#34d399";
      ctx.fill();
      ctx.fillStyle = "#047857";
      ctx.font = `700 30px ${SHARE_FONT}`;
      ctx.textAlign = "right";
      ctx.fillText(`${p.sessions}/${m.sessions} buổi`, W - PAD, y + 30);
      ctx.textAlign = "left";
      y += ROW;
    });
  }

  if (highlights.length) {
    ctx.fillStyle = "#0f172a";
    ctx.font = `800 40px ${SHARE_FONT}`;
    ctx.fillText("Điểm nhấn", PAD, y + 40);
    y += 90;
    highlights.forEach((h, i) => {
      // Two lines: the title small, then the name / score in bold followed by the detail.
      roundRect(ctx, PAD, y, W - PAD * 2, HL - 14, 20);
      ctx.fillStyle = i % 2 ? "#ffffff" : "#ecfdf5";
      ctx.fill();
      ctx.fillStyle = "#0f766e";
      ctx.font = `600 26px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, h.label, W - PAD * 2 - 48), PAD + 24, y + 38);
      ctx.fillStyle = "#0f172a";
      ctx.font = `800 34px ${SHARE_FONT}`;
      const value = fitText(ctx, h.value, (W - PAD * 2 - 48) * 0.6);
      ctx.fillText(value, PAD + 24, y + 82);
      const vw = ctx.measureText(value).width;
      ctx.fillStyle = "#475569";
      ctx.font = `500 28px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, `· ${h.note}`, W - PAD * 2 - 48 - vw - 14), PAD + 24 + vw + 14, y + 82);
      y += HL;
    });
  }

  const footY = H - 150;
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, footY, W, 150);
  ctx.fillStyle = "#ffffff";
  ctx.font = `700 34px ${SHARE_FONT}`;
  ctx.fillText("Chia tiền & tổng kết cầu lông · miễn phí", PAD, footY + 62);
  ctx.fillStyle = "#6ee7b7";
  ctx.font = `600 30px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, refLink.replace(/^https?:\/\//, ""), W - PAD * 2), PAD, footY + 112);
}

async function openRecapImage() {
  const d = recapState.data;
  if (!d) return;
  try {
    const ref = await loadReferral();
    const canvas = document.createElement("canvas");
    drawRecapImage(canvas, d, referralUrl(ref));
    trackMonetizationEvent("recap_share", "image");
    await presentShareImage(canvas, {
      fileName: `smashpay-nhin-lai-${d.period.key}.png`,
      text: `✨ ${d.period.label} của ${d.group_name || "nhóm"}: ${d.money.sessions} buổi, tổng chi ${vnd(d.money.total)}. Tổng kết bằng SmashPay: ${referralUrl(ref)}`,
      title: "Ảnh tổng kết",
      hint: "Gửi ảnh vào nhóm Zalo để cả nhóm cùng nhìn lại. Trên điện thoại có thể nhấn giữ ảnh để lưu hoặc chuyển tiếp.",
      source: "recap",
    });
  } catch (err) {
    showToast(err.message || "Không tạo được ảnh.");
  }
}

function bindRecapEvents() {
  document.addEventListener("click", (e) => {
    const opener = e.target.closest("[data-recap-open]");
    if (opener) {
      openRecap(opener.dataset.recapOpen);
      return;
    }
    if (!e.target.closest("#modal-recap")) return;
    if (e.target.closest("[data-recap-image]")) openRecapImage();
    else if (e.target.closest("[data-recap-copy]")) copyRecapText();
    else if (e.target.closest("[data-recap-story]")) openRecapStory();
    else if (e.target.closest("[data-recap-report]")) downloadMonthReport(recapState.data?.period?.key || "");
  });
  document.addEventListener("change", (e) => {
    if (e.target && e.target.id === "recap-period") loadRecap(e.target.value);
  });
}

// ---------- Thông báo theo dịp (banner đầu tab Buổi chơi) ----------
// The server says which notices apply today by the Vietnam calendar (GET /api/notices).
// This phone decides whether to show one now: at most `max_views` page loads, never
// again after ×, never over the VietQR screen or while scoring a match.

const NOTICE_STORE = "smashpay.notices";
const NOTICE_MODAL_EVERY_MS = 7 * 24 * 3600 * 1000; // "tối đa 1 modal mỗi 7 ngày mỗi máy"
// One proactive notice per app open: the first one shown keeps the slot for this page
// load, even after it is closed (toasts after an action do not count).
const noticeState = { list: [], hints: [], groupId: null, counted: new Set(), enabled: true, quiet: false, greeting: null, shownId: "", shownAt: 0 };

function noticeLog() {
  try {
    const log = JSON.parse(localStorage.getItem(NOTICE_STORE) || "{}");
    return log && typeof log === "object" ? log : {};
  } catch (_) {
    return {};
  }
}

function saveNoticeLog(log) {
  try {
    localStorage.setItem(NOTICE_STORE, JSON.stringify(log));
  } catch (_) {}
}

// Not on the VietQR screens, the public pay / fund pages, while scoring, or off the
// Buổi chơi tab (the banner lives at its top, above the transfer table).
function noticeContextBlocked() {
  const body = document.body.classList;
  if (body.contains("on-scoreboard") || body.contains("in-fullscreen") || body.contains("gate-open")) return true;
  if (currentActiveTab !== "session" || navState.sessionView !== "home") return true;
  return ["modal-qr", "modal-scoreboard-full", "modal-pay-public", "modal-fund-public", "modal-tip-coffee"].some((id) => {
    const el = document.getElementById(id);
    return el && !el.classList.contains("hidden");
  });
}

function noticeAllowed(n, log) {
  const rec = log[n.id] || {};
  if (rec.dismissed) return false;
  if (noticeState.counted.has(n.id)) return true; // already counted on this page load
  if ((rec.views || 0) >= (n.max_views || 1)) return false;
  if (n.place === "modal" && Date.now() - Number(log._modalAt || 0) < NOTICE_MODAL_EVERY_MS) return false;
  return true;
}

function noticeShownThisLoad() {
  return Boolean(noticeState.shownId);
}

// The day (Vietnam time) this device last opened the group, for "Lâu rồi không gặp" (Đợt 4.7).
// Reloads on the same day keep the day before, so the welcome stays until it is shown.
const LAST_OPEN_KEY = "smashpay.lastOpen";

function vnDayIso(ms = Date.now()) {
  return new Date(ms + 7 * 3600 * 1000).toISOString().slice(0, 10);
}

function noticeSince(groupId) {
  if (!groupId) return "";
  let store = {};
  try {
    store = JSON.parse(localStorage.getItem(LAST_OPEN_KEY) || "{}") || {};
  } catch (_) {}
  const today = vnDayIso();
  const rec = store[groupId] || {};
  if (rec.day !== today) {
    store[groupId] = { day: today, prev: rec.day || "" };
    try {
      localStorage.setItem(LAST_OPEN_KEY, JSON.stringify(store));
    } catch (_) {}
    return rec.day || "";
  }
  return rec.prev || "";
}

async function loadNotices() {
  noticeState.list = [];
  noticeState.greeting = null;
  noticeState.streak = null;
  noticeState.groupId = state.group?.id || null;
  renderNoticeBanner();
  renderStreakChips();
  if (!state.group) return;
  try {
    const params = new URLSearchParams();
    const since = noticeSince(state.group.id);
    if (since) params.set("since", since);
    // The members list may not be loaded yet: send the id this device chose, the server
    // checks it belongs to the group.
    let me = 0;
    try {
      me = Number((JSON.parse(localStorage.getItem(ME_KEY) || "{}") || {})[state.group.id] || 0);
    } catch (_) {}
    if (me > 0) params.set("me", String(me));
    const qs = params.toString();
    const data = await api(`/api/notices${qs ? `?${qs}` : ""}`);
    if ((state.group?.id || null) !== noticeState.groupId) return;
    noticeState.list = Array.isArray(data.notices) ? data.notices : [];
    noticeState.enabled = data.enabled !== false;
    noticeState.quiet = Boolean(data.quiet);
    noticeState.greeting = data.greeting || null;
    noticeState.hints = Array.isArray(data.session_hints) ? data.session_hints : [];
    noticeState.streak = data.streak || null;
    noticeState.holdout = Boolean(data.holdout);
  } catch (_) {
    noticeState.list = [];
    noticeState.hints = [];
  }
  renderNoticeBanner();
  renderStreakChips();
  renderNoticeSwitch();
  if (typeof renderZaloShortExtras === "function") renderZaloShortExtras();
}

function pickNotice(log) {
  if (noticeState.quiet || noticeContextBlocked()) return null;
  if (noticeState.shownId) {
    // The slot of this page load is taken: keep that notice, or nothing once it is closed.
    const kept = noticeState.list.find((x) => x.id === noticeState.shownId);
    return kept && !(log[kept.id] || {}).dismissed ? kept : null;
  }
  return noticeState.list.find((x) => noticeAllowed(x, log)) || null;
}

function countNoticeView(n, log) {
  if (noticeState.counted.has(n.id)) return;
  noticeState.counted.add(n.id);
  noticeState.shownId = n.id;
  noticeState.shownAt = Date.now();
  log[n.id] = { ...(log[n.id] || {}), views: ((log[n.id] || {}).views || 0) + 1, last: new Date().toISOString() };
  if (n.place === "modal") log._modalAt = Date.now();
  saveNoticeLog(log);
  trackMonetizationEvent("notice_show", n.id);
}

function noticeInnerHtml(n) {
  return `
    ${n.icon ? `<img class="notice-ico" src="/static/img/icons/${escapeHtml(n.icon)}.svg" alt="" aria-hidden="true" />` : ""}
    <div class="notice-text">
      ${n.badge ? `<em class="notice-badge${n.partner ? " is-partner" : ""}">${escapeHtml(n.badge)}</em>` : ""}
      <strong>${escapeHtml(n.title || "")}</strong>
      ${n.body ? `<span>${escapeHtml(n.body)}</span>` : ""}
    </div>
    ${n.cta ? `<button type="button" class="btn btn-primary btn-sm notice-cta" data-notice-cta>${escapeHtml(n.cta.label)}</button>` : ""}`;
}

function renderNoticeBanner() {
  const el = document.getElementById("notice-banner");
  if (!el) return;
  const log = noticeLog();
  const n = pickNotice(log);
  if (!n || n.place === "modal") {
    el.classList.add("hidden");
    // A modal opens once per page load; closing it must not bring it back.
    if (n && n.place === "modal" && !noticeState.counted.has(n.id)) showNoticeModal(n, log);
    return;
  }
  countNoticeView(n, log);
  el.dataset.noticeId = n.id;
  el.innerHTML = `${noticeInnerHtml(n)}
    <button type="button" class="notice-close" data-notice-close aria-label="Tắt thông báo này">&times;</button>`;
  el.classList.remove("hidden");
}

function showNoticeModal(n, log) {
  const modal = document.getElementById("modal-notice");
  const body = document.getElementById("notice-modal-body");
  if (!modal || !body || !modal.classList.contains("hidden")) return;
  countNoticeView(n, log);
  body.dataset.noticeId = n.id;
  body.innerHTML = `<div class="notice-modal-inner">${noticeInnerHtml(n)}</div>`;
  openModal("modal-notice");
}

function closeNotice(id, how) {
  const log = noticeLog();
  log[id] = { ...(log[id] || {}), dismissed: how };
  saveNoticeLog(log);
  // A × within 2 seconds of showing means the notice got in the way.
  const fast = how === "x" && noticeState.shownId === id && Date.now() - noticeState.shownAt < 2000;
  trackMonetizationEvent("notice_" + (how === "cta" ? "cta" : "close"), fast ? `${id}:fast` : id);
  renderNoticeBanner();
}

function runNoticeCta(n) {
  const action = n.cta?.action;
  if (action === "recap") openRecap(n.cta.arg || "year");
  else if (action === "rules") openAdvisor("notice", "rules");
  else if (action === "signup") document.getElementById("btn-signup-new")?.click();
  else if (action === "history") switchTab("history");
  else if (action === "tab" && n.cta.arg) switchTab(n.cta.arg);
  else if (action === "pro") openProModal("notice");
  else if (action === "link" && /^https?:\/\//.test(n.cta.arg || "")) {
    // Partner offer (Đợt 5.8): the address comes from the site owner's own config.
    trackMonetizationEvent("partner_click", n.partner || "");
    window.open(n.cta.arg, "_blank", "noopener,noreferrer");
  } else if (action === "shuttles") {
    goToGroupCard("shuttle-card", "start", 80);
  }
  else if (action === "signups") {
    switchTab("session");
    setSessionView("home");
    document.getElementById("signups-card")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

// ---------- Sổ khách vãng lai · mời lại (Đợt 5.1, chỉ chủ nhóm) ----------

const guestState = { data: null, filter: "invite", editing: 0, groupId: null };

function renderGuestBookCard() {
  const card = document.getElementById("guest-book-card");
  if (!card) return;
  const owner = state.group?.role === "owner";
  const guests = [...(state.members || []), ...(state.hiddenMembers || [])].filter((m) => !Number(m.is_regular));
  card.classList.toggle("hidden", !owner || !guests.length);
  if (!owner || !guests.length) return;
  card.innerHTML = `
    <img class="guest-book-ico" src="/static/img/icons/ticket.svg" alt="" aria-hidden="true" />
    <div class="guest-book-text"><strong>Sổ khách vãng lai</strong>
      <span class="muted small">${guests.length} khách · Zalo, trình, số lần đến, trả đúng hẹn — chỉ bạn thấy. Thiếu người thì mời lại nhanh.</span></div>
    <button type="button" class="btn btn-secondary btn-sm" data-guest-book="all">Mở sổ</button>`;
}

async function openGuestBook(filter) {
  if (state.group?.role !== "owner") return;
  guestState.filter = filter === "all" ? "all" : "invite";
  guestState.editing = 0;
  openModal("modal-guest-book");
  const body = document.getElementById("guest-book-body");
  if (!guestState.data || guestState.groupId !== state.group.id) body.innerHTML = `<p class="muted small">Đang mở sổ…</p>`;
  try {
    guestState.data = await api("/api/guests");
    guestState.groupId = state.group.id;
  } catch (err) {
    body.innerHTML = `<p class="error-text">${escapeHtml(err.message)}</p>`;
    return;
  }
  renderGuestBook();
}

function guestInviteText(g, sheet) {
  const first = String(g.name || "").trim().split(/\s+/).pop();
  const group = state.group?.name || "nhóm";
  if (!sheet) return `Chào ${first}! Lâu rồi chưa gặp bạn ở sân 🏸 Buổi tới nhóm ${group} rủ bạn đánh cùng nhé!`;
  const parts = [signupWhen(sheet.starts_at), sheet.venue].filter(Boolean).join(" · ");
  const fee = g.gender === "f" && sheet.fee_female ? sheet.fee_female : sheet.guest_fee;
  return [
    `Chào ${first}! Nhóm ${group} có buổi ${sheet.title}${parts ? ` (${parts})` : ""}${sheet.free ? `, còn ${sheet.free} chỗ` : ""}.`,
    fee ? `Giá khách: ${vnd(fee)}.` : "",
    `Bạn đi được thì ghi tên giữ chỗ ở đây nhé: ${signupLink(sheet.token, "moilai")}`,
  ]
    .filter(Boolean)
    .join("\n");
}

function guestFacts(g, days) {
  const out = [];
  out.push(g.visits ? `Đến ${g.visits} buổi${g.last_visit ? ` · gần nhất ${formatDateVi(g.last_visit)}` : ""}` : "Chưa có buổi nào");
  if (g.transfers) {
    out.push(
      g.unpaid
        ? `còn ${g.unpaid} khoản chưa trả`
        : g.on_time === g.transfers
        ? "luôn trả đúng hẹn"
        : `trả đủ · ${g.on_time}/${g.transfers} lần trong ${days} ngày`
    );
  }
  if (g.late_or_absent) out.push(`${g.late_or_absent} lần hủy muộn / vắng (30 ngày)`);
  return out.join(" · ");
}

function renderGuestBook() {
  const body = document.getElementById("guest-book-body");
  const d = guestState.data;
  if (!body || !d) return;
  const all = d.guests || [];
  const list = guestState.filter === "invite" ? all.filter((g) => g.invite) : all;
  const sheet = d.sheet;
  const chips = `
    <div class="pick-row">
      <button type="button" class="pick-chip ${guestState.filter === "invite" ? "active" : ""}" data-guest-filter="invite">Mời lại (${all.filter((g) => g.invite).length})</button>
      <button type="button" class="pick-chip ${guestState.filter === "all" ? "active" : ""}" data-guest-filter="all">Tất cả khách (${all.length})</button>
    </div>`;
  const sheetLine = sheet
    ? `<p class="guest-sheet-line">Lời mời kèm link ghi tên <strong>${escapeHtml(sheet.title)}</strong>${sheet.free ? ` · còn ${sheet.free} chỗ` : ""}.</p>`
    : `<p class="guest-sheet-line muted small">Chưa có lịch đăng ký đang mở: tạo lịch để lời mời có link ghi tên.</p>`;
  const help =
    guestState.filter === "invite"
      ? `<p class="muted small">Khách đã đến trong 6 tháng, không còn khoản chưa trả, không hủy muộn / vắng gần đây. Zalo / SĐT chỉ bạn thấy.</p>`
      : `<p class="muted small">Ghi Zalo / SĐT và trình của khách để lần sau mời nhanh. Chỉ bạn thấy, không hiện cho thành viên khác hay trên trang công khai.</p>`;
  const rows = list
    .map((g) => {
      if (guestState.editing === g.id) {
        return `
        <div class="guest-row is-editing" data-guest-id="${g.id}">
          <strong>${escapeHtml(g.name)}</strong>
          <div class="form-row">
            <label>Zalo / SĐT<input type="text" inputmode="tel" maxlength="60" data-guest-contact value="${escapeHtml(g.contact)}" placeholder="VD 0912 345 678" /></label>
            <label>Trình<select data-guest-level>${levelOptions(g.level_from === "host" ? g.level : "", g.level && g.level_from === "sheet" ? `Theo phiếu: ${g.level}` : "Chưa rõ")}</select></label>
          </div>
          <div class="action-row">
            <button type="button" class="btn btn-primary btn-sm" data-guest-save="${g.id}">Lưu</button>
            <button type="button" class="btn btn-secondary btn-sm" data-guest-cancel>Thôi</button>
          </div>
        </div>`;
      }
      return `
      <div class="guest-row" data-guest-id="${g.id}">
        <div class="guest-row-head">
          <strong>${escapeHtml(g.name)}</strong>
          ${g.level ? `<span class="guest-level" title="${escapeHtml(LEVEL_NAMES[g.level] || "")}">${escapeHtml(g.level)}</span>` : ""}
          ${
            g.level_from === "crowd"
              ? `<small class="muted">số đông · ${g.crowd_votes} lượt${g.own_level && g.own_level !== g.level ? ` (tự khai ${escapeHtml(g.own_level)})` : ""}</small>`
              : ""
          }
          ${g.gender === "f" ? `<span class="guest-tag">nữ</span>` : ""}
          ${g.invite ? `<span class="guest-tag is-good">mời lại được</span>` : ""}
        </div>
        <div class="muted small">${escapeHtml(guestFacts(g, d.on_time_days || 3))}</div>
        <div class="muted small">${g.contact ? `📞 ${escapeHtml(g.contact)}` : "Chưa có Zalo / SĐT"}</div>
        <div class="action-row">
          <button type="button" class="btn btn-primary btn-sm" data-guest-copy="${g.id}">Copy lời mời</button>
          ${g.zalo_url ? `<a class="btn btn-secondary btn-sm" href="${escapeHtml(g.zalo_url)}" target="_blank" rel="noopener" data-guest-zalo="${g.id}">Nhắn Zalo</a>` : ""}
          <button type="button" class="btn btn-secondary btn-sm" data-guest-edit="${g.id}">Sửa</button>
        </div>
      </div>`;
    })
    .join("");
  body.innerHTML = `${chips}${sheetLine}${help}<div class="guest-list">${
    rows ||
    `<p class="muted small">${
      guestState.filter === "invite" ? "Chưa có khách nào hợp để mời lại. Xem “Tất cả khách”." : "Nhóm chưa có khách vãng lai."
    }</p>`
  }</div>`;
}

document.addEventListener("click", async (e) => {
  const t = e.target instanceof Element ? e.target : null;
  if (!t) return;
  const open = t.closest("[data-guest-book]");
  if (open) return openGuestBook(open.dataset.guestBook);
  if (!t.closest("#modal-guest-book")) return;
  const d = guestState.data;
  const find = (id) => (d?.guests || []).find((g) => g.id === Number(id));
  const filter = t.closest("[data-guest-filter]");
  if (filter) {
    guestState.filter = filter.dataset.guestFilter;
    guestState.editing = 0;
    return renderGuestBook();
  }
  const copy = t.closest("[data-guest-copy]");
  if (copy) {
    const g = find(copy.dataset.guestCopy);
    if (!g) return;
    copyPlain(guestInviteText(g, d.sheet), copy, `Đã copy lời mời ${g.name} — dán vào Zalo nhé.`);
    trackMonetizationEvent("guest_book", d.sheet ? "invite_copy" : "invite_copy_nolink");
    return;
  }
  if (t.closest("[data-guest-zalo]")) {
    trackMonetizationEvent("guest_book", "zalo");
    return;
  }
  const edit = t.closest("[data-guest-edit]");
  if (edit) {
    guestState.editing = Number(edit.dataset.guestEdit);
    renderGuestBook();
    document.querySelector("#guest-book-body [data-guest-contact]")?.focus();
    return;
  }
  if (t.closest("[data-guest-cancel]")) {
    guestState.editing = 0;
    return renderGuestBook();
  }
  const save = t.closest("[data-guest-save]");
  if (save) {
    const row = save.closest(".guest-row");
    const contact = row.querySelector("[data-guest-contact]").value;
    const level = row.querySelector("[data-guest-level]").value;
    save.disabled = true;
    try {
      const res = await api(`/api/guests/${save.dataset.guestSave}`, { method: "PUT", body: JSON.stringify({ contact, level }) });
      const g = find(save.dataset.guestSave);
      if (g) {
        g.contact = res.contact;
        g.zalo_url = res.zalo_url;
        if (res.level) {
          g.level = res.level;
          g.level_from = "host";
        } else if (g.level_from === "host") {
          g.level = "";
          g.level_from = "";
        }
      }
      guestState.editing = 0;
      renderGuestBook();
      showToast("Đã lưu vào sổ khách.");
    } catch (err) {
      save.disabled = false;
      showToast(err.message);
    }
  }
});

// ---------- Tìm kèo cho người lạ (Đợt 5.5, công tắc features.open_discovery) ----------
// Strangers see listed sheets (no names, no contacts), ask to join; the group owner approves.

const KEO_NAME_KEY = "smashpay.keoName";
const keoState = { items: null, loading: false, q: "", mine: null, asking: null, reportOpen: "", host: null, hostGroupId: null };
// Đợt 8.9 filters. "Gần tôi" matches an area name the phone remembers (courts have no map pin).
const KEO_AREA_KEY = "smashpay.keoArea";
const keoFilter = { day: "", max_fee: 0, min_seats: 0, near: false, editingArea: false };

function keoArea() {
  return String(localStorage.getItem(KEO_AREA_KEY) || "").trim().slice(0, 40);
}

function keoQuery() {
  const p = new URLSearchParams({ q: keoState.q });
  if (keoFilter.day) p.set("day", keoFilter.day);
  if (keoFilter.max_fee) p.set("max_fee", String(keoFilter.max_fee));
  if (keoFilter.min_seats) p.set("min_seats", String(keoFilter.min_seats));
  if (keoFilter.near && keoArea()) p.set("area", keoArea());
  return p.toString();
}

function keoFiltersHtml() {
  const vn = new Date(Date.now() + 7 * 3600 * 1000);
  const days = [];
  for (let i = 0; i < 8; i++) {
    const d = new Date(vn.getTime() + i * 86400000).toISOString().slice(0, 10);
    const label = i === 0 ? "Hôm nay" : i === 1 ? "Ngày mai" : `${["CN", "T2", "T3", "T4", "T5", "T6", "T7"][new Date(d + "T00:00:00Z").getUTCDay()]} ${d.slice(8, 10)}/${d.slice(5, 7)}`;
    days.push(`<option value="${d}" ${keoFilter.day === d ? "selected" : ""}>${label}</option>`);
  }
  const fees = [50000, 70000, 100000]
    .map((f) => `<option value="${f}" ${keoFilter.max_fee === f ? "selected" : ""}>≤ ${vnd(f)}</option>`)
    .join("");
  const seats = [
    [0, "Còn chỗ"],
    [2, "Còn ≥ 2 chỗ"],
    [4, "Còn ≥ 4 chỗ"],
  ]
    .map(([n, l]) => `<option value="${n}" ${keoFilter.min_seats === n ? "selected" : ""}>${l}</option>`)
    .join("");
  const area = keoArea();
  const near = `<button type="button" class="chip${keoFilter.near && area ? " selected" : ""}" data-keo-near>📍 Gần tôi${area ? ` · ${escapeHtml(area)}` : ""}</button>`;
  const areaForm = keoFilter.editingArea
    ? `<form class="keo-area-form" data-keo-area-form>
        <input type="text" name="area" maxlength="40" value="${escapeHtml(area)}" placeholder="Quận / phường bạn hay đánh (VD: Thủ Đức)" aria-label="Khu vực gần bạn" />
        <button type="submit" class="btn btn-primary btn-sm">Lưu</button>
      </form>
      <p class="muted small">Chỉ lưu trên máy này, dùng để so với tên sân trong tin. App không hỏi vị trí điện thoại.</p>`
    : "";
  return `<div class="keo-filters">
      ${near}
      <select data-keo-filter="day" aria-label="Ngày đánh"><option value="">Mọi ngày</option>${days.join("")}</select>
      <select data-keo-filter="max_fee" aria-label="Giá khách"><option value="0">Mọi giá</option>${fees}</select>
      <select data-keo-filter="min_seats" aria-label="Số chỗ">${seats}</select>
      ${area && !keoFilter.editingArea ? `<button type="button" class="link-btn" data-keo-area-edit>Đổi khu vực</button>` : ""}
    </div>${areaForm}`;
}

function handleKeoFilterChange(e) {
  const sel = e.target instanceof Element ? e.target.closest("[data-keo-filter]") : null;
  if (!sel) return;
  const key = sel.getAttribute("data-keo-filter");
  keoFilter[key] = key === "day" ? sel.value : Number(sel.value) || 0;
  keoState.items = null;
  renderDiscoverKeo();
}

function handleKeoFilterClick(e) {
  const t = e.target instanceof Element ? e.target : null;
  if (!t) return;
  if (t.closest("[data-keo-near]")) {
    if (!keoArea()) {
      keoFilter.editingArea = true;
      renderDiscoverKeo();
      document.querySelector("[data-keo-area-form] input")?.focus();
      return;
    }
    keoFilter.near = !keoFilter.near;
    keoState.items = null;
    renderDiscoverKeo();
  } else if (t.closest("[data-keo-area-edit]")) {
    keoFilter.editingArea = true;
    renderDiscoverKeo();
  }
}

function handleKeoAreaSubmit(e) {
  const form = e.target instanceof Element ? e.target.closest("[data-keo-area-form]") : null;
  if (!form) return;
  e.preventDefault();
  const area = String(new FormData(form).get("area") || "").trim().slice(0, 40);
  if (area) localStorage.setItem(KEO_AREA_KEY, area);
  else localStorage.removeItem(KEO_AREA_KEY);
  keoFilter.editingArea = false;
  keoFilter.near = Boolean(area);
  keoState.items = null;
  renderDiscoverKeo();
}

document.addEventListener("change", handleKeoFilterChange);
document.addEventListener("click", handleKeoFilterClick);
document.addEventListener("submit", handleKeoAreaSubmit);
const KEO_STATUS = {
  pending: "Chờ trưởng nhóm duyệt",
  approved: "Đã được nhận 🎉",
  declined: "Lần này chưa nhận",
  cancelled: "Bạn đã hủy",
};

function keoOn() {
  return Boolean(state.monetization?.features?.open_discovery);
}

async function loadKeo() {
  if (keoState.loading || !keoOn()) return;
  keoState.loading = true;
  try {
    const [list, mine] = await Promise.all([
      api(`/api/keo?${keoQuery()}`),
      api("/api/keo/requests/mine", { method: "POST", body: JSON.stringify({ device_key: signupDeviceKey() }) }),
    ]);
    keoState.items = list.items || [];
    keoState.mine = mine.requests || [];
  } catch (err) {
    keoState.items = keoState.items || [];
    keoState.error = err.message;
  } finally {
    keoState.loading = false;
  }
  if (navState.discoverSub === "keo") renderDiscoverKeo();
}

function keoHostChip(host) {
  if (!host) return "";
  const good = host.total && host.kept / host.total >= 0.8;
  return `<span class="keo-chip ${good ? "is-good" : host.total ? "" : "is-new"}" title="Lịch đăng ký của nhóm trong 6 tháng qua có thành buổi chơi thật không">${
    good ? "✅ " : ""
  }${escapeHtml(host.text)}</span>`;
}

function keoCardHtml(it) {
  const mine = (keoState.mine || []).find((r) => r.keo_token === it.keo_token && ["pending", "approved"].includes(r.status));
  const price = signupPriceText(it);
  const level = recruitLevelText(it);
  const left = it.seats_left === null ? "" : `còn ${it.seats_left} chỗ`;
  const chips = [
    keoHostChip(it.host),
    it.host?.sessions_90d ? `<span class="keo-chip">${it.host.sessions_90d} buổi trong 3 tháng</span>` : "",
    level ? `<span class="keo-chip">Trình ${escapeHtml(level)}</span>` : "",
    ...signupVibeParts(it).map((t) => `<span class="keo-chip is-vibe">${escapeHtml(t)}</span>`),
    it.deposit ? `<span class="keo-chip">Cọc giữ chỗ ${vnd(it.deposit)}</span>` : "",
  ].filter(Boolean);
  const reporting = keoState.reportOpen === it.keo_token;
  return `
    <div class="card keo-card">
      <div class="keo-card-head">
        <strong>${escapeHtml(it.title)}</strong>
        ${left ? `<span class="keo-seats">${left}</span>` : ""}
      </div>
      <p class="keo-when">${escapeHtml(signupWhen(it.starts_at))} · ${escapeHtml(it.venue)}</p>
      <p class="muted small">${escapeHtml(it.group_name)}${price ? ` · ${escapeHtml(price)}` : ""}${it.includes ? ` (gồm ${escapeHtml(it.includes)})` : ""}</p>
      <div class="keo-chips">${chips.join("")}</div>
      <div class="keo-actions">
        ${
          mine
            ? `<span class="keo-mine-pill is-${mine.status}">${escapeHtml(KEO_STATUS[mine.status])}</span>`
            : `<button type="button" class="btn btn-primary btn-sm" data-keo-ask="${escapeHtml(it.keo_token)}">Xin vào</button>`
        }
        <button type="button" class="link-btn keo-report-btn" data-keo-report-open="${escapeHtml(it.keo_token)}">Báo tin này</button>
      </div>
      ${
        reporting
          ? `<div class="keo-report-row"><span class="muted small">Tin này có vấn đề gì?</span>
              <button type="button" class="btn btn-ghost btn-xs" data-keo-report="${escapeHtml(it.keo_token)}" data-reason="fake">Giả / lừa đảo</button>
              <button type="button" class="btn btn-ghost btn-xs" data-keo-report="${escapeHtml(it.keo_token)}" data-reason="spam">Spam</button>
              <button type="button" class="btn btn-ghost btn-xs" data-keo-report="${escapeHtml(it.keo_token)}" data-reason="rude">Khiếm nhã</button></div>`
          : ""
      }
    </div>`;
}

function keoMineHtml() {
  const list = (keoState.mine || []).filter((r) => r.status !== "cancelled");
  if (!list.length) return "";
  return `
    <div class="card keo-mine">
      <strong>Kèo bạn đã xin</strong>
      <ul>
        ${list
          .map(
            (r) => `<li>
              <span><b>${escapeHtml(r.title)}</b> · ${escapeHtml(signupWhen(r.starts_at))}<br /><small class="muted">${escapeHtml(r.group_name)} · ${escapeHtml(
              KEO_STATUS[r.status] || r.status
            )}</small></span>
              ${
                r.status === "approved" && r.token
                  ? `<a class="btn btn-primary btn-xs" href="${escapeHtml(signupLink(r.token, "timkeo"))}">Xem kèo</a>`
                  : r.status === "pending"
                  ? `<button type="button" class="btn btn-ghost btn-xs" data-keo-cancel="${r.id}">Hủy</button>`
                  : ""
              }
            </li>`
          )
          .join("")}
      </ul>
      ${list.some((r) => r.status === "declined") ? `<p class="muted small">Kèo nào chưa nhận thường là đã đủ người quen — thử kèo khác nhé.</p>` : ""}
    </div>`;
}

function renderDiscoverKeo() {
  const pane = document.getElementById("discover-pane-keo");
  if (!pane) return;
  if (keoState.items === null) {
    pane.innerHTML = `<p class="muted small discover-loading">Đang tìm kèo…</p>`;
    loadKeo();
    return;
  }
  pane.innerHTML = `
    <form class="keo-search" data-keo-search>
      <input type="search" id="input-keo-search" placeholder="Khu vực, tên sân… (VD: Tao Đàn, Thủ Đức)" value="${escapeHtml(keoState.q)}" maxlength="60" aria-label="Tìm theo khu vực hoặc sân" />
      <button type="submit" class="btn btn-secondary btn-sm">Tìm</button>
    </form>
    ${keoFiltersHtml()}
    ${keoMineHtml()}
    ${
      keoState.items.length
        ? keoState.items.map(keoCardHtml).join("")
        : `<div class="discover-empty">Chưa có kèo nào còn chỗ trong 2 tuần tới${keoState.q ? ` ở “${escapeHtml(keoState.q)}”` : ""}${
            keoFilter.day || keoFilter.max_fee || keoFilter.min_seats || keoFilter.near ? " với bộ lọc này — thử bỏ bớt lọc nhé" : ""
          }.</div>`
    }
    <p class="discover-note">Tin do trưởng nhóm tự đăng. “Đúng hẹn” = lịch đăng ký của nhóm trong 6 tháng qua có thành buổi chơi thật. Trang này không hiện tên người đi hay số điện thoại.</p>`;
}

function openKeoAsk(token) {
  const it = (keoState.items || []).find((x) => x.keo_token === token);
  if (!it) return;
  keoState.asking = it;
  let profile = {};
  try {
    profile = JSON.parse(localStorage.getItem(SIGNUP_PROFILE_KEY) || "{}") || {};
  } catch (_) {}
  document.getElementById("keo-request-summary").innerHTML = `<strong>${escapeHtml(it.title)}</strong><span>${escapeHtml(signupWhen(it.starts_at))} · ${escapeHtml(
    it.venue
  )}</span><span class="muted small">${escapeHtml(it.group_name)}${signupPriceText(it) ? ` · ${escapeHtml(signupPriceText(it))}` : ""}</span>`;
  document.getElementById("input-keo-name").value = localStorage.getItem(KEO_NAME_KEY) || "";
  document.getElementById("select-keo-gender").value = profile.gender || "";
  fillLevelSelect("select-keo-level", profile.level || "", "Không ghi");
  document.getElementById("input-keo-note").value = "";
  document.getElementById("input-keo-contact").value = "";
  document.getElementById("keo-request-promise").textContent = `Trưởng nhóm duyệt xong bạn mới có chỗ (người quen của nhóm được nhận ngay). Đã nhận là hứa với nhóm — bận thì bấm “Nhường chỗ” trước ${it.notice_hours || 6} tiếng nhé.`;
  document.getElementById("keo-request-error").classList.add("hidden");
  openModal("modal-keo-request");
  trackMonetizationEvent("keo", "ask_open");
}

async function submitKeoAsk(e) {
  e.preventDefault();
  const it = keoState.asking;
  const err = document.getElementById("keo-request-error");
  const name = document.getElementById("input-keo-name").value.trim();
  if (!it) return;
  if (!name) {
    err.textContent = "Ghi tên để trưởng nhóm biết bạn là ai nhé.";
    err.classList.remove("hidden");
    return;
  }
  const body = {
    name,
    device_key: signupDeviceKey(),
    gender: document.getElementById("select-keo-gender").value,
    level: document.getElementById("select-keo-level").value,
    note: document.getElementById("input-keo-note").value.trim(),
    contact: document.getElementById("input-keo-contact").value.trim(),
  };
  const btn = document.getElementById("btn-keo-request");
  btn.disabled = true;
  try {
    const sent = await api(`/api/keo/${encodeURIComponent(it.keo_token)}/requests`, { method: "POST", body: JSON.stringify(body) });
    localStorage.setItem(KEO_NAME_KEY, name);
    try {
      localStorage.setItem(SIGNUP_PROFILE_KEY, JSON.stringify({ gender: body.gender, level: body.level }));
    } catch (_) {}
    closeModal("modal-keo-request");
    showToast(
      sent?.request?.status === "approved"
        ? "🎉 Nhóm biết bạn rồi — đã có chỗ luôn! Xem ở “Kèo bạn đã xin”."
        : "Đã gửi! Trưởng nhóm duyệt xong sẽ hiện ở “Kèo bạn đã xin”."
    );
    keoState.items = null;
    renderDiscoverKeo();
  } catch (ex) {
    err.textContent = ex.message;
    err.classList.remove("hidden");
  } finally {
    btn.disabled = false;
  }
}

// --- Trưởng nhóm: đăng lịch lên Tìm kèo, duyệt người xin vào ---

async function loadKeoHost() {
  if (!keoOn() || state.group?.role !== "owner") {
    keoState.host = null;
    return;
  }
  const groupId = state.group.id;
  try {
    const data = await api("/api/keo/host");
    if (state.group?.id !== groupId) return;
    keoState.host = data.enabled ? data : null;
    keoState.hostGroupId = groupId;
  } catch (_) {
    keoState.host = null;
  }
  renderSignupsCard();
  if (signupState.manageId) renderSignupManage();
}

var keoHostCheckedAt = 0; // var: showSessionHome may run before this line is reached
function refreshKeoHost(force = false) {
  // New join requests: on opening a sheet, coming back to the app, or the sessions home (≤ 1/min).
  if (!keoOn() || state.group?.role !== "owner") return;
  if (!force && Date.now() - keoHostCheckedAt < 60000) return;
  keoHostCheckedAt = Date.now();
  loadKeoHost();
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") refreshKeoHost();
});

function keoSheet(id) {
  return keoState.hostGroupId === state.group?.id ? keoState.host?.sheets?.[String(id)] || null : null;
}

function keoPendingPill(s) {
  const n = keoSheet(s.id)?.pending?.length || 0;
  return n ? ` <span class="signup-promo-pill keo-pending-pill">${n} xin vào</span>` : "";
}

function keoManageHtml(s) {
  if (!keoOn() || !s.is_owner || s.session_id) return "";
  const k = keoSheet(s.id) || { listed: false, pending: [], decided: [] };
  const rec = keoState.host?.record;
  const who = (r) =>
    `<b>${escapeHtml(r.name)}</b>${
      r.gender || r.level ? ` <span class="signup-level-pill">${escapeHtml([r.gender === "f" ? "Nữ" : r.gender === "m" ? "Nam" : "", r.level].filter(Boolean).join(" · "))}</span>` : ""
    }`;
  return `
    <div class="keo-host-box">
      <label class="checkbox-inline">
        <input type="checkbox" data-keo-list ${k.listed ? "checked" : ""} ${s.status !== "open" ? "disabled" : ""} />
        <span>Đăng lên <b>Tìm kèo</b> <small class="muted">— người ngoài nhóm thấy giờ, sân, giá, số chỗ còn${rec ? ` và “${escapeHtml(rec.text)}”` : ""}; họ xin vào, bạn duyệt. Không hiện tên người đi.</small></span>
      </label>
      ${
        k.pending.length
          ? `<ul class="keo-requests">${k.pending
              .map(
                (r) => `<li>
                  <span>${who(r)}${r.note ? `<br /><small>“${escapeHtml(r.note)}”</small>` : ""}${r.contact ? `<br /><small class="muted">${escapeHtml(r.contact)}</small>` : ""}</span>
                  <span class="keo-request-actions">
                    ${r.zalo_url ? `<a class="btn btn-ghost btn-xs" href="${escapeHtml(r.zalo_url)}" target="_blank" rel="noopener">Zalo</a>` : ""}
                    <button type="button" class="btn btn-primary btn-xs" data-keo-approve="${r.id}">Nhận</button>
                    <button type="button" class="btn btn-ghost btn-xs" data-keo-decline="${r.id}">Không nhận</button>
                    <button type="button" class="btn btn-ghost btn-xs" data-keo-decline="${r.id}" data-block="1" title="Không nhận và chặn máy này xin vào nhóm">Chặn</button>
                  </span>
                </li>`
              )
              .join("")}</ul>`
          : k.listed
          ? `<p class="muted small">Chưa có ai xin vào. Người được nhận sẽ vào danh sách như người ghi tên qua link.</p>`
          : ""
      }
      ${
        k.decided.length
          ? `<details class="keo-decided"><summary>Đã trả lời (${k.decided.length})</summary><ul>${k.decided
              .map(
                (r) =>
                  `<li>${escapeHtml(r.name)} · ${
                    r.status === "approved" ? (r.auto ? "tự nhận (người quen, không lỗi hẹn)" : "đã nhận") : r.status === "cancelled" ? "tự hủy" : "không nhận"
                  }</li>`
              )
              .join("")}</ul></details>`
          : ""
      }
    </div>`;
}

document.addEventListener("click", async (e) => {
  const t = e.target instanceof Element ? e.target : null;
  if (!t) return;
  const ask = t.closest("[data-keo-ask]");
  if (ask) return openKeoAsk(ask.dataset.keoAsk);
  const repOpen = t.closest("[data-keo-report-open]");
  if (repOpen) {
    keoState.reportOpen = keoState.reportOpen === repOpen.dataset.keoReportOpen ? "" : repOpen.dataset.keoReportOpen;
    return renderDiscoverKeo();
  }
  const rep = t.closest("[data-keo-report]");
  if (rep) {
    try {
      await api(`/api/keo/${encodeURIComponent(rep.dataset.keoReport)}/report`, { method: "POST", body: JSON.stringify({ reason: rep.dataset.reason }) });
      showToast("Cảm ơn bạn đã báo. Tin bị nhiều người báo sẽ tự ẩn.");
    } catch (err) {
      showToast(err.message);
    }
    keoState.reportOpen = "";
    return renderDiscoverKeo();
  }
  const cancel = t.closest("[data-keo-cancel]");
  if (cancel) {
    try {
      const data = await api(`/api/keo/requests/${cancel.dataset.keoCancel}/cancel`, {
        method: "POST",
        body: JSON.stringify({ device_key: signupDeviceKey() }),
      });
      keoState.mine = data.requests || [];
      renderDiscoverKeo();
    } catch (err) {
      showToast(err.message);
    }
    return;
  }
  const approve = t.closest("[data-keo-approve]");
  const decline = t.closest("[data-keo-decline]");
  if (approve || decline) {
    const block = decline?.dataset.block === "1";
    if (block && !confirm("Không nhận và chặn máy này xin vào nhóm bạn nữa?")) return;
    try {
      keoState.host = approve
        ? await api(`/api/keo/host/requests/${approve.dataset.keoApprove}/approve`, { method: "POST" })
        : await api(`/api/keo/host/requests/${decline.dataset.keoDecline}/decline`, { method: "POST", body: JSON.stringify({ block }) });
      keoState.hostGroupId = state.group?.id;
      if (approve) {
        await loadSignups();
        showToast("Đã nhận — tên đã vào danh sách. Họ sẽ thấy “Đã được nhận” ở Tìm kèo.");
      } else {
        renderSignupManage();
        renderSignupsCard();
      }
    } catch (err) {
      showToast(err.message);
    }
  }
});

document.addEventListener("change", async (e) => {
  const box = e.target instanceof Element ? e.target.closest("[data-keo-list]") : null;
  if (!box) return;
  const s = currentSignup();
  if (!s) return;
  try {
    keoState.host = await api(`/api/signups/${s.id}/keo`, { method: "PUT", body: JSON.stringify({ listed: box.checked }) });
    keoState.hostGroupId = state.group?.id;
    showToast(box.checked ? "Đã đăng lên Tìm kèo. Có người xin vào sẽ hiện ở đây." : "Đã gỡ khỏi Tìm kèo.");
  } catch (err) {
    box.checked = !box.checked;
    showToast(err.message);
  }
  renderSignupManage();
  renderSignupsCard();
});

document.addEventListener("submit", (e) => {
  const form = e.target instanceof Element ? e.target.closest("[data-keo-search]") : null;
  if (!form) return;
  e.preventDefault();
  keoState.q = document.getElementById("input-keo-search").value.trim();
  keoState.items = null;
  renderDiscoverKeo();
});
document.getElementById("form-keo-request")?.addEventListener("submit", submitKeoAsk);

// ---------- Thẻ 10 buổi / gói tháng cho khách quen (Đợt 5.4, chủ nhóm) ----------

const passState = { list: null, groupId: null, kind: "count", uses: 10, presetMember: 0 };

async function loadPasses(force = false) {
  if (state.group?.role !== "owner") return null;
  if (!force && passState.list && passState.groupId === state.group.id) return passState.list;
  try {
    const data = await api("/api/passes");
    passState.list = data.passes || [];
    passState.groupId = state.group.id;
  } catch (_) {
    passState.list = passState.list || [];
  }
  renderPassesCard();
  return passState.list;
}

function passLabel(p) {
  if (p.kind === "month") return `Gói tháng ${formatDateVi(p.starts_on).slice(0, 5)} – ${formatDateVi(p.ends_on).slice(0, 5)}`;
  return `Thẻ ${p.total} buổi`;
}

function passLeftText(p) {
  if (p.closed_on) return `đã đóng · dùng ${p.used} buổi`;
  if (p.kind === "month") return p.active ? `còn ${p.left} ngày · đã đi ${p.used} buổi` : `hết hạn · đã đi ${p.used} buổi`;
  return p.left ? `còn ${p.left}/${p.total} lượt` : `đã dùng hết ${p.total} lượt`;
}

function activePassFor(memberId) {
  return (passState.list || []).find((p) => p.member_id === Number(memberId) && p.active) || null;
}

function passRenewText(p) {
  const first = String(p.member_name || "").trim().split(/\s+/).pop();
  const what = p.kind === "month" ? `gói tháng còn ${p.left} ngày` : `thẻ còn ${p.left} buổi`;
  return `Chào ${first}! ${what.charAt(0).toUpperCase() + what.slice(1)} rồi nhé 🏸 Bạn muốn gia hạn thêm thì báo mình, mình giữ giá cũ ${vnd(p.price)}.`;
}

function passPayText(p) {
  const receiver = (state.members || []).find((m) => Number(m.id) === p.to_member_id);
  const qr = receiver?.account_no
    ? buildVietQrUrl({
        bankId: receiver.bank_id,
        accountNo: receiver.account_no,
        accountName: receiver.account_name || removeVietnameseTones(receiver.name).toUpperCase(),
        amount: p.price,
        addInfo: removeVietnameseTones(`THE ${p.member_name}`).toUpperCase().slice(0, 25),
      }).replace("-compact2.svg?", "-compact2.png?")
    : "";
  return [
    `🎫 ${passLabel(p)} của ${p.member_name} ở nhóm ${state.group?.name || ""}: ${vnd(p.price)}.`,
    "Mỗi buổi bạn đi, app tự trừ 1 lượt — không phải chuyển tiền sân, cầu từng buổi nữa.",
    qr ? `📲 Mã QR chuyển ${vnd(p.price)} cho ${receiver.name}: ${qr}` : `Chuyển cho ${p.to_name} nhé.`,
  ].join("\n");
}

function renderPassesCard() {
  const card = document.getElementById("passes-card");
  if (!card) return;
  const owner = state.group?.role === "owner";
  const list = passState.groupId === state.group?.id ? passState.list || [] : [];
  const guests = (state.members || []).filter((m) => !Number(m.is_regular)).length;
  card.classList.toggle("hidden", !owner || (!list.length && !guests));
  if (!owner || (!list.length && !guests)) return;
  const active = list.filter((p) => p.active);
  const done = list.filter((p) => !p.active).slice(0, 4);
  const row = (p) => {
    const pct = p.kind === "count" && p.total ? Math.round((p.used / p.total) * 100) : 0;
    return `
      <div class="pass-row ${p.active ? "" : "is-done"}">
        <div class="pass-row-main">
          <strong>${escapeHtml(p.member_name)}</strong>
          <span class="muted small">${escapeHtml(passLabel(p))} · ${escapeHtml(passLeftText(p))}${p.paid ? "" : ` · <b class="pass-unpaid">chưa nhận ${vnd(p.price)}</b>`}</span>
          ${p.kind === "count" ? `<span class="pass-bar" aria-hidden="true"><span style="width:${pct}%"></span></span>` : ""}
        </div>
        <div class="action-row">
          ${p.renew ? `<button type="button" class="btn btn-primary btn-xs" data-pass-renew="${p.id}">Nhắc gia hạn</button>` : ""}
          ${!p.paid && p.price ? `<button type="button" class="btn btn-secondary btn-xs" data-pass-send="${p.id}">Gửi QR</button>` : ""}
          ${!p.paid ? `<button type="button" class="btn btn-secondary btn-xs" data-pass-paid="${p.id}">Đã nhận tiền</button>` : ""}
          ${
            p.active
              ? `<button type="button" class="btn btn-ghost btn-xs" data-pass-close="${p.id}">Đóng thẻ</button>`
              : p.closed_on
              ? `<button type="button" class="btn btn-ghost btn-xs" data-pass-reopen="${p.id}">Mở lại</button>`
              : ""
          }
          ${!p.used ? `<button type="button" class="btn btn-ghost btn-xs" data-pass-delete="${p.id}">Xóa</button>` : ""}
        </div>
      </div>`;
  };
  card.innerHTML = `
    <div class="passes-head">
      <img class="guest-book-ico" src="/static/img/icons/ticket.svg" alt="" aria-hidden="true" />
      <div class="guest-book-text"><strong>Thẻ buổi · gói tháng</strong>
        <span class="muted small">Khách quen trả trước, mỗi buổi có mặt app tự trừ 1 lượt. Chỉ bạn thấy số lượt còn lại.</span></div>
      <button type="button" class="btn btn-secondary btn-sm" data-pass-new>+ Bán thẻ</button>
    </div>
    ${active.length ? `<div class="pass-list">${active.map(row).join("")}</div>` : `<p class="muted small">Chưa có thẻ nào đang chạy.</p>`}
    ${done.length ? `<details class="pass-done"><summary>Thẻ đã xong (${list.length - active.length})</summary>${done.map(row).join("")}</details>` : ""}`;
}

function fillPassSelects(memberId) {
  const members = state.members || [];
  const me = getMe();
  const opts = (list, selected) =>
    list.map((m) => `<option value="${m.id}" ${Number(m.id) === Number(selected) ? "selected" : ""}>${escapeHtml(m.name)}${m.is_regular ? "" : " (vãng lai)"}</option>`).join("");
  const guests = [...members].sort((a, b) => Number(a.is_regular) - Number(b.is_regular) || a.name.localeCompare(b.name, "vi"));
  document.getElementById("select-pass-member").innerHTML = opts(guests, memberId || guests[0]?.id);
  const receivers = [...members].sort((a, b) => Boolean(b.account_no) - Boolean(a.account_no));
  const receiver = me || receivers.find((m) => m.account_no)?.id || receivers[0]?.id;
  document.getElementById("select-pass-receiver").innerHTML = opts(receivers, receiver);
}

function passPrice() {
  // "900.000", "900k", "900000" → 900000
  const raw = String(document.getElementById("input-pass-price").value || "").trim().toLowerCase();
  const k = /k$/.test(raw);
  const num = Number(raw.replace(/[^0-9]/g, "")) || 0;
  return k ? num * 1000 : num;
}

function renderPassForm() {
  document.querySelectorAll("#pass-kind-chips [data-pass-kind]").forEach((b) => {
    const on = b.dataset.passKind === passState.kind && (passState.kind === "month" || String(b.dataset.passUses) === String(passState.usesChip));
    b.classList.toggle("active", on);
  });
  document.getElementById("pass-uses-field").classList.toggle("hidden", !(passState.kind === "count" && passState.usesChip === ""));
  const price = passPrice();
  const uses = passState.kind === "count" ? Number(document.getElementById("input-pass-uses").value) || 0 : 0;
  document.getElementById("pass-price-hint").textContent =
    price && uses ? `≈ ${vnd(Math.round(price / uses))} mỗi buổi.` : passState.kind === "month" ? "Gói tháng: mọi buổi trong 1 tháng kể từ ngày bắt đầu." : "";
}

function openPassNew(memberId = 0) {
  if (state.group?.role !== "owner") return;
  passState.kind = "count";
  passState.usesChip = "10";
  document.getElementById("input-pass-uses").value = "10";
  document.getElementById("input-pass-price").value = "";
  document.getElementById("input-pass-paid").checked = false;
  document.getElementById("input-pass-start").value = vnDayIso();
  document.getElementById("pass-new-error").classList.add("hidden");
  fillPassSelects(memberId);
  renderPassForm();
  openModal("modal-pass-new");
}

async function submitPassNew(e) {
  e.preventDefault();
  const err = document.getElementById("pass-new-error");
  const btn = document.getElementById("btn-pass-create");
  const body = {
    member_id: Number(document.getElementById("select-pass-member").value),
    to_member_id: Number(document.getElementById("select-pass-receiver").value),
    kind: passState.kind,
    uses: Number(document.getElementById("input-pass-uses").value) || 10,
    price: passPrice() || 0,
    starts_on: document.getElementById("input-pass-start").value || null,
    paid: document.getElementById("input-pass-paid").checked,
  };
  btn.disabled = true;
  try {
    const data = await api("/api/passes", { method: "POST", body: JSON.stringify(body) });
    passState.list = data.passes || [];
    passState.groupId = state.group.id;
    renderPassesCard();
    closeModal("modal-pass-new");
    const p = passState.list.find((x) => x.id === data.created_id);
    showToast(p && !p.paid && p.price ? `Đã bán thẻ. Bấm “Gửi QR” để nhắn ${p.member_name} chuyển ${vnd(p.price)}.` : "Đã bán thẻ. Buổi tới app tự trừ lượt.");
  } catch (ex) {
    err.textContent = ex.message;
    err.classList.remove("hidden");
  } finally {
    btn.disabled = false;
  }
}

async function passAction(id, body, method = "PATCH") {
  try {
    const data = await api(`/api/passes/${id}`, { method, body: body ? JSON.stringify(body) : undefined });
    passState.list = data.passes || [];
    renderPassesCard();
    if (state.current?.session) await reloadCurrentSessionQuietly();
  } catch (err) {
    showToast(err.message);
  }
}

async function reloadCurrentSessionQuietly() {
  try {
    state.current = await api(`/api/sessions/${state.current.session.id}`);
    renderCurrentSession();
  } catch (_) {}
}

function sessionPassesHtml() {
  const uses = state.current?.pass_uses || [];
  const skips = state.current?.pass_skips || [];
  if (!uses.length && !skips.length) return "";
  const owner = state.group?.role === "owner";
  return `
    <div class="session-pass-list">
      <strong>Thẻ buổi</strong>
      <ul>
        ${uses
          .map(
            (u) => `<li><span>${escapeHtml(u.from_name)} dùng ${
              !owner ? "thẻ buổi" : u.total ? `lượt ${u.turn}/${u.total}` : "gói tháng"
            }: sân + cầu <b>${vnd(u.amount)}</b> do ${escapeHtml(u.to_name)} đã nhận trước</span>
            ${owner ? `<button type="button" class="btn btn-ghost btn-xs" data-pass-skip="${u.pass_id}">Không trừ thẻ buổi này</button>` : ""}</li>`
          )
          .join("")}
        ${skips
          .map(
            (k) => `<li><span>${escapeHtml(k.from_name)}: buổi này không trừ thẻ</span>
            ${owner ? `<button type="button" class="btn btn-ghost btn-xs" data-pass-unskip="${k.pass_id}">Trừ lại</button>` : ""}</li>`
          )
          .join("")}
      </ul>
    </div>`;
}

document.addEventListener("click", async (e) => {
  const t = e.target instanceof Element ? e.target : null;
  if (!t) return;
  const newBtn = t.closest("[data-pass-new]");
  if (newBtn) return openPassNew(Number(newBtn.dataset.passNew) || 0);
  const kind = t.closest("#pass-kind-chips [data-pass-kind]");
  if (kind) {
    passState.kind = kind.dataset.passKind;
    passState.usesChip = kind.dataset.passUses ?? "";
    if (passState.kind === "count" && passState.usesChip) document.getElementById("input-pass-uses").value = passState.usesChip;
    renderPassForm();
    if (passState.kind === "count" && passState.usesChip === "") document.getElementById("input-pass-uses").focus();
    return;
  }
  const paid = t.closest("[data-pass-paid]");
  if (paid) return passAction(paid.dataset.passPaid, { paid: true });
  const close = t.closest("[data-pass-close]");
  if (close) {
    if (!confirm("Đóng thẻ? Từ hôm sau app không trừ thẻ này nữa; các buổi đã trừ giữ nguyên.")) return;
    return passAction(close.dataset.passClose, { closed: true });
  }
  const reopen = t.closest("[data-pass-reopen]");
  if (reopen) return passAction(reopen.dataset.passReopen, { closed: false });
  const del = t.closest("[data-pass-delete]");
  if (del) {
    if (!confirm("Xóa thẻ này? (Thẻ chưa dùng buổi nào.)")) return;
    return passAction(del.dataset.passDelete, null, "DELETE");
  }
  const send = t.closest("[data-pass-send]");
  if (send) {
    const p = (passState.list || []).find((x) => x.id === Number(send.dataset.passSend));
    if (p) copyPlain(passPayText(p), send, `Đã copy tin kèm mã QR — dán vào Zalo gửi ${p.member_name}.`);
    return;
  }
  const renew = t.closest("[data-pass-renew]");
  if (renew) {
    const p = (passState.list || []).find((x) => x.id === Number(renew.dataset.passRenew));
    if (p) copyPlain(passRenewText(p), renew, `Đã copy lời nhắc gia hạn cho ${p.member_name}.`);
    trackMonetizationEvent("session_pass", "renew_copy");
    return;
  }
  const skip = t.closest("[data-pass-skip], [data-pass-unskip]");
  if (skip && state.current?.session) {
    const id = skip.dataset.passSkip || skip.dataset.passUnskip;
    try {
      state.current = await api(`/api/sessions/${state.current.session.id}/passes/${id}/skip`, {
        method: skip.dataset.passSkip ? "POST" : "DELETE",
      });
      renderCurrentSession();
      loadPasses(true);
      showToast(skip.dataset.passSkip ? "Buổi này không trừ thẻ: khách chuyển tiền như mọi người." : "Đã trừ thẻ lại cho buổi này.");
    } catch (err) {
      showToast(err.message);
    }
  }
});

document.addEventListener("input", (e) => {
  if (e.target instanceof Element && e.target.closest("#form-pass-new")) renderPassForm();
});
document.getElementById("form-pass-new")?.addEventListener("submit", submitPassNew);

// ---------- Cài lên màn hình điện thoại (PWA, Đợt 4.8) ----------
// The worker (/sw.js) only adds an offline page: nothing about money is stored. Never ask
// for notification permission here (Web Push waits for the owner's approval of a library).

const installState = { prompt: null, badge: -1 };
const INSTALL_KEY = "smashpay.installOffer";
const INSTALL_OFFER_EVERY_MS = 14 * 24 * 3600 * 1000;
const INSTALL_OFFER_MAX = 2;

window.addEventListener("beforeinstallprompt", (e) => {
  // Keep Chrome's prompt for our own button instead of its mini bar at a random moment.
  e.preventDefault();
  installState.prompt = e;
  renderInstallCard();
});

window.addEventListener("appinstalled", () => {
  installState.prompt = null;
  trackMonetizationEvent("pwa", "installed");
  renderInstallCard();
  hideMomentNudge();
});

function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  if (location.protocol !== "https:" && !local) return;
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

function isStandalone() {
  return Boolean(window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true);
}

// installed · inapp (Zalo, Facebook… open in Safari / Chrome first) · prompt (Chrome's
// own install) · ios-safari (Share → Thêm vào MH chính) · none (nothing to offer).
function installPlatform() {
  if (isStandalone()) return "installed";
  const ua = navigator.userAgent || "";
  if (/Zalo|FBAN|FBAV|FB_IAB|Messenger|Instagram|Line\//i.test(ua)) return "inapp";
  if (installState.prompt) return "prompt";
  const ios = /iPhone|iPad|iPod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  if (ios && !/CriOS|FxiOS|EdgiOS|OPiOS|GSA\//i.test(ua)) return "ios-safari";
  return "none";
}

const IOS_INSTALL_STEPS = "Bấm nút Chia sẻ (ô vuông có mũi tên ↑) ở thanh dưới của Safari → chọn “Thêm vào MH chính”.";
const INAPP_INSTALL_STEPS = "Bạn đang mở trong Zalo / Facebook: bấm ••• ở góc trên → “Mở bằng trình duyệt” (Safari hoặc Chrome), rồi cài từ đó.";

async function runInstallPrompt(source) {
  const ev = installState.prompt;
  if (!ev) return;
  installState.prompt = null;
  try {
    ev.prompt();
    const choice = await ev.userChoice;
    trackMonetizationEvent("pwa", `${choice?.outcome === "accepted" ? "accepted" : "dismissed"}_${source}`);
  } catch (_) {}
  renderInstallCard();
}

function renderInstallCard() {
  const box = document.getElementById("install-card");
  if (!box) return;
  const platform = installPlatform();
  const show = ["prompt", "ios-safari", "inapp"].includes(platform);
  box.classList.toggle("hidden", !show);
  if (!show) {
    box.innerHTML = "";
    return;
  }
  const action =
    platform === "prompt"
      ? `<button type="button" class="btn btn-primary btn-sm" data-install="prompt">Cài lên màn hình</button>`
      : platform === "inapp"
      ? `<button type="button" class="btn btn-secondary btn-sm" data-install="copy">Copy link mở bằng trình duyệt</button>`
      : "";
  const text =
    platform === "prompt"
      ? "Mở SmashPay bằng 1 chạm như app, toàn màn hình, không cần tải từ cửa hàng."
      : platform === "inapp"
      ? INAPP_INSTALL_STEPS
      : IOS_INSTALL_STEPS;
  box.innerHTML = `
    <img class="install-ico" src="/static/img/icons/phone.svg" alt="" aria-hidden="true" />
    <div class="install-text"><strong>Cài SmashPay lên điện thoại</strong><span class="muted small">${escapeHtml(text)}</span></div>
    ${action}`;
}

document.addEventListener("click", (e) => {
  const btn = e.target instanceof Element ? e.target.closest("[data-install]") : null;
  if (!btn) return;
  if (btn.dataset.install === "prompt") runInstallPrompt("card");
  else if (btn.dataset.install === "copy") {
    copyPlain(location.origin + "/", btn, "Đã copy link — dán vào Safari / Chrome nhé.");
    trackMonetizationEvent("pwa", "copy_link");
  }
});

// The right moment: a session was just fully paid and the group already has two such
// evenings (they will be back). At most twice per device, 14 days apart.
function maybeOfferInstall() {
  try {
    const platform = installPlatform();
    if (!["prompt", "ios-safari", "inapp"].includes(platform)) return false;
    const settled = (state.sessions || []).filter((s) => s.status === "settled").length;
    if (settled < 2) return false;
    const rec = JSON.parse(localStorage.getItem(INSTALL_KEY) || "{}") || {};
    if ((rec.shown || 0) >= INSTALL_OFFER_MAX || Date.now() - Number(rec.at || 0) < INSTALL_OFFER_EVERY_MS) return false;
    localStorage.setItem(INSTALL_KEY, JSON.stringify({ shown: (rec.shown || 0) + 1, at: Date.now() }));
    const lead = "Buổi này đã trả đủ 🎉 Cài SmashPay lên màn hình để lần sau mở 1 chạm.";
    if (platform === "prompt") showMomentNudge(lead, { label: "Cài lên màn hình", run: () => runInstallPrompt("settled") });
    else if (platform === "inapp") {
      showMomentNudge(`${lead} ${INAPP_INSTALL_STEPS}`, {
        label: "Copy link",
        run: () => copyPlain(location.origin + "/", null, "Đã copy link — dán vào Safari / Chrome nhé."),
      });
    } else showMomentNudge(`${lead} ${IOS_INSTALL_STEPS}`, null);
    const ico = document.querySelector("#moment-nudge .moment-nudge-ico");
    if (ico) ico.src = "/static/img/icons/phone.svg";
    trackMonetizationEvent("pwa", `offer_${platform}`);
    return true;
  } catch (_) {
    return false;
  }
}

// The number of transfers this device's member still has to make, on the app icon
// (installed app only, where the browser supports it).
function setAppBadgeCount(n) {
  if (n === installState.badge || !isStandalone() || !("setAppBadge" in navigator)) return;
  installState.badge = n;
  try {
    (n > 0 ? navigator.setAppBadge(n) : navigator.clearAppBadge()).catch(() => {});
  } catch (_) {}
}

// ---------- Chuỗi tuần, mốc khi trả đủ (Đợt 4.7) ----------

function renderStreakChips() {
  const s = noticeState.streak;
  for (const id of ["streak-home", "streak-stats"]) {
    const el = document.getElementById(id);
    if (!el) continue;
    el.classList.toggle("hidden", !s);
    if (!s) {
      el.innerHTML = "";
      continue;
    }
    const off = [];
    if (s.tet_weeks) off.push(`nghỉ Tết ${s.tet_weeks} tuần`);
    if (s.leave_used) off.push(`nghỉ phép ${s.leave_used} tuần`);
    const note = s.this_week
      ? "Tuần này đã có buổi ✓"
      : `Tuần này chưa có buổi${s.leave_left ? ` · năm nay còn ${s.leave_left} tuần nghỉ phép, chuỗi vẫn giữ` : ""}`;
    el.innerHTML = `
      <img class="streak-flame" src="/static/img/icons/flame.svg" alt="" aria-hidden="true" />
      <span class="streak-text"><strong>Nhóm đã chơi ${s.weeks} tuần liền</strong>
      <span class="muted small">${escapeHtml(note)}${off.length ? ` · ${escapeHtml(off.join(", "))}` : ""}</span></span>`;
  }
}

function hideMomentNudge() {
  clearTimeout(hideMomentNudge._t);
  document.getElementById("moment-nudge")?.classList.add("hidden");
}

function showMomentNudge(text, action) {
  const box = document.getElementById("moment-nudge");
  if (!box) return;
  const ico = box.querySelector(".moment-nudge-ico");
  if (ico) ico.src = "/static/img/icons/cup.svg";
  document.getElementById("moment-nudge-text").textContent = text;
  const btn = document.getElementById("btn-moment-nudge-action");
  btn.classList.toggle("hidden", !action);
  btn.textContent = action?.label || "";
  btn.onclick = action
    ? () => {
        hideMomentNudge();
        action.run();
      }
    : null;
  box.classList.remove("hidden");
  clearTimeout(hideMomentNudge._t);
  hideMomentNudge._t = setTimeout(hideMomentNudge, 15000);
}

// Right after the last transfer of a session is marked paid: the group's first fully paid
// session (owner: "Đặt làm mẫu") or a group that paid within 2 hours. Each once per device;
// it takes the place of the coffee nudge that time. Returns true when something was shown.
function maybeShowSettleMoment() {
  try {
    if (!state.group || !state.current || noticeState.enabled === false || noticeState.holdout) return false;
    const session = state.current.session;
    const log = noticeLog();
    const settled = (state.sessions || []).filter((s) => s.status === "settled");
    if (state.group.role === "owner" && settled.length === 1 && settled[0].id === session.id && !log["moc-tra-du-dau"]) {
      log["moc-tra-du-dau"] = { views: 1, last: new Date().toISOString() };
      saveNoticeLog(log);
      const name = state.group.name || "nhóm";
      const template = Number(session.is_template) === 1;
      showMomentNudge(
        template
          ? `🎉 Buổi đầu tiên của ${name} đã trả đủ! Quá gọn.`
          : `🎉 Buổi đầu tiên của ${name} đã trả đủ! Bấm "Đặt làm mẫu" để buổi sau khỏi nhập lại tiền sân.`,
        template ? null : { label: "Đặt làm mẫu", run: () => window.toggleSessionTemplate(session.id, true) }
      );
      trackMonetizationEvent("notice_show", "moc-tra-du-dau");
      return true;
    }
    const age = Number(session.age_minutes);
    const key = `nhanh-${session.id}`;
    if (Number.isFinite(age) && age >= 0 && age < 120 && !log[key]) {
      log[key] = { views: 1, last: new Date().toISOString() };
      saveNoticeLog(log);
      showToast("⚡ Cả nhóm trả đủ trong chưa tới 2 giờ. Quá gọn!");
      trackMonetizationEvent("notice_show", "nhanh-2-gio");
      return true;
    }
  } catch (_) {}
  return false;
}

// ---------- Gợi ý theo dịp trong form "Tạo buổi" (Đợt 4.6) ----------
// Tất niên, Trung thu (holidays.json, place "session_create") and the Khai xuân session: a
// card inside the form, never a banner, only for whoever is creating a session.

function sessionOccasionHint() {
  const kx = khaiXuanTitleSuggestion();
  if (kx) {
    const d = khaiXuanState.data;
    return {
      id: `khai-xuan-${d.season.year}`,
      icon: "mai",
      title: `${d.season.name} của ${state.group?.name || "nhóm"}! 🌸`,
      body: "Chúc cả nhóm một năm đánh cầu thật vui. Ai có mặt cũng được một bao lì xì lời chúc.",
      suggest_title: kx,
    };
  }
  return (noticeState.hints || [])[0] || null;
}

function renderSessionOccasionHint() {
  const box = document.getElementById("session-occasion-hint");
  if (!box) return;
  const editing = Boolean(document.getElementById("session-edit-id")?.value);
  const h = editing ? null : sessionOccasionHint();
  box.classList.toggle("hidden", !h);
  if (!h) {
    box.innerHTML = "";
    return;
  }
  const using = h.suggest_title && document.getElementById("input-session-title").value.trim() === h.suggest_title;
  box.dataset.hintId = h.id;
  box.innerHTML = `
    ${h.icon ? `<img class="notice-ico" src="/static/img/icons/${escapeHtml(h.icon)}.svg" alt="" aria-hidden="true" />` : ""}
    <div class="notice-text"><strong>${escapeHtml(h.title || "")}</strong>${h.body ? `<span>${escapeHtml(h.body)}</span>` : ""}</div>
    ${
      h.suggest_title && !using
        ? `<button type="button" class="btn btn-secondary btn-sm" data-occasion-title="${escapeHtml(h.suggest_title)}">Đặt tên “${escapeHtml(h.suggest_title)}”</button>`
        : ""
    }`;
  if (!noticeState.counted.has(`hint:${h.id}`)) {
    noticeState.counted.add(`hint:${h.id}`);
    trackMonetizationEvent("notice_show", `hint:${h.id}`);
  }
}

document.addEventListener("click", (e) => {
  const btn = e.target instanceof Element ? e.target.closest("[data-occasion-title]") : null;
  if (!btn) return;
  document.getElementById("input-session-title").value = btn.dataset.occasionTitle;
  trackMonetizationEvent("notice_cta", `hint:${document.getElementById("session-occasion-hint")?.dataset.hintId || ""}`);
  renderSessionOccasionHint();
});

function renderNoticeSwitch() {
  const box = document.getElementById("notice-switch");
  if (!box) return;
  const owner = state.group?.role === "owner";
  box.classList.toggle("hidden", !owner);
  const input = document.getElementById("notice-switch-input");
  if (input) input.checked = noticeState.enabled;
}

async function setNoticesEnabled(enabled) {
  try {
    await api("/api/group/notices", { method: "PUT", body: JSON.stringify({ enabled }) });
    showToast(enabled ? "Đã bật lời chúc & kỷ niệm cho cả nhóm 🎉" : "Đã tắt lời chúc & kỷ niệm cho cả nhóm.");
    await loadNotices();
  } catch (err) {
    showToast(err.message);
    renderNoticeSwitch();
  }
}

function bindNoticeEvents() {
  const onClick = (e) => {
    const holder = e.currentTarget;
    const n = noticeState.list.find((x) => x.id === holder.dataset.noticeId);
    if (!n) return;
    if (e.target.closest("[data-notice-close]")) {
      closeNotice(n.id, "x");
    } else if (e.target.closest("[data-notice-cta]")) {
      closeNotice(n.id, "cta");
      if (holder.id === "notice-modal-body") closeModal("modal-notice");
      runNoticeCta(n);
    }
  };
  document.getElementById("notice-banner")?.addEventListener("click", onClick);
  document.getElementById("notice-modal-body")?.addEventListener("click", onClick);
  document.getElementById("notice-switch-input")?.addEventListener("change", (e) => setNoticesEnabled(e.target.checked));
}

// ---------- Bộ thẻ "Nhìn lại" (thẻ dọc khổ điện thoại, lưu ảnh gửi Zalo) ----------
// Praise only: there is no "slowest payer" card. A card whose number the group never
// saved (shuttles without the shuttle stock, a fastest payer with too few transfers) is
// left out, never guessed. Each card carries a small SmashPay link in its corner.

const STORY_W = 1080;
const STORY_H = 1920;
const STORY_THEMES = [
  { top: "#ecfdf5", bottom: "#a7f3d0", ink: "#065f46", soft: "#047857", accent: "#10b981", blob: "rgba(16,185,129,0.16)" },
  { top: "#fdf2f8", bottom: "#fbcfe8", ink: "#831843", soft: "#9d174d", accent: "#ec4899", blob: "rgba(236,72,153,0.14)" },
  { top: "#eff6ff", bottom: "#bfdbfe", ink: "#1e3a8a", soft: "#1d4ed8", accent: "#3b82f6", blob: "rgba(59,130,246,0.14)" },
  { top: "#fffbeb", bottom: "#fde68a", ink: "#78350f", soft: "#92400e", accent: "#f59e0b", blob: "rgba(245,158,11,0.16)" },
  { top: "#f5f3ff", bottom: "#ddd6fe", ink: "#4c1d95", soft: "#5b21b6", accent: "#8b5cf6", blob: "rgba(139,92,246,0.14)" },
];
const storyState = { cards: [], files: [], urls: [], index: 0, period: "", building: false };
const storyIconCache = {};

function recapMeKey() {
  return `smashpay.recapMe.${state.group?.id || 0}`;
}

function recapMe() {
  const id = Number(localStorage.getItem(recapMeKey()) || 0);
  return id > 0 ? id : 0;
}

function storyIcon(name) {
  if (!storyIconCache[name]) {
    storyIconCache[name] = new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = `/static/img/icons/${name}.svg`;
    });
  }
  return storyIconCache[name];
}

function storyCards(d, meId) {
  const m = d.money;
  const story = d.story || {};
  const year = d.period.kind === "year";
  const span = year ? `năm ${d.period.key}` : d.period.label.toLowerCase();
  const kicker = `Nhìn lại ${span}`;
  const cards = [];
  const titles = story.titles || [];
  const titleOf = (key, id) => titles.find((t) => t.key === key && t.member_id === id);
  cards.push({
    key: "cover",
    icon: "recap",
    kicker,
    big: d.group_name || state.group?.name || "Nhóm cầu",
    bigSmall: true,
    lines: [m.sessions ? `${m.sessions} buổi cầu cùng nhau` : "Cùng nhìn lại nhé!", "Vuốt để xem từng thẻ →"],
  });
  if (m.sessions) {
    const lines = [];
    if (m.favourite_weekday) lines.push(`Hay đánh nhất: ${m.favourite_weekday.label}`);
    if (m.busiest_month) lines.push(`Sôi động nhất: ${m.busiest_month.label} (${m.busiest_month.sessions} buổi)`);
    cards.push({ key: "sessions", icon: "calendar", kicker: year ? "Cả năm nhóm đã chơi" : "Nhóm đã chơi", big: String(m.sessions), title: "buổi cầu", lines });
  }
  if (d.shuttles > 0) {
    const tubes = Math.round(d.shuttles / 12);
    cards.push({
      key: "shuttles",
      icon: "tube",
      kicker: "Cả nhóm đã đánh hết",
      big: String(d.shuttles),
      title: "quả cầu",
      lines: tubes >= 1 ? [`≈ ${tubes} ống 12 quả`] : [],
    });
  }
  const regular = (m.most_present || [])[0];
  if (regular && m.sessions >= 2) {
    const t = titleOf("regular", regular.member_id);
    cards.push({
      key: "regular",
      icon: "medal",
      kicker: "Đi đều nhất",
      big: regular.name,
      bigSmall: true,
      lines: [`Có mặt ${regular.sessions}/${m.sessions} buổi`],
      badge: t ? t.title : "",
    });
  }
  const fast = story.fastest_payer;
  if (fast) {
    cards.push({
      key: "fast",
      icon: "bank",
      kicker: "Trả tiền nhanh nhất",
      big: fast.name,
      bigSmall: true,
      lines: [`${fast.quick}/${fast.payments} lần chuyển xong`, "ngay trong ngày hoặc sáng hôm sau"],
      badge: "Thần tốc chuyển khoản",
    });
  }
  const mine = meId ? (story.companions || {})[String(meId)] : null;
  const meName = meId ? (m.members || []).find((p) => p.member_id === meId)?.name : "";
  if (mine && mine.length) {
    cards.push({
      key: "buddy",
      icon: "pairs",
      kicker: `${meName ? `${meName} ơi, ` : ""}người chơi cùng bạn nhiều nhất`,
      big: mine[0].name,
      bigSmall: true,
      lines: [`${mine[0].sessions} buổi cùng sân`, ...(mine[1] ? [`Theo sau: ${mine[1].name} (${mine[1].sessions} buổi)`] : [])],
    });
  }
  const others = titles.filter((t) => t.key !== "regular" && t.key !== "fast_payer").slice(0, 4);
  if (others.length) {
    cards.push({ key: "titles", icon: "cup", kicker: "Danh hiệu hiếm", big: "", title: "", rows: others.map((t) => ({ name: t.name, title: t.title, note: t.note })) });
  }
  cards.push({
    key: "outro",
    icon: "racket",
    kicker: "Cảm ơn cả nhóm",
    big: year ? `Hẹn ${Number(d.period.key) + 1}!` : "Hẹn buổi tới!",
    bigSmall: true,
    lines: ["Chia tiền sân, cầu trong 1 phút", "bằng SmashPay · miễn phí"],
  });
  return cards.map((c, i) => ({ ...c, theme: STORY_THEMES[i % STORY_THEMES.length], page: i + 1, pages: 0, groupName: d.group_name || "", kickerTop: kicker }));
}

function drawStoryBadge(ctx, text, cx, y, theme) {
  const label = `✦ ${text} ✦`;
  ctx.font = `800 44px ${SHARE_FONT}`;
  const w = Math.min(STORY_W - 160, ctx.measureText(label).width + 90);
  const x = cx - w / 2;
  const grad = ctx.createLinearGradient(x, y, x + w, y + 92);
  grad.addColorStop(0, "#fde68a");
  grad.addColorStop(0.5, "#fbcfe8");
  grad.addColorStop(1, "#c4b5fd");
  ctx.fillStyle = grad;
  roundRect(ctx, x, y, w, 92, 46);
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = "rgba(255,255,255,0.9)";
  ctx.stroke();
  ctx.fillStyle = theme.ink;
  ctx.textAlign = "center";
  ctx.fillText(fitText(ctx, label, w - 40), cx, y + 62);
  drawSparkle(ctx, x + 6, y + 8, 16, "#facc15");
  drawSparkle(ctx, x + w - 8, y + 84, 12, "#f472b6");
}

async function drawStoryCard(canvas, card, refLink) {
  canvas.width = STORY_W;
  canvas.height = STORY_H;
  const ctx = canvas.getContext("2d");
  const t = card.theme;
  const cx = STORY_W / 2;
  const bg = ctx.createLinearGradient(0, 0, 0, STORY_H);
  bg.addColorStop(0, t.top);
  bg.addColorStop(1, t.bottom);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, STORY_W, STORY_H);
  // Soft blobs and sparkles, the same pastel look as the app's own pictures.
  ctx.fillStyle = t.blob;
  [[160, 260, 220], [930, 520, 260], [120, 1500, 240], [960, 1700, 200]].forEach(([x, y, r]) => {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  });
  [[880, 200, 22, "#facc15"], [180, 720, 16, "#f472b6"], [900, 1240, 18, "#facc15"], [220, 1660, 14, "#ffffff"]].forEach(([x, y, r, c]) =>
    drawSparkle(ctx, x, y, r, c)
  );

  ctx.textAlign = "center";
  ctx.fillStyle = t.soft;
  ctx.font = `700 40px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, `${card.kickerTop}${card.groupName ? ` · ${card.groupName}` : ""}`, STORY_W - 160), cx, 150);

  const icon = await storyIcon(card.icon || "recap");
  const iconSize = 280;
  let y = card.rows ? 300 : 460;
  if (icon) {
    ctx.fillStyle = "rgba(255,255,255,0.75)";
    ctx.beginPath();
    ctx.arc(cx, y + iconSize / 2, iconSize / 2 + 40, 0, Math.PI * 2);
    ctx.fill();
    ctx.drawImage(icon, cx - iconSize / 2, y, iconSize, iconSize);
  }
  y += iconSize + 150;

  ctx.fillStyle = t.soft;
  ctx.font = `700 54px ${SHARE_FONT}`;
  wrapLines(ctx, card.kicker, STORY_W - 180).slice(0, 2).forEach((line) => {
    ctx.fillText(line, cx, y);
    y += 70;
  });
  y += 40;

  if (card.rows) {
    card.rows.forEach((row) => {
      ctx.fillStyle = "rgba(255,255,255,0.82)";
      roundRect(ctx, 110, y, STORY_W - 220, 200, 36);
      ctx.fill();
      ctx.fillStyle = t.accent;
      ctx.font = `800 40px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, `✦ ${row.title} ✦`, STORY_W - 300), cx, y + 62);
      ctx.fillStyle = t.ink;
      ctx.font = `800 52px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, row.name, STORY_W - 300), cx, y + 128);
      ctx.fillStyle = t.soft;
      ctx.font = `600 34px ${SHARE_FONT}`;
      ctx.fillText(fitText(ctx, row.note, STORY_W - 300), cx, y + 178);
      y += 230;
    });
  } else {
    if (card.big) {
      ctx.fillStyle = t.ink;
      let size = card.bigSmall ? 120 : 260;
      ctx.font = `900 ${size}px ${SHARE_FONT}`;
      while (size > 64 && ctx.measureText(card.big).width > STORY_W - 160) {
        size -= 8;
        ctx.font = `900 ${size}px ${SHARE_FONT}`;
      }
      y += size * 0.8;
      ctx.fillText(card.big, cx, y);
      y += card.bigSmall ? 70 : 40;
    }
    if (card.title) {
      ctx.fillStyle = t.soft;
      ctx.font = `800 64px ${SHARE_FONT}`;
      ctx.fillText(card.title, cx, y + 40);
      y += 110;
    }
    if (card.badge) {
      y += 10;
      drawStoryBadge(ctx, card.badge, cx, y, t);
      y += 140;
    }
    ctx.fillStyle = t.ink;
    ctx.font = `600 46px ${SHARE_FONT}`;
    (card.lines || []).forEach((line) => {
      wrapLines(ctx, line, STORY_W - 200).slice(0, 2).forEach((part) => {
        ctx.fillText(part, cx, y + 30);
        y += 64;
      });
    });
  }

  // Page dots and the small SmashPay link in the corner.
  const dots = card.pages;
  for (let i = 0; i < dots; i += 1) {
    ctx.fillStyle = i === card.page - 1 ? t.accent : "rgba(255,255,255,0.8)";
    ctx.beginPath();
    ctx.arc(cx - (dots - 1) * 18 + i * 36, STORY_H - 190, 9, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.textAlign = "right";
  ctx.fillStyle = "rgba(255,255,255,0.88)";
  const linkText = refLink.replace(/^https?:\/\//, "");
  ctx.font = `700 30px ${SHARE_FONT}`;
  const lw = Math.min(STORY_W - 120, ctx.measureText(linkText).width + 150);
  roundRect(ctx, STORY_W - 60 - lw, STORY_H - 130, lw, 72, 36);
  ctx.fill();
  ctx.fillStyle = t.soft;
  ctx.fillText(fitText(ctx, `🏸 ${linkText}`, lw - 40), STORY_W - 84, STORY_H - 82);
  ctx.textAlign = "left";
}

async function buildRecapStory() {
  const d = recapState.data;
  if (!d || storyState.building) return;
  storyState.building = true;
  const body = document.getElementById("recap-story-body");
  if (body) body.innerHTML = `<p class="muted small">Đang vẽ bộ thẻ…</p>`;
  try {
    const ref = await loadReferral();
    const refLink = referralUrl(ref);
    const cards = storyCards(d, recapMe());
    cards.forEach((c) => (c.pages = cards.length));
    storyState.urls.forEach((u) => URL.revokeObjectURL(u));
    storyState.cards = cards;
    storyState.files = [];
    storyState.urls = [];
    for (const card of cards) {
      const canvas = document.createElement("canvas");
      await drawStoryCard(canvas, card, refLink);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
      if (!blob) throw new Error("Trình duyệt không tạo được ảnh.");
      storyState.files.push(new File([blob], `smashpay-nhin-lai-${d.period.key}-${card.page}.png`, { type: "image/png" }));
      storyState.urls.push(URL.createObjectURL(blob));
    }
    storyState.index = Math.min(storyState.index, cards.length - 1);
    storyState.period = d.period.key;
    renderRecapStory();
  } catch (err) {
    if (body) body.innerHTML = `<p class="muted small">${escapeHtml(err.message || "Không vẽ được bộ thẻ.")}</p>`;
  } finally {
    storyState.building = false;
  }
}

function renderRecapStory() {
  const body = document.getElementById("recap-story-body");
  const d = recapState.data;
  if (!body || !d) return;
  const i = storyState.index;
  const people = (d.money.members || []).filter((p) => p.sessions > 0);
  const me = recapMe();
  body.innerHTML = `
    <div class="story-stage">
      <button type="button" class="story-nav story-prev" data-story-step="-1" aria-label="Thẻ trước"${i === 0 ? " disabled" : ""}>‹</button>
      <img class="story-img" src="${storyState.urls[i] || ""}" alt="Thẻ ${i + 1}/${storyState.cards.length}" />
      <button type="button" class="story-nav story-next" data-story-step="1" aria-label="Thẻ sau"${i >= storyState.cards.length - 1 ? " disabled" : ""}>›</button>
    </div>
    <div class="story-dots">${storyState.cards.map((_, k) => `<button type="button" class="story-dot${k === i ? " is-on" : ""}" data-story-go="${k}" aria-label="Thẻ ${k + 1}"></button>`).join("")}</div>
    ${
      people.length >= 2
        ? `<label class="story-me">Bạn là ai? <small class="muted">(để có thẻ "người chơi cùng bạn nhiều nhất", máy này nhớ)</small>
            <select id="recap-story-me">
              <option value="">— Chọn tên của bạn —</option>
              ${people.map((p) => `<option value="${p.member_id}"${p.member_id === me ? " selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}
            </select>
          </label>`
        : ""
    }
    <div class="story-actions">
      <button type="button" class="btn btn-primary" data-story-save="one">${iconImg("picture")} Lưu thẻ này</button>
      <button type="button" class="btn btn-secondary" data-story-save="all">Lưu cả bộ (${storyState.cards.length} thẻ)</button>
    </div>
    <p class="muted small story-hint">Điện thoại không có nút chia sẻ thì ảnh được tải về máy. Có thể nhấn giữ ảnh để lưu.</p>`;
}

async function saveStoryFiles(which) {
  const files = which === "all" ? storyState.files : [storyState.files[storyState.index]].filter(Boolean);
  if (!files.length) return;
  trackMonetizationEvent("recap_story", which === "all" ? "save_all" : "save_one");
  if (navigator.canShare && navigator.share && navigator.canShare({ files })) {
    try {
      await navigator.share({ files, title: "Nhìn lại cùng nhóm" });
      trackMonetizationEvent("recap_story", "native");
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  files.forEach((file, k) => {
    setTimeout(() => {
      const url = URL.createObjectURL(file);
      const a = document.createElement("a");
      a.href = url;
      a.download = file.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    }, k * 400);
  });
  trackMonetizationEvent("recap_story", "download");
  showToast(files.length > 1 ? `Đang tải ${files.length} ảnh về máy…` : "Đã tải ảnh về máy.");
}

function openRecapStory() {
  if (!recapState.data) return;
  trackMonetizationEvent("recap_story", "open");
  storyState.index = 0;
  openModal("modal-recap-story");
  buildRecapStory();
}

function bindStoryEvents() {
  const modal = document.getElementById("modal-recap-story");
  if (!modal) return;
  modal.addEventListener("click", (e) => {
    const step = e.target.closest("[data-story-step]");
    const go = e.target.closest("[data-story-go]");
    const save = e.target.closest("[data-story-save]");
    if (step || go) {
      const next = go ? Number(go.dataset.storyGo) : storyState.index + Number(step.dataset.storyStep);
      storyState.index = Math.max(0, Math.min(storyState.cards.length - 1, next));
      renderRecapStory();
    } else if (save) {
      saveStoryFiles(save.dataset.storySave);
    }
  });
  modal.addEventListener("change", (e) => {
    if (e.target.id !== "recap-story-me") return;
    if (e.target.value) localStorage.setItem(recapMeKey(), e.target.value);
    else localStorage.removeItem(recapMeKey());
    buildRecapStory();
  });
  let startX = null;
  modal.addEventListener("touchstart", (e) => {
    if (e.target.closest(".story-stage")) startX = e.touches[0].clientX;
  }, { passive: true });
  modal.addEventListener("touchend", (e) => {
    if (startX === null) return;
    const dx = e.changedTouches[0].clientX - startX;
    startX = null;
    if (Math.abs(dx) < 40) return;
    storyState.index = Math.max(0, Math.min(storyState.cards.length - 1, storyState.index + (dx < 0 ? 1 : -1)));
    renderRecapStory();
  }, { passive: true });
}

// ---------- Trang trả tiền của một buổi (/?tra=<token>) ----------
// The link at the end of the short Zalo message. Whoever opens it picks their own name
// and sees only their own transfers, with copy buttons, a QR to save and "Mình đã chuyển"
// (a report a device of the group confirms). After paying: an invite to make their own
// group (?ref=…&src=pay), never before or during the transfer.

const PAY_ME_KEY = "smashpay.payMe";
const BANK_APP_KEY = "smashpay.bankApp";
const payPublic = { token: "", data: null, busy: false, qrFiles: {}, selfOpen: false, selfKind: "drink" };

function payMeFor(token) {
  try {
    return Number(JSON.parse(localStorage.getItem(PAY_ME_KEY) || "{}")[token]) || 0;
  } catch (_) {
    return 0;
  }
}

function savePayMe(token, memberId) {
  let all = {};
  try {
    all = JSON.parse(localStorage.getItem(PAY_ME_KEY) || "{}") || {};
  } catch (_) {}
  if (memberId) all[token] = memberId;
  else delete all[token];
  const keys = Object.keys(all);
  if (keys.length > 40) delete all[keys[0]];
  localStorage.setItem(PAY_ME_KEY, JSON.stringify(all));
}

async function payPublicApi(path, opts = {}) {
  const res = await fetch(path, {
    ...opts,
    headers: { "Content-Type": "application/json", "X-Device-Key": signupDeviceKey(), ...(opts.headers || {}) },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(errorDetail(data, "Có lỗi xảy ra, thử lại nhé."));
  return data;
}

function payPublicPath(extra = "") {
  const me = payMeFor(payPublic.token);
  return `/api/public/pay/${payPublic.token}${extra}${me ? `${extra.includes("?") ? "&" : "?"}me=${me}` : ""}`;
}

async function openPublicPay(token) {
  payPublic.token = String(token || "").replace(/[^a-z0-9]/gi, "").toUpperCase();
  if (!payPublic.token) return;
  openModal("modal-pay-public");
  const body = document.getElementById("pay-public-body");
  if (body && !payPublic.data) body.innerHTML = `<p class="muted small">Đang mở trang trả tiền…</p>`;
  try {
    payPublic.data = await payPublicApi(payPublicPath());
    trackMonetizationEvent("pay_open", payPublic.data.me ? "me" : "pick");
  } catch (err) {
    payPublic.data = null;
    if (body) body.innerHTML = `<p class="warning-banner">${escapeHtml(err.message)}</p>`;
    return;
  }
  renderPublicPay();
}

function payShortDate(iso) {
  const d = String(iso || "").slice(0, 10).split("-");
  return d.length === 3 ? `${d[2]}/${d[1]}` : "";
}

function payInviteHtml(d) {
  if (!d.ref_code) return "";
  return `<div class="pay-invite">
    ${iconImg("racket", "ico-lg")}
    <div>
      <p><strong>Nhóm bạn cũng chơi cầu?</strong> Tạo buổi chơi và chia tiền miễn phí — không cần cài app.</p>
      <button type="button" class="btn btn-secondary btn-sm" data-pay-invite>Tạo nhóm của bạn</button>
    </div>
  </div>`;
}

function bankDeeplinkUrl(p, appId) {
  const f = state.monetization?.features || {};
  if (!f.bank_deeplink || !f.deeplink_template || !appId) return "";
  const bank = (VIETQR_BANK_CODES[String(p.bank_id || "").toUpperCase()] || p.bank_id || "").toString();
  return f.deeplink_template
    .replace("{app}", encodeURIComponent(appId))
    .replace("{account}", encodeURIComponent(p.account_no || ""))
    .replace("{bank}", encodeURIComponent(bank))
    .replace("{amount}", encodeURIComponent(String(Math.round(Number(p.amount) || 0))))
    .replace("{note}", encodeURIComponent(p.note || ""));
}

function bankAppHtml(p, key) {
  const f = state.monetization?.features || {};
  if (!f.bank_deeplink || !(f.deeplink_apps || []).length || !p.account_no) return "";
  const chosen = localStorage.getItem(BANK_APP_KEY) || "";
  const url = bankDeeplinkUrl(p, chosen);
  return `<div class="pay-bankapp">
    <select data-bankapp-pick="${escapeHtml(key)}" aria-label="App ngân hàng của bạn">
      <option value="">— App ngân hàng của bạn —</option>
      ${f.deeplink_apps.map((a) => `<option value="${escapeHtml(a.id)}"${a.id === chosen ? " selected" : ""}>${escapeHtml(a.name)}</option>`).join("")}
    </select>
    ${url ? `<a class="btn btn-secondary btn-sm" href="${escapeHtml(url)}" rel="noopener" data-bankapp-open>Mở app ngân hàng</a>` : ""}
  </div>`;
}

function payCopyButtonsHtml(p, key, withAcc = true) {
  return `<div class="pay-copy-row">
    ${withAcc && p.account_no ? `<button type="button" class="btn btn-ghost btn-sm" data-pay-copy="acc" data-key="${escapeHtml(key)}">Chép STK</button>` : ""}
    <button type="button" class="btn btn-ghost btn-sm" data-pay-copy="amount" data-key="${escapeHtml(key)}">Chép số tiền</button>
    <button type="button" class="btn btn-ghost btn-sm" data-pay-copy="note" data-key="${escapeHtml(key)}">Chép nội dung</button>
  </div>`;
}

function renderPublicPay() {
  const d = payPublic.data;
  const body = document.getElementById("pay-public-body");
  if (!d || !body) return;
  const s = d.session;
  const head = `<div class="pay-head">
      ${iconImg("racket", "ico-lg")}
      <div><small>${escapeHtml(d.group_name)}</small><h4>${escapeHtml(s.title)} · ${escapeHtml(payShortDate(s.played_at))}</h4></div>
    </div>
    <p class="pay-summary">👥 ${d.people} người${d.per_person ? ` · 💸 ~${vnd(d.per_person)}/người` : ""} · ✅ ${d.done}/${d.people} bạn đã xong</p>`;
  if (!d.me) {
    body.innerHTML = `${head}
      <p class="pay-ask">Bạn là ai? Chọn tên mình để xem số tiền và mã QR của bạn.</p>
      <div class="fundpub-names">${d.names
        .map(
          (n) => `<button type="button" class="fundpub-name" data-pay-pick="${n.id}">
            <span class="avatar-sm" style="${getAvatarStyle(n.name, n.id)}">${getInitials(n.name)}</span>
            <span>${escapeHtml(n.name)}</span>
          </button>`
        )
        .join("")}</div>
      <p class="fundpub-privacy">🔒 Trang này không ghi ai chưa trả. Mỗi người chỉ cần xem phần của mình.</p>`;
    return;
  }
  const me = d.me;
  const open = me.pays.filter((p) => !p.is_paid);
  let main = "";
  if (!me.pays.length) {
    main = me.receive_count
      ? `<div class="pay-done">🙌 Bạn đã ứng tiền buổi này — sẽ nhận <strong>${vnd(me.receive_total)}</strong> từ ${me.receive_count} bạn${
          me.receive_open ? ` (còn chờ ${vnd(me.receive_open)})` : ", đã nhận đủ"
        }.</div>`
      : `<div class="pay-done">🎉 Bạn không phải chuyển cho ai buổi này.</div>`;
  } else {
    main = me.pays
      .map((p, i) => {
        const key = String(i);
        if (p.is_paid) {
          return `<div class="pay-card is-paid">✅ Đã trả <strong>${vnd(p.amount)}</strong> cho ${escapeHtml(p.to_name)}${
            p.paid_at ? ` · ${escapeHtml(formatPaidTime(p.paid_at))}` : ""
          }</div>`;
        }
        const qr = p.bank_id && p.account_no
          ? `<img class="pay-qr" alt="Mã VietQR ${vnd(p.amount)}" src="${escapeHtml(
              buildVietQrUrl({
                bankId: p.bank_id,
                accountNo: p.account_no,
                accountName: p.account_name || removeVietnameseTones(p.to_name).toUpperCase(),
                amount: p.amount,
                addInfo: p.note,
              })
            )}" />`
          : `<p class="muted small">${escapeHtml(p.to_name)} chưa thêm số tài khoản vào app — hỏi trong nhóm nhé.</p>`;
        const claim = p.claim
          ? `<p class="pay-claim">⏳ Đã báo chuyển ${escapeHtml(formatPaidTime(p.claim.created_at))} · chờ ${escapeHtml(p.to_name)} xác nhận${
              p.claim.mine ? ` <button type="button" class="btn-link-tip" data-pay-cancel="${p.claim.id}">Hủy</button>` : ""
            }</p>`
          : `<button type="button" class="btn btn-primary pay-paid" data-pay-paid="${key}">Mình đã chuyển</button>
             <small class="muted">Bấm sau khi chuyển xong — ${escapeHtml(p.to_name)} kiểm tra tài khoản rồi xác nhận.</small>`;
        return `<div class="pay-card">
          <div class="pay-card-head"><span>Chuyển cho <strong>${escapeHtml(p.to_name)}</strong></span><strong class="pay-amount">${vnd(p.amount)}</strong></div>
          ${qr}
          ${
            p.account_no
              ? `<p class="pay-acc"><strong>${escapeHtml(p.bank_id)} · ${escapeHtml(p.account_no)}</strong>${p.account_name ? ` · ${escapeHtml(p.account_name)}` : ""}<br><small>Nội dung: ${escapeHtml(p.note)}${p.autopay ? " · ⚡ tiền về là tự đánh dấu" : ""}</small></p>`
              : ""
          }
          ${payCopyButtonsHtml(p, key)}
          <div class="pay-tools">
            ${p.bank_id && p.account_no ? `<button type="button" class="btn btn-secondary btn-sm" data-pay-saveqr="${key}">${iconImg("picture")} Lưu mã QR</button>` : ""}
          </div>
          ${bankAppHtml(p, key)}
          ${claim}
        </div>`;
      })
      .join("");
  }
  const showInvite = !open.length || open.some((p) => p.claim);
  const keep = paySelfDraft();
  body.innerHTML = `${head}
    <div class="fundpub-me">
      <span class="avatar-sm" style="${getAvatarStyle(me.name, me.member_id)}">${getInitials(me.name)}</span>
      <div><small>Phần của bạn${me.consumed ? `: ${vnd(me.consumed)}` : ""}</small><h4>${escapeHtml(me.name)}</h4></div>
      <button type="button" class="btn-link-tip" data-pay-switch>Không phải bạn?</button>
    </div>
    ${main}
    ${paySelfHtml(d)}
    ${showInvite ? payInviteHtml(d) : ""}`;
  paySelfRestore(keep);
  prepareQrFiles(me.pays);
}

// ----- Đợt 10.3: món riêng tự thêm (nước, đồ ăn) — chỉ cộng vào phần của chính mình -----
function paySelfHtml(d) {
  const add = d.self_add;
  if (!add) return "";
  const items = d.self_items || [];
  if (!items.length && !add.allowed) return "";
  const list = items
    .map(
      (it) => `<li>
        <span>${escapeHtml(it.name)}<small>${it.kind === "snack" ? "Đồ ăn" : "Nước"}${it.added_at ? ` · ${escapeHtml(String(it.added_at).slice(11, 16))}` : ""}</small></span>
        <strong>${vnd(it.amount)}</strong>
        ${it.can_delete ? `<button type="button" class="btn-link-tip" data-self-del="${it.id}">Xoá</button>` : ""}
      </li>`
    )
    .join("");
  const to = add.receiver_name ? ` · trả cho <strong>${escapeHtml(add.receiver_name)}</strong>` : "";
  let form = "";
  if (add.allowed && payPublic.selfOpen) {
    const k = payPublic.selfKind === "snack" ? "snack" : "drink";
    form = `<div class="pay-self-form">
      <div class="pay-self-kinds" role="group" aria-label="Loại món">
        <button type="button" class="chip-btn${k === "drink" ? " active" : ""}" data-self-kind="drink">Nước</button>
        <button type="button" class="chip-btn${k === "snack" ? " active" : ""}" data-self-kind="snack">Đồ ăn</button>
      </div>
      <input type="text" id="pay-self-name" maxlength="40" placeholder="${k === "snack" ? "VD: Bánh mì" : "VD: Revive"}" autocomplete="off" />
      <input type="text" id="pay-self-amount" inputmode="decimal" placeholder="Giá, VD 15k" autocomplete="off" />
      <button type="button" class="btn btn-primary btn-sm" data-self-add>Thêm</button>
      <small class="muted">Chỉ cộng vào phần của bạn, không đổi tiền của ai khác. Còn thêm được ${add.left} món.</small>
    </div>`;
  } else if (add.allowed) {
    form = `<button type="button" class="btn btn-secondary btn-sm" data-self-open>+ Thêm nước / đồ ăn của mình</button>`;
  } else if (add.reason) {
    form = `<p class="muted small">${escapeHtml(add.reason)}</p>`;
  }
  return `<div class="pay-self">
    <div class="pay-self-head"><strong>Món riêng của bạn</strong>${items.length ? `<small>${items.length} món${to}</small>` : `<small>Gọi thêm nước, bánh? Tự ghi vào đây${to}.</small>`}</div>
    ${items.length ? `<ul class="pay-self-list">${list}</ul>` : ""}
    ${form}
  </div>`;
}

function paySelfDraft() {
  const name = document.getElementById("pay-self-name");
  const amount = document.getElementById("pay-self-amount");
  return name || amount ? { name: name?.value || "", amount: amount?.value || "" } : null;
}

function paySelfRestore(keep) {
  if (!keep) return;
  const name = document.getElementById("pay-self-name");
  const amount = document.getElementById("pay-self-amount");
  if (name) name.value = keep.name;
  if (amount) amount.value = keep.amount;
}

async function paySelfAdd(btn) {
  const d = payPublic.data;
  if (!d?.me || payPublic.busy) return;
  const nameEl = document.getElementById("pay-self-name");
  const amountEl = document.getElementById("pay-self-amount");
  const name = (nameEl?.value || "").trim();
  const amount = parseMoneyText(amountEl?.value || "");
  if (!name) return nameEl?.focus(), showToast("Nhập tên món nhé.");
  if (amount < 1000) return amountEl?.focus(), showToast("Nhập giá món, VD 15k.");
  if (amount > Number(d.self_add?.max_amount || 500000)) return showToast(`Một món tối đa ${vnd(d.self_add.max_amount)}.`);
  payPublic.busy = true;
  if (btn) btn.disabled = true;
  try {
    payPublic.data = await payPublicApi(`/api/public/pay/${payPublic.token}/items`, {
      method: "POST",
      body: JSON.stringify({ member_id: d.me.member_id, name, amount, kind: payPublic.selfKind === "snack" ? "snack" : "drink" }),
    });
    payPublic.selfOpen = false;
    if (nameEl) nameEl.value = "";
    if (amountEl) amountEl.value = "";
    renderPublicPay();
    showToast(`Đã thêm ${name} · ${vnd(amount)} vào phần của bạn.`);
  } catch (err) {
    showToast(err.message);
    if (btn) btn.disabled = false;
  } finally {
    payPublic.busy = false;
  }
}

async function paySelfDelete(id) {
  if (payPublic.busy) return;
  payPublic.busy = true;
  try {
    payPublic.data = await payPublicApi(payPublicPath(`/items/${Number(id)}`), { method: "DELETE" });
    renderPublicPay();
    showToast("Đã xoá món.");
  } catch (err) {
    showToast(err.message);
  } finally {
    payPublic.busy = false;
  }
}

async function prepareQrFiles(pays) {
  // Ready before the tap: iPhone only opens the share sheet straight from a tap.
  payPublic.qrFiles = {};
  const ref = payPublic.data?.ref_code;
  const link = `${window.location.origin}/?ref=${encodeURIComponent(ref || "")}&src=qr`;
  for (let i = 0; i < pays.length; i += 1) {
    const p = pays[i];
    if (p.is_paid || !p.bank_id || !p.account_no) continue;
    try {
      payPublic.qrFiles[String(i)] = await buildQrPicture({ ...p, toName: p.to_name }, ref ? link : window.location.origin);
    } catch (_) {}
  }
}

// A PNG of the VietQR with a small "Chia tiền bằng SmashPay" corner, drawn on the phone
// (img.vietqr.io allows cross-origin reads of its SVG).
async function buildQrPicture(p, refLink) {
  const url = buildVietQrUrl({
    bankId: p.bank_id,
    accountNo: p.account_no,
    accountName: p.account_name || removeVietnameseTones(p.toName || "").toUpperCase(),
    amount: p.amount,
    addInfo: p.note,
  });
  const res = await fetch(url, { mode: "cors" });
  if (!res.ok) throw new Error("Không tải được mã QR.");
  const svg = await res.blob();
  const objectUrl = URL.createObjectURL(svg);
  try {
    const img = await new Promise((resolve, reject) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => reject(new Error("Không vẽ được mã QR."));
      im.src = objectUrl;
    });
    const W = 900;
    const ratio = (img.naturalHeight || img.height || 1) / (img.naturalWidth || img.width || 1);
    const qrW = 760;
    const qrH = Math.round(qrW * ratio);
    const H = 150 + qrH + 170;
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = "#065f46";
    ctx.textAlign = "center";
    ctx.font = `800 42px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, `Chuyển cho ${p.toName || ""} · ${vnd(p.amount)}`, W - 80), W / 2, 70);
    ctx.fillStyle = "#57534e";
    ctx.font = `600 28px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, `Nội dung: ${p.note || ""}`, W - 80), W / 2, 116);
    ctx.drawImage(img, (W - qrW) / 2, 140, qrW, qrH);
    // Small corner: where the picture came from.
    const y = H - 110;
    ctx.fillStyle = "#ecfdf5";
    roundRect(ctx, 40, y, W - 80, 80, 40);
    ctx.fill();
    ctx.fillStyle = "#047857";
    ctx.font = `700 28px ${SHARE_FONT}`;
    // A picture's link cannot be tapped: the site name is enough.
    ctx.fillText(fitText(ctx, `Chia tiền bằng SmashPay · ${String(refLink || "").replace(/^https?:\/\//, "").split(/[/?#]/)[0]}`, W - 140), W / 2, y + 50);
    ctx.textAlign = "left";
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) throw new Error("Trình duyệt không tạo được ảnh.");
    return new File([blob], `ma-qr-${removeVietnameseTones(p.toName || "chuyen-khoan").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.png`, { type: "image/png" });
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

async function shareOrDownloadFile(file, title) {
  if (navigator.canShare && navigator.share && navigator.canShare({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title });
      return "native";
    } catch (err) {
      if (err && err.name === "AbortError") return "abort";
    }
  }
  const url = URL.createObjectURL(file);
  const a = document.createElement("a");
  a.href = url;
  a.download = file.name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
  return "download";
}

function flashCopied(btn, label = "Đã chép") {
  if (!btn) return;
  if (!btn.dataset.label) btn.dataset.label = btn.innerHTML;
  btn.innerHTML = `✓ ${label}`;
  btn.classList.add("is-copied");
  clearTimeout(btn._copiedTimer);
  btn._copiedTimer = setTimeout(() => {
    btn.innerHTML = btn.dataset.label;
    btn.classList.remove("is-copied");
  }, 2000);
}

function copyPlain(text, btn, okToast) {
  // Called straight from the tap (no await before it): iPhone refuses clipboard writes later.
  const done = () => {
    flashCopied(btn);
    if (okToast) showToast(okToast);
  };
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => {
      window.prompt("Chép nội dung bên dưới:", text);
      done();
    });
  } else {
    window.prompt("Chép nội dung bên dưới:", text);
    done();
  }
}

function payCopyValue(p, what) {
  if (what === "acc") return String(p.account_no || "").replace(/\s+/g, "");
  if (what === "amount") return String(Math.round(Number(p.amount) || 0));
  return String(p.note || "");
}

function bindPublicPayEvents() {
  const body = document.getElementById("pay-public-body");
  if (!body) return;
  body.addEventListener("change", (e) => {
    const pick = e.target.closest("[data-bankapp-pick]");
    if (!pick) return;
    if (pick.value) localStorage.setItem(BANK_APP_KEY, pick.value);
    else localStorage.removeItem(BANK_APP_KEY);
    renderPublicPay();
  });
  body.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.target.id === "pay-self-amount" || e.target.id === "pay-self-name")) {
      e.preventDefault();
      paySelfAdd(body.querySelector("[data-self-add]"));
    }
  });
  body.addEventListener("click", async (e) => {
    const d = payPublic.data;
    if (!d) return;
    const pick = e.target.closest("[data-pay-pick]");
    if (pick) {
      savePayMe(payPublic.token, Number(pick.dataset.payPick));
      return openPublicPay(payPublic.token);
    }
    if (e.target.closest("[data-pay-switch]")) {
      savePayMe(payPublic.token, 0);
      return openPublicPay(payPublic.token);
    }
    const copy = e.target.closest("[data-pay-copy]");
    if (copy && d.me) {
      const p = d.me.pays[Number(copy.dataset.key)];
      if (!p) return;
      trackMonetizationEvent("pay_copy", copy.dataset.payCopy);
      return copyPlain(payCopyValue(p, copy.dataset.payCopy), copy);
    }
    const save = e.target.closest("[data-pay-saveqr]");
    if (save && d.me) {
      const file = payPublic.qrFiles[save.dataset.paySaveqr];
      if (!file) return showToast("Mã QR đang tải, thử lại sau 1 giây nhé.");
      trackMonetizationEvent("pay_copy", "save_qr");
      const how = await shareOrDownloadFile(file, "Mã VietQR");
      if (how === "download") showToast("Đã tải mã QR về máy.");
      return;
    }
    if (e.target.closest("[data-self-open]")) {
      payPublic.selfOpen = true;
      renderPublicPay();
      document.getElementById("pay-self-name")?.focus();
      return;
    }
    const kind = e.target.closest("[data-self-kind]");
    if (kind) {
      payPublic.selfKind = kind.dataset.selfKind;
      renderPublicPay();
      return;
    }
    const addBtn = e.target.closest("[data-self-add]");
    if (addBtn) return paySelfAdd(addBtn);
    const del = e.target.closest("[data-self-del]");
    if (del) {
      if (!confirm("Xoá món này khỏi phần của bạn?")) return;
      return paySelfDelete(del.dataset.selfDel);
    }
    if (e.target.closest("[data-bankapp-open]")) trackMonetizationEvent("pay_copy", "bank_app");
    const paid = e.target.closest("[data-pay-paid]");
    if (paid && d.me && !payPublic.busy) {
      const p = d.me.pays[Number(paid.dataset.payPaid)];
      if (!p) return;
      payPublic.busy = true;
      paid.disabled = true;
      try {
        payPublic.data = await payPublicApi(`/api/public/pay/${payPublic.token}/claims`, {
          method: "POST",
          body: JSON.stringify({ from_member_id: d.me.member_id, to_member_id: p.to_member_id, device_key: signupDeviceKey() }),
        });
        showToast(`Đã báo ${p.to_name}. Cảm ơn bạn! 🙏`);
        renderPublicPay();
      } catch (err) {
        showToast(err.message);
        paid.disabled = false;
      } finally {
        payPublic.busy = false;
      }
      return;
    }
    const cancel = e.target.closest("[data-pay-cancel]");
    if (cancel) {
      try {
        payPublic.data = await payPublicApi(payPublicPath(`/claims/${Number(cancel.dataset.payCancel)}/cancel`), {
          method: "POST",
          body: JSON.stringify({ device_key: signupDeviceKey() }),
        });
        renderPublicPay();
      } catch (err) {
        showToast(err.message);
      }
      return;
    }
    if (e.target.closest("[data-pay-invite]") && d.ref_code) {
      localStorage.setItem(REFERRAL_KEY, JSON.stringify({ code: d.ref_code, at: Date.now(), src: "pay" }));
      trackMonetizationEvent("ref_open", "pay");
      closeModal("modal-pay-public");
      await openGroupGate(true);
      document.getElementById("group-create-name")?.focus();
    }
  });
}

// ---------- Trong app: báo "Mình đã chuyển", tin Zalo ngắn, chuyển khoản nhanh ----------

window.confirmPayClaim = async function (claimId, ok) {
  try {
    state.current = await api(`/api/settlement-claims/${claimId}/${ok ? "confirm" : "dismiss"}`, { method: "POST" });
    renderCurrentSession();
    await loadSessions();
    showToast(ok ? "Đã đánh dấu đã trả 👍" : "Đã bỏ lần báo này.");
  } catch (err) {
    showToast(err.message);
  }
};

function payClaimHtml(s) {
  if (!s.claim || s.is_paid) return "";
  return `<div class="claim-row">📩 <span><strong>${escapeHtml(s.from_name)}</strong> báo đã chuyển ${escapeHtml(formatPaidTime(s.claim.created_at))}</span>
    <button type="button" class="btn btn-primary btn-xs" onclick="confirmPayClaim(${s.claim.id}, true)">Đã nhận</button>
    <button type="button" class="btn btn-ghost btn-xs" onclick="confirmPayClaim(${s.claim.id}, false)">Chưa thấy</button>
  </div>`;
}

const payLinks = {};

async function ensurePayLink(sessionId) {
  if (!sessionId || payLinks[sessionId]) return payLinks[sessionId] || "";
  try {
    const data = await api(`/api/sessions/${sessionId}/pay-link`, { method: "POST" });
    payLinks[sessionId] = `${window.location.origin}/?tra=${encodeURIComponent(data.token)}`;
  } catch (_) {}
  return payLinks[sessionId] || "";
}

function zaloGreetingLine() {
  const g = noticeState.greeting;
  return g && g.zalo_line && noticeState.enabled ? String(g.zalo_line) : "";
}

function shortZaloText(includeGreeting) {
  const { session, summary, settlements, participants } = state.current;
  const people = (participants || []).length;
  const owing = new Set(settlements.filter((s) => !s.is_paid).map((s) => Number(s.from_member_id)));
  const done = (participants || []).filter((p) => !owing.has(Number(p.id))).length;
  const per = people ? Math.round(summary.total_spent / people / 1000) * 1000 : 0;
  const lines = [`🏸 ${session.title} · ${payShortDate(session.played_at)}`];
  lines.push(`👥 ${people} người${per ? ` · 💸 ${vnd(per)}/người` : ""}`);
  if (!settlements.length) lines.push("✅ Không ai phải chuyển khoản buổi này.");
  else if (done >= people) lines.push("✅ Cả nhóm đã trả đủ, cảm ơn mọi người! 🎉");
  else lines.push(`✅ ${done}/${people} bạn đã trả, còn ${people - done} bạn nhé!`);
  const greeting = includeGreeting ? zaloGreetingLine() : "";
  if (greeting) lines.push(greeting);
  const link = payLinks[session.id] || "";
  if (link) lines.push(`👉 ${link}`);
  return lines.join("\n");
}

function renderZaloShortExtras() {
  const box = document.getElementById("zalo-greeting-toggle");
  if (!box) return;
  const line = zaloGreetingLine();
  box.classList.toggle("hidden", !line);
  if (line) {
    const label = box.querySelector("span");
    if (label) label.textContent = `Kèm lời chúc: ${line}`;
  }
}

function copyZaloShort() {
  if (!state.current) return;
  const btn = document.getElementById("btn-zalo-short");
  const withGreeting = document.getElementById("zalo-greeting-check")?.checked !== false;
  const text = shortZaloText(withGreeting);
  trackMonetizationEvent("zalo_short", payLinks[state.current.session.id] ? "link" : "nolink");
  copyPlain(text, btn, "Đã chép tin. Dán vào nhóm Zalo nhé!");
  if (!payLinks[state.current.session.id]) ensurePayLink(state.current.session.id);
}

// QR popup in the app: copy amount / note, save the QR picture, open the bank app.
let qrModalFile = null;

async function renderQrQuick(s, addInfo) {
  const box = document.getElementById("qr-quick");
  if (!box) return;
  qrModalFile = null;
  const p = { bank_id: s.to_bank_id, account_no: s.to_account_no, account_name: s.to_account_name, amount: s.amount, note: addInfo, to_name: s.to_name };
  state.qrQuick = p;
  // "Copy STK" is already the popup's own button below.
  box.innerHTML = `${payCopyButtonsHtml(p, "qr", false)}
    ${s.to_bank_id && s.to_account_no ? `<div class="pay-tools"><button type="button" class="btn btn-secondary btn-sm" data-qr-save>${iconImg("picture")} Lưu mã QR</button></div>` : ""}
    ${bankAppHtml(p, "qr")}`;
  if (s.to_bank_id && s.to_account_no) {
    try {
      const ref = await loadReferral();
      qrModalFile = await buildQrPicture({ ...p, toName: s.to_name }, ref?.ref_code ? `${window.location.origin}/?ref=${ref.ref_code}&src=qr` : window.location.origin);
    } catch (_) {}
  }
}

function bindQrQuickEvents() {
  const box = document.getElementById("qr-quick");
  if (!box) return;
  box.addEventListener("click", async (e) => {
    const p = state.qrQuick;
    if (!p) return;
    const copy = e.target.closest("[data-pay-copy]");
    if (copy) return copyPlain(payCopyValue(p, copy.dataset.payCopy), copy);
    if (e.target.closest("[data-qr-save]")) {
      if (!qrModalFile) return showToast("Mã QR đang tải, thử lại sau 1 giây nhé.");
      const how = await shareOrDownloadFile(qrModalFile, "Mã VietQR");
      if (how === "download") showToast("Đã tải mã QR về máy.");
    }
  });
  box.addEventListener("change", (e) => {
    const pick = e.target.closest("[data-bankapp-pick]");
    if (!pick || !state.qrQuick) return;
    if (pick.value) localStorage.setItem(BANK_APP_KEY, pick.value);
    else localStorage.removeItem(BANK_APP_KEY);
    const holder = box.querySelector(".pay-bankapp");
    if (holder) holder.outerHTML = bankAppHtml(state.qrQuick, "qr");
  });
}

function bindGrowthEvents() {
  bindDebtEvents();
  bindSignupEvents();
  bindOpenTourEvents();
  bindFundEvents();
  bindShuttleEvents();
  bindOwnerCodeModal();
  bindDeleteGroup();
  bindQuickSplit();
  bindAutopayEvents();
  bindMatchUndoEvents();
  bindTournamentEvents();
  bindRecapEvents();
  bindNoticeEvents();
  bindStoryEvents();
  bindAffiliateCarousel();
  document.addEventListener("click", (e) => {
    const opener = e.target.closest("[data-open-advisor]");
    if (opener) openAdvisor(opener.dataset.openAdvisor || "", opener.dataset.advisorTab || "");
  });
  document.getElementById("btn-footer-referral")?.addEventListener("click", shareReferral);
  document.getElementById("btn-share-image")?.addEventListener("click", openShareImage);
  document.getElementById("btn-share-image-native")?.addEventListener("click", shareImageNative);
  document.getElementById("btn-share-image-copy")?.addEventListener("click", () => {
    const text = state.shareImageText || "";
    (navigator.clipboard?.writeText ? navigator.clipboard.writeText(text) : Promise.reject())
      .then(() => showToast("Đã sao chép chữ kèm link. Dán vào tin nhắn nhé!"))
      .catch(() => window.prompt("Sao chép chữ:", text));
  });
  document.getElementById("btn-share-image-download")?.addEventListener("click", () =>
    trackMonetizationEvent("share_image", "download")
  );
  document.getElementById("input-member-accno")?.addEventListener("input", updateMemberBankOffer);
  document.addEventListener("click", (e) => {
    const refBtn = e.target.closest("[data-copy-ref]");
    if (refBtn) {
      copyGroupText(refBtn.dataset.copyRef, `Đã copy mã giới thiệu ${refBtn.dataset.copyRef}`);
      trackMonetizationEvent("bank_offer_click", "copy_code");
      return;
    }
    const offer = e.target.closest("[data-bank-offer]");
    if (offer) trackMonetizationEvent("bank_offer_click", offer.dataset.bankOffer);
  });
}

// ---------- Buổi Khai xuân (Đợt 4.4) ----------
// The first session from mùng 1 to Rằm tháng Giêng: a lì xì per player (a greeting and a
// New Year title, no money, no draw), a "Khai xuân" badge until next Tết, a free PRO month
// for the group, and an owner-only "Quay may mắn" (who the group treats to a drink) that
// never touches any amount. Theme per year: khai_xuan.json on the server.

const khaiXuanState = { data: null, groupId: 0, at: 0, loading: null, lixiFor: 0, opened: false, spinning: false };
const KHAI_XUAN_TTL_MS = 60 * 1000;

function loadKhaiXuan(force = false) {
  if (!state.group) return Promise.resolve(null);
  const gid = state.group.id;
  const fresh = khaiXuanState.groupId === gid && Date.now() - khaiXuanState.at < KHAI_XUAN_TTL_MS;
  if (fresh && !force) return Promise.resolve(khaiXuanState.data);
  if (khaiXuanState.loading && !force) return khaiXuanState.loading;
  if (khaiXuanState.groupId !== gid) {
    khaiXuanState.data = null;
    renderKhaiXuanCard();
  }
  khaiXuanState.loading = api("/api/khai-xuan")
    .then((data) => {
      Object.assign(khaiXuanState, { data, groupId: gid, at: Date.now() });
      if (data?.gift?.new && state.group?.id === gid) {
        state.group.is_pro = true;
        state.group.pro_until = data.gift.until;
        applyProGroupUi();
        showToast(`🧧 Lì xì Khai xuân: cả nhóm được dùng PRO miễn phí tới hết ${formatDateVi(data.gift.until)}!`);
      }
      renderKhaiXuanCard();
      renderSessionKhaiXuan();
      return data;
    })
    .catch(() => null)
    .finally(() => {
      khaiXuanState.loading = null;
    });
  return khaiXuanState.loading;
}

// A session in the season window may have just become the Khai xuân one (or got its costs).
function maybeLoadKhaiXuan(session) {
  const d = khaiXuanState.data;
  if (!session || !d?.season) return;
  const day = String(session.played_at || "").slice(0, 10);
  if (day >= d.season.from && day <= d.season.to && (!d.session || d.session.id === session.id || !d.gift?.granted)) {
    if (Date.now() - khaiXuanState.at > 15 * 1000) loadKhaiXuan(true);
  }
}

function khaiXuanOf(sessionId) {
  const d = khaiXuanState.data;
  return d && d.session && Number(d.session.id) === Number(sessionId) ? d : null;
}

function khaiXuanBadgeHtml(memberId) {
  const d = khaiXuanState.data;
  if (!d?.badge || !(d.badge.member_ids || []).includes(Number(memberId))) return "";
  const label = escapeHtml(d.badge.label);
  return ` <img class="kx-badge" src="/static/img/icons/mai.svg" alt="${label}" title="Huy hiệu ${label}" />`;
}

function khaiXuanTitleSuggestion() {
  const d = khaiXuanState.data;
  return d?.active && !d.session && d.season ? `${d.season.name} ${d.season.year}` : "";
}

function khaiXuanGiftLine(d) {
  const gift = d.gift || {};
  if (gift.granted) return `🎁 Quà Khai xuân: cả nhóm dùng PRO miễn phí tới hết ${formatDateVi(gift.until)}`;
  if (d.active && gift.months) return `🎁 Buổi có từ 2 người và có khoản chi là cả nhóm được tặng ${gift.months} tháng PRO`;
  return "";
}

function renderKhaiXuanCard() {
  const card = document.getElementById("khai-xuan-card");
  if (!card) return;
  const d = state.group ? khaiXuanState.data : null;
  const show = Boolean(d?.season && (d.session || d.active));
  card.classList.toggle("hidden", !show);
  if (!show) {
    card.innerHTML = "";
    return;
  }
  const s = d.season;
  const head = `
    <div class="kx-head">
      <img class="kx-head-ico" src="/static/img/icons/mai.svg" alt="" aria-hidden="true" />
      <div><strong>${escapeHtml(s.name)} ${s.year}</strong><small>Năm ${escapeHtml(s.lunar_year)} · ${formatDateVi(s.from)} – ${formatDateVi(s.to)}</small></div>
    </div>`;
  const gift = khaiXuanGiftLine(d);
  if (!d.session) {
    card.innerHTML = `${head}
      <p>Buổi đầu tiên của nhóm từ mùng 1 tới Rằm tháng Giêng là <strong>${escapeHtml(s.name)}</strong>: ai có mặt cũng được 1 bao lì xì lời chúc và huy hiệu “${escapeHtml(s.badge)}” giữ cả năm.</p>
      ${gift ? `<p class="kx-gift">${escapeHtml(gift)}</p>` : ""}
      <button type="button" class="btn btn-primary btn-gradient btn-sm" data-kx-create>+ Tạo ${escapeHtml(s.name)}</button>`;
    return;
  }
  const people = Object.values(d.lixi || {});
  card.innerHTML = `${head}
    <p class="kx-holders"><img class="kx-badge" src="/static/img/icons/mai.svg" alt="" aria-hidden="true" /> Huy hiệu “${escapeHtml(s.badge)}”: ${people
      .slice(0, 12)
      .map((p) => `<span>${escapeHtml(p.name)}</span>`)
      .join("")}${people.length > 12 ? `<span>+${people.length - 12}</span>` : ""}</p>
    ${d.session.lucky ? `<p class="kx-lucky-line">${escapeHtml(d.session.lucky.line)}</p>` : ""}
    ${gift ? `<p class="kx-gift">${escapeHtml(gift)}</p>` : ""}
    <div class="kx-actions">
      <button type="button" class="btn btn-primary btn-sm" data-kx-lixi>Mở lì xì</button>
      <button type="button" class="btn btn-secondary btn-sm" data-kx-open-session="${Number(d.session.id)}">Xem buổi</button>
    </div>`;
}

function renderSessionKhaiXuan() {
  const box = document.getElementById("session-khai-xuan");
  if (!box) return;
  const session = state.current?.session;
  const d = session ? khaiXuanOf(session.id) : null;
  document.getElementById("session-workspace")?.classList.toggle("is-khai-xuan", Boolean(d));
  box.classList.toggle("hidden", !d);
  if (!d) {
    box.innerHTML = "";
    return;
  }
  const s = d.season;
  const lucky = d.session.lucky;
  const owner = state.group?.role === "owner";
  const enough = Object.keys(d.lixi || {}).length >= 2;
  const gift = khaiXuanGiftLine(d);
  const prize = lucky?.prize;
  let luckyHtml = "";
  if (lucky) {
    luckyHtml = `
      <div class="kx-lucky-result">
        <strong id="kx-lucky-name">${escapeHtml(lucky.line)}</strong>
        <small>${lucky.spins > 1 ? `Đã quay ${lucky.spins} lần · ` : ""}Không đổi số tiền của ai.</small>
        ${
          prize
            ? `<div class="kx-prize"><span class="ad-label">Tài trợ</span> ${escapeHtml(prize.partner || "Đối tác")}: ${escapeHtml(prize.label)} · mã <strong>${escapeHtml(prize.code)}</strong>${
                prize.url ? ` · <a href="${escapeHtml(prize.url)}" target="_blank" rel="sponsored nofollow noopener">Xem</a>` : ""
              }</div>`
            : ""
        }
        <div class="kx-actions">
          <button type="button" class="btn btn-secondary btn-sm" data-kx-lucky-copy>Copy gửi Zalo</button>
          <button type="button" class="btn btn-secondary btn-sm" data-kx-lucky-image>Ảnh gửi nhóm</button>
          ${owner ? `<button type="button" class="btn btn-ghost btn-sm" data-kx-spin>Quay lại</button>` : ""}
        </div>
      </div>`;
  } else if (owner && enough) {
    luckyHtml = `
      <div class="kx-lucky">
        <div><strong>Quay may mắn</strong><small>Chọn ngẫu nhiên 1 người được cả nhóm bao nước. Không đổi số tiền của ai, không ai mất gì.</small></div>
        <button type="button" class="btn btn-secondary btn-sm" data-kx-spin>Quay may mắn</button>
      </div>`;
  }
  box.innerHTML = `
    <div class="kx-head">
      <img class="kx-head-ico" src="/static/img/icons/lixi.svg" alt="" aria-hidden="true" />
      <div><strong>${escapeHtml(s.name)} ${s.year} 🌸</strong><small>Năm ${escapeHtml(s.lunar_year)} · mỗi người một bao lì xì lời chúc</small></div>
      <button type="button" class="btn btn-primary btn-sm" data-kx-lixi>Mở lì xì</button>
    </div>
    ${gift ? `<p class="kx-gift">${escapeHtml(gift)}</p>` : ""}
    <div id="kx-lucky-slot">${luckyHtml}</div>`;
}

function lixiOpenedKey() {
  return "smashpay.lixiOpened";
}

function lixiWasOpened(memberId) {
  try {
    const all = JSON.parse(localStorage.getItem(lixiOpenedKey()) || "{}") || {};
    const d = khaiXuanState.data;
    return Boolean(d && (all[`${state.group?.id}:${d.season?.year}`] || []).includes(Number(memberId)));
  } catch (_) {
    return false;
  }
}

function markLixiOpened(memberId) {
  const d = khaiXuanState.data;
  if (!d) return;
  try {
    const all = JSON.parse(localStorage.getItem(lixiOpenedKey()) || "{}") || {};
    const key = `${state.group?.id}:${d.season?.year}`;
    all[key] = Array.from(new Set([...(all[key] || []), Number(memberId)]));
    localStorage.setItem(lixiOpenedKey(), JSON.stringify(all));
  } catch (_) {}
}

function openLixi() {
  const d = khaiXuanState.data;
  if (!d?.session) return;
  const ids = Object.keys(d.lixi || {}).map(Number);
  const me = getMe();
  khaiXuanState.lixiFor = ids.includes(me) ? me : 0;
  khaiXuanState.opened = false;
  document.getElementById("lixi-modal-title").textContent = `Lì xì ${d.season.badge}`;
  renderLixi();
  openModal("modal-lixi");
}

function renderLixi() {
  const body = document.getElementById("lixi-body");
  const d = khaiXuanState.data;
  if (!body || !d?.session) return;
  const people = Object.entries(d.lixi || {}).map(([id, v]) => ({ id: Number(id), ...v }));
  const pick = people.find((p) => p.id === khaiXuanState.lixiFor);
  const chips = people
    .map(
      (p) =>
        `<button type="button" class="pick-chip${p.id === khaiXuanState.lixiFor ? " active" : ""}" data-lixi-pick="${p.id}">${escapeHtml(p.name)}${
          lixiWasOpened(p.id) ? " ✓" : ""
        }</button>`
    )
    .join("");
  if (!pick) {
    body.innerHTML = `
      <p class="muted small">Bao lì xì có lời chúc và danh hiệu năm mới — không có tiền, ai cũng có một bao.</p>
      <span class="field-label">Bạn là ai?</span>
      <div class="pick-row lixi-people">${chips}</div>`;
    return;
  }
  if (!khaiXuanState.opened) {
    body.innerHTML = `
      <div class="pick-row lixi-people">${chips}</div>
      <button type="button" class="lixi-envelope" data-lixi-open aria-label="Mở bao lì xì của ${escapeHtml(pick.name)}">
        <img src="/static/img/icons/lixi.svg" alt="" aria-hidden="true" />
        <span>Chạm để mở lì xì của <strong>${escapeHtml(pick.name)}</strong></span>
      </button>`;
    return;
  }
  body.innerHTML = `
    <div class="pick-row lixi-people">${chips}</div>
    <div class="lixi-reveal">
      <img class="lixi-reveal-ico" src="/static/img/icons/mai.svg" alt="" aria-hidden="true" />
      <small>Danh hiệu năm ${escapeHtml(d.season.lunar_year)} của ${escapeHtml(pick.name)}</small>
      <strong class="lixi-title">${escapeHtml(pick.title)}</strong>
      <p class="lixi-greeting">${escapeHtml(pick.greeting)}</p>
      <span class="kx-pill"><img class="kx-badge" src="/static/img/icons/mai.svg" alt="" aria-hidden="true" /> ${escapeHtml(d.season.badge)}</span>
    </div>
    <div class="kx-actions">
      <button type="button" class="btn btn-primary btn-sm" data-lixi-image>Ảnh khung Tết</button>
      <button type="button" class="btn btn-secondary btn-sm" data-lixi-copy>Copy lời chúc</button>
    </div>`;
}

function lixiText(pick) {
  const d = khaiXuanState.data;
  return `🧧 Lì xì ${d.season.badge} của ${pick.name}\n🏅 ${pick.title}\n🌸 ${pick.greeting}`;
}

function luckyText() {
  const d = khaiXuanState.data;
  const lucky = d?.session?.lucky;
  if (!lucky) return "";
  return `🎲 Quay may mắn ${d.season.name} ${d.season.year}\n${lucky.line}\n(Chỉ cho vui — tiền buổi chơi không đổi.)`;
}

async function spinLucky() {
  const d = khaiXuanState.data;
  if (!d?.session || khaiXuanState.spinning) return;
  const again = Boolean(d.session.lucky);
  const ask = again
    ? "Quay lại lần nữa? Cả nhóm sẽ thấy số lần đã quay."
    : "Quay chọn 1 người được cả nhóm bao nước?\nKhông đổi số tiền của ai.";
  if (!confirm(ask)) return;
  khaiXuanState.spinning = true;
  const slot = document.getElementById("kx-lucky-slot");
  const names = Object.values(d.lixi || {}).map((p) => p.name);
  let timer = null;
  const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (slot && !calm) {
    let i = 0;
    slot.innerHTML = `<div class="kx-lucky-result is-spinning"><strong id="kx-spin-name"></strong><small>Đang quay…</small></div>`;
    timer = setInterval(() => {
      const el = document.getElementById("kx-spin-name");
      if (el) el.textContent = names[i++ % names.length];
    }, 90);
  }
  try {
    const [lucky] = await Promise.all([
      api(`/api/sessions/${d.session.id}/lucky`, { method: "POST" }),
      new Promise((r) => setTimeout(r, calm ? 0 : 1400)),
    ]);
    d.session.lucky = lucky;
    trackMonetizationEvent("khai_xuan", again ? "lucky_again" : "lucky_ui");
  } catch (err) {
    showToast(err.message);
  } finally {
    if (timer) clearInterval(timer);
    khaiXuanState.spinning = false;
    renderSessionKhaiXuan();
    renderKhaiXuanCard();
  }
}

async function drawKhaiXuanImage(kind, pick) {
  const d = khaiXuanState.data;
  const W = 1080;
  const H = 1350;
  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  const [mai, lixi, ref] = await Promise.all([storyIcon("mai"), storyIcon("lixi"), loadReferral()]);
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, "#fff1f2");
  bg.addColorStop(1, "#ffe4e6");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  // Tết frame: gold double border with blossoms in the corners.
  ctx.lineWidth = 14;
  ctx.strokeStyle = "#f59e0b";
  roundRect(ctx, 34, 34, W - 68, H - 68, 48);
  ctx.stroke();
  ctx.lineWidth = 4;
  ctx.strokeStyle = "#fbbf24";
  ctx.setLineDash([10, 14]);
  roundRect(ctx, 62, 62, W - 124, H - 124, 36);
  ctx.stroke();
  ctx.setLineDash([]);
  if (mai) {
    ctx.drawImage(mai, 46, 46, 170, 170);
    ctx.drawImage(mai, W - 216, H - 216, 170, 170);
    ctx.globalAlpha = 0.55;
    ctx.drawImage(mai, W - 170, 70, 100, 100);
    ctx.drawImage(mai, 70, H - 170, 100, 100);
    ctx.globalAlpha = 1;
  }
  if (lixi) ctx.drawImage(lixi, W / 2 - 90, 120, 180, 180);
  ctx.textAlign = "center";
  ctx.fillStyle = "#b91c1c";
  ctx.font = `800 46px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, `${d.season.name} ${d.season.year}`, W - 300), W / 2, 360);
  ctx.fillStyle = "#9f1239";
  ctx.font = `600 32px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, `${state.group?.name || "Nhóm cầu lông"} · năm ${d.season.lunar_year}`, W - 260), W / 2, 412);
  // Name card
  const cardY = 470;
  const cardH = 560;
  ctx.fillStyle = "#ffffff";
  roundRect(ctx, 130, cardY, W - 260, cardH, 40);
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = "#fca5a5";
  ctx.stroke();
  ctx.fillStyle = "#7f1d1d";
  if (kind === "lucky") {
    const lucky = d.session.lucky;
    ctx.font = `700 34px ${SHARE_FONT}`;
    ctx.fillText("🎲 Quay may mắn", W / 2, cardY + 90);
    ctx.font = `800 84px ${SHARE_FONT}`;
    ctx.fillStyle = "#dc2626";
    ctx.fillText(fitText(ctx, lucky.name, W - 340), W / 2, cardY + 230);
    ctx.fillStyle = "#7f1d1d";
    ctx.font = `600 40px ${SHARE_FONT}`;
    ctx.fillText("được cả nhóm bao nước!", W / 2, cardY + 310);
    ctx.font = `500 28px ${SHARE_FONT}`;
    ctx.fillStyle = "#9f1239";
    ctx.fillText("Chỉ cho vui — tiền buổi chơi không đổi.", W / 2, cardY + 400);
  } else {
    ctx.font = `800 76px ${SHARE_FONT}`;
    ctx.fillText(fitText(ctx, pick.name, W - 340), W / 2, cardY + 120);
    ctx.font = `800 46px ${SHARE_FONT}`;
    ctx.fillStyle = "#dc2626";
    ctx.fillText(fitText(ctx, `🏅 ${pick.title}`, W - 340), W / 2, cardY + 210);
    ctx.font = `500 36px ${SHARE_FONT}`;
    ctx.fillStyle = "#7f1d1d";
    wrapLines(ctx, pick.greeting, W - 380)
      .slice(0, 4)
      .forEach((line, i) => ctx.fillText(line, W / 2, cardY + 300 + i * 52));
  }
  // Badge pill
  ctx.font = `700 32px ${SHARE_FONT}`;
  const badge = `🌸 ${d.season.badge}`;
  const bw = ctx.measureText(badge).width + 70;
  ctx.fillStyle = "#fef3c7";
  roundRect(ctx, W / 2 - bw / 2, cardY + cardH - 100, bw, 64, 32);
  ctx.fill();
  ctx.fillStyle = "#92400e";
  ctx.fillText(badge, W / 2, cardY + cardH - 57);
  // Footer
  ctx.fillStyle = "#9f1239";
  ctx.font = `600 30px ${SHARE_FONT}`;
  ctx.fillText("Chia tiền cầu lông trong 1 phút · miễn phí", W / 2, H - 200);
  ctx.font = `500 28px ${SHARE_FONT}`;
  ctx.fillText(fitText(ctx, referralUrl(ref).replace(/^https?:\/\//, ""), W - 360), W / 2, H - 156);
  return canvas;
}

async function shareKhaiXuanImage(kind) {
  const d = khaiXuanState.data;
  if (!d?.session) return;
  const people = Object.entries(d.lixi || {}).map(([id, v]) => ({ id: Number(id), ...v }));
  const pick = people.find((p) => p.id === khaiXuanState.lixiFor);
  if (kind === "lixi" && !pick) return;
  try {
    const canvas = await drawKhaiXuanImage(kind, pick);
    await presentShareImage(canvas, {
      fileName: kind === "lucky" ? `quay-may-man-${d.season.year}.png` : `li-xi-${d.season.year}.png`,
      text: kind === "lucky" ? luckyText() : lixiText(pick),
      title: kind === "lucky" ? "Quay may mắn" : `Lì xì ${d.season.badge}`,
      hint: "Gửi vào nhóm Zalo cho cả nhóm cùng vui nhé!",
      source: "khai_xuan",
    });
  } catch (err) {
    showToast(err.message || "Không tạo được ảnh.");
  }
}

document.addEventListener("click", (e) => {
  const t = e.target;
  if (!(t instanceof Element)) return;
  if (t.closest("[data-kx-lixi]")) return openLixi();
  if (t.closest("[data-kx-spin]")) return spinLucky();
  if (t.closest("[data-kx-create]")) return openNewSessionModal();
  const open = t.closest("[data-kx-open-session]");
  if (open) {
    switchTab("session");
    return openSession(Number(open.dataset.kxOpenSession));
  }
  if (t.closest("[data-kx-lucky-copy]")) {
    trackMonetizationEvent("khai_xuan", "lucky_copy");
    return copyPlain(luckyText(), t.closest("button"), "Đã copy — dán vào nhóm Zalo nhé!");
  }
  if (t.closest("[data-kx-lucky-image]")) return shareKhaiXuanImage("lucky");
  const pickBtn = t.closest("[data-lixi-pick]");
  if (pickBtn) {
    khaiXuanState.lixiFor = Number(pickBtn.dataset.lixiPick);
    khaiXuanState.opened = lixiWasOpened(khaiXuanState.lixiFor);
    return renderLixi();
  }
  if (t.closest("[data-lixi-open]")) {
    khaiXuanState.opened = true;
    markLixiOpened(khaiXuanState.lixiFor);
    trackMonetizationEvent("khai_xuan", "lixi_open");
    renderLixi();
    document.querySelector(".lixi-reveal")?.classList.add("is-new");
    return;
  }
  if (t.closest("[data-lixi-image]")) return shareKhaiXuanImage("lixi");
  if (t.closest("[data-lixi-copy]")) {
    const d = khaiXuanState.data;
    const pick = d?.lixi?.[String(khaiXuanState.lixiFor)];
    if (pick) copyPlain(lixiText(pick), t.closest("button"), "Đã copy lời chúc!");
  }
});

// ---------- Tích cầu cho cả nhóm (Đợt 4.5) ----------
// A session of 4+ people, all paid = +1 shuttle for the group (2 sessions a week at most).
// Shown per person ("Lan góp 4 quả") so the group sees whose evenings filled the tube.

const pointsState = { data: null, groupId: 0, at: 0, loading: null, tube: 6 };

function loadShuttlePoints(force = false) {
  if (!state.group) return Promise.resolve(null);
  const gid = state.group.id;
  if (!force && pointsState.groupId === gid && Date.now() - pointsState.at < 60 * 1000) return Promise.resolve(pointsState.data);
  if (pointsState.loading && !force) return pointsState.loading;
  if (pointsState.groupId !== gid) {
    pointsState.data = null;
    renderShuttlePointsCard();
  }
  pointsState.loading = api("/api/shuttle-points")
    .then((data) => {
      Object.assign(pointsState, { data, groupId: gid, at: Date.now() });
      renderShuttlePointsCard();
      return data;
    })
    .catch(() => null)
    .finally(() => {
      pointsState.loading = null;
    });
  return pointsState.loading;
}

function quaText(milli) {
  const n = Math.round((Number(milli) || 0) / 100) / 10;
  return Number.isInteger(n) ? String(n) : n.toFixed(1).replace(".", ",");
}

function renderShuttlePointsCard() {
  const card = document.getElementById("shuttle-points-card");
  if (!card) return;
  const d = state.group ? pointsState.data : null;
  card.classList.toggle("hidden", !d);
  if (!d) {
    card.innerHTML = "";
    return;
  }
  const owner = state.group?.role === "owner";
  const pct = Math.min(100, Math.round((d.available / Math.max(1, d.next_cost)) * 100));
  const me = getMe();
  const mine = d.contributors.find((c) => c.member_id === me);
  const top = d.contributors[0];
  const pending = (d.redemptions || []).find((r) => r.status === "pending");
  const people = d.contributors
    .slice(0, 6)
    .map(
      (c, i) => `
        <li${c.member_id === me ? ' class="is-me"' : ""}>
          <span>${escapeHtml(c.name)}${i === 0 && d.contributors.length > 1 && c.milli > d.contributors[1].milli ? ' <span class="sp-top">Góp nhiều nhất</span>' : ""}</span>
          <strong>góp ${quaText(c.milli)} quả</strong>
        </li>`
    )
    .join("");
  const tubes = Object.entries(d.tubes || {})
    .map(([size, cost]) => {
      const ok = d.redeem_open && owner && d.available >= cost && !pending;
      return `<button type="button" class="btn ${ok ? "btn-primary" : "btn-secondary"} btn-sm" data-sp-redeem="${size}" ${ok ? "" : "disabled"}>Đổi ống ${size} · ${cost} quả</button>`;
    })
    .join("");
  const leftLine =
    d.available >= d.next_cost
      ? `Đủ đổi ống ${d.next_tube} quả rồi! 🎉`
      : `Còn <strong>${d.left} quả</strong> nữa là đổi được ống ${d.next_tube}`;
  card.innerHTML = `
    <div class="sp-head">
      <img class="sp-ico" src="/static/img/icons/tube.svg" alt="" aria-hidden="true" />
      <div><strong>Tích cầu cho cả nhóm</strong><small>Buổi từ ${d.min_players} người, cả nhóm trả đủ tiền = +1 quả</small></div>
      <span class="sp-total">${d.available}<small>quả</small></span>
    </div>
    <div class="sp-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${d.next_cost}" aria-valuenow="${Math.min(d.available, d.next_cost)}"><i style="width:${pct}%"></i></div>
    <p class="sp-left">${leftLine}</p>
    <p class="muted small">Tính các buổi từ ${formatDateVi(d.counted_from)} · tối đa ${d.week_cap} buổi/tuần (tuần này ${d.this_week}) · Buổi Khai xuân ×2 · mỗi nhóm bạn giới thiệu chơi buổi đầu +2 quả</p>
    ${mine ? `<p class="sp-mine">Bạn đã góp <strong>${quaText(mine.milli)} quả</strong> cho nhóm 💪</p>` : ""}
    <ul class="sp-people">${people}
      ${d.gift ? `<li class="sp-gift"><span>Quà SmashPay${d.referrals ? ` (nhóm mới + ${d.referrals} nhóm giới thiệu)` : " (nhóm mới)"}</span><strong>${d.gift} quả</strong></li>` : ""}
      ${d.league ? `<li class="sp-gift"><span>Thưởng thi đua giữa các nhóm</span><strong>${d.league} quả</strong></li>` : ""}
    </ul>
    ${top && d.contributors.length > 6 ? `<p class="muted small">… và ${d.contributors.length - 6} người khác</p>` : ""}
    ${
      pending
        ? `<p class="sp-pending">⏳ Đang chờ giao ống ${pending.tube} quả${owner ? ` · <button type="button" class="link-btn" data-sp-cancel="${pending.id}">Hủy yêu cầu</button>` : ""}</p>`
        : ""
    }
    <div class="kx-actions">${tubes}</div>
    ${d.redeem_open ? (owner ? "" : `<p class="muted small">Chủ nhóm bấm đổi khi đủ quả.</p>`) : `<p class="muted small">Đổi ống cầu sắp mở — quả đã tích vẫn giữ nguyên.</p>`}`;
}

function openShuttleRedeem(size) {
  const d = pointsState.data;
  if (!d) return;
  pointsState.tube = Number(size) || 6;
  const row = document.getElementById("redeem-tube-row");
  if (row) {
    row.innerHTML = Object.entries(d.tubes)
      .map(
        ([s, cost]) =>
          `<button type="button" class="pick-chip${Number(s) === pointsState.tube ? " active" : ""}" data-redeem-tube="${s}" ${d.available < cost ? "disabled" : ""}>Ống ${s} quả · ${cost} điểm</button>`
      )
      .join("");
  }
  openModal("modal-shuttle-redeem");
}

document.addEventListener("click", (e) => {
  const t = e.target;
  if (!(t instanceof Element)) return;
  const redeem = t.closest("[data-sp-redeem]");
  if (redeem) return openShuttleRedeem(redeem.dataset.spRedeem);
  const tube = t.closest("[data-redeem-tube]");
  if (tube) {
    pointsState.tube = Number(tube.dataset.redeemTube);
    document.querySelectorAll("[data-redeem-tube]").forEach((b) => b.classList.toggle("active", b === tube));
    return;
  }
  const cancel = t.closest("[data-sp-cancel]");
  if (cancel) {
    if (!confirm("Hủy yêu cầu đổi ống cầu? Quả được trả lại cho nhóm.")) return;
    api(`/api/shuttle-points/redemptions/${cancel.dataset.spCancel}/cancel`, { method: "POST" })
      .then((data) => {
        Object.assign(pointsState, { data, at: Date.now() });
        renderShuttlePointsCard();
        showToast("Đã hủy, quả đã trả lại cho nhóm.");
      })
      .catch((err) => showToast(err.message));
  }
});

document.addEventListener("submit", (e) => {
  if (e.target?.id !== "form-shuttle-redeem") return;
  e.preventDefault();
  const btn = document.getElementById("btn-redeem-submit");
  const body = {
    tube: pointsState.tube,
    recipient: document.getElementById("input-redeem-recipient").value.trim(),
    phone: document.getElementById("input-redeem-phone").value.trim(),
    address: document.getElementById("input-redeem-address").value.trim(),
    note: document.getElementById("input-redeem-note").value.trim(),
  };
  if (!body.recipient || !body.phone || body.address.length < 5) return showToast("Điền tên, số điện thoại và địa chỉ giao nhé.");
  btn.disabled = true;
  api("/api/shuttle-points/redeem", { method: "POST", body: JSON.stringify(body) })
    .then((data) => {
      Object.assign(pointsState, { data, at: Date.now() });
      renderShuttlePointsCard();
      closeModal("modal-shuttle-redeem");
      e.target.reset();
      showToast(`Đã gửi yêu cầu đổi ống ${body.tube} quả 🎉 SmashPay sẽ liên hệ giao.`);
    })
    .catch((err) => showToast(err.message))
    .finally(() => {
      btn.disabled = false;
    });
});

// ---------- Đăng nhập nhanh (Đợt 7) ----------
// Optional. Paying, signing up and reading a group never need it: it keeps this phone's
// groups and "bạn là ai" names when someone changes phones, and (only when the owner turns
// on features.host_login) it is what makes a host a host. Buttons appear only for the
// providers the owner registered, so nothing shows before that. The session lives in an
// httpOnly cookie; the page never sees it.
const LOGIN_OFFER_KEY = "smashpay.loginOfferHidden"; // ms until which the Thành tích offer stays hidden
const LOGIN_OFFER_SNOOZE_MS = 30 * 86400000;
const LOGIN_REASONS = {
  account: "Đăng nhập để giữ nhóm và tên của bạn khi đổi máy hoặc dùng nhiều máy.",
  gate: "Đăng nhập bằng cách bạn đã dùng trên máy cũ để mở lại nhóm và tên của bạn.",
  host: "Nhóm này cần host đăng nhập để sửa buổi, đánh dấu đã thu và cài đặt. Đăng nhập 1 lần, đổi máy vẫn là host.",
  create: "Tạo nhóm mới cần đăng nhập để nhóm không mất khi đổi máy.",
  stats: "Đổi điện thoại vẫn giữ thành tích, điểm và tích cầu của bạn.",
  add: "Thêm một cách đăng nhập nữa cho cùng tài khoản (VD: thêm Google khi đã có Zalo).",
};
const loginState = { loaded: false, providers: [], hostLogin: false, account: null, groups: [], reason: "", linkTimer: null };

async function loginApi(url, options = {}) {
  const res = await fetch(url, {
    credentials: "same-origin",
    ...options,
    headers: { "Content-Type": "application/json", "X-SmashPay-App": "1", ...(options.headers || {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(errorDetail(body, "Có lỗi xảy ra"));
  return body;
}

// Zalo and Messenger open links in their own browser. Put their own login first there, and
// never send Google's login into it (Google refuses embedded browsers).
function inAppBrowser() {
  const ua = navigator.userAgent || "";
  if (/Zalo/i.test(ua)) return "zalo";
  if (/Messenger|Orca-Android|FB_IAB\/MESSENGER/i.test(ua)) return "messenger";
  if (/FBAN|FBAV|FB_IAB|Instagram/i.test(ua)) return "facebook";
  return "";
}

function loginProviderOrder(list) {
  const rank = { zalo: 0, facebook: 1, google: 2 };
  const app = inAppBrowser();
  if (app === "messenger" || app === "facebook") rank.facebook = -1;
  return [...(list || [])].sort((a, b) => (rank[a.id] ?? 9) - (rank[b.id] ?? 9));
}

function loginAvailable() {
  return loginState.loaded && loginState.providers.length > 0;
}

async function loadLoginState() {
  try {
    const p = await loginApi("/api/auth/providers", { method: "GET" });
    loginState.providers = Array.isArray(p.providers) ? p.providers : [];
    loginState.hostLogin = Boolean(p.host_login);
    const me = await loginApi("/api/account", { method: "GET" });
    loginState.account = me.account || null;
    loginState.groups = Array.isArray(me.groups) ? me.groups : [];
  } catch (_) {}
  loginState.loaded = true;
  renderLoginUi();
}

function openLogin(reason = "account") {
  loginState.reason = reason;
  const have = new Set((loginState.account?.methods || []).map((m) => m.provider));
  const list = loginProviderOrder(loginState.providers).filter((p) => reason !== "add" || !have.has(p.id));
  document.getElementById("login-title").textContent = reason === "add" ? "Thêm cách đăng nhập" : "Đăng nhập";
  document.getElementById("login-reason").textContent = LOGIN_REASONS[reason] || LOGIN_REASONS.account;
  document.getElementById("login-google-inapp")?.classList.add("hidden");
  document.getElementById("login-buttons").innerHTML = list.length
    ? list
        .map(
          (p) => `<button type="button" class="btn login-btn login-btn-${escapeHtml(p.id)}" data-login-provider="${escapeHtml(p.id)}">
            <span class="login-btn-mark" aria-hidden="true">${escapeHtml(p.label.charAt(0))}</span>Tiếp tục với ${escapeHtml(p.label)}
          </button>`
        )
        .join("")
    : `<p class="muted small">${
        reason === "add" ? "Bạn đã nối đủ các cách đăng nhập đang mở." : "Chưa mở cách đăng nhập nào. Chủ web cần đăng ký app với Zalo / Facebook / Google trước."
      }</p>`;
  trackMonetizationEvent("login", `open_${reason}`);
  openModal("modal-login");
}

function loginReturnPath() {
  const params = new URLSearchParams(location.search);
  params.delete("dang-nhap");
  const q = params.toString();
  return location.pathname + (q ? `?${q}` : "") + location.hash;
}

async function startLogin(provider) {
  const app = inAppBrowser();
  if (provider === "google" && app) {
    document.getElementById("login-inapp-app").textContent = app === "zalo" ? "Zalo" : "Messenger / Facebook";
    document.getElementById("login-google-inapp").classList.remove("hidden");
    trackMonetizationEvent("login", "google_inapp");
    return;
  }
  try {
    const tokens = getSavedGroups().map((g) => g.token).filter(Boolean);
    const body = await loginApi("/api/auth/start", {
      method: "POST",
      body: JSON.stringify({ provider, next: loginReturnPath(), tokens }),
    });
    trackMonetizationEvent("login", `start_${provider}`);
    location.href = body.url;
  } catch (err) {
    showToast(err.message);
  }
}

// Tie this phone's groups (and the name picked in "Bạn là ai") to the account.
async function linkThisDevice() {
  if (!loginState.account) return;
  let meMap = {};
  try {
    meMap = JSON.parse(localStorage.getItem(ME_KEY) || "{}") || {};
  } catch (_) {}
  const devices = getSavedGroups()
    .filter((g) => g.token)
    .map((g) => ({ token: g.token, member_id: Number(meMap[g.id]) || null }));
  if (!devices.length) return;
  try {
    const body = await loginApi("/api/account/link-device", { method: "POST", body: JSON.stringify({ devices }) });
    loginState.account = body.account || loginState.account;
    loginState.groups = Array.isArray(body.groups) ? body.groups : loginState.groups;
    renderLoginUi();
  } catch (_) {}
}

function scheduleLoginLink() {
  if (!loginState.account) return;
  clearTimeout(loginState.linkTimer);
  loginState.linkTimer = setTimeout(linkThisDevice, 800);
}

function restorableGroups() {
  const here = new Set(getSavedGroups().map((g) => Number(g.id)));
  return loginState.groups.filter((g) => !here.has(Number(g.group_id)));
}

async function enterAccountGroup(groupId, btn) {
  if (btn) btn.disabled = true;
  try {
    const body = await loginApi(`/api/account/groups/${Number(groupId)}/enter`, { method: "POST" });
    saveGroupRecord(body.group, body.token, body.group.role);
    if (body.member_id) {
      let all = {};
      try {
        all = JSON.parse(localStorage.getItem(ME_KEY) || "{}") || {};
      } catch (_) {}
      all[body.group.id] = Number(body.member_id);
      localStorage.setItem(ME_KEY, JSON.stringify(all));
    }
    localStorage.setItem(GROUP_TOKEN_KEY, body.token);
    closeModal("modal-login");
    closeGroupGate();
    await enterGroup();
    showToast(`Đã mở lại nhóm ${body.group.name} ✓`);
  } catch (err) {
    showToast(err.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function openMergeQuestion() {
  try {
    const q = await loginApi("/api/auth/merge", { method: "GET" });
    const into = q.into || { name: "", methods: [] };
    const ways = (acc) => (acc?.methods || []).map((m) => m.label).join(", ");
    const who = (acc) => `<strong>${escapeHtml(acc?.name || "chưa đặt tên")}</strong> (${escapeHtml(ways(acc))})`;
    const text = q.other
      ? `Bạn vừa đăng nhập bằng <strong>${escapeHtml(q.provider_label)}</strong>. ${escapeHtml(q.provider_label)} này đang là một tài khoản riêng: ${who(q.other)}. Máy này lại đang dùng tài khoản ${who(into)}. Hai tài khoản là cùng một người?`
      : `Bạn vừa đăng nhập bằng <strong>${escapeHtml(q.provider_label)}</strong> (${escapeHtml(q.name || "")}). Máy này đã dùng tài khoản ${who(into)}. Đây có phải cùng một người?`;
    document.getElementById("login-merge-text").innerHTML = text;
    document.getElementById("btn-login-merge-no").textContent = q.other ? "Không, giữ 2 tài khoản riêng" : "Không, tạo tài khoản mới";
    openModal("modal-login-merge");
  } catch (err) {
    showToast(err.message);
  }
}

async function answerMerge(accept) {
  try {
    const body = await loginApi("/api/auth/merge", { method: "POST", body: JSON.stringify({ accept }) });
    loginState.account = body.account || null;
    loginState.groups = Array.isArray(body.groups) ? body.groups : [];
    closeModal("modal-login-merge");
    // A "no" may be a shared phone: its groups stay with the other account.
    if (accept) await linkThisDevice();
    renderLoginUi();
    if (state.group) enterGroup().catch(() => {}); // host rights may have changed
    showToast(accept ? "Đã gộp làm một tài khoản ✓" : `Đã đăng nhập: ${loginState.account?.name || "tài khoản riêng"} ✓`);
    if (!state.group && restorableGroups().length) openGroupGate();
  } catch (err) {
    showToast(err.message);
  }
}

async function logoutLogin() {
  if (!confirm("Đăng xuất tài khoản trên máy này? Các nhóm trên máy vẫn còn như cũ.")) return;
  try {
    await loginApi("/api/auth/logout", { method: "POST" });
  } catch (_) {}
  loginState.account = null;
  loginState.groups = [];
  renderLoginUi();
  showToast("Đã đăng xuất");
  if (state.group) enterGroup().catch(() => {}); // host rights may need the login again
}

async function deleteLoginAccount() {
  const ok = confirm(
    "Xóa tài khoản đăng nhập? SmashPay xóa tên và mã tài khoản Zalo / Facebook / Google đã lưu. Nhóm, tên trong nhóm, tiền và trận đấu vẫn giữ nguyên; máy này vẫn ở trong các nhóm như cũ."
  );
  if (!ok) return;
  try {
    await loginApi("/api/account", { method: "DELETE" });
    loginState.account = null;
    loginState.groups = [];
    renderLoginUi();
    showToast("Đã xóa tài khoản đăng nhập");
    if (state.group) enterGroup().catch(() => {});
  } catch (err) {
    showToast(err.message);
  }
}

async function handleLoginReturn() {
  const flag = new URLSearchParams(location.search).get("dang-nhap");
  if (!flag) return;
  history.replaceState(null, "", loginReturnPath());
  if (flag === "ok" || flag === "them") {
    await linkThisDevice();
    showToast(flag === "them" ? "Đã thêm cách đăng nhập ✓" : `Đã đăng nhập ✓ ${loginState.account?.name || ""}`.trim());
    if (!state.group && restorableGroups().length) openGroupGate();
    if (state.group) enterGroup().catch(() => {}); // host rights may have changed
  } else if (flag === "gop") {
    openMergeQuestion();
  } else if (flag === "huy") {
    showToast("Bạn đã hủy đăng nhập.");
  } else if (flag === "het-han") {
    showToast("Lượt đăng nhập đã hết hạn. Bấm Đăng nhập lại nhé.");
  } else {
    showToast("Chưa đăng nhập được. Thử lại hoặc chọn cách khác nhé.");
  }
}

function loginGroupsHtml(groups) {
  return groups
    .map(
      (g) => `<div class="account-group-row">
        <span><strong>${escapeHtml(g.name)}</strong> <small class="muted">${g.role === "owner" ? "host" : "thành viên"}${
          g.member_name ? ` · ${escapeHtml(g.member_name)}` : ""
        }</small></span>
        <button type="button" class="btn btn-secondary btn-xs" data-login-enter="${Number(g.group_id)}">Mở lại</button>
      </div>`
    )
    .join("");
}

function renderGateLogin() {
  const box = document.getElementById("gate-login-box");
  if (!box) return;
  box.classList.toggle("hidden", !loginAvailable());
  if (!loginAvailable()) return;
  const acc = loginState.account;
  const groups = restorableGroups();
  if (!acc) {
    box.innerHTML = `${iconImg("key")}<span>Đổi máy? Đăng nhập để mở lại các nhóm của bạn.</span>
      <button type="button" class="btn btn-secondary btn-sm" data-open-login="gate">Đăng nhập</button>`;
    return;
  }
  box.innerHTML = `${iconImg("key")}<span>Đã đăng nhập: <strong>${escapeHtml(acc.name || "bạn")}</strong>${
    groups.length ? ` · ${groups.length} nhóm chưa mở trên máy này` : ""
  }</span>${groups.length ? `<div class="account-groups">${loginGroupsHtml(groups)}</div>` : ""}`;
}

function renderAccountCard() {
  const el = document.getElementById("account-card");
  if (!el) return;
  const show = loginAvailable() && Boolean(state.group);
  el.classList.toggle("hidden", !show);
  if (!show) return;
  const acc = loginState.account;
  const host = state.group.role === "owner" || state.group.host_needs_login;
  if (!acc) {
    el.innerHTML = `<div class="account-head">${iconImg("key", "ico-title")}<div>
        <h3>${host ? "Giữ quyền host khi đổi máy" : "Giữ tên và thành tích khi đổi máy"}</h3>
        <p class="muted small">${
          host
            ? "Đăng nhập 1 lần bằng Zalo, Facebook hoặc Google: đổi điện thoại vẫn là host, không cần mã chủ."
            : "Không bắt buộc, trả tiền vẫn như cũ. Đăng nhập thì máy mới nhận ra bạn ngay: giữ nhóm, tên, điểm và tích cầu."
        }</p></div></div>
      <button type="button" class="btn btn-primary btn-sm" data-open-login="account">Đăng nhập</button>`;
    return;
  }
  const have = new Set((acc.methods || []).map((m) => m.provider));
  const more = loginState.providers.some((p) => !have.has(p.id));
  const groups = restorableGroups();
  el.innerHTML = `<div class="account-head">${iconImg("key", "ico-title")}<div>
      <h3>Tài khoản: ${escapeHtml(acc.name || "bạn")}</h3>
      <p class="muted small">Đăng nhập bằng ${(acc.methods || []).map((m) => `<span class="account-method">${escapeHtml(m.label)}</span>`).join(" ")}</p>
    </div></div>
    ${groups.length ? `<p class="small" style="margin:8px 0 4px;">Nhóm của bạn chưa mở trên máy này:</p><div class="account-groups">${loginGroupsHtml(groups)}</div>` : ""}
    <div class="account-actions">
      ${more ? `<button type="button" class="btn btn-secondary btn-sm" data-open-login="add">+ Thêm cách đăng nhập</button>` : ""}
      <button type="button" class="btn btn-ghost btn-sm" data-login-logout>Đăng xuất</button>
      <button type="button" class="btn btn-ghost btn-sm account-delete" data-login-delete>Xóa tài khoản</button>
    </div>`;
}

function renderLoginOffer() {
  const el = document.getElementById("login-offer-stats");
  if (!el) return;
  const snoozed = Date.now() < Number(localStorage.getItem(LOGIN_OFFER_KEY) || 0);
  const show = loginAvailable() && Boolean(state.group) && !loginState.account && !snoozed;
  el.classList.toggle("hidden", !show);
  if (!show) return;
  el.innerHTML = `${iconImg("medal", "ico-lg")}<div class="login-offer-text">
      <strong>Đổi điện thoại vẫn giữ thành tích</strong>
      <p class="muted small">Điểm, tiến bộ và tích cầu tính theo tên của bạn trong nhóm. Đăng nhập để máy mới nhận ra bạn ngay. Không bắt buộc.</p>
    </div>
    <div class="login-offer-actions">
      <button type="button" class="btn btn-primary btn-sm" data-open-login="stats">Đăng nhập</button>
      <button type="button" class="btn btn-ghost btn-sm" data-login-offer-later>Để sau</button>
    </div>`;
}

function renderLoginUi() {
  document.getElementById("host-login-bar")?.classList.toggle("hidden", !(state.group && state.group.host_needs_login));
  renderAccountCard();
  renderLoginOffer();
  renderGateLogin();
}

function bindLoginEvents() {
  document.addEventListener("click", (e) => {
    const open = e.target.closest("[data-open-login]");
    if (open) {
      openLogin(open.dataset.openLogin);
      return;
    }
    const provider = e.target.closest("[data-login-provider]");
    if (provider) {
      startLogin(provider.dataset.loginProvider);
      return;
    }
    const merge = e.target.closest("[data-login-merge]");
    if (merge) {
      answerMerge(merge.dataset.loginMerge === "yes");
      return;
    }
    const enter = e.target.closest("[data-login-enter]");
    if (enter) {
      enterAccountGroup(enter.dataset.loginEnter, enter);
      return;
    }
    if (e.target.closest("[data-login-logout]")) {
      logoutLogin();
      return;
    }
    if (e.target.closest("[data-login-delete]")) {
      deleteLoginAccount();
      return;
    }
    if (e.target.closest("[data-login-offer-later]")) {
      localStorage.setItem(LOGIN_OFFER_KEY, String(Date.now() + LOGIN_OFFER_SNOOZE_MS));
      trackMonetizationEvent("login", "offer_later");
      renderLoginOffer();
      return;
    }
    if (e.target.closest("#btn-login-copy-link")) {
      copyGroupText(location.href, "Đã sao chép link. Dán vào Chrome / Safari rồi đăng nhập nhé.");
    }
  });
}

document.addEventListener("DOMContentLoaded", initApp);
