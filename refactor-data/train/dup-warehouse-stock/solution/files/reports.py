"""Printable movement journals and daily summaries for one warehouse.

Movements follow the same rules as levels.py: voided, duplicate-id,
unknown-kind or unparseable movements are ignored.
"""

from movement_rules import applied_movements, norm_warehouse


def movement_report(movements, warehouse):
    """Return one line per applied movement with the SKU's running balance."""
    balances = {}
    lines = ["Journal", "warehouse: %s" % norm_warehouse(warehouse)]
    for mv, sku, delta in applied_movements(movements, warehouse):
        balances[sku] = balances.get(sku, 0) + delta
        lines.append(
            "%s %-8s %-12s %+5d -> %d"
            % (mv.get("date", "?"), sku, mv.get("kind", ""), delta, balances[sku])
        )
    return "\n".join(lines) + "\n"


def _daily_totals(movements, warehouse):
    totals = {}
    for mv, _, delta in applied_movements(movements, warehouse):
        day = totals.setdefault(mv.get("date", "?"), [0, 0])
        day[0 if delta > 0 else 1] += abs(delta)
    return totals


def daily_net(movements, warehouse):
    """Return [(date, units_in, units_out)] sorted by date."""
    totals = _daily_totals(movements, warehouse)
    return sorted((day, ins, outs) for day, (ins, outs) in totals.items())
