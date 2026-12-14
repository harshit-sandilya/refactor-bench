"""Stock levels derived from a warehouse movement journal.

A movement is a dict such as::

    {"id": "M1", "sku": "bolt-6", "kind": "receipt", "qty": "40",
     "warehouse": "north", "date": "2024-03-01", "voided": False}

Kinds: receipt and transfer_in add stock, issue and transfer_out remove it,
adjust carries its own sign. Voided, duplicate-id, unknown-kind or
unparseable movements are ignored.
"""

import json
import os


def on_hand(movements, warehouse):
    """Return {SKU: quantity on hand} for one warehouse, SKUs in first-seen order."""
    seen = []
    levels = {}
    for mv in movements:
        if mv.get("voided") == True:
            continue
        if mv.get("id") in seen:
            continue
        seen.append(mv.get("id"))
        if mv.get("sku") == None or mv.get("warehouse") == None:
            continue
        if mv["warehouse"].strip().lower() != warehouse.strip().lower():
            continue
        try:
            qty = int(mv["qty"])
        except:
            continue
        kind = mv.get("kind", "")
        if kind == "receipt" or kind == "transfer_in":
            if qty <= 0:
                continue
            delta = qty
        elif kind == "issue" or kind == "transfer_out":
            if qty <= 0:
                continue
            delta = -qty
        elif kind == "adjust":
            if qty == 0:
                continue
            delta = qty
        else:
            continue
        sku = mv["sku"].strip().upper()
        levels[sku] = levels.get(sku, 0) + delta
    return levels


def reorder_list(movements, warehouse, min_levels={}):
    """Return [(SKU, on_hand, shortfall)] below their minimum, worst first."""
    seen = []
    skus = []
    qtys = []
    for mv in movements:
        if mv.get("voided") == True:
            continue
        if mv.get("id") in seen:
            continue
        seen.append(mv.get("id"))
        if mv.get("sku") == None or mv.get("warehouse") == None:
            continue
        if mv["warehouse"].strip().lower() != warehouse.strip().lower():
            continue
        try:
            qty = int(mv["qty"])
        except:
            continue
        kind = mv.get("kind", "")
        if kind == "receipt" or kind == "transfer_in":
            if qty <= 0:
                continue
            delta = qty
        elif kind == "issue" or kind == "transfer_out":
            if qty <= 0:
                continue
            delta = -qty
        elif kind == "adjust":
            if qty == 0:
                continue
            delta = qty
        else:
            continue
        sku = mv["sku"].strip().upper()
        if sku not in skus:
            skus.append(sku)
            qtys.append(0)
        qtys[skus.index(sku)] += delta
    shortages = []
    for sku, minimum in min_levels.items():
        have = qtys[skus.index(sku)] if sku in skus else 0
        if have < minimum:
            shortages.append((sku, have, minimum - have))
    shortages.sort(key=lambda s: (-s[2], s[0]))
    return shortages
