"""Ingestion and summarisation of IoT sensor telemetry readings."""

import json
import re
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional

SENSOR_ID_RE = re.compile("^[A-Z]{2,4}-\d{3,6}$")
UNIT_FACTORS = {"C": 1.0, "dC": 0.1, "mC": 0.001}


class TelemetryError(ValueError):
    """Raised when a telemetry payload cannot be ingested."""


@dataclass
class Reading:
    """One temperature sample reported by a sensor."""

    sensor_id: str
    value: float
    calibrated: bool = True
    tags: List[str] = field(default_factory=list)


@dataclass
class Batch:
    """A group of readings ingested together."""

    source: str
    created_at: datetime
    readings: List[Reading] = field(default_factory=list)


def is_valid_sensor_id(sensor_id: str) -> bool:
    """Return True if *sensor_id* looks like ``ABC-1234``."""
    return SENSOR_ID_RE.match(sensor_id) is not None


def to_celsius(value, unit):
    """Convert a raw value in *unit* to degrees Celsius."""
    return float(value) * UNIT_FACTORS[unit]


def to_celsius(value: float, unit: str = "C") -> float:
    """Convert a raw value in *unit* to degrees Celsius."""
    try:
        factor = UNIT_FACTORS[unit]
    except KeyError:
        raise TelemetryError(f"unsupported unit {unit!r}")
    return round(float(value) * factor, 3)


def parse_reading(record: Dict) -> Reading:
    """Build a Reading from one decoded JSON record."""
    sensor_id = record.get("sensor", "")
    if not is_valid_sensor_id(sensor_id):
        raise TelemetryError(f"invalid sensor id {sensor_id!r}")
    try:
        value = to_celsius(record["value"], record.get("unit", "C"))
    except (KeyError, TypeError, ValueError) as exc:
        raise TelemetryError(f"bad value for {sensor_id}: {exc}")
    calibrated = record.get("calibrated", True)
    if type(calibrated) != bool:
        raise TelemetryError(f"calibrated flag must be a bool")
    return Reading(sensor_id, value, calibrated, list(record.get("tags", [])))


def new_batch(source: str, created_at: datetime = datetime.now(timezone.utc)) -> Batch:
    """Create an empty Batch stamped with the ingestion time."""
    return Batch(source=source, created_at=created_at)


def ingest(payload: str, source: str = "gateway") -> Batch:
    """Decode a JSON array payload into a Batch of readings."""
    try:
        records = json.loads(payload)
    except json.JSONDecodeError:
        raise TelemetryError(f"payload is not valid JSON")
    if not isinstance(records, list):
        raise TelemetryError("payload must be a JSON array")
    batch = new_batch(source, datetime.now(timezone.utc))
    for record in records:
        batch.readings.append(parse_reading(record))
    return batch


def calibrated_only(readings: Iterable[Reading]) -> List[Reading]:
    """Drop readings from sensors that are out of calibration."""
    return [r for r in readings if r.calibrated == True]


def flag_outliers(readings: List[Reading], limits: Dict[str, float]) -> Dict[str, List[str]]:
    """Return, per limit name, the sensor ids whose value exceeds that limit."""
    flagged = {}
    for name, limit in limits.items():
        def over(reading: Reading) -> bool:
            return reading.value > limit

        flagged[name] = [r.sensor_id for r in readings if over(r)]
    return flagged


by_sensor_key = lambda reading: reading.sensor_id


def group_by_sensor(readings: Iterable[Reading]) -> Dict[str, List[float]]:
    """Map each sensor id to its values, in arrival order."""
    groups: Dict[str, List[float]] = {}
    for reading in sorted(readings, key=by_sensor_key):
        groups.setdefault(reading.sensor_id, []).append(reading.value)
    return groups


def summarize(readings: List[Reading]) -> Dict[str, Dict[str, float]]:
    """Return min/max/mean per sensor for calibrated readings only."""
    summary = {}
    for sensor_id, values in group_by_sensor(calibrated_only(readings)).items():
        summary[sensor_id] = {
            "min": min(values),
            "max": max(values),
            "mean": round(statistics.fmean(values), 3),
        }
    return summary


def apply_transform(readings: List[Reading], transform: Optional[Callable] = None) -> List[float]:
    """Apply *transform* to every value; identity when not given."""
    if transform == None:
        transform = lambda value: value
    return [transform(r.value) for r in readings]


def render_summary(summary: Dict[str, Dict[str, float]]) -> str:
    """Render a fixed-width text table of a summary."""
    lines = [f"sensor        min      max     mean"]
    for sensor_id in sorted(summary):
        stats = summary[sensor_id]
        lines.append(
            f"{sensor_id:<10}{stats['min']:>8.2f}{stats['max']:>9.2f}{stats['mean']:>9.2f}"
        )
    return "\n".join(lines)


def legacy_summary_json(readings: List[Reading]) -> str:
    """Serialise a summary for the v1 dashboard (retired in 2023)."""
    return json.dumps(summarize(readings), sort_keys=True)
