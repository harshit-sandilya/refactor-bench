"""Behavioural tests for seating.py (read-only).

Pins every rejection message, error and price so the nested checks can
be rewritten as guard clauses without changing behaviour.
"""

import pytest

from seating import order_total, parse_seat, ticket_price, validate_selection


def screening(**changes):
    base = {"status": "open", "taken": ["D5", "D6", "G1"], "age_rating": 12}
    base.update(changes)
    return base


ADULT = {"age": 30}


def test_parse_seat_valid():
    assert parse_seat("c7") == ("C", 7)
    assert parse_seat("K18") == ("K", 18)


@pytest.mark.parametrize(
    "label, message",
    [
        ("", "empty seat label"),
        ("I3", "no row I"),
        ("B", "seat number missing"),
        ("Bx", "seat number missing"),
        ("B0", "row B has seats 1-18"),
        ("B19", "row B has seats 1-18"),
    ],
)
def test_parse_seat_errors(label, message):
    with pytest.raises(ValueError) as info:
        parse_seat(label)
    assert str(info.value) == message


def test_valid_selection():
    assert validate_selection(screening(), ["D7", "D8", "d9"], ADULT) is None
    assert validate_selection(screening(), ["E3"], {"age": 12}) is None
    unrated = {"status": "open"}
    assert validate_selection(unrated, ["A1", "A2"], {}) is None


def test_unordered_contiguous_selection_is_valid():
    assert validate_selection(screening(), ["F4", "F2", "F3"], ADULT) is None


@pytest.mark.parametrize(
    "show, labels, reason",
    [
        (screening(status="closed"), ["A1"], "screening is not open for booking"),
        ({}, ["A1"], "screening is not open for booking"),
        (screening(), [], "no seats selected"),
        (screening(), [f"B{n}" for n in range(1, 10)], "at most 8 seats per booking"),
        (screening(), ["A1", "Z2"], "invalid seat 'Z2': no row Z"),
        (screening(), ["A1", "A2", "A1"], "seat A1 selected twice"),
        (screening(), ["A1", "a1"], "seat a1 selected twice"),
        (screening(), ["D4", "D5"], "seat D5 is already taken"),
        (screening(), ["A1", "B2"], "all seats must be in the same row"),
        (screening(), ["C1", "C3"], "seats must be next to each other"),
    ],
)
def test_rejections(show, labels, reason):
    assert validate_selection(show, labels, ADULT) == reason


def test_first_problem_wins_in_label_order():
    labels = ["D5", "Q1"]
    assert validate_selection(screening(), labels, ADULT) == "seat D5 is already taken"


def test_age_rating():
    show = screening(age_rating=18)
    reason = "this film is rated 18+, ID required at the door"
    assert validate_selection(show, ["A1"], {"age": 17}) == reason
    assert validate_selection(show, ["A1"], {}) == reason
    assert validate_selection(show, ["A1"], {"age": 18}) is None


@pytest.mark.parametrize(
    "label, show, price",
    [
        ("A1", {}, 11.0),
        ("H4", {}, 14.5),
        ("H4", {"format": "3d"}, 17.0),
        ("B4", {"format": "3d", "start_hour": 14}, 10.8),
        ("B4", {"start_hour": 17}, 11.0),
    ],
)
def test_base_prices(label, show, price):
    assert ticket_price(label, show, ADULT) == price


def test_concessions():
    assert ticket_price("A1", {}, {"concession": "child", "age": 8}) == 5.5
    assert ticket_price("J2", {}, {"concession": "student", "student_id": "S9"}) == 10.88
    assert ticket_price("A1", {}, {"concession": "senior", "age": 65}) == 7.7


@pytest.mark.parametrize(
    "customer, message",
    [
        ({"concession": "child", "age": 12}, "under-12s"),
        ({"concession": "child"}, "under-12s"),
        ({"concession": "student"}, "student ID"),
        ({"concession": "senior", "age": 64}, "ages 65+"),
        ({"concession": "senior"}, "ages 65+"),
        ({"concession": "veteran"}, "unknown concession 'veteran'"),
    ],
)
def test_concession_errors(customer, message):
    with pytest.raises(ValueError, match=message):
        ticket_price("A1", {}, customer)


def test_ticket_price_rejects_bad_seat():
    with pytest.raises(ValueError, match="no row X"):
        ticket_price("X1", {}, ADULT)


def test_order_total():
    show = screening(format="3d")
    assert order_total(show, ["G2", "G3", "G4"], ADULT) == 51.0
    with pytest.raises(ValueError, match="already taken"):
        order_total(show, ["G1", "G2"], ADULT)
