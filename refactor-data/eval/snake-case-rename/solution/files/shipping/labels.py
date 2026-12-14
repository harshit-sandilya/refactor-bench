"""Render shipping labels and the end-of-day manifest summary."""

import hashlib

from shipping import parcels, rates

CARRIER_NAME = "NORTHWIND FREIGHT"


class LabelLine:
    """One printable line of a shipping label."""

    def __init__(self, key: str, value: str) -> None:
        self.key = key
        self.value = value

    def render_text(self) -> str:
        """Return the line as 'KEY: value'."""
        return f"{self.key.upper()}: {self.value}"


def tracking_code(parcel_id: str, zone: str) -> str:
    """Return a deterministic 10-character tracking code."""
    digest = hashlib.sha1(f"{parcel_id}|{zone.upper()}".encode()).hexdigest()
    return "NW" + digest[:8].upper()


def format_address(address: dict) -> str:
    """Join the non-empty address parts with ', '."""
    parts = [address.get(key) for key in ("name", "street", "city", "postcode")]
    return ", ".join(part for part in parts if part)


def build_label(
    parcel: parcels.ParcelSpec, zone: str, address: dict
) -> list[str]:
    """Return the label lines for a single parcel."""
    lines = [
        LabelLine("carrier", CARRIER_NAME),
        LabelLine("tracking", tracking_code(parcel.parcel_id, zone)),
        LabelLine("ship to", format_address(address)),
        LabelLine("weight", f"{rates.billable_weight(parcel):.1f} kg"),
    ]
    if rates.ZoneTable().is_remote(zone):
        lines.append(LabelLine("handling", "REMOTE AREA"))
    if parcel.is_oversize():
        lines.append(LabelLine("handling", "OVERSIZE"))
    return [line.render_text() for line in lines]


def manifest_summary(shipments: list[tuple[str, str]]) -> dict:
    """Summarise (manifest_line, zone) pairs into totals per zone."""
    by_zone: dict = {}
    for raw_line, zone in shipments:
        parcel = parcels.parse_parcel_line(raw_line)
        code = zone.strip().upper()
        entry = by_zone.setdefault(code, {"parcels": 0, "weight": 0.0})
        entry["parcels"] += 1
        weight = rates.billable_weight(parcel)
        entry["weight"] = round(entry["weight"] + weight, 1)
        entry["cost"] = round(
            entry.get("cost", 0.0) + rates.parcel_cost(parcel, zone), 2
        )
    return dict(sorted(by_zone.items()))
