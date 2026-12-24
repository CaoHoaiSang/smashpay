// Dữ liệu của người chơi (22/12/2026, mockups DL1, DL2, DL4, DL5, DL7 the owner approved). Loaded
// only when one of these screens opens (openMyData in app.js) and uses app.js helpers. What was
// agreed to is written down by the server (api/consents.py); the words on DL1 / DL2 are the same
// ones data_rights.TEXTS keeps for CONSENT_VERSION, so change them together.
(() => {
  // The date on /dieu-khoan (seo_pages.LEGAL_UPDATED; test_data_rights.py keeps the two equal).
  const LEGAL_DATE = "25/12/2026";
  const D = { view: "", opts: {}, stack: [], doc: "", docs: {}, age: "", agree: false, guardianOk: false, guardian: "", busy: false, data: null, open: 0, ask: "", askText: "", naming: false, sent: {} };
  const body = () => document.getElementById("md-body");
  const day = (iso) => (iso ? iso.split("-").reverse().join("/") : "");
  const short = (iso) => day(iso).slice(0, 5);
  const chev = '<span class="sf-chev" aria-hidden="true">›</span>';
  const ico = (name, tone = "sf-mint") => `<span class="sf-ic ${tone}"><img src="/static/img/icons/${name}.svg" alt="" /></span>`;
  const row = (icon, title, sub, end = "", attrs = "", tone) =>
    attrs
      ? `<button type="button" class="sf-row sf-tap" ${attrs}>${icon ? ico(icon, tone) : ""}<span class="sf-lbl"><b>${title}</b>${sub ? `<small>${sub}</small>` : ""}</span>${end}</button>`
      : `<div class="sf-row">${icon ? ico(icon, tone) : ""}<span class="sf-lbl"><b>${title}</b>${sub ? `<small>${sub}</small>` : ""}</span>${end}</div>`;
  const PILLS = { phone: ["is-phone", "Chỉ ở máy"], kept: ["is-kept", "SmashPay lưu"], others: ["is-others", "Nhóm khác thấy"] };
  const pill = (who, text) => `<i class="gd-at ${PILLS[who][0]}">${PILLS[who][1]}</i>${text}`;
  const tick = (key, on, title, sub) =>
    `<label class="sf-row md-tick"><input type="checkbox" class="md-ck" data-md-tick="${key}" ${on ? "checked" : ""} /><span class="sf-lbl"><b>${title}</b><small>${sub}</small></span></label>`;
  const cta = (label, what, off) => `<button type="button" class="btn btn-primary md-cta" data-md="${what}" ${off ? "disabled" : ""}>${label}</button>`;
  const chip = (text, cls = "") => `<span class="hb-chip ${cls}">${text}</span>`;
  const post = (url, data) => api(url, { method: "POST", headers: { "X-Device-Key": signupDeviceKey() }, body: JSON.stringify(data || {}) });

  // ---------- DL1, DL2: hỏi tuổi và đồng ý ----------
  const PLACES = {
    create: { head: "Tạo nhóm", title: "Trước khi tạo nhóm" },
    join: { head: "Vào nhóm", title: "Trước khi vào nhóm" },
    signup: { head: "Ghi tên", title: "Trước khi ghi tên", who: "Người trong nhóm và người mở link này thấy" },
    tour: { head: "Đăng ký giải", title: "Trước khi đăng ký", who: "Ban tổ chức và người mở link giải thấy" },
    keo: { head: "Xin vào kèo", title: "Trước khi xin vào kèo", who: "Trưởng nhóm của kèo đó thấy" },
    settings: { head: "Dữ liệu của bạn", title: "SmashPay lưu gì về bạn" },
  };
  const place = () => PLACES[D.opts.place] || PLACES.settings;

  function drawConsent() {
    const p = place();
    const label = D.age === "child" ? "Tiếp tục" : escapeHtml(D.opts.label || "Lưu");
    head(p.head);
    body().innerHTML = `<h2 class="md-big">${p.title}</h2>
      <div class="sf-h">Bạn bao nhiêu tuổi?</div>
      <div class="md-two" role="radiogroup" aria-label="Bạn bao nhiêu tuổi?">
        ${[["adult", "Từ 16 tuổi"], ["child", "Dưới 16 tuổi"]].map(([k, label]) => `<button type="button" role="radio" class="md-op${D.age === k ? " is-on" : ""}" aria-checked="${D.age === k}" data-md-age="${k}">${label}</button>`).join("")}
      </div>
      <div class="sf-h">SmashPay lưu gì để chia tiền</div>
      <div class="sf-group">
        ${row("foryou", "Tên bạn trong nhóm", p.who || "Người trong nhóm thấy")}
        ${row("moneylog", "Buổi bạn đi, tiền bạn trả", "Người trong nhóm thấy")}
        ${row("bank", "Số tài khoản, nếu bạn nhận tiền", "Để vẽ mã QR cho người khác chuyển")}
        ${tick("agree", D.agree, "Tôi đồng ý cho SmashPay lưu các mục trên", "Chỉ để chia tiền. Rút lại lúc nào cũng được.")}
      </div>
      <div class="sf-h">Đọc trước nếu bạn muốn</div>
      <div class="sf-group">${legalRows(true)}</div>
      ${cta(label, "agree", !(D.age && D.agree) || D.busy)}
      <p class="gd-read">Bấm “${label}” là đồng ý Điều khoản.${D.opts.place === "settings" ? "" : " Thông báo, gợi ý, tủ đồ <b>đang tắt</b>, cần tới app mới hỏi."}</p>`;
  }

  const legalRows = (say) =>
    row("rulebook", "Điều khoản sử dụng", say ? "Miễn phí, không giữ tiền, không cá cược" : "", chev, 'data-md="terms"', "sf-sky") +
    row("shield", "Chính sách quyền riêng tư", say ? "Lưu gì, ai thấy, xoá thế nào" : "", chev, 'data-md="policy"', "sf-sky");

  // ---------- GD2: điều khoản, đọc ngay trong app ----------
  function drawTerms() {
    head("Điều khoản sử dụng", `Cập nhật ${LEGAL_DATE}`);
    const point = ([title, text], i) => `<div class="gd-pt"><i>${i + 1}</i><div><b>${title}</b><span>${text}</span></div></div>`;
    body().innerHTML = `<h2 class="md-big">5 điều cần nhớ</h2>
      ${[
        ["Dùng miễn phí", "Gói trả phí, nếu có, luôn báo giá trước và không tự trừ tiền."],
        ["SmashPay không giữ tiền", "Tiền chuyển thẳng giữa các bạn qua ngân hàng."],
        ["Số liệu do nhóm nhập", "Xem lại số tiền và tên người nhận trước khi chuyển."],
        ["Không cá cược", "Không dùng trận đấu, xếp hạng để ăn tiền."],
        ["Link mua hàng luôn có nhãn", "SmashPay có thể nhận hoa hồng, giá bạn trả không đổi."],
      ].map(point).join("")}
      <div class="sf-group">${row("rulebook", "Đọc bản đầy đủ", "", chev, 'data-md="terms-full"', "sf-sky")}</div>`;
  }

  const DOCS = { terms: ["Điều khoản sử dụng", "/dieu-khoan"], policy: ["Chính sách quyền riêng tư", "/quyen-rieng-tu"] };
  async function drawDoc() {
    const doc = D.doc;
    const [title, url] = DOCS[doc];
    head(title, `Cập nhật ${LEGAL_DATE}`);
    if (!D.docs[doc]) {
      body().innerHTML = `<p class="md-txt">Đang tải…</p>`;
      try {
        const res = await fetch(url);
        if (!res.ok) throw new Error();
        const main = new DOMParser().parseFromString(await res.text(), "text/html").querySelector("main");
        main.querySelectorAll("h1, script, style, nav").forEach((el) => el.remove());
        main.querySelectorAll("a[href]").forEach((a) => (a.target = "_blank"));
        D.docs[doc] = main.innerHTML;
      } catch (_) {
        if (D.view === "doc" && D.doc === doc) body().innerHTML = `<p class="md-txt">Chưa tải được. Kiểm tra mạng rồi thử lại nhé.</p>${cta("Thử lại", "doc-retry")}`;
        return;
      }
      if (D.view !== "doc" || D.doc !== doc) return;
    }
    body().innerHTML = `<div class="md-doc">${D.docs[doc]}</div>`;
  }

  // Terms and policy open on top of the screen that asked; ‹, the phone's Back and the swipe
  // from the edge return to it with everything typed there still in place.
  function deeper(view, doc = "") {
    D.stack.push({ view: D.view, doc: D.doc, top: body().scrollTop });
    pushLayer({ kind: "mdpage" });
    D.doc = doc;
    show(view);
  }

  function stepBack(fromHistory = false) {
    const last = D.stack.pop();
    if (!last) return;
    if (fromHistory !== true) dropLayer((l) => l.kind === "mdpage");
    D.doc = last.doc;
    show(last.view);
    body().scrollTop = last.top;
  }

  function drawGuardian() {
    head(place().head);
    body().innerHTML = `<h2 class="md-big">Nhờ ba mẹ bấm giúp nhé</h2><p class="md-txt">Bạn dưới 16 tuổi nên cần ba, mẹ hoặc người giám hộ đồng ý.</p>
      <div class="sf-h">Dành cho ba mẹ</div>
      <div class="sf-group">
        ${tick("guardianOk", D.guardianOk, "Tôi là ba, mẹ hoặc người giám hộ", "và đồng ý cho con dùng SmashPay để chia tiền sân")}
        <label class="sf-row md-field"><span class="sf-lbl"><b>Người đồng ý</b></span><input type="text" id="md-guardian" maxlength="60" autocomplete="off" placeholder="Tên ba hoặc mẹ" value="${escapeHtml(D.guardian)}" /></label>
      </div>
      <div class="sf-h">Máy của bạn dưới 16 tuổi thì tắt</div>
      <div class="sf-group">${row("picture", "Đăng Tin, ảnh đại diện thật", "")}${row("key", "Đăng nhập, hồ sơ công khai", "")}${row("gift", "Link mua hàng, quảng cáo", "")}</div>
      <p class="md-txt is-small">Chia tiền, xem buổi chơi, xếp hạng trong nhóm vẫn dùng như thường.</p>
      ${cta(D.opts.place === "settings" ? "Ba mẹ đồng ý" : `Ba mẹ đồng ý, ${place().head.toLowerCase()}`, "guardian", !guardianReady() || D.busy)}
      <button type="button" class="md-gho" data-md="later">Để sau</button>`;
  }
  const guardianReady = () => D.guardianOk && D.guardian.trim().length >= 2;

  async function saveAnswer() {
    if (D.busy) return;
    D.busy = true;
    draw();
    try {
      const seen = await post("/api/my-data/consent", { age: D.age, agree: D.agree, guardian_ok: D.guardianOk, guardian: D.guardian.trim(), place: D.opts.place || "settings", terms: LEGAL_DATE });
      const wasLoggedIn = seen.age === "child" && loginState.account;
      saveConsent(seen);
      if (wasLoggedIn) logoutLogin(true);
      const done = D.opts.done;
      D.opts.done = null;
      D.busy = false;
      if (D.opts.from === "data") return show("data", { fresh: true });
      closeModal("modal-mydata");
      if (done) done(true);
    } catch (err) {
      D.busy = false;
      draw();
      showToast(err.message);
    }
  }

  // ---------- dữ liệu ----------
  async function load() {
    D.data = await loadMyData(true);
    return D.data;
  }

  // ---------- DL4: nhóm đang lưu gì về bạn ----------
  function drawAbout() {
    const m = D.data?.me;
    head(m ? `Bạn là ${escapeHtml(m.name)}` : "Bạn là ai");
    if (!m) return void (body().innerHTML = `<p class="md-txt">Đang tải…</p>`);
    const asked = (kind) => (D.data.wishes || []).some((w) => w.kind === kind);
    const act = (label, what, cls = "") => `<button type="button" class="btn btn-secondary btn-xs ${cls}" data-md="${what}">${label}</button>`;
    const bankName = m.bank ? (BANKS.find((b) => b.code === m.bank.bank_id)?.label || m.bank.bank_id).replace(/ \(.*\)$/, "") : "";
    body().innerHTML = `<h2 class="md-big">Nhóm đang lưu gì về bạn</h2><p class="md-txt">Người trong nhóm đã ghi giúp trước khi bạn vào. Xem lại một chút nhé.</p>
      <div class="sf-group">
        ${
          D.naming
            ? `<form class="sf-row md-field" data-md-name><input type="text" id="md-name" maxlength="80" autocomplete="off" aria-label="Tên của bạn" value="${escapeHtml(m.name)}" /><button type="submit" class="btn btn-primary btn-xs">Lưu</button></form>`
            : row("foryou", `Tên: ${escapeHtml(m.name)}`, asked("name") ? "Đã gửi Trưởng nhóm" : `Ghi ngày ${short(m.name_at)}`, asked("name") ? chip("Chờ duyệt", "is-warn") : act("Sửa", "rename"))
        }
        ${m.bank ? row("bank", `${escapeHtml(bankName)} ••${escapeHtml(m.bank.last4)}`, asked("bank") ? "Đã nhờ Trưởng nhóm xoá" : `${escapeHtml(m.bank.by)} ghi ngày ${short(m.bank.at)}`, asked("bank") ? chip("Chờ duyệt", "is-warn") : act("Xoá", "bank", "md-red")) : ""}
        ${row("calendar", `${m.sessions} buổi chơi`, "Phần tiền của bạn trong từng buổi", chev, 'data-md="sessions"')}
        ${row("cup", `${m.matches} trận đấu`, "Điểm và thứ hạng trong nhóm", chev, 'data-md="matches"')}
      </div>
      ${m.bank ? `<p class="md-txt is-small">Xoá số tài khoản thì nhóm không chuyển tiền cho bạn bằng mã QR được nữa.</p>` : ""}
      ${cta("Đúng rồi", "about-ok")}
      <button type="button" class="md-gho" data-md="not-me">Đây không phải tôi</button>`;
  }

  // ---------- DL5: dữ liệu của bạn ----------
  function requestHtml(r) {
    const open = D.open === r.id;
    const st = r.status === "done" ? ["Đã trả lời", ""] : r.status === "more" ? ["Cần thêm giờ", "is-warn"] : ["Đang xem", "is-warn"];
    const sub = r.status === "done" ? `Gửi ${short(r.at)} · trả lời ${short(r.answered_at)}` : `Gửi ${short(r.at)} · SmashPay ${r.status === "more" ? "làm xong" : "trả lời"} trước ${short(r.until)}`;
    return `<button type="button" class="sf-row sf-tap" data-md-req="${r.id}" aria-expanded="${open}">${ico("clock")}<span class="sf-lbl"><b>${escapeHtml(r.text.length > 40 ? `${r.text.slice(0, 39)}…` : r.text)}</b><small>${sub}</small></span>${chip(...st)}</button>
      ${open ? `<div class="md-thread"><p>${escapeHtml(r.text)}</p>${r.more_reason ? `<p class="is-team"><b>SmashPay cần thêm giờ</b>${escapeHtml(r.more_reason)}</p>` : ""}${r.reply ? `<p class="is-team"><b>SmashPay trả lời</b>${escapeHtml(r.reply)}</p>` : ""}</div>` : ""}`;
  }

  function drawData() {
    const d = D.data;
    head("Dữ liệu của bạn", !loginState.account ? "Máy này, chưa đăng nhập" : state.group ? `Nhóm ${state.group.name}` : "Tài khoản của bạn");
    if (!d) return void (body().innerHTML = `<p class="md-txt">Đang tải…</p>`);
    const c = d.consent;
    const asked = (kind) => (d.wishes || []).some((w) => w.kind === kind);
    const wait = chip("Chờ duyệt", "is-warn");
    const picks = options();
    const names = (state.members || []).filter((m) => m.is_active !== 0);
    const me = getMe();
    body().innerHTML = `<div class="sf-h">Cần có để dùng nhóm</div>
      <div class="sf-group">
        ${
          c.given
            ? row("moneylog", "Lưu tên và tiền", `${c.age === "child" ? `${escapeHtml(c.guardian)} đồng ý` : "Đồng ý"} ${day(c.at)}`, chip("Đang dùng"), 'data-md="core"')
            : row("moneylog", "Lưu tên và tiền", "Máy này chưa được hỏi", chip("Chưa hỏi", "is-warn"), 'data-md="ask-core"')
        }
      </div>
      <div class="sf-h gd-h">Bạn tự chọn ${picks.some((o) => o.on) ? `<button type="button" data-md="all-off">Tắt hết</button>` : ""}</div>
      <div class="sf-group">
        ${picks.map((o) => `<label class="sf-row">${ico(o.icon, o.tone)}<span class="sf-lbl"><b>${o.label}</b><small>${o.sub}</small></span><input type="checkbox" class="sf-switch" data-md-opt="${o.key}" ${o.on ? "checked" : ""} ${o.locked ? "disabled" : ""} aria-label="${o.label}" /></label>`).join("")}
      </div>
      <div class="gd-key"><span>${pill("phone", "không gửi đi đâu")}</span><span>${pill("kept", "chỉ bạn thấy")}</span></div>
      ${loginAvailable() && !loginState.account && !isChildPhone() ? `<div class="sf-group"><div class="sf-row">${ico("key", "sf-sky")}<span class="sf-lbl"><b>Đăng nhập thì có thêm</b><small>Tủ đồ, trình độ đi theo bạn</small></span><button type="button" class="btn btn-secondary btn-xs" data-md="login">Đăng nhập</button></div></div>` : ""}
      <div class="sf-h">Điện thoại sẽ hỏi bạn</div>
      <div class="sf-group">${row("scan", "Camera", isChildPhone() ? "Khi bạn quét mã" : "Khi bạn quét mã, chụp Tin", "", "", "sf-lilac")}${row("sound", "Micro", "Khi bạn bật đọc điểm", "", "", "sf-lilac")}</div>
      <div class="sf-h">Đọc lại</div>
      <div class="sf-group">${legalRows(false)}</div>
      <div class="sf-h">Làm gì với dữ liệu của bạn</div>
      <div class="sf-group">
        ${
          state.group && !me
            ? `<label class="sf-row md-field"><span class="sf-lbl"><b>Bạn là ai trong nhóm?</b></span><select data-md-me><option value="">Chọn tên</option>${names.map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`).join("")}</select></label>`
            : ""
        }
        ${
          me
            ? row("copy", "Tải bản sao dữ liệu của tôi", "Tên, buổi chơi, tiền, trận đấu, tủ đồ", chev, 'data-md="copy"') +
              (d.me?.bank ? row("bank", "Xoá số tài khoản của tôi", asked("bank") ? "Đã gửi Trưởng nhóm" : d.me.verified ? "Khỏi mọi nhóm bạn giữ tên" : "Trưởng nhóm duyệt rồi xoá", asked("bank") ? wait : chev, asked("bank") ? "" : 'data-md="bank"') : "") +
              row("apart", "Xoá tôi khỏi nhóm này", asked("gone") ? "Đã gửi Trưởng nhóm" : "Buổi cũ ghi “Thành viên đã rời” thay tên bạn", asked("gone") ? wait : chev, asked("gone") ? "" : 'data-md="leave"')
            : ""
        }
        ${row("send", "Gửi yêu cầu khác", "Xem, sửa, xoá, phản đối", chev, 'data-md="request"')}
      </div>
      ${d.requests.length ? `<div class="sf-group">${d.requests.map(requestHtml).join("")}</div>` : ""}
      ${me ? `<div class="hb-safe"><img src="/static/img/icons/shield.svg" alt="" /><span>Còn nợ hoặc còn quỹ thì xong khoản đó mới xoá tên được, để người khác không mất sổ.</span></div>` : ""}`;
  }

  // ---------- GD4: mọi thứ tự chọn, một chỗ ----------
  // Every switch goes through the same function the feature's own button uses, so the two places
  // can never disagree. Things that need a login are not listed for a guest (GD5).
  function options() {
    const list = [];
    const t = taste();
    if (notifyAvailable() && notifyRows().length) {
      const blocked = pushSupport() === "ios-install" || notifyBlocked();
      list.push({ key: "push", icon: "bell", label: "Thông báo", sub: blocked ? notifyStatusLine() : pill("kept", "Đến lượt, quỹ"), on: notifyRows().some((r) => r.on), locked: blocked });
    }
    if (t) list.push({ key: "taste", icon: "foryou", tone: "sf-pink", label: "Gợi ý theo lối đánh", sub: pill(tasteLink().key ? "kept" : "phone", "Vợt, cước hợp bạn"), on: Boolean(t.profile()) && !t.isOff() });
    list.push({ key: "body", icon: "shield", tone: "sf-warn", label: "Theo dõi cơ thể", sub: pill("phone", "Hỏi 1 câu sau buổi"), on: bodyData().on === true });
    if (loginState.account) {
      const n = gearData().items.length;
      list.push({ key: "gear", icon: "racket", tone: "sf-sky", label: "Tủ đồ đi theo tài khoản", sub: pill("kept", n ? `${n} món` : "Chưa có món nào"), on: Boolean(gearData().key) });
      const p = passportState.mine;
      if (p && p.enabled !== false) list.push({ key: "level", icon: "medal", tone: "sf-warn", label: "Gửi trình độ khi ghi tên", sub: p.label ? pill("others", "Nơi bạn ghi tên") : "Chơi thêm vài trận mới có trình", on: Boolean(p.share), locked: !p.label && !p.share });
    }
    return list;
  }

  const SWITCH = {
    push: (on) => {
      if (on && !getMe()) return void showToast("Chọn tên của bạn trước nhé.");
      return notifyToggle("all", on);
    },
    taste: async (on) => {
      if (!on) {
        taste()?.setOff(true);
        await tasteChanged();
        return void showToast("Đã xoá lối đánh và thôi gợi ý");
      }
      taste()?.setOff(false);
      refreshTaste();
      closeModal("modal-mydata");
      switchTab("discover");
      setDiscoverSub("tuvan");
      showToast("Chọn lối đánh ở thẻ “Hợp với bạn” để app nhớ giúp");
    },
    body: (on) => (on || confirm(BODY_OFF_ASK) ? switchBody(on) : false),
    gear: async (on) => {
      if (on) return keepGearInAccount();
      await takeGearOffAccount();
      showToast("Đã xoá tủ đồ khỏi tài khoản\nĐồ trên máy này vẫn còn");
    },
    level: (on) => setPassportShare(on),
  };

  async function flip(key, on) {
    try {
      await SWITCH[key](on);
    } catch (err) {
      showToast(err.message);
    }
    if (D.view === "data" && D.data) await refresh().catch(() => draw());
  }

  async function allOff() {
    const on = options().filter((o) => o.on);
    const diary = on.some((o) => o.key === "body") ? "\n\nNhật ký cơ thể và lối đánh đã lưu sẽ bị xoá." : on.some((o) => o.key === "taste") ? "\n\nLối đánh đã lưu sẽ bị xoá." : "";
    if (!confirm(`Tắt hết ${on.length} mục?${diary} Chia tiền vẫn dùng như thường.`)) return;
    try {
      for (const { key } of on) {
        if (key === "body") setBodyOn(false, true);
        else await SWITCH[key](false);
      }
      showToast("Đã tắt hết các mục tự chọn", "ok");
    } catch (err) {
      showToast(err.message);
    }
    if (D.view === "data" && D.data) await refresh().catch(() => draw());
  }

  // ---------- gửi yêu cầu khác ----------
  const KINDS = [["view", "Xem"], ["fix", "Sửa"], ["erase", "Xoá"], ["object", "Phản đối"]];
  function drawAsk() {
    head("Gửi yêu cầu", "Dữ liệu của bạn");
    body().innerHTML = `<div class="sf-h">Bạn muốn</div>
      <div class="md-chips" role="radiogroup" aria-label="Bạn muốn">${KINDS.map(([k, label]) => `<button type="button" role="radio" class="pick-chip${D.ask === k ? " active" : ""}" aria-checked="${D.ask === k}" data-md-kind="${k}">${label}</button>`).join("")}</div>
      <div class="sf-h">Nói rõ giúp SmashPay</div>
      <textarea id="md-text" class="md-text" rows="5" maxlength="1000" placeholder="Ví dụ: xoá ảnh cũ của mình ở nhóm kia">${escapeHtml(D.askText)}</textarea>
      <div class="hb-safe"><img src="/static/img/icons/shield.svg" alt="" /><span>Chỉ người làm SmashPay đọc${state.group ? ", kèm số nhóm và tên bạn đang chọn" : ""}. Trả lời trong 2 ngày làm việc, ngay ở trang này và ở chuông.</span></div>
      ${cta("Gửi yêu cầu", "send", D.busy)}`;
  }

  // ---------- khung ----------
  function head(title, sub = "") {
    document.getElementById("md-title").textContent = title;
    const el = document.getElementById("md-sub");
    el.textContent = sub;
    el.classList.toggle("hidden", !sub);
  }
  const VIEWS = { consent: drawConsent, guardian: drawGuardian, about: drawAbout, data: drawData, ask: drawAsk, terms: drawTerms, doc: drawDoc };
  function draw() {
    VIEWS[D.view]?.();
  }

  async function show(view, more = {}) {
    D.view = view;
    if (more.fresh) D.data = null;
    draw();
    body().scrollTop = 0;
    if ((view === "data" || view === "about") && !D.data) {
      try {
        await load();
      } catch (err) {
        body().innerHTML = `<p class="md-txt">${escapeHtml(err.message || "Chưa tải được.")}</p>${cta("Thử lại", "retry")}`;
        return;
      }
      if (D.view === view) draw();
      if (view === "data" && loginState.account) loadPassport().then(() => D.view === "data" && draw()).catch(() => {});
    }
  }

  function open(view, opts = {}) {
    while (D.stack.length) {
      D.stack.pop();
      dropLayer((l) => l.kind === "mdpage");
    }
    Object.assign(D, { opts, age: "", agree: false, guardianOk: false, guardian: "", busy: false, data: null, open: opts.request || 0, naming: false });
    if (opts.keepAge && consentSaved()?.age) D.age = consentSaved().age;
    show(view);
  }

  function back() {
    if (D.stack.length) return stepBack();
    if (D.view === "guardian") return show("consent");
    if (D.view === "ask") return show("data");
    if (D.view === "consent" && D.opts.from === "data") return show("data", { fresh: true });
    closeModal("modal-mydata");
  }

  async function run(btn, work) {
    if (D.busy) return;
    D.busy = true;
    if (btn) btn.disabled = true;
    try {
      await work();
    } catch (err) {
      showToast(err.message);
    } finally {
      D.busy = false;
      if (btn) btn.disabled = false;
    }
  }

  const refresh = async () => {
    await load();
    draw();
  };
  const told = (res, done) => showToast(res.asked ? "Đã gửi Trưởng nhóm. Duyệt xong là đổi ngay." : done, "ok");

  function removeBank(btn) {
    const verified = D.data?.me?.verified;
    const ask = `Xoá số tài khoản của bạn${verified ? " khỏi mọi nhóm bạn giữ tên" : ""}?\n\nNhóm sẽ không chuyển tiền cho bạn bằng mã QR được nữa.${verified || state.group?.is_leader ? "" : "\n\nMáy này chưa đăng nhập nên Trưởng nhóm sẽ duyệt trước khi xoá."}`;
    if (!confirm(ask)) return;
    run(btn, async () => {
      const res = await post("/api/my-data/bank/remove", { member_id: getMe() });
      told(res, res.kept?.length ? `Đã xoá ở ${res.groups} nhóm. Còn lại: ${res.kept.join("; ")}` : "Đã xoá số tài khoản của bạn");
      await loadMembers().catch(() => {});
      await refresh();
    });
  }

  function leave(btn) {
    const name = D.data?.me?.name || "bạn";
    if (!confirm(`Xoá ${name} khỏi nhóm ${state.group.name}?\n\nBuổi cũ và số tiền giữ nguyên, tên bạn đổi thành “Thành viên đã rời”. Không lấy lại được.`)) return;
    run(btn, async () => {
      const res = await post("/api/my-data/leave", { member_id: getMe() });
      told(res, "Đã xoá tên bạn khỏi nhóm");
      if (res.done) {
        setMe(0);
        await loadMembers().catch(() => {});
        if (state.current) await loadSessionQuietly(state.current.session.id).catch(() => {});
      }
      await refresh();
    });
  }

  async function copy(btn) {
    await run(btn, async () => {
      const res = await fetch(`/api/my-data/export.csv?member_id=${getMe()}`, { headers: { ...authHeaders(), "X-Device-Key": signupDeviceKey() } });
      if (!res.ok) throw new Error(errorDetail(await res.json().catch(() => ({})), "Chưa tải được bản sao."));
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await res.blob());
      link.download = "du-lieu-cua-toi.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 4000);
      showToast("Đã tải bản sao. Mở bằng Excel hoặc Google Sheets", "ok");
    });
  }

  function coreSheet() {
    const child = D.data?.consent?.age === "child";
    openGroupedSheet("Lưu tên và tiền để chia tiền", [
      [
        { label: "Đọc chính sách", icon: "shield", run: () => deeper("doc", "policy") },
        { label: "Đổi tuổi đã chọn", sub: child ? "Đang chọn: dưới 16 tuổi" : "Đang chọn: từ 16 tuổi", icon: "sprout", run: () => openMyData("consent", { place: "settings", from: "data", label: "Lưu", keepAge: true }) },
      ],
      [{ label: "Rút lại đồng ý", sub: "Máy này ra khỏi các nhóm", icon: "apart", danger: true, chev: false, run: withdraw }],
    ]);
  }

  async function withdraw() {
    const groups = getSavedGroups().filter((g) => !g.gone);
    if (!confirm(`Rút lại đồng ý?\n\nMáy này sẽ ra khỏi ${groups.length} nhóm và không dùng được nhóm nào nữa. Tên và tiền của bạn trong sổ cũ của nhóm vẫn còn: muốn xoá thì bấm “Xoá tôi khỏi nhóm này” trước.`)) return;
    // The group on the screen goes last: until then the phone can still say what went wrong.
    for (const g of [...groups].sort((a, b) => (a.token === groupToken()) - (b.token === groupToken()))) {
      if (!(await leaveOnServer(g.token, g.token === groupToken(), g.name || "nhóm"))) return;
      localStorage.setItem(SAVED_GROUPS_KEY, JSON.stringify(getSavedGroups().filter((x) => x.token !== g.token)));
    }
    try {
      saveConsent(await post("/api/my-data/withdraw"));
    } catch (err) {
      return showToast(err.message);
    }
    closeModal("modal-mydata");
    dropGroupAccess();
    showToast("Đã rút lại đồng ý. Máy này không còn ở nhóm nào", "ok");
  }

  const ACT = {
    back,
    retry: () => show(D.view, { fresh: true }),
    later: () => closeModal("modal-mydata"),
    agree: () => (D.age === "child" ? show("guardian") : saveAnswer()),
    guardian: saveAnswer,
    core: coreSheet,
    terms: () => deeper("terms"),
    "terms-full": () => deeper("doc", "terms"),
    policy: () => deeper("doc", "policy"),
    "doc-retry": () => draw(),
    "all-off": allOff,
    login: () => {
      closeModal("modal-mydata");
      openLogin("gear");
    },
    "ask-core": () => openMyData("consent", { place: "settings", from: "data", label: "Lưu" }),
    copy,
    bank: removeBank,
    leave,
    request: () => {
      Object.assign(D, { ask: "", askText: "" });
      show("ask");
    },
    rename: () => {
      D.naming = true;
      draw();
      document.getElementById("md-name")?.focus();
    },
    sessions: () => {
      closeModal("modal-mydata");
      switchTab("history");
    },
    matches: () => openPlayerProfile(getMe()),
    "about-ok": () => closeModal("modal-mydata"),
    "not-me": () => {
      closeModal("modal-mydata");
      if (myClaim() && claimIsMine(getMe())) return void claimRelease();
      setMe(0);
      showToast("Đã bỏ chọn tên này trên máy bạn");
    },
    send: (btn) => {
      if (!D.ask) return showToast("Chọn bạn muốn xem, sửa, xoá hay phản đối nhé.");
      run(btn, async () => {
        const res = await post("/api/my-data/requests", { kind: D.ask, text: D.askText, member_id: getMe() || null });
        D.askText = "";
        if (D.data) D.data.requests = res.requests;
        myDataState.data = D.data;
        showToast("Đã gửi. SmashPay trả lời trong 2 ngày làm việc", "ok");
        show("data");
      });
    },
  };

  const root = document.getElementById("modal-mydata");
  root.addEventListener("click", (e) => {
    // the policy and the terms name each other: stay inside the app
    const link = e.target.closest(".md-doc a[href]");
    const to = link && Object.keys(DOCS).find((k) => link.getAttribute("href").split("#")[0] === DOCS[k][1]);
    if (to) {
      e.preventDefault();
      return deeper("doc", to);
    }
    const btn = e.target.closest("[data-md]");
    if (btn) return void ACT[btn.dataset.md]?.(btn);
    const age = e.target.closest("[data-md-age]");
    if (age) {
      D.age = age.dataset.mdAge;
      return draw();
    }
    const kind = e.target.closest("[data-md-kind]");
    if (kind) {
      D.ask = kind.dataset.mdKind;
      return draw();
    }
    const req = e.target.closest("[data-md-req]");
    if (req) {
      const id = Number(req.dataset.mdReq);
      D.open = D.open === id ? 0 : id;
      const r = D.data.requests.find((x) => x.id === id);
      if (r?.unread) {
        r.unread = false;
        post(`/api/my-data/requests/${id}/read`).then(() => loadMyData(true)).then(renderBellBadge).catch(() => {});
      }
      draw();
    }
  });
  root.addEventListener("input", (e) => {
    if (e.target.id === "md-text") D.askText = e.target.value;
    if (e.target.id === "md-guardian") {
      D.guardian = e.target.value;
      root.querySelector('[data-md="guardian"]').disabled = !guardianReady();
    }
  });
  root.addEventListener("change", (e) => {
    const t = e.target;
    if (t.dataset.mdTick) {
      D[t.dataset.mdTick] = t.checked;
      const btn = root.querySelector(".md-cta");
      if (btn) btn.disabled = D.view === "guardian" ? !guardianReady() : !(D.age && D.agree);
    } else if (t.dataset.mdMe !== undefined && t.value) {
      setMe(Number(t.value), true);
      refresh().catch((err) => showToast(err.message));
    } else if (t.dataset.mdOpt) {
      flip(t.dataset.mdOpt, t.checked);
    }
  });
  root.addEventListener("submit", (e) => {
    if (!e.target.matches("[data-md-name]")) return;
    e.preventDefault();
    const name = document.getElementById("md-name").value.trim();
    if (!name) return;
    run(e.target.querySelector("button"), async () => {
      const res = await post("/api/my-data/name", { member_id: getMe(), name });
      D.naming = false;
      told(res, "Đã sửa tên của bạn");
      await loadMembers().catch(() => {});
      await refresh();
    });
  });

  window.SmashData = { open, deeper: () => D.stack.length > 0, stepBack };
})();
