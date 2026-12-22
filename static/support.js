// Hỏi Bông — the support chat (22/12/2026, mockups TC1–TC6 the owner approved). Loaded only when
// opened (openSupport in app.js) and uses app.js helpers. Bông answers with ready texts from
// GET /api/support (support.py + the owner's own) and matches what is typed right here on the
// phone: nothing is sent to anybody before "Gửi". Server: api/routes_support.py.
(() => {
  // ---------- matching (pure, tested by test_support.js) ----------
  const STOP = new Set(
    ("la thi ma o co khong duoc cho cua minh toi tui ban em anh chi nao gi sao the lam bi va hay hoac voi nay do kia roi di nhe nha a u ha ho " +
      "tai vi de ra vao mot cac nhung len xuong khi luc con ko k dc đc hong hok vay z j oi giup cach nhu")
      .split(" ")
  );

  function norm(text) {
    return String(text || "")
      .replace(/[đĐ]/g, "d")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/\bstk\b/g, "so tai khoan")
      .replace(/\btk\b/g, "tai khoan")
      .replace(/\bck\b/g, "chuyen khoan")
      .replace(/\bsdt\b/g, "so dien thoai")
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  }

  // Vietnamese words are mostly two syllables, so a pair of neighbours says more than either alone.
  function grams(text) {
    const all = norm(text).split(" ").filter(Boolean);
    const keep = all.filter((w) => !STOP.has(w) && (w.length > 1 || /\d/.test(w)));
    const out = new Set(keep);
    for (let i = 0; i + 1 < all.length; i++) if (!(STOP.has(all[i]) && STOP.has(all[i + 1]))) out.add(`${all[i]}_${all[i + 1]}`);
    return out;
  }

  function buildIndex(answers) {
    const docs = [];
    const seen = new Map();
    answers.forEach((a) => {
      const mine = new Set();
      [a.q, ...(a.also || [])].forEach((phrase) => {
        const g = grams(phrase);
        docs.push({ a, g });
        g.forEach((w) => mine.add(w));
      });
      mine.forEach((w) => seen.set(w, (seen.get(w) || 0) + 1));
    });
    const weight = (w) => Math.log(1 + (answers.length + 1) / (0.5 + (seen.get(w) || 0))) * (w.includes("_") ? 1.25 : 1);
    docs.forEach((d) => (d.len = Math.sqrt([...d.g].reduce((n, w) => n + weight(w) ** 2, 0)) || 1));
    return { docs, weight, seen };
  }

  // sure: one answer clearly fits. maybe: up to three to choose from. Neither: Bông says so.
  function find(index, text) {
    const g = grams(text);
    const known = [...g].filter((w) => index.seen.has(w));
    if (!known.length) return { sure: null, maybe: [] };
    // words Bông has never heard count against a match, but less than words that point elsewhere
    const len = Math.sqrt([...g].reduce((n, w) => n + (index.weight(w) * (index.seen.has(w) ? 1 : 0.45)) ** 2, 0)) || 1;
    const best = new Map();
    index.docs.forEach((d) => {
      let dot = 0;
      known.forEach((w) => {
        if (d.g.has(w)) dot += index.weight(w) ** 2;
      });
      const score = dot / (len * d.len);
      if (score > (best.get(d.a)?.score || 0)) best.set(d.a, { a: d.a, score });
    });
    const list = [...best.values()].sort((x, y) => y.score - x.score);
    const [one, two] = list;
    const sure = one && one.score >= 0.5 && (!two || one.score - two.score >= 0.1) ? one.a : null;
    return { sure, maybe: list.filter((x) => x.score >= 0.2 && x.score >= one.score * 0.45).slice(0, 3).map((x) => x.a), score: one ? one.score : 0 };
  }

  // Not a how-to question: somebody was cheated, or the app itself is broken.
  function intent(text) {
    const t = ` ${norm(text)} `;
    if (/ (lua dao|bi lua|lua tien|lua ga|gia mao) /.test(t)) return "scam";
    if (/ (bi loi|bao loi|loi app|app loi|quay hoai|quay mai|dung hinh|bi treo|bi do|bam khong an|khong bam duoc gi|trang trang|man hinh trang|khong vao duoc app|bi van) /.test(t)) return "bug";
    if (/ (gop y|de xuat|nen them|them tinh nang) /.test(t)) return "idea";
    return "";
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { norm, grams, buildIndex, find, intent };
    return;
  }

  // ---------- the chat ----------
  const IMG = "/static/img/bong/";
  const S = { data: null, index: null, log: [], draft: null, wait: "", asked: "", ticket: 0, view: "home", busy: false, error: "" };
  const body = () => document.getElementById("hb-body");
  const input = () => document.getElementById("hb-input");
  const calm = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const reduce = (s, n) => (s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s);

  // What the button under an answer opens. Anything about a group is left out without one.
  const evening = (then) => {
    if (!state.current) return switchTab("sessions");
    openSession(state.current.session.id).then(() => then && then());
  };
  const GO = {
    collect: () => evening(scrollToSettlements),
    cost: () => evening(),
    people: () => goToGroupCard("members-list"),
    prices: () => openPriceBook(),
    signup: () => openSignupCreate(),
    scan: () => openScanner("support"),
    invite: () => openShareSheet(),
    roles: () => groupSetup(() => openGroupSubpage("roles")),
    setup: () => groupSetup(),
    fund: () => goToGroupCard("fund-card"),
    stock: () => goToGroupCard("shuttle-card"),
    autopay: () => goToGroupCard("autopay-card"),
    notify: () => openNotifyPage("setup"),
    ranking: () => switchTab("scoreboard"),
    me: () => openTopMe(),
    install: () => openInstallSheet("support"),
    privacy: () => window.open("/quyen-rieng-tu", "_blank", "noopener"),
  };
  const NO_GROUP_GO = new Set(["privacy", "install", "scan"]);
  function groupSetup(then) {
    switchTab("members");
    setGroupSub("setup");
    if (then) then();
  }
  const canGo = (key) => {
    if (!GO[key] || (!state.group && !NO_GROUP_GO.has(key))) return false;
    if (key === "install") return ["prompt", "ios-safari", "inapp"].includes(installPlatform()) && !installedElsewhere();
    if (key === "roles") return state.group.role === "owner";
    return true;
  };

  function myName() {
    const m = state.group ? state.members.find((x) => Number(x.id) === Number(getMe())) : null;
    return m ? m.name : "";
  }
  const toName = (before, after) => (myName() ? `${before} ${escapeHtml(myName())}${after}` : `${before}${after}`);

  function night() {
    const h = new Date(Date.now() + 7 * 3600 * 1000).getUTCHours();
    return h >= 22 || h < 6;
  }

  // **bold** and line breaks, everything else as plain text
  const rich = (text) => escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");

  const say = (html, face = "chao") => S.log.push({ who: "bong", html, face });
  const me = (text) => S.log.push({ who: "me", text });
  const pills = (...items) => S.log.push({ who: "pills", items: items.filter(Boolean) });
  const rows = (items) => S.log.push({ who: "rows", items });

  function rowHtml(r) {
    return `<button type="button" class="sf-row sf-tap" data-hb="${r.act}"${r.id != null ? ` data-id="${escapeHtml(String(r.id))}"` : ""}>${
      r.icon ? `<span class="sf-ic sf-mint"><img src="/static/img/icons/${r.icon}.svg" alt="" /></span>` : ""
    }<span class="sf-lbl"><b>${escapeHtml(r.label)}</b>${r.sub ? `<small>${escapeHtml(r.sub)}</small>` : ""}</span>${r.chip || `<span class="sf-chev" aria-hidden="true">›</span>`}</button>`;
  }

  const pillHtml = (p) =>
    `<button type="button" class="btn btn-sm ${p.pri ? "btn-primary" : "btn-secondary"}" data-hb="${p.act}"${p.id != null ? ` data-id="${escapeHtml(String(p.id))}"` : ""}>${escapeHtml(p.label)}</button>`;

  function itemHtml(it) {
    if (it.who === "me") return `<div class="hb-b is-me">${escapeHtml(it.text).replace(/\n/g, "<br>")}</div>`;
    if (it.who === "bong")
      return `<div class="hb-m"><img class="hb-face" src="${IMG}mat-${it.face}.svg" alt="" /><div class="hb-b">${it.html}</div></div>`;
    if (it.who === "team")
      return `<div class="hb-m"><span class="hb-face hb-team" aria-hidden="true">SP</span><div class="hb-b is-team"><small>Người làm SmashPay</small>${escapeHtml(it.text).replace(/\n/g, "<br>")}</div></div>`;
    if (it.who === "big") return `<div class="hb-m is-big"><img src="${IMG}${it.pose}.svg" alt="" /><div class="hb-b">${it.html}</div></div>`;
    if (it.who === "pills") return `<div class="hb-pills">${it.items.map(pillHtml).join("")}</div>`;
    if (it.who === "rows") return `<div class="sf-group hb-rows">${it.items.map(rowHtml).join("")}</div>`;
    if (it.who === "note") return `<p class="hb-note">${escapeHtml(it.text)}</p>`;
    if (it.who === "warn")
      return `<div class="hb-warn"><b>Nghi bị lừa?</b> Đừng chuyển thêm. Gọi ngay cho ngân hàng của bạn, rồi báo cho SmashPay xem nhóm đó.<div><button type="button" class="btn btn-sm btn-secondary hb-danger" data-hb="scam">Báo nhóm lừa đảo</button></div></div>`;
    return it.html || "";
  }

  const SEND = { ask: "Gửi câu hỏi", bug: "Gửi báo lỗi", idea: "Gửi góp ý", complaint: "Gửi khiếu nại", scam: "Gửi báo cáo" };
  const KIND = { ask: "Câu hỏi", bug: "Báo lỗi", idea: "Góp ý", complaint: "Khiếu nại", scam: "Báo lừa đảo" };

  // TC4: everything that will be sent, before it is sent.
  function formHtml() {
    const d = S.draft;
    if (!d || !d.text) return "";
    const who = state.group ? (myName() ? `Kèm tên ${escapeHtml(myName())} và số nhóm ${Number(state.group.id)} để trả lời đúng người. ` : `Kèm số nhóm ${Number(state.group.id)}. `) : "";
    return `<div class="sf-group hb-form">
        <div class="sf-row"><span class="sf-lbl"><b>Gửi cho người làm SmashPay</b></span></div>
        ${
          d.photoUrl
            ? `<div class="sf-row"><img class="hb-shot" src="${d.photoUrl}" alt="Ảnh sẽ gửi" /><span class="sf-lbl"><b>Ảnh màn hình</b><small>Trong ảnh có thể thấy tên và số tiền của nhóm</small></span><button type="button" class="btn btn-xs btn-secondary hb-danger" data-hb="photo-off">Bỏ ảnh</button></div>`
            : `<div class="sf-row"><span class="sf-ic sf-sky"><img src="/static/img/icons/picture.svg" alt="" /></span><span class="sf-lbl"><b>Ảnh màn hình</b><small>Không bắt buộc · chụp màn hình rồi chọn ở đây</small></span><button type="button" class="btn btn-xs btn-secondary" data-hb="photo">Chọn ảnh</button></div>`
        }
        ${
          d.kind === "bug"
            ? `<label class="sf-row sf-tap"><span class="sf-lbl"><b>Kèm thông tin máy</b><small>${escapeHtml(d.info)}</small></span><input type="checkbox" class="sf-switch" data-hb-info ${d.withInfo ? "checked" : ""} /></label>`
            : ""
        }
        <p class="hb-fine">${who}Ngoài những thứ trên, app không gửi gì thêm. Chỉ người làm SmashPay xem, tự xoá sau ${Number(S.data?.keep_days) || 90} ngày kể từ khi xong việc.</p>
      </div>
      <button type="button" class="btn btn-primary hb-send" data-hb="send" ${S.busy ? "disabled" : ""}>${S.busy ? "Đang gửi…" : SEND[d.kind]}</button>`;
  }

  function homeHtml() {
    const top = S.data.answers.filter((a) => a.top).slice(0, 2);
    const late = night();
    const mine = S.data.tickets;
    const tile = (act, icon, label) => `<button type="button" class="hb-tile" data-hb="${act}"><img src="/static/img/icons/${icon}.svg" alt="" />${label}</button>`;
    return `<img class="hb-hero" src="${IMG}${late ? "ngu" : "chao"}.svg" alt="Bông, linh vật SmashPay" />
      <div class="hb-b hb-hello"><b>${toName("Chào", ", mình là Bông!")}</b><br>${
        !S.data.enabled
          ? "Người làm SmashPay đang tạm nghỉ nhận tin. Bạn vẫn hỏi mình cách dùng được."
          : late
          ? "Khuya rồi, câu nào cần người thật thì mai mới có trả lời nha."
          : "Câu nào mình chưa rành thì mình chuyển cho người làm SmashPay."
      }</div>
      ${
        S.data.enabled
          ? `<div class="hb-tiles">${tile("ask", "rulebook", "Hỏi cách dùng")}${tile("bug", "bug", "Báo lỗi")}${tile("idea", "foryou", "Góp ý")}${tile("complaint", "scale", "Khiếu nại")}</div>`
          : `<div class="hb-tiles">${tile("ask", "rulebook", "Hỏi cách dùng")}</div>`
      }
      ${mine.length ? `<div class="sf-h">Tin đã gửi</div><div class="sf-group">${rowHtml(sentRow(mine))}</div>` : ""}
      <div class="sf-h">Nhiều người hỏi</div>
      <div class="sf-group">${top.map((a) => rowHtml({ act: "answer", id: a.id, label: a.q })).join("")}</div>
      <div class="hb-safe"><img src="/static/img/icons/shield.svg" alt="" /><span>SmashPay không bao giờ hỏi mật khẩu, mã OTP hay nhắn Zalo đòi bạn chuyển tiền.</span></div>`;
  }

  function sentRow(list) {
    const fresh = list.find((t) => t.unread) || list[0];
    return list.length === 1
      ? { act: "ticket", id: fresh.id, label: `${KIND[fresh.kind]} số ${fresh.id}`, sub: `Gửi ${shortDateVi(fresh.at.slice(0, 10))}`, chip: chipHtml(fresh) }
      : { act: "tickets", label: `${list.length} tin`, sub: `Mới nhất: ${KIND[fresh.kind]} ${shortDateVi(fresh.at.slice(0, 10))}`, chip: chipHtml(fresh) };
  }

  function chipHtml(t) {
    const [text, tone] =
      t.status === "open" ? ["Chờ trả lời", "warn"] : t.status === "done" ? ["Xong", "grey"] : t.fixed ? ["Đã sửa", "ok"] : ["Có trả lời", "ok"];
    return `<span class="hb-chip is-${tone}">${text}</span>`;
  }

  function ticketHtml(t) {
    const first = t.messages[0]?.text || "";
    const out = [
      `<div class="sf-group"><div class="sf-row"><span class="sf-lbl"><b>${KIND[t.kind]} số ${t.id}</b><small>${escapeHtml(reduce(first.replace(/\s+/g, " "), 46))} · gửi ${shortDateVi(t.at.slice(0, 10))}</small></span>${chipHtml(t)}</div></div>`,
    ];
    let lastDay = t.at.slice(0, 10);
    t.messages.forEach((m, i) => {
      const day = m.at.slice(0, 10);
      if (m.who === "team" || day !== lastDay) out.push(`<p class="hb-note">${shortDateVi(day)} · ${m.at.slice(11, 16)}</p>`);
      lastDay = day;
      out.push(itemHtml(m.who === "team" ? { who: "team", text: m.text } : { who: "me", text: m.text }));
      if (i === 0) out.push(itemHtml({ who: "bong", face: "chao", html: sentWords(t) }));
    });
    if (t.status === "answered") {
      const ask = t.kind === "bug" ? toName("Hết lỗi chưa", "?") : toName("Vậy ổn chưa", "?");
      out.push(itemHtml(t.fixed ? { who: "big", pose: "vui", html: ask } : { who: "bong", face: "hoi", html: ask }));
      out.push(
        itemHtml({
          who: "pills",
          items: [
            { act: "result-ok", label: t.kind === "bug" ? "Hết rồi" : "Ổn rồi", pri: true },
            { act: "result-no", label: t.kind === "bug" ? "Vẫn còn" : "Chưa ổn" },
          ],
        })
      );
    }
    if (t.status === "done") out.push(itemHtml({ who: "bong", face: "vui", html: "Tin này xong rồi nha. Cần gì nữa thì cứ hỏi mình." }));
    out.push(`<button type="button" class="link-btn hb-del" data-hb="delete">Xoá tin này</button>`);
    return out.join("");
  }

  function sentWords(t) {
    const days = Number(S.data?.reply_days) || 2;
    const wait = `Đã gửi rồi nha. Người làm SmashPay thường trả lời trong ${days} ngày. ${
      state.group ? "Có tin mới thì chuông trên đầu trang báo bạn." : "Bạn mở lại Hỏi Bông trên máy này để xem câu trả lời."
    }`;
    return t.kind === "scam" ? `${wait}<br><br>Trong lúc chờ, <strong>đừng chuyển thêm tiền</strong> và gọi ngay cho ngân hàng của bạn.` : wait;
  }

  function currentTicket() {
    return S.data?.tickets.find((t) => t.id === S.ticket) || null;
  }

  function render(toEnd = true) {
    const el = body();
    if (!el) return;
    if (S.error) el.innerHTML = `<div class="hb-m"><img class="hb-face" src="${IMG}mat-xin-loi.svg" alt="" /><div class="hb-b">${escapeHtml(S.error)}</div></div><div class="hb-pills"><button type="button" class="btn btn-sm btn-primary" data-hb="retry">Thử lại</button></div>`;
    else if (!S.data) el.innerHTML = `<p class="hb-note" role="status">Đang gọi Bông…</p>`;
    else if (S.view === "home") el.innerHTML = homeHtml();
    else if (S.view === "tickets")
      el.innerHTML = `<div class="sf-h">Tin đã gửi</div><div class="sf-group">${S.data.tickets
        .map((t) => rowHtml({ act: "ticket", id: t.id, label: `${KIND[t.kind]} số ${t.id}`, sub: `${reduce((t.messages[0]?.text || "").replace(/\s+/g, " "), 40)} · ${shortDateVi(t.at.slice(0, 10))}`, chip: chipHtml(t) }))
        .join("")}</div>`;
    else if (S.view === "ticket" && currentTicket()) el.innerHTML = ticketHtml(currentTicket());
    else el.innerHTML = S.log.map(itemHtml).join("") + formHtml();
    const field = input();
    if (field) field.placeholder = S.view === "ticket" ? "Viết thêm" : S.draft ? (S.draft.text ? "Kể thêm nếu muốn" : "Viết ở đây") : "Gõ câu hỏi của bạn";
    document.getElementById("hb-bar")?.classList.toggle("hidden", !S.data || Boolean(S.error) || S.view === "tickets");
    // A long answer is read from its first line, so the question just asked goes to the top;
    // a form or a sent message ends with what to do next, so those go to the bottom.
    const asked = S.view === "chat" && !S.draft ? [...el.querySelectorAll(".is-me")].pop() : null;
    if (toEnd && S.view !== "home" && S.view !== "tickets") el.scrollTo({ top: asked ? asked.offsetTop - el.offsetTop - 12 : el.scrollHeight, behavior: calm() ? "auto" : "smooth" });
    else el.scrollTop = 0;
  }

  const chat = () => (S.view = "chat");

  // ---------- what Bông does ----------
  function topics() {
    chat();
    me("Hỏi cách dùng");
    say("Bạn muốn hỏi phần nào?");
    const own = S.data.answers.some((a) => !a.topic);
    rows([...S.data.topics.map((t) => ({ act: "topic", id: t.key, label: t.label })), own && { act: "topic", id: "", label: "Câu hỏi khác" }].filter(Boolean));
  }

  function topic(key) {
    chat();
    const label = S.data.topics.find((t) => t.key === key)?.label || "Câu hỏi khác";
    me(label);
    rows(S.data.answers.filter((a) => (a.topic || "") === key).map((a) => ({ act: "answer", id: a.id, label: a.q })));
    pills(S.data.enabled && { act: "human", label: "Không có câu của mình" });
  }

  function answer(id, typed = false) {
    const a = S.data.answers.find((x) => String(x.id) === String(id));
    if (!a) return;
    chat();
    if (!typed) {
      me(a.q);
      S.asked = "";
    }
    say(rich(a.a));
    if (a.go && canGo(a.go[0])) pills({ act: "go", id: a.go[0], label: a.go[1], pri: true });
    say("Vậy là đúng điều bạn cần chưa?", "hoi");
    pills({ act: "yes", label: "Đúng rồi" }, S.data.enabled && { act: "human", label: "Chưa, hỏi người thật" });
    if (!S.log.some((x) => x.who === "note")) S.log.push({ who: "note", text: "Bông trả lời bằng câu soạn sẵn, không đoán." });
  }

  function start(kind, first = "") {
    chat();
    S.draft = { kind, text: "", info: kind === "bug" ? deviceLine() : "", withInfo: true, photo: "", photoUrl: "" };
    const words = {
      bug: [toName("Xin lỗi", " nha. Bạn đang làm gì thì bị lỗi?"), "xin-loi"],
      idea: ["Bạn muốn SmashPay tốt hơn chỗ nào?", "chao"],
      complaint: ["Bạn kể rõ giúp mình chuyện gì đã xảy ra nhé.", "chao"],
      scam: ["Bạn dán link nhóm đó gửi, rồi kể nhanh chuyện gì đã xảy ra.", "xin-loi"],
      ask: ["Bạn viết câu hỏi ở dưới, mình chuyển cho người làm SmashPay.", "chao"],
    }[kind];
    if (first) S.draft.text = first;
    else {
      say(words[0], words[1]);
      setTimeout(() => input()?.focus({ preventScroll: true }), 60);
    }
  }

  function complaint() {
    chat();
    me("Khiếu nại");
    say("Bạn khiếu nại chuyện gì?");
    pills({ act: "money", label: "Tiền bạc trong nhóm" }, { act: "scam-words", label: "Nghi bị lừa" }, { act: "other", label: "Chuyện khác" });
  }

  function money() {
    me("Tiền bạc trong nhóm");
    say(
      `Mình nói thật: SmashPay <strong>không giữ tiền</strong>, tiền đi thẳng giữa hai người, nên tụi mình không phân xử hay hoàn tiền được. ${
        state.group ? "Hai chỗ này giúp nhanh nhất:" : "Bạn hỏi thẳng người gửi link, hoặc Trưởng nhóm của nhóm đó."
      }`
    );
    if (state.group)
      rows([
        { act: "moneylog", icon: "moneylog", label: "Nhật ký sửa tiền", sub: "Ai sửa gì, lúc nào" },
        { act: "tell-leader", icon: "crown", label: "Nhắn Trưởng nhóm", sub: "Chép sẵn tin để dán Zalo" },
      ]);
    S.log.push({ who: "warn" });
  }

  function typed(text) {
    if (S.view === "ticket") return void sayMore(text);
    if (S.view !== "chat") S.log = [];
    chat();
    me(text);
    if (S.draft) {
      S.draft.text = S.draft.text ? `${S.draft.text}\n${text}` : text;
      return render();
    }
    S.asked = text;
    const hit = find(S.index, text);
    const what = intent(text);
    if (what === "scam" && S.data.enabled) S.log.push({ who: "warn" });
    else if (hit.sure) answer(hit.sure.id, true);
    else if (what && S.data.enabled) {
      start(what, text);
      say(what === "bug" ? toName("Xin lỗi", " nha. Mình gửi lỗi này cho người làm SmashPay nhé?") : "Cảm ơn bạn. Mình gửi góp ý này nhé?", what === "bug" ? "xin-loi" : "chao");
    } else if (hit.maybe.length) {
      say("Có phải bạn muốn hỏi:", "hoi");
      rows(hit.maybe.map((a) => ({ act: "answer", id: a.id, label: a.q })));
      pills(S.data.enabled && { act: "human", label: "Không phải, hỏi người thật" });
    } else if (/^(chao|hi|hello|alo|xin chao)( |$)/.test(norm(text)) && text.length < 25) {
      say(toName("Chào", "! Bạn cần mình giúp gì nào?"), "vui");
    } else if (S.data.enabled) {
      say("Câu này mình chưa có sẵn câu trả lời. Mình chuyển cho người làm SmashPay nhé?", "hoi");
      pills({ act: "human", label: "Gửi câu này", pri: true }, { act: "home", label: "Thôi" });
    } else say("Câu này mình chưa có sẵn câu trả lời, mà người làm SmashPay đang tạm nghỉ nhận tin. Bạn thử lại sau nha.", "hoi");
    render();
  }

  // ---------- sending ----------
  function headers() {
    return { "X-Device-Key": signupDeviceKey() };
  }

  function keep(res) {
    S.data.tickets = res.tickets;
    if (typeof setSupportTickets === "function") setSupportTickets(res.tickets);
  }

  async function send() {
    const d = S.draft;
    if (!d || !d.text || S.busy) return;
    S.busy = true;
    render(false);
    try {
      const res = await api("/api/support/tickets", {
        method: "POST",
        headers: headers(),
        body: JSON.stringify({ kind: d.kind, text: d.text, info: d.kind === "bug" && d.withInfo ? d.info : "", photo: d.photo, member_id: Number(getMe()) || null }),
      });
      dropDraft();
      keep(res);
      S.busy = false;
      showTicket(res.id);
    } catch (err) {
      S.busy = false;
      showToast(err.message);
      render();
    }
  }

  async function sayMore(text) {
    const id = S.ticket;
    try {
      keep(await api(`/api/support/tickets/${id}/messages`, { method: "POST", headers: headers(), body: JSON.stringify({ text }) }));
    } catch (err) {
      const field = input();
      if (field && !field.value) field.value = text; // nothing typed is lost
      showToast(err.message);
    }
    render();
  }

  async function ticketAct(path, options) {
    try {
      keep(await api(`/api/support/tickets/${S.ticket}${path}`, { headers: headers(), ...options }));
      return true;
    } catch (err) {
      showToast(err.message);
      return false;
    }
  }

  function showTicket(id) {
    S.ticket = Number(id);
    S.view = "ticket";
    render();
    if (currentTicket()?.unread) ticketAct("/read", { method: "POST" });
  }

  function dropDraft() {
    if (S.draft?.photoUrl) URL.revokeObjectURL(S.draft.photoUrl);
    S.draft = null;
  }

  // ---------- phone details and the picture ----------
  function deviceLine(error = "") {
    const ua = navigator.userAgent;
    const phone = /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1) ? "iPad" : /Android/.test(ua) ? "Android" : "Máy tính";
    const app = navigator.standalone === true || window.matchMedia?.("(display-mode: standalone)").matches;
    const browser = app ? "app đã cài" : /Zalo/i.test(ua) ? "Zalo" : /FBAN|FBAV/.test(ua) ? "Facebook" : /Edg/.test(ua) ? "Edge" : /coc_coc/i.test(ua) ? "Cốc Cốc" : /SamsungBrowser/.test(ua) ? "Samsung Internet" : /CriOS|Chrome/.test(ua) ? "Chrome" : /FxiOS|Firefox/.test(ua) ? "Firefox" : /Safari/.test(ua) ? "Safari" : "trình duyệt khác";
    const v = (document.querySelector('script[src*="/static/app.js"]')?.src.match(/v=([\d.]+)/) || [])[1] || "?";
    const tab = document.querySelector(".nav-tabs-mobile .nav-tab.active, .nav-tabs-desktop .nav-tab.active")?.textContent.trim().replace(/\s+/g, " ") || "";
    const why = error || S.lastError || "";
    return [phone, browser, `bản ${v}`, tab && `trang ${tab}`, why && `lỗi hiện: “${reduce(why, 90)}”`].filter(Boolean).join(" · ");
  }

  async function pickPhoto(file) {
    if (!file || !S.draft) return;
    const draft = S.draft;
    try {
      const url = URL.createObjectURL(file);
      const img = new Image();
      await new Promise((ok, no) => {
        img.onload = ok;
        img.onerror = no;
        img.src = url;
      });
      // drawn again on a canvas: no place or camera data goes along
      let side = 1600;
      let blob = null;
      for (let i = 0; i < 6; i++) {
        const k = Math.min(1, side / Math.max(img.naturalWidth, img.naturalHeight));
        const c = document.createElement("canvas");
        c.width = Math.max(16, Math.round(img.naturalWidth * k));
        c.height = Math.max(16, Math.round(img.naturalHeight * k));
        const g = c.getContext("2d");
        g.fillStyle = "#fff";
        g.fillRect(0, 0, c.width, c.height);
        g.drawImage(img, 0, 0, c.width, c.height);
        blob = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.78));
        if (blob && blob.size < 560000) break;
        side = Math.round(side * 0.78);
      }
      URL.revokeObjectURL(url);
      if (!blob || blob.size >= 600000) throw new Error("big");
      const data = await new Promise((ok, no) => {
        const r = new FileReader();
        r.onload = () => ok(String(r.result).split(",")[1]);
        r.onerror = no;
        r.readAsDataURL(blob);
      });
      if (S.draft !== draft) return;
      if (draft.photoUrl) URL.revokeObjectURL(draft.photoUrl);
      draft.photo = data;
      draft.photoUrl = URL.createObjectURL(blob);
      render();
    } catch (_) {
      showToast("Không mở được ảnh này. Chọn ảnh khác nhé.");
    }
  }

  async function tellLeader() {
    const night = state.current?.session;
    const about = night ? ` buổi ${night.title || ""} ${shortDateVi(String(night.played_at || "").slice(0, 10))}`.replace(/\s+/g, " ").trimEnd() : "";
    const text = `Chào bạn, mình${myName() ? ` là ${myName()},` : ""} muốn hỏi lại khoản tiền${about} trong nhóm ${state.group.name}. Bạn xem Nhật ký sửa tiền trong SmashPay rồi nhắn lại mình nhé.`;
    showToast((await copySilently(text)) ? "Đã chép tin, dán vào Zalo cho Trưởng nhóm" : "Không chép được, bạn thử lại nhé.");
  }

  // ---------- events ----------
  function leaveTo(run) {
    closeModal("modal-support");
    setTimeout(run, 0);
  }

  async function onClick(e) {
    const btn = e.target.closest("[data-hb]");
    if (!btn || btn.disabled) return;
    const id = btn.dataset.id;
    const act = btn.dataset.hb;
    // An offer already answered must not answer again from further up the chat.
    if (["yes", "human", "money", "scam-words", "other"].includes(act)) S.log = S.log.filter((x) => x.who !== "pills" || !x.items.some((p) => p.act === act));
    const map = {
      back: () => (S.view === "home" || !S.data ? closeModal("modal-support") : home()),
      home,
      retry: () => load(),
      ask: () => (fresh(), topics()),
      bug: () => (fresh(), me("Báo lỗi"), start("bug")),
      idea: () => (fresh(), me("Góp ý"), start("idea")),
      complaint: () => (fresh(), complaint()),
      topic: () => topic(id || ""),
      answer: () => (S.view === "home" && fresh(), answer(id)),
      yes: () => (me("Đúng rồi"), say("Vui quá! Cần gì nữa thì cứ hỏi mình nha.", "vui"), track("ans_ok")),
      human: () => (me(btn.textContent.trim()), track("ans_no"), start("ask", S.asked), S.asked && say("Bạn xem lại rồi bấm gửi nhé.")),
      go: () => leaveTo(GO[id]),
      money,
      "scam-words": () => (me("Nghi bị lừa"), S.log.push({ who: "warn" })),
      other: () => (me("Chuyện khác"), start("complaint")),
      scam: () => (me("Báo nhóm lừa đảo"), start("scam", intent(S.asked) === "scam" ? S.asked : "")),
      moneylog: () => openMoneyLog("group"),
      "tell-leader": tellLeader,
      photo: () => document.getElementById("hb-file")?.click(),
      "photo-off": () => {
        URL.revokeObjectURL(S.draft.photoUrl);
        S.draft.photo = S.draft.photoUrl = "";
      },
      send,
      ticket: () => showTicket(id),
      tickets: () => (S.view = "tickets"),
      "result-ok": () => ticketAct("/result", { method: "POST", body: JSON.stringify({ ok: true }) }),
      "result-no": () => ticketAct("/result", { method: "POST", body: JSON.stringify({ ok: false }) }),
      delete: async () => {
        if (!confirm("Xoá tin này? Chữ và ảnh bạn gửi bị xoá, không lấy lại được.")) return;
        if (await ticketAct("", { method: "DELETE" })) {
          showToast("Đã xoá tin");
          home();
        }
      },
    };
    const run = map[act];
    if (!run) return;
    await run();
    if (!["back", "go", "send", "photo", "moneylog", "tell-leader", "ticket", "retry"].includes(act)) render(act !== "photo-off");
  }

  const track = (what) => trackMonetizationEvent("support_view", what);

  function fresh() {
    dropDraft();
    S.log = [];
    S.asked = "";
  }

  function home() {
    fresh();
    S.ticket = 0;
    S.view = "home";
    render();
  }

  // iPhone: the keyboard covers a fixed page instead of shrinking it, so follow what is visible.
  function fitKeyboard() {
    const el = document.querySelector("#modal-support .hb-screen");
    const vv = window.visualViewport;
    if (!el || !vv) return;
    const phone = window.matchMedia("(max-width: 768px)").matches;
    el.style.height = phone ? `${Math.round(vv.height)}px` : "";
    el.style.transform = phone && vv.offsetTop ? `translateY(${Math.round(vv.offsetTop)}px)` : "";
  }

  let bound = false;
  function bind() {
    if (bound) return;
    bound = true;
    const root = document.getElementById("modal-support");
    root.addEventListener("click", onClick);
    root.addEventListener("change", (e) => {
      if (e.target.matches("[data-hb-info]") && S.draft) S.draft.withInfo = e.target.checked;
      if (e.target.id === "hb-file") {
        pickPhoto(e.target.files[0]);
        e.target.value = "";
      }
    });
    document.getElementById("hb-bar").addEventListener("submit", (e) => {
      e.preventDefault();
      const field = input();
      const text = field.value.trim();
      if (!text || !S.data) return;
      field.value = "";
      field.style.height = "";
      typed(text);
    });
    input().addEventListener("input", (e) => {
      e.target.style.height = "auto";
      e.target.style.height = `${Math.min(110, e.target.scrollHeight)}px`;
    });
    input().addEventListener("keydown", (e) => {
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
      e.preventDefault();
      document.getElementById("hb-bar").requestSubmit();
    });
    window.visualViewport?.addEventListener("resize", fitKeyboard);
    window.visualViewport?.addEventListener("scroll", fitKeyboard);
  }

  async function load(opts = S.opts) {
    S.error = "";
    render();
    try {
      S.data = await api("/api/support", { headers: headers() });
      S.index = buildIndex(S.data.answers);
      keep(S.data);
      go(opts || {});
    } catch (err) {
      S.error = "Mình chưa nối được máy chủ. Bạn xem lại mạng rồi thử lại nhé.";
      render();
    }
  }

  function go(opts) {
    S.lastError = opts.error || "";
    if (opts.ticket && S.data.tickets.some((t) => t.id === Number(opts.ticket))) return showTicket(opts.ticket);
    if (opts.view === "tickets" && S.data.tickets.length > 1) {
      S.view = "tickets";
      return render();
    }
    if (opts.kind === "bug" && S.data.enabled) {
      fresh();
      start("bug");
      return render();
    }
    home();
  }

  function open(opts = {}) {
    bind();
    S.opts = opts;
    S.ticket = 0;
    fresh();
    S.view = "home";
    S.data = null;
    fitKeyboard();
    return load(opts);
  }

  window.SmashSupport = { open };
})();
