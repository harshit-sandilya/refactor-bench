"""Convert quantities between length, mass and temperature units."""

import collections
import itertools
import math
import re
from typing import Callable, Dict, List, Optional, Tuple

import units

QUANTITY_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*([A-Za-z]+)\s*$")
DEFAULT_PRECISION = 4
RANKINE_ZERO_F = 459.67

_TEMPERATURE_FORMULAS: Dict[Tuple[str, str], Callable[[float], float]] = {
    ("C", "F"): lambda v: v * units.RANKINE_RATIO + 32,
    ("C", "K"): lambda v: v + units.KELVIN_OFFSET,
    ("C", "R"): lambda v: (v + units.KELVIN_OFFSET) * units.RANKINE_RATIO,
    ("F", "C"): lambda v: (v - 32) / units.RANKINE_RATIO,
    ("F", "K"): lambda v: (v - 32) / units.RANKINE_RATIO + units.KELVIN_OFFSET,
    ("F", "R"): lambda v: v + RANKINE_ZERO_F,
    ("K", "C"): lambda v: v - units.KELVIN_OFFSET,
    ("K", "F"): lambda v: (v - units.KELVIN_OFFSET) * units.RANKINE_RATIO + 32,
    ("K", "R"): lambda v: v * units.RANKINE_RATIO,
    ("R", "K"): lambda v: v / units.RANKINE_RATIO,
    ("R", "C"): lambda v: v / units.RANKINE_RATIO - units.KELVIN_OFFSET,
    ("R", "F"): lambda v: v - RANKINE_ZERO_F,
}


def _split_number(text: str) -> Tuple[float, str]:
    match = QUANTITY_RE.match(text)
    if match is None:
        raise ValueError(f"cannot parse quantity {text!r}")
    return float(match.group(1)), match.group(2)


def convert_temperature(value: float, source: str, target: str) -> float:
    """Convert a temperature between Celsius, Fahrenheit, Kelvin, Rankine."""
    if source == target:
        return value
    formula = _TEMPERATURE_FORMULAS.get((source, target))
    if formula is None:
        raise units.UnknownUnitError(
            f"unknown temperature unit {source!r} or {target!r}"
        )
    return formula(value)


def convert(
    value: float, source: str, target: str, precision: int = DEFAULT_PRECISION
) -> float:
    """Convert *value* from unit *source* to unit *target*, rounded."""
    kind = units.category_of(source)
    if kind != units.category_of(target):
        raise ValueError(
            f"cannot convert {kind} to {units.category_of(target)}"
        )
    if kind == "temperature":
        result = convert_temperature(value, source, target)
    else:
        result = value * units.factor_for(source) / units.factor_for(target)
    return round(result, precision)


def convert_text(
    text: str, target: str, precision: int = DEFAULT_PRECISION
) -> str:
    """Parse a quantity such as ``"3 ft"`` and render it in *target*."""
    number, unit = _split_number(text)
    return f"{convert(number, unit, target, precision):g} {target}"


def conversion_table(
    category: str, value: float = 1.0
) -> "collections.OrderedDict[Tuple[str, str], float]":
    """Every pairwise conversion of *value* between units of *category*."""
    symbols = list(units.iter_units(category))
    table = collections.OrderedDict()
    for a, b in itertools.product(symbols, repeat=2):
        if a != b:
            table[(a, b)] = convert(value, a, b)
    return table


def best_unit(value: float, source: str) -> str:
    """Pick the unit that expresses *value* with the smallest number >= 1."""
    kind = units.category_of(source)
    base = value * units.factor_for(source)
    best = source
    for symbol in units.iter_units(kind):
        if abs(base / units.factor_for(symbol)) >= 1:
            best = symbol
    return best


def humanize(value: float, source: str, precision: int = 2) -> str:
    """Render *value* in the most readable unit of its category."""
    best = best_unit(value, source)
    amount = convert(value, source, best, precision)
    return f"{amount:g} {best}"


def magnitude(value: float, source: str) -> int:
    """Order of magnitude of *value* expressed in the SI base unit."""
    base = abs(value * units.factor_for(source))
    return math.floor(math.log10(base)) if base else 0


def sum_quantities(
    texts: List[str],
    target: str,
    precision: int = DEFAULT_PRECISION,
    skipped: Optional[List[str]] = None,
) -> float:
    """Add up quantity strings like ``"3 ft"`` in a common *target* unit."""
    if skipped is None:
        skipped = []
    total = 0.0
    for text in texts:
        try:
            number, unit = _split_number(text)
            total += convert(number, unit, target, 12)
        except (ValueError, LookupError):
            skipped.append(text)
    return round(total, precision)
