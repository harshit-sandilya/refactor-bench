"""Read-only reports over expense entries."""

REPORT_HEADER = "%-10s %5s %10s" % ("category", "count", "usd")
REPORT_ROW = "%-10s %5d %10.2f"


def usd_by_month(entries: list[dict]) -> dict[str, float]:
    """Sum USD amounts per 'YYYY-MM' month in first-seen order."""
    totals: dict[str, float] = {}
    for entry in entries:
        month = entry["date"][:7]
        totals[month] = round(totals.get(month, 0.0) + entry["usd"], 2)
    return totals


def monthly_totals(entries: list[dict]) -> dict[str, float]:
    """Return USD totals per month, ordered by month."""
    return dict(sorted(usd_by_month(entries).items()))


def category_stats(entries: list[dict]) -> dict[str, list]:
    """Return {category: [count, usd_total]} for the entries."""
    stats: dict[str, list] = {}
    for entry in entries:
        bucket = stats.setdefault(entry["category"], [0, 0.0])
        bucket[0] += 1
        bucket[1] = round(bucket[1] + entry["usd"], 2)
    return stats


def category_report(entries: list[dict]) -> str:
    """Render a fixed-width per-category table with a TOTAL row."""
    rows = sorted(category_stats(entries).items())
    lines = [REPORT_HEADER]
    grand = 0.0
    for category, (count, total) in rows:
        grand = round(grand + total, 2)
        lines.append(REPORT_ROW % (category, count, total))
    lines.append(REPORT_ROW % ("TOTAL", len(entries), grand))
    return "\n".join(lines) + "\n"


def top_expenses(entries: list[dict], n: int) -> list[dict]:
    """Return the ``n`` largest entries by USD, earliest date first on ties."""
    ranked = sorted(entries, key=lambda entry: (-entry["usd"], entry["date"]))
    return ranked[:n]
