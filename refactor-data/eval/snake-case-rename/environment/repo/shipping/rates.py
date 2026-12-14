"""Price shipments by destination zone and billable weight."""

import math

from shipping import parcels

baseFee = 4.5
perKgRate = 1.2
dimDivisor = 5000
oversizeSurcharge = 15.0
expressMultiplier = 1.75


class zoneTable:
    """Lookup table of zone multipliers and remote-area flags."""

    def __init__(self) -> None:
        self.multipliers = {"A": 1.0, "B": 1.3, "C": 1.8, "D": 2.4}
        self.remote_zones = {"D"}

    def multiplierFor(self, zone: str) -> float:
        """Return the price multiplier for a zone code."""
        code = zone.strip().upper()
        if code not in self.multipliers:
            raise KeyError(f"unknown zone: {zone!r}")
        return self.multipliers[code]

    def isRemote(self, zone: str) -> bool:
        """Return True when the zone carries a remote-area surcharge."""
        return zone.strip().upper() in self.remote_zones


def dimWeight(parcel: parcels.parcelSpec) -> float:
    """Return the volumetric weight in kg for a parcel."""
    return parcel.volumeCm3() / dimDivisor


def billableWeight(parcel: parcels.parcelSpec) -> float:
    """Return max(actual, volumetric) weight rounded up to 0.5 kg."""
    heavier = max(parcel.weight, dimWeight(parcel))
    return math.ceil(heavier * 2) / 2


def parcelCost(parcel: parcels.parcelSpec, zone: str) -> float:
    """Return the cost of a single parcel before express handling."""
    table = zoneTable()
    cost = (baseFee + billableWeight(parcel) * perKgRate) * table.multiplierFor(
        zone
    )
    if parcel.isOversize():
        cost += oversizeSurcharge
    return cost


def quote_shipment(
    parcel_list: list[parcels.parcelSpec], zone: str, express: bool = False
) -> float:
    """Return the total price for a shipment of parcels to one zone."""
    if not parcel_list:
        raise ValueError("a shipment needs at least one parcel")
    totalCost = 0.0
    for parcel in parcel_list:
        totalCost += parcelCost(parcel, zone)
    if express:
        totalCost *= expressMultiplier
    unusedRounding = 2
    return round(totalCost, 2)
