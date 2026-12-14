"""Render shipping labels and the end-of-day manifest summary."""

import hashlib
import json

from shipping import parcels, rates

carrierName = "NORTHWIND FREIGHT"


class labelLine:
    """One printable line of a shipping label."""

    def __init__(self, key: str, value: str) -> None:
        self.key = key
        self.value = value

    def renderText(self) -> str:
        """Return the line as 'KEY: value'."""
        return f"{self.key.upper()}: {self.value}"


def trackingCode(parcel_id: str, zone: str) -> str:
    """Return a deterministic 10-character tracking code."""
    digest = hashlib.sha1(f"{parcel_id}|{zone.upper()}".encode()).hexdigest()
    return "NW" + digest[:8].upper()


def formatAddress(address: dict) -> str:
    """Join the non-empty address parts with ', '."""
    parts = [address.get(key) for key in ("name", "street", "city", "postcode")]
    return ", ".join(part for part in parts if part != None and part != "")


def build_label(
    parcel: parcels.parcelSpec, zone: str, address: dict
) -> list[str]:
    """Return the label lines for a single parcel."""
    lines = [
        labelLine("carrier", carrierName),
        labelLine("tracking", trackingCode(parcel.parcel_id, zone)),
        labelLine("ship to", formatAddress(address)),
        labelLine("weight", f"{rates.billableWeight(parcel):.1f} kg"),
    ]
    if rates.zoneTable().isRemote(zone):
        lines.append(labelLine("handling", "REMOTE AREA"))
    if parcel.isOversize():
        lines.append(labelLine("handling", "OVERSIZE"))
    return [line.renderText() for line in lines]


def manifest_summary(shipments: list[tuple[str, str]]) -> dict:
    """Summarise (manifest_line, zone) pairs into totals per zone."""
    byZone: dict = {}
    for rawLine, zone in shipments:
        parcel = parcels.parse_parcel_line(rawLine)
        code = zone.strip().upper()
        entry = byZone.setdefault(code, {"parcels": 0, "weight": 0.0})
        entry["parcels"] += 1
        weight = rates.billableWeight(parcel)
        entry["weight"] = round(entry["weight"] + weight, 1)
        entry["cost"] = round(
            entry.get("cost", 0.0) + rates.parcelCost(parcel, zone), 2
        )
    return dict(sorted(byZone.items()))
