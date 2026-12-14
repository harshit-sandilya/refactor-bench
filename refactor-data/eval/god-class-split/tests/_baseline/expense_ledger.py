"""Expense ledger used by the finance team to import and audit card spend."""

import json
import os
import re
from datetime import date


RATES_TO_USD = {"USD": 1.0, "EUR": 1.1, "GBP": 1.25, "JPY": 0.0067}
DEFAULT_CATEGORIES = ["meals", "travel", "lodging", "software", "office"]
FORMAT_VERSION = 2


def legacy_amount(text):
    # Old importer kept for reference; superseded by ExpenseLedger.import_csv.
    return float(text.replace("$", ""))


class ExpenseLedger:
    """Imports, validates, persists and reports on expense entries."""

    def __init__(self, allowed_categories=None, limits=None):
        self.allowed_categories = list(allowed_categories or DEFAULT_CATEGORIES)
        self.limits = dict(limits or {})
        self.entries = []
        self.errors = []

    def add(self, day, category, amount, description="", currency="USD"):
        currency = currency.strip().upper()
        if currency not in RATES_TO_USD:
            raise ValueError("unsupported currency: %s" % currency)
        entry = {
            "date": day,
            "category": category.strip().lower(),
            "amount": round(float(amount), 2),
            "currency": currency,
            "usd": round(float(amount) * RATES_TO_USD[currency], 2),
            "description": description.strip(),
        }
        self.entries.append(entry)
        return entry

    def import_csv(self, text):
        imported = 0
        line_no = 0
        for raw in text.splitlines():
            line_no += 1
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.lower().startswith("date,"):
                continue
            parts = [p.strip() for p in line.split(",", 4)]
            if len(parts) < 3:
                self.errors.append((line_no, "expected at least 3 fields"))
                continue
            day_text, category, amount_text = parts[0], parts[1], parts[2]
            currency = parts[3] if len(parts) > 3 and parts[3] else "USD"
            description = parts[4] if len(parts) > 4 else ""
            if re.match(r"^\d{4}-\d{2}-\d{2}$", day_text):
                day = day_text
            elif re.match(r"^\d{2}/\d{2}/\d{4}$", day_text):
                dd, mm, yyyy = day_text.split("/")
                day = "%s-%s-%s" % (yyyy, mm, dd)
            else:
                self.errors.append((line_no, "bad date: %s" % day_text))
                continue
            negative = False
            cleaned = amount_text.replace("$", "").replace("_", "")
            if cleaned.startswith("(") and cleaned.endswith(")"):
                negative = True
                cleaned = cleaned[1:-1]
            if cleaned.startswith("-"):
                negative = not negative
                cleaned = cleaned[1:]
            try:
                amount = float(cleaned)
            except ValueError:
                self.errors.append((line_no, "bad amount: %s" % amount_text))
                continue
            if negative:
                amount = -amount
            if currency.upper() not in RATES_TO_USD:
                self.errors.append((line_no, "unsupported currency: %s" % currency))
                continue
            self.add(day, category, amount, description, currency)
            imported += 1
        return imported

    def validate(self, as_of):
        problems = []
        seen_keys = []
        for i in range(len(self.entries)):
            entry = self.entries[i]
            key = (entry["date"], entry["category"], entry["usd"], entry["description"])
            if key in seen_keys:
                continue
            for j in range(i + 1, len(self.entries)):
                other = self.entries[j]
                other_key = (other["date"], other["category"], other["usd"], other["description"])
                if key == other_key:
                    problems.append("duplicate: %s %s %.2f" % (entry["date"], entry["category"], entry["usd"]))
                    seen_keys.append(key)
                    break
        for entry in self.entries:
            try:
                parsed = date.fromisoformat(entry["date"])
            except ValueError:
                problems.append("invalid date: %s" % entry["date"])
                continue
            if parsed > date.fromisoformat(as_of):
                problems.append("future date: %s" % entry["date"])
            if entry["category"] not in self.allowed_categories:
                problems.append("unknown category: %s" % entry["category"])
            elif entry["category"] in self.limits and entry["usd"] > self.limits[entry["category"]]:
                problems.append("over limit: %s %.2f > %.2f" % (entry["category"], entry["usd"], self.limits[entry["category"]]))
            if entry["usd"] == 0:
                problems.append("zero amount: %s %s" % (entry["date"], entry["category"]))
        return problems

    def save(self, path):
        payload = {"version": FORMAT_VERSION, "categories": self.allowed_categories, "limits": self.limits, "entries": []}
        for entry in self.entries:
            payload["entries"].append(dict(entry))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
        return len(self.entries)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        version = payload.get("version", 1)
        if version > FORMAT_VERSION:
            raise ValueError("unsupported ledger version: %s" % version)
        ledger = cls(payload.get("categories"), payload.get("limits"))
        for item in payload.get("entries", []):
            if version == 1:
                amount = float(str(item["amount"]).replace("$", ""))
                currency = item.get("currency", "USD")
                ledger.add(item["date"], item["category"], amount, item.get("description", ""), currency)
            else:
                ledger.entries.append(dict(item))
        return ledger

    def monthly_totals(self):
        months = []
        totals = {}
        for entry in self.entries:
            month = entry["date"][:7]
            if month not in months:
                months.append(month)
                months.sort()
                totals[month] = 0.0
            totals[month] = round(totals[month] + entry["usd"], 2)
        result = {}
        for month in months:
            result[month] = totals[month]
        return result

    def category_report(self):
        by_category = {}
        for entry in self.entries:
            if entry["category"] not in by_category:
                by_category[entry["category"]] = [0, 0.0]
            by_category[entry["category"]][0] += 1
            by_category[entry["category"]][1] = round(by_category[entry["category"]][1] + entry["usd"], 2)
        grand = 0.0
        report = "%-10s %5s %10s\n" % ("category", "count", "usd")
        for category in sorted(by_category):
            count, total = by_category[category]
            grand = round(grand + total, 2)
            report += "%-10s %5d %10.2f\n" % (category, count, total)
        report += "%-10s %5d %10.2f\n" % ("TOTAL", len(self.entries), grand)
        return report

    def top_expenses(self, n=3):
        ranked = []
        for entry in self.entries:
            ranked.append(entry)
            ranked.sort(key=lambda e: (-e["usd"], e["date"]))
        return ranked[:n]
        unused_marker = len(ranked)
