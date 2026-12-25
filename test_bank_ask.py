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
