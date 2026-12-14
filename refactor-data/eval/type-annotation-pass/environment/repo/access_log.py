import re
from datetime import datetime, timezone

LOG_PATTERN = re.compile(
    r'(?P<ip>\S+) \S+ (?P<user>\S+) \[(?P<ts>[^\]]+)\] '
    r'"(?P<method>[A-Z]+) (?P<path>\S+) (?P<proto>[^"]+)" '
    r"(?P<status>\d{3}) (?P<size>\d+|-)"
)
TIMESTAMP_FORMAT = "%d/%b/%Y:%H:%M:%S %z"
SLOW_BYTES = 1_000_000


class LogEntry:
    def __init__(self, ip, user, timestamp, method, path, status, size):
        self.ip = ip
        self.user = user
        self.timestamp = timestamp
        self.method = method
        self.path = path
        self.status = status
        self.size = size

    def is_error(self):
        return self.status >= 400

    def is_server_error(self):
        return self.status >= 500

    def endpoint(self):
        """Return the path without its query string
        so that /search?q=a and /search?q=b are counted together."""
        return self.path.split("?", 1)[0]

    def __repr__(self):
        return f"LogEntry({self.method} {self.path} {self.status})"


def parse_timestamp(raw):
    return datetime.strptime(raw, TIMESTAMP_FORMAT).astimezone(timezone.utc)


def parse_line(line):
    match = LOG_PATTERN.match(line.strip())
    if match == None:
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


def parse_lines(lines):
    """Parse all the lines and return the entries that could be parsed plus a count of the lines that were skipped."""
    entries = []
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


def status_histogram(entries):
    counts = {}
    for entry in entries:
        bucket = f"{entry.status // 100}xx"
        counts[bucket] = counts.get(bucket, 0) + 1
    return dict(sorted(counts.items()))


def top_endpoints(entries, limit=5):
    counts = {}
    for entry in entries:
        key = entry.endpoint()
        counts[key] = counts.get(key, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:limit]


def error_rate(entries):
    if not entries:
        return 0.0
    errors = sum(1 for entry in entries if entry.is_error())
    return round(errors / len(entries), 4)


def bytes_by_ip(entries):
    totals = {}
    for entry in entries:
        totals[entry.ip] = totals.get(entry.ip, 0) + entry.size
    return totals


def large_responses(entries, threshold=SLOW_BYTES):
    return [entry for entry in entries if entry.size >= threshold]


def requests_per_hour(entries):
    buckets = {}
    for entry in entries:
        hour = entry.timestamp.replace(minute=0, second=0, microsecond=0)
        buckets[hour] = buckets.get(hour, 0) + 1
    return dict(sorted(buckets.items()))


def filter_entries(entries, method=None, status=None, user=None):
    result = []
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
    def __init__(self, entries, skipped=0):
        self.entries = entries
        self.skipped = skipped

    @classmethod
    def from_lines(cls, lines):
        entries, skipped = parse_lines(lines)
        return cls(entries, skipped)

    def total_requests(self):
        return len(self.entries)

    def unique_visitors(self):
        return len({entry.ip for entry in self.entries})

    def summary(self):
        """Build a dict summary
        of the report."""
        return {
            "requests": self.total_requests(),
            "skipped": self.skipped,
            "visitors": self.unique_visitors(),
            "error_rate": error_rate(self.entries),
            "statuses": status_histogram(self.entries),
            "top": top_endpoints(self.entries, limit=3),
        }

    def render(self):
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
