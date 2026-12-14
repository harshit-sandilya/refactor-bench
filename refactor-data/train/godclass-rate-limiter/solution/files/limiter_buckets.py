"""Token buckets and per-client throttling state."""

_IDLE_RESET_SECONDS = 3600


class TokenBucket:
    """A refilling bucket of request tokens."""

    def __init__(
        self, rate: float, burst: int, tokens: float, updated: float
    ) -> None:
        self.rate = rate
        self.burst = burst
        self.tokens = tokens
        self.updated = updated

    def level_at(self, now: float) -> float:
        """Return the token level at ``now`` without changing the bucket."""
        elapsed = max(0.0, now - self.updated)
        return min(float(self.burst), self.tokens + elapsed * self.rate)

    def refill(self, now: float) -> float:
        """Refill the bucket up to ``now`` and return the elapsed seconds."""
        elapsed = now - self.updated
        if elapsed > 0:
            self.tokens = self.level_at(now)
            self.updated = now
        return elapsed

    def wait_for(self, cost: int, now: float) -> float:
        """Return the seconds until ``cost`` tokens are available."""
        level = self.level_at(now)
        if level >= cost:
            return 0.0
        return round((cost - level) / self.rate, 3)


class ClientState:
    """Bucket and counters of one registered client."""

    def __init__(self, tier: str, bucket: TokenBucket) -> None:
        self.tier = tier
        self.bucket = bucket
        self.allowed = 0
        self.denied = 0
        self.strikes = 0

    def try_consume(self, cost: int, now: float) -> bool:
        """Refill, then take ``cost`` tokens if available.

        Returns:
            True when the request is allowed.
        """
        elapsed = self.bucket.refill(now)
        if elapsed >= _IDLE_RESET_SECONDS:
            self.strikes = 0
        if self.bucket.tokens >= cost:
            self.bucket.tokens -= cost
            self.allowed += 1
            self.strikes = 0
            return True
        self.denied += 1
        self.strikes += 1
        return False


def new_client(tier_name: str, tier: dict, now: float) -> ClientState:
    """Create a client whose bucket starts full."""
    bucket = TokenBucket(
        rate=tier["rate"],
        burst=tier["burst"],
        tokens=float(tier["burst"]),
        updated=now,
    )
    return ClientState(tier=tier_name, bucket=bucket)
