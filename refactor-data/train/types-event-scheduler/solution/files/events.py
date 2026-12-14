"""Calendar event model and time-slot arithmetic."""

import datetime

DAY_START = datetime.time(8, 0)
DAY_END = datetime.time(18, 0)


class Event:
    """A titled block of time with an optional set of attendees."""

    def __init__(
        self,
        title: str,
        start: datetime.datetime,
        end: datetime.datetime,
        attendees: frozenset[str] = frozenset(),
    ) -> None:
        if end <= start:
            raise ValueError("event must end after it starts")
        self.title = title
        self.start = start
        self.end = end
        self.attendees = attendees

    def __repr__(self) -> str:
        return f"Event({self.title!r}, {self.start:%H:%M}-{self.end:%H:%M})"

    @property
    def minutes(self) -> int:
        """Length of the event in whole minutes."""
        return int((self.end - self.start).total_seconds() // 60)

    def overlaps(self, other: "Event") -> bool:
        """True when the two events share at least one minute."""
        return self.start < other.end and other.start < self.end

    def shifted(self, minutes: int) -> "Event":
        """Return a copy moved by ``minutes`` (negative moves earlier)."""
        delta = datetime.timedelta(minutes=minutes)
        return Event(
            self.title, self.start + delta, self.end + delta, self.attendees
        )


def parse_hhmm(day: datetime.date, text: str) -> datetime.datetime:
    """Combine ``day`` with a ``"HH:MM"`` string into a datetime."""
    hours, _, minutes = text.strip().partition(":")
    clock = datetime.time(int(hours), int(minutes or 0))
    return datetime.datetime.combine(day, clock)


def make_event(
    day: datetime.date,
    title: str,
    start: str,
    end: str,
    attendees: list[str] | None = None,
) -> Event:
    """Build an Event on ``day`` from ``"HH:MM"`` strings."""
    people = frozenset(attendees or ())
    return Event(title, parse_hhmm(day, start), parse_hhmm(day, end), people)


def merge_busy(
    events: list[Event],
) -> list[tuple[datetime.datetime, datetime.datetime]]:
    """Collapse overlapping or touching events into busy intervals."""
    merged: list[tuple[datetime.datetime, datetime.datetime]] = []
    for event in sorted(events, key=lambda e: e.start):
        if merged and event.start <= merged[-1][1]:
            last_start, last_end = merged[-1]
            merged[-1] = (last_start, max(last_end, event.end))
        else:
            merged.append((event.start, event.end))
    return merged
