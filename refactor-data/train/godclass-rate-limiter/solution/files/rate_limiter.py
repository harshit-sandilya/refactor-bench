"""Per-client request throttling for the public HTTP API.

RateLimiter is a facade over the configuration parser, the per-client
token buckets and the metrics collector.
"""

import time
from collections.abc import Callable

import limiter_buckets
import limiter_config
import limiter_metrics


class RateLimiter:
    """Throttles API clients with one token bucket per client."""

    def __init__(
        self,
        config: dict | str,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.clock = clock or time.monotonic
        self.tiers: dict[str, dict] = {}
        self.endpoint_costs: dict[str, int] = {}
        self.blocked: set[str] = set()
        self.clients: dict[str, limiter_buckets.ClientState] = {}
        self.metrics = limiter_metrics.LimiterMetrics()
        self.max_strikes = 0
        self.load_config(config)

    def load_config(self, config: dict | str) -> None:
        """Apply a configuration dict or ``key=value; ...`` spec string."""
        settings = limiter_config.load(config)
        self.tiers.update(settings["tiers"])
        self.endpoint_costs.update(settings["costs"])
        self.blocked.update(settings["block"])
        self.max_strikes = settings["strikes"]

    def _now(self, now: float | None) -> float:
        """Return ``now`` or the current clock reading."""
        return self.clock() if now is None else now

    def register(
        self, client_id: str, tier: str = "free", now: float | None = None
    ) -> None:
        """Register a client on ``tier`` with a full bucket.

        Raises:
            KeyError: if the tier is unknown.
            ValueError: if the client is already registered.
        """
        if tier not in self.tiers:
            raise KeyError("unknown tier: " + tier)
        if client_id in self.clients:
            raise ValueError("client already registered: " + client_id)
        self.clients[client_id] = limiter_buckets.new_client(
            tier, self.tiers[tier], self._now(now)
        )

    def _cost_for(self, endpoint: str, client: object) -> int:
        """Return the token cost of ``endpoint`` for ``client``."""
        cost = self.endpoint_costs.get(endpoint, 1)
        if cost > self.tiers[client.tier]["burst"]:
            raise ValueError(
                "endpoint %s can never fit tier %s" % (endpoint, client.tier)
            )
        return cost

    def allow(
        self,
        client_id: str,
        endpoint: str | bytes = "/",
        now: float | None = None,
    ) -> bool:
        """Return True and spend tokens if the request may proceed."""
        if isinstance(endpoint, bytes):
            endpoint = endpoint.decode("ascii")
        if not endpoint.startswith("/"):
            raise ValueError("endpoint must start with '/': " + endpoint)
        now = self._now(now)
        self.metrics.touch(endpoint)
        if client_id in self.blocked:
            self.metrics.record(endpoint, "blocked")
            return False
        client = self.clients.get(client_id)
        if client is None:
            self.metrics.record(endpoint, "unknown")
            return False
        cost = self._cost_for(endpoint, client)
        if client.try_consume(cost, now):
            self.metrics.record(endpoint, "allowed")
            return True
        self.metrics.record(endpoint, "denied")
        if self.max_strikes and client.strikes >= self.max_strikes:
            self.blocked.add(client_id)
        return False

    def retry_after(
        self, client_id: str, endpoint: str = "/", now: float | None = None
    ) -> float | None:
        """Return seconds until a request could pass, None if it never can."""
        now = self._now(now)
        if client_id in self.blocked or client_id not in self.clients:
            return None
        cost = self.endpoint_costs.get(endpoint, 1)
        return self.clients[client_id].bucket.wait_for(cost, now)

    def tokens(self, client_id: str) -> float:
        """Return the stored token level of a client."""
        return self.clients[client_id].bucket.tokens

    def unblock(self, client_id: str) -> None:
        """Lift a block and clear the client's strikes."""
        self.blocked.discard(client_id)
        if client_id in self.clients:
            self.clients[client_id].strikes = 0

    def stats(self) -> dict:
        """Return a copy of the request counters."""
        return self.metrics.snapshot(len(self.clients))

    def report(self) -> str:
        """Return a human-readable per-tier client report."""
        return limiter_metrics.render_report(
            self.tiers, self.clients, self.blocked
        )

    def dump(self) -> dict:
        """Return the effective configuration."""
        return {
            "tiers": self.tiers,
            "costs": self.endpoint_costs,
            "blocked": sorted(self.blocked),
        }
