"""Booking-desk rules for a small hotel: requests, availability and pricing."""

from datetime import date, timedelta
from typing import Any, Optional

ROOM_CAPACITY = {"single": 1, "double": 2, "family": 4, "suite": 3}
NIGHTLY_RATE = {
    "single": 80.0,
    "double": 120.0,
    "family": 170.0,
    "suite": 260.0,
}
LOYALTY_DISCOUNT = {"silver": 0.05, "gold": 0.10, "platinum": 0.15}
MAX_NIGHTS = 21
MAX_ADVANCE_DAYS = 365
MIN_GUEST_AGE = 18
WEEKEND_SURCHARGE = 0.2
LONG_STAY_NIGHTS = 7
LONG_STAY_BONUS = 0.10


def validate_request(request: Optional[dict], today: date) -> Optional[str]:
    """Checks a booking request coming from the front desk or the website.

    Args:
        request: Dict with "guest" ({"name", "age"}), "room_type",
            "check_in", "check_out" (dates) and an optional "party_size".
        today: The current date.

    Returns:
        None when the request can be booked, otherwise the reason it cannot.
    """
    if not request:
        return "empty request"
    problem = guest_problem(request.get("guest"))
    if problem:
        return problem
    room = request.get("room_type")
    if room not in ROOM_CAPACITY:
        return "unknown room type"
    problem = stay_problem(
        request.get("check_in"), request.get("check_out"), today
    )
    if problem:
        return problem
    return party_problem(room, request.get("party_size", 1))


def guest_problem(guest: Optional[dict]) -> Optional[str]:
    """Returns why the lead guest cannot book, or None if they can.

    Args:
        guest: Dict with "name" and "age", or None.

    Returns:
        A rejection reason, or None.
    """
    if not guest:
        return "guest details are required"
    if not guest.get("name"):
        return "guest name is required"
    if guest.get("age", 0) < MIN_GUEST_AGE:
        return "lead guest must be an adult"
    return None


def stay_problem(
    arrive: Optional[date], leave: Optional[date], today: date
) -> Optional[str]:
    """Returns why the requested dates are not bookable, or None.

    Args:
        arrive: Requested check-in date.
        leave: Requested check-out date.
        today: The current date.

    Returns:
        A rejection reason, or None.
    """
    if arrive is None or leave is None:
        return "both dates are required"
    if arrive < today:
        return "check-in date is in the past"
    if (arrive - today).days > MAX_ADVANCE_DAYS:
        return "bookings open one year ahead"
    nights = (leave - arrive).days
    if nights < 1:
        return "check-out must be after check-in"
    if nights > MAX_NIGHTS:
        return f"stays are limited to {MAX_NIGHTS} nights"
    return None


def party_problem(room: str, party: int) -> Optional[str]:
    """Returns why the party does not fit the room, or None.

    Args:
        room: Key of ROOM_CAPACITY.
        party: Number of guests.

    Returns:
        A rejection reason, or None.
    """
    if party < 1:
        return "party size must be at least 1"
    capacity = ROOM_CAPACITY[room]
    if party > capacity:
        return f"a {room} room sleeps at most {capacity}"
    return None


def room_is_free(
    room_number: int, check_in: date, check_out: date, bookings: list
) -> bool:
    """Tells whether *room_number* is unbooked for every night of a stay.

    Cancelled bookings never block a room. A booking occupies the nights
    from its check-in up to, but not including, its check-out.

    Args:
        room_number: The room being requested.
        check_in: First night of the requested stay.
        check_out: Departure day of the requested stay.
        bookings: Existing bookings as dicts with "room", "check_in",
            "check_out" and an optional "cancelled" flag.

    Returns:
        True if no active booking for that room overlaps the stay.
    """
    if check_out <= check_in:
        return True
    return not any(
        blocks_stay(booking, room_number, check_in, check_out)
        for booking in bookings
    )


def blocks_stay(
    booking: dict[str, Any], room_number: int, check_in: date, check_out: date
) -> bool:
    """Tells whether one existing booking overlaps a requested stay.

    Args:
        booking: Existing booking dict.
        room_number: The room being requested.
        check_in: First night of the requested stay.
        check_out: Departure day of the requested stay.

    Returns:
        True if the booking is active, for the same room, and overlapping.
    """
    if booking["room"] != room_number:
        return False
    if booking.get("cancelled"):
        return False
    return booking["check_in"] < check_out and check_in < booking["check_out"]


def quote_total(
    room_type: str,
    check_in: date,
    nights: int,
    loyalty: Optional[str] = None,
    promo_code: Optional[str] = None,
) -> float:
    """Prices a stay, applying weekend surcharges and discounts.

    Friday and Saturday nights cost 20% more. Loyalty members get their
    tier discount; the LONGSTAY promo adds 10% off stays of seven nights
    or more and is only valid for loyalty members.

    Args:
        room_type: Key of NIGHTLY_RATE.
        check_in: First night of the stay.
        nights: Number of nights.
        loyalty: Optional loyalty tier ("silver", "gold", "platinum").
        promo_code: Optional promotion code.

    Returns:
        The total price rounded to cents.

    Raises:
        ValueError: For unknown rooms, tiers or promo codes, an empty
            stay, or a promo that the stay does not qualify for.
    """
    if room_type not in NIGHTLY_RATE:
        raise ValueError(f"unknown room type {room_type!r}")
    if nights < 1:
        raise ValueError("a stay needs at least one night")
    base = sum(
        nightly_rate(room_type, check_in + timedelta(days=offset))
        for offset in range(nights)
    )
    if loyalty is None:
        if promo_code is not None:
            raise ValueError("promo codes require a loyalty membership")
        return round(base, 2)
    return round(base * (1 - discount_for(loyalty, promo_code, nights)), 2)


def nightly_rate(room_type: str, night: date) -> float:
    """Returns the price of one night, with the Friday/Saturday surcharge.

    Args:
        room_type: Key of NIGHTLY_RATE.
        night: The date of the night.

    Returns:
        The nightly price.
    """
    rate = NIGHTLY_RATE[room_type]
    if night.weekday() in (4, 5):
        return rate * (1 + WEEKEND_SURCHARGE)
    return rate


def discount_for(loyalty: str, promo_code: Optional[str], nights: int) -> float:
    """Returns the total discount fraction for a loyalty member.

    Args:
        loyalty: Loyalty tier.
        promo_code: Optional promotion code.
        nights: Number of nights in the stay.

    Returns:
        The discount as a fraction of the base price.

    Raises:
        ValueError: For unknown tiers or codes, or a too-short LONGSTAY.
    """
    if loyalty not in LOYALTY_DISCOUNT:
        raise ValueError(f"unknown loyalty tier {loyalty!r}")
    discount = LOYALTY_DISCOUNT[loyalty]
    if promo_code is None:
        return discount
    if promo_code != "LONGSTAY":
        raise ValueError(f"unknown promo code {promo_code!r}")
    if nights < LONG_STAY_NIGHTS:
        raise ValueError("LONGSTAY needs at least 7 nights")
    return discount + LONG_STAY_BONUS


def cancellation_fee(booking: dict[str, Any], cancel_on: date) -> float:
    """Works out what a guest pays when cancelling.

    Non-refundable bookings always cost the full price. Refundable ones
    are free up to 14 days ahead, 25% up to 3 days ahead and 50% after.

    Args:
        booking: Dict with "check_in", "total" and optional "refundable"
            (default True) and "cancelled" flags.
        cancel_on: Date of the cancellation.

    Returns:
        The fee rounded to cents.

    Raises:
        ValueError: If the booking is already cancelled or the stay began.
    """
    if booking.get("cancelled"):
        raise ValueError("booking is already cancelled")
    days_ahead = (booking["check_in"] - cancel_on).days
    if days_ahead <= 0:
        raise ValueError("the stay has already started")
    if not booking.get("refundable", True):
        return round(booking["total"], 2)
    if days_ahead >= 14:
        return 0.0
    if days_ahead >= 3:
        return round(booking["total"] * 0.25, 2)
    return round(booking["total"] * 0.5, 2)
