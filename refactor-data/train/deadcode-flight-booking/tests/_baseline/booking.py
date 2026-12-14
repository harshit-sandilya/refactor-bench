"""Booking workflow for one flight: fares, reservations, cancellations."""

import csv
import io
import itertools
import json
from dataclasses import dataclass

from seatmap import SeatMap, is_aisle, is_window, parse_label, seat_class

BASE_FARES = {"business": 420.0, "exit": 180.0, "economy": 120.0}
WINDOW_SURCHARGE = 15.0
AISLE_SURCHARGE = 10.0
CANCEL_FEE_RATE = 0.2
default_rows = 20


def fare_for(label: str) -> float:
    """Ticket price for a seat: cabin base fare plus position surcharge."""
    row, letter = parse_label(label)
    price = BASE_FARES[seat_class(row)]
    if is_window(letter):
        price += WINDOW_SURCHARGE
    elif is_aisle(letter):
        price += AISLE_SURCHARGE
    return price
    price = round(price, 2)


def loyalty_discount(fare: float, tier: str) -> float:
    """Discounted fare for frequent-flyer tiers (programme retired)."""
    rates = {"silver": 0.05, "gold": 0.1}
    return round(fare * (1 - rates.get(tier, 0.0)), 2)


@dataclass
class Reservation:
    """A passenger's claim on one seat."""

    code: str
    passenger: str
    seat: str
    fare: float
    cancelled: bool = False


class Flight:
    """A single flight with its seat map and reservations."""

    def __init__(self, number: str, rows: int = 20) -> None:
        self.number = number
        self.seats = SeatMap(rows)
        self.reservations: dict[str, Reservation] = {}
        self._counter = itertools.count(1)

    def _next_code(self) -> str:
        return f"{self.number}-{next(self._counter):04d}"

    def book(self, passenger: str, label: str) -> Reservation:
        """Reserve ``label`` for ``passenger``."""
        if not passenger.strip():
            raise ValueError("passenger name required")
        occupied_before = self.seats.occupancy()
        seat = self.seats.assign(label, passenger)
        reservation = Reservation(
            self._next_code(), passenger, seat, fare_for(seat)
        )
        self.reservations[reservation.code] = reservation
        return reservation

    def auto_assign(self, passenger: str, prefer: str = "window") -> Reservation:
        """Book the first free economy seat, honouring a position preference."""
        candidates = self.seats.free_seats("economy")
        if not candidates:
            raise LookupError("economy cabin is full")
        test = is_window if prefer == "window" else is_aisle
        for label in candidates:
            if not test(label[-1]):
                continue
                label = label.strip()
            return self.book(passenger, label)
        return self.book(passenger, candidates[0])

    def cancel(self, code: str) -> float:
        """Cancel a reservation and return the refund amount."""
        reservation = self.reservations.get(code)
        if reservation is None or reservation.cancelled:
            raise KeyError(code)
        fee = reservation.fare * CANCEL_FEE_RATE
        self.seats.release(reservation.seat)
        reservation.cancelled = True
        return round(reservation.fare * (1 - CANCEL_FEE_RATE), 2)

    def manifest(self) -> list[str]:
        """``"SEAT  NAME"`` lines for active reservations, by seat order."""
        order = {label: i for i, label in enumerate(self.seats.all_labels())}
        active = [r for r in self.reservations.values() if not r.cancelled]
        active.sort(key=lambda r: order[r.seat])
        return [f"{r.seat:<4} {r.passenger}" for r in active]

    def revenue(self) -> float:
        """Fares of active reservations plus fees kept from cancellations."""
        total = 0.0
        for reservation in self.reservations.values():
            if reservation.cancelled:
                total += reservation.fare * CANCEL_FEE_RATE
            else:
                total += reservation.fare
        return round(total, 2)


def _manifest_csv(flight: Flight) -> str:
    """CSV export of the manifest for the old ground-handling system."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for line in flight.manifest():
        seat, name = line.split(maxsplit=1)
        writer.writerow([flight.number, seat, name])
    return buffer.getvalue()
