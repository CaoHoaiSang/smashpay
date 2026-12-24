"""Shared pytest set-up.

Rà 20/12/2026: parts that have never run for real are behind switches that are off by default
(monetization.FEATURE_SWITCHES). The tests of those parts test the part itself, so the switches
below are on for every test; a test that checks the "off" behaviour patches `feature_on` again
in that module (a later monkeypatch wins). Switches not listed here stay as the config says.
"""

import pytest

ON_IN_TESTS = ("passport", "challenge", "referral_gift", "shuttle_points", "khai_xuan_pro")
MODULES = (
    "api.routes_passport",
    "api.routes_matches",
    "api.routes_challenge",
    "api.referral_gifts",
    "api.routes_season",
)


@pytest.fixture(autouse=True)
def _new_switches_on(monkeypatch):
    import importlib

    import monetization

    real = monetization.feature_on
    for name in MODULES:
        mod = importlib.import_module(name)
        base = getattr(mod, "feature_on", real)
        monkeypatch.setattr(mod, "feature_on", lambda key, _b=base: key in ON_IN_TESTS or _b(key))


# The advisor's daily job ends with the brands' photos, read from the brands' real sites. Its tests are
# about the products, so that part stays at home (25/12/2026: three of them spent 90 s each online).
@pytest.fixture(autouse=True)
def _no_brand_sites(request, monkeypatch):
    if request.module.__name__ == "test_advisor_feed":
        import api.advisor_images

        monkeypatch.setattr(api.advisor_images, "run_once", lambda *_a, **_k: {"off": True})


# Asking for consent first (DL1–DL3, 22/12/2026) has its own tests; everywhere else a group is made
# and a number typed as before.
@pytest.fixture(autouse=True)
def _consent_not_asked(request, monkeypatch):
    if request.module.__name__ != "test_data_rights":
        import api.consents

        monkeypatch.setattr(api.consents, "ENFORCE", False)


# Sign-up sheets in these files are dated 18–20/12/2026 by hand. A sheet whose evening is over takes
# no more names (and a weekly one rolls on), so "today" for the sign-up code is pinned before them.
# A test that needs another day patches routes_signups.today_vn itself (the later patch wins).
SIGNUP_DAY_PINNED = ("test_signups", "test_autopay_api", "test_flow_fixes", "test_recruit", "test_leader")


@pytest.fixture(autouse=True)
def _signup_today_pinned(request, monkeypatch):
    if request.module.__name__ in SIGNUP_DAY_PINNED:
        from datetime import date

        import api.routes_signups as routes_signups

        monkeypatch.setattr(routes_signups, "today_vn", lambda: date(2026, 12, 12))
    elif request.module.__name__ in ("test_reliability", "test_checkin"):
        # These two open a sheet that began up to an hour ago. Run just after midnight, that is
        # yesterday's evening and it would take no names, so a sheet is only over two hours later.
        from datetime import datetime, timedelta

        import api.routes_signups as routes_signups
        from monetization import VN_TZ

        monkeypatch.setattr(
            routes_signups,
            "_is_past",
            lambda row: routes_signups._sheet_date(row) < (datetime.now(VN_TZ) - timedelta(hours=2)).date(),
        )
