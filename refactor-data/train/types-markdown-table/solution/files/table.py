"""Render sequences of row mappings as GitHub-flavoured markdown tables."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

import cells

MIN_RULE = 3
_RULE_ENDS = {
    "left": (":", "-"),
    "right": ("-", ":"),
    "center": (":", ":"),
    "none": ("-", "-"),
}
_SPEC_LETTERS = {"l": "left", "r": "right", "c": "center", "-": "none"}


class Column:
    """Describes how one field of each row is shown in the table.

    Attributes:
        key: Field looked up in every row mapping.
        title: Header text for the column.
        align: One of "left", "right", "center" or "none".
        formatter: Optional callable that turns a raw value into text.
    """

    def __init__(
        self,
        key: str,
        title: str | None = None,
        align: str = "none",
        formatter: Callable[[Any], str] | None = None,
    ) -> None:
        if align not in _RULE_ENDS:
            raise ValueError(f"unknown alignment: {align!r}")
        self.key = key
        self.title = key.replace("_", " ").title() if title is None else title
        self.align = align
        self.formatter = formatter

    def cell_text(self, row: Mapping[str, Any], placeholder: str) -> str:
        """Produces the escaped text of this column for one row.

        Args:
            row: Mapping holding the row's values.
            placeholder: Text used when the value is missing or None.

        Returns:
            The escaped cell text.
        """
        value = row.get(self.key)
        if value is None:
            return placeholder
        raw = self.formatter(value) if self.formatter else str(value)
        return cells.escape_cell(raw)

    def rule(self, width: int) -> str:
        """Builds the dashed separator segment shown under the header.

        Args:
            width: Width of the column's widest cell.

        Returns:
            Dashes with alignment colons, at least three characters long.
        """
        first, last = _RULE_ENDS[self.align]
        size = max(width, MIN_RULE)
        return first + "-" * (size - 2) + last

    def pad(self, text: str, width: int) -> str:
        """Pads *text* to *width* according to the column alignment.

        Args:
            text: Escaped cell text.
            width: Target display width.

        Returns:
            The padded text.
        """
        gap = max(width - cells.display_width(text), 0)
        if self.align == "right":
            return " " * gap + text
        if self.align == "center":
            left = gap // 2
            return " " * left + text + " " * (gap - left)
        return text + " " * gap


def parse_alignments(spec: str) -> list[str]:
    """Turns a compact spec such as "lrc-" into alignment names.

    Args:
        spec: One letter per column: l, r, c or - (no alignment).

    Returns:
        The list of alignment names, in column order.

    Raises:
        ValueError: If the spec contains an unknown letter.
    """
    names: list[str] = []
    for letter in spec.lower():
        if letter not in _SPEC_LETTERS:
            raise ValueError(f"bad alignment letter: {letter!r}")
        names.append(_SPEC_LETTERS[letter])
    return names


def infer_columns(rows: Iterable[Mapping[str, Any]]) -> list[Column]:
    """Builds one left-aligned column per key, in order of first appearance.

    Args:
        rows: The row mappings to inspect.

    Returns:
        The inferred columns.
    """
    seen: dict[str, Column] = {}
    for row in rows:
        for key in row:
            seen.setdefault(key, Column(key))
    return list(seen.values())


def render_table(
    rows: Sequence[Mapping[str, Any]],
    columns: Sequence[Column] | None = None,
    placeholder: str = "",
) -> str:
    """Renders *rows* as a markdown table string.

    Args:
        rows: The row mappings to render.
        columns: Columns to show; inferred from the rows when omitted.
        placeholder: Text for missing values.

    Returns:
        The table, one line per row, with a trailing newline.

    Raises:
        ValueError: If there are no columns to render.
    """
    columns = infer_columns(rows) if columns is None else columns
    if not columns:
        raise ValueError("a table needs at least one column")
    body = [[c.cell_text(row, placeholder) for c in columns] for row in rows]
    headers = [cells.escape_cell(col.title) for col in columns]
    widths: list[int] = []
    for index, header in enumerate(headers):
        texts = [header] + [line[index] for line in body]
        widths.append(max(cells.display_width(t) for t in texts))
    lines = [_join(columns, headers, widths)]
    lines.append("| " + " | ".join(
        col.rule(w) for col, w in zip(columns, widths)) + " |")
    lines.extend(_join(columns, line, widths) for line in body)
    return "\n".join(lines) + "\n"


def render_pairs(
    mapping: Mapping[str, Any],
    key_title: str = "Key",
    value_title: str = "Value",
) -> str:
    """Renders a flat mapping as a two-column key/value table.

    Args:
        mapping: The data to show, one row per item.
        key_title: Header of the key column.
        value_title: Header of the value column.

    Returns:
        The rendered markdown table.
    """
    rows = [{"k": key, "v": value} for key, value in mapping.items()]
    columns = [Column("k", key_title), Column("v", value_title)]
    return render_table(rows, columns)


def _join(
    columns: Sequence[Column], texts: Sequence[str], widths: Sequence[int]
) -> str:
    padded = [col.pad(t, w) for col, t, w in zip(columns, texts, widths)]
    return "| " + " | ".join(padded) + " |"
