"""Behavioural tests for the markdown table renderer (read-only)."""

import pytest

import cells
import table


def test_escape_cell_pipes_and_newlines():
    assert cells.escape_cell("a|b\nc") == "a\\|b<br>c"
    assert cells.escape_cell("x\r\ny") == "x<br>y"


def test_truncate_keeps_short_text():
    assert cells.truncate("hello", 10) == "hello"


def test_truncate_adds_ellipsis():
    assert cells.truncate("a long sentence here", 10) == "a long..."


def test_truncate_rejects_tiny_limit():
    with pytest.raises(ValueError):
        cells.truncate("anything", 3)


def test_format_number_int_and_float():
    assert cells.format_number(1234567) == "1,234,567"
    assert cells.format_number(1234.5) == "1,234.50"
    assert cells.format_number(1234.5, decimals=0, grouping=False) == "1234"


def test_format_number_bool_is_not_int_branch():
    assert cells.format_number(True) == "1.00"


def test_format_flag():
    assert cells.format_flag(1) == "yes"
    assert cells.format_flag([]) == "no"


def test_display_width_uses_longest_line():
    assert cells.display_width("ab<br>abcd<br>a") == 4


def test_column_default_title_and_bad_align():
    assert table.Column("unit_price").title == "Unit Price"
    with pytest.raises(ValueError):
        table.Column("x", align="justify")


def test_column_cell_text_formatter_and_placeholder():
    col = table.Column("qty", formatter=lambda v: f"{v} pcs")
    assert col.cell_text({"qty": 3}, "-") == "3 pcs"
    assert col.cell_text({"qty": None}, "-") == "-"
    assert col.cell_text({}, "n/a") == "n/a"


def test_column_rule_per_alignment():
    assert table.Column("a", align="left").rule(5) == ":----"
    assert table.Column("a", align="right").rule(5) == "----:"
    assert table.Column("a", align="center").rule(1) == ":-:"
    assert table.Column("a").rule(4) == "----"


def test_column_pad_per_alignment():
    assert table.Column("a", align="right").pad("ab", 5) == "   ab"
    assert table.Column("a", align="center").pad("ab", 5) == " ab  "
    assert table.Column("a").pad("ab", 5) == "ab   "
    assert table.Column("a").pad("abcdef", 3) == "abcdef"


def test_parse_alignments():
    assert table.parse_alignments("lRc-") == ["left", "right", "center", "none"]
    with pytest.raises(ValueError):
        table.parse_alignments("lx")


def test_infer_columns_order_of_first_appearance():
    cols = table.infer_columns([{"b": 1}, {"a": 2, "b": 3}, {"c": 4}])
    assert [c.key for c in cols] == ["b", "a", "c"]


def test_render_table_inferred():
    out = table.render_table([{"name": "pen", "qty": 12}, {"name": "ink"}])
    assert out == (
        "| Name | Qty |\n"
        "| ---- | --- |\n"
        "| pen  | 12  |\n"
        "| ink  |     |\n"
    )


def test_render_table_explicit_columns():
    cols = [
        table.Column("item", "Item", align="left"),
        table.Column("cost", "Cost", align="right", formatter=cells.format_number),
    ]
    out = table.render_table([{"item": "a|b", "cost": 1500.0}], cols, "-")
    assert out.splitlines() == [
        "| Item |     Cost |",
        "| :--- | -------: |",
        "| a\\|b | 1,500.00 |",
    ]


def test_render_table_without_columns_fails():
    with pytest.raises(ValueError):
        table.render_table([])


def test_render_pairs():
    out = table.render_pairs({"host": "db1", "port": 5432}, "Setting")
    assert out.splitlines() == [
        "| Setting | Value |",
        "| ------- | ----- |",
        "| host    | db1   |",
        "| port    | 5432  |",
    ]
