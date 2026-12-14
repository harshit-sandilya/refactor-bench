"""Behavioural tests for the ExpenseLedger facade.

The tests only use ExpenseLedger's public methods and attributes, so the
class may delegate to collaborator classes/modules as long as behaviour is
preserved. The test suite is read-only: the agent may not modify this file.
"""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from expense_ledger import ExpenseLedger  # noqa: E402


CSV = """\
date,category,amount,currency,description
# exported from card portal
2024-03-05, Meals, $42.50, USD, Team lunch
05/03/2024,travel,(12.00),,Refund taxi
2024-03-07,lodging,200,EUR,Hotel Lyon

2024-04-01,software,1_200,USD,IDE licences
2024-04-02,office,abc,USD,Bad amount
2024/04/03,office,10,USD,Bad date
2024-04-04,office
2024-04-05,office,10,CHF,Swiss pens
2024-04-06,meals,(-5),USD,double negative
"""


def make_ledger(**kwargs):
    ledger = ExpenseLedger(**kwargs)
    ledger.import_csv(CSV)
    return ledger


# ---------------------------------------------------------------------------
# add / import_csv
# ---------------------------------------------------------------------------


def test_add_converts_currency_and_normalises():
    ledger = ExpenseLedger()
    entry = ledger.add("2024-01-02", " Travel ", "100", " Train ", currency="gbp")
    assert entry == {
        "date": "2024-01-02",
        "category": "travel",
        "amount": 100.0,
        "currency": "GBP",
        "usd": 125.0,
        "description": "Train",
    }
    assert ledger.entries == [entry]


def test_add_rejects_unknown_currency():
    with pytest.raises(ValueError):
        ExpenseLedger().add("2024-01-02", "travel", 1, currency="XYZ")


def test_import_counts_and_entries():
    ledger = ExpenseLedger()
    assert ledger.import_csv(CSV) == 5
    assert [(e["date"], e["category"], e["usd"]) for e in ledger.entries] == [
        ("2024-03-05", "meals", 42.5),
        ("2024-03-05", "travel", -12.0),
        ("2024-03-07", "lodging", 220.0),
        ("2024-04-01", "software", 1200.0),
        ("2024-04-06", "meals", 5.0),
    ]


def test_import_records_errors_with_line_numbers():
    ledger = make_ledger()
    assert ledger.errors == [
        (8, "bad amount: abc"),
        (9, "bad date: 2024/04/03"),
        (10, "expected at least 3 fields"),
        (11, "unsupported currency: CHF"),
    ]


def test_import_keeps_description_commas():
    ledger = ExpenseLedger()
    ledger.import_csv("2024-05-01,meals,10,USD,Lunch, with client")
    assert ledger.entries[0]["description"] == "Lunch, with client"


def test_import_minimal_three_fields_defaults_usd():
    ledger = ExpenseLedger()
    assert ledger.import_csv("2024-05-01,office,3.333") == 1
    assert ledger.entries[0]["currency"] == "USD"
    assert ledger.entries[0]["usd"] == 3.33
    assert ledger.entries[0]["description"] == ""


def test_import_accumulates_across_calls():
    ledger = ExpenseLedger()
    ledger.import_csv("2024-05-01,office,1")
    ledger.import_csv("bad\n2024-05-02,office,2")
    assert len(ledger.entries) == 2
    assert ledger.errors == [(1, "expected at least 3 fields")]


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def test_validate_clean_ledger():
    assert make_ledger().validate(as_of="2024-12-31") == []


def test_validate_reports_all_problem_kinds_in_order():
    ledger = ExpenseLedger(
        allowed_categories=["meals", "travel"], limits={"meals": 50}
    )
    ledger.add("2024-01-01", "meals", 60)
    ledger.add("2024-01-02", "travel", 10, "Bus")
    ledger.add("2024-01-02", "travel", 10, "Bus")
    ledger.add("2024-01-02", "travel", 10, "Bus")
    ledger.add("2024-02-30", "travel", 5)
    ledger.add("2025-01-01", "gifts", 0)
    assert ledger.validate(as_of="2024-06-30") == [
        "duplicate: 2024-01-02 travel 10.00",
        "over limit: meals 60.00 > 50.00",
        "invalid date: 2024-02-30",
        "future date: 2025-01-01",
        "unknown category: gifts",
        "zero amount: 2025-01-01 gifts",
    ]


def test_validate_duplicates_need_identical_description():
    ledger = ExpenseLedger()
    ledger.add("2024-01-02", "travel", 10, "Bus")
    ledger.add("2024-01-02", "travel", 10, "Tram")
    assert ledger.validate(as_of="2024-06-30") == []


def test_validate_two_distinct_duplicate_groups():
    ledger = ExpenseLedger()
    for _ in range(2):
        ledger.add("2024-01-03", "meals", 7)
        ledger.add("2024-01-04", "office", 9)
    assert ledger.validate(as_of="2024-06-30") == [
        "duplicate: 2024-01-03 meals 7.00",
        "duplicate: 2024-01-04 office 9.00",
    ]


def test_validate_limit_is_inclusive():
    ledger = ExpenseLedger(limits={"meals": 50})
    ledger.add("2024-01-01", "meals", 50)
    assert ledger.validate(as_of="2024-06-30") == []


# ---------------------------------------------------------------------------
# save / load
# ---------------------------------------------------------------------------


def test_save_and_load_round_trip(tmp_path):
    ledger = make_ledger(limits={"meals": 100})
    path = tmp_path / "ledger.json"
    assert ledger.save(str(path)) == 5
    restored = ExpenseLedger.load(str(path))
    assert restored.entries == ledger.entries
    assert restored.limits == {"meals": 100}
    assert restored.allowed_categories == ledger.allowed_categories
    assert restored.errors == []


def test_saved_file_format(tmp_path):
    ledger = ExpenseLedger(allowed_categories=["meals"])
    ledger.add("2024-01-01", "meals", 1.5)
    path = tmp_path / "ledger.json"
    ledger.save(str(path))
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload == {
        "version": 2,
        "categories": ["meals"],
        "limits": {},
        "entries": [{
            "amount": 1.5, "category": "meals", "currency": "USD",
            "date": "2024-01-01", "description": "", "usd": 1.5,
        }],
    }
    assert path.read_text(encoding="utf-8").startswith('{\n  "categories"')


def test_load_migrates_version_1(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps({
        "entries": [
            {"date": "2023-12-01", "category": "Travel", "amount": "$10"},
            {"date": "2023-12-02", "category": "meals", "amount": 20,
             "currency": "EUR", "description": "Dinner"},
        ],
    }), encoding="utf-8")
    ledger = ExpenseLedger.load(str(path))
    assert ledger.allowed_categories == [
        "meals", "travel", "lodging", "software", "office",
    ]
    assert [(e["category"], e["usd"], e["description"])
            for e in ledger.entries] == [
        ("travel", 10.0, ""),
        ("meals", 22.0, "Dinner"),
    ]


def test_load_rejects_future_version(tmp_path):
    path = tmp_path / "new.json"
    path.write_text(json.dumps({"version": 3, "entries": []}), encoding="utf-8")
    with pytest.raises(ValueError):
        ExpenseLedger.load(str(path))


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------


def test_monthly_totals_sorted_by_month():
    ledger = ExpenseLedger()
    ledger.add("2024-04-10", "meals", 5)
    ledger.add("2024-03-01", "meals", 0.1)
    ledger.add("2024-03-02", "meals", 0.2)
    ledger.add("2023-12-31", "meals", 1)
    totals = ledger.monthly_totals()
    assert list(totals) == ["2023-12", "2024-03", "2024-04"]
    assert totals == {"2023-12": 1.0, "2024-03": 0.3, "2024-04": 5.0}


def test_monthly_totals_empty():
    assert ExpenseLedger().monthly_totals() == {}


def test_category_report_text():
    assert make_ledger().category_report() == (
        "category   count        usd\n"
        "lodging        1     220.00\n"
        "meals          2      47.50\n"
        "software       1    1200.00\n"
        "travel         1     -12.00\n"
        "TOTAL          5    1455.50\n"
    )


def test_category_report_empty():
    assert ExpenseLedger().category_report() == (
        "category   count        usd\n"
        "TOTAL          0       0.00\n"
    )


def test_top_expenses_orders_by_usd_then_date():
    ledger = ExpenseLedger()
    ledger.add("2024-01-03", "meals", 10, "c")
    ledger.add("2024-01-01", "meals", 30, "a")
    ledger.add("2024-01-02", "meals", 10, "b")
    ledger.add("2024-01-02", "office", 10, "d")
    assert [e["description"] for e in ledger.top_expenses(3)] == ["a", "b", "d"]


def test_top_expenses_default_and_short_ledger():
    ledger = make_ledger()
    assert [e["usd"] for e in ledger.top_expenses()] == [1200.0, 220.0, 42.5]
    assert len(ExpenseLedger().top_expenses(5)) == 0
