"""Per-record preprocessing, validation and normalisation rules."""

from typing import Any, Dict, Optional, Tuple

Record = Dict[str, Any]

# Multiplier applied to positive numeric values, keyed by category.
_CATEGORY_FACTORS = {"A": 2, "B": 2, "C": 2, "D": 1.5}
_UNLISTED_CATEGORY_FACTOR = 1
_NO_CATEGORY_FACTOR = 1.1
_NON_NUMERIC_FACTOR = 1.5
_ALT_VALUE_FACTOR = 0.8

_KNOWN_CATEGORIES = ("A", "B", "C", "D", "E")
_PRIORITY_BY_CATEGORY = {"A": "high", "B": "medium", "C": "medium"}


# ── Preprocessing ────────────────────────────────────────────────────────────


def _with_processed_value(record: Record, processed_value: Any) -> Record:
    new_record = record.copy()
    new_record["processed_value"] = processed_value
    return new_record


def _category_factor(record: Record) -> float:
    if "category" not in record:
        return _NO_CATEGORY_FACTOR
    return _CATEGORY_FACTORS.get(record["category"], _UNLISTED_CATEGORY_FACTOR)


def _preprocess_non_numeric(record: Record, value: Any) -> Optional[Record]:
    """Coerce a positive non-int/float value (e.g. ``Decimal``) to float."""
    try:
        numeric = float(value)
    except (ValueError, TypeError):
        return None
    return _with_processed_value(record, numeric * _NON_NUMERIC_FACTOR)


def _preprocess_alt_value(record: Record) -> Optional[Record]:
    """Handle a record without a ``value`` field."""
    if not record.get("has_alt_value", False):
        return None
    alt_value = record.get("alt_value", 0)
    return _with_processed_value(record, alt_value * _ALT_VALUE_FACTOR)


def preprocess_record(record: Record) -> Optional[Record]:
    """Return the preprocessed copy of ``record``, or ``None`` to drop it."""
    if "value" not in record:
        return _preprocess_alt_value(record)

    value = record["value"]
    if not value > 0:
        return record.copy() if record.get("keep_zeros", False) else None
    if isinstance(value, (int, float)):
        return _with_processed_value(record, value * _category_factor(record))
    return _preprocess_non_numeric(record, value)


# ── Validation / normalisation ───────────────────────────────────────────────


def _has_valid_id(record: Any) -> bool:
    return (
        isinstance(record, dict)
        and "id" in record
        and isinstance(record["id"], (int, str))
    )


def _normalize_value(record: Record) -> Tuple[float, int]:
    """Return ``(value, error_count)`` for the record's ``value`` field."""
    if "value" not in record:
        return 0.0, 0
    value = record["value"]
    if isinstance(value, (int, float)):
        return float(value), 0
    if isinstance(value, str):
        try:
            return float(value), 0
        except ValueError:
            return 0.0, 1
    return 0.0, 1


def _normalize_category(record: Record) -> str:
    if "category" not in record:
        return "DEFAULT"
    category = record["category"]
    return category if category in _KNOWN_CATEGORIES else "UNKNOWN"


def _priority(value: float, category: str) -> str:
    if not value > 0:
        return "none"
    return _PRIORITY_BY_CATEGORY.get(category, "low")


def normalize_record(record: Any) -> Tuple[Optional[Record], int]:
    """Validate and normalise one record.

    Returns:
        ``(normalized_record, error_count)``. ``normalized_record`` is ``None``
        when the record is rejected outright (not a dict / missing or invalid
        ``id``); otherwise it may still carry a recoverable value error.
    """
    if not _has_valid_id(record):
        return None, 1

    value, value_errors = _normalize_value(record)
    category = _normalize_category(record)
    normalized = {
        "id": record["id"],
        "value": value,
        "category": category,
        "priority": _priority(value, category),
    }
    return normalized, value_errors
