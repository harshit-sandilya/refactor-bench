"""Audit rules for expense entries."""

import collections
from datetime import date


def duplicate_key(entry: dict) -> tuple:
    """Return the fields that make two entries duplicates of each other."""
    return (
        entry["date"], entry["category"], entry["usd"], entry["description"]
    )


def duplicate_problems(entries: list[dict]) -> list[str]:
    """Report each duplicated entry once, in order of first appearance."""
    keys = [duplicate_key(entry) for entry in entries]
    counts = collections.Counter(keys)
    return [
        "duplicate: %s %s %.2f" % key[:3]
        for key in dict.fromkeys(keys)
        if counts[key] > 1
    ]


class LedgerValidator:
    """Checks entries against date, category, limit and amount rules."""

    def __init__(
        self, allowed_categories: list[str], limits: dict[str, float]
    ) -> None:
        self.allowed_categories = set(allowed_categories)
        self.limits = limits

    def validate(self, entries: list[dict], as_of: str) -> list[str]:
        """Return all problems: duplicates first, then per-entry issues."""
        cutoff = date.fromisoformat(as_of)
        problems = duplicate_problems(entries)
        for entry in entries:
            problems.extend(self.entry_problems(entry, cutoff))
        return problems

    def entry_problems(self, entry: dict, cutoff: date) -> list[str]:
        """Return the problems found in a single entry."""
        try:
            parsed = date.fromisoformat(entry["date"])
        except ValueError:
            return ["invalid date: %s" % entry["date"]]
        problems = []
        if parsed > cutoff:
            problems.append("future date: %s" % entry["date"])
        problems.extend(self.category_problems(entry))
        if entry["usd"] == 0:
            problems.append(
                "zero amount: %s %s" % (entry["date"], entry["category"])
            )
        return problems

    def category_problems(self, entry: dict) -> list[str]:
        """Check the category is allowed and the amount within its limit."""
        category = entry["category"]
        if category not in self.allowed_categories:
            return ["unknown category: %s" % category]
        limit = self.limits.get(category)
        if limit is not None and entry["usd"] > limit:
            return [
                "over limit: %s %.2f > %.2f" % (category, entry["usd"], limit)
            ]
        return []
