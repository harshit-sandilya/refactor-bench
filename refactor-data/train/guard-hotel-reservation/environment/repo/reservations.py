"""Booking-desk rules for a small hotel: requests, availability and pricing."""

from datetime import date, timedelta
from typing import Any, Optional

ROOM_CAPACITY = {"single": 1, "double": 2, "family": 4, "suite": 3}
NIGHTLY_RATE = {"single": 80.0, "double": 120.0, "family": 170.0, "suite": 260.0}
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
    if request:
        guest = request.get("guest")
        if guest:
            if guest.get("name"):
                if guest.get("age", 0) >= MIN_GUEST_AGE:
                    room = request.get("room_type")
                    if room in ROOM_CAPACITY:
                        arrive = request.get("check_in")
                        leave = request.get("check_out")
                        if arrive is not None and leave is not None:
                            if arrive >= today:
                                if (arrive - today).days <= MAX_ADVANCE_DAYS:
                                    nights = (leave - arrive).days
                                    if nights >= 1:
                                        if nights <= MAX_NIGHTS:
                                            party = request.get("party_size", 1)
                                            if party >= 1:
                                                if party <= ROOM_CAPACITY[room]:
                                                    return None
                                                else:
                                                    return f"a {room} room sleeps at most {ROOM_CAPACITY[room]}"
                                            else:
                                                return "party size must be at least 1"
                                        else:
                                            return f"stays are limited to {MAX_NIGHTS} nights"
                                    else:
                                        return "check-out must be after check-in"
                                else:
                                    return "bookings open one year ahead"
                            else:
                                return "check-in date is in the past"
                        else:
                            return "both dates are required"
                    else:
                        return "unknown room type"
                else:
                    return "lead guest must be an adult"
            else:
                return "guest name is required"
        else:
            return "guest details are required"
    else:
        return "empty request"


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
    night = check_in
    while night < check_out:
        for booking in bookings:
            if booking["room"] == room_number:
                if not booking.get("cancelled"):
                    if booking["check_in"] <= night:
                        if night < booking["check_out"]:
                            return False
        night += timedelta(days=1)
    return True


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
    if room_type in NIGHTLY_RATE:
        if nights >= 1:
            base = 0.0
            for offset in range(nights):
                rate = NIGHTLY_RATE[room_type]
                if (check_in + timedelta(days=offset)).weekday() in (4, 5):
                    rate = rate * (1 + WEEKEND_SURCHARGE)
                base += rate
            if loyalty is not None:
                if loyalty in LOYALTY_DISCOUNT:
                    discount = LOYALTY_DISCOUNT[loyalty]
                    if promo_code is not None:
                        if promo_code == "LONGSTAY":
                            if nights >= LONG_STAY_NIGHTS:
                                discount = discount + LONG_STAY_BONUS
                            else:
                                raise ValueError("LONGSTAY needs at least 7 nights")
                        else:
                            raise ValueError(f"unknown promo code {promo_code!r}")
                    return round(base * (1 - discount), 2)
                else:
                    raise ValueError(f"unknown loyalty tier {loyalty!r}")
            else:
                if promo_code is not None:
                    raise ValueError("promo codes require a loyalty membership")
                else:
                    return round(base, 2)
        else:
            raise ValueError("a stay needs at least one night")
    else:
        raise ValueError(f"unknown room type {room_type!r}")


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
    if not booking.get("cancelled"):
        days_ahead = (booking["check_in"] - cancel_on).days
        if days_ahead > 0:
            if booking.get("refundable", True):
                if days_ahead >= 14:
                    return 0.0
                else:
                    if days_ahead >= 3:
                        return round(booking["total"] * 0.25, 2)
                    else:
                        return round(booking["total"] * 0.5, 2)
            else:
                return round(booking["total"], 2)
        else:
            raise ValueError("the stay has already started")
    else:
        raise ValueError("booking is already cancelled")
