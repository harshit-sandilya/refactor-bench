"""Parsing and summarising web-server access logs (Combined Log Format)."""

import re
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any, Optional

LOG_PATTERN = re.compile(
    r'(?P<ip>\S+) \S+ (?P<user>\S+) \[(?P<ts>[^\]]+)\] '
    r'"(?P<method>[A-Z]+) (?P<path>\S+) (?P<proto>[^"]+)" '
    r"(?P<status>\d{3}) (?P<size>\d+|-)"
)
TIMESTAMP_FORMAT = "%d/%b/%Y:%H:%M:%S %z"
SLOW_BYTES = 1_000_000


class LogEntry:
    """A single parsed access-log request.

    Attributes:
        ip: Client IP address.
        user: Authenticated user name, or None when anonymous.
        timestamp: Request time normalised to UTC.
        method: HTTP method, e.g. ``GET``.
        path: Requested path including any query string.
        status: HTTP status code.
        size: Response body size in bytes (0 when unknown).
    """

    def __init__(
        self,
        ip: str,
        user: Optional[str],
        timestamp: Optional[datetime],
        method: str,
        path: str,
        status: int,
        size: int,
    ) -> None:
        self.ip = ip
        self.user = user
        self.timestamp = timestamp
        self.method = method
        self.path = path
        self.status = status
        self.size = size

    def is_error(self) -> bool:
        """Returns True for any 4xx or 5xx response."""
        return self.status >= 400

    def is_server_error(self) -> bool:
        """Returns True for 5xx responses only."""
        return self.status >= 500

    def endpoint(self) -> str:
        """Returns the request path with its query string removed.

        This lets ``/search?q=a`` and ``/search?q=b`` be counted together.

        Returns:
            The path component before the first ``?``.
        """
        return self.path.split("?", 1)[0]

    def __repr__(self) -> str:
        return f"LogEntry({self.method} {self.path} {self.status})"


def parse_timestamp(raw: str) -> datetime:
    """Parses a log timestamp and converts it to UTC.

    Args:
        raw: Timestamp such as ``12/Mar/2024:10:15:32 +0000``.

    Returns:
        A timezone-aware datetime in UTC.
    """
    return datetime.strptime(raw, TIMESTAMP_FORMAT).astimezone(timezone.utc)


def parse_line(line: str) -> Optional[LogEntry]:
    """Parses one access-log line.

    Args:
        line: A raw line in Combined Log Format.

    Returns:
        The parsed entry, or None if the line does not match the format.
    """
    match = LOG_PATTERN.match(line.strip())
    if match is None:
        return None
    size = match.group("size")
    return LogEntry(
        ip=match.group("ip"),
        user=None if match.group("user") == "-" else match.group("user"),
        timestamp=parse_timestamp(match.group("ts")),
        method=match.group("method"),
        path=match.group("path"),
        status=int(match.group("status")),
        size=0 if size == "-" else int(size),
    )


def parse_lines(lines: Iterable[str]) -> tuple[list[LogEntry], int]:
    """Parses many lines, skipping blanks and counting malformed ones.

    Args:
        lines: Raw log lines.

    Returns:
        A tuple of (parsed entries, number of non-blank lines skipped).
    """
    entries: list[LogEntry] = []
    skipped = 0
    for line in lines:
        if not line.strip():
            continue
        entry = parse_line(line)
        if entry is None:
            skipped += 1
        else:
            entries.append(entry)
    return entries, skipped


def status_histogram(entries: Iterable[LogEntry]) -> dict[str, int]:
    """Counts entries per status class.

    Args:
        entries: Parsed log entries.

    Returns:
        Mapping such as ``{"2xx": 4, "4xx": 1}`` sorted by class.
    """
    counts: dict[str, int] = {}
    for entry in entries:
        bucket = f"{entry.status // 100}xx"
        counts[bucket] = counts.get(bucket, 0) + 1
    return dict(sorted(counts.items()))


def top_endpoints(
    entries: Iterable[LogEntry], limit: int = 5
) -> list[tuple[str, int]]:
    """Ranks endpoints by request count.

    Args:
        entries: Parsed log entries.
        limit: Maximum number of endpoints to return.

    Returns:
        (endpoint, count) pairs, most requested first, ties broken by name.
    """
    counts: dict[str, int] = {}
    for entry in entries:
        key = entry.endpoint()
        counts[key] = counts.get(key, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:limit]


def error_rate(entries: list[LogEntry]) -> float:
    """Computes the fraction of requests that returned an error status.

    Args:
        entries: Parsed log entries.

    Returns:
        Error fraction rounded to four decimals; 0.0 for no entries.
    """
    if not entries:
        return 0.0
    errors = sum(1 for entry in entries if entry.is_error())
    return round(errors / len(entries), 4)


def bytes_by_ip(entries: Iterable[LogEntry]) -> dict[str, int]:
    """Sums response bytes per client IP.

    Args:
        entries: Parsed log entries.

    Returns:
        Mapping of IP address to total bytes served.
    """
    totals: dict[str, int] = {}
    for entry in entries:
        totals[entry.ip] = totals.get(entry.ip, 0) + entry.size
    return totals


def large_responses(
    entries: Iterable[LogEntry], threshold: int = SLOW_BYTES
) -> list[LogEntry]:
    """Selects entries whose response size meets a threshold.

    Args:
        entries: Parsed log entries.
        threshold: Minimum size in bytes.

    Returns:
        Entries with ``size >= threshold`` in original order.
    """
    return [entry for entry in entries if entry.size >= threshold]


def requests_per_hour(entries: Iterable[LogEntry]) -> dict[datetime, int]:
    """Counts requests per UTC hour.

    Args:
        entries: Parsed log entries.

    Returns:
        Mapping of hour (truncated datetime) to request count, sorted.
    """
    buckets: dict[datetime, int] = {}
    for entry in entries:
        hour = entry.timestamp.replace(minute=0, second=0, microsecond=0)
        buckets[hour] = buckets.get(hour, 0) + 1
    return dict(sorted(buckets.items()))


def filter_entries(
    entries: Iterable[LogEntry],
    method: Optional[str] = None,
    status: Optional[int] = None,
    user: Optional[str] = None,
) -> list[LogEntry]:
    """Filters entries by any combination of method, status and user.

    Args:
        entries: Parsed log entries.
        method: Keep only this HTTP method, if given.
        status: Keep only this status code, if given.
        user: Keep only this user, if given.

    Returns:
        The matching entries in original order.
    """
    result: list[LogEntry] = []
    for entry in entries:
        if method is not None and entry.method != method:
            continue
        if status is not None and entry.status != status:
            continue
        if user is not None and entry.user != user:
            continue
        result.append(entry)
    return result


class LogReport:
    """Aggregated statistics over a set of parsed log entries.

    Attributes:
        entries: The parsed entries.
        skipped: Number of malformed lines that were ignored.
    """

    def __init__(self, entries: list[LogEntry], skipped: int = 0) -> None:
        self.entries = entries
        self.skipped = skipped

    @classmethod
    def from_lines(cls, lines: Iterable[str]) -> "LogReport":
        """Builds a report directly from raw log lines.

        Args:
            lines: Raw log lines.

        Returns:
            A report over every line that could be parsed.
        """
        entries, skipped = parse_lines(lines)
        return cls(entries, skipped)

    def total_requests(self) -> int:
        """Returns the number of parsed requests."""
        return len(self.entries)

    def unique_visitors(self) -> int:
        """Returns the number of distinct client IPs."""
        return len({entry.ip for entry in self.entries})

    def summary(self) -> dict[str, Any]:
        """Builds a dictionary summary of the report.

        Returns:
            Dict with request, skipped and visitor counts, the error rate,
            the status histogram and the top three endpoints.
        """
        return {
            "requests": self.total_requests(),
            "skipped": self.skipped,
            "visitors": self.unique_visitors(),
            "error_rate": error_rate(self.entries),
            "statuses": status_histogram(self.entries),
            "top": top_endpoints(self.entries, limit=3),
        }

    def render(self) -> str:
        """Renders the summary as human-readable text.

        Returns:
            A multi-line report string.
        """
        data = self.summary()
        lines = [
            f"requests: {data['requests']} (skipped {data['skipped']})",
            f"visitors: {data['visitors']}",
            f"error rate: {data['error_rate']:.2%}",
        ]
        for bucket, count in data["statuses"].items():
            lines.append(f"  {bucket}: {count}")
        for path, count in data["top"]:
            lines.append(f"  {path} -> {count}")
        return "\n".join(lines)
