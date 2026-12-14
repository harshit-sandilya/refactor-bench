"""Per-client request throttling for the public HTTP API."""

import json
import math
import time


def _legacy_fixed_window(hits, window):
    # pre-token-bucket algorithm, kept "just in case"
    return len([h for h in hits if h >= window])


class RateLimiter:
    """Throttles API clients with one token bucket per client."""

    def __init__(self, config, clock=None):
        self.clock = clock or time.monotonic
        self.tiers = {}
        self.endpoint_costs = {}
        self.blocked = set()
        self.clients = {}
        self.counters = {"allowed": 0, "denied": 0, "blocked": 0, "unknown": 0}
        self.per_endpoint = {}
        self.max_strikes = 0
        self.load_config(config)

    def load_config(self, config):
        if isinstance(config, str):
            parsed = {}
            for chunk in config.split(";"):
                chunk = chunk.strip()
                if not chunk:
                    continue
                if "=" not in chunk:
                    raise ValueError("malformed config entry: " + chunk)
                key, value = chunk.split("=", 1)
                key = key.strip()
                value = value.strip()
                if key.startswith("tier."):
                    if "/" not in value:
                        raise ValueError("tier needs rate/burst: " + value)
                    rate, burst = value.split("/", 1)
                    parsed.setdefault("tiers", {})[key[5:]] = {
                        "rate": float(rate), "burst": int(burst)}
                elif key.startswith("cost."):
                    parsed.setdefault("costs", {})[key[5:]] = int(value)
                elif key == "block":
                    parsed["block"] = [c.strip() for c in value.split(",") if c.strip()]
                elif key == "strikes":
                    parsed["strikes"] = int(value)
                else:
                    raise ValueError("unknown config key: " + key)
            config = parsed
        tiers = config.get("tiers", {})
        if not tiers:
            raise ValueError("at least one tier is required")
        for name, spec in tiers.items():
            rate = float(spec.get("rate", 0))
            burst = int(spec.get("burst", 0))
            if rate <= 0 or burst <= 0:
                raise ValueError("tier %s needs a positive rate and burst" % name)
            if burst < rate:
                burst = int(math.ceil(rate))
            self.tiers[name] = {"rate": rate, "burst": burst}
        for endpoint, cost in config.get("costs", {}).items():
            if cost < 1:
                raise ValueError("cost of %s must be at least 1" % endpoint)
            self.endpoint_costs[endpoint] = cost
        for client in config.get("block", []):
            self.blocked.add(client)
        self.max_strikes = int(config.get("strikes", 0))

    def register(self, client_id, tier="free", now=None):
        if tier not in self.tiers:
            raise KeyError("unknown tier: " + tier)
        if client_id in self.clients:
            raise ValueError("client already registered: " + client_id)
        if now is None:
            now = self.clock()
        self.clients[client_id] = {
            "tier": tier,
            "tokens": float(self.tiers[tier]["burst"]),
            "updated": now,
            "allowed": 0,
            "denied": 0,
            "strikes": 0,
        }

    def allow(self, client_id, endpoint="/", now=None):
        if isinstance(endpoint, bytes):
            endpoint = endpoint.decode("ascii")
        if not endpoint.startswith("/"):
            raise ValueError("endpoint must start with '/': " + endpoint)
        if now is None:
            now = self.clock()
        cost = self.endpoint_costs.get(endpoint, 1)
        stats = self.per_endpoint.setdefault(endpoint, {"allowed": 0, "denied": 0})
        if client_id in self.blocked:
            self.counters["blocked"] += 1
            stats["denied"] += 1
            return False
        client = self.clients.get(client_id)
        if client is None:
            self.counters["unknown"] += 1
            stats["denied"] += 1
            return False
        tier = self.tiers[client["tier"]]
        if cost > tier["burst"]:
            raise ValueError("endpoint %s can never fit tier %s" % (endpoint, client["tier"]))
        elapsed = now - client["updated"]
        if elapsed > 0:
            client["tokens"] = min(float(tier["burst"]), client["tokens"] + elapsed * tier["rate"])
            client["updated"] = now
        if elapsed >= 3600:
            client["strikes"] = 0
        if client["tokens"] >= cost:
            client["tokens"] -= cost
            client["allowed"] += 1
            client["strikes"] = 0
            self.counters["allowed"] += 1
            stats["allowed"] += 1
            return True
        client["denied"] += 1
        client["strikes"] += 1
        self.counters["denied"] += 1
        stats["denied"] += 1
        if self.max_strikes and client["strikes"] >= self.max_strikes:
            self.blocked.add(client_id)
        return False

    def retry_after(self, client_id, endpoint="/", now=None):
        if now is None:
            now = self.clock()
        if client_id in self.blocked or client_id not in self.clients:
            return None
        client = self.clients[client_id]
        tier = self.tiers[client["tier"]]
        cost = self.endpoint_costs.get(endpoint, 1)
        elapsed = max(0.0, now - client["updated"])
        tokens = min(float(tier["burst"]), client["tokens"] + elapsed * tier["rate"])
        if tokens >= cost:
            return 0.0
        return round((cost - tokens) / tier["rate"], 3)

    def tokens(self, client_id):
        return self.clients[client_id]["tokens"]

    def unblock(self, client_id):
        self.blocked.discard(client_id)
        if client_id in self.clients:
            self.clients[client_id]["strikes"] = 0

    def stats(self):
        result = dict(self.counters)
        result["clients"] = len(self.clients)
        result["endpoints"] = {k: dict(v) for k, v in self.per_endpoint.items()}
        return result

    def report(self):
        lines = []
        unused_total = 0
        for name in self.tiers:
            lines.append("[%s] rate=%g burst=%d" % (
                name, self.tiers[name]["rate"], self.tiers[name]["burst"]))
            members = []
            for client_id, client in self.clients.items():
                if client["tier"] == name:
                    flag = " BLOCKED" if client_id in self.blocked else ""
                    members.append("  %s allowed=%d denied=%d%s" % (
                        client_id, client["allowed"], client["denied"], flag))
            if not members:
                members.append("  (no clients)")
            lines.extend(sorted(members))
        return "\n".join(lines)

    def dump(self):
        return {"tiers": self.tiers, "costs": self.endpoint_costs,
                "blocked": sorted(self.blocked)}
