"""Stock levels derived from a warehouse movement journal.

A movement is a dict such as::

    {"id": "M1", "sku": "bolt-6", "kind": "receipt", "qty": "40",
     "warehouse": "north", "date": "2024-03-01", "voided": False}

Kinds: receipt and transfer_in add stock, issue and transfer_out remove it,
adjust carries its own sign. Voided, duplicate-id, unknown-kind or
unparseable movements are ignored.
"""

from movement_rules import applied_movements


def on_hand(movements, warehouse):
    """Return {SKU: quantity on hand} for one warehouse, SKUs in first-seen order."""
    levels = {}
    for _, sku, delta in applied_movements(movements, warehouse):
        levels[sku] = levels.get(sku, 0) + delta
    return levels


def reorder_list(movements, warehouse, min_levels=None):
    """Return [(SKU, on_hand, shortfall)] below their minimum, worst first."""
    levels = on_hand(movements, warehouse)
    shortages = [
        (sku, levels.get(sku, 0), minimum - levels.get(sku, 0))
        for sku, minimum in (min_levels or {}).items()
        if levels.get(sku, 0) < minimum
    ]
    return sorted(shortages, key=lambda s: (-s[2], s[0]))
