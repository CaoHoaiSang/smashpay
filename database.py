import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def make_code(length: int) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "badminton.db"


def get_connection() -> sqlite3.Connection:
    # timeout = how long a writer waits for another request's lock before "database is locked".
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    # NORMAL is durable across app crashes in WAL mode and avoids an fsync per commit.
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    return conn


@contextmanager
def db_cursor():
    conn = get_connection()
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db_cursor() as cur:
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                bank_id TEXT DEFAULT '',
                account_no TEXT DEFAULT '',
                account_name TEXT DEFAULT '',
                is_regular INTEGER NOT NULL DEFAULT 1,
                is_active INTEGER NOT NULL DEFAULT 1,
                default_payer_id INTEGER DEFAULT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (default_payer_id) REFERENCES members(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                played_at TEXT NOT NULL,
                parking_fee INTEGER NOT NULL DEFAULT 5000,
                notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                is_template INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS session_participants (
                session_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                payer_member_id INTEGER DEFAULT NULL,
                PRIMARY KEY (session_id, member_id),
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE,
                FOREIGN KEY (payer_member_id) REFERENCES members(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                category TEXT NOT NULL,          -- court | shuttle | parking | snack | drink | other
                title TEXT NOT NULL,
                split_type TEXT NOT NULL,        -- equal_split | parking | itemized
                payer_id INTEGER,                -- nullable when parking is included_in_court
                total_amount INTEGER NOT NULL DEFAULT 0,
                parking_mode TEXT DEFAULT NULL,  -- separate_payer | included_in_court
                unit_fee INTEGER DEFAULT 5000,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (payer_id) REFERENCES members(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS expense_participants (
                expense_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                PRIMARY KEY (expense_id, member_id),
                FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS expense_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expense_id INTEGER NOT NULL,
                item_name TEXT NOT NULL DEFAULT '',
                amount INTEGER NOT NULL DEFAULT 0,
                pricing_mode TEXT NOT NULL DEFAULT 'per_person', -- per_person | split_total
                FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS expense_item_participants (
                item_id INTEGER NOT NULL,
                member_id INTEGER NOT NULL,
                PRIMARY KEY (item_id, member_id),
                FOREIGN KEY (item_id) REFERENCES expense_items(id) ON DELETE CASCADE,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS settlements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                from_member_id INTEGER NOT NULL,
                to_member_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                is_paid INTEGER NOT NULL DEFAULT 0,
                paid_at TEXT DEFAULT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (from_member_id) REFERENCES members(id) ON DELETE CASCADE,
                FOREIGN KEY (to_member_id) REFERENCES members(id) ON DELETE CASCADE
            );
            """
        )

        # Migration: Add default_payer_id to members if missing
        try:
            cur.execute("ALTER TABLE members ADD COLUMN default_payer_id INTEGER DEFAULT NULL REFERENCES members(id) ON DELETE SET NULL")
        except sqlite3.OperationalError:
            pass

        # Migration: Add payer_member_id to session_participants if missing
        try:
            cur.execute("ALTER TABLE session_participants ADD COLUMN payer_member_id INTEGER DEFAULT NULL REFERENCES members(id) ON DELETE SET NULL")
        except sqlite3.OperationalError:
            pass

        # Migration: Mark one session as the reusable default form
        try:
            cur.execute("ALTER TABLE sessions ADD COLUMN is_template INTEGER NOT NULL DEFAULT 0")
        except sqlite3.OperationalError:
            pass

        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                invite_code TEXT NOT NULL UNIQUE,
                owner_code TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS access_tokens (
                token TEXT PRIMARY KEY,
                group_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
            );
            """
        )
        try:
            cur.execute("ALTER TABLE members ADD COLUMN group_id INTEGER REFERENCES groups(id)")
        except sqlite3.OperationalError:
            pass
        try:
            cur.execute("ALTER TABLE sessions ADD COLUMN group_id INTEGER REFERENCES groups(id)")
        except sqlite3.OperationalError:
            pass
        _ensure_access_extras(cur)
        _ensure_group_plan_columns(cur)
        _ensure_guest_fee_columns(cur)
        _ensure_monetization_tables(cur)
        _ensure_match_tables(cur)
        _ensure_signup_tables(cur)
        _ensure_recruit_columns(cur)
        _ensure_reliability(cur)
        _ensure_season_tables(cur)
        _ensure_guest_book(cur)
        _ensure_admin_sessions(cur)
        _ensure_ad_request_columns(cur)
        _ensure_account_tables(cur)
        _ensure_item_preset_table(cur)
        _ensure_shuttle_split_column(cur)
        _ensure_pairing_rule_table(cur)
        _ensure_pairing_board_table(cur)
        _ensure_checkin_tables(cur)
        _ensure_money_log_tables(cur)
        _ensure_level_vote_table(cur)
        _ensure_league_tables(cur)
        _ensure_push_tables(cur)
        _ensure_session_passes(cur)
        _ensure_keo_tables(cur)
        _ensure_profile_tables(cur)
        _ensure_referral_gifts(cur)
        _ensure_fund_tables(cur)
        _ensure_tournament_tables(cur)
        _ensure_open_tour_tables(cur)
        _ensure_shuttle_tables(cur)
        _ensure_autopay_tables(cur)
        _ensure_scale_indexes(cur)
        _ensure_referrals(cur)
        _ensure_pay_link_tables(cur)
        _ensure_self_item_columns(cur)
        _ensure_member_bank_columns(cur)
        _ensure_one_pending_redemption(cur)
        _ensure_name_claim_tables(cur)
        _ensure_pay_mark_tables(cur)
        _ensure_leader_offer_tables(cur)
        _ensure_advisor_product_tables(cur)
        _ensure_advisor_image_tables(cur)
        _ensure_advisor_tiktok_tables(cur)
        _ensure_evidence_columns(cur)
        _ensure_wave2_tables(cur)
        _ensure_court_partner_tables(cur)
        _ensure_sport_tables(cur)
        _ensure_shop_tables(cur)
        _ensure_partner_page_columns(cur)
        _ensure_company_tables(cur)
        _ensure_court_photo_tables(cur)
        _ensure_court_place_tables(cur)
        _ensure_potential_tables(cur)
        _ensure_support_tables(cur)
        _ensure_data_rights_tables(cur)
        _ensure_anonymous_events(cur)
        _attach_legacy_rows(cur)


def _ensure_referrals(cur) -> None:
    """Group-to-group referral links (?ref=CODE): which group brought in a new group."""
    for stmt in (
        "ALTER TABLE groups ADD COLUMN ref_code TEXT",
        "ALTER TABLE groups ADD COLUMN referred_by INTEGER DEFAULT NULL",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_groups_ref_code ON groups(ref_code)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_groups_referred_by ON groups(referred_by)")


def _ensure_pay_link_tables(cur) -> None:
    """Trang trả tiền /?tra=<token>: one public link per evening, "Mình đã chuyển" reports,
    and where a new group's ?ref= link came from (pay page, QR picture, recap cards…)."""
    for stmt in (
        "ALTER TABLE sessions ADD COLUMN pay_token TEXT",
        "ALTER TABLE groups ADD COLUMN ref_source TEXT",
        # "Lời chúc & kỷ niệm" switched off by the owner (notices by occasion).
        "ALTER TABLE groups ADD COLUMN notices_off INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_sessions_pay_token ON sessions(pay_token)")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS settlement_claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            from_member_id INTEGER NOT NULL,
            to_member_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            device_hash TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            resolved_at TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_settlement_claims_session ON settlement_claims(session_id, status)")
    # Rà 20/12/2026 (F12): "Đã nhận" said by the receiver's own login (not the Trưởng / Phó nhóm
    # on their behalf). Only these count as proof of money for prizes (evidence_data.proven_transfers).
    cur.execute("PRAGMA table_info(settlement_claims)")
    if "by_receiver" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE settlement_claims ADD COLUMN by_receiver INTEGER NOT NULL DEFAULT 0")
    # "Báo cáo trang này" on the public pay page (12/2026): one row per phone network per
    # evening. Only a hash of the IP, never the IP itself; the site owner reads them.
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pay_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            ip_hash TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT 'other',
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_pay_reports_once ON pay_reports(session_id, ip_hash)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pay_reports_group ON pay_reports(group_id, created_at)")
    # "Hẹn ngày chuyển" (12/2026): the person who owes picks a day on the pay page. One row per
    # transfer of an evening; only the phone that set it can change it. Ignored once paid.
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pay_promises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            from_member_id INTEGER NOT NULL,
            to_member_id INTEGER NOT NULL,
            due_on TEXT NOT NULL,
            device_hash TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_pay_promises_one ON pay_promises(session_id, from_member_id, to_member_id)"
    )


def _ensure_member_bank_columns(cur) -> None:
    """When the account money is sent to last changed, and from which device label. NULL for
    accounts saved before 15/12/2026. Lets a QR page warn that the account is new."""
    for stmt in (
        "ALTER TABLE members ADD COLUMN bank_changed_at TEXT DEFAULT NULL",
        "ALTER TABLE members ADD COLUMN bank_changed_by TEXT DEFAULT NULL",
        # Soát tiền 20/12/2026 (M02): 1 when a Phó nhóm made the last change — the Trưởng
        # nhóm's bell shows it for 7 days.
        "ALTER TABLE members ADD COLUMN bank_changed_deputy INTEGER NOT NULL DEFAULT 0",
        # 21/12/2026: 1 = the first account this name ever had (nothing "vừa đổi" to warn about).
        "ALTER TABLE members ADD COLUMN bank_first INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass


def _ensure_advisor_product_tables(cur) -> None:
    """19/12/2026: products proposed for Tư vấn after the hand-checked catalog (Gemini, the
    research file, or the owner). Not tied to any group: never in a group backup."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS advisor_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pkey TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            data TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'candidate',
            source TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            problems TEXT NOT NULL DEFAULT '[]',
            checks TEXT NOT NULL DEFAULT '[]',
            score REAL NOT NULL DEFAULT 0,
            auto INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            checked_at TEXT,
            page_ok_at TEXT,
            reviewed_at TEXT,
            reviewed_by TEXT NOT NULL DEFAULT ''
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_advisor_products_status ON advisor_products(status, kind)")


def _ensure_evidence_columns(cur) -> None:
    """19/12/2026 (evidence.py): a tube order keeps one-way keys of the phone number and the
    address after delivery wipes them (one tube per number / address in 30 days) and the
    account that asked; a Thi đua award counts only once the site owner approved it
    (awards from before this change were approved by the old rule)."""
    cur.execute("PRAGMA table_info(shuttle_redemptions)")
    cols = {r[1] for r in cur.fetchall()}
    if cols:
        for name, ddl in (
            ("phone_hash", "TEXT NOT NULL DEFAULT ''"),
            ("address_hash", "TEXT NOT NULL DEFAULT ''"),
            ("account_id", "INTEGER DEFAULT NULL"),
            ("approved_at", "TEXT DEFAULT NULL"),
        ):
            if name not in cols:
                cur.execute(f"ALTER TABLE shuttle_redemptions ADD COLUMN {name} {ddl}")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_shuttle_redemptions_phone ON shuttle_redemptions(phone_hash)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_shuttle_redemptions_address ON shuttle_redemptions(address_hash)")
    cur.execute("PRAGMA table_info(league_awards)")
    cols = {r[1] for r in cur.fetchall()}
    if cols and "approved_at" not in cols:
        cur.execute("ALTER TABLE league_awards ADD COLUMN approved_at TEXT DEFAULT NULL")
        cur.execute("UPDATE league_awards SET approved_at = created_at")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_checkins_device_hash ON session_checkins(device_hash)")


def _ensure_company_tables(cur) -> None:
    """Đợt 3 (mẫu DN1–DN5): gói doanh nghiệp, behind features.company_plan (off).

    company_plans: one per group — the company, how much of the court it pays, the monthly cap,
    which club member it pays back, HR's read-only link, and SmashPay's side (asked → trial →
    active). company_members: each player's own answer "Mình là nhân viên" (login needed; only
    those names reach HR). sessions.company_cover: the parts pinned when the evening was closed."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS company_plans (
            group_id INTEGER PRIMARY KEY REFERENCES groups(id) ON DELETE CASCADE,
            company TEXT NOT NULL DEFAULT '',
            mode TEXT NOT NULL DEFAULT 'half_court',
            amount INTEGER NOT NULL DEFAULT 0,
            month_cap INTEGER NOT NULL DEFAULT 0,
            receiver_member_id INTEGER DEFAULT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            hr_token TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'asked',
            starts_on TEXT NOT NULL DEFAULT '',
            trial_until TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS company_members (
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
            account_id INTEGER NOT NULL,
            answer TEXT NOT NULL DEFAULT 'employee',
            answered_at TEXT NOT NULL,
            PRIMARY KEY (group_id, member_id)
        );
        """
    )
    cur.execute("PRAGMA table_info(sessions)")
    if "company_cover" not in {r[1] for r in cur.fetchall()}:
        cur.execute("ALTER TABLE sessions ADD COLUMN company_cover TEXT NOT NULL DEFAULT ''")


def _ensure_court_photo_tables(cur) -> None:
    """Đợt 3 (mẫu AS1–AS7 bản 3): ảnh sân, behind features.court_partners (off).

    court_photos: one row per photo the court owner took in the app — `slot` is a court label
    ("Sân 5") or an amenity (hall, wc, seats, parking); status pending → ok | rejected, and a newer
    approved photo of the same slot marks the older one `replaced`; `hidden_at` when players said
    it does not match. court_photo_checks: one answer per evening booked through the app and per
    phone that checked in by QR (device hash only). partners.amenities: the facts the court ticks."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS court_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            partner_id INTEGER NOT NULL,
            slot TEXT NOT NULL,
            file TEXT NOT NULL,
            width INTEGER NOT NULL DEFAULT 0,
            height INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            reason TEXT NOT NULL DEFAULT '',
            taken_at TEXT NOT NULL,
            decided_at TEXT NOT NULL DEFAULT '',
            hidden_at TEXT NOT NULL DEFAULT '',
            account_id INTEGER DEFAULT NULL,
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_court_photos_partner ON court_photos(partner_id, slot, status);
        CREATE TABLE IF NOT EXISTS court_photo_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hold_id INTEGER NOT NULL,
            partner_id INTEGER NOT NULL,
            court TEXT NOT NULL,
            device_hash TEXT NOT NULL,
            verdict TEXT NOT NULL,
            reasons TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            UNIQUE (hold_id, device_hash),
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_court_photo_checks_partner ON court_photo_checks(partner_id, court, created_at);
        """
    )
    cur.execute("PRAGMA table_info(partners)")
    cols = {r[1] for r in cur.fetchall()}
    if cols and "amenities" not in cols:
        cur.execute("ALTER TABLE partners ADD COLUMN amenities TEXT NOT NULL DEFAULT ''")


def _ensure_anonymous_events(cur) -> None:
    """20/12/2026: usage events keep no group (monetization.GROUP_LINKED_EVENTS are the only
    exceptions). Older rows lose their group too; cheap and idempotent."""
    from monetization import GROUP_LINKED_EVENTS

    marks = ",".join("?" for _ in GROUP_LINKED_EVENTS)
    cur.execute(
        f"UPDATE monetization_events SET group_id = NULL WHERE group_id IS NOT NULL AND event_type NOT IN ({marks})",
        tuple(sorted(GROUP_LINKED_EVENTS)),
    )


def _ensure_potential_tables(cur) -> None:
    """Tiềm năng (20/12/2026, mẫu TN1–TN5 bản 2). groups.came_from: how the group's maker reached
    the app ('ref' another group's referral link, 'page' a public page of another group, 'owner'
    the site owner's invite link, '' unknown). groups.owner_invited: counted as "Bạn mời" (set by
    the owner's invite link or the owner's switch in /quan-tri). group_surveys: the Sean Ellis
    question asked once to the Trưởng nhóm — one row per group, no names, not in group backups."""
    cur.execute(
        """CREATE TABLE IF NOT EXISTS group_surveys (
            group_id INTEGER PRIMARY KEY REFERENCES groups(id) ON DELETE CASCADE,
            answer TEXT NOT NULL DEFAULT '',
            benefit TEXT NOT NULL DEFAULT '',
            answered_at TEXT NOT NULL DEFAULT '',
            skips INTEGER NOT NULL DEFAULT 0,
            snooze_until TEXT NOT NULL DEFAULT ''
        )"""
    )
    cur.execute("PRAGMA table_info(groups)")
    have = {r[1] for r in cur.fetchall()}
    if have and "came_from" not in have:
        cur.execute("ALTER TABLE groups ADD COLUMN came_from TEXT NOT NULL DEFAULT ''")
    if have and "owner_invited" not in have:
        cur.execute("ALTER TABLE groups ADD COLUMN owner_invited INTEGER NOT NULL DEFAULT 0")


def _ensure_support_tables(cur) -> None:
    """Hỏi Bông (22/12/2026, mẫu TC1–TC7): what a phone sent to SmashPay and the answers. A
    message belongs to the phone that sent it (device_hash), not to a group: `from_group` is only
    the group's number, on purpose without a foreign key — a group that deletes itself must not
    delete the scam report about it, and a group's backup never carries any of this."""
    cur.execute(
        """CREATE TABLE IF NOT EXISTS support_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            fixed INTEGER NOT NULL DEFAULT 0,
            device_hash TEXT NOT NULL,
            from_group INTEGER,
            name TEXT NOT NULL DEFAULT '',
            info TEXT NOT NULL DEFAULT '',
            photo TEXT NOT NULL DEFAULT '',
            unread INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            closed_at TEXT NOT NULL DEFAULT ''
        )"""
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_support_device ON support_tickets(device_hash, id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_support_status ON support_tickets(status, updated_at)")
    cur.execute(
        """CREATE TABLE IF NOT EXISTS support_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES support_tickets(id) ON DELETE CASCADE,
            who TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        )"""
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_support_messages ON support_messages(ticket_id, id)")
    # What the owner wrote in /quan-tri → Hỗ trợ; Bông's other answers are in support.py.
    cur.execute(
        """CREATE TABLE IF NOT EXISTS support_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )"""
    )


def _ensure_data_rights_tables(cur) -> None:
    """Dữ liệu của người chơi (mẫu DL1–DL7, 22/12/2026).

    consents: the consent book, one row per answer, never edited (api/consents.py). data_requests:
    "Gửi yêu cầu khác", answered by the site owner in time. Both belong to a phone (device_hash);
    `from_group` is only a number, so a deleted group does not delete the proof, and no group
    backup carries them. member_wishes: a phone that only picked a name asks the Trưởng nhóm to
    correct it, delete its account number or take it out of the group."""
    cur.execute(
        """CREATE TABLE IF NOT EXISTS consents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_hash TEXT NOT NULL,
            purpose TEXT NOT NULL,
            action TEXT NOT NULL,
            age TEXT NOT NULL DEFAULT '',
            guardian TEXT NOT NULL DEFAULT '',
            version TEXT NOT NULL,
            place TEXT NOT NULL DEFAULT '',
            at TEXT NOT NULL
        )"""
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_consents_device ON consents(device_hash, purpose, id)")
    cur.execute(
        """CREATE TABLE IF NOT EXISTS data_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_hash TEXT NOT NULL,
            from_group INTEGER,
            name TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL,
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            first_due TEXT NOT NULL,
            due TEXT NOT NULL,
            more_reason TEXT NOT NULL DEFAULT '',
            reply TEXT NOT NULL DEFAULT '',
            unread INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            answered_at TEXT NOT NULL DEFAULT ''
        )"""
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_data_requests_device ON data_requests(device_hash, id)")
    cur.execute(
        """CREATE TABLE IF NOT EXISTS member_wishes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
            device_hash TEXT NOT NULL,
            kind TEXT NOT NULL,
            value TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL,
            closed_at TEXT NOT NULL DEFAULT '',
            closed_by TEXT NOT NULL DEFAULT ''
        )"""
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_member_wishes_group ON member_wishes(group_id, status)")


def _ensure_court_place_tables(cur) -> None:
    """Đợt 3 (mẫu SS1–SS3, ST7, ST8, 20/12/2026), behind features.court_partners (off).

    signups.partner_id: the partner court a sheet is played at (picked from the suggestions under
    "Sân / địa chỉ"); repeat sheets keep it. partners.lat / lng: the court's place, typed by the
    site owner, so a phone can sort courts near-to-far itself. court_holds.main = the request sent
    with "Tạo lịch · gửi yêu cầu đặt Sân N" (the sheet's own court, not an extra one).
    court_schedules: how the court keeps its bookings (ST7) — a Google Sheets link (sealed with
    SMASHPAY_PARTNER_SECRET_KEY), a file uploaded that day, or a notebook (asked at 16:00). Only
    free / taken per court-hour is kept, never what is written in a cell. `auto` = the rules of
    "Tự đăng giờ trống" (ST8). court_slots.auto = posted by the app from the schedule.
    court_push: the court owner's phones for "new request" / "schedule not read" / 16:00."""
    for table, column, ddl in (
        ("signups", "partner_id", "ALTER TABLE signups ADD COLUMN partner_id INTEGER DEFAULT NULL"),
        ("partners", "lat", "ALTER TABLE partners ADD COLUMN lat REAL DEFAULT NULL"),
        ("partners", "lng", "ALTER TABLE partners ADD COLUMN lng REAL DEFAULT NULL"),
        ("court_holds", "main", "ALTER TABLE court_holds ADD COLUMN main INTEGER NOT NULL DEFAULT 0"),
        ("court_slots", "auto", "ALTER TABLE court_slots ADD COLUMN auto INTEGER NOT NULL DEFAULT 0"),
        ("court_slots", "full_by", "ALTER TABLE court_slots ADD COLUMN full_by TEXT NOT NULL DEFAULT ''"),
        ("court_slots", "full_at", "ALTER TABLE court_slots ADD COLUMN full_at TEXT NOT NULL DEFAULT ''"),
        # Cách A (20/12/2026): a piece cut off a free window when a group booked part of it.
        ("court_slots", "split_of", "ALTER TABLE court_slots ADD COLUMN split_of INTEGER NOT NULL DEFAULT 0"),
    ):
        cur.execute(f"PRAGMA table_info({table})")
        have = {r[1] for r in cur.fetchall()}
        if have and column not in have:
            cur.execute(ddl)
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS court_schedules (
            partner_id INTEGER PRIMARY KEY,
            source TEXT NOT NULL DEFAULT '',
            link_sealed TEXT NOT NULL DEFAULT '',
            tab TEXT NOT NULL DEFAULT '',
            options TEXT NOT NULL DEFAULT '{}',
            grids TEXT NOT NULL DEFAULT '[]',
            read_at TEXT NOT NULL DEFAULT '',
            ok_at TEXT NOT NULL DEFAULT '',
            error TEXT NOT NULL DEFAULT '',
            confirmed_at TEXT NOT NULL DEFAULT '',
            auto TEXT NOT NULL DEFAULT '{}',
            paused TEXT NOT NULL DEFAULT '',
            asked_on TEXT NOT NULL DEFAULT '',
            warned_at TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS court_push (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            partner_id INTEGER NOT NULL,
            account_id INTEGER NOT NULL,
            endpoint TEXT NOT NULL UNIQUE,
            p256dh TEXT NOT NULL,
            auth TEXT NOT NULL,
            fails INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_court_push_partner ON court_push(partner_id);
        CREATE INDEX IF NOT EXISTS idx_signups_partner ON signups(partner_id) WHERE partner_id IS NOT NULL;
        """
    )


def _ensure_partner_page_columns(cur) -> None:
    """Đợt 3 (mẫu NP1, TT1): a distributor's / sponsor's own page. The partner is a row of
    `partners` (kind 'distributor' / 'sponsor'); a group-buy round or a monthly challenge points
    at it. challenge_codes.reported_at = a player said the code did not work (TT1 counts them)."""
    for table, column, ddl in (
        ("group_buy_rounds", "partner_id", "ALTER TABLE group_buy_rounds ADD COLUMN partner_id INTEGER DEFAULT NULL"),
        ("challenges", "partner_id", "ALTER TABLE challenges ADD COLUMN partner_id INTEGER DEFAULT NULL"),
        ("challenge_codes", "reported_at", "ALTER TABLE challenge_codes ADD COLUMN reported_at TEXT NOT NULL DEFAULT ''"),
    ):
        cur.execute(f"PRAGMA table_info({table})")
        if column not in {r[1] for r in cur.fetchall()}:
            cur.execute(ddl)


def _ensure_shop_tables(cur) -> None:
    """Đợt 3 (mẫu SH1–SH4): shops near the courts, behind features.shop_partners (off).

    A shop is a row of `partners` with kind = 'shop' (same paperwork as a court). shop_links holds
    its KiotViet connection — the secret sealed with SMASHPAY_PARTNER_SECRET_KEY, read only.
    shop_items: what the shop shows players (stock from KiotViet, or typed in for a service).
    shop_holds: "Giữ cầu ở shop" — paid at the counter, SmashPay never takes money.
    """
    for column, ddl in (
        ("near_note", "ALTER TABLE partners ADD COLUMN near_note TEXT NOT NULL DEFAULT ''"),
        ("open_until", "ALTER TABLE partners ADD COLUMN open_until TEXT NOT NULL DEFAULT '21:00'"),
    ):
        cur.execute("PRAGMA table_info(partners)")
        if column not in {r[1] for r in cur.fetchall()}:
            cur.execute(ddl)
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS shop_links (
            partner_id INTEGER PRIMARY KEY,
            provider TEXT NOT NULL DEFAULT 'kiotviet',
            retailer TEXT NOT NULL,
            client_id TEXT NOT NULL,
            secret_sealed TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ok',
            last_try_at TEXT NOT NULL DEFAULT '',
            last_ok_at TEXT NOT NULL DEFAULT '',
            last_error TEXT NOT NULL DEFAULT '',
            fails INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS shop_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            partner_id INTEGER NOT NULL,
            ext_id TEXT NOT NULL DEFAULT '',
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'other',
            unit TEXT NOT NULL DEFAULT '',
            price INTEGER NOT NULL DEFAULT 0,
            on_hand INTEGER DEFAULT NULL,
            shown INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            synced_at TEXT NOT NULL DEFAULT '',
            gone INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_shop_items_ext ON shop_items(partner_id, ext_id) WHERE ext_id != '';
        CREATE TABLE IF NOT EXISTS shop_holds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            partner_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            group_id INTEGER DEFAULT NULL,
            account_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            count INTEGER NOT NULL,
            unit_price INTEGER NOT NULL,
            day TEXT NOT NULL,
            pick_before TEXT NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL DEFAULT '',
            share_ok INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            decided_at TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE,
            FOREIGN KEY (item_id) REFERENCES shop_items(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_shop_holds_partner ON shop_holds(partner_id, status, day);
        CREATE INDEX IF NOT EXISTS idx_shop_holds_account ON shop_holds(account_id, status);
        """
    )


def _ensure_sport_tables(cur) -> None:
    """Đợt 3 (mẫu PB1–PB5): a second sport, behind features.multi_sport (off).

    groups.sports: '' = badminton only (every group before this), else "badminton,pickleball".
    matches.sport: each saved match belongs to one sport; Elo is worked out per sport.
    ball_batches / ball_usage: the pickleball ball stock. Balls last many evenings, so a
    session only pays for the balls that cracked or got lost (PB5); same arithmetic as the
    shuttle stock (shuttle_stock.allocate), its own tables so a session's shuttle usage and
    ball usage never replace each other.
    """
    for table, column, ddl in (
        ("groups", "sports", "ALTER TABLE groups ADD COLUMN sports TEXT NOT NULL DEFAULT ''"),
        ("matches", "sport", "ALTER TABLE matches ADD COLUMN sport TEXT NOT NULL DEFAULT 'badminton'"),
    ):
        cur.execute(f"PRAGMA table_info({table})")
        if column not in {r[1] for r in cur.fetchall()}:
            cur.execute(ddl)
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS ball_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            bought_on TEXT NOT NULL,
            brand TEXT NOT NULL DEFAULT '',
            boxes INTEGER NOT NULL,
            per_box INTEGER NOT NULL DEFAULT 3,
            price_per_box INTEGER NOT NULL,
            payer_id INTEGER DEFAULT NULL,
            closed_at TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (payer_id) REFERENCES members(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_ball_batches_group ON ball_batches(group_id, bought_on, id);
        CREATE TABLE IF NOT EXISTS ball_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            batch_id INTEGER NOT NULL,
            count INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            expense_id INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (batch_id) REFERENCES ball_batches(id) ON DELETE CASCADE,
            FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_ball_usage_session ON ball_usage(session_id);
        CREATE INDEX IF NOT EXISTS idx_matches_sport ON matches(group_id, sport, played_at);
        """
    )


def _ensure_court_partner_tables(cur) -> None:
    """Đợt 3 (mẫu ST1–ST9, rà 20/12/2026): partner courts that post empty court-hours, behind
    features.court_partners (off). Not group data: none of it goes into a group's backup.

    partners: one court business. It shows nothing until the site owner switches it on with a
    contract, its legal name and tax / household-business number and an approved price board
    (price_board, JSON). token = the link to its page; the page also needs the court owner's
    login (account_id), which the site owner approves (pending_account_id). Its bank account
    for deposits is checked by the site owner after every change (bank_status 'ok').
    court_slots: empty court-hours it posted. court_holds: a player's request to keep one;
    policy = the payment / refund rules copied when asked; phone is wiped PHONE_KEEP_DAYS after."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL DEFAULT 'court',
            name TEXT NOT NULL,
            legal_name TEXT NOT NULL DEFAULT '',
            tax_code TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT '',
            area TEXT NOT NULL DEFAULT '',
            maps_url TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            zalo TEXT NOT NULL DEFAULT '',
            messenger TEXT NOT NULL DEFAULT '',
            courts INTEGER NOT NULL DEFAULT 0,
            plan TEXT NOT NULL DEFAULT '',
            plan_price INTEGER NOT NULL DEFAULT 0,
            plan_until TEXT NOT NULL DEFAULT '',
            contract_on TEXT NOT NULL DEFAULT '',
            price_board TEXT NOT NULL DEFAULT '',
            price_board_at TEXT NOT NULL DEFAULT '',
            booking TEXT NOT NULL DEFAULT '',
            bank_id TEXT NOT NULL DEFAULT '',
            account_no TEXT NOT NULL DEFAULT '',
            account_name TEXT NOT NULL DEFAULT '',
            bank_status TEXT NOT NULL DEFAULT '',
            bank_changed_at TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            account_id INTEGER DEFAULT NULL,
            pending_account_id INTEGER DEFAULT NULL,
            token TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            approved_at TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS court_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            partner_id INTEGER NOT NULL,
            day TEXT NOT NULL,
            court TEXT NOT NULL,
            start TEXT NOT NULL,
            end TEXT NOT NULL,
            list_price INTEGER NOT NULL,
            price INTEGER NOT NULL,
            hide_at TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            views INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_court_slots_day ON court_slots(day, status);
        CREATE TABLE IF NOT EXISTS court_holds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            slot_id INTEGER NOT NULL,
            partner_id INTEGER NOT NULL,
            group_id INTEGER DEFAULT NULL,
            signup_id INTEGER DEFAULT NULL,
            account_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL DEFAULT '',
            day TEXT NOT NULL,
            court TEXT NOT NULL,
            start TEXT NOT NULL,
            end TEXT NOT NULL,
            price INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            deposit INTEGER NOT NULL DEFAULT 0,
            policy TEXT NOT NULL DEFAULT '',
            pay_note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'requested',
            requested_at TEXT NOT NULL,
            confirmed_at TEXT NOT NULL DEFAULT '',
            pay_deadline TEXT NOT NULL DEFAULT '',
            claimed_at TEXT NOT NULL DEFAULT '',
            held_at TEXT NOT NULL DEFAULT '',
            closed_at TEXT NOT NULL DEFAULT '',
            close_reason TEXT NOT NULL DEFAULT '',
            reported_at TEXT NOT NULL DEFAULT '',
            added_to_signup INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (slot_id) REFERENCES court_slots(id) ON DELETE CASCADE,
            FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_court_holds_partner ON court_holds(partner_id, status);
        CREATE INDEX IF NOT EXISTS idx_court_holds_account ON court_holds(account_id, status);
        CREATE INDEX IF NOT EXISTS idx_court_holds_signup ON court_holds(signup_id);
        """
    )


def _ensure_wave2_tables(cur) -> None:
    """Đợt 2 (19/12/2026, owner approved mockups P, C, O, I).

    Hộ chiếu trình độ: an account chooses to send its level along when it signs up with
    another group (account_profiles.passport_share, off by default); the sign-up entry and the
    guest member created from it remember the account (never returned by any API) so that
    group's votes count toward it, and the member keeps the level seen that night for the
    pairing seed. Thử thách tháng: one sponsored challenge per month, its entries and gift codes
    (no group_id: never in a group backup). Mua chung cầu: rounds with a distributor, their
    shuttle types and each group's order (the recipient's phone is wiped after delivery).
    """
    for table, cols in (
        ("account_profiles", (("passport_share", "INTEGER NOT NULL DEFAULT 0"),)),
        ("signup_entries", (("passport_account", "INTEGER DEFAULT NULL"),)),
        ("members", (("passport_account", "INTEGER DEFAULT NULL"), ("passport_level", "TEXT NOT NULL DEFAULT ''"))),
    ):
        cur.execute(f"PRAGMA table_info({table})")
        have = {r[1] for r in cur.fetchall()}
        if not have:
            continue
        for name, ddl in cols:
            if name not in have:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
    cur.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_members_passport ON members(passport_account) WHERE passport_account IS NOT NULL;
        CREATE TABLE IF NOT EXISTS challenges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL DEFAULT '',
            goal INTEGER NOT NULL DEFAULT 8,
            sponsor TEXT NOT NULL DEFAULT '',
            prize TEXT NOT NULL DEFAULT '',
            use_at TEXT NOT NULL DEFAULT '',
            valid_until TEXT NOT NULL DEFAULT '',
            sponsor_url TEXT NOT NULL DEFAULT '',
            terms_url TEXT NOT NULL DEFAULT '',
            notice_no TEXT NOT NULL DEFAULT '',
            contract_on TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS challenge_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            challenge_id INTEGER NOT NULL REFERENCES challenges(id) ON DELETE CASCADE,
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'joined',
            joined_at TEXT NOT NULL,
            reached_at TEXT DEFAULT NULL,
            decided_at TEXT DEFAULT NULL,
            devices TEXT NOT NULL DEFAULT '',
            UNIQUE (challenge_id, account_id)
        );
        CREATE TABLE IF NOT EXISTS challenge_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            challenge_id INTEGER NOT NULL REFERENCES challenges(id) ON DELETE CASCADE,
            code TEXT NOT NULL,
            entry_id INTEGER DEFAULT NULL REFERENCES challenge_entries(id) ON DELETE SET NULL,
            given_at TEXT DEFAULT NULL,
            UNIQUE (challenge_id, code)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_challenge_codes_entry ON challenge_codes(entry_id) WHERE entry_id IS NOT NULL;
        CREATE TABLE IF NOT EXISTS group_buy_rounds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seller TEXT NOT NULL DEFAULT '',
            seller_legal TEXT NOT NULL DEFAULT '',
            seller_tax TEXT NOT NULL DEFAULT '',
            seller_policy_url TEXT NOT NULL DEFAULT '',
            fee_pct REAL NOT NULL DEFAULT 0,
            close_at TEXT NOT NULL,
            deliver_from TEXT NOT NULL DEFAULT '',
            deliver_to TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL,
            closed_at TEXT DEFAULT NULL
        );
        CREATE TABLE IF NOT EXISTS group_buy_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            round_id INTEGER NOT NULL REFERENCES group_buy_rounds(id) ON DELETE CASCADE,
            brand TEXT NOT NULL,
            price_per_tube INTEGER NOT NULL,
            box_tubes INTEGER NOT NULL DEFAULT 50,
            per_tube INTEGER NOT NULL DEFAULT 12
        );
        CREATE TABLE IF NOT EXISTS group_buy_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            round_id INTEGER NOT NULL REFERENCES group_buy_rounds(id) ON DELETE CASCADE,
            item_id INTEGER NOT NULL REFERENCES group_buy_items(id) ON DELETE CASCADE,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            tubes INTEGER NOT NULL,
            venue TEXT NOT NULL DEFAULT '',
            deliver_on TEXT NOT NULL DEFAULT '',
            recipient TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            consent_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ordered',
            actor TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            delivered_at TEXT DEFAULT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_group_buy_one_order ON group_buy_orders(round_id, group_id) WHERE status IN ('ordered', 'confirmed', 'delivered');
        CREATE INDEX IF NOT EXISTS idx_group_buy_orders_group ON group_buy_orders(group_id, round_id);
        """
    )


def _ensure_advisor_tiktok_tables(cur) -> None:
    """19/12/2026: one TikTok Shop link per advisor product (api/tiktok_links.py) and the
    listings the app found for them (api/tiktok_feed.py). Not tied to any group: never in a
    group backup."""
    from api import tiktok_feed

    tiktok_feed.ensure_tables(cur)


def _ensure_advisor_image_tables(cur) -> None:
    """19/12/2026: the brand's own photo of each advisor product (api/advisor_images.py). One
    row per product (pkey = advisor_feed.product_key). The file sits in DATA_DIR/advisor_images.
    Not tied to any group: never in a group backup."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS advisor_images (
            pkey TEXT PRIMARY KEY,
            brand TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'none',
            page TEXT NOT NULL DEFAULT '',
            src TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            file TEXT NOT NULL DEFAULT '',
            bytes INTEGER NOT NULL DEFAULT 0,
            width INTEGER NOT NULL DEFAULT 0,
            height INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            checked_at TEXT,
            removed_at TEXT
        )
        """
    )
    # 25/12/2026: `big` = the copy the player zooms into; `rules` = which RULES found the row.
    cur.execute("PRAGMA table_info(advisor_images)")
    columns = {row[1] for row in cur.fetchall()}
    if "big" not in columns:
        cur.execute("ALTER TABLE advisor_images ADD COLUMN big TEXT NOT NULL DEFAULT ''")
    if "rules" not in columns:
        cur.execute("ALTER TABLE advisor_images ADD COLUMN rules INTEGER NOT NULL DEFAULT 0")


def _ensure_leader_offer_tables(cur) -> None:
    """19/12/2026 (mockup V6): a Trưởng nhóm offers the seat to one phone; nothing changes
    until that phone presses "Nhận". `after` = owner (stay Phó nhóm) / member / leave."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS leader_offers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            from_token TEXT NOT NULL,
            to_token TEXT NOT NULL,
            after TEXT NOT NULL DEFAULT 'owner',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            answered_at TEXT
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_leader_offers_group ON leader_offers(group_id, status)")


def _ensure_pay_mark_tables(cur) -> None:
    """19/12/2026 (mockups R1–R4): a mark taken back always says who, when and why, so the
    person who paid sees it. One row per transfer (session, from, to): the latest wins.
    Transfers are keyed like settlement_claims because settlement rows are rebuilt when
    the amounts change."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS settlement_unmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            from_member_id INTEGER NOT NULL,
            to_member_id INTEGER NOT NULL,
            amount INTEGER NOT NULL DEFAULT 0,
            by_name TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_settlement_unmarks_session ON settlement_unmarks(session_id)")


def _ensure_name_claim_tables(cur) -> None:
    """"Tôi là Hoàng" (15/12/2026): a logged-in person takes a name in a group and a host
    confirms it once. From then on only that person changes the account money for that name
    is sent to. `prev_bank` is the name's account as it was when the host said yes, so
    taking the claim away puts it back. One open claim per person per group, one confirmed
    person per name. `account_identities.hint` is the login's e-mail with the middle hidden
    (h•••g@gmail.com): the full address is never stored."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS name_claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'pending',
            device_hash TEXT NOT NULL DEFAULT '',
            device_joined_at TEXT,
            created_at TEXT NOT NULL,
            decided_at TEXT,
            decided_by TEXT NOT NULL DEFAULT '',
            bank_self INTEGER NOT NULL DEFAULT 0,
            bank_set_at TEXT,
            prev_bank TEXT NOT NULL DEFAULT ''
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_name_claims_one_open
            ON name_claims(group_id, account_id) WHERE status IN ('pending', 'approved');
        CREATE UNIQUE INDEX IF NOT EXISTS idx_name_claims_one_owner
            ON name_claims(group_id, member_id) WHERE status = 'approved';
        CREATE INDEX IF NOT EXISTS idx_name_claims_group ON name_claims(group_id, status);
        """
    )
    cur.execute("PRAGMA table_info(account_identities)")
    if "hint" not in {row["name"] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE account_identities ADD COLUMN hint TEXT NOT NULL DEFAULT ''")


def _ensure_one_pending_redemption(cur) -> None:
    """Two orders sent at the same moment both passed the "no order waiting" check and spent
    the same points twice. The database now refuses the second one."""
    try:
        cur.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_shuttle_redemptions_one_pending "
            "ON shuttle_redemptions(group_id) WHERE status = 'pending'"
        )
    except (sqlite3.OperationalError, sqlite3.IntegrityError):
        pass  # no such table yet, or old doubles: the route's own check still applies


def _ensure_self_item_columns(cur) -> None:
    """A drink/snack someone added for themselves from the public pay page.

    Still a normal expense (so the calculator, fund and money log stay unchanged).
    added_device is sha256(device key)[:16], never the raw key.
    """
    cur.execute("PRAGMA table_info(expenses)")
    cols = {row[1] for row in cur.fetchall()}
    if "added_by" not in cols:
        cur.execute("ALTER TABLE expenses ADD COLUMN added_by INTEGER DEFAULT NULL")
    if "added_via" not in cols:
        cur.execute("ALTER TABLE expenses ADD COLUMN added_via TEXT NOT NULL DEFAULT ''")
    if "added_at" not in cols:
        cur.execute("ALTER TABLE expenses ADD COLUMN added_at TEXT DEFAULT NULL")
    if "added_device" not in cols:
        cur.execute("ALTER TABLE expenses ADD COLUMN added_device TEXT NOT NULL DEFAULT ''")


def _ensure_monetization_tables(cur) -> None:
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS monetization_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            target_id TEXT NOT NULL DEFAULT '',
            group_id INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_monetization_events_created ON monetization_events(created_at);
        CREATE INDEX IF NOT EXISTS idx_monetization_events_type ON monetization_events(event_type, target_id);

        -- Owner-editable settings (e.g. monetization config) kept in the DB so a
        -- Botkeep "Merge files" sync never overwrites what the admin saved.
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        -- Courts/shops asking to buy the in-app ad slot ("Đặt quảng cáo"). Only the
        -- site owner reads these from /#admin-stats; no IP or device data is stored.
        CREATE TABLE IF NOT EXISTS ad_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            package_id TEXT NOT NULL DEFAULT '',
            package_label TEXT NOT NULL DEFAULT '',
            price INTEGER NOT NULL DEFAULT 0,
            message TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_ad_requests_status ON ad_requests(status, created_at);

        -- Group owners asking to upgrade their group to PRO. The admin matches the bank
        -- transfer by transfer_note (snapshotted, since invite codes can be rotated).
        CREATE TABLE IF NOT EXISTS pro_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            group_name TEXT NOT NULL DEFAULT '',
            plan_id TEXT NOT NULL DEFAULT '',
            plan_label TEXT NOT NULL DEFAULT '',
            price INTEGER NOT NULL DEFAULT 0,
            days INTEGER NOT NULL DEFAULT 0,
            contact TEXT NOT NULL DEFAULT '',
            transfer_note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_pro_requests_status ON pro_requests(status, created_at);
        CREATE INDEX IF NOT EXISTS idx_pro_requests_group ON pro_requests(group_id, status);
        """
    )


def _ensure_match_tables(cur) -> None:
    """Match results saved from the scoreboard; player ratings (Elo) are rebuilt from
    these rows on every read, so deleting a match re-rates everyone automatically.
    played_at is Vietnam local time 'YYYY-MM-DD HH:MM:SS'. a2/b2 are NULL in singles."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            played_at TEXT NOT NULL,
            a1_id INTEGER NOT NULL,
            a2_id INTEGER DEFAULT NULL,
            b1_id INTEGER NOT NULL,
            b2_id INTEGER DEFAULT NULL,
            sets_a INTEGER NOT NULL DEFAULT 0,
            sets_b INTEGER NOT NULL DEFAULT 0,
            set_scores TEXT NOT NULL DEFAULT '[]',
            winner TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (a1_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (a2_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (b1_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (b2_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_matches_group ON matches(group_id, played_at, id);
        """
    )
    # Which device saved a match and when (VN time), so that device can undo a
    # mistaken save for a few minutes without the owner. NULL for matches saved
    # before this column existed and for matches written by the mini tournament.
    # friendly = 1: a "giao hữu" match, kept in the history but never moving anyone's Elo
    # (12/2026, so a weaker player can play a stronger one without losing points).
    for stmt in (
        "ALTER TABLE matches ADD COLUMN saved_by TEXT DEFAULT NULL",
        "ALTER TABLE matches ADD COLUMN saved_at TEXT DEFAULT NULL",
        "ALTER TABLE matches ADD COLUMN friendly INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass


def _ensure_tournament_tables(cur) -> None:
    """Mini tournaments (Giải mini). Teams and matches live in `data` (JSON, see
    tournament.py); results saved to the group's Elo keep their matches.id there."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS tournaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            mode TEXT NOT NULL DEFAULT 'doubles',
            points INTEGER NOT NULL DEFAULT 21,
            with_final INTEGER NOT NULL DEFAULT 1,
            save_elo INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'open',
            data TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_tournaments_group ON tournaments(group_id, status, id);
        """
    )


def _ensure_open_tour_tables(cur) -> None:
    """Giải mở có lệ phí (open_tour.py). Anyone with /?giai=<token> registers; the fee goes
    to receiver_member_id's account. A drawn event keeps its knockout bracket as JSON in
    open_tour_events.bracket (same shape as tournaments.data). `contact` is only ever shown
    to the organising group."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS open_tours (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            token TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            starts_on TEXT NOT NULL,
            start_time TEXT NOT NULL DEFAULT '',
            venue TEXT NOT NULL DEFAULT '',
            reg_deadline TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            receiver_member_id INTEGER DEFAULT NULL,
            points INTEGER NOT NULL DEFAULT 21,
            third_place INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'open',
            unlocked INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (receiver_member_id) REFERENCES members(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_open_tours_group ON open_tours(group_id, starts_on);

        CREATE TABLE IF NOT EXISTS open_tour_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tour_id INTEGER NOT NULL,
            position INTEGER NOT NULL DEFAULT 0,
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'doubles',
            fee INTEGER NOT NULL DEFAULT 0,
            max_entries INTEGER NOT NULL DEFAULT 0,
            bracket TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (tour_id) REFERENCES open_tours(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_open_tour_events_tour ON open_tour_events(tour_id, position);

        CREATE TABLE IF NOT EXISTS open_tour_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tour_id INTEGER NOT NULL,
            event_id INTEGER NOT NULL,
            player1 TEXT NOT NULL,
            player2 TEXT NOT NULL DEFAULT '',
            club TEXT NOT NULL DEFAULT '',
            contact TEXT NOT NULL DEFAULT '',
            entry_key TEXT NOT NULL,
            device_key TEXT NOT NULL DEFAULT '',
            fee INTEGER NOT NULL DEFAULT 0,
            paid_amount INTEGER NOT NULL DEFAULT 0,
            paid_at TEXT DEFAULT NULL,
            seed INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (tour_id) REFERENCES open_tours(id) ON DELETE CASCADE,
            FOREIGN KEY (event_id) REFERENCES open_tour_events(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_open_tour_entries_event ON open_tour_entries(event_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_open_tour_entries_tour ON open_tour_entries(tour_id, device_key);
        """
    )
    # Court schedule (0 courts = no schedule) and the organiser's sponsors (JSON list).
    for stmt in (
        "ALTER TABLE open_tours ADD COLUMN courts INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE open_tours ADD COLUMN match_minutes INTEGER NOT NULL DEFAULT 20",
        "ALTER TABLE open_tours ADD COLUMN sponsors TEXT NOT NULL DEFAULT '[]'",
        # Referee link /?trongtai=<ref_token>: call matches to courts and enter scores.
        "ALTER TABLE open_tours ADD COLUMN ref_token TEXT",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.execute("CREATE INDEX IF NOT EXISTS idx_open_tours_ref ON open_tours(ref_token)")
    # Web Push for players who closed the page (12/2026): one row per phone per tournament.
    # Which entries are this phone's is worked out from open_tour_entries.device_key, so the
    # key itself is never stored again. `sent` = the last alert keys sent (JSON list).
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS open_tour_push (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tour_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            endpoint TEXT NOT NULL,
            p256dh TEXT NOT NULL,
            auth TEXT NOT NULL,
            sent TEXT NOT NULL DEFAULT '[]',
            fails INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (tour_id) REFERENCES open_tours(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_open_tour_push_one ON open_tour_push(tour_id, device_hash)")


def _ensure_fund_tables(cur) -> None:
    """Group fund (quỹ nhóm). Every row is a signed amount:
    - deposit (member_id set, > 0) and withdraw (member_id set, < 0) move the member's
      balance and the cash the holder keeps;
    - session rows (session_id set) record a session paid through the fund: member rows
      change only that member's balance, the row with member_id NULL changes only the cash
      (what the holder paid out of the fund).
    So the cash always equals the sum of the member balances."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS fund_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER DEFAULT NULL,
            kind TEXT NOT NULL,
            amount INTEGER NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            entry_date TEXT NOT NULL,
            session_id INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_fund_group ON fund_entries(group_id, entry_date, id);
        CREATE INDEX IF NOT EXISTS idx_fund_session ON fund_entries(session_id);
        CREATE TABLE IF NOT EXISTS fund_settings (
            group_id INTEGER PRIMARY KEY,
            holder_member_id INTEGER DEFAULT NULL,
            monthly_amount INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (holder_member_id) REFERENCES members(id) ON DELETE SET NULL
        );
        """
    )
    # 8.1: a transfer to the holder that came in more / less than asked leaves the
    # difference on the payer's balance; settlement_id ties that row to the transfer
    # so un-marking it takes the row away again.
    cur.execute("PRAGMA table_info(fund_entries)")
    if "settlement_id" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE fund_entries ADD COLUMN settlement_id INTEGER DEFAULT NULL")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fund_settlement ON fund_entries(settlement_id)")
    for column, ddl in (
        ("fund_applied_at", "ALTER TABLE sessions ADD COLUMN fund_applied_at TEXT DEFAULT NULL"),
        ("fund_marked_ids", "ALTER TABLE sessions ADD COLUMN fund_marked_ids TEXT NOT NULL DEFAULT '[]'"),
    ):
        cur.execute("PRAGMA table_info(sessions)")
        if column not in {row[1] for row in cur.fetchall()}:
            cur.execute(ddl)
    # Sổ quỹ link (/?quy=<token>): one link for the whole group, each phone picks one
    # name and then sees only that member's fund (fund_viewers: one name per phone,
    # one phone per name). fund_claims: "Mình đã chuyển" reports the holder confirms.
    cur.execute("PRAGMA table_info(fund_settings)")
    if "share_token" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE fund_settings ADD COLUMN share_token TEXT DEFAULT NULL")
    cur.executescript(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_fund_share_token ON fund_settings(share_token);
        CREATE TABLE IF NOT EXISTS fund_viewers (
            group_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            device_key TEXT NOT NULL,
            claimed_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            last_seen_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (group_id, member_id),
            UNIQUE (group_id, device_key),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS fund_claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            entry_id INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (entry_id) REFERENCES fund_entries(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_fund_claims_group ON fund_claims(group_id, status);
        """
    )
    # Soát tiền 20/12/2026 (B02): picking the treasurer's name on the Sổ quỹ link no longer
    # makes a phone the treasurer. The treasurer writes the fund from a phone the Trưởng / Phó
    # nhóm vouched for ("Đúng máy của Lan"), or whose login holds that name. vouched_at = when.
    # The treasurer's phone that was already writing before this change keeps its rights.
    cur.execute("PRAGMA table_info(fund_viewers)")
    if "vouched_at" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE fund_viewers ADD COLUMN vouched_at TEXT DEFAULT NULL")
        cur.execute(
            """
            UPDATE fund_viewers SET vouched_at = claimed_at
            WHERE EXISTS (
                SELECT 1 FROM fund_settings f
                WHERE f.group_id = fund_viewers.group_id AND f.holder_member_id = fund_viewers.member_id
            )
            """
        )
    # 18/12/2026 (mẫu Q1–Q4): a deposit / withdrawal the treasurer, Trưởng or Phó nhóm types
    # in for someone waits for that person to say it is right (api/fund_confirm.py).
    # confirm: '' (nothing to confirm: older rows, the member's own report, SePay), 'pending',
    # 'confirmed', 'auto' (no answer in 7 days), 'disputed'. confirm_by: 'member', or 'leader' /
    # 'deputy' when the writer typed it in for themself. added_device = sha256(device key)[:16]
    # of the phone that wrote it (that phone never confirms it).
    cur.execute("PRAGMA table_info(fund_entries)")
    fund_cols = {row[1] for row in cur.fetchall()}
    for column, ddl in (
        ("confirm", "TEXT NOT NULL DEFAULT ''"),
        ("confirm_by", "TEXT NOT NULL DEFAULT ''"),
        ("source", "TEXT NOT NULL DEFAULT ''"),
        ("added_by", "TEXT NOT NULL DEFAULT ''"),
        ("added_role", "TEXT NOT NULL DEFAULT ''"),
        ("added_device", "TEXT NOT NULL DEFAULT ''"),
        ("asked_at", "TEXT DEFAULT NULL"),
        ("confirmed_at", "TEXT DEFAULT NULL"),
        ("dispute_amount", "INTEGER DEFAULT NULL"),
        ("dispute_note", "TEXT NOT NULL DEFAULT ''"),
        ("disputed_at", "TEXT DEFAULT NULL"),
        ("reply_note", "TEXT NOT NULL DEFAULT ''"),
        ("fixed_from", "INTEGER DEFAULT NULL"),
    ):
        if column not in fund_cols:
            cur.execute(f"ALTER TABLE fund_entries ADD COLUMN {column} {ddl}")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fund_confirm ON fund_entries(group_id, confirm)")


def _ensure_shuttle_tables(cur) -> None:
    """Shuttle stock (kho cầu). A batch is tubes someone bought for the group; a usage row
    is shuttles of one batch taken by a session, through the shuttle expense it created
    (deleting that expense or the session gives the shuttles back to the stock)."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS shuttle_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            bought_on TEXT NOT NULL,
            brand TEXT NOT NULL DEFAULT '',
            tubes INTEGER NOT NULL,
            per_tube INTEGER NOT NULL DEFAULT 12,
            price_per_tube INTEGER NOT NULL,
            payer_id INTEGER DEFAULT NULL,
            closed_at TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (payer_id) REFERENCES members(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_shuttle_batches_group ON shuttle_batches(group_id, bought_on, id);
        CREATE TABLE IF NOT EXISTS shuttle_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            batch_id INTEGER NOT NULL,
            count INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            expense_id INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (batch_id) REFERENCES shuttle_batches(id) ON DELETE CASCADE,
            FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_shuttle_usage_group ON shuttle_usage(group_id, batch_id);
        CREATE INDEX IF NOT EXISTS idx_shuttle_usage_session ON shuttle_usage(session_id);
        """
    )
    # 18/12/2026: shuttles already gone from a tube before it was recorded and not charged
    # to any session (practice, lent, broken) — they just leave the stock.
    cur.execute("PRAGMA table_info(shuttle_batches)")
    if "spent_before" not in {r[1] for r in cur.fetchall()}:
        cur.execute("ALTER TABLE shuttle_batches ADD COLUMN spent_before INTEGER NOT NULL DEFAULT 0")


def _ensure_autopay_tables(cur) -> None:
    """Tự đánh dấu khi tiền về: a SePay webhook per receiving member (bank_hooks), stable
    payment codes "SP" + 8 digits put in transfer notes (pay_codes), and the transfers that
    carried one of our codes (bank_events: amount, time, code and what was marked only,
    never the bank's description, balance or the sender's account)."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS bank_hooks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            hook_token TEXT NOT NULL UNIQUE,
            api_key TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_event_at TEXT DEFAULT NULL,
            UNIQUE (group_id, member_id),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS pay_codes (
            code TEXT PRIMARY KEY,
            group_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            ref TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (group_id, kind, ref),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS bank_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hook_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            sepay_id TEXT NOT NULL,
            amount INTEGER NOT NULL,
            code TEXT NOT NULL DEFAULT '',
            result TEXT NOT NULL DEFAULT 'pending',
            detail TEXT NOT NULL DEFAULT '',
            received_at TEXT NOT NULL,
            UNIQUE (hook_id, sepay_id),
            FOREIGN KEY (hook_id) REFERENCES bank_hooks(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_bank_events_group ON bank_events(group_id, id);
        """
    )


def _ensure_signup_tables(cur) -> None:
    """Sign-up sheets for an upcoming session. Players open /?dk=<token> (no group
    access needed), type a name and get a place or the waiting list. device_key lets the
    same browser cancel its own entry; the group can remove anyone."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS signups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            token TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            starts_at TEXT NOT NULL,
            venue TEXT NOT NULL DEFAULT '',
            slots INTEGER NOT NULL DEFAULT 0,
            guest_fee INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open',
            session_id INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_signups_group ON signups(group_id, starts_at);
        CREATE TABLE IF NOT EXISTS signup_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            signup_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            name_key TEXT NOT NULL,
            device_key TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now', 'localtime')),
            FOREIGN KEY (signup_id) REFERENCES signups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_signup_entries ON signup_entries(signup_id, id);
        """
    )
    # Weekly sheets: repeat_weekly opens next week's sheet by itself (next_id points to it),
    # and an old link follows the chain to the nearest evening that has not passed yet.
    cur.execute("PRAGMA table_info(signups)")
    columns = {row[1] for row in cur.fetchall()}
    if "repeat_weekly" not in columns:
        cur.execute("ALTER TABLE signups ADD COLUMN repeat_weekly INTEGER NOT NULL DEFAULT 0")
    if "next_id" not in columns:
        cur.execute("ALTER TABLE signups ADD COLUMN next_id INTEGER DEFAULT NULL")
    # promoted_at: when a name moved up from the waiting list (someone cancelled, or the
    # organiser added places), so the page can say "you have a place now".
    cur.execute("PRAGMA table_info(signup_entries)")
    entry_columns = {row[1] for row in cur.fetchall()}
    if "promoted_at" not in entry_columns:
        cur.execute("ALTER TABLE signup_entries ADD COLUMN promoted_at TEXT DEFAULT NULL")
    # Cọc giữ chỗ: the sheet asks `deposit` per place, paid by VietQR straight into the
    # account of deposit_member_id (the app never holds money). The organiser ticks who
    # paid (paid_amount = the deposit at that moment); turning the sheet into a session
    # records those as session_prepayments, which count toward what each player owes.
    if "paid_amount" not in entry_columns:
        cur.execute("ALTER TABLE signup_entries ADD COLUMN paid_amount INTEGER NOT NULL DEFAULT 0")
    # Đợt 8.10: a friend someone signed up with them (one seat each; their money goes onto
    # the registrant's bill). Points at the registrant's entry.
    if "with_entry_id" not in entry_columns:
        cur.execute("ALTER TABLE signup_entries ADD COLUMN with_entry_id INTEGER DEFAULT NULL")
    if "opened_by" not in columns:  # sha256(device_key)[:16] of the phone that opened the sheet
        cur.execute("ALTER TABLE signups ADD COLUMN opened_by TEXT NOT NULL DEFAULT ''")
    if "deposit" not in columns:
        cur.execute("ALTER TABLE signups ADD COLUMN deposit INTEGER NOT NULL DEFAULT 0")
    if "deposit_member_id" not in columns:
        cur.execute("ALTER TABLE signups ADD COLUMN deposit_member_id INTEGER DEFAULT NULL")
    # Không khí nhóm: level ('' / any / new / mid / good) and comma-separated tags.
    if "level" not in columns:
        cur.execute("ALTER TABLE signups ADD COLUMN level TEXT NOT NULL DEFAULT ''")
    if "tags" not in columns:
        cur.execute("ALTER TABLE signups ADD COLUMN tags TEXT NOT NULL DEFAULT ''")
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS session_prepayments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            from_member_id INTEGER NOT NULL,
            to_member_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (from_member_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (to_member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_session_prepayments ON session_prepayments(session_id);
        """
    )


def _ensure_session_passes(cur) -> None:
    """Thẻ 10 buổi / gói tháng (Đợt 5.4). Uses are worked out from the sessions each time
    (session_passes.allocate); only the host's "không trừ thẻ buổi này" is stored."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS session_passes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            to_member_id INTEGER NOT NULL,
            kind TEXT NOT NULL DEFAULT 'count',
            uses INTEGER NOT NULL DEFAULT 0,
            price INTEGER NOT NULL DEFAULT 0,
            starts_on TEXT NOT NULL,
            ends_on TEXT,
            closed_on TEXT,
            paid_at TEXT,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (to_member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_session_passes_group ON session_passes(group_id, member_id);
        CREATE TABLE IF NOT EXISTS session_pass_skips (
            pass_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            PRIMARY KEY (pass_id, session_id),
            FOREIGN KEY (pass_id) REFERENCES session_passes(id) ON DELETE CASCADE,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """
    )


def _ensure_keo_tables(cur) -> None:
    """Tìm kèo cho người lạ (Đợt 5.5): listed sheets, join requests, blocks, reports."""
    cur.execute("PRAGMA table_info(signups)")
    if "keo_token" not in {row["name"] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE signups ADD COLUMN keo_token TEXT DEFAULT NULL")
    cur.executescript(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_signups_keo_token ON signups(keo_token) WHERE keo_token IS NOT NULL;
        CREATE TABLE IF NOT EXISTS keo_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            signup_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            name_key TEXT NOT NULL,
            gender TEXT NOT NULL DEFAULT '',
            level TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            contact TEXT NOT NULL DEFAULT '',
            device_key TEXT NOT NULL,
            device_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            entry_id INTEGER DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            decided_at TEXT DEFAULT NULL,
            FOREIGN KEY (signup_id) REFERENCES signups(id) ON DELETE CASCADE,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_keo_requests_sheet ON keo_requests(signup_id, status);
        CREATE INDEX IF NOT EXISTS idx_keo_requests_device ON keo_requests(device_hash, status);
        CREATE TABLE IF NOT EXISTS keo_blocks (
            group_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (group_id, device_hash),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS keo_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            signup_id INTEGER NOT NULL,
            ip_hash TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT 'other',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (signup_id) REFERENCES signups(id) ON DELETE CASCADE
        );
        """
    )
    # Đợt 8.9: known players let in without waiting; one day's postings per group.
    cur.execute("PRAGMA table_info(keo_requests)")
    if "auto" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE keo_requests ADD COLUMN auto INTEGER NOT NULL DEFAULT 0")
    cur.execute("PRAGMA table_info(signups)")
    if "keo_listed_at" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE signups ADD COLUMN keo_listed_at TEXT DEFAULT NULL")


def _ensure_referral_gifts(cur) -> None:
    """Mời nhóm khác, cả hai được quà (Đợt 5.6): one row per invited group, ever."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS referral_gifts (
            referred_group_id INTEGER PRIMARY KEY,
            referrer_group_id INTEGER NOT NULL,
            days INTEGER NOT NULL,
            granted_at TEXT NOT NULL,
            referred_until TEXT NOT NULL DEFAULT '',
            referrer_until TEXT NOT NULL DEFAULT ''
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_referral_gifts_referrer ON referral_gifts(referrer_group_id, granted_at)")
    # Only groups created from the day this version first ran count as "new": groups that
    # came from a ?ref= link earlier keep the old reward (when they pay for PRO).
    cur.execute(
        "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('referral_gift_since', datetime('now', 'localtime'))"
    )


def _ensure_shuttle_split_column(cur) -> None:
    """Đợt 8.3: sessions.shuttle_by_matches = 1 shares shuttles by matches played."""
    cur.execute("PRAGMA table_info(sessions)")
    if "shuttle_by_matches" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE sessions ADD COLUMN shuttle_by_matches INTEGER NOT NULL DEFAULT 0")


def _ensure_checkin_tables(cur) -> None:
    """Đợt 8.6: optional play times on a session ("HH:MM", '' = not set; they bound the QR
    check-in window and give Nhìn lại real hours played) and the QR check-ins themselves.
    One row per person per session; device_hash = sha256(device key)[:16], one phone one name."""
    cur.execute("PRAGMA table_info(sessions)")
    cols = {row[1] for row in cur.fetchall()}
    if "start_time" not in cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN start_time TEXT NOT NULL DEFAULT ''")
    if "end_time" not in cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN end_time TEXT NOT NULL DEFAULT ''")
    if "checkin_token" not in cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN checkin_token TEXT DEFAULT NULL")
    cur.executescript(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_sessions_checkin_token ON sessions(checkin_token);
        CREATE TABLE IF NOT EXISTS session_checkins (
            session_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            checked_at TEXT NOT NULL,
            new_name INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (session_id, member_id),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_checkins_device ON session_checkins(session_id, device_hash);
        """
    )
    # 17/12/2026: the QR changes every 30 s (key per session, never sent out), and a check-in
    # that looks like one person marking another is flagged for the host ('' / 'name:<id>' /
    # 'device'); `joined` = the check-in is what put the person in the session.
    if "checkin_secret" not in cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN checkin_secret TEXT DEFAULT NULL")
    cur.execute("PRAGMA table_info(session_checkins)")
    check_cols = {row[1] for row in cur.fetchall()}
    if "flag" not in check_cols:
        cur.execute("ALTER TABLE session_checkins ADD COLUMN flag TEXT NOT NULL DEFAULT ''")
    if "joined" not in check_cols:
        cur.execute("ALTER TABLE session_checkins ADD COLUMN joined INTEGER NOT NULL DEFAULT 0")


def _ensure_money_log_tables(cur) -> None:
    """Đợt 8.7: per-session money snapshot, the money log (kept after a session is deleted),
    and the host's time-limited unlock of an old session."""
    cur.execute("PRAGMA table_info(sessions)")
    cols = {row[1] for row in cur.fetchall()}
    if "unlocked_until" not in cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN unlocked_until TEXT DEFAULT NULL")
    if "unlock_reason" not in cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN unlock_reason TEXT NOT NULL DEFAULT ''")
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS money_snapshots (
            session_id INTEGER PRIMARY KEY,
            data TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS money_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            session_id INTEGER,
            session_title TEXT NOT NULL DEFAULT '',
            played_at TEXT NOT NULL DEFAULT '',
            at TEXT NOT NULL,
            actor TEXT NOT NULL DEFAULT '',
            lines TEXT NOT NULL DEFAULT '[]',
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_money_log_group ON money_log(group_id, id);
        CREATE INDEX IF NOT EXISTS idx_money_log_session ON money_log(session_id, id);
        """
    )


def _ensure_level_vote_table(cur) -> None:
    """Đợt 8.8: how people who played with a guest rated the level shown for them."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS level_votes (
            session_id INTEGER NOT NULL,
            guest_member_id INTEGER NOT NULL,
            voter_member_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            shown_level TEXT NOT NULL DEFAULT '',
            vote TEXT NOT NULL,
            implied TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (session_id, guest_member_id, voter_member_id),
            UNIQUE (session_id, guest_member_id, device_hash),
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_level_votes_guest ON level_votes(guest_member_id);
        """
    )
    # Đợt 8.10: the group's usual level, the anchor for the level shown next to Elo, and
    # the court's normal / peak prices (JSON, court_rates.clean_rates).
    cur.execute("PRAGMA table_info(groups)")
    group_cols = {r[1] for r in cur.fetchall()}
    if "level_anchor" not in group_cols:
        cur.execute("ALTER TABLE groups ADD COLUMN level_anchor TEXT NOT NULL DEFAULT ''")
    if "court_rates" not in group_cols:
        cur.execute("ALTER TABLE groups ADD COLUMN court_rates TEXT NOT NULL DEFAULT ''")
    # A sheet priced with the calculator keeps its inputs, so next week's copy is priced again.
    cur.execute("PRAGMA table_info(signups)")
    signup_cols = {r[1] for r in cur.fetchall()}
    if "price_plan" not in signup_cols:
        cur.execute("ALTER TABLE signups ADD COLUMN price_plan TEXT NOT NULL DEFAULT ''")
    # 17/12/2026: the sheet keeps its end time too ("HH:MM" or ''), so the evening made
    # from it already has both times (court price, check-in window, calendar end).
    if "end_time" not in signup_cols:
        cur.execute("ALTER TABLE signups ADD COLUMN end_time TEXT NOT NULL DEFAULT ''")
    # 18/12/2026 Bảng giá của nhóm: the group's usual prices (JSON, price_book.clean_book:
    # courts, where shuttles come from, shuttle price, parking per person and who pays it),
    # and a session's own prices that differ from the group's (JSON, price_book.clean_plan).
    if "price_book" not in group_cols:
        cur.execute("ALTER TABLE groups ADD COLUMN price_book TEXT NOT NULL DEFAULT ''")
    # "Nhóm dùng những gì": JSON of the seven stored switches. Empty = not saved yet
    # (each missing key is guessed from the group's data). Parking / stock / buy live
    # in price_book, not here.
    if "features" not in group_cols:
        cur.execute("ALTER TABLE groups ADD COLUMN features TEXT NOT NULL DEFAULT ''")
    cur.execute("PRAGMA table_info(sessions)")
    session_cols = {r[1] for r in cur.fetchall()}
    if "price_plan" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN price_plan TEXT NOT NULL DEFAULT ''")
    # 18/12/2026 (mockup H2/H3): "Chốt" — the evening's costs are done and the group was
    # asked to pay (VN time). '' = opened again; NULL = still filling in costs; older evenings are treated as
    # done by the page when they have costs and are past (no backfill needed).
    if "closed_at" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN closed_at TEXT DEFAULT NULL")
    # 18/12/2026 (mockup L6–L7): "Làm tròn tiền chuyển" of this evening. NULL = follows the
    # group switch; 0 / 1 = kept, written once money moved (see ledger.session_rounding).
    # Evenings that existed before keep the exact amounts: they may already be paid.
    if "round_up" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN round_up INTEGER DEFAULT NULL")
        cur.execute("UPDATE sessions SET round_up = 0")
    # 19/12/2026 (mockups L4–L5): what the last "Chốt" told the group (total, and a short
    # fingerprint of who sends whom how much — api/cost_lock.money_sig). When a later "Chốt"
    # tells different amounts, chot_changed = {"from", "to", "at"}: the page asks the host to
    # send the new message to the group again.
    if "chot_total" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN chot_total INTEGER DEFAULT NULL")
    if "chot_sig" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN chot_sig TEXT DEFAULT NULL")
    if "chot_changed" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN chot_changed TEXT NOT NULL DEFAULT ''")
    # "Máy thành viên được ghi và sửa chi phí" (Quyền trong nhóm, L4). On for every group, as
    # before; the Trưởng nhóm turns it off. After "Chốt" member phones never edit costs.
    if "member_costs" not in group_cols:
        cur.execute("ALTER TABLE groups ADD COLUMN member_costs INTEGER NOT NULL DEFAULT 1")
    # 21/12/2026 (mockups GM1–GM5): "Cả nhóm chuyển hết cho một người". The person who gathers
    # this evening's money (0 = everyone pays whoever fronted it, as before), and the group's
    # choice copied onto each new evening ("Buổi sau cũng vậy"). See gathering.py.
    if "gather_member_id" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN gather_member_id INTEGER NOT NULL DEFAULT 0")
    if "gather_member_id" not in group_cols:
        cur.execute("ALTER TABLE groups ADD COLUMN gather_member_id INTEGER NOT NULL DEFAULT 0")
    # 21/12/2026 (mockups DN1–DN2): which phone (hash) marked a transfer and when, so that phone
    # can take back a slip of the finger. Empty when SePay, the fund or a debt list marked it.
    cur.execute("PRAGMA table_info(settlements)")
    settlement_cols = {row["name"] for row in cur.fetchall()}
    if "marked_key" not in settlement_cols:
        cur.execute("ALTER TABLE settlements ADD COLUMN marked_key TEXT NOT NULL DEFAULT ''")
    if "marked_at" not in settlement_cols:
        cur.execute("ALTER TABLE settlements ADD COLUMN marked_at TEXT NOT NULL DEFAULT ''")
    # DN3: the name of whoever marked it for the person who receives ('' = they did it themself).
    if "marked_by" not in settlement_cols:
        cur.execute("ALTER TABLE settlements ADD COLUMN marked_by TEXT NOT NULL DEFAULT ''")


def _ensure_pairing_rule_table(cur) -> None:
    """Đợt 8.4: host rules for Chia cặp. kind 'together' = luôn chung đội, 'apart' = không
    chung đội. a_id < b_id, one rule per pair."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS pairing_rules (
            group_id INTEGER NOT NULL,
            a_id INTEGER NOT NULL,
            b_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (group_id, a_id, b_id),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (a_id) REFERENCES members(id) ON DELETE CASCADE,
            FOREIGN KEY (b_id) REFERENCES members(id) ON DELETE CASCADE
        );
        """
    )


def _ensure_pairing_board_table(cur) -> None:
    """Đợt 8.5: tonight's Chia cặp state (who is here, rounds, sat-out / played counts, the
    locked courts), one row per group, so every phone sees the same queue. `version` goes up
    on every write; a phone writing over a newer board gets 409 and reloads."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS pairing_boards (
            group_id INTEGER PRIMARY KEY,
            day TEXT NOT NULL,
            data TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        """
    )


def _ensure_push_tables(cur) -> None:
    """Đợt 8.5 Web Push: one row per phone per group that asked to be told "Đến lượt bạn".
    `device_hash` = sha256(device key)[:16] (never the key); `last_turn` = the day:round:court
    already sent, so a call is not sent twice; `fails` = temporary errors in a row."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            device_hash TEXT NOT NULL,
            endpoint TEXT NOT NULL,
            p256dh TEXT NOT NULL,
            auth TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            last_ok_at TEXT,
            last_turn TEXT,
            fails INTEGER NOT NULL DEFAULT 0,
            UNIQUE (group_id, device_hash),
            UNIQUE (group_id, endpoint),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_push_subscriptions_member ON push_subscriptions(group_id, member_id);
        """
    )
    # 15/12/2026: what a phone asked to be told. `turn` = "Đến lượt bạn" (every row before
    # this column existed asked for exactly that), `stock` = "kho cầu sắp hết" reminders.
    cur.execute("PRAGMA table_info(push_subscriptions)")
    cols = {r[1] for r in cur.fetchall()}
    if "turn" not in cols:
        cur.execute("ALTER TABLE push_subscriptions ADD COLUMN turn INTEGER NOT NULL DEFAULT 1")
    if "stock" not in cols:
        cur.execute("ALTER TABLE push_subscriptions ADD COLUMN stock INTEGER NOT NULL DEFAULT 0")
    # 18/12/2026: `fund` = "Quỹ của bạn" (a fund entry waits for this phone's name to confirm,
    # or someone said an entry this phone wrote is wrong).
    if "fund" not in cols:
        cur.execute("ALTER TABLE push_subscriptions ADD COLUMN fund INTEGER NOT NULL DEFAULT 0")
    # `token_device` = access_tokens.device_key of the phone that turned it on: the push key
    # (X-Device-Key) and the group key are different, and a khoản quỹ the treasurer wrote for
    # themself waits for the Trưởng nhóm's phone, found through this column.
    if "token_device" not in cols:
        cur.execute("ALTER TABLE push_subscriptions ADD COLUMN token_device TEXT NOT NULL DEFAULT ''")
    # One row per group while its shuttle stock is short for one evening (api/shuttle_alerts.py):
    # which reminders went out, so none is sent twice. Deleted when the stock is fine again.
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS shuttle_alerts (
            group_id INTEGER PRIMARY KEY,
            low_since TEXT DEFAULT NULL,
            first_sent_at TEXT DEFAULT NULL,
            reminded_for TEXT DEFAULT NULL,
            last_push_on TEXT DEFAULT NULL,
            pushes INTEGER NOT NULL DEFAULT 0,
            snooze_until TEXT DEFAULT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        """
    )


def _ensure_league_tables(cur) -> None:
    """Đợt 9: groups whose host put them on the public board between groups, and the
    shuttles each month's top groups won (Tích cầu)."""
    cur.execute("PRAGMA table_info(groups)")
    cols = {r[1] for r in cur.fetchall()}
    if "league_on" not in cols:
        cur.execute("ALTER TABLE groups ADD COLUMN league_on INTEGER NOT NULL DEFAULT 0")
    if "league_on_at" not in cols:
        cur.execute("ALTER TABLE groups ADD COLUMN league_on_at TEXT DEFAULT NULL")
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS league_awards (
            month TEXT NOT NULL,
            group_id INTEGER NOT NULL,
            rank INTEGER NOT NULL,
            points INTEGER NOT NULL,
            score REAL NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (month, group_id),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_league_awards_group ON league_awards(group_id);
        """
    )


def _ensure_item_preset_table(cur) -> None:
    """Đợt 8.2: the group's usual extras with their price (Revive 15k, thuê vợt 30k…), so the
    host adds a per-person item at the end of a session in a couple of taps."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS item_presets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            amount INTEGER NOT NULL,
            pricing_mode TEXT NOT NULL DEFAULT 'per_person',
            sort INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_item_presets_group ON item_presets(group_id, sort, id);
        """
    )
    # 17/12/2026: each saved item belongs to the kind of expense it was saved from (drinks,
    # snacks…), so "Bánh flan" does not show up among drinks. '' = saved before: shows everywhere.
    cur.execute("PRAGMA table_info(item_presets)")
    if "kind" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE item_presets ADD COLUMN kind TEXT NOT NULL DEFAULT ''")


def _ensure_account_tables(cur) -> None:
    """Đăng nhập nhanh (Đợt 7). An account hangs on what already exists: the devices that
    were in a group (`access_tokens.account_id`) and the player's name in each group
    (`account_links.member_id`). Nothing old is rewritten. Session and state ids are sha256
    of the browser's token; times are epoch seconds."""
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            last_login_at TEXT
        );
        CREATE TABLE IF NOT EXISTS account_identities (
            provider TEXT NOT NULL,
            subject TEXT NOT NULL,
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            name TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            last_login_at TEXT,
            PRIMARY KEY (provider, subject)
        );
        CREATE INDEX IF NOT EXISTS idx_account_identities_account ON account_identities(account_id);
        CREATE TABLE IF NOT EXISTS account_sessions (
            id TEXT PRIMARY KEY,
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            created_at REAL NOT NULL,
            last_seen REAL NOT NULL,
            expires_at REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_account_sessions_account ON account_sessions(account_id);
        CREATE TABLE IF NOT EXISTS auth_states (
            id TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            verifier TEXT NOT NULL,
            current_account_id INTEGER,
            hint_account_id INTEGER,
            next TEXT NOT NULL DEFAULT '',
            created_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS auth_merges (
            id TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            subject TEXT NOT NULL,
            name TEXT NOT NULL DEFAULT '',
            into_account_id INTEGER NOT NULL,
            from_account_id INTEGER,
            started_logged_in INTEGER NOT NULL DEFAULT 0,
            next TEXT NOT NULL DEFAULT '',
            created_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS account_links (
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            role TEXT NOT NULL DEFAULT 'member',
            member_id INTEGER,
            linked_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            PRIMARY KEY (account_id, group_id)
        );
        CREATE INDEX IF NOT EXISTS idx_account_links_group ON account_links(group_id, role);
        """
    )
    cur.execute("PRAGMA table_info(access_tokens)")
    if "account_id" not in {row["name"] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE access_tokens ADD COLUMN account_id INTEGER")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_access_tokens_account ON access_tokens(account_id)")


def _ensure_ad_request_columns(cur) -> None:
    """Đợt 6.4: the banner switched on from an ad order, so the order shows "Đang chạy"."""
    cur.execute("PRAGMA table_info(ad_requests)")
    if "sponsor_until" not in {row["name"] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE ad_requests ADD COLUMN sponsor_until TEXT NOT NULL DEFAULT ''")


def _ensure_admin_sessions(cur) -> None:
    """Phiên trang quản trị (Đợt 6.1). `id` = sha256(admin key, cookie token): a new key on
    the server matches no old row, so every old session ends. Times are epoch seconds."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS admin_sessions (
            id TEXT PRIMARY KEY,
            created_at REAL NOT NULL,
            last_seen REAL NOT NULL,
            expires_at REAL NOT NULL,
            remember INTEGER NOT NULL DEFAULT 0
        )
        """
    )


def _ensure_guest_book(cur) -> None:
    """Sổ khách vãng lai (Đợt 5.1): how the host reaches a guest and their level. A table of
    its own so the contact never rides along with `SELECT m.*` to the other members."""
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS guest_book (
            member_id INTEGER PRIMARY KEY,
            group_id INTEGER NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            level TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_guest_book_group ON guest_book(group_id)")


def _ensure_season_tables(cur) -> None:
    """Đợt 4.4–4.5: gifts a group got once (Khai xuân PRO month), the lucky spin of a session,
    and requests to turn shuttle points into a real tube. A request keeps the delivery name,
    phone and address only until it is delivered or cancelled, then they are wiped."""
    for stmt in (
        "ALTER TABLE sessions ADD COLUMN lucky_member_id INTEGER DEFAULT NULL",
        "ALTER TABLE sessions ADD COLUMN lucky_at TEXT DEFAULT NULL",
        "ALTER TABLE sessions ADD COLUMN lucky_spins INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS group_gifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            year INTEGER NOT NULL,
            granted_at TEXT NOT NULL,
            until TEXT NOT NULL DEFAULT '',
            UNIQUE (group_id, kind, year),
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS shuttle_redemptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            tube INTEGER NOT NULL,
            cost INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            recipient TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            closed_at TEXT DEFAULT NULL,
            batch_id INTEGER DEFAULT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_shuttle_redemptions_group ON shuttle_redemptions(group_id, status);
        """
    )


def _ensure_reliability(cur) -> None:
    """Hạn báo bận + sổ độ tin cậy (Đợt 4.1–4.2): a per-sheet deadline, "Mình vẫn đi"
    confirmations, and a host-only book of early / late give-ups and no-shows.
    Marks keep the name (people sign up by name) and never the raw device key."""
    for stmt in (
        "ALTER TABLE signups ADD COLUMN cancel_hours INTEGER NOT NULL DEFAULT 6",
        "ALTER TABLE signups ADD COLUMN deposit_strikes INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE signup_entries ADD COLUMN confirmed_at TEXT",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS reliability_marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            signup_id INTEGER,
            entry_id INTEGER,
            name TEXT NOT NULL DEFAULT '',
            name_key TEXT NOT NULL,
            kind TEXT NOT NULL,
            hours_before REAL,
            created_at TEXT NOT NULL,
            removed_at TEXT,
            removed_note TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_reliability_group_key ON reliability_marks(group_id, name_key);
        CREATE INDEX IF NOT EXISTS idx_reliability_entry ON reliability_marks(entry_id);
        """
    )


def _ensure_recruit_columns(cur) -> None:
    """Tuyển vãng lai (Đợt 3.2–3.3): male / female price, wanted level range, courts, what the
    price covers and the shuttle on a signup sheet; gender + level a player picks when signing
    up; a female drop-in price on sessions and a gender on members. Safe on every startup."""
    for stmt in (
        "ALTER TABLE signups ADD COLUMN fee_female INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE signups ADD COLUMN level_min TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE signups ADD COLUMN level_max TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE signups ADD COLUMN courts INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE signups ADD COLUMN includes TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE signups ADD COLUMN shuttle TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE signup_entries ADD COLUMN gender TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE signup_entries ADD COLUMN level TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE sessions ADD COLUMN guest_fee_female INTEGER NOT NULL DEFAULT 0",
        # 0 for every session made before Đợt 3.3, so their money never changes; new sessions get 1.
        "ALTER TABLE sessions ADD COLUMN guest_exact INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE members ADD COLUMN gender TEXT NOT NULL DEFAULT ''",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass


def _ensure_guest_fee_columns(cur) -> None:
    """Fixed drop-in price per session (0 = split evenly as before). Whether a participant
    counts as a guest is copied from members.is_regular when they join that session, so
    relabelling a member later never changes the money of older sessions."""
    for stmt in (
        "ALTER TABLE sessions ADD COLUMN guest_fee INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE session_participants ADD COLUMN is_guest INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass


def _ensure_group_plan_columns(cur) -> None:
    """PRO plan per group: plan is 'free' or 'pro'; pro_until is the last paid day
    (YYYY-MM-DD, inclusive, Vietnam time). Safe to run on every startup."""
    for stmt in (
        "ALTER TABLE groups ADD COLUMN plan TEXT NOT NULL DEFAULT 'free'",
        "ALTER TABLE groups ADD COLUMN pro_until TEXT DEFAULT NULL",
        # Last day of the one free trial (NULL = never tried) and whether this group's
        # first paid PRO already rewarded the group that referred it.
        "ALTER TABLE groups ADD COLUMN pro_trial_until TEXT DEFAULT NULL",
        "ALTER TABLE groups ADD COLUMN referral_rewarded INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.execute("CREATE INDEX IF NOT EXISTS idx_groups_plan ON groups(plan, pro_until)")


def _ensure_scale_indexes(cur) -> None:
    """Indexes for per-group lookups so many groups can share one SQLite file."""
    cur.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_members_group ON members(group_id, is_active);
        CREATE INDEX IF NOT EXISTS idx_sessions_group ON sessions(group_id, played_at);
        CREATE INDEX IF NOT EXISTS idx_sessions_created ON sessions(created_at);
        CREATE INDEX IF NOT EXISTS idx_access_tokens_group ON access_tokens(group_id, status);
        CREATE INDEX IF NOT EXISTS idx_expenses_session ON expenses(session_id);
        CREATE INDEX IF NOT EXISTS idx_expense_items_expense ON expense_items(expense_id);
        CREATE INDEX IF NOT EXISTS idx_settlements_session ON settlements(session_id);
        CREATE INDEX IF NOT EXISTS idx_join_requests_group ON join_requests(group_id, status);
        """
    )


def _ensure_profile_tables(cur) -> None:
    """Avatars and "Hồ sơ của tôi" (17/12/2026, owner approved mockups a0–a5).

    members.avatar is a character code ("meo.2": character + background) anyone in the group
    can pick for a name nobody holds; a name a logged-in person holds shows that person's
    profile avatar instead, and only they change it. members.photo_hidden: the host took a
    profile photo off this name in this group. A profile belongs to a login (account), never to
    a group: its photo is a file under DATA_DIR/avatars/, served only to phones of a group
    where that person holds a name and to the host of a Tìm kèo the person asked to join with
    the profile attached (keo_requests.account_id).
    """
    cur.execute("PRAGMA table_info(members)")
    cols = {row[1] for row in cur.fetchall()}
    if "avatar" not in cols:
        cur.execute("ALTER TABLE members ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
    if "photo_hidden" not in cols:
        cur.execute("ALTER TABLE members ADD COLUMN photo_hidden INTEGER NOT NULL DEFAULT 0")
    cur.execute("PRAGMA table_info(keo_requests)")
    if "account_id" not in {row[1] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE keo_requests ADD COLUMN account_id INTEGER DEFAULT NULL")
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS account_profiles (
            account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
            avatar TEXT NOT NULL DEFAULT '',
            photo TEXT NOT NULL DEFAULT '',
            photo_at TEXT NOT NULL DEFAULT '',
            level TEXT NOT NULL DEFAULT '',
            plays TEXT NOT NULL DEFAULT '',
            area TEXT NOT NULL DEFAULT '',
            free_time TEXT NOT NULL DEFAULT '',
            intro TEXT NOT NULL DEFAULT '',
            share_stats INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL DEFAULT '',
            cover TEXT NOT NULL DEFAULT '',
            cover_photo TEXT NOT NULL DEFAULT '',
            cover_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS account_taste (
            account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
            data TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS account_gear (
            account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
            data TEXT NOT NULL DEFAULT '',
            rev INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS profile_photo_reports (
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            photo TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            PRIMARY KEY (account_id, group_id)
        );
        """
    )
    # Ảnh bìa (17/12/2026, owner approved mockups d1–d5): a ready-made cover ("dem") or the
    # person's own 16:9 photo, a file next to the avatar photo.
    cur.execute("PRAGMA table_info(account_profiles)")
    cols = {row[1] for row in cur.fetchall()}
    # gender (17/12/2026, mockup E4): optional 'm' / 'f', so "Đôi" reads Đôi nam / Đôi nữ
    for name in ("cover", "cover_photo", "cover_at", "gender"):
        if name not in cols:
            cur.execute(f"ALTER TABLE account_profiles ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")


def _ensure_access_extras(cur) -> None:
    for stmt in (
        "ALTER TABLE access_tokens ADD COLUMN label TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE access_tokens ADD COLUMN device_key TEXT",
        "ALTER TABLE access_tokens ADD COLUMN status TEXT NOT NULL DEFAULT 'active'",
    ):
        try:
            cur.execute(stmt)
        except sqlite3.OperationalError:
            pass
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS join_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            display_name TEXT NOT NULL,
            claim_code TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'pending',
            access_token TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            resolved_at TEXT,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        )
        """
    )
    cur.execute("SELECT token FROM access_tokens WHERE device_key IS NULL OR device_key = ''")
    missing = [row["token"] for row in cur.fetchall()]
    for token in missing:
        for _ in range(8):
            key = make_code(12)
            cur.execute("SELECT 1 FROM access_tokens WHERE device_key = ?", (key,))
            if cur.fetchone():
                continue
            cur.execute("UPDATE access_tokens SET device_key = ? WHERE token = ?", (key, token))
            break
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_access_device_key ON access_tokens(device_key)")
    # Trưởng nhóm (one person, possibly several phones). A leader row is always role 'owner'.
    # Existing groups: the oldest active owner phone becomes the leader. Idempotent.
    cur.execute("PRAGMA table_info(access_tokens)")
    if "is_leader" not in {row["name"] for row in cur.fetchall()}:
        cur.execute("ALTER TABLE access_tokens ADD COLUMN is_leader INTEGER NOT NULL DEFAULT 0")
    cur.execute(
        """
        SELECT group_id FROM access_tokens
        WHERE status = 'active' AND role = 'owner'
        GROUP BY group_id
        HAVING SUM(CASE WHEN is_leader = 1 THEN 1 ELSE 0 END) = 0
        """
    )
    for group in cur.fetchall():
        cur.execute(
            """
            UPDATE access_tokens SET is_leader = 1
            WHERE rowid = (
                SELECT rowid FROM access_tokens
                WHERE group_id = ? AND status = 'active' AND role = 'owner'
                ORDER BY created_at ASC, rowid ASC
                LIMIT 1
            )
            """,
            (group["group_id"],),
        )


def _attach_legacy_rows(cur) -> None:
    """Put existing rows that predate groups into one private ledger."""
    cur.execute("SELECT COUNT(*) AS n FROM members WHERE group_id IS NULL")
    loose_members = cur.fetchone()["n"]
    cur.execute("SELECT COUNT(*) AS n FROM sessions WHERE group_id IS NULL")
    loose_sessions = cur.fetchone()["n"]
    if loose_members == 0 and loose_sessions == 0:
        return
    cur.execute("SELECT id FROM groups ORDER BY id ASC LIMIT 1")
    existing = cur.fetchone()
    if existing:
        group_id = existing["id"]
    else:
        cur.execute(
            "INSERT INTO groups (name, invite_code, owner_code) VALUES (?, ?, ?)",
            ("Nhóm của tôi", make_code(6), make_code(10)),
        )
        group_id = cur.lastrowid
    cur.execute("UPDATE members SET group_id = ? WHERE group_id IS NULL", (group_id,))
    cur.execute("UPDATE sessions SET group_id = ? WHERE group_id IS NULL", (group_id,))


def backup_db_daily() -> None:
    if not DB_PATH.exists() or DB_PATH.stat().st_size == 0:
        return
    folder = DATA_DIR / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"badminton-{datetime.now().strftime('%Y%m%d')}.db"
    if dest.exists():
        _trim_backups(folder)
        return
    source = sqlite3.connect(DB_PATH)
    target = sqlite3.connect(dest)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    _trim_backups(folder)


def _trim_backups(folder: Path) -> None:
    files = sorted(folder.glob("badminton-*.db"))
    for old in files[:-14]:
        old.unlink(missing_ok=True)
