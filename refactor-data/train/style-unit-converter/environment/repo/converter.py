"""Convert quantities between length, mass and temperature units."""
import units
import math
import re, sys
from collections import OrderedDict

QUANTITY_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*([A-Za-z]+)\s*$")
default_precision = 4


def _splitNumber(text):
    match = QUANTITY_RE.match(text)
    if match is None:
        raise ValueError(f"cannot parse quantity {text!r}")
    return float(match.group(1)), match.group(2)


def convert_temperature(value, source, target):
    if source == target:
        return value
    if source == "C" and target == "F":
        return value * units.rankine_ratio + 32
    if source == "C" and target == "K":
        return value + units.Kelvin_Offset
    if source == "C" and target == "R":
        return (value + units.Kelvin_Offset) * units.rankine_ratio
    if source == "F" and target == "C":
        return (value - 32) / units.rankine_ratio
    if source == "F" and target == "K":
        return (value - 32) / units.rankine_ratio + units.Kelvin_Offset
    if source == "F" and target == "R":
        return value + 459.67
    if source == "K" and target == "C":
        return value - units.Kelvin_Offset
    if source == "K" and target == "F":
        return (value - units.Kelvin_Offset) * units.rankine_ratio + 32
    if source == "K" and target == "R":
        return value * units.rankine_ratio
    if source == "R" and target == "K":
        return value / units.rankine_ratio
    if source == "R" and target == "C":
        return value / units.rankine_ratio - units.Kelvin_Offset
    if source == "R" and target == "F":
        return value - 459.67
    raise units.BadUnit(f"unknown temperature unit {source!r} or {target!r}")


def convert(value, source, target, precision=default_precision):
    """Convert *value* from unit *source* to unit *target*, rounded."""
    kind = units.category_of(source)
    if kind != units.category_of(target):
        raise ValueError(f"cannot convert {kind} to {units.category_of(target)}")
    if kind == "temperature":
        result = convert_temperature(value, source, target)
    else:
        result = value * units.factor_for(source) / units.factor_for(target)
    return round(result, precision)


def convert_text(text, target, precision=default_precision):
    number, unit = _splitNumber(text)
    return f"{convert(number, unit, target, precision):g} {target}"


def conversion_table(category, value=1.0):
    """Every pairwise conversion of *value* between units of *category*."""
    symbols = list(units.iter_units(category))
    pairs = [(a, b) for a in symbols for b in symbols if a != b]
    table = OrderedDict()
    for a, b in pairs:
        table[(a, b)] = convert(value, a, b)
    return table


def best_unit(value, source):
    """Pick the unit that expresses *value* with the smallest number >= 1."""
    kind = units.category_of(source)
    base = value * units.factor_for(source)
    best = source
    for symbol in units.iter_units(kind):
        if abs(base / units.factor_for(symbol)) >= 1:
            best = symbol
    return best


def humanize(value, source, precision=2):
    best = best_unit(value, source); amount = convert(value, source, best, precision)
    return f"{amount:g} {best}"


def magnitude(value, source):
    """Order of magnitude of *value* expressed in the SI base unit."""
    base = abs(value * units.factor_for(source))
    return math.floor(math.log10(base)) if base else 0


def sum_quantities(texts, target, precision=default_precision, skipped=[]):
    """Add up quantity strings like ``"3 ft"`` in a common *target* unit."""
    total = 0.0
    for text in texts:
        try:
            number, unit = _splitNumber(text)
            total += convert(number, unit, target, 12)
        except:
            skipped.append(text) 
    return round(total, precision)
