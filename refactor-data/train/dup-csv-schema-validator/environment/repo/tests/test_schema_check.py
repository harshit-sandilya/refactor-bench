"""Behavioural tests for schema_check (read-only)."""

import datetime

from schema_check import clean_rows, error_counts, render_summary, validate_rows

HEADER = ["sku", "qty", "price", "active", "since", "tier"]

SCHEMA = [
    {"name": "sku", "type": "str", "required": True},
    {"name": "qty", "type": "int", "required": True, "min": 0, "max": 500},
    {"name": "price", "type": "float", "min": 0.5},
    {"name": "active", "type": "bool"},
    {"name": "since", "type": "date"},
    {"name": "tier", "type": "str", "choices": ["gold", "silver"]},
]

ROWS = [
    ["A-1", "10", "2.50", "yes", "2023-01-05", "gold"],   # line 2: ok
    ["A-2", "-3", "1.00", "no", "", "silver"],             # line 3: qty < min
    ["", "4", "0.10", "maybe", "2023-13-01", "bronze"],   # line 4: many bad
    [" A-4 ", "501", "", "1", "2022-02-02", ""],          # line 5: qty > max
    ["A-5", "seven", "3", "0", "2021-07-07", "gold"],     # line 6: qty type
    ["A-6", "7"],                                         # line 7: short row
]


def test_validate_reports_each_bad_cell_in_order():
    assert validate_rows(HEADER, ROWS, SCHEMA) == [
        "line 3: qty below minimum",
        "line 4: sku is required",
        "line 4: price below minimum",
        "line 4: active is not a valid bool",
        "line 4: since is not a valid date",
        "line 4: tier not an allowed value",
        "line 5: qty above maximum",
        "line 6: qty is not a valid int",
    ]


def test_validate_clean_input_has_no_messages():
    assert validate_rows(HEADER, ROWS[:1], SCHEMA) == []


def test_validate_missing_column_counts_as_empty():
    header = ["sku", "price"]
    schema = [{"name": "sku", "required": True}, {"name": "qty", "type": "int", "required": True}]
    assert validate_rows(header, [["X", "1.0"]], schema) == ["line 2: qty is required"]


def test_validate_optional_missing_column_is_fine():
    schema = [{"name": "note", "type": "str"}]
    assert validate_rows(["sku"], [["X"]], schema) == []


def test_validate_float_max():
    schema = [{"name": "price", "type": "float", "max": 9.99}]
    assert validate_rows(["price"], [["10"], ["9.99"]], schema) == ["line 2: price above maximum"]


def test_clean_rows_types_values_and_drops_bad_rows():
    out = clean_rows(HEADER, ROWS, SCHEMA)
    assert out == [
        {
            "sku": "A-1",
            "qty": 10,
            "price": 2.5,
            "active": True,
            "since": datetime.date(2023, 1, 5),
            "tier": "gold",
        },
        {
            "sku": "A-6",
            "qty": 7,
            "price": None,
            "active": None,
            "since": None,
            "tier": None,
        },
    ]


def test_clean_rows_strips_and_parses_bools():
    header = ["sku", "qty", "active"]
    schema = SCHEMA[:2] + [{"name": "active", "type": "bool"}]
    rows = [[" B ", " 3 ", "TRUE"], ["C", "4", "No"], ["D", "5", "0"]]
    assert clean_rows(header, rows, schema) == [
        {"sku": "B", "qty": 3, "active": True},
        {"sku": "C", "qty": 4, "active": False},
        {"sku": "D", "qty": 5, "active": False},
    ]


def test_clean_rows_rejects_choice_and_max():
    schema = [{"name": "tier", "choices": ["a"]}, {"name": "n", "type": "int", "max": 2}]
    rows = [["a", "1"], ["b", "1"], ["a", "3"]]
    assert clean_rows(["tier", "n"], rows, schema) == [{"tier": "a", "n": 1}]


def test_clean_rows_empty_input():
    assert clean_rows(HEADER, [], SCHEMA) == []


def test_error_counts_in_schema_order():
    assert error_counts(HEADER, ROWS, SCHEMA) == [
        ("sku", 1),
        ("qty", 3),
        ("price", 1),
        ("active", 1),
        ("since", 1),
        ("tier", 1),
    ]


def test_error_counts_only_lists_bad_columns():
    rows = [["A", "1", "x", "", "", ""], ["B", "2", "y", "", "", "gold"]]
    assert error_counts(HEADER, rows, SCHEMA) == [("price", 2)]


def test_error_counts_clean_input():
    assert error_counts(HEADER, ROWS[:1], SCHEMA) == []


def test_error_counts_order_follows_schema_not_discovery():
    schema = [{"name": "a", "type": "int"}, {"name": "b", "type": "int"}]
    rows = [["1", "x"], ["y", "2"]]
    assert error_counts(["a", "b"], rows, schema) == [("a", 1), ("b", 1)]


def test_render_summary_text():
    assert render_summary(HEADER, ROWS, SCHEMA) == (
        "rows: 6\n"
        "valid: 2\n"
        "invalid: 4\n"
        "  sku: 1\n"
        "  qty: 3\n"
        "  price: 1\n"
        "  active: 1\n"
        "  since: 1\n"
        "  tier: 1\n"
    )


def test_render_summary_all_valid():
    assert render_summary(HEADER, ROWS[:1], SCHEMA) == "rows: 1\nvalid: 1\ninvalid: 0\n"


def test_render_summary_empty():
    assert render_summary(HEADER, [], SCHEMA) == "rows: 0\nvalid: 0\ninvalid: 0\n"


def test_render_summary_counts_required_and_choice():
    schema = [{"name": "k", "required": True}, {"name": "t", "choices": ["x"]}]
    rows = [["", "x"], ["v", "z"], ["v", "x"]]
    assert render_summary(["k", "t"], rows, schema) == (
        "rows: 3\nvalid: 1\ninvalid: 2\n  k: 1\n  t: 1\n"
    )


def test_render_summary_date_max():
    schema = [{"name": "d", "type": "date", "max": datetime.date(2024, 1, 1)}]
    rows = [["2024-06-01"], ["2023-06-01"]]
    assert render_summary(["d"], rows, schema) == "rows: 2\nvalid: 1\ninvalid: 1\n  d: 1\n"
