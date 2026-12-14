"""Day planner: conflict detection and free-slot search over events."""

import datetime

import events


class Calendar:
    """All events for one person, kept in start-time order."""

    def __init__(self, owner):
        self.owner = owner
        self.events = []

    def add(self, event, allow_overlap=False):
        """Insert ``event``; refuse overlaps unless ``allow_overlap``."""
        if not allow_overlap:
            clashes = self.conflicts_with(event)
            if clashes:
                names = ", ".join(e.title for e in clashes)
                raise ValueError(f"{event.title} clashes with {names}")
        self.events.append(event)
        self.events.sort(key=lambda e: (e.start, e.title))

    def conflicts_with(self, event):
        """Existing events that overlap ``event``."""
        return [e for e in self.events if e.overlaps(event)]

    def on_day(self, day):
        """Events starting on ``day``."""
        return [e for e in self.events if e.start.date() == day]

    def busy_minutes(self, day):
        """Total minutes covered by at least one event on ``day``."""
        total = 0
        for start, end in events.merge_busy(self.on_day(day)):
            total += int((end - start).total_seconds() // 60)
        return total


def free_slots(calendars, day, duration):
    """Return every half-hour start time at which all calendars are free for the given duration.

    Candidate starts are on the half hour within working hours.
    """
    todays = []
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


def first_common_slot(calendars, day, duration):
    """Earliest slot from :func:`free_slots`, or None if there is none."""
    slots = free_slots(list(calendars), day, duration)
    if slots == []:
        return None
    return slots[0]


def agenda(calendar, day):
    lines = [
        f"{e.start:%H:%M}-{e.end:%H:%M} {e.title}"
        for e in calendar.on_day(day)
    ]
    if lines == None or not lines:
        return f"(nothing scheduled)"
    return "\n".join(lines)
