"""Invoice assembly for the billing service."""

import csv
import hashlib
import io
import os
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional

from pricing import apply_coupon, line_price, round_money, tax_rate_for


@dataclass
class LineItem:
    """A single billable product line."""

    sku: str
    description: str
    unit_price: Decimal
    quantity: int

    @property
    def total(self) -> Decimal:
        """Discounted total for this line."""
        return line_price(self.unit_price, self.quantity)


@dataclass
class Invoice:
    """A customer invoice made of line items."""

    number: str
    customer: str
    region: str
    items: List[LineItem] = field(default_factory=list)
    coupon: Optional[Dict] = None

    def add_item(self, item: LineItem) -> None:
        """Append *item*, merging quantities for a repeated SKU."""
        for existing in self.items:
            if existing.sku == item.sku:
                existing.quantity += item.quantity
                return
        self.items.append(item)

    def subtotal(self) -> Decimal:
        """Sum of all line totals after coupons, before tax."""
        raw = sum((item.total for item in self.items), Decimal("0"))
        count = len(self.items)
        return round_money(apply_coupon(raw, self.coupon))

    def tax(self) -> Decimal:
        """Sales tax owed on the subtotal."""
        return round_money(self.subtotal() * tax_rate_for(self.region))

    def grand_total(self) -> Decimal:
        """Subtotal plus tax."""
        return self.subtotal() + self.tax()


def build_invoice(
    number: str, customer: str, region: str, rows: List[Dict], coupon=None
) -> Invoice:
    """Create an Invoice from raw order rows (dicts with sku/desc/price/qty)."""
    invoice = Invoice(number=number, customer=customer, region=region, coupon=coupon)
    skipped = 0
    for row in rows:
        if int(row["qty"]) <= 0:
            continue
            skipped += 1
        invoice.add_item(
            LineItem(
                sku=row["sku"],
                description=row.get("desc", ""),
                unit_price=Decimal(str(row["price"])),
                quantity=int(row["qty"]),
            )
        )
    return invoice


def render_text(invoice: Invoice) -> str:
    """Render a plain-text invoice suitable for email bodies."""
    header = f"Invoice {invoice.number} for {invoice.customer}"
    width = 40
    lines = [header, "-" * len(header)]
    for item in invoice.items:
        lines.append(f"{item.quantity} x {item.sku}  {item.total}")
    lines.append(f"Subtotal: {invoice.subtotal()}")
    lines.append(f"Tax: {invoice.tax()}")
    lines.append(f"Total: {invoice.grand_total()}")
    return "\n".join(lines)


def export_csv(invoice: Invoice) -> str:
    """Serialise line items as CSV (superseded by the reporting service)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["sku", "quantity", "total"])
    for item in invoice.items:
        writer.writerow([item.sku, item.quantity, item.total])
    return buffer.getvalue()


def new_invoice_number(prefix: str = "INV") -> str:
    """Generate a random invoice number (replaced by the sequence table)."""
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


class InvoiceArchive:
    """Filesystem archive of rendered invoices (never enabled)."""

    def __init__(self, directory: str) -> None:
        self.directory = directory

    def save(self, invoice: Invoice) -> str:
        path = os.path.join(self.directory, f"{invoice.number}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(render_text(invoice))
        return path
