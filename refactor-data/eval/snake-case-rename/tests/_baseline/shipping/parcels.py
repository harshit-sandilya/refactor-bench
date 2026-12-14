"""Parse warehouse manifest lines into parcel specifications."""

import os

maxWeightKg = 70.0
defaultSeparator = ";"


class parcelSpec:
    """A single parcel: identifier, weight in kg and dimensions in cm."""

    def __init__(
        self, parcel_id: str, weight: float, dims: tuple[int, int, int]
    ) -> None:
        self.parcel_id = parcel_id
        self.weight = weight
        self.dims = dims

    def volumeCm3(self) -> int:
        """Return the parcel volume in cubic centimetres."""
        length, width, height = self.dims
        return length * width * height

    def isOversize(self) -> bool:
        """Return True when any side exceeds 120 cm."""
        return max(self.dims) > 120


def parseDims(text: str) -> tuple[int, int, int]:
    """Parse an 'LxWxH' string into a tuple of three positive integers."""
    parts = text.lower().replace(" ", "").split("x")
    if len(parts) != 3:
        raise ValueError(f"bad dimensions: {text!r}")
    dimValues = tuple(int(part) for part in parts)
    if min(dimValues) <= 0:
        raise ValueError(f"dimensions must be positive: {text!r}")
    return dimValues


def parseWeight(text: str) -> float:
    """Parse a weight like '2.5kg' or '800g' into kilograms."""
    rawText = text.strip().lower()
    if rawText.endswith("kg"):
        weight = float(rawText[:-2])
    elif rawText.endswith("g"):
        weight = float(rawText[:-1]) / 1000
    else:
        weight = float(rawText)
    if weight <= 0 or weight > maxWeightKg:
        raise ValueError(f"weight out of range: {text!r}")
    return weight


def parse_parcel_line(line: str, separator: str = None) -> parcelSpec:
    """Parse 'ID;WEIGHT;LxWxH' into a parcel spec."""
    if separator == None:
        separator = defaultSeparator
    fields = [field.strip() for field in line.split(separator)]
    if len(fields) != 3 or not fields[0]:
        raise ValueError(f"malformed manifest line: {line!r}")
    return parcelSpec(fields[0], parseWeight(fields[1]), parseDims(fields[2]))
