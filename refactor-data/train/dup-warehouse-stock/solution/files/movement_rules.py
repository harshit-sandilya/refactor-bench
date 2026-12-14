"""Shared rules deciding which journal movements apply and by how much."""

# Sign each kind applies to its quantity. Only adjust may carry its own sign.
_SIGNS = {"receipt": 1, "transfer_in": 1, "issue": -1, "transfer_out": -1}


def norm_warehouse(name):
    """Return the canonical (stripped, lower-case) warehouse name."""
    return name.strip().lower()


def signed_delta(kind, raw_qty):
    """Return the stock change of one movement, or None if it does not apply."""
    try:
        qty = int(raw_qty)
    except (TypeError, ValueError):
        return None
    if kind == "adjust":
        return qty or None
    if kind not in _SIGNS or qty <= 0:
        return None
    return _SIGNS[kind] * qty


def _first_sighting(seen, movement_id):
    """Record the id; True when it had not been seen before."""
    before = len(seen)
    seen.add(movement_id)
    return len(seen) > before


def _applies(mv, warehouse):
    if mv.get("sku") is None or mv.get("warehouse") is None:
        return False
    return norm_warehouse(mv["warehouse"]) == norm_warehouse(warehouse)


def applied_movements(movements, warehouse):
    """Yield (movement, SKU, delta) for every movement that changes stock.

    Voided movements are skipped without claiming their id; any later
    movement reusing an already-claimed id is a duplicate and skipped.
    """
    seen = set()
    for mv in movements:
        if mv.get("voided") is True or not _first_sighting(seen, mv.get("id")):
            continue
        if not _applies(mv, warehouse):
            continue
        delta = signed_delta(mv.get("kind", ""), mv["qty"])
        if delta is not None:
            yield mv, mv["sku"].strip().upper(), delta
