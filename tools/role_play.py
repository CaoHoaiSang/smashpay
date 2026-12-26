"""Đóng nhiều vai, mỗi vai một điện thoại (25/12/2026, chủ web yêu cầu).

A feature that touches money or rights is played through before it is called done: Trưởng nhóm,
Phó nhóm, a member who only picked a name, a member who logged in, a phone that picked nobody, a
friend outside the group with the link. Each is a browser of its own against a throwaway server
with its own empty database, so what one does is seen (or not) by the others, as on real phones.
The first run found a member phone that was never asked, a Phó nhóm asked for a number the server
refuses, and a payer shown the receiver's buttons. Unit tests had passed.

    python tools/role_play.py              every story, at the same time
    python tools/role_play.py thu_quy      one story

Needs Chrome and `pip install playwright` (not in requirements.txt: the server never runs this)."""

import datetime as dt
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
FAKE_ACCOUNT = "0000000000"
ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0 Mobile Safari/537.36"
results = []


def check(what, ok, more=""):
    results.append((what, bool(ok)))
    print(("  ✓ " if ok else "  ✗ HỎNG ") + what + ("" if ok or not more else f" — {more}"))


def start_server(port):
    """The real app, an empty database, the switches as on the live site, a fake Google."""
    os.environ.update(
        DATA_DIR=tempfile.mkdtemp(prefix="smashpay-roles-"),
        SMASHPAY_ADMIN_KEY=secrets.token_hex(12),
        SMASHPAY_GOOGLE_CLIENT_ID="role-play",
        SMASHPAY_GOOGLE_CLIENT_SECRET="role-play-secret",
        SMASHPAY_ADVISOR_FEED="off",
        SMASHPAY_COURT_SCHEDULE="off",
        SMASHPAY_SHOP_SYNC="off",
    )
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    import httpx
    import uvicorn

    import login_providers
    import main

    login_providers.fetch_profile = lambda provider, code, verifier: {"subject": f"g-{code}", "name": code, "hint": "x•••x@gmail.com"}
    server = uvicorn.Server(uvicorn.Config(main.app, port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(80):
        try:
            httpx.get(base + "/api/health")
            break
        except httpx.HTTPError:
            time.sleep(0.2)
    admin = {"X-Admin-Key": os.environ["SMASHPAY_ADMIN_KEY"]}
    config = httpx.get(base + "/api/admin/monetization", headers=admin).json()
    config = config.get("config", config)
    config["features"].update(bank_deeplink=True, host_login=True, autopay=True)
    config["pro"]["enabled"] = False
    httpx.put(base + "/api/admin/monetization", headers=admin, json=config).raise_for_status()
    return server, base


class Phone:
    """One person's phone: its own device key, login cookie, group token and browser."""

    def __init__(self, base, who):
        import httpx

        self.base, self.who = base, who
        self.device = "role-" + secrets.token_hex(12)
        self.http = httpx.Client(base_url=base, timeout=30)
        self.token = self.group = self.me = self.page = None
        self.role, self.errors = "member", []
        self.call("POST", "/api/my-data/consent", json={"age": "adult", "agree": True, "where": "group"})

    def call(self, method, url, ok=True, **more):
        headers = {"X-SmashPay-App": "1", "X-Device-Key": self.device}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        res = self.http.request(method, url, headers=headers, **more)
        if not ok:
            return res
        assert res.status_code < 400, f"{self.who} {method} {url}: {res.status_code} {res.text[:200]}"
        return res.json()

    def login(self, code):
        url = self.call("POST", "/api/auth/start", json={"provider": "google", "next": "/", "tokens": [self.token] if self.token else []})["url"]
        state = parse_qs(urlparse(url).query)["state"][0]
        self.http.get("/api/auth/google/callback", params={"code": code, "state": state}, follow_redirects=False)
        if self.token:
            self.call("POST", "/api/account/link-device", json={"devices": [{"token": self.token, "member_id": self.me}]})

    def open(self, browser, path="/", dark=False, width=390, height=844):
        context = browser.new_context(
            viewport={"width": width, "height": height}, device_scale_factor=2, locale="vi-VN", has_touch=True, is_mobile=True,
            user_agent=ANDROID, color_scheme="dark" if dark else "light", reduced_motion="reduce",
        )
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=self.base)
        for cookie in self.http.cookies.jar:
            context.add_cookies([{"name": cookie.name, "value": cookie.value, "url": self.base + "/api"}])
        saved = {"smashpay.signupDevice": self.device}
        if self.token:
            group = {"id": self.group, "name": "Cầu sáng", "token": self.token, "role": self.role, "lastUsed": int(time.time() * 1000)}
            saved.update({"smashpay.groupToken": self.token, "smashpay.savedGroups": json.dumps([group])})
            if self.me:
                mine = json.dumps({str(self.group): self.me})
                saved.update({"smashpay.me": mine, "smashpay.aboutSeen": mine})
        # Once: what the app writes afterwards stays, as on a real phone.
        context.add_init_script(
            "if(!localStorage.getItem('role-play')){const s=" + json.dumps(saved) + ";"
            "for(const k in s)localStorage.setItem(k,s[k]);localStorage.setItem('role-play','1')}"
        )
        self.page = context.new_page()
        self.page.on("pageerror", lambda e: self.errors.append(str(e)[:160]))
        self.page.set_default_timeout(8000)
        self.page.goto(self.base + path)
        return self.page

    def evening(self, sid):
        self.page.wait_for_function("state.group && state.members.length > 0")
        self.page.evaluate(f"openSession({sid})")
        self.page.wait_for_function(f"state.current && Number(state.current.session.id) === {sid}")
        time.sleep(1.2)  # the login and the claimed name arrive after the evening does

    def text(self, selector):
        return self.page.evaluate("s => (document.querySelector(s)?.innerText || '').replace(/\\s+/g, ' ').trim()", selector)

    def shows(self, element_id):
        return self.page.evaluate("id => { const e = document.getElementById(id); return !!e && !e.classList.contains('hidden') }", element_id)

    def tap(self, selector, wait=1.2):
        self.page.locator(selector).first.click()
        time.sleep(wait)


def new_group(base, names=("Hoàng", "Lan", "Minh", "Trang", "Dũng")):
    """The Trưởng nhóm (logged in, holds the first name) and the ids of everybody. Nobody has an
    account number yet."""
    boss = Phone(base, "Trưởng nhóm")
    boss.login("truong")
    made = boss.call("POST", "/api/groups", json={"name": "Cầu sáng"})
    boss.token, boss.group, boss.role = made["token"], made["group"]["id"], "owner"
    boss.invite = boss.call("GET", "/api/group")["invite_code"]
    ids = {n: boss.call("POST", "/api/members", json={"name": n, "is_regular": True})["id"] for n in names}
    boss.me = ids[names[0]]
    boss.call("POST", "/api/claims", json={"member_id": boss.me})
    return boss, ids


def join(boss, who, me=None, deputy=False, holds_name=False):
    """Another phone in the group. `holds_name`: logged in and the Trưởng nhóm said yes."""
    phone = Phone(boss.base, who)
    asked = phone.call("POST", "/api/groups/requests", json={"code": boss.invite, "display_name": who})
    request = next(r for r in boss.call("GET", "/api/group/requests") if r["display_name"] == who)
    boss.call("POST", f"/api/group/requests/{request['id']}/approve")
    phone.token = phone.call("GET", "/api/groups/requests/status", params={"claim": asked["claim_code"]})["token"]
    phone.group, phone.me = boss.group, me
    if deputy:
        device = next(d for d in boss.call("GET", "/api/group/devices") if who in (d.get("label") or ""))
        boss.call("POST", f"/api/group/devices/{device['device_key']}/role", json={"role": "owner"})
        phone.role = "owner"
    if deputy or holds_name:
        phone.login(who)
        phone.call("POST", "/api/claims", json={"member_id": me})
        for claim in boss.call("GET", "/api/claims").get("pending", []):
            boss.call("POST", f"/api/claims/{claim['id']}/approve")
    return phone


def evening(boss, ids, paid_by, days_ago=0):
    """`paid_by`: {"Lan": 300000} — who fronted how much, shared by everybody."""
    day = (dt.datetime.utcnow() + dt.timedelta(hours=7)).date() - dt.timedelta(days=days_ago)
    made = boss.call("POST", "/api/sessions", json={"title": "Cầu sáng", "played_at": str(day), "participant_ids": list(ids.values())})
    sid = (made.get("session") or made)["id"]
    for name, amount in paid_by.items():
        cost = {"category": "court", "title": "Tiền sân", "total_amount": amount, "payer_id": ids[name], "split_type": "equal_split"}
        boss.call("POST", f"/api/sessions/{sid}/expenses", json={**cost, "participant_ids": list(ids.values())})
    return sid


def is_closed(boss, sid):
    return bool(boss.call("GET", f"/api/sessions/{sid}")["session"].get("closed_at"))


def account_of(boss, member_id):
    return next(m for m in boss.call("GET", "/api/members") if m["id"] == member_id)["account_no"]


CLOSE = "#session-actbar [data-act=chot]"
LINE = "#settlements-list .sk-line"


# ---------- the stories ----------

def hoi_ai(browser, base):
    """Lan fronted the court and has no number. Who is asked when the evening is closed?"""
    boss, ids = new_group(base)
    phones = [boss, join(boss, "Phó Trang", ids["Trang"], deputy=True), join(boss, "Máy Minh", ids["Minh"]), join(boss, "Máy Lan", ids["Lan"]), join(boss, "Chưa chọn tên")]
    sid = evening(boss, ids, {"Lan": 300000})
    for phone in phones:
        phone.open(browser)
        phone.evening(sid)
    boss.tap(CLOSE)
    check("máy vừa bấm Chốt được hỏi", boss.shows("modal-bank-ask"))
    check("không máy nào khác bị hỏi", not any(p.shows("modal-bank-ask") for p in phones[1:]))
    check("đang hỏi thì chưa chốt", not is_closed(boss, sid))
    boss.tap("#btn-bank-ask-later", 1.6)
    check("'Chốt luôn, thêm sau' là chốt", is_closed(boss, sid))
    lan, minh = phones[3], phones[2]
    lan.page.reload()
    lan.evening(sid)
    check("Lan được nhắc trên chính máy mình", "Bạn chưa có số tài khoản" in lan.text(LINE))
    minh.page.reload()
    minh.evening(sid)
    check("Minh (người trả) không thấy dòng nhắc", not minh.text(LINE))
    minh.tap("#session-actbar button", 0.8)
    check("Minh có tin để chép, không có quảng cáo", minh.page.locator("[data-qr-ask]").count() == 1 and not minh.page.locator("#modal-qr .bank-offer").count())
    return phones


def thu_quy(browser, base):
    """A Phó nhóm closes; the money goes to the thủ quỹ, whose number only the Trưởng nhóm types."""
    boss, ids = new_group(base)
    deputy = join(boss, "Phó Trang", ids["Trang"], deputy=True)
    boss.call("PUT", "/api/fund/settings", json={"holder_member_id": ids["Minh"], "monthly_amount": 100000})
    sid = evening(boss, ids, {"Minh": 300000})
    deputy.open(browser)
    deputy.evening(sid)
    deputy.tap(CLOSE, 1.6)
    check("Phó không bị hỏi số mà máy chủ sẽ từ chối", not deputy.shows("modal-bank-ask") and is_closed(boss, sid))
    check("dòng nhắc nói ai thêm được", "Trưởng nhóm thêm số" in deputy.text(LINE), deputy.text(LINE))
    # Somebody ordinary: the Phó may type it. The Trưởng nhóm types another one meanwhile.
    sid = evening(boss, ids, {"Dũng": 300000}, days_ago=1)
    deputy.evening(sid)
    deputy.tap(CLOSE)
    check("người thường thì Phó được hỏi", deputy.shows("modal-bank-ask"))
    typed = {"name": "Dũng", "bank_id": "VCB", "account_no": "1111111111", "account_name": "TRUONG GO", "is_regular": True, "bank_ok": "given"}
    boss.call("PUT", f"/api/members/{ids['Dũng']}", json=typed)
    deputy.page.locator("[data-bank-field=bank]").select_option("MB")
    deputy.page.locator("#bank-ask-no").fill("2222222222")
    deputy.page.locator("#bank-ask-name").fill("Pho go")
    deputy.tap("[data-bank-by=given]", 0.2)
    deputy.tap("#btn-bank-ask-go", 1.6)
    check("hai máy cùng gõ: số đã ghi không bị đè", account_of(boss, ids["Dũng"]) == "1111111111" and not is_closed(boss, sid))
    deputy.tap(CLOSE, 1.6)
    check("bấm Chốt lại là xong", is_closed(boss, sid) and not deputy.shows("modal-bank-ask"))
    return [deputy]


def ca_buoi(browser, base):
    """One evening from the first tap to the money, on four phones at once."""
    boss, ids = new_group(base)
    minh, lan = join(boss, "Máy Minh", ids["Minh"]), join(boss, "Máy Lan", ids["Lan"], holds_name=True)
    sid = evening(boss, ids, {"Lan": 300000})
    minh.open(browser)
    minh.evening(sid)
    minh.tap(CLOSE, 1.6)
    message = minh.page.evaluate("navigator.clipboard.readText()")
    check("thành viên cũng chốt được, có tin để dán", is_closed(boss, sid) and "tra=" in message)
    friend = Phone(base, "Trang ở ngoài nhóm")
    friend.open(browser, "/?tra=" + message.split("tra=")[1].split()[0])
    time.sleep(0.8)
    friend.page.get_by_text("Trang", exact=True).first.click()
    time.sleep(0.8)
    check("bạn mở link: chưa có mã, có tin nhắn sẵn", friend.page.locator("[data-pay-ask]").count() == 1)
    lan.open(browser)
    lan.evening(sid)
    lan.tap("#settlements-list [data-bank-self]", 0.8)
    lan.page.locator("[data-bank-field=bank]").select_option("MB")
    lan.page.locator("#bank-ask-no").fill(FAKE_ACCOUNT)
    lan.page.locator("#bank-ask-name").fill("Tran Thi Lan")
    lan.tap("#btn-bank-ask-go", 1.6)
    check("Lan tự thêm số trên máy thành viên", account_of(boss, ids["Lan"]) == FAKE_ACCOUNT)
    friend.page.evaluate("payCheckAccount()")
    time.sleep(1.2)
    check("trang đang mở của bạn tự hiện mã QR", friend.page.locator(".pay-qr").count() == 1)
    friend.tap("[data-pay-paid]", 1.6)
    page = friend.text("#modal-pay-public")
    check("bạn báo đã chuyển, chỉ thấy 'chờ Lan xác nhận'", "chờ Lan xác nhận" in page and "Chưa thấy" not in page, page[:300])
    lan.page.reload()
    lan.evening(sid)
    lan.tap("#settlements-list [data-sd-take]", 1.4)
    paid = [s["from_name"] for s in boss.call("GET", f"/api/sessions/{sid}")["settlements"] if s["is_paid"]]
    check("Lan bấm Đã nhận: đúng một lượt, của Trang", paid == ["Trang"], paid)
    return [minh, lan, friend]


def tong_ket(browser, base):
    """The year in review: a page, opened from three places, on the phones of four people."""
    boss, ids = new_group(base)
    lan, nobody = join(boss, "Máy Lan", ids["Lan"], holds_name=True), join(boss, "Chưa chọn tên")
    for back in (3, 10, 17):
        evening(boss, ids, {"Hoàng": 300000}, days_ago=back)
    year = str((dt.date.today() - dt.timedelta(days=3)).year)
    page = boss.open(browser)
    page.wait_for_function("state.group && state.members.length > 0")
    boss.tap(".nav-tabs-mobile [data-tab=stats]", 0.6)
    page.evaluate(f"openRecap('{year}'); openRecap('{year}')")  # a double tap
    page.wait_for_selector(".rk-hero")
    seen = boss.text("#recap-page")
    check("Trưởng nhóm thấy số buổi và tiền của nhóm", "3buổi" in seen.replace(" ", "") and "900.000đ" in seen, seen[:200])
    check("chưa lưu trận nào thì không có mục Trên sân", "Trên sân" not in seen.replace("giờ trên sân", ""))
    check("không vai nào thấy ai nợ ai", not any(w in seen.lower() for w in ("nợ", "chưa trả", "số tài khoản")))
    evening(lan, ids, {"Lan": 200000}, days_ago=2)  # meanwhile, on another phone
    page.go_back()
    time.sleep(0.6)
    check("Back một lần là về Thành tích", not boss.shows("recap-page") and page.evaluate("currentActiveTab") == "stats")
    page.evaluate(f"openRecap('{year}')")
    page.wait_for_function("document.querySelector('.rk-big')?.innerText.startsWith('4')")
    check("mở lại thì có buổi máy khác vừa ghi", "1.100.000đ" in boss.text("#recap-page"))
    boss.tap("[data-recap-more]", 0.6)
    check("••• có ba kiểu gửi", page.locator("#action-sheet-body [data-sheet-row]").count() == 3)
    boss.tap("#action-sheet-body [data-sheet-row='2']", 0.6)
    copied = page.evaluate("navigator.clipboard.readText()")
    check("chép chữ: có số buổi, có link", "4 buổi" in copied and "http" in copied, copied[:200])

    page = lan.open(browser, dark=True, width=360)
    page.wait_for_function("state.group && state.members.length > 0")
    lan.tap(".nav-tabs-mobile [data-tab=discover]", 0.6)
    page.evaluate(f"openRecap('{year}')")
    page.wait_for_selector(".rk-hero")
    check("mở từ Khám phá thì ‹ ghi Quay lại", lan.text("#btn-recap-back") == "Quay lại")
    check("màn 360: không tràn ngang", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    page.context.set_offline(True)
    page.evaluate("loadRecap('2020-01')")
    time.sleep(0.8)
    check("mất mạng: có nút Thử lại", page.locator("[data-recap-again]").count() == 1)
    page.context.set_offline(False)
    lan.tap("[data-recap-again]", 1.0)
    check("tháng chưa có gì thì nói rõ", "chưa có buổi chơi" in lan.text("#recap-page"), lan.text("#recap-page"))
    lan.tap("#btn-recap-back", 0.8)
    check("‹ đưa về đúng Khám phá", page.evaluate("currentActiveTab") == "discover")

    page = nobody.open(browser)
    page.wait_for_function("state.group && state.members.length > 0")
    page.evaluate(f"openRecap('{year}')")
    page.wait_for_selector(".rk-hero")
    nobody.tap(".nav-tabs-mobile [data-tab=members]", 0.6)
    nobody.tap(".nav-tabs-mobile [data-tab=stats]", 0.6)
    check("đổi tab rồi quay lại: Thành tích mở từ đầu", not nobody.shows("recap-page") and page.locator("#ranking-card").is_visible())
    check("người ngoài nhóm không đọc được", Phone(base, "Người lạ").call("GET", f"/api/group/recap?period={year}", ok=False).status_code == 401)
    return [boss, lan, nobody]


def quan_tri(browser, base):
    """The site owner on /quan-tri: Back (and the iPhone edge swipe, which is Back) goes one screen
    up, to where it was left, and nothing covers the top of the screen it returns to."""
    import httpx

    import database

    boss, ids = new_group(base)
    con = database.get_connection()
    row = dict(con.execute("SELECT * FROM groups").fetchone())
    for i in range(40):
        copy = {**row, "id": 100 + i, "name": f"Nhóm thử {i:02d}", "invite_code": f"RP{i:04d}", "owner_code": f"RPOWN{i:05d}"}
        copy.update({k: f"{k[:3]}{i:05d}" for k in ("ref_code",) if copy.get(k)})
        con.execute(f"INSERT INTO groups ({','.join(copy)}) VALUES ({','.join('?' * len(copy))})", list(copy.values()))
    con.commit()
    con.close()
    link = boss.call("POST", f"/api/sessions/{evening(boss, ids, {'Hoàng': 300000})}/pay-link")
    httpx.put(base + "/api/admin/monetization", headers={"X-Admin-Key": os.environ["SMASHPAY_ADMIN_KEY"]}, json={"features": {"support_chat": True}}).raise_for_status()
    boss.call("POST", "/api/support/tickets", json={"kind": "scam", "text": f"Trang này lạ {base}/?tra={link.get('token') or link.get('pay_token')}"})

    me = Phone(base, "Chủ web")
    me.http.post("/api/admin/session", json={"key": os.environ["SMASHPAY_ADMIN_KEY"], "remember": True}).raise_for_status()
    page = me.open(browser, "/quan-tri")
    asked = []
    page.on("dialog", lambda d: (asked.append(d.message), d.dismiss() if len(asked) == 1 else d.accept()))
    page.wait_for_selector("#admin-shell:not(.hidden) .ag-job")
    pane = "document.getElementById('modal-admin-stats')"

    def scroll(y):
        page.evaluate(f"{pane}.scrollTop = {y}")
        time.sleep(0.25)

    def js_tap(selector, nth=0, wait=0.7):
        page.evaluate("([s, n]) => document.querySelectorAll(s)[n].click()", [selector, nth])
        time.sleep(wait)

    def back():
        page.go_back(wait_until="commit")
        page.wait_for_timeout(600)  # not sleep(): a question on screen is answered while waiting

    def now():
        return page.evaluate(
            "() => { const t = document.getElementById('admin-title').getBoundingClientRect(), b = document.querySelector('.ag-topband').getBoundingClientRect();"
            f" return {{ y: Math.round({pane}.scrollTop), title: document.getElementById('admin-title').textContent, height: t.height,"
            " clear: t.height > 0 && t.top >= b.bottom - 4, layers: backNav.layers.length, group: document.getElementById('admin-shell').classList.contains('ag-detail-open') } }"
        )

    me.tap("[data-admin-tab=groups]", 1)
    page.fill("#admin-group-search", "thử 07")
    page.wait_for_function("document.querySelectorAll('[data-group-open]').length === 1")
    for how in ("nút ‹ Nhóm", "vuốt / Back"):
        js_tap("[data-group-open]")
        scroll(9999)
        scroll(0)  # the ‹ is at the top, so people scroll back up to it
        js_tap("[data-group-back]") if how.startswith("nút") else back()
        s = now()
        check(f"xem một nhóm rồi về bằng {how}: tên trang không bị che", s["clear"] and not s["group"] and s["layers"] == 0, str(s))
    page.fill("#admin-group-search", "")
    page.wait_for_function("document.querySelectorAll('[data-group-open]').length > 30")
    scroll(700)
    js_tap("[data-group-open]", 14)
    check("mở một nhóm giữa danh sách thì thấy từ đầu nhóm đó", now()["y"] == 0)
    scroll(200)
    back()
    check("về đúng chỗ đang xem trong danh sách", now()["y"] == 700, str(now()))

    js_tap("[data-group-open]", 3)
    js_tap("[data-pro-activate='30']")  # the first question is answered no
    me.tap("#admin-group-detail [data-pro-activate='30']", 1.5)
    s = now()
    check("bấm + 1 tháng xong vẫn ở nhóm đó, còn nút về", s["group"] and page.locator("#admin-group-detail [data-group-back]").is_visible(), str(s))
    back()

    me.tap("[data-admin-tab=settings]", 0.8)
    scroll(300)
    js_tap("[data-admin-open=social]")
    s = now()
    check("mở một mục Cài đặt: tên trang và nút về không bị che", s["clear"] and s["layers"] == 1, str(s))
    page.locator("#admin-sec-social input[type=url]").first.fill("https://www.tiktok.com/@thu")
    asked.clear()
    back()
    s = now()
    check("còn thay đổi chưa lưu, trả lời Không: vẫn ở mục đó", len(asked) == 1 and s["layers"] == 1 and page.locator("#admin-sec-social").is_visible(), str((asked, s)))
    back()
    s = now()
    check("vuốt lần nữa, trả lời Có: về danh sách, đúng chỗ cũ", len(asked) == 2 and s["layers"] == 0 and s["y"] == 300, str((asked, s)))

    me.tap("[data-admin-tab=todo]", 1.2)
    page.wait_for_selector("[data-admin-page=support]")
    js_tap("[data-admin-page=support]", wait=1.2)
    js_tap("[data-sp-group]", wait=1.2)
    check("nhóm mở từ Hỗ trợ có nút ‹ Hỗ trợ", me.text("[data-group-back]") == "‹ Hỗ trợ", me.text("[data-group-back]"))
    back()
    check("vuốt về lại Hỗ trợ", now()["title"] == "Hỗ trợ" and now()["layers"] == 1, str(now()))
    back()
    check("vuốt nữa về Hôm nay", now()["title"] == "Hôm nay" and now()["layers"] == 0, str(now()))
    jump = page.locator("[data-admin-jump]")
    if jump.count():
        js_tap("[data-admin-jump]", wait=1.2)
        check("việc mở từ Hôm nay có nút ‹ Hôm nay", me.text("#btn-admin-section-back") == "‹ Hôm nay", me.text("#btn-admin-section-back"))
        back()
        check("vuốt về lại Hôm nay", now()["title"] == "Hôm nay" and now()["layers"] == 0, str(now()))
    js_tap("[data-admin-page=support]")
    me.tap("[data-admin-tab=stats]", 0.8)
    check("bấm sang tab khác thì không còn trang nào ở dưới", now()["layers"] == 0 and page.evaluate("(history.state || {}).spDepth || 0") == 0, str(now()))
    return [me]


def seed_tiktok(base):
    """Listings waiting for the site owner, an ACCESSTRADE that answers here, no real call."""
    import httpx

    import database
    from api import advisor_products, tiktok_feed

    os.environ["SMASHPAY_ACCESSTRADE_API_KEY"] = "role-play"
    httpx.put(base + "/api/admin/monetization", headers={"X-Admin-Key": os.environ["SMASHPAY_ADMIN_KEY"]}, json={"features": {"tiktok_shop": True}}).raise_for_status()
    day = {"used_up": False}

    def accesstrade(method, path, params=None, body=None):
        if day["used_up"]:
            raise tiktok_feed.StopToday("đã dùng hết lượt gọi hôm nay")
        if path == tiktok_feed.SEARCH_PATH:
            return {"data": {"products": []}}
        return {"status": True, "data": {"aff_url": body["product_url"], "aff_short_url": "https://shorten.asia/" + body["product_url"].rsplit("/", 1)[1]}}

    tiktok_feed._request = accesstrade
    items = tiktok_feed._catalog_items(advisor_products.catalog())
    keys = [k for k, v in items.items() if v["kind"] == "rackets"]
    rows = [  # shop, product, times the reference price, sold, commission (None = not read)
        ("TPickleballDeBadmintonGH", 0, 0.67, 9, 3.24), ("BISSPORT PHU NHUAN", 1, 1.33, 8, 7.45), ("THỂ THAO 86STORE", 2, 1.0, 4, 1.3),
        ("Tblu", 3, 1.0, 2, 0.65), ("Tblu", 4, 1.0, 1, None), ("QVB Store", 5, 1.0, 1, 2),
        *[(f"Shop chưa bán {i}", 6 + i, 1.0, 0, 5) for i in range(5)], ("Shop không hoa hồng", 11, 1.0, 24, 0),
    ]
    with database.db_cursor() as cur:
        tiktok_feed.ensure_tables(cur)
        for n, (shop, i, times, sold, pays) in enumerate(rows):
            lo, hi = items[keys[i]]["item"].get("price_vnd") or (1000000, 1000000)
            price = int((lo if times < 1 else hi) * times) if times != 1 else lo
            cur.execute(
                "INSERT INTO advisor_tiktok_candidates (pkey, product_id, title, shop, url, image, price_min, price_max, commission, comm_known, read_v, sold, in_stock, checks, status, found_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 'candidate', ?)",
                (keys[i], str(9000 + n), "Tin bán", shop, f"https://shop.tiktok.com/view/product/{9000 + n}", f"https://p16.tiktokcdn.com/{n}.svg", price, price,
                 pays or 0, int(pays is not None), tiktok_feed.READ_VERSION, sold, json.dumps([{"key": "name", "ok": True}, {"key": "shop", "ok": False}]), tiktok_feed.now_text()),
            )
        tiktok_feed._write_state(cur, {**tiktok_feed._read_state(cur), "last_run": tiktok_feed.now_text(), "last": {"auto": 10, "errors": []}})
    return day


def quan_tri_tiktok(browser, base):
    """The site owner answers one question per TikTok shop: trust, no, undo, and what the app skipped."""
    day = seed_tiktok(base)
    photo = (ROOT / "static/img/aff/racket.svg").read_text(encoding="utf-8")

    def admin(width=390, height=844, dark=False):
        who = Phone(base, f"Chủ web {width}")
        who.http.post("/api/admin/session", json={"key": os.environ["SMASHPAY_ADMIN_KEY"], "remember": True}).raise_for_status()
        page = who.open(browser, "/quan-tri", dark=dark, width=width, height=height)
        page.context.route("https://p16.tiktokcdn.com/**", lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=photo))
        page.wait_for_selector("#admin-shell:not(.hidden) .ag-job")
        return who, page

    me, page = admin()
    box = "#admin-tiktok-box "
    title = lambda: page.evaluate("document.getElementById('admin-title').textContent")
    wait = lambda ms=500: page.wait_for_timeout(ms)
    names = lambda: page.eval_on_selector_all(box + ".tq-shop b", "l => l.filter(b => b.closest('.ag-job')).map(b => b.textContent)")

    def back():
        page.go_back(wait_until="commit")
        wait()

    job = page.locator("[data-admin-jump=admin-sec-tiktok]")
    check("Hôm nay đếm theo shop, không đếm theo tin", "5 shop TikTok chờ bạn xem" in job.inner_text(), job.inner_text())
    job.click()
    page.wait_for_selector(box + ".tq-item")
    check("mở ra trang riêng, có nút ‹ Hôm nay", title() == "Link TikTok Shop" and me.text("#admin-page-back") == "‹ Hôm nay", title())
    check("shop bán chạy nhất ở đầu và mở sẵn", names()[0] == "TPickleballDeBadmintonGH" and page.locator(box + ".tq-item").count() == 1, str(names()))
    check("rẻ bất thường thì nói rõ", "Rẻ hơn giá tham khảo 33%, coi chừng hàng giả" in me.text(box + ".tq-item"), me.text(box + ".tq-item"))
    check("ảnh thật của tin bán hiện ra", page.evaluate("(() => { const i = document.querySelector('.tq-pic img'); return i.src.startsWith('https://p16') && i.naturalWidth > 0; })()"))

    page.locator(box + ".tq-pic").click()
    page.wait_for_selector("#modal-photo:not(.hidden)")
    wait()
    on_top = page.evaluate("document.elementFromPoint(195, 420).closest('#modal-photo') !== null")
    check("bấm ảnh thì phóng to ngay trong trang", on_top and "chỉ bạn thấy ở đây" in me.text("#modal-photo .ph-credit"))
    back()
    check("Back chỉ đóng ảnh", page.locator("#modal-photo").is_hidden() and title() == "Link TikTok Shop", title())

    page.locator(box + "[data-tq-answer=trust]").click()
    page.wait_for_selector(box + ".tq-done")
    check("tin một shop: ghi rõ đã lên, tự mở shop kế", "Đã tin · 1 mẫu đã lên" in me.text(box + ".tq-done") and names()[0] == "BISSPORT PHU NHUAN" and "BISSPORT" in me.text(box + ".tq-shop:has(.tq-body)"), me.text(box + ".tq-done"))
    check("số link đang chạy tăng", me.text("#admin-subtitle") == "1 link đang chạy", me.text("#admin-subtitle"))
    page.locator(box + "[data-tq-undo]").click()
    page.wait_for_function("document.querySelector('#admin-subtitle').textContent === '0 link đang chạy'")
    check("Hoàn tác: shop về đúng chỗ, link gỡ xuống", len(names()) == 5 and not page.locator(box + ".tq-done").count(), str(names()))
    wait(600)

    day["used_up"] = True
    page.locator(box + "[data-tq-answer=trust]").click()
    page.wait_for_selector(box + ".tq-done")
    check("hết lượt gọi trong ngày: vẫn nhận câu trả lời, hẹn đêm tới", "Đã tin · lên lúc 3 giờ sáng" in me.text(box + ".tq-done"), me.text(box + ".tq-done"))
    wait(600)
    page.locator(box + "[data-tq-answer=block]").click()
    page.wait_for_function("document.querySelector('#admin-tiktok-box .tq-done b')?.textContent === 'BISSPORT PHU NHUAN'")
    check("không nhận một shop", "app thôi đề xuất" in me.text(box + ".tq-done") and len(names()) == 3, str(names()))

    page.locator(box + "[data-tq-skip]").click()
    check("phần app tự bỏ qua: gộp theo lý do, hiện 3 tin đầu", "Chưa bán cái nào · 5" in me.text(box) and "Không có hoa hồng · 1" in me.text(box) and page.locator(box + ".tq-skip").count() == 4)
    page.locator(box + "[data-tq-more]").first.click()
    check("bấm Xem thêm thì ra hết", page.locator(box + ".tq-skip").count() == 6)
    page.locator(box + ".tq-skip:has-text('đã bán 24') [data-tq-keep]").click()
    page.wait_for_function("[...document.querySelectorAll('#admin-tiktok-box .tq-shop b')].some(b => b.textContent === 'Shop không hoa hồng')")
    check("Xem lại: lên danh sách chờ và mở sẵn", "hoa hồng 0%" in me.text(box + ".tq-shop:has(.tq-body)"), me.text(box + ".tq-shop:has(.tq-body)"))

    page.locator("[data-tq-sub=blocked]").click()
    wait()
    check("trang Shop bạn không nhận", title() == "Shop bạn không nhận" and me.text("#admin-page-back") == "‹ Link TikTok Shop" and "BISSPORT" in me.text(box), title())
    page.locator("[data-tq-unblock]").click()
    page.wait_for_function("document.querySelector('#admin-tiktok-box').textContent.includes('Chưa có shop nào')")
    back()
    check("vuốt về: shop cho lại nằm trong danh sách chờ", title() == "Link TikTok Shop" and "BISSPORT PHU NHUAN" in names(), str(names()))
    page.locator("[data-tq-sub=trusted]").click()
    wait()
    check("trang Shop bạn tin", title() == "Shop bạn tin" and "TPickleballDeBadmintonGH" in me.text(box), title())
    page.fill("[data-tq-add-name]", "Shop quen ngoài đời")
    page.locator("[data-tq-add]").click()
    page.wait_for_function("document.querySelector('#admin-tiktok-box').textContent.includes('Shop quen ngoài đời')")
    page.locator("#admin-page-back").click()
    wait()
    page.locator("[data-tq-sub=links]").click()
    wait()
    check("trang link cho người chơi còn đủ như trước", title() == "Link cho người chơi" and page.locator(box + ".ag-tt-row").count() > 30, title())
    back()
    page.locator("[data-tq-search]").click()
    page.wait_for_selector("[data-tq-search][aria-checked=false]")
    check("tắt được Tự tìm mỗi đêm", "Đang tắt" in me.text(box))
    page.locator("[data-tq-search]").click()
    page.wait_for_selector("[data-tq-search][aria-checked=true]")

    while page.locator(box + "[data-tq-answer=block]").count():
        n = len(names())
        page.locator(box + "[data-tq-answer=block]").click()
        page.wait_for_function(f"document.querySelectorAll('#admin-tiktok-box .tq-shop').length === {n - 1}")
        wait(600)
    check("xem hết thì nói là hết", "Bạn đã xem hết" in me.text(box))
    back()
    check("về Hôm nay thì việc này cũng hết", title() == "Hôm nay" and not page.locator("[data-admin-jump=admin-sec-tiktok]").count(), title())

    for shop in ("Tblu", "QVB Store"):
        me.http.post("/api/admin/advisor-tiktok/shops", headers={"X-SmashPay-Admin": "1"}, json={"shop": shop, "action": "undo"}).raise_for_status()
    pc, page = admin(1280, 860)
    page.locator("[data-admin-jump=admin-sec-tiktok]").click()
    page.wait_for_selector(box + ".tq-panel")
    check("máy tính: bên phải có món và mã QR đúng tin", "Tblu" in pc.text(".tq-panel h2") and page.locator(".tq-panel .tq-item").count() == 2 and page.locator(".tq-code svg").count() == 1)
    check("chưa đọc được hoa hồng thì nói chưa rõ", "hoa hồng chưa rõ" in pc.text(".tq-panel"))
    page.locator(box + ".tq-shop:has-text('QVB') [data-tq-open]").click()
    check("chọn shop khác bên trái thì bên phải đổi", "QVB Store" in pc.text(".tq-panel h2"))
    return [me, pc]


STORIES = {"hoi_ai": hoi_ai, "thu_quy": thu_quy, "ca_buoi": ca_buoi, "tong_ket": tong_ket, "quan_tri": quan_tri, "quan_tri_tiktok": quan_tri_tiktok}


def play(name, port):
    from playwright.sync_api import sync_playwright

    server, base = start_server(port)
    print(f"— {name}: {STORIES[name].__doc__.strip()}")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for phone in STORIES[name](browser, base):
            check(f"không lỗi trang trên {phone.who}", not phone.errors, phone.errors[:2])
        browser.close()
    server.should_exit = True
    return all(ok for _, ok in results)


def main_():
    sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:] or list(STORIES)
    unknown = [n for n in names if n not in STORIES]
    if unknown:
        sys.exit(f"Không có chuyện {unknown}. Có: {', '.join(STORIES)}")
    if len(names) == 1:
        sys.exit(0 if play(names[0], 8870 + list(STORIES).index(names[0])) else 1)
    # Each story has a server and a database of its own, so they run side by side.
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    runs = [subprocess.Popen([sys.executable, __file__, n], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env) for n in names]
    codes = []
    for run in runs:
        out, _ = run.communicate(timeout=180)
        print(out.decode("utf-8", "replace"))
        codes.append(run.returncode)
    print("Đạt hết." if not any(codes) else "CÓ CHỖ HỎNG.")
    sys.exit(1 if any(codes) else 0)


if __name__ == "__main__":
    main_()
