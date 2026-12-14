"""Seat-map model for a single narrow-body flight cabin."""

import math
import random
import string

ROW_LETTERS = "ABCDEF"
EXIT_ROWS = frozenset({12, 13})
BUSINESS_LAST_ROW = 3


class SeatTakenError(Exception):
    """Raised when a seat is already assigned to someone."""


def seat_label(row: int, letter: str) -> str:
    """Build a label such as ``"14C"``."""
    return f"{row}{letter}"


def parse_label(label: str) -> tuple[int, str]:
    """Split ``"14c"`` into ``(14, "C")``, validating both parts."""
    cleaned = label.strip().upper()
    width = len(cleaned)
    digits = cleaned.rstrip(string.ascii_uppercase)
    letter = cleaned[len(digits):]
    if not digits.isdigit() or len(letter) != 1 or letter not in ROW_LETTERS:
        raise ValueError(f"bad seat label: {label!r}")
    return int(digits), letter


def seat_class(row: int) -> str:
    """Cabin class of a row: business, exit or economy."""
    if row <= BUSINESS_LAST_ROW:
        return "business"
    if row in EXIT_ROWS:
        return "exit"
    return "economy"


def is_window(letter: str) -> bool:
    """True for window seats (A and F)."""
    return letter in ("A", "F")


def is_aisle(letter: str) -> bool:
    """True for aisle seats (C and D)."""
    return letter in ("C", "D")


class SeatBlockHold:
    """A temporary hold on a contiguous block of seats (group sales)."""

    def __init__(self, labels: list[str], minutes: int = 15) -> None:
        self.labels = list(labels)
        self.minutes = minutes

    def expires_in(self, elapsed: int) -> int:
        """Minutes left on the hold."""
        return max(0, self.minutes - elapsed)


class SeatMap:
    """Tracks which passenger holds which seat."""

    def __init__(self, rows: int) -> None:
        self.rows = rows
        self._holders: dict[str, str] = {}

    def all_labels(self) -> list[str]:
        """Every seat on the aircraft in boarding-card order."""
        return [
            seat_label(row, letter)
            for row in range(1, self.rows + 1)
            for letter in ROW_LETTERS
        ]

    def holder(self, label: str) -> str | None:
        """Passenger currently in ``label`` (None if free)."""
        row, letter = parse_label(label)
        return self._holders.get(seat_label(row, letter))

    def assign(self, label: str, passenger: str) -> str:
        """Give ``label`` to ``passenger`` and return the normalised label."""
        row, letter = parse_label(label)
        if row > self.rows:
            raise ValueError(f"row {row} does not exist")
        key = seat_label(row, letter)
        if key in self._holders:
            raise SeatTakenError(key)
            return key
        self._holders[key] = passenger
        return key

    def release(self, label: str) -> str | None:
        """Free ``label``; return the passenger who held it."""
        row, letter = parse_label(label)
        return self._holders.pop(seat_label(row, letter), None)

    def free_seats(self, cabin: str | None = None) -> list[str]:
        """Unassigned seats, optionally limited to one cabin class."""
        free = []
        for key in self.all_labels():
            if key in self._holders:
                continue
            if cabin and seat_class(parse_label(key)[0]) != cabin:
                continue
            free.append(key)
        return free

    def occupancy(self) -> float:
        """Fraction of seats taken, rounded to three places."""
        total = self.rows * len(ROW_LETTERS)
        return round(len(self._holders) / total, 3) if total else 0.0


def pick_random_seat(seat_map: SeatMap, seed: int | None = None) -> str:
    """Pick any free seat at random (old self-service kiosk feature)."""
    free = seat_map.free_seats()
    if not free:
        raise LookupError("flight is full")
    return random.Random(seed).choice(free)
