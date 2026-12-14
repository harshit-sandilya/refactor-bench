"""Parse card-portal CSV exports into expense rows."""

import re

import ledger_model

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DMY_DATE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
FIELD_COUNT = 5


class RowError(ValueError):
    """Raised when a CSV row cannot be turned into an expense."""


def is_data_line(line: str) -> bool:
    """Return False for blank lines, comments and the header row."""
    if not line or line.startswith("#"):
        return False
    return not line.lower().startswith("date,")


def normalize_date(text: str) -> str:
    """Return an ISO date for 'YYYY-MM-DD' or 'DD/MM/YYYY' input."""
    if ISO_DATE.match(text):
        return text
    if DMY_DATE.match(text):
        day, month, year = text.split("/")
        return "%s-%s-%s" % (year, month, day)
    raise RowError("bad date: %s" % text)


def parse_amount(text: str) -> float:
    """Parse '$1_200', '(12.00)' or '-5' style amounts into a float."""
    cleaned = text.replace("$", "").replace("_", "")
    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        negative, cleaned = True, cleaned[1:-1]
    if cleaned.startswith("-"):
        negative, cleaned = not negative, cleaned[1:]
    try:
        amount = float(cleaned)
    except ValueError:
        raise RowError("bad amount: %s" % text) from None
    return -amount if negative else amount


def parse_row(line: str) -> dict:
    """Parse one data line into keyword arguments for ``make_entry``."""
    parts = [part.strip() for part in line.split(",", FIELD_COUNT - 1)]
    if len(parts) < 3:
        raise RowError("expected at least 3 fields")
    parts += [""] * (FIELD_COUNT - len(parts))
    day_text, category, amount_text, currency, description = parts
    day = normalize_date(day_text)
    amount = parse_amount(amount_text)
    currency = currency or "USD"
    if not ledger_model.is_supported_currency(currency):
        raise RowError("unsupported currency: %s" % currency)
    return {
        "day": day,
        "category": category,
        "amount": amount,
        "description": description,
        "currency": currency,
    }


def parse_csv(text: str) -> tuple[list[dict], list[tuple[int, str]]]:
    """Parse CSV text into (rows, errors) where errors carry line numbers."""
    rows: list[dict] = []
    errors: list[tuple[int, str]] = []
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not is_data_line(line):
            continue
        try:
            rows.append(parse_row(line))
        except RowError as exc:
            errors.append((line_no, str(exc)))
    return rows, errors
