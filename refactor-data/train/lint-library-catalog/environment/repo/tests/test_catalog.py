"""Behavioural tests for catalog.py (read-only)."""

import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from catalog import (  # noqa: E402
    CatalogError,
    Library,
    clean_isbn,
    normalise_title,
    overdue_fine,
    reminder_lines,
    summary_lines,
)

DUNE = "978-0441013593"
EMMA = "978 0141439587"
HOBBIT = "9780547928227"
START = date(2024, 3, 1)


@pytest.fixture
def lib():
    library = Library()
    library.add_book(DUNE, "  dune ", "Frank Herbert", copies=2)
    library.add_book(EMMA, "emma", " Jane Austen ")
    library.add_book(HOBBIT, "the   hobbit", "J. R. R. Tolkien")
    return library


def test_clean_isbn_strips_separators():
    assert clean_isbn(DUNE) == "9780441013593"
    assert clean_isbn(EMMA) == "9780141439587"


@pytest.mark.parametrize("bad", ["12345", "978-04410135", "979X441013593"])
def test_clean_isbn_rejects_invalid(bad):
    with pytest.raises(CatalogError, match="invalid isbn"):
        clean_isbn(bad)


def test_clean_isbn_requires_string():
    with pytest.raises(CatalogError, match="must be a string"):
        clean_isbn(9780441013593)


def test_normalise_title():
    assert normalise_title("  the   lord of THE rings ") == "The Lord Of The Rings"


def test_add_book_and_available(lib):
    assert lib.available(DUNE) == 2
    assert lib.books["9780547928227"] == {"title": "The Hobbit", "author": "J. R. R. Tolkien"}


def test_add_more_copies_keeps_record(lib):
    lib.add_book(EMMA, "ignored title", "someone else", copies=3)
    assert lib.available(EMMA) == 4
    assert lib.books["9780141439587"]["title"] == "Emma"


def test_add_book_rejects_zero_copies(lib):
    with pytest.raises(CatalogError, match="copies must be positive"):
        lib.add_book(DUNE, "Dune", "Herbert", copies=0)


def test_checkout_returns_due_date(lib):
    assert lib.checkout(DUNE, "ana", today=START) == START + timedelta(days=21)
    assert lib.available(DUNE) == 1


def test_checkout_default_today(lib):
    assert lib.checkout(EMMA, "ana") == date.today() + timedelta(days=21)


def test_checkout_errors(lib):
    with pytest.raises(CatalogError, match="unknown isbn"):
        lib.checkout("9780000000002", "ana", today=START)
    lib.checkout(DUNE, "ana", today=START)
    with pytest.raises(CatalogError, match="already has"):
        lib.checkout(DUNE, "ana", today=START)
    lib.checkout(DUNE, "ben", today=START)
    with pytest.raises(CatalogError, match="no copies"):
        lib.checkout(DUNE, "cy", today=START)


def test_loan_limit(lib):
    lib.add_book("9780000000019", "Extra", "Anon")
    for isbn in (DUNE, EMMA, HOBBIT):
        lib.checkout(isbn, "cy", today=START)
    with pytest.raises(CatalogError, match="loan limit"):
        lib.checkout("9780000000019", "cy", today=START)


def test_member_loans_oldest_first(lib):
    lib.checkout(HOBBIT, "dee", today=START + timedelta(days=2))
    lib.checkout(DUNE, "dee", today=START)
    lib.checkout(EMMA, "eve", today=START)
    assert lib.member_loans("dee") == ["9780441013593", "9780547928227"]
    assert lib.member_loans("nobody") == []


def test_checkin_on_time_and_late(lib):
    lib.checkout(DUNE, "ana", today=START)
    lib.checkout(EMMA, "ana", today=START)
    assert lib.checkin(DUNE, "ana", today=START + timedelta(days=21)) == 0
    assert lib.checkin(EMMA, "ana", today=START + timedelta(days=25)) == 100
    assert lib.available(DUNE) == 2


def test_checkin_unknown_loan(lib):
    with pytest.raises(CatalogError, match="no such loan"):
        lib.checkin(DUNE, "ghost", today=START)


def test_checkin_default_today(lib):
    lib.checkout(HOBBIT, "ana", today=date.today())
    assert lib.checkin(HOBBIT, "ana") == 0


def test_overdue_fine():
    assert overdue_fine(START, START) == 0
    assert overdue_fine(START, START + timedelta(days=22)) == 25


def test_search_matches_title_and_author(lib):
    assert lib.search("HOB") == ["9780547928227"]
    assert lib.search("an") == ["9780441013593", "9780141439587"]
    assert lib.search("zzz") == []


def test_reminder_lines(lib):
    lib.checkout(DUNE, "ana", today=START)
    lib.checkout(HOBBIT, "ana", today=START)
    lib.checkout(EMMA, "ben", today=START)
    assert reminder_lines(lib, ["ana", "ben", "cy"]) == [
        "Dear ana, please return: Dune; The Hobbit",
        "Dear ben, please return: Emma",
    ]


def test_summary_lines(lib):
    lib.checkout(DUNE, "ana", today=START)
    assert summary_lines(lib) == [
        "9780141439587  Emma by Jane Austen (1 on shelf)",
        "9780441013593  Dune by Frank Herbert (1 on shelf)",
        "9780547928227  The Hobbit by J. R. R. Tolkien (1 on shelf)",
    ]
