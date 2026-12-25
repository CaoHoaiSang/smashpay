"""SK1–SK5 (25/12/2026): a new group closes an evening and whoever fronted the money has no account
number yet, so the friends who open the link get no QR. Asked at "Chốt", never forced; the pay
page asks for the number instead of showing a dead end."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

if "DATA_DIR" not in os.environ:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="smashpay-bankask-")

import pytest
from fastapi.testclient import TestClient

from api.deps import reset_limiters
from database import init_db
from main import app

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    init_db()
    reset_limiters()
    yield
    reset_limiters()


def _part(start, end):
    a = APP.index(start)
    return APP[a : APP.index(end, a)]


SHEET = _part("const BANK_SKIP_KEY", "async function sdPayAct")

STUBS = """
const store = {};
globalThis.localStorage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } };
const escapeHtml = (s) => String(s);
const iconImg = (n) => `<img ${n}>`;
const trackMonetizationEvent = () => {};
let host = true, me = 0, held = 0;
const sdIsOwner = () => host;
const getMe = () => me;
const claimIsMine = (id) => Number(held) === Number(id);
const mk = (id, name, extra = {}) => ({ id, name, bank_id: "", account_no: "", claimed: 0, ...extra });
const state = { group: { id: 7 }, members: [], current: null };
const loginState = { loaded: true, account: null };
let claim = null, canLogin = true, debts = [];
const myClaim = () => claim;
const claimData = () => (loginState.account ? { mine: claim } : null);
const loginAvailable = () => canLogin;
const debtPairs = () => debts;
const vnd = (n) => `${n}đ`;
const bankOfferHtml = () => "[quảng cáo]";
const pay = (from, to, amount, is_paid = false) => ({ from_name: "N" + from, to_member_id: to, to_name: "N" + to, amount, is_paid });
const evening = (id, settlements) => (state.current = { session: { id }, settlements });
"""


def _node(body):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    done = subprocess.run(["node", "-"], input=STUBS + SHEET + body, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def test_asked_only_when_money_is_coming_and_there_is_no_number():
    out = _node(
        """
        const r = {};
        state.members = [mk(1, "Hoàng"), mk(2, "Lan", { bank_id: "MB", account_no: "0000000000" })];
        r.missing = bankShouldAsk(evening(1, [pay(2, 1, 50000), pay(3, 1, 50000)]));
        r.sum = bankReceivers(state.current).map((x) => [x.name, x.amount, x.from.length, x.has]);
        r.has = bankShouldAsk(evening(2, [pay(1, 2, 50000)]));
        r.paid = bankShouldAsk(evening(3, [pay(2, 1, 50000, true)]));
        r.nobody = bankShouldAsk(evening(4, []));
        host = false;
        r.member = bankShouldAsk(evening(1, [pay(2, 1, 50000)]));
        console.log(JSON.stringify(r));
        """
    )
    assert out == {"missing": True, "sum": [["N1", 100000, 2, False]], "has": False, "paid": False, "nobody": False, "member": False}


def test_later_twice_in_a_row_and_it_stops_asking():
    out = _node(
        """
        const r = [];
        state.members = [mk(1, "Hoàng")];
        const ask = (id) => bankShouldAsk(evening(id, [pay(2, 1, 50000)]));
        const later = (id) => { bankAsk.sid = id; bankAskSkip(); };
        r.push(ask(1)); later(1);
        r.push(ask(1));           // the same evening closed again: quiet
        r.push(ask(2)); later(2);
        r.push(ask(3));           // twice in a row: quiet for good
        bankSkipSave((mine) => delete mine[1]);  // a number was typed, then taken away
        r.push(ask(4));
        console.log(JSON.stringify(r));
        """
    )
    assert out == [True, False, True, False, True]


def test_a_name_its_person_holds_is_theirs_to_fill():
    out = _node(
        """
        state.members = [mk(1, "Hoàng", { claimed: 1 })];
        const list = [pay(2, 1, 50000)];
        const r = { ask: bankShouldAsk(evening(1, list)), line: bankLineHtml(list, true) };
        held = 1;
        r.mine = bankShouldAsk(evening(1, list));
        r.other_phone = bankLineHtml(list, false);
        r.done = bankLineHtml([{ ...list[0], to_bank_id: "MB", to_account_no: "0000000000" }], true);
        console.log(JSON.stringify(r));
        """
    )
    assert out["ask"] is False and out["mine"] is True
    assert "tự thêm số" in out["line"] and "data-bank-add" not in out["line"]
    assert out["other_phone"] == "" and out["done"] == ""


def test_what_is_missing_is_said_one_thing_at_a_time():
    out = _node(
        """
        const r = [];
        state.members = [mk(1, "Hoàng")];
        Object.assign(bankAsk, { who: 1, bank: "", no: "", name: "", by: "" });
        r.push(bankAskProblem()); bankAsk.bank = "MB";
        r.push(bankAskProblem()); bankAsk.no = "12-3";
        r.push(bankAskProblem()); bankAsk.no = "0000 000.000";
        r.push(bankAskProblem()); bankAsk.name = "NGUYEN VAN HOANG";
        r.push(bankAskProblem()); bankAsk.by = "given";
        r.push(bankAskProblem());
        console.log(JSON.stringify(r));
        """
    )
    assert [bool(x) for x in out] == [True] * 5 + [False]
    assert "ngân hàng" in out[0] and "chưa đúng" in out[2] and "tên chủ" in out[3] and "ai đang ghi" in out[4]


def test_nobody_is_ticked_as_agreeing_for_the_typer():
    # Consent is a choice of its own: opening the sheet picks neither answer (Luật 91/2025).
    pick = _part("function bankAskPick", "function bankAskListHtml")
    assert '"self" : ""' in pick and '"given"' not in pick
    assert "bank_ok: b.by" in SHEET


def test_pay_page_asks_for_the_number_and_never_takes_one():
    page = _part("function payAskText", "const payWatch")
    assert "Chép tin này" in page and "data-pay-paid" in page
    assert "<input" not in page  # whoever has the link could type their own number
    assert "hỏi trong nhóm nhé" not in APP


def test_link_already_sent_shows_the_number_once_it_is_typed():
    token = client.post("/api/groups", json={"name": "Nhóm chưa có số"}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    a, b = (client.post("/api/members", json={"name": n}, headers=h).json()["id"] for n in ("Hoàng", "Minh"))
    s = client.post("/api/sessions", json={"title": "Cầu sáng", "played_at": "2026-12-20", "participant_ids": [a, b]}, headers=h).json()
    s = s.get("session") or s
    client.post(
        f"/api/sessions/{s['id']}/expenses",
        json={"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": a, "total_amount": 100000, "participant_ids": [a, b]},
        headers=h,
    )
    link = client.post(f"/api/sessions/{s['id']}/pay-link", headers=h).json()
    url = f"/api/public/pay/{link['token']}?me={b}"
    before = client.get(url).json()["me"]["pays"][0]
    assert not before["account_no"] and before["amount"] == 50000
    done = client.put(
        f"/api/members/{a}",
        json={"name": "Hoàng", "bank_id": "MB", "account_no": "0000000000", "account_name": "NGUYEN VAN HOANG", "bank_ok": "given"},
        headers=h,
    )
    assert done.status_code == 200, done.text
    after = client.get(url).json()["me"]["pays"][0]
    assert (after["bank_id"], after["account_no"], after["account_name"]) == ("MB", "0000000000", "NGUYEN VAN HOANG")


def test_the_counter_is_accepted():
    assert client.post("/api/monetization/events", json={"event_type": "bank_ask", "target_id": "skip"}).status_code < 300


# ---------- 25/12/2026: played through with every role ----------

def test_no_function_is_defined_twice():
    """Two "function payClaimHtml" in app.js: the later one won, and a friend who had reported
    "Mình đã chuyển" on the pay page was shown the receiver's "Đã nhận" / "Chưa thấy" buttons."""
    import collections
    import re

    for path in sorted((ROOT / "static").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for indent in ("", "  "):
            names = re.findall(rf"(?m)^{indent}(?:async )?function (\w+)\(", text)
            twice = [n for n, k in collections.Counter(names).items() if k > 1]
            assert not twice, f"{path.name}: {twice}"


def test_the_sheet_never_asks_for_a_number_the_server_would_refuse():
    out = _node(
        """
        const r = {};
        state.members = [mk(1, "Minh", { money_role: "thủ quỹ" })];
        const list = [{ ...pay(2, 1, 50000), to_name: "Minh" }];
        state.group.is_leader = false;
        r.deputy = [bankShouldAsk(evening(1, list)), bankLineHtml(list, true)];
        state.group.is_leader = true;
        r.leader = [bankShouldAsk(evening(1, list)), bankLineHtml(list, true)];
        console.log(JSON.stringify(r));
        """
    )
    assert out["deputy"][0] is False and "Minh là thủ quỹ nên Trưởng nhóm thêm số" in out["deputy"][1] and "data-bank" not in out["deputy"][1]
    assert out["leader"][0] is True and "data-bank-add" in out["leader"][1]


def test_the_receiver_is_told_on_their_own_phone_and_what_they_can_do():
    out = _node(
        """
        const r = {};
        host = false; me = 1;
        state.members = [mk(1, "Lan")];
        const list = [pay(2, 1, 50000)];
        debts = [{ to_member_id: 1, total: 50000 }, { to_member_id: 3, total: 9000 }];
        const see = () => [bankSelfState(1), bankLineHtml(list, false), bankSelfBellItems().map((i) => i.label).join()];
        r.guest = see();
        canLogin = false; r.child = see(); canLogin = true;      // a phone that cannot log in
        loginState.account = { id: 1 }; r.logged_in = see();
        claim = { status: "pending", member_id: 1 }; r.waiting = see();
        held = 1; r.holds = see();
        r.asked = bankShouldAsk(evening(1, list));               // closes the evening: their own number
        loginState.loaded = false; held = 0; r.first_second = see();
        state.members = [mk(1, "Lan", { bank_id: "MB", account_no: "0000000000" })];
        r.has_one = bankSelfBellItems().length;
        console.log(JSON.stringify(r));
        """
    )
    assert [out[k][0] for k in ("guest", "child", "logged_in", "waiting", "holds", "first_second")] == ["login", "ask", "claim", "wait", "add", "load"]
    assert "data-bank-self" in out["guest"][1] and "nhắn số cho Trưởng nhóm" in out["guest"][1]
    assert "data-bank-self" not in out["child"][1] and "data-bank-self" not in out["waiting"][1]
    assert "chờ Trưởng nhóm duyệt" in out["waiting"][1] and "Trưởng nhóm" not in out["holds"][1]
    assert "50000đ" in out["holds"][2] and out["asked"] is True and out["has_one"] == 0


def test_the_code_of_somebody_without_a_number_says_the_next_step_to_each_role():
    out = _node(
        """
        state.members = [mk(1, "Lan"), mk(2, "Minh")];
        const s = { ...pay(2, 1, 50000), to_name: "Lan" };
        const r = {};
        host = false; me = 2; r.payer = qrNoAccountHtml(s);
        host = true; r.host = qrNoAccountHtml(s);
        host = false; me = 1; r.receiver = qrNoAccountHtml(s);
        console.log(JSON.stringify(r));
        """
    )
    assert "Chép tin này" in out["payer"] and "quảng cáo" not in out["payer"]  # never while somebody is paying
    assert "data-bank-add" in out["host"] and "quảng cáo" not in out["host"]
    assert "data-bank-self" in out["receiver"] and "quảng cáo" in out["receiver"]


def test_the_server_says_whose_number_is_the_leaders_and_who_gets_no_code():
    token = client.post("/api/groups", json={"name": "Nhóm có thủ quỹ"}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    a, b = (client.post("/api/members", json={"name": n}, headers=h).json()["id"] for n in ("Hoàng", "Minh"))
    assert client.put("/api/fund/settings", json={"holder_member_id": a, "monthly_amount": 0}, headers=h).status_code == 200
    roles = {m["id"]: m["money_role"] for m in client.get("/api/members", headers=h).json()}
    assert roles == {a: "thủ quỹ", b: ""}
    s = client.post("/api/sessions", json={"title": "Cầu sáng", "played_at": "2026-12-20", "participant_ids": [a, b]}, headers=h).json()
    sid = (s.get("session") or s)["id"]
    cost = {"category": "court", "title": "Sân", "split_type": "equal_split", "payer_id": a, "total_amount": 100000, "participant_ids": [a, b]}
    client.post(f"/api/sessions/{sid}/expenses", json=cost, headers=h)
    link = client.post(f"/api/sessions/{sid}/pay-link", headers=h).json()["token"]
    view = lambda who: client.get(f"/api/public/pay/{link}?me={who}").json()["me"]["receive_no_account"]
    assert view(a) is True and view(b) is False
    client.put(f"/api/members/{a}", json={"name": "Hoàng", "bank_id": "MB", "account_no": "0000000000", "account_name": "HOANG", "bank_ok": "given"}, headers=h)
    assert view(a) is False
