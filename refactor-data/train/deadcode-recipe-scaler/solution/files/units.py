"""Kitchen unit conversions and friendly amount formatting."""

from fractions import Fraction

ML_PER_UNIT = {"ml": 1, "tsp": 5, "tbsp": 15, "cup": 240, "l": 1000}
GRAMS_PER_UNIT = {"g": 1, "oz": 28.35, "lb": 453.6, "kg": 1000}
VOLUME_LADDER = ("l", "cup", "tbsp", "tsp")


def unit_kind(unit: str) -> str:
    """Classify a unit as ``volume``, ``mass`` or ``count``."""
    key = unit.lower()
    if key in ML_PER_UNIT:
        return "volume"
    if key in GRAMS_PER_UNIT:
        return "mass"
    return "count"


def to_base(amount: float, unit: str) -> float:
    """Convert to millilitres (volume) or grams (mass); counts pass through."""
    kind = unit_kind(unit)
    if kind == "volume":
        return amount * ML_PER_UNIT[unit.lower()]
    if kind == "mass":
        return amount * GRAMS_PER_UNIT[unit.lower()]
    return amount


def best_volume_unit(millilitres: float) -> tuple[float, str]:
    """Largest ladder unit the volume fills at least once."""
    for unit in VOLUME_LADDER:
        size = ML_PER_UNIT[unit]
        if millilitres >= size:
            return millilitres / size, unit
    return millilitres, "ml"


def pretty_amount(amount: float) -> str:
    """Render ``1.5`` as ``"1 1/2"`` using halves, thirds and quarters."""
    frac = Fraction(amount).limit_denominator(4)
    whole, rest = divmod(frac.numerator, frac.denominator)
    if rest == 0:
        return str(whole)
    tail = f"{rest}/{frac.denominator}"
    return f"{whole} {tail}" if whole else tail
