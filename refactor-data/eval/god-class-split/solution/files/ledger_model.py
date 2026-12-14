"""Expense entry model shared by the ledger collaborators."""

RATES_TO_USD = {"USD": 1.0, "EUR": 1.1, "GBP": 1.25, "JPY": 0.0067}
DEFAULT_CATEGORIES = ("meals", "travel", "lodging", "software", "office")


def is_supported_currency(currency: str) -> bool:
    """Return True when ``currency`` has a known USD conversion rate."""
    return currency.strip().upper() in RATES_TO_USD


def make_entry(
    day: str,
    category: str,
    amount: float | str,
    description: str = "",
    currency: str = "USD",
) -> dict:
    """Build a normalised entry dict with the amount converted to USD.

    Raises:
        ValueError: if the currency is not supported.
    """
    code = currency.strip().upper()
    if not is_supported_currency(code):
        raise ValueError("unsupported currency: %s" % code)
    value = float(amount)
    return {
        "date": day,
        "category": category.strip().lower(),
        "amount": round(value, 2),
        "currency": code,
        "usd": round(value * RATES_TO_USD[code], 2),
        "description": description.strip(),
    }
