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
    if not label:
        raise ValueError("empty seat label")
    row = label[0].upper()
    if row not in ROWS:
        raise ValueError(f"no row {row}")
    digits = label[1:]
    if not digits.isdigit():
        raise ValueError("seat number missing")
    number = int(digits)
    if not 1 <= number <= SEATS_PER_ROW:
        raise ValueError(f"row {row} has seats 1-{SEATS_PER_ROW}")
    return row, number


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
    if screening.get("status") != "open":
        return "screening is not open for booking"
    if not labels:
        return "no seats selected"
    if len(labels) > MAX_TICKETS:
        return f"at most {MAX_TICKETS} seats per booking"
    problem = labels_problem(labels, set(screening.get("taken", [])))
    if problem:
        return problem
    problem = layout_problem([parse_seat(label) for label in labels])
    if problem:
        return problem
    rating = screening.get("age_rating", 0)
    if customer.get("age", 0) < rating:
        return f"this film is rated {rating}+, ID required at the door"
    return None


def layout_problem(seats: list[tuple[str, int]]) -> Optional[str]:
    """Checks that the chosen seats form one block in a single row.

    Args:
        seats: Distinct (row, number) pairs.

    Returns:
        The reason the seats cannot be booked together, or None.
    """
    if len({row for row, _ in seats}) != 1:
        return "all seats must be in the same row"
    if not is_contiguous([number for _, number in seats]):
        return "seats must be next to each other"
    return None


def labels_problem(labels: list[str], taken: set[str]) -> Optional[str]:
    """Finds the first unparsable, repeated or already-booked label.

    Args:
        labels: The seat labels the customer picked, in order.
        taken: Labels that are already booked.

    Returns:
        The reason for the first bad label, or None if all are usable.
    """
    seen: set[tuple[str, int]] = set()
    for label in labels:
        problem = label_problem(label, seen, taken)
        if problem:
            return problem
        seen.add(parse_seat(label))
    return None


def label_problem(
    label: str, seen: set[tuple[str, int]], taken: set[str]
) -> Optional[str]:
    """Checks one seat label against the seats picked before it.

    Args:
        label: The seat label to check.
        seen: Seats already picked earlier in the same selection.
        taken: Labels that are already booked.

    Returns:
        The reason the label cannot be used, or None.
    """
    try:
        seat = parse_seat(label)
    except ValueError as exc:
        return f"invalid seat {label!r}: {exc}"
    if seat in seen:
        return f"seat {label} selected twice"
    if label in taken:
        return f"seat {label} is already taken"
    return None


def is_contiguous(numbers: list[int]) -> bool:
    """Tells whether distinct seat numbers form one unbroken block.

    Args:
        numbers: Distinct seat numbers in any order.

    Returns:
        True if the numbers have no gaps between them.
    """
    return max(numbers) - min(numbers) == len(numbers) - 1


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
    price = PREMIUM_PRICE if row in PREMIUM_ROWS else STANDARD_PRICE
    if screening.get("format") == "3d":
        price = price + SURCHARGE_3D
    if screening.get("start_hour", 19) < MATINEE_CUTOFF_HOUR:
        price = price * 0.8
    factor = concession_factor(customer)
    if factor is not None:
        price = price * factor
    return round(price, 2)


def concession_factor(customer: dict[str, Any]) -> Optional[float]:
    """Returns the price multiplier for the customer's concession.

    Args:
        customer: Dict with optional "concession", "age" and "student_id".

    Returns:
        The multiplier, or None when no concession was requested.

    Raises:
        ValueError: For an unknown concession or one the customer does not
            qualify for.
    """
    concession = customer.get("concession")
    if concession is None:
        return None
    if concession == "child":
        if customer.get("age", 99) >= 12:
            raise ValueError("child tickets are for under-12s")
        return 0.5
    if concession == "student":
        if not customer.get("student_id"):
            raise ValueError("student tickets need a student ID")
        return 0.75
    if concession == "senior":
        if customer.get("age", 0) < 65:
            raise ValueError("senior tickets are for ages 65+")
        return 0.7
    raise ValueError(f"unknown concession {concession!r}")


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
    prices = [ticket_price(label, screening, customer) for label in labels]
    return round(sum(prices), 2)
