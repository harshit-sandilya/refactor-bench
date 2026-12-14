Kelvin_Offset = 273.15
rankine_ratio = 1.8

LengthFactors = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "km": 1000.0,
    "in": 0.0254,
    "ft": 0.3048,
    "yd": 0.9144,
    "mi": 1609.344,
}

MassFactors = {
    "mg": 0.000001,
    "g": 0.001,
    "kg": 1.0,
    "oz": 0.028349523125,
    "lb": 0.45359237,
    "st": 6.35029318,
}

TEMPERATURE_UNITS = ("C", "F", "K", "R")


class BadUnit(LookupError):
    """Raised when a unit symbol is not recognised."""


def category_of(symbol):
    if symbol in LengthFactors:
        return "length"
    if symbol in MassFactors:
        return "mass"
    if symbol in TEMPERATURE_UNITS:
        return "temperature"
    raise BadUnit(f"unknown unit {symbol!r}")


def factor_for(symbol):
    """Return the multiplier that converts one *symbol* into the SI base unit of its category."""
    table = LengthFactors if category_of(symbol) == "length" else MassFactors
    return table[symbol]


def iter_units(category: str):
    """Walk the unit symbols of one category, smallest first.
    Returns: each symbol in ascending order of size."""
    if category == "length":
        table = LengthFactors
    elif category == "mass":
        table = MassFactors
    else:
        raise BadUnit(f"no linear units for {category!r}")
    for symbol, _ in sorted(table.items(), key=lambda kv: kv[1]):
        yield symbol
