"""Order report exporters used by the nightly sales pipeline."""

REQUIRED_FIELDS = ("order_id", "customer", "product")
EXCLUDED_STATUSES = frozenset({"cancelled", "void"})
MAX_DISCOUNT = 0.5
CSV_HEADER = "order_id,customer,product,quantity,amount"
MARKDOWN_HEADER = (
    "| Order | Customer | Product | Qty | Amount |\n|---|---|---|---:|---:|"
)


def has_required_fields(order: dict) -> bool:
    """Return True when every identifying field is present and not None."""
    return all(order.get(field) is not None for field in REQUIRED_FIELDS)


def is_excluded_status(order: dict) -> bool:
    """Return True for cancelled or voided orders."""
    status = order.get("status", "open").strip().lower()
    return status in EXCLUDED_STATUSES


def parse_quantity_and_price(order: dict) -> tuple[int, float] | None:
    """Parse quantity and unit price, or return None if they are invalid."""
    try:
        qty = int(order["quantity"])
        price = float(order["unit_price"])
    except (KeyError, TypeError, ValueError):
        return None
    if qty <= 0 or price < 0:
        return None
    return qty, price


def matches_region(order: dict, region: str | None) -> bool:
    """Return True when no region filter is set or the order's region matches."""
    if region is None:
        return True
    return order.get("region", "").strip().upper() == region.strip().upper()


def effective_discount(order: dict) -> float:
    """Return the order discount, treating out-of-range values as zero."""
    discount = order.get("discount") or 0
    if discount < 0 or discount > MAX_DISCOUNT:
        return 0
    return discount


def billable_line(order: dict, region: str | None) -> dict | None:
    """Validate one order and return its billable line, or None to skip it."""
    if not has_required_fields(order) or is_excluded_status(order):
        return None
    parsed = parse_quantity_and_price(order)
    if parsed is None or not matches_region(order, region):
        return None
    qty, price = parsed
    amount = round(qty * price * (1 - effective_discount(order)), 2)
    return {
        "order_id": order["order_id"],
        "customer": order["customer"],
        "product": order["product"],
        "quantity": qty,
        "amount": amount,
    }


def billable_lines(orders: list[dict], region: str | None = None) -> list[dict]:
    """Return the validated billable lines for ``orders`` in input order."""
    lines = (billable_line(order, region) for order in orders)
    return [line for line in lines if line is not None]


def format_money(amount: float) -> str:
    """Format an amount as dollars with thousands separators."""
    return "${:,.2f}".format(amount)


def grand_total(lines: list[dict]) -> float:
    """Return the rounded sum of the line amounts."""
    return round(sum(line["amount"] for line in lines), 2)


def accumulate(lines: list[dict], key: str) -> dict[str, list]:
    """Group lines by ``key`` into {name: [units, amount]} preserving order."""
    groups: dict[str, list] = {}
    for line in lines:
        bucket = groups.setdefault(line[key], [0, 0.0])
        bucket[0] += line["quantity"]
        bucket[1] = round(bucket[1] + line["amount"], 2)
    return groups


def export_orders_csv(orders: list[dict], region: str | None = None) -> str:
    """Render billable orders as CSV text with a trailing TOTAL row."""
    lines = billable_lines(orders, region)
    rows = [CSV_HEADER]
    rows.extend(
        "%s,%s,%s,%d,%.2f" % (
            line["order_id"], line["customer"], line["product"],
            line["quantity"], line["amount"],
        )
        for line in lines
    )
    rows.append("TOTAL,,,,%.2f" % grand_total(lines))
    return "\n".join(rows) + "\n"


def export_orders_markdown(
    orders: list[dict], region: str | None = None
) -> str:
    """Render billable orders as a Markdown table with money formatting."""
    lines = billable_lines(orders, region)
    rows = [MARKDOWN_HEADER]
    rows.extend(
        "| %s | %s | %s | %d | %s |" % (
            line["order_id"], line["customer"], line["product"],
            line["quantity"], format_money(line["amount"]),
        )
        for line in lines
    )
    rows.append("| **Total** | | | | %s |" % format_money(grand_total(lines)))
    return "\n".join(rows) + "\n"


def customer_totals(
    orders: list[dict], region: str | None = None
) -> list[tuple[str, float]]:
    """Return [(customer, total_amount)] sorted by amount desc, then name."""
    groups = accumulate(billable_lines(orders, region), "customer")
    result = [(name, amount) for name, (_, amount) in groups.items()]
    return sorted(result, key=lambda pair: (-pair[1], pair[0]))


def product_totals(
    orders: list[dict], region: str | None = None
) -> list[tuple[str, int, float]]:
    """Return [(product, units, total_amount)] sorted by amount desc, then name."""
    groups = accumulate(billable_lines(orders, region), "product")
    result = [(name, units, amount) for name, (units, amount) in groups.items()]
    return sorted(result, key=lambda row: (-row[2], row[0]))
