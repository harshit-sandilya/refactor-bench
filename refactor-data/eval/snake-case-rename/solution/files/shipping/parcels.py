"""Parse warehouse manifest lines into parcel specifications."""

MAX_WEIGHT_KG = 70.0
DEFAULT_SEPARATOR = ";"


class ParcelSpec:
    """A single parcel: identifier, weight in kg and dimensions in cm."""

    def __init__(
        self, parcel_id: str, weight: float, dims: tuple[int, int, int]
    ) -> None:
        self.parcel_id = parcel_id
        self.weight = weight
        self.dims = dims

    def volume_cm3(self) -> int:
        """Return the parcel volume in cubic centimetres."""
        length, width, height = self.dims
        return length * width * height

    def is_oversize(self) -> bool:
        """Return True when any side exceeds 120 cm."""
        return max(self.dims) > 120


def parse_dims(text: str) -> tuple[int, int, int]:
    """Parse an 'LxWxH' string into a tuple of three positive integers."""
    parts = text.lower().replace(" ", "").split("x")
    if len(parts) != 3:
        raise ValueError(f"bad dimensions: {text!r}")
    dim_values = tuple(int(part) for part in parts)
    if min(dim_values) <= 0:
        raise ValueError(f"dimensions must be positive: {text!r}")
    return dim_values


def parse_weight(text: str) -> float:
    """Parse a weight like '2.5kg' or '800g' into kilograms."""
    raw_text = text.strip().lower()
    if raw_text.endswith("kg"):
        weight = float(raw_text[:-2])
    elif raw_text.endswith("g"):
        weight = float(raw_text[:-1]) / 1000
    else:
        weight = float(raw_text)
    if weight <= 0 or weight > MAX_WEIGHT_KG:
        raise ValueError(f"weight out of range: {text!r}")
    return weight


def parse_parcel_line(line: str, separator: str | None = None) -> ParcelSpec:
    """Parse 'ID;WEIGHT;LxWxH' into a parcel spec."""
    if separator is None:
        separator = DEFAULT_SEPARATOR
    fields = [field.strip() for field in line.split(separator)]
    if len(fields) != 3 or not fields[0]:
        raise ValueError(f"malformed manifest line: {line!r}")
    return ParcelSpec(fields[0], parse_weight(fields[1]), parse_dims(fields[2]))
