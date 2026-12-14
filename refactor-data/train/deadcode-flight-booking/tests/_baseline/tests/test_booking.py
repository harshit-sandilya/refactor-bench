"""Behavioural tests for the flight booking modules (read-only)."""

import pytest

import booking
import seatmap


def test_parse_label_normalises_case_and_space():
    assert seatmap.parse_label(" 14c ") == (14, "C")


@pytest.mark.parametrize("bad", ["", "C14", "14G", "14CD", "x"])
def test_parse_label_rejects_garbage(bad):
    with pytest.raises(ValueError):
        seatmap.parse_label(bad)


def test_seat_classes():
    assert seatmap.seat_class(2) == "business"
    assert seatmap.seat_class(12) == "exit"
    assert seatmap.seat_class(20) == "economy"


def test_window_and_aisle():
    assert seatmap.is_window("A") and seatmap.is_window("F")
    assert seatmap.is_aisle("D") and not seatmap.is_aisle("B")


def test_seat_map_assign_and_holder():
    seats = seatmap.SeatMap(5)
    assert seats.assign("2b", "Ana") == "2B"
    assert seats.holder("2B") == "Ana"
    assert seats.holder("3B") is None


def test_seat_map_double_booking_raises():
    seats = seatmap.SeatMap(5)
    seats.assign("1A", "Ana")
    with pytest.raises(seatmap.SeatTakenError):
        seats.assign("1a", "Ben")


def test_seat_map_row_out_of_range():
    with pytest.raises(ValueError):
        seatmap.SeatMap(5).assign("6A", "Ana")


def test_free_seats_by_cabin_and_occupancy():
    seats = seatmap.SeatMap(4)
    seats.assign("4A", "Ana")
    assert seats.free_seats("economy") == ["4B", "4C", "4D", "4E", "4F"]
    assert len(seats.free_seats()) == 23
    assert seats.occupancy() == round(1 / 24, 3)
    assert seats.release("4A") == "Ana"
    assert seats.release("4A") is None


def test_fare_for_cabins_and_positions():
    assert booking.fare_for("1A") == 435.0
    assert booking.fare_for("12C") == 190.0
    assert booking.fare_for("20B") == 120.0


def test_book_creates_sequential_codes():
    flight = booking.Flight("RB101")
    first = flight.book("Ana", "5a")
    second = flight.book("Ben", "5B")
    assert (first.code, second.code) == ("RB101-0001", "RB101-0002")
    assert first.seat == "5A" and first.fare == 135.0


def test_book_requires_name():
    with pytest.raises(ValueError):
        booking.Flight("RB1").book("  ", "5A")


def test_auto_assign_prefers_window_then_aisle():
    flight = booking.Flight("RB7", rows=6)
    assert flight.auto_assign("Ana").seat == "4A"
    assert flight.auto_assign("Ben", prefer="aisle").seat == "4C"
    assert flight.auto_assign("Cy").seat == "4F"


def test_auto_assign_falls_back_to_middle_seat():
    flight = booking.Flight("RB8", rows=4)
    for label in ("4A", "4C", "4D", "4F"):
        flight.book("x", label)
    assert flight.auto_assign("Dee").seat == "4B"


def test_auto_assign_full_cabin():
    flight = booking.Flight("RB9", rows=3)
    with pytest.raises(LookupError):
        flight.auto_assign("Ana")


def test_cancel_refunds_and_frees_seat():
    flight = booking.Flight("RB2")
    res = flight.book("Ana", "20A")
    assert flight.cancel(res.code) == 108.0
    assert flight.seats.holder("20A") is None
    with pytest.raises(KeyError):
        flight.cancel(res.code)


def test_manifest_and_revenue():
    flight = booking.Flight("RB3")
    flight.book("Cy", "10B")
    gone = flight.book("Ben", "2A")
    flight.book("Ana", "1C")
    flight.cancel(gone.code)
    assert flight.manifest() == ["1C   Ana", "10B  Cy"]
    assert flight.revenue() == round(430.0 + 120.0 + 435.0 * 0.2, 2)
