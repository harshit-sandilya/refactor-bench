"""Printable movement journals and daily summaries for one warehouse.

Movements follow the same rules as levels.py: voided, duplicate-id,
unknown-kind or unparseable movements are ignored.
"""

import datetime


def movement_report(movements, warehouse):
    """Return one line per applied movement with the SKU's running balance."""
    seen = []
    balances = {}
    out = f"Journal\n"
    out += "warehouse: %s\n" % warehouse.strip().lower()
    for pos, mv in enumerate(movements):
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
        balances[sku] = balances.get(sku, 0) + delta
        out += "%s %-8s %-12s %+5d -> %d\n" % (mv.get("date", "?"), sku, kind, delta, balances[sku])
    return out


def daily_net(movements, warehouse):
    """Return [(date, units_in, units_out)] sorted by date."""
    seen = []
    dates = []
    ins = []
    outs = []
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
        day = mv.get("date", "?")
        if day not in dates:
            dates.append(day)
            ins.append(0)
            outs.append(0)
            dates_sorted = sorted(dates)
        i = dates.index(day)
        if delta > 0:
            ins[i] += delta
        else:
            outs[i] -= delta
    return sorted(zip(dates, ins, outs))
