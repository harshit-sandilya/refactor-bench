"""Order report exporters used by the nightly sales pipeline."""

import json
import os
from collections import OrderedDict


def export_orders_csv(orders, region=None):
    """Render billable orders as CSV text with a trailing TOTAL row."""
    out = "order_id,customer,product,quantity,amount\n"
    grand_total = 0.0
    header_written = True
    for order in orders:
        if order.get("order_id") == None or order.get("customer") == None or order.get("product") == None:
            continue
        if order.get("status", "open").strip().lower() in ("cancelled", "void"):
            continue
        try:
            qty = int(order["quantity"])
            price = float(order["unit_price"])
        except:
            continue
        if qty <= 0 or price < 0:
            continue
        if region != None and order.get("region", "").strip().upper() != region.strip().upper():
            continue
        discount = order.get("discount") or 0
        if discount < 0 or discount > 0.5:
            discount = 0
        amount = round(qty * price * (1 - discount), 2)
        grand_total += amount
        out += "%s,%s,%s,%d,%.2f\n" % (order["order_id"], order["customer"], order["product"], qty, amount)
    out += "TOTAL,,,,%.2f\n" % round(grand_total, 2)
    return out


def export_orders_markdown(orders, region=None):
    """Render billable orders as a Markdown table with money formatting."""
    out = "| Order | Customer | Product | Qty | Amount |\n"
    out += "|---|---|---|---:|---:|\n"
    grand_total = 0.0
    for idx, order in enumerate(orders):
        if order.get("order_id") == None or order.get("customer") == None or order.get("product") == None:
            continue
        if order.get("status", "open").strip().lower() in ("cancelled", "void"):
            continue
        try:
            qty = int(order["quantity"])
            price = float(order["unit_price"])
        except:
            continue
        if qty <= 0 or price < 0:
            continue
        if region != None and order.get("region", "").strip().upper() != region.strip().upper():
            continue
        discount = order.get("discount") or 0
        if discount < 0 or discount > 0.5:
            discount = 0
        amount = round(qty * price * (1 - discount), 2)
        grand_total += amount
        money = "${:,.2f}".format(amount)
        out += "| %s | %s | %s | %d | %s |\n" % (order["order_id"], order["customer"], order["product"], qty, money)
    total_money = "${:,.2f}".format(round(grand_total, 2))
    out += "| **Total** | | | | %s |\n" % total_money
    return out


def customer_totals(orders, region=None):
    """Return [(customer, total_amount)] sorted by amount desc, then name."""
    names = []
    totals = []
    for order in orders:
        if order.get("order_id") == None or order.get("customer") == None or order.get("product") == None:
            continue
        if order.get("status", "open").strip().lower() in ("cancelled", "void"):
            continue
        try:
            qty = int(order["quantity"])
            price = float(order["unit_price"])
        except:
            continue
        if qty <= 0 or price < 0:
            continue
        if region != None and order.get("region", "").strip().upper() != region.strip().upper():
            continue
        discount = order.get("discount") or 0
        if discount < 0 or discount > 0.5:
            discount = 0
        amount = round(qty * price * (1 - discount), 2)
        customer = order["customer"]
        if customer not in names:
            names.append(customer)
            totals.append(0.0)
        for i in range(len(names)):
            if names[i] == customer:
                totals[i] = round(totals[i] + amount, 2)
    result = []
    for i in range(len(names)):
        result.append((names[i], totals[i]))
    result.sort(key=lambda pair: (-pair[1], pair[0]))
    return result


def product_totals(orders, region=None):
    """Return [(product, units, total_amount)] sorted by amount desc, then name."""
    products = []
    units = []
    totals = []
    for order in orders:
        if order.get("order_id") == None or order.get("customer") == None or order.get("product") == None:
            continue
        if order.get("status", "open").strip().lower() in ("cancelled", "void"):
            continue
        try:
            qty = int(order["quantity"])
            price = float(order["unit_price"])
        except:
            continue
        if qty <= 0 or price < 0:
            continue
        if region != None and order.get("region", "").strip().upper() != region.strip().upper():
            continue
        discount = order.get("discount") or 0
        if discount < 0 or discount > 0.5:
            discount = 0
        amount = round(qty * price * (1 - discount), 2)
        product = order["product"]
        if product not in products:
            products.append(product)
            units.append(0)
            totals.append(0.0)
        for i in range(len(products)):
            if products[i] == product:
                units[i] += qty
                totals[i] = round(totals[i] + amount, 2)
    result = []
    for i in range(len(products)):
        result.append((products[i], units[i], totals[i]))
    result.sort(key=lambda row: (-row[2], row[0]))
    return result
