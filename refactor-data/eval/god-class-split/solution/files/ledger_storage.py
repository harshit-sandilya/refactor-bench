"""JSON persistence for expense ledgers, including format migration."""

import json

import ledger_model

FORMAT_VERSION = 2


def save_ledger(
    path: str, categories: list[str], limits: dict, entries: list[dict]
) -> int:
    """Write the ledger to ``path`` as JSON and return the entry count."""
    payload = {
        "version": FORMAT_VERSION,
        "categories": categories,
        "limits": limits,
        "entries": [dict(entry) for entry in entries],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
    return len(entries)


def read_payload(path: str) -> dict:
    """Read a saved ledger payload, rejecting unknown future versions."""
    with open(path, encoding="utf-8") as fh:
        payload = json.load(fh)
    version = payload.get("version", 1)
    if version > FORMAT_VERSION:
        raise ValueError("unsupported ledger version: %s" % version)
    return payload


def migrate_v1_entry(item: dict) -> dict:
    """Convert a version-1 entry (string amounts) into a current entry."""
    amount = float(str(item["amount"]).replace("$", ""))
    return ledger_model.make_entry(
        item["date"],
        item["category"],
        amount,
        item.get("description", ""),
        item.get("currency", "USD"),
    )


def load_entries(payload: dict) -> list[dict]:
    """Return the payload's entries, migrating old formats as needed."""
    items = payload.get("entries", [])
    if payload.get("version", 1) == 1:
        return [migrate_v1_entry(item) for item in items]
    return [dict(item) for item in items]
