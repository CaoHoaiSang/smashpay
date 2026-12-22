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
