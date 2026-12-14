"""Behavioural tests for the shipping package.

Only the public, already snake_case entry points are exercised here:
parcels.parse_parcel_line, rates.quote_shipment, labels.build_label and
labels.manifest_summary. Every one of them calls internal helpers in the
other modules, so a rename that misses a call site breaks these tests.
The test suite is read-only: the agent may not modify this file.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from shipping import labels, parcels, rates  # noqa: E402


ADDRESS = {
    "name": "Ada Lovelace",
    "street": "12 St James's Square",
    "city": "London",
    "postcode": "SW1Y 4JH",
}


# ---------------------------------------------------------------------------
# parcels.parse_parcel_line
# ---------------------------------------------------------------------------


def test_parse_basic_line():
    parcel = parcels.parse_parcel_line("P-1; 2.5kg; 30x20x10")
    assert parcel.parcel_id == "P-1"
    assert parcel.weight == 2.5
    assert parcel.dims == (30, 20, 10)


def test_parse_grams_and_custom_separator():
    parcel = parcels.parse_parcel_line("P-2|800g|10 x 10 x 10", separator="|")
    assert parcel.weight == pytest.approx(0.8)
    assert parcel.dims == (10, 10, 10)


def test_parse_plain_number_is_kilograms():
    assert parcels.parse_parcel_line("P-3;4;10x10x10").weight == 4.0


@pytest.mark.parametrize("line", [
    "P-4;2kg",
    ";2kg;10x10x10",
    "P-5;0kg;10x10x10",
    "P-6;71kg;10x10x10",
    "P-7;2kg;10x10",
    "P-8;2kg;10x0x10",
    "P-9;heavy;10x10x10",
])
def test_parse_rejects_bad_lines(line):
    with pytest.raises(ValueError):
        parcels.parse_parcel_line(line)


# ---------------------------------------------------------------------------
# rates.quote_shipment
# ---------------------------------------------------------------------------


def test_quote_single_parcel_zone_a():
    parcel = parcels.parse_parcel_line("P-1;2.2kg;30x20x10")
    # billable 2.5 kg -> 4.5 + 2.5 * 1.2 = 7.5
    assert rates.quote_shipment([parcel], "a") == 7.5


def test_quote_uses_volumetric_weight_when_heavier():
    parcel = parcels.parse_parcel_line("P-1;1kg;50x40x30")
    # 60000 / 5000 = 12 kg billable -> (4.5 + 14.4) * 1.3
    assert rates.quote_shipment([parcel], " B ") == 24.57


def test_quote_oversize_and_express():
    parcel = parcels.parse_parcel_line("P-1;5kg;130x10x10")
    # (4.5 + 5 * 1.2) * 1.8 + 15 = 33.9, express x1.75 = 59.325
    assert rates.quote_shipment([parcel], "C", express=True) == 59.33


def test_quote_sums_multiple_parcels():
    shipment = [
        parcels.parse_parcel_line("P-1;1kg;10x10x10"),
        parcels.parse_parcel_line("P-2;3.1kg;10x10x10"),
    ]
    assert rates.quote_shipment(shipment, "D") == 34.56


def test_quote_unknown_zone_raises_key_error():
    parcel = parcels.parse_parcel_line("P-1;1kg;10x10x10")
    with pytest.raises(KeyError):
        rates.quote_shipment([parcel], "Z")


def test_quote_empty_shipment_raises():
    with pytest.raises(ValueError):
        rates.quote_shipment([], "A")


# ---------------------------------------------------------------------------
# labels.build_label
# ---------------------------------------------------------------------------


def test_label_standard_parcel():
    parcel = parcels.parse_parcel_line("P-1;2.2kg;30x20x10")
    assert labels.build_label(parcel, "a", ADDRESS) == [
        "CARRIER: NORTHWIND FREIGHT",
        "TRACKING: NWAB413639",
        "SHIP TO: Ada Lovelace, 12 St James's Square, London, SW1Y 4JH",
        "WEIGHT: 2.5 kg",
    ]


def test_label_tracking_code_is_deterministic_and_zone_insensitive():
    parcel = parcels.parse_parcel_line("P-77;1kg;10x10x10")
    first = labels.build_label(parcel, "b", ADDRESS)[1]
    second = labels.build_label(parcel, "B", ADDRESS)[1]
    assert first == second
    assert first.startswith("TRACKING: NW")
    code = first.split(": ")[1]
    assert len(code) == 10 and code == code.upper()


def test_label_tracking_code_differs_per_parcel():
    a = parcels.parse_parcel_line("P-1;1kg;10x10x10")
    b = parcels.parse_parcel_line("P-2;1kg;10x10x10")
    assert labels.build_label(a, "A", ADDRESS)[1] != (
        labels.build_label(b, "A", ADDRESS)[1]
    )


def test_label_remote_and_oversize_handling():
    parcel = parcels.parse_parcel_line("P-9;3kg;125x20x20")
    lines = labels.build_label(parcel, "d", {"name": "Bob", "city": "Oban"})
    assert lines[2] == "SHIP TO: Bob, Oban"
    assert lines[3] == "WEIGHT: 10.0 kg"
    assert lines[4:] == ["HANDLING: REMOTE AREA", "HANDLING: OVERSIZE"]


def test_label_skips_empty_address_parts():
    parcel = parcels.parse_parcel_line("P-1;1kg;10x10x10")
    lines = labels.build_label(parcel, "A", {"name": "Cy", "street": ""})
    assert lines[2] == "SHIP TO: Cy"


# ---------------------------------------------------------------------------
# labels.manifest_summary
# ---------------------------------------------------------------------------


def test_manifest_summary_groups_by_zone():
    summary = labels.manifest_summary([
        ("P-1;2.2kg;30x20x10", "a"),
        ("P-2;1kg;50x40x30", "B"),
        ("P-3;0.4kg;10x10x10", "A "),
    ])
    assert list(summary) == ["A", "B"]
    assert summary["A"] == {"parcels": 2, "weight": 3.0, "cost": 12.6}
    assert summary["B"] == {"parcels": 1, "weight": 12.0, "cost": 24.57}


def test_manifest_summary_empty():
    assert labels.manifest_summary([]) == {}


def test_manifest_summary_propagates_parse_errors():
    with pytest.raises(ValueError):
        labels.manifest_summary([("broken", "A")])
