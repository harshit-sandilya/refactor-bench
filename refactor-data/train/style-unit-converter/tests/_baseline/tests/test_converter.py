"""Behavioural tests for units.py and converter.py (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import converter  # noqa: E402
import units  # noqa: E402


@pytest.mark.parametrize(
    "value,source,target,expected",
    [
        (100, "C", "F", 212.0),
        (212, "F", "K", 373.15),
        (0, "K", "C", -273.15),
        (491.67, "R", "C", 0.0),
        (300, "K", "R", 540.0),
        (10, "R", "F", -449.67),
        (25, "C", "R", 536.67),
        (50, "F", "R", 509.67),
        (-40, "F", "C", -40.0),
        (100, "R", "K", 55.5556),
        (373.15, "K", "F", 212.0),
        (12.5, "C", "C", 12.5),
    ],
)
def test_temperature_conversions(value, source, target, expected):
    assert converter.convert(value, source, target) == expected


@pytest.mark.parametrize(
    "value,source,target,precision,expected",
    [
        (1, "mi", "km", 4, 1.6093),
        (12, "in", "ft", 4, 1.0),
        (1, "lb", "oz", 4, 16.0),
        (2.5, "st", "kg", 2, 15.88),
    ],
)
def test_linear_conversions(value, source, target, precision, expected):
    assert converter.convert(value, source, target, precision) == expected


def test_convert_rejects_mixed_categories():
    with pytest.raises(ValueError, match="cannot convert length to mass"):
        converter.convert(1, "m", "kg")


def test_unknown_unit_is_lookup_error():
    with pytest.raises(LookupError, match="unknown unit 'parsec'"):
        converter.convert(1, "parsec", "m")


def test_category_of():
    assert units.category_of("yd") == "length"
    assert units.category_of("st") == "mass"
    assert units.category_of("K") == "temperature"


def test_factor_for():
    assert units.factor_for("km") == 1000.0
    assert units.factor_for("g") == 0.001


def test_iter_units_sorted_by_size():
    assert list(units.iter_units("length")) == ["mm", "cm", "in", "ft", "yd", "m", "km", "mi"]
    assert list(units.iter_units("mass"))[:3] == ["mg", "g", "oz"]


def test_iter_units_rejects_temperature():
    with pytest.raises(LookupError, match="no linear units for 'temperature'"):
        list(units.iter_units("temperature"))


def test_convert_text():
    assert converter.convert_text(" 3 ft", "m") == "0.9144 m"
    assert converter.convert_text("1.5kg", "lb", 3) == "3.307 lb"


def test_convert_text_rejects_garbage():
    with pytest.raises(ValueError, match="cannot parse quantity"):
        converter.convert_text("three feet", "m")


def test_conversion_table():
    table = converter.conversion_table("mass")
    assert len(table) == 30
    assert list(table)[:3] == [("mg", "g"), ("mg", "oz"), ("mg", "lb")]
    assert table[("g", "kg")] == 0.001
    assert ("kg", "kg") not in table


def test_best_unit():
    assert converter.best_unit(1500, "m") == "km"
    assert converter.best_unit(0.5, "m") == "ft"
    assert converter.best_unit(0.0004, "kg") == "mg"


def test_humanize():
    assert converter.humanize(2500, "g") == "2.5 kg"
    assert converter.humanize(36, "in") == "1 yd"


def test_magnitude():
    assert converter.magnitude(1500, "m") == 3
    assert converter.magnitude(0, "m") == 0
    assert converter.magnitude(3, "mg") == -6


def test_sum_quantities_collects_skipped():
    skipped = []
    total = converter.sum_quantities(["1 m", "50 cm", "x", "2 lb", "3 ft"], "cm", 2, skipped)
    assert total == 241.44
    assert skipped == ["x", "2 lb"]


def test_sum_quantities_default_skip_list():
    assert converter.sum_quantities(["1 km", "500 m"], "km") == 1.5
