"""Behavioural tests for access_log.py.

These tests pin observable behaviour only; adding type hints and
docstrings must not change any result. The suite is read-only.
"""

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from access_log import (  # noqa: E402
    LogEntry,
    LogReport,
    bytes_by_ip,
    error_rate,
    filter_entries,
    large_responses,
    parse_line,
    parse_lines,
    parse_timestamp,
    requests_per_hour,
    status_histogram,
    top_endpoints,
)

LINES = [
    '10.0.0.1 - alice [12/Mar/2024:10:15:32 +0000] "GET /index.html HTTP/1.1" 200 5120',
    '10.0.0.2 - - [12/Mar/2024:10:16:01 +0000] "GET /search?q=cats HTTP/1.1" 200 2048',
    '10.0.0.1 - alice [12/Mar/2024:10:59:59 +0000] "POST /api/orders HTTP/1.1" 201 312',
    '10.0.0.3 - bob [12/Mar/2024:11:02:10 +0000] "GET /search?q=dogs HTTP/1.1" 404 -',
    '10.0.0.2 - - [12/Mar/2024:11:30:00 +0100] "GET /video.mp4 HTTP/1.1" 200 2500000',
    "garbage line that does not match",
    "",
    '10.0.0.4 - - [12/Mar/2024:12:00:00 +0000] "DELETE /api/orders/7 HTTP/1.1" 500 0',
]


@pytest.fixture
def entries():
    parsed, _ = parse_lines(LINES)
    return parsed


def test_parse_timestamp_normalises_to_utc():
    ts = parse_timestamp("12/Mar/2024:11:30:00 +0100")
    assert ts == datetime(2024, 3, 12, 10, 30, tzinfo=timezone.utc)


def test_parse_line_fields():
    entry = parse_line(LINES[0])
    assert entry.ip == "10.0.0.1"
    assert entry.user == "alice"
    assert entry.method == "GET"
    assert entry.path == "/index.html"
    assert entry.status == 200
    assert entry.size == 5120


def test_parse_line_dash_user_and_size():
    entry = parse_line(LINES[3])
    assert entry.user == "bob"
    assert entry.size == 0
    assert parse_line(LINES[1]).user is None


def test_parse_line_rejects_garbage():
    assert parse_line("not a log line") is None


def test_parse_lines_counts_skipped_but_ignores_blank(entries):
    parsed, skipped = parse_lines(LINES)
    assert len(parsed) == 6
    assert skipped == 1


def test_entry_predicates_and_endpoint():
    entry = LogEntry("1.1.1.1", None, None, "GET", "/a?b=c", 503, 10)
    assert entry.is_error()
    assert entry.is_server_error()
    assert entry.endpoint() == "/a"
    assert repr(entry) == "LogEntry(GET /a?b=c 503)"
    ok = LogEntry("1.1.1.1", None, None, "GET", "/a", 302, 10)
    assert not ok.is_error()
    assert not ok.is_server_error()


def test_status_histogram(entries):
    assert status_histogram(entries) == {"2xx": 4, "4xx": 1, "5xx": 1}


def test_top_endpoints_groups_query_strings(entries):
    top = top_endpoints(entries, limit=2)
    assert top == [("/search", 2), ("/api/orders", 1)]


def test_top_endpoints_default_limit(entries):
    assert len(top_endpoints(entries)) == 5


def test_error_rate(entries):
    assert error_rate(entries) == round(2 / 6, 4)
    assert error_rate([]) == 0.0


def test_bytes_by_ip(entries):
    totals = bytes_by_ip(entries)
    assert totals["10.0.0.1"] == 5120 + 312
    assert totals["10.0.0.2"] == 2048 + 2500000
    assert totals["10.0.0.4"] == 0


def test_large_responses(entries):
    assert [e.path for e in large_responses(entries)] == ["/video.mp4"]
    assert len(large_responses(entries, threshold=5000)) == 2


def test_requests_per_hour(entries):
    buckets = requests_per_hour(entries)
    hours = [h.hour for h in buckets]
    assert hours == [10, 11, 12]
    assert list(buckets.values()) == [4, 1, 1]


def test_filter_entries(entries):
    assert len(filter_entries(entries, method="GET")) == 4
    assert len(filter_entries(entries, status=200)) == 3
    assert [e.path for e in filter_entries(entries, user="alice", method="POST")] == ["/api/orders"]
    assert filter_entries(entries) == entries


def test_report_summary():
    report = LogReport.from_lines(LINES)
    summary = report.summary()
    assert summary["requests"] == 6
    assert summary["skipped"] == 1
    assert summary["visitors"] == 4
    assert summary["statuses"] == {"2xx": 4, "4xx": 1, "5xx": 1}
    assert summary["top"][0] == ("/search", 2)
    assert report.total_requests() == 6
    assert report.unique_visitors() == 4


def test_report_render():
    text = LogReport.from_lines(LINES).render()
    lines = text.splitlines()
    assert lines[0] == "requests: 6 (skipped 1)"
    assert lines[1] == "visitors: 4"
    assert lines[2] == "error rate: 33.33%"
    assert "  2xx: 4" in lines
    assert "  /search -> 2" in lines


def test_empty_report():
    report = LogReport([])
    assert report.summary()["requests"] == 0
    assert report.render().splitlines()[0] == "requests: 0 (skipped 0)"
