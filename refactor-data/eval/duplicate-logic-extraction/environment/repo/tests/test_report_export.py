"""Behavioural tests for report_export.py.

These tests pin the observable output of every exporter. They must stay
green before and after the duplicated logic is extracted into helpers.
The test suite is read-only: the agent may not modify this file.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from report_export import (  # noqa: E402
    customer_totals,
    export_orders_csv,
    export_orders_markdown,
    product_totals,
)


ORDERS = [
    {"order_id": "A1", "customer": "Acme", "product": "Widget",
     "region": "emea", "quantity": 10, "unit_price": 2.5},
    {"order_id": "A2", "customer": "Birch", "product": "Gadget",
     "region": "NA", "quantity": "3", "unit_price": "100", "discount": 0.1},
    {"order_id": "A3", "customer": "Acme", "product": "Gadget",
     "region": "EMEA ", "quantity": 1, "unit_price": 1200.0},
    {"order_id": "A4", "customer": "Cobalt", "product": "Widget",
     "region": "NA", "quantity": 4, "unit_price": 2.5, "status": "Cancelled"},
    {"order_id": "A5", "customer": "Birch", "product": "Widget",
     "region": "na", "quantity": 2, "unit_price": 2.5, "discount": 0.9},
    {"order_id": "A6", "customer": "Dune", "product": "Sprocket",
     "region": "APAC", "quantity": 0, "unit_price": 9.0},
    {"order_id": "A7", "customer": "Dune", "product": "Sprocket",
     "region": "APAC", "quantity": "many", "unit_price": 9.0},
    {"order_id": "A8", "customer": None, "product": "Sprocket",
     "region": "APAC", "quantity": 1, "unit_price": 9.0},
    {"order_id": "A9", "customer": "Elm", "product": "Sprocket",
     "region": "APAC", "quantity": 5, "unit_price": -1},
    {"order_id": "A10", "customer": "Elm", "product": "Sprocket",
     "region": "apac", "quantity": 5, "unit_price": 3.0, "status": "VOID"},
    {"order_id": "A11", "customer": "Elm", "product": "Sprocket",
     "region": "APAC", "quantity": 5, "unit_price": 3.0, "discount": -0.2},
    {"order_id": "A12", "customer": "Fern", "product": "Gizmo",
     "quantity": 2, "unit_price": 0.0, "status": " shipped "},
]


# ---------------------------------------------------------------------------
# export_orders_csv
# ---------------------------------------------------------------------------


def test_csv_full_output():
    expected = (
        "order_id,customer,product,quantity,amount\n"
        "A1,Acme,Widget,10,25.00\n"
        "A2,Birch,Gadget,3,270.00\n"
        "A3,Acme,Gadget,1,1200.00\n"
        "A5,Birch,Widget,2,5.00\n"
        "A11,Elm,Sprocket,5,15.00\n"
        "A12,Fern,Gizmo,2,0.00\n"
        "TOTAL,,,,1515.00\n"
    )
    assert export_orders_csv(ORDERS) == expected


def test_csv_region_filter_is_case_and_space_insensitive():
    expected = (
        "order_id,customer,product,quantity,amount\n"
        "A1,Acme,Widget,10,25.00\n"
        "A3,Acme,Gadget,1,1200.00\n"
        "TOTAL,,,,1225.00\n"
    )
    assert export_orders_csv(ORDERS, region=" emea") == expected


def test_csv_empty_input_has_header_and_zero_total():
    assert export_orders_csv([]) == (
        "order_id,customer,product,quantity,amount\nTOTAL,,,,0.00\n"
    )


def test_csv_unknown_region_yields_no_rows():
    out = export_orders_csv(ORDERS, region="LATAM")
    assert out.splitlines() == [
        "order_id,customer,product,quantity,amount",
        "TOTAL,,,,0.00",
    ]


def test_csv_skips_missing_product():
    orders = [{"order_id": "X", "customer": "C", "quantity": 1, "unit_price": 1}]
    assert export_orders_csv(orders).splitlines()[1] == "TOTAL,,,,0.00"


def test_csv_skips_missing_unit_price_key():
    orders = [{"order_id": "X", "customer": "C", "product": "P", "quantity": 1}]
    assert len(export_orders_csv(orders).splitlines()) == 2


def test_csv_rounds_amounts_to_cents():
    orders = [{"order_id": "R", "customer": "C", "product": "P",
               "quantity": 3, "unit_price": 0.335}]
    assert export_orders_csv(orders).splitlines()[1] == "R,C,P,3,1.01"


# ---------------------------------------------------------------------------
# export_orders_markdown
# ---------------------------------------------------------------------------


def test_markdown_full_output():
    expected = (
        "| Order | Customer | Product | Qty | Amount |\n"
        "|---|---|---|---:|---:|\n"
        "| A1 | Acme | Widget | 10 | $25.00 |\n"
        "| A2 | Birch | Gadget | 3 | $270.00 |\n"
        "| A3 | Acme | Gadget | 1 | $1,200.00 |\n"
        "| A5 | Birch | Widget | 2 | $5.00 |\n"
        "| A11 | Elm | Sprocket | 5 | $15.00 |\n"
        "| A12 | Fern | Gizmo | 2 | $0.00 |\n"
        "| **Total** | | | | $1,515.00 |\n"
    )
    assert export_orders_markdown(ORDERS) == expected


def test_markdown_region_filter():
    lines = export_orders_markdown(ORDERS, region="NA").splitlines()
    assert lines[2:] == [
        "| A2 | Birch | Gadget | 3 | $270.00 |",
        "| A5 | Birch | Widget | 2 | $5.00 |",
        "| **Total** | | | | $275.00 |",
    ]


def test_markdown_thousands_separator_in_total():
    orders = [{"order_id": "B", "customer": "C", "product": "P",
               "quantity": 1000, "unit_price": 1234.5}]
    assert export_orders_markdown(orders).splitlines()[-1] == (
        "| **Total** | | | | $1,234,500.00 |"
    )


def test_markdown_empty():
    assert export_orders_markdown([]).splitlines() == [
        "| Order | Customer | Product | Qty | Amount |",
        "|---|---|---|---:|---:|",
        "| **Total** | | | | $0.00 |",
    ]


# ---------------------------------------------------------------------------
# customer_totals
# ---------------------------------------------------------------------------


def test_customer_totals_sorted_by_amount_desc():
    assert customer_totals(ORDERS) == [
        ("Acme", 1225.0),
        ("Birch", 275.0),
        ("Elm", 15.0),
        ("Fern", 0.0),
    ]


def test_customer_totals_region():
    assert customer_totals(ORDERS, region="apac") == [("Elm", 15.0)]


def test_customer_totals_ties_break_by_name():
    orders = [
        {"order_id": "1", "customer": "Zed", "product": "P",
         "quantity": 1, "unit_price": 5},
        {"order_id": "2", "customer": "Amy", "product": "P",
         "quantity": 1, "unit_price": 5},
    ]
    assert customer_totals(orders) == [("Amy", 5.0), ("Zed", 5.0)]


def test_customer_totals_empty():
    assert customer_totals([]) == []


def test_customer_totals_accumulates_many_orders():
    orders = [
        {"order_id": str(i), "customer": "C%d" % (i % 3), "product": "P",
         "quantity": 1, "unit_price": 0.1}
        for i in range(30)
    ]
    assert customer_totals(orders) == [
        ("C0", 1.0), ("C1", 1.0), ("C2", 1.0),
    ]


# ---------------------------------------------------------------------------
# product_totals
# ---------------------------------------------------------------------------


def test_product_totals_units_and_amounts():
    assert product_totals(ORDERS) == [
        ("Gadget", 4, 1470.0),
        ("Widget", 12, 30.0),
        ("Sprocket", 5, 15.0),
        ("Gizmo", 2, 0.0),
    ]


def test_product_totals_region():
    assert product_totals(ORDERS, region="EMEA") == [
        ("Gadget", 1, 1200.0),
        ("Widget", 10, 25.0),
    ]


def test_product_totals_excludes_cancelled_and_void():
    orders = [
        {"order_id": "1", "customer": "C", "product": "P",
         "quantity": 1, "unit_price": 5, "status": "void"},
        {"order_id": "2", "customer": "C", "product": "Q",
         "quantity": 1, "unit_price": 5, "status": "cancelled"},
    ]
    assert product_totals(orders) == []


@pytest.mark.parametrize("discount, expected", [
    (0.5, 5.0),
    (0.25, 7.5),
    (0.51, 10.0),
    (-0.01, 10.0),
    (None, 10.0),
])
def test_discount_bounds_are_shared_by_all_exporters(discount, expected):
    order = {"order_id": "D", "customer": "C", "product": "P",
             "quantity": 1, "unit_price": 10, "discount": discount}
    assert product_totals([order]) == [("P", 1, expected)]
    assert customer_totals([order]) == [("C", expected)]
    assert export_orders_csv([order]).splitlines()[1] == (
        "D,C,P,1,%.2f" % expected
    )
