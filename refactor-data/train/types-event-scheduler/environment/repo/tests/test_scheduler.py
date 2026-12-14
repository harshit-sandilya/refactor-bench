"""Behavioural tests for the event scheduler (read-only)."""

import datetime

import pytest

import events
import scheduler

DAY = datetime.date(2024, 5, 6)
NEXT = datetime.date(2024, 5, 7)


def ev(title, start, end, day=DAY, who=None):
    return events.make_event(day, title, start, end, who)


def test_parse_hhmm():
    assert events.parse_hhmm(DAY, " 9:05 ") == datetime.datetime(2024, 5, 6, 9, 5)
    assert events.parse_hhmm(DAY, "14") == datetime.datetime(2024, 5, 6, 14, 0)


def test_event_rejects_non_positive_length():
    with pytest.raises(ValueError):
        ev("bad", "10:00", "10:00")


def test_minutes_and_repr():
    e = ev("standup", "09:00", "09:15", who=["ana", "ben"])
    assert e.minutes == 15
    assert repr(e) == "Event('standup', 09:00-09:15)"
    assert e.attendees == frozenset({"ana", "ben"})


def test_overlaps_is_exclusive_at_edges():
    a = ev("a", "09:00", "10:00")
    assert a.overlaps(ev("b", "09:30", "11:00"))
    assert not a.overlaps(ev("c", "10:00", "11:00"))


def test_shifted_returns_new_event():
    a = ev("a", "09:00", "10:00")
    b = a.shifted(-30)
    assert (b.start.hour, b.start.minute) == (8, 30)
    assert a.start.hour == 9


def test_merge_busy_joins_touching_and_overlapping():
    busy = events.merge_busy([ev("x", "13:00", "14:00"), ev("y", "09:00", "10:00"),
                              ev("z", "10:00", "10:30"), ev("w", "13:30", "13:45")])
    assert [(s.strftime("%H:%M"), e.strftime("%H:%M")) for s, e in busy] == [
        ("09:00", "10:30"), ("13:00", "14:00")]


def test_calendar_add_keeps_order_and_rejects_clash():
    cal = scheduler.Calendar("ana")
    cal.add(ev("late", "15:00", "16:00"))
    cal.add(ev("early", "09:00", "10:00"))
    assert [e.title for e in cal.events] == ["early", "late"]
    with pytest.raises(ValueError, match="clashes with late"):
        cal.add(ev("oops", "15:30", "16:30"))
    cal.add(ev("double", "15:30", "16:30"), allow_overlap=True)
    assert len(cal.events) == 3


def test_on_day_and_busy_minutes():
    cal = scheduler.Calendar("ana")
    cal.add(ev("a", "09:00", "10:00"))
    cal.add(ev("b", "09:30", "10:30"), allow_overlap=True)
    cal.add(ev("c", "09:00", "11:00", day=NEXT))
    assert [e.title for e in cal.on_day(DAY)] == ["a", "b"]
    assert cal.busy_minutes(DAY) == 90
    assert cal.busy_minutes(NEXT) == 120


def test_free_slots_across_calendars():
    ana = scheduler.Calendar("ana")
    ben = scheduler.Calendar("ben")
    ana.add(ev("a", "08:00", "12:00"))
    ben.add(ev("b", "12:30", "17:00"))
    slots = scheduler.free_slots([ana, ben], DAY, 30)
    assert [s.strftime("%H:%M") for s in slots] == ["12:00", "17:00", "17:30"]


def test_free_slots_long_meeting_none():
    ana = scheduler.Calendar("ana")
    ana.add(ev("a", "12:00", "13:00"))
    assert scheduler.free_slots([ana], DAY, 310) == []


def test_first_common_slot():
    ana = scheduler.Calendar("ana")
    ana.add(ev("a", "08:00", "09:15"))
    assert scheduler.first_common_slot(iter([ana]), DAY, 60).strftime("%H:%M") == "09:30"
    ana.add(ev("all-day", "09:15", "18:00"))
    assert scheduler.first_common_slot([ana], DAY, 30) is None


def test_agenda():
    cal = scheduler.Calendar("ana")
    assert scheduler.agenda(cal, DAY) == "(nothing scheduled)"
    cal.add(ev("review", "14:00", "15:00"))
    cal.add(ev("standup", "09:00", "09:15"))
    assert scheduler.agenda(cal, DAY) == "09:00-09:15 standup\n14:00-15:00 review"
