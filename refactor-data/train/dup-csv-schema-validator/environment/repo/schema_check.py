"""Check CSV extracts (header + rows of strings) against column schemas.

A schema is a list of column specs such as
``{"name": "age", "type": "int", "required": True, "min": 0, "max": 130}``.
Supported types are int, float, bool, date (ISO) and str; ``choices`` limits
the allowed values.
"""

import os
import datetime
from collections import defaultdict


def validate_rows(header, rows, schema):
    """Return one message per bad cell, e.g. ``"line 3: age below minimum"``."""
    messages = []
    for line_no, row in enumerate(rows, start=2):
        for spec in schema:
            col = spec["name"]
            raw = ""
            if col in header:
                pos = header.index(col)
                if pos < len(row):
                    raw = row[pos].strip()
            if raw == "":
                if spec.get("required", False):
                    messages.append("line %d: %s is required" % (line_no, col))
                continue
            kind = spec.get("type", "str")
            try:
                if kind == "int":
                    value = int(raw)
                elif kind == "float":
                    value = float(raw)
                elif kind == "bool":
                    if raw.lower() in ("true", "yes", "1"):
                        value = True
                    elif raw.lower() in ("false", "no", "0"):
                        value = False
                    else:
                        raise ValueError(raw)
                elif kind == "date":
                    value = datetime.date.fromisoformat(raw)
                else:
                    value = raw
            except:
                messages.append("line %d: %s is not a valid %s" % (line_no, col, kind))
                continue
            if spec.get("min") != None and value < spec["min"]:
                messages.append("line %d: %s below minimum" % (line_no, col))
            elif spec.get("max") != None and value > spec["max"]:
                messages.append("line %d: %s above maximum" % (line_no, col))
            elif spec.get("choices") != None and value not in spec["choices"]:
                messages.append("line %d: %s not an allowed value" % (line_no, col))
    return messages


def clean_rows(header, rows, schema):
    """Return typed dicts for the rows whose every cell passes its spec.

    Empty optional cells become None; rows with any bad cell are dropped.
    """
    cleaned = []
    for row in rows:
        record = {}
        ok = True
        for spec in schema:
            col = spec["name"]
            raw = ""
            if col in header:
                pos = header.index(col)
                if pos < len(row):
                    raw = row[pos].strip()
            if raw == "":
                if spec.get("required", False):
                    ok = False
                    break
                record[col] = None
                continue
            kind = spec.get("type", "str")
            try:
                if kind == "int":
                    value = int(raw)
                elif kind == "float":
                    value = float(raw)
                elif kind == "bool":
                    if raw.lower() in ("true", "yes", "1"):
                        value = True
                    elif raw.lower() in ("false", "no", "0"):
                        value = False
                    else:
                        raise ValueError(raw)
                elif kind == "date":
                    value = datetime.date.fromisoformat(raw)
                else:
                    value = raw
            except:
                ok = False
                break
            if spec.get("min") != None and value < spec["min"]:
                ok = False
                break
            if spec.get("max") != None and value > spec["max"]:
                ok = False
                break
            if spec.get("choices") != None and value not in spec["choices"]:
                ok = False
                break
            record[col] = value
        if ok:
            cleaned.append(record)
    return cleaned


def error_counts(header, rows, schema):
    """Return [(column, bad_cell_count)] in schema order, skipping clean columns."""
    order = []
    counts = defaultdict(int)
    for idx, row in enumerate(rows):
        for spec in schema:
            col = spec["name"]
            raw = ""
            if col in header:
                pos = header.index(col)
                if pos < len(row):
                    raw = row[pos].strip()
            bad = False
            if raw == "":
                bad = spec.get("required", False)
            else:
                kind = spec.get("type", "str")
                try:
                    if kind == "int":
                        value = int(raw)
                    elif kind == "float":
                        value = float(raw)
                    elif kind == "bool":
                        if raw.lower() in ("true", "yes", "1"):
                            value = True
                        elif raw.lower() in ("false", "no", "0"):
                            value = False
                        else:
                            raise ValueError(raw)
                    elif kind == "date":
                        value = datetime.date.fromisoformat(raw)
                    else:
                        value = raw
                    if spec.get("min") != None and value < spec["min"]:
                        bad = True
                    elif spec.get("max") != None and value > spec["max"]:
                        bad = True
                    elif spec.get("choices") != None and value not in spec["choices"]:
                        bad = True
                except:
                    bad = True
            if bad:
                counts[col] += 1
                if col not in order:
                    order.append(col)
    ranked = [s["name"] for s in schema]
    order.sort(key=lambda c: ranked.index(c))
    return [(col, counts[col]) for col in order]


def render_summary(header, rows, schema):
    """Return a plain-text summary: row totals, then bad cells per column."""
    summary_title = "Schema check"
    good = 0
    per_column = defaultdict(int)
    for row in rows:
        row_ok = True
        for spec in schema:
            col = spec["name"]
            raw = ""
            if col in header:
                pos = header.index(col)
                if pos < len(row):
                    raw = row[pos].strip()
            if raw == "":
                if spec.get("required", False):
                    per_column[col] += 1
                    row_ok = False
                continue
            kind = spec.get("type", "str")
            try:
                if kind == "int":
                    value = int(raw)
                elif kind == "float":
                    value = float(raw)
                elif kind == "bool":
                    if raw.lower() in ("true", "yes", "1"):
                        value = True
                    elif raw.lower() in ("false", "no", "0"):
                        value = False
                    else:
                        raise ValueError(raw)
                elif kind == "date":
                    value = datetime.date.fromisoformat(raw)
                else:
                    value = raw
            except:
                per_column[col] += 1
                row_ok = False
                continue
            if (spec.get("min") != None and value < spec["min"]) or (spec.get("max") != None and value > spec["max"]):
                per_column[col] += 1
                row_ok = False
            elif spec.get("choices") != None and value not in spec["choices"]:
                per_column[col] += 1
                row_ok = False
        if row_ok:
            good += 1
    text = "rows: %d\n" % len(rows)
    text += "valid: %d\n" % good
    text += "invalid: %d\n" % (len(rows) - good)
    for spec in schema:
        if per_column[spec["name"]]:
            text += "  %s: %d\n" % (spec["name"], per_column[spec["name"]])
    return text
