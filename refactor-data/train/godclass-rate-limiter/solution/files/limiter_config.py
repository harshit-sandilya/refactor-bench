"""Parsing and validation of rate-limiter configuration."""

import math


def _parse_tier_value(value: str) -> dict:
    """Turn a ``rate/burst`` string into a raw tier dict."""
    if "/" not in value:
        raise ValueError("tier needs rate/burst: " + value)
    rate, burst = value.split("/", 1)
    return {"rate": float(rate), "burst": int(burst)}


def _parse_entry(key: str, value: str, parsed: dict) -> None:
    """Store one ``key=value`` entry of a spec string into ``parsed``."""
    if key.startswith("tier."):
        parsed.setdefault("tiers", {})[key[5:]] = _parse_tier_value(value)
    elif key.startswith("cost."):
        parsed.setdefault("costs", {})[key[5:]] = int(value)
    elif key == "block":
        names = [c.strip() for c in value.split(",")]
        parsed["block"] = [name for name in names if name]
    elif key == "strikes":
        parsed["strikes"] = int(value)
    else:
        raise ValueError("unknown config key: " + key)


def parse_spec_string(text: str) -> dict:
    """Convert a ``key=value; ...`` spec string into a config dict.

    Raises:
        ValueError: on malformed entries or unknown keys.
    """
    parsed: dict = {}
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" not in chunk:
            raise ValueError("malformed config entry: " + chunk)
        key, value = chunk.split("=", 1)
        _parse_entry(key.strip(), value.strip(), parsed)
    return parsed


def build_tiers(raw_tiers: dict) -> dict[str, dict]:
    """Validate raw tier specs and return normalised ``{rate, burst}`` dicts.

    Raises:
        ValueError: if no tier is given or a tier is not positive.
    """
    if not raw_tiers:
        raise ValueError("at least one tier is required")
    tiers = {}
    for name, spec in raw_tiers.items():
        rate = float(spec.get("rate", 0))
        burst = int(spec.get("burst", 0))
        if rate <= 0 or burst <= 0:
            raise ValueError(
                "tier %s needs a positive rate and burst" % name
            )
        tiers[name] = {"rate": rate, "burst": max(burst, math.ceil(rate))}
    return tiers


def build_costs(raw_costs: dict) -> dict[str, int]:
    """Validate per-endpoint token costs.

    Raises:
        ValueError: if a cost is below one token.
    """
    for endpoint, cost in raw_costs.items():
        if cost < 1:
            raise ValueError("cost of %s must be at least 1" % endpoint)
    return dict(raw_costs)


def load(config: dict | str) -> dict:
    """Parse ``config`` (dict or spec string) into validated settings."""
    if isinstance(config, str):
        config = parse_spec_string(config)
    return {
        "tiers": build_tiers(config.get("tiers", {})),
        "costs": build_costs(config.get("costs", {})),
        "block": set(config.get("block", [])),
        "strikes": int(config.get("strikes", 0)),
    }
