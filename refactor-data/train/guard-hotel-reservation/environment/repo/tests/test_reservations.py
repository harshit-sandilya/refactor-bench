"""Behavioural tests for reservations.py (read-only).

Every rejection reason, price rule and fee tier is pinned here, so the
control flow can be restructured freely as long as results stay identical.
"""

from datetime import date

import pytest

from reservations import (
    cancellation_fee,
    quote_total,
    room_is_free,
    validate_request,
)

TODAY = date(2025, 3, 3)  # a Monday


def request(**changes):
    base = {
        "guest": {"name": "Ada Byron", "age": 36},
        "room_type": "double",
        "check_in": date(2025, 3, 10),
        "check_out": date(2025, 3, 13),
        "party_size": 2,
    }
    base.update(changes)
    return base


def test_valid_request_is_accepted():
    assert validate_request(request(), TODAY) is None
    no_party = request()
    del no_party["party_size"]
    assert validate_request(no_party, TODAY) is None


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"guest": None}, "guest details are required"),
        ({"guest": {"age": 40}}, "guest name is required"),
        ({"guest": {"name": "Kid", "age": 16}}, "lead guest must be an adult"),
        ({"guest": {"name": "No Age"}}, "lead guest must be an adult"),
        ({"room_type": "penthouse"}, "unknown room type"),
        ({"check_in": None}, "both dates are required"),
        ({"check_out": None}, "both dates are required"),
        ({"check_in": date(2025, 3, 2)}, "check-in date is in the past"),
        (
            {"check_in": date(2026, 3, 4), "check_out": date(2026, 3, 6)},
            "bookings open one year ahead",
        ),
        ({"check_out": date(2025, 3, 10)}, "check-out must be after check-in"),
        ({"check_out": date(2025, 4, 1)}, "stays are limited to 21 nights"),
        ({"party_size": 0}, "party size must be at least 1"),
        ({"party_size": 3}, "a double room sleeps at most 2"),
        ({"room_type": "suite", "party_size": 4}, "a suite room sleeps at most 3"),
    ],
)
def test_rejection_reasons(changes, reason):
    assert validate_request(request(**changes), TODAY) == reason


def test_empty_request():
    assert validate_request(None, TODAY) == "empty request"
    assert validate_request({}, TODAY) == "empty request"


def test_boundaries_are_inclusive():
    assert validate_request(request(check_in=TODAY), TODAY) is None
    far = request(check_in=date(2026, 3, 3), check_out=date(2026, 3, 5))
    assert validate_request(far, TODAY) is None
    longest = request(check_out=date(2025, 3, 31))
    assert validate_request(longest, TODAY) is None


BOOKINGS = [
    {"room": 101, "check_in": date(2025, 3, 10), "check_out": date(2025, 3, 12)},
    {"room": 102, "check_in": date(2025, 3, 1), "check_out": date(2025, 3, 30)},
    {
        "room": 103,
        "check_in": date(2025, 3, 5),
        "check_out": date(2025, 3, 20),
        "cancelled": True,
    },
]


def test_room_free_and_overlaps():
    assert room_is_free(101, date(2025, 3, 12), date(2025, 3, 15), BOOKINGS)
    assert room_is_free(101, date(2025, 3, 7), date(2025, 3, 10), BOOKINGS)
    assert not room_is_free(101, date(2025, 3, 11), date(2025, 3, 14), BOOKINGS)
    assert not room_is_free(101, date(2025, 3, 8), date(2025, 3, 11), BOOKINGS)
    assert not room_is_free(102, date(2025, 3, 15), date(2025, 3, 16), BOOKINGS)


def test_cancelled_and_other_rooms_do_not_block():
    assert room_is_free(103, date(2025, 3, 6), date(2025, 3, 9), BOOKINGS)
    assert room_is_free(104, date(2025, 3, 6), date(2025, 3, 9), BOOKINGS)
    assert room_is_free(101, date(2025, 3, 10), date(2025, 3, 12), [])


def test_empty_or_inverted_stay_is_free():
    assert room_is_free(102, date(2025, 3, 15), date(2025, 3, 15), BOOKINGS)
    assert room_is_free(102, date(2025, 3, 16), date(2025, 3, 15), BOOKINGS)


def test_quote_weekday_only():
    assert quote_total("single", date(2025, 3, 3), 3) == 240.0


def test_quote_weekend_surcharge():
    # Thu, Fri, Sat, Sun nights: two of them carry the surcharge.
    assert quote_total("double", date(2025, 3, 6), 4) == 528.0


def test_quote_loyalty_discount():
    assert quote_total("family", date(2025, 3, 3), 2, "gold") == 306.0


def test_quote_longstay_promo():
    total = quote_total("double", date(2025, 3, 3), 7, "silver", "LONGSTAY")
    assert total == 754.8


@pytest.mark.parametrize(
    "args, message",
    [
        (("loft", date(2025, 3, 3), 2), "unknown room type"),
        (("single", date(2025, 3, 3), 0), "at least one night"),
        (("single", date(2025, 3, 3), 2, "bronze"), "unknown loyalty tier"),
        (("single", date(2025, 3, 3), 2, "gold", "SPRING"), "unknown promo code"),
        (("single", date(2025, 3, 3), 6, "gold", "LONGSTAY"), "at least 7 nights"),
        (("single", date(2025, 3, 3), 9, None, "LONGSTAY"), "loyalty membership"),
    ],
)
def test_quote_errors(args, message):
    with pytest.raises(ValueError, match=message):
        quote_total(*args)


def booking(**changes):
    base = {"check_in": date(2025, 4, 1), "total": 500.0}
    base.update(changes)
    return base


@pytest.mark.parametrize(
    "cancel_on, fee",
    [
        (date(2025, 3, 18), 0.0),
        (date(2025, 3, 19), 125.0),
        (date(2025, 3, 29), 125.0),
        (date(2025, 3, 30), 250.0),
        (date(2025, 3, 31), 250.0),
    ],
)
def test_refundable_fee_tiers(cancel_on, fee):
    assert cancellation_fee(booking(), cancel_on) == fee


def test_non_refundable_costs_full_price():
    fee = cancellation_fee(booking(refundable=False, total=499.999), date(2025, 3, 1))
    assert fee == 500.0


def test_cancellation_errors():
    with pytest.raises(ValueError, match="already started"):
        cancellation_fee(booking(), date(2025, 4, 1))
    with pytest.raises(ValueError, match="already cancelled"):
        cancellation_fee(booking(cancelled=True), date(2025, 3, 1))
