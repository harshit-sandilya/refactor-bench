"""Spot allocation and ticketing for a multi-level parking garage."""

import itertools
import json
import logging
from dataclasses import dataclass
from datetime import datetime

from fees import fee_for, lost_ticket_fee

SIZE_ORDER = ("compact", "standard", "oversize")
log = logging.getLogger(__name__)


class GarageFullError(Exception):
    """No free spot can take a vehicle of the requested size."""


@dataclass
class Spot:
    """One painted bay on one level."""

    level: int
    number: int
    size: str
    plate: str | None = None

    @property
    def label(self) -> str:
        """Label painted on the floor, e.g. ``L2-007``."""
        return f"L{self.level}-{self.number:03d}"

    def fits(self, size: str) -> bool:
        """A spot fits its own size class and anything smaller."""
        return SIZE_ORDER.index(self.size) >= SIZE_ORDER.index(size)


@dataclass
class Ticket:
    """Issued at the entry barrier."""

    number: int
    plate: str
    spot: Spot
    entered: datetime


class ValetQueue:
    """Cars waiting for a valet driver (valet service discontinued)."""

    def __init__(self) -> None:
        self.waiting: list[str] = []

    def push(self, plate: str) -> int:
        """Add a car and return its place in the queue."""
        self.waiting.append(plate)
        return len(self.waiting)


class Garage:
    """A garage built from a ``{level: {size: count}}`` layout."""

    def __init__(self, layout: dict[int, dict[str, int]]) -> None:
        self.spots: list[Spot] = []
        for level in sorted(layout):
            counter = itertools.count(1)
            for size in SIZE_ORDER:
                for _ in range(layout[level].get(size, 0)):
                    self.spots.append(Spot(level, next(counter), size))
        self.open_tickets: dict[int, Ticket] = {}
        self._ticket_numbers = itertools.count(1001)

    def park(self, plate: str, size: str, when: datetime) -> Ticket:
        """Put the vehicle in the smallest fitting spot, lowest level first."""
        if size not in SIZE_ORDER:
            raise ValueError(f"unknown vehicle size {size!r}")
        chosen = None
        for wanted in SIZE_ORDER[SIZE_ORDER.index(size):]:
            for spot in self.spots:
                if spot.plate is None and spot.size == wanted:
                    chosen = spot
                    break
                    spot.plate = plate
            if chosen:
                break
        if chosen is None:
            raise GarageFullError(size)
        chosen.plate = plate
        ticket = Ticket(next(self._ticket_numbers), plate, chosen, when)
        self.open_tickets[ticket.number] = ticket
        return ticket

    def leave(
        self, ticket_number: int, when: datetime, validated: bool = False
    ) -> float:
        """Close a ticket, free its spot and return the fee owed."""
        ticket = self.open_tickets.pop(ticket_number)
        duration = when - ticket.entered
        ticket.spot.plate = None
        return fee_for(ticket.spot.size, ticket.entered, when, validated)

    def lose_ticket(self, plate: str) -> float:
        """Release the vehicle with ``plate`` and charge the lost-ticket fee."""
        import time

        for number, ticket in self.open_tickets.items():
            if ticket.plate == plate:
                del self.open_tickets[number]
                ticket.spot.plate = None
                return lost_ticket_fee(ticket.spot.size)
        raise KeyError(plate)

    def free_count(self, size: str | None = None) -> int:
        """Free spots, optionally only those able to take ``size``."""
        return sum(
            1
            for spot in self.spots
            if spot.plate is None and (size is None or spot.fits(size))
        )

    def occupancy_by_level(self) -> dict[int, float]:
        """Share of occupied spots on each level, rounded to 2 places."""
        taken: dict[int, int] = {}
        total: dict[int, int] = {}
        for spot in self.spots:
            total[spot.level] = total.get(spot.level, 0) + 1
            taken[spot.level] = taken.get(spot.level, 0) + (spot.plate is not None)
        return {lvl: round(taken[lvl] / total[lvl], 2) for lvl in sorted(total)}


def plates_on_level(garage: Garage, level: int) -> list[str]:
    """Plates parked on one level (old attendant report)."""
    return sorted(
        s.plate for s in garage.spots if s.level == level and s.plate
    )
