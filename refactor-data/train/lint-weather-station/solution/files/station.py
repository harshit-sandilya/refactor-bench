"""Aggregate raw weather-station observations into per-station day summaries.

Input lines look like ``STATION|kind|hour|value`` (one observation each).
"""

import math
import statistics
from typing import Dict, List, Optional

COMPASS_POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
VALID_KINDS = ("temp", "humidity", "wind_speed", "wind_dir", "pressure", "rain")
FROST_LIMIT_C = 0.0


class ObservationError(ValueError):
    """Raised when a raw observation line cannot be decoded."""


def parse_observation(line: str) -> Dict:
    """Decode one ``STATION|kind|hour|value`` line into a dict."""
    parts = line.strip().split("|")
    if len(parts) != 4:
        raise ObservationError(f"expected 4 fields, got {len(parts)}")
    station, kind, hour, raw_value = parts
    if kind not in VALID_KINDS:
        raise ObservationError(f"unknown kind {kind!r}")
    try:
        value = float(raw_value)
        hour_num = int(hour)
    except ValueError as err:
        raise ObservationError(f"bad number in {line.strip()!r}") from err
    if not 0 <= hour_num <= 23:
        raise ObservationError(f"hour out of range: {hour_num}")
    return {
        "station": station.strip().upper(),
        "kind": kind,
        "hour": hour_num,
        "value": value,
    }


def load_observations(
    lines: List[str], skipped: Optional[List[str]] = None
) -> List[Dict]:
    """Parse many lines; malformed ones are appended to *skipped*."""
    if skipped is None:
        skipped = []
    good = []
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            good.append(parse_observation(line))
        except ObservationError:
            skipped.append(line.strip())
    return good


def stations_in(observations: List[Dict]) -> List[str]:
    """Return the distinct station codes, sorted."""
    return sorted({obs["station"] for obs in observations})


def readings_of(observations: List[Dict], kind: str, station=None) -> List[float]:
    """Return the values of one kind, optionally for a single station."""
    values = []
    for obs in observations:
        if obs["kind"] != kind:
            continue
        if station is not None and obs["station"] != station:
            continue
        values.append(obs["value"])
    return values


def celsius_to_fahrenheit(celsius: float) -> float:
    """Convert degrees Celsius to Fahrenheit, one decimal place."""
    return round(celsius * 9 / 5 + 32, 1)


def to_kmh(metres_per_second: float) -> float:
    """Convert metres per second to kilometres per hour, one decimal place."""
    return round(metres_per_second * 3.6, 1)


def wind_direction_label(degrees: float) -> str:
    """Map a bearing in degrees to the nearest 8-point compass label."""
    sector = int(((degrees % 360) + 22.5) // 45) % 8
    return COMPASS_POINTS[sector]


def dew_point(temp_c: float, humidity: float) -> float:
    """Magnus-formula dew point in degrees Celsius, one decimal place."""
    a, b = 17.62, 243.12
    gamma = math.log(humidity / 100.0) + a * temp_c / (b + temp_c)
    return round(b * gamma / (a - gamma), 1)


def strongest_gust(observations: List[Dict], station: str):
    """Return the highest wind speed in km/h for *station*, or None."""
    speeds = readings_of(observations, "wind_speed", station)
    if not speeds:
        return None
    return to_kmh(max(speeds))


def daily_summary(observations: List[Dict], station: str) -> Dict:
    """Summarise one station's day of observations."""
    temps = readings_of(observations, "temp", station)
    if len(temps) == 0:
        raise ObservationError("no temperature readings for station")
    rain = readings_of(observations, "rain", station)
    humidity = readings_of(observations, "humidity", station)
    summary = {
        "station": station,
        "min_temp": min(temps),
        "max_temp": max(temps),
        "mean_temp": round(statistics.mean(temps), 2),
        "rain_total": round(sum(rain), 1),
        "gust_kmh": strongest_gust(observations, station),
    }
    if humidity:
        summary["dew_point"] = dew_point(
            summary["mean_temp"], statistics.mean(humidity)
        )
    return summary


def is_frost_risk(summary: Dict, wet: bool = False) -> bool:
    """Frost is likely when it got below freezing and the ground is wet."""
    if summary["min_temp"] <= FROST_LIMIT_C and wet:
        return True
    return summary["min_temp"] <= FROST_LIMIT_C - 2.0


def format_report(summaries: List[Dict]) -> str:
    """Render summaries as aligned text, one station per line."""
    rows = []
    for item in sorted(summaries, key=lambda s: s["station"]):
        rows.append(
            f"{item['station']:<6} {item['min_temp']:>6.1f} {item['max_temp']:>6.1f} "
            f"{item['rain_total']:>5.1f}mm"
        )
    return "\n".join(rows)
