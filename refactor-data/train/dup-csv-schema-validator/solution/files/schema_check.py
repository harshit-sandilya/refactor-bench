"""Check CSV extracts (header + rows of strings) against column schemas.

A schema is a list of column specs such as
``{"name": "age", "type": "int", "required": True, "min": 0, "max": 130}``.
Supported types are int, float, bool, date (ISO) and str; ``choices`` limits
the allowed values.
"""

import datetime
from collections import Counter

_TRUE_WORDS = frozenset({"true", "yes", "1"})
_FALSE_WORDS = frozenset({"false", "no", "0"})

_REASON_TEXT = {
    "required": "is required",
    "min": "below minimum",
    "max": "above maximum",
    "choices": "not an allowed value",
}


def _parse_bool(raw):
    lowered = raw.lower()
    if lowered in _TRUE_WORDS:
        return True
    if lowered in _FALSE_WORDS:
        return False
    raise ValueError(raw)


_PARSERS = {
    "int": int,
    "float": float,
    "bool": _parse_bool,
    "date": datetime.date.fromisoformat,
}


def _positions(header):
    return {col: pos for pos, col in enumerate(header)}


def _raw_cell(row, positions, col):
    pos = positions.get(col)
    if pos is None or pos >= len(row):
        return ""
    return row[pos].strip()


def _bound_problem(spec, value):
    if spec.get("min") is not None and value < spec["min"]:
        return "min"
    if spec.get("max") is not None and value > spec["max"]:
        return "max"
    if spec.get("choices") is not None and value not in spec["choices"]:
        return "choices"
    return None


def _check_cell(spec, raw):
    """Return (problem, value) for one stripped cell; problem None = valid."""
    if raw == "":
        return ("required" if spec.get("required", False) else None), None
    parser = _PARSERS.get(spec.get("type", "str"), str)
    try:
        value = parser(raw)
    except (TypeError, ValueError):
        return "type", None
    return _bound_problem(spec, value), value


def _check_row(row, positions, schema):
    """Return [(column, problem, value)] for every column of the schema."""
    results = []
    for spec in schema:
        col = spec["name"]
        problem, value = _check_cell(spec, _raw_cell(row, positions, col))
        results.append((col, problem, value))
    return results


def _bad_columns(row, positions, schema):
    return [col for col, problem, _ in _check_row(row, positions, schema) if problem]


def _message(line_no, spec, problem):
    col = spec["name"]
    if problem == "type":
        return "line %d: %s is not a valid %s" % (line_no, col, spec.get("type", "str"))
    return "line %d: %s %s" % (line_no, col, _REASON_TEXT[problem])


def _row_messages(line_no, row, positions, schema):
    checks = zip(schema, _check_row(row, positions, schema), strict=True)
    return [_message(line_no, spec, res[1]) for spec, res in checks if res[1]]


def _bad_cell_counts(header, rows, schema):
    positions = _positions(header)
    counts = Counter()
    for row in rows:
        counts.update(_bad_columns(row, positions, schema))
    return counts


def validate_rows(header, rows, schema):
    """Return one message per bad cell, e.g. ``"line 3: age below minimum"``."""
    positions = _positions(header)
    messages = []
    for line_no, row in enumerate(rows, start=2):
        messages.extend(_row_messages(line_no, row, positions, schema))
    return messages


def clean_rows(header, rows, schema):
    """Return typed dicts for the rows whose every cell passes its spec.

    Empty optional cells become None; rows with any bad cell are dropped.
    """
    positions = _positions(header)
    cleaned = []
    for row in rows:
        results = _check_row(row, positions, schema)
        if not any(problem for _, problem, _ in results):
            cleaned.append({col: value for col, _, value in results})
    return cleaned


def error_counts(header, rows, schema):
    """Return [(column, bad_cell_count)] in schema order, skipping clean columns."""
    counts = _bad_cell_counts(header, rows, schema)
    return [(s["name"], counts[s["name"]]) for s in schema if counts[s["name"]]]


def render_summary(header, rows, schema):
    """Return a plain-text summary: row totals, then bad cells per column."""
    positions = _positions(header)
    good = sum(1 for row in rows if not _bad_columns(row, positions, schema))
    counts = _bad_cell_counts(header, rows, schema)
    lines = [
        "rows: %d" % len(rows),
        "valid: %d" % good,
        "invalid: %d" % (len(rows) - good),
    ]
    lines += [
        "  %s: %d" % (s["name"], counts[s["name"]]) for s in schema if counts[s["name"]]
    ]
    return "\n".join(lines) + "\n"
