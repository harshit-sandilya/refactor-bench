"""Behavioural tests for the RateLimiter public API (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from rate_limiter import RateLimiter  # noqa: E402

SPEC = "tier.free=1/3; tier.pro=10/20; cost./search=2; block=evil, worse"


def make(spec=SPEC):
    clock = [100.0]
    limiter = RateLimiter(spec, clock=lambda: clock[0])
    return limiter, clock


def test_string_config_parses_tiers():
    limiter, _ = make()
    assert limiter.tiers == {
        "free": {"rate": 1.0, "burst": 3},
        "pro": {"rate": 10.0, "burst": 20},
    }


def test_dict_config_equivalent():
    limiter = RateLimiter({
        "tiers": {"free": {"rate": 1, "burst": 3}},
        "costs": {"/search": 2},
        "block": ["evil"],
    })
    assert limiter.tiers == {"free": {"rate": 1.0, "burst": 3}}
    assert limiter.dump() == {
        "tiers": {"free": {"rate": 1.0, "burst": 3}},
        "costs": {"/search": 2},
        "blocked": ["evil"],
    }


def test_burst_raised_to_rate():
    limiter = RateLimiter({"tiers": {"x": {"rate": 4.5, "burst": 2}}})
    assert limiter.tiers["x"] == {"rate": 4.5, "burst": 5}


@pytest.mark.parametrize("spec, fragment", [
    ("tier.free", "malformed"),
    ("tier.free=3", "rate/burst"),
    ("colour=blue", "unknown config key"),
    ("cost./a=1", "at least one tier"),
    ("tier.free=0/3", "positive"),
    ("tier.free=1/3; cost./a=0", "at least 1"),
])
def test_config_errors(spec, fragment):
    with pytest.raises(ValueError, match=fragment):
        RateLimiter(spec)


def test_empty_chunks_ignored():
    limiter = RateLimiter(";; tier.free=2/4 ;")
    assert limiter.tiers == {"free": {"rate": 2.0, "burst": 4}}


def test_register_validation():
    limiter, _ = make()
    limiter.register("a")
    with pytest.raises(ValueError):
        limiter.register("a")
    with pytest.raises(KeyError):
        limiter.register("b", tier="gold")


def test_bucket_starts_full_and_drains():
    limiter, _ = make()
    limiter.register("a")
    assert limiter.tokens("a") == 3.0
    assert [limiter.allow("a") for _ in range(4)] == [True, True, True, False]
    assert limiter.tokens("a") == 0.0


def test_refill_over_time_capped_at_burst():
    limiter, clock = make()
    limiter.register("a")
    for _ in range(3):
        limiter.allow("a")
    clock[0] += 1.5
    assert limiter.allow("a") is True
    assert limiter.tokens("a") == pytest.approx(0.5)
    clock[0] += 100
    assert limiter.allow("a") is True
    assert limiter.tokens("a") == pytest.approx(2.0)


def test_endpoint_cost_and_explicit_now():
    limiter, _ = make()
    limiter.register("a", now=0.0)
    assert limiter.allow("a", "/search", now=0.0) is True
    assert limiter.allow("a", "/search", now=0.0) is False
    assert limiter.allow("a", "/", now=0.0) is True
    assert limiter.allow("a", "/search", now=1.0) is False
    assert limiter.allow("a", "/search", now=2.0) is True


def test_cost_larger_than_burst_raises():
    limiter = RateLimiter("tier.tiny=1/1; cost./bulk=5")
    limiter.register("a", tier="tiny")
    with pytest.raises(ValueError, match="never fit"):
        limiter.allow("a", "/bulk")


def test_endpoint_validation_and_bytes():
    limiter, _ = make()
    limiter.register("a")
    with pytest.raises(ValueError, match="start with"):
        limiter.allow("a", "search")
    assert limiter.allow("a", b"/search") is True
    assert limiter.stats()["endpoints"]["/search"]["allowed"] == 1


def test_idle_hour_clears_strikes():
    limiter = RateLimiter("tier.free=1/1; strikes=3", clock=lambda: 0.0)
    limiter.register("a")
    limiter.allow("a")
    limiter.allow("a")
    limiter.allow("a")
    assert limiter.allow("a", now=4000.0) is True
    limiter.allow("a", now=4000.0)
    limiter.allow("a", now=4000.0)
    assert "a" not in limiter.dump()["blocked"]


def test_blocked_and_unknown_clients_denied():
    limiter, _ = make()
    assert limiter.allow("evil") is False
    assert limiter.allow("ghost") is False
    stats = limiter.stats()
    assert stats["blocked"] == 1
    assert stats["unknown"] == 1
    assert stats["endpoints"]["/"] == {"allowed": 0, "denied": 2}


def test_strikes_auto_block_and_unblock():
    limiter = RateLimiter("tier.free=1/1; strikes=2", clock=lambda: 0.0)
    limiter.register("a")
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    assert limiter.allow("a") is False
    assert "a" in limiter.dump()["blocked"]
    limiter.unblock("a")
    assert "a" not in limiter.dump()["blocked"]
    assert limiter.allow("a", now=5.0) is True


def test_retry_after():
    limiter, _ = make()
    limiter.register("a", now=0.0)
    assert limiter.retry_after("a", now=0.0) == 0.0
    for _ in range(3):
        limiter.allow("a", now=0.0)
    assert limiter.retry_after("a", now=0.0) == 1.0
    assert limiter.retry_after("a", "/search", now=0.5) == 1.5
    assert limiter.retry_after("evil") is None
    assert limiter.retry_after("ghost") is None


def test_stats_counts():
    limiter, _ = make()
    limiter.register("a")
    limiter.register("b", tier="pro")
    for _ in range(5):
        limiter.allow("a")
        limiter.allow("b", "/search")
    stats = limiter.stats()
    assert stats["allowed"] == 8
    assert stats["denied"] == 2
    assert stats["clients"] == 2
    assert stats["endpoints"]["/search"] == {"allowed": 5, "denied": 0}
    stats["endpoints"]["/search"]["allowed"] = 99
    assert limiter.stats()["endpoints"]["/search"]["allowed"] == 5


def test_report_groups_clients_by_tier():
    limiter, _ = make("tier.free=1/2; tier.pro=5/5; tier.gold=9/9; block=b")
    limiter.register("c")
    limiter.register("b")
    limiter.register("p", tier="pro")
    limiter.allow("c")
    limiter.allow("b")
    assert limiter.report() == "\n".join([
        "[free] rate=1 burst=2",
        "  b allowed=0 denied=0 BLOCKED",
        "  c allowed=1 denied=0",
        "[pro] rate=5 burst=5",
        "  p allowed=0 denied=0",
        "[gold] rate=9 burst=9",
        "  (no clients)",
    ])
