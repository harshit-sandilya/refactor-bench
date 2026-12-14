"""Unit tables for the converter: length, mass and temperature symbols."""

from typing import Dict, Iterator

KELVIN_OFFSET = 273.15
RANKINE_RATIO = 1.8

LENGTH_FACTORS = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "km": 1000.0,
    "in": 0.0254,
    "ft": 0.3048,
    "yd": 0.9144,
    "mi": 1609.344,
}

MASS_FACTORS = {
    "mg": 0.000001,
    "g": 0.001,
    "kg": 1.0,
    "oz": 0.028349523125,
    "lb": 0.45359237,
    "st": 6.35029318,
}

TEMPERATURE_UNITS = ("C", "F", "K", "R")


class UnknownUnitError(LookupError):
    """Raised when a unit symbol is not recognised."""


def category_of(symbol: str) -> str:
    """Return the category ("length", "mass" or "temperature") of *symbol*."""
    if symbol in LENGTH_FACTORS:
        return "length"
    if symbol in MASS_FACTORS:
        return "mass"
    if symbol in TEMPERATURE_UNITS:
        return "temperature"
    raise UnknownUnitError(f"unknown unit {symbol!r}")


def factor_for(symbol: str) -> float:
    """Return the multiplier from one *symbol* to its category's SI unit."""
    if category_of(symbol) == "length":
        table = LENGTH_FACTORS
    else:
        table = MASS_FACTORS
    return table[symbol]


def iter_units(category: str) -> Iterator[str]:
    """Walk the unit symbols of one category, smallest first.

    Yields:
        Each symbol in ascending order of size.
    """
    tables: Dict[str, Dict[str, float]] = {
        "length": LENGTH_FACTORS,
        "mass": MASS_FACTORS,
    }
    if category not in tables:
        raise UnknownUnitError(f"no linear units for {category!r}")
    for symbol, _ in sorted(tables[category].items(), key=lambda kv: kv[1]):
        yield symbol
