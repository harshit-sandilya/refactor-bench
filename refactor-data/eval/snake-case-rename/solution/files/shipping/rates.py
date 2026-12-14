"""Price shipments by destination zone and billable weight."""

import math

from shipping import parcels

BASE_FEE = 4.5
PER_KG_RATE = 1.2
DIM_DIVISOR = 5000
OVERSIZE_SURCHARGE = 15.0
EXPRESS_MULTIPLIER = 1.75


class ZoneTable:
    """Lookup table of zone multipliers and remote-area flags."""

    def __init__(self) -> None:
        self.multipliers = {"A": 1.0, "B": 1.3, "C": 1.8, "D": 2.4}
        self.remote_zones = {"D"}

    def multiplier_for(self, zone: str) -> float:
        """Return the price multiplier for a zone code."""
        code = zone.strip().upper()
        if code not in self.multipliers:
            raise KeyError(f"unknown zone: {zone!r}")
        return self.multipliers[code]

    def is_remote(self, zone: str) -> bool:
        """Return True when the zone carries a remote-area surcharge."""
        return zone.strip().upper() in self.remote_zones


def dim_weight(parcel: parcels.ParcelSpec) -> float:
    """Return the volumetric weight in kg for a parcel."""
    return parcel.volume_cm3() / DIM_DIVISOR


def billable_weight(parcel: parcels.ParcelSpec) -> float:
    """Return max(actual, volumetric) weight rounded up to 0.5 kg."""
    heavier = max(parcel.weight, dim_weight(parcel))
    return math.ceil(heavier * 2) / 2


def parcel_cost(parcel: parcels.ParcelSpec, zone: str) -> float:
    """Return the cost of a single parcel before express handling."""
    multiplier = ZoneTable().multiplier_for(zone)
    cost = (BASE_FEE + billable_weight(parcel) * PER_KG_RATE) * multiplier
    if parcel.is_oversize():
        cost += OVERSIZE_SURCHARGE
    return cost


def quote_shipment(
    parcel_list: list[parcels.ParcelSpec], zone: str, express: bool = False
) -> float:
    """Return the total price for a shipment of parcels to one zone."""
    if not parcel_list:
        raise ValueError("a shipment needs at least one parcel")
    total_cost = 0.0
    for parcel in parcel_list:
        total_cost += parcel_cost(parcel, zone)
    if express:
        total_cost *= EXPRESS_MULTIPLIER
    return round(total_cost, 2)
