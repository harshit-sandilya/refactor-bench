"""Behavioural tests for the parking garage modules (read-only)."""

from datetime import datetime, timedelta

import pytest

import fees
import garage

T0 = datetime(2024, 3, 8, 9, 0)


def at(minutes):
    return T0 + timedelta(minutes=minutes)


def test_grace_period_is_free():
    assert fees.billable_hours(T0, at(15)) == 0
    assert fees.fee_for("standard", T0, at(10)) == 0.0


def test_partial_hours_round_up():
    assert fees.billable_hours(T0, at(16)) == 1
    assert fees.billable_hours(T0, at(121)) == 3


def test_exit_before_entry_rejected():
    with pytest.raises(ValueError):
        fees.billable_hours(at(5), T0)


def test_daily_cap_applies():
    assert fees.fee_for("compact", T0, at(60 * 10)) == 18.0
    assert fees.fee_for("oversize", T0, at(60 * 3)) == 13.5


def test_multi_day_stay():
    assert fees.fee_for("standard", T0, at(60 * 26)) == 22.0 + 6.0


def test_validation_takes_one_hour_off():
    assert fees.fee_for("standard", T0, at(150), validated=True) == 6.0
    assert fees.fee_for("standard", T0, at(5), validated=True) == 0.0


def test_lost_ticket_fee():
    assert fees.lost_ticket_fee("compact") == 36.0


def test_spot_label_and_fit():
    spot = garage.Spot(2, 7, "standard")
    assert spot.label == "L2-007"
    assert spot.fits("compact") and spot.fits("standard")
    assert not spot.fits("oversize")


def make_garage():
    return garage.Garage({1: {"compact": 1, "standard": 1}, 2: {"oversize": 1, "standard": 1}})


def test_layout_numbering():
    g = make_garage()
    assert [s.label for s in g.spots] == ["L1-001", "L1-002", "L2-001", "L2-002"]
    assert g.free_count() == 4
    assert g.free_count("oversize") == 1


def test_park_picks_smallest_fitting_spot():
    g = make_garage()
    first = g.park("AAA111", "compact", T0)
    second = g.park("BBB222", "compact", T0)
    assert first.spot.label == "L1-001"
    assert second.spot.size == "standard" and second.spot.level == 1
    assert (first.number, second.number) == (1001, 1002)


def test_park_full_raises():
    g = make_garage()
    g.park("A", "oversize", T0)
    with pytest.raises(garage.GarageFullError):
        g.park("B", "oversize", T0)


def test_park_unknown_size():
    with pytest.raises(ValueError):
        make_garage().park("A", "bus", T0)


def test_leave_charges_and_frees_spot():
    g = make_garage()
    ticket = g.park("CCC333", "standard", T0)
    assert g.leave(ticket.number, at(95)) == 6.0
    assert g.free_count() == 4
    with pytest.raises(KeyError):
        g.leave(ticket.number, at(100))


def test_lose_ticket():
    g = make_garage()
    g.park("DDD444", "oversize", T0)
    assert g.lose_ticket("DDD444") == 64.0
    assert g.open_tickets == {}
    with pytest.raises(KeyError):
        g.lose_ticket("DDD444")


def test_occupancy_by_level():
    g = make_garage()
    g.park("A", "compact", T0)
    g.park("B", "oversize", T0)
    assert g.occupancy_by_level() == {1: 0.5, 2: 0.5}
