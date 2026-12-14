"""Expense ledger used by the finance team to import and audit card spend.

ExpenseLedger is a thin facade. The work is done by focused collaborators:
ledger_parsing (CSV import), ledger_validation (audit rules),
ledger_storage (JSON persistence) and ledger_reports (reporting).
"""

import ledger_model
import ledger_parsing
import ledger_reports
import ledger_storage
import ledger_validation


class ExpenseLedger:
    """Imports, validates, persists and reports on expense entries."""

    def __init__(
        self,
        allowed_categories: list[str] | None = None,
        limits: dict[str, float] | None = None,
    ) -> None:
        self.allowed_categories = list(
            allowed_categories or ledger_model.DEFAULT_CATEGORIES
        )
        self.limits = dict(limits or {})
        self.entries: list[dict] = []
        self.errors: list[tuple[int, str]] = []

    def add(
        self,
        day: str,
        category: str,
        amount: float | str,
        description: str = "",
        currency: str = "USD",
    ) -> dict:
        """Append a new entry converted to USD and return it."""
        entry = ledger_model.make_entry(
            day, category, amount, description, currency
        )
        self.entries.append(entry)
        return entry

    def import_csv(self, text: str) -> int:
        """Import CSV text, record row errors and return the import count."""
        rows, errors = ledger_parsing.parse_csv(text)
        self.errors.extend(errors)
        for row in rows:
            self.add(**row)
        return len(rows)

    def validate(self, as_of: str) -> list[str]:
        """Return audit problems for the ledger as of an ISO date."""
        validator = ledger_validation.LedgerValidator(
            self.allowed_categories, self.limits
        )
        return validator.validate(self.entries, as_of)

    def save(self, path: str) -> int:
        """Save the ledger as JSON and return the number of entries."""
        return ledger_storage.save_ledger(
            path, self.allowed_categories, self.limits, self.entries
        )

    @classmethod
    def load(cls, path: str) -> "ExpenseLedger":
        """Load a ledger saved by ``save`` (migrating older formats)."""
        payload = ledger_storage.read_payload(path)
        ledger = cls(payload.get("categories"), payload.get("limits"))
        ledger.entries = ledger_storage.load_entries(payload)
        return ledger

    def monthly_totals(self) -> dict[str, float]:
        """Return USD totals per 'YYYY-MM' month, ordered by month."""
        return ledger_reports.monthly_totals(self.entries)

    def category_report(self) -> str:
        """Return a fixed-width per-category spending table."""
        return ledger_reports.category_report(self.entries)

    def top_expenses(self, n: int = 3) -> list[dict]:
        """Return the ``n`` largest entries by USD amount."""
        return ledger_reports.top_expenses(self.entries, n)
