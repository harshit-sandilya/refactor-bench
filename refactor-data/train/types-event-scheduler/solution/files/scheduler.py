"""Day planner: conflict detection and free-slot search over events."""

import datetime
from collections.abc import Iterable

import events


class Calendar:
    """All events for one person, kept in start-time order."""

    def __init__(self, owner: str) -> None:
        self.owner = owner
        self.events: list[events.Event] = []

    def add(self, event: events.Event, allow_overlap: bool = False) -> None:
        """Insert ``event``; refuse overlaps unless ``allow_overlap``."""
        if not allow_overlap:
            clashes = self.conflicts_with(event)
            if clashes:
                names = ", ".join(e.title for e in clashes)
                raise ValueError(f"{event.title} clashes with {names}")
        self.events.append(event)
        self.events.sort(key=lambda e: (e.start, e.title))

    def conflicts_with(self, event: events.Event) -> list[events.Event]:
        """Existing events that overlap ``event``."""
        return [e for e in self.events if e.overlaps(event)]

    def on_day(self, day: datetime.date) -> list[events.Event]:
        """Events starting on ``day``."""
        return [e for e in self.events if e.start.date() == day]

    def busy_minutes(self, day: datetime.date) -> int:
        """Total minutes covered by at least one event on ``day``."""
        total = 0
        for start, end in events.merge_busy(self.on_day(day)):
            total += int((end - start).total_seconds() // 60)
        return total


def free_slots(
    calendars: Iterable[Calendar],
    day: datetime.date,
    duration: int,
) -> list[datetime.datetime]:
    """Start times when everyone is free for ``duration`` minutes.

    Candidate starts are on the half hour within working hours.
    """
    todays: list[events.Event] = []
    for cal in calendars:
        todays.extend(cal.on_day(day))
    busy = events.merge_busy(todays)
    need = datetime.timedelta(minutes=duration)
    cursor = datetime.datetime.combine(day, events.DAY_START)
    closing = datetime.datetime.combine(day, events.DAY_END)
    slots = []
    while cursor + need <= closing:
        end = cursor + need
        if all(end <= b_start or cursor >= b_end for b_start, b_end in busy):
            slots.append(cursor)
        cursor += datetime.timedelta(minutes=30)
    return slots


def first_common_slot(
    calendars: Iterable[Calendar], day: datetime.date, duration: int
) -> datetime.datetime | None:
    """Earliest slot from :func:`free_slots`, or None if there is none."""
    slots = free_slots(list(calendars), day, duration)
    return slots[0] if slots else None


def agenda(calendar: Calendar, day: datetime.date) -> str:
    """Plain-text agenda, one ``HH:MM-HH:MM title`` line per event."""
    lines = [
        f"{e.start:%H:%M}-{e.end:%H:%M} {e.title}"
        for e in calendar.on_day(day)
    ]
    return "\n".join(lines) if lines else "(nothing scheduled)"
