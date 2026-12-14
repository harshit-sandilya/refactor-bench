"""Seat selection and ticket pricing for the multiplex box office."""

from typing import Any, Optional

ROWS = "ABCDEFGHJK"
PREMIUM_ROWS = "GHJ"
SEATS_PER_ROW = 18
MAX_TICKETS = 8
STANDARD_PRICE = 11.0
PREMIUM_PRICE = 14.5
SURCHARGE_3D = 2.5
MATINEE_CUTOFF_HOUR = 17


def parse_seat(label: str) -> tuple[str, int]:
    """Splits a seat label such as "c7" into its row letter and number.

    Args:
        label: Row letter followed by the seat number.

    Returns:
        The upper-cased row letter and the seat number.

    Raises:
        ValueError: If the label is empty, the row does not exist or the
            number is missing or out of range.
    """
    if label:
        row = label[0].upper()
        if row in ROWS:
            digits = label[1:]
            if digits.isdigit():
                number = int(digits)
                if 1 <= number <= SEATS_PER_ROW:
                    return row, number
                else:
                    raise ValueError(f"row {row} has seats 1-{SEATS_PER_ROW}")
            else:
                raise ValueError("seat number missing")
        else:
            raise ValueError(f"no row {row}")
    else:
        raise ValueError("empty seat label")


def validate_selection(
    screening: dict[str, Any], labels: list[str], customer: dict[str, Any]
) -> Optional[str]:
    """Checks whether a customer may book the chosen seats.

    Args:
        screening: Dict with "status", "taken" (list of booked labels) and
            an optional "age_rating" (minimum age, default 0).
        labels: The seat labels the customer picked.
        customer: Dict with an optional "age".

    Returns:
        None when the selection can be booked, otherwise the reason.
    """
    if screening.get("status") == "open":
        if labels:
            if len(labels) <= MAX_TICKETS:
                chosen = []
                for label in labels:
                    try:
                        seat = parse_seat(label)
                    except ValueError as exc:
                        return f"invalid seat {label!r}: {exc}"
                    if seat in chosen:
                        return f"seat {label} selected twice"
                    else:
                        if label in screening.get("taken", []):
                            return f"seat {label} is already taken"
                        else:
                            chosen.append(seat)
                if len({row for row, _ in chosen}) == 1:
                    numbers = sorted(number for _, number in chosen)
                    if numbers[-1] - numbers[0] == len(numbers) - 1:
                        rating = screening.get("age_rating", 0)
                        if customer.get("age", 0) >= rating:
                            return None
                        else:
                            return f"this film is rated {rating}+, ID required at the door"
                    else:
                        return "seats must be next to each other"
                else:
                    return "all seats must be in the same row"
            else:
                return f"at most {MAX_TICKETS} seats per booking"
        else:
            return "no seats selected"
    else:
        return "screening is not open for booking"


def ticket_price(
    label: str, screening: dict[str, Any], customer: dict[str, Any]
) -> float:
    """Prices one ticket.

    Premium rows cost more, 3D screenings carry a surcharge and shows
    starting before 17:00 are 20% off. Concessions then apply: child
    (under 12) half price, student (with an ID) 25% off and senior (65 or
    over) 30% off.

    Args:
        label: Seat label.
        screening: Dict with optional "format" ("2d"/"3d") and
            "start_hour" (default 19).
        customer: Dict with optional "concession", "age" and "student_id".

    Returns:
        The price rounded to cents.

    Raises:
        ValueError: For an invalid seat, an unknown concession, or a
            concession the customer does not qualify for.
    """
    row, _ = parse_seat(label)
    if row in PREMIUM_ROWS:
        price = PREMIUM_PRICE
    else:
        price = STANDARD_PRICE
    if screening.get("format") == "3d":
        price = price + SURCHARGE_3D
    if screening.get("start_hour", 19) < MATINEE_CUTOFF_HOUR:
        price = price * 0.8
    concession = customer.get("concession")
    if concession is not None:
        if concession == "child":
            if customer.get("age", 99) < 12:
                price = price * 0.5
            else:
                raise ValueError("child tickets are for under-12s")
        else:
            if concession == "student":
                if customer.get("student_id"):
                    price = price * 0.75
                else:
                    raise ValueError("student tickets need a student ID")
            else:
                if concession == "senior":
                    if customer.get("age", 0) >= 65:
                        price = price * 0.7
                    else:
                        raise ValueError("senior tickets are for ages 65+")
                else:
                    raise ValueError(f"unknown concession {concession!r}")
    return round(price, 2)


def order_total(
    screening: dict[str, Any], labels: list[str], customer: dict[str, Any]
) -> float:
    """Validates a selection and returns the price of all its tickets.

    Args:
        screening: Screening dict as for validate_selection().
        labels: The chosen seat labels.
        customer: Customer dict as for ticket_price().

    Returns:
        The summed ticket prices rounded to cents.

    Raises:
        ValueError: If the selection is not bookable.
    """
    problem = validate_selection(screening, labels, customer)
    if problem is not None:
        raise ValueError(problem)
    return round(sum(ticket_price(lab, screening, customer) for lab in labels), 2)
