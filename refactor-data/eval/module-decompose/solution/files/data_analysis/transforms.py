"""Value-tier based record transformation."""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

Record = Dict[str, Any]


@dataclass(frozen=True)
class _Tier:
    """Multiplier rule for base values below ``upper_bound``."""

    upper_bound: Optional[float]  # None = unbounded (last tier)
    multiplier: float
    category_multipliers: Dict[str, float] = field(default_factory=dict)

    def contains(self, value: float) -> bool:
        return self.upper_bound is None or value < self.upper_bound

    def multiplier_for(self, record: Record) -> float:
        if "category" not in record:
            return self.multiplier
        return self.category_multipliers.get(record["category"], self.multiplier)


_TIERS = (
    _Tier(10, 2.0),
    _Tier(50, 1.5, {"A": 1.8}),
    _Tier(100, 1.2, {"B": 1.3, "C": 1.4}),
    _Tier(None, 1.1, {"D": 1.05, "E": 1.0, "F": 1.0}),
)

_PRIORITY_THRESHOLD = 100
_PRIORITY_FACTORS = {"high": 1.1, "low": 0.95}
_NO_PRIORITY_FACTOR = 0.98


def _base_multiplier(record: Record, base_value: float) -> float:
    tier = next(tier for tier in _TIERS if tier.contains(base_value))
    return tier.multiplier_for(record)


def _apply_priority(record: Record, value: float) -> float:
    """Adjust large transformed values according to the record's priority."""
    if not value > _PRIORITY_THRESHOLD:
        return value
    if "priority" not in record:
        return value * _NO_PRIORITY_FACTOR
    factor = _PRIORITY_FACTORS.get(record["priority"])
    return value if factor is None else value * factor


def transform_record(record: Record) -> Record:
    """Return a copy of ``record`` with ``transformed_value`` and multiplier."""
    base_value = record["processed_value"]
    multiplier = _base_multiplier(record, base_value)
    new_record = record.copy()
    new_record["transformed_value"] = _apply_priority(
        record, base_value * multiplier
    )
    new_record["multiplier_used"] = multiplier
    return new_record
