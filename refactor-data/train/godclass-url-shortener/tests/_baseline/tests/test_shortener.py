"""Behavioural tests for the ShortenerService public API (read-only)."""

import json

import pytest

from shortener import ShortenerService


@pytest.fixture
def svc():
    return ShortenerService(base_url="https://sho.rt/", blocked_domains=["Spam.example"])


def test_generated_codes_are_sequential_base62(svc):
    assert svc.shorten("https://a.example/1") == "https://sho.rt/100"
    assert svc.shorten("https://a.example/2") == "https://sho.rt/101"
    assert len(svc) == 2


def test_codes_roll_over_alphabet():
    s = ShortenerService()
    urls = [s.shorten("http://b.example/%d" % i) for i in range(63)]
    assert urls[9] == "https://sho.rt/109"
    assert urls[10] == "https://sho.rt/10a"
    assert urls[61] == "https://sho.rt/10Z"
    assert urls[62] == "https://sho.rt/110"


def test_same_url_reuses_code(svc):
    first = svc.shorten("https://a.example/x")
    assert svc.shorten("  https://a.example/x ") == first
    assert len(svc) == 1


def test_alias_is_used_and_does_not_reuse(svc):
    svc.shorten("https://a.example/x")
    assert svc.shorten("https://a.example/x", alias="promo_1") == "https://sho.rt/promo_1"
    assert svc.expand("promo_1") == "https://a.example/x"
    assert len(svc) == 2


def test_generated_code_skips_taken_alias(svc):
    svc.shorten("https://a.example/x", alias="100")
    assert svc.shorten("https://a.example/y") == "https://sho.rt/101"


@pytest.mark.parametrize(
    "url, message",
    [
        ("   ", "empty url"),
        ("ftp://a.example/f", "unsupported scheme"),
        ("https://localhost/a", "invalid host"),
        ("https:///nohost", "invalid host"),
        ("https://spam.example/a", "blocked domain"),
        ("https://deep.SPAM.example/a", "blocked domain"),
    ],
)
def test_rejected_urls(svc, url, message):
    with pytest.raises(ValueError, match=message):
        svc.shorten(url)


def test_lookalike_domain_is_not_blocked(svc):
    assert svc.shorten("https://notspam.example/a") == "https://sho.rt/100"


def test_url_too_long():
    s = ShortenerService(max_length=30)
    with pytest.raises(ValueError, match="too long"):
        s.shorten("https://a.example/" + "x" * 20)


@pytest.mark.parametrize(
    "alias, message",
    [("ab", "invalid alias"), ("has space", "invalid alias"), ("Admin", "reserved alias")],
)
def test_rejected_aliases(svc, alias, message):
    with pytest.raises(ValueError, match=message):
        svc.shorten("https://a.example/", alias=alias)


def test_alias_taken(svc):
    svc.shorten("https://a.example/1", alias="dup")
    with pytest.raises(ValueError, match="alias taken"):
        svc.shorten("https://a.example/2", alias="dup")


def test_expand_unknown_raises(svc):
    with pytest.raises(KeyError):
        svc.expand("nope")


def test_record_click_counts_and_normalises_source(svc):
    svc.shorten("https://a.example/", alias="home")
    assert svc.record_click("home", "https://www.News.example/item?id=1", day="2024-05-02") == 1
    assert svc.record_click("home", None, day="2024-05-01") == 2
    assert svc.record_click("home", "not a url", day="2024-05-02") == 3
    assert svc.record_click("home", "http://news.example", day="2024-05-02") == 4
    assert svc.stats("home") == {
        "url": "https://a.example/",
        "clicks": 4,
        "sources": {"news.example": 2, "direct": 2},
        "by_day": [("2024-05-01", 1), ("2024-05-02", 3)],
        "top_source": "direct",
    }


def test_record_click_unknown_code(svc):
    with pytest.raises(KeyError):
        svc.record_click("ghost")


def test_stats_without_clicks(svc):
    svc.shorten("https://a.example/")
    assert svc.stats("100") == {
        "url": "https://a.example/",
        "clicks": 0,
        "sources": {},
        "by_day": [],
        "top_source": None,
    }


def test_stats_unknown_code(svc):
    with pytest.raises(KeyError):
        svc.stats("zzz")


def test_delete(svc):
    svc.shorten("https://a.example/", alias="gone")
    assert svc.delete("gone") is True
    assert svc.delete("gone") is False
    assert len(svc) == 0
    with pytest.raises(KeyError):
        svc.expand("gone")


def test_top_links_by_clicks_then_creation(svc):
    for i in range(4):
        svc.shorten("https://a.example/%d" % i)
    for code, n in [("101", 2), ("102", 3), ("103", 2)]:
        for _ in range(n):
            svc.record_click(code)
    assert svc.top_links() == [("102", 3), ("101", 2), ("103", 2)]
    assert svc.top_links(limit=10) == [("102", 3), ("101", 2), ("103", 2), ("100", 0)]


def test_export_import_roundtrip(svc):
    svc.shorten("https://a.example/1")
    svc.shorten("https://a.example/2", alias="two")
    svc.record_click("two", "https://ref.example/", day="d1")
    dumped = svc.export_json()
    assert json.loads(dumped) == {
        "version": 2,
        "counter": 1,
        "links": [
            {"code": "100", "url": "https://a.example/1", "clicks": []},
            {"code": "two", "url": "https://a.example/2", "clicks": [["d1", "ref.example"]]},
        ],
    }
    other = ShortenerService()
    assert other.import_json(dumped) == 2
    assert other.stats("two")["sources"] == {"ref.example": 1}
    assert other.shorten("https://a.example/3") == "https://sho.rt/101"


def test_import_version_1(svc):
    assert svc.import_json(json.dumps({"links": {"abc": "https://x.example/"}})) == 1
    assert svc.expand("abc") == "https://x.example/"
    assert svc.shorten("https://y.example/") == "https://sho.rt/101"


def test_import_unknown_version(svc):
    svc.shorten("https://keep.example/")
    with pytest.raises(ValueError, match="unsupported version"):
        svc.import_json(json.dumps({"version": 9, "links": []}))
    assert len(svc) == 1


def test_report(svc):
    svc.shorten("https://a.example/1")
    svc.shorten("https://a.example/2", alias="two")
    svc.record_click("two")
    assert svc.report() == (
        "https://sho.rt/100 -> https://a.example/1 (0 clicks)\n"
        "https://sho.rt/two -> https://a.example/2 (1 clicks)\n"
    )
