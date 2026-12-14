"""Request counters and the text report of the rate limiter."""

_OUTCOMES = ("allowed", "denied", "blocked", "unknown")


class LimiterMetrics:
    """Global and per-endpoint request counters."""

    def __init__(self) -> None:
        self.counters = {outcome: 0 for outcome in _OUTCOMES}
        self.per_endpoint: dict[str, dict[str, int]] = {}

    def touch(self, endpoint: str) -> None:
        """Make sure ``endpoint`` has a counter row."""
        self.per_endpoint.setdefault(endpoint, {"allowed": 0, "denied": 0})

    def record(self, endpoint: str, outcome: str) -> None:
        """Count one request to ``endpoint`` with the given outcome."""
        self.touch(endpoint)
        self.counters[outcome] += 1
        column = "allowed" if outcome == "allowed" else "denied"
        self.per_endpoint[endpoint][column] += 1

    def snapshot(self, client_count: int) -> dict:
        """Return an independent copy of all counters."""
        result: dict = dict(self.counters)
        result["clients"] = client_count
        result["endpoints"] = {
            name: dict(row) for name, row in self.per_endpoint.items()
        }
        return result


def _client_line(client_id: str, client: object, blocked: set) -> str:
    """Format the report line of one client."""
    flag = " BLOCKED" if client_id in blocked else ""
    return "  %s allowed=%d denied=%d%s" % (
        client_id, client.allowed, client.denied, flag)


def tier_section(name: str, tier: dict, clients: dict, blocked: set) -> list:
    """Return the report lines of one tier and its members."""
    members = [
        _client_line(client_id, client, blocked)
        for client_id, client in clients.items()
        if client.tier == name
    ]
    header = "[%s] rate=%g burst=%d" % (name, tier["rate"], tier["burst"])
    return [header] + (sorted(members) or ["  (no clients)"])


def render_report(tiers: dict, clients: dict, blocked: set) -> str:
    """Render the per-tier client report."""
    lines: list[str] = []
    for name, tier in tiers.items():
        lines.extend(tier_section(name, tier, clients, blocked))
    return "\n".join(lines)
