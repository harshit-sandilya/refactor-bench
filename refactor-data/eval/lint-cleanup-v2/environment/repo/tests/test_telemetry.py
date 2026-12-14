"""Behavioural tests for telemetry.py.

These tests check observable behaviour only and must stay green whether
or not the lint violations are present. The suite is read-only.
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from telemetry import (  # noqa: E402
    Batch,
    Reading,
    TelemetryError,
    apply_transform,
    by_sensor_key,
    calibrated_only,
    flag_outliers,
    group_by_sensor,
    ingest,
    is_valid_sensor_id,
    new_batch,
    parse_reading,
    render_summary,
    summarize,
    to_celsius,
)

PAYLOAD = json.dumps(
    [
        {"sensor": "TMP-001", "value": 215, "unit": "dC"},
        {"sensor": "TMP-002", "value": 19.5},
        {"sensor": "TMP-001", "value": 23000, "unit": "mC", "tags": ["roof"]},
        {"sensor": "HUM-0042", "value": 40, "calibrated": False},
        {"sensor": "TMP-002", "value": 18.5, "unit": "C"},
    ]
)


@pytest.fixture
def readings():
    return ingest(PAYLOAD).readings


@pytest.mark.parametrize(
    "sensor_id,ok",
    [("TMP-001", True), ("HUMI-123456", True), ("T-001", False), ("tmp-001", False), ("TMP-12", False), ("TMP-001x", False)],
)
def test_is_valid_sensor_id(sensor_id, ok):
    assert is_valid_sensor_id(sensor_id) is ok


def test_to_celsius_units_and_rounding():
    assert to_celsius(21.5) == 21.5
    assert to_celsius(215, "dC") == 21.5
    assert to_celsius(23456, "mC") == 23.456
    assert to_celsius("12", "C") == 12.0


def test_to_celsius_unknown_unit_keeps_context():
    with pytest.raises(TelemetryError, match="unsupported unit 'F'") as info:
        to_celsius(70, "F")
    assert isinstance(info.value.__context__, KeyError)


def test_parse_reading_fields():
    reading = parse_reading({"sensor": "TMP-001", "value": 230, "unit": "dC", "tags": ("a", "b")})
    assert reading == Reading("TMP-001", 23.0, True, ["a", "b"])


def test_parse_reading_invalid_sensor():
    with pytest.raises(TelemetryError, match="invalid sensor id ''"):
        parse_reading({"value": 1})


def test_parse_reading_missing_value_keeps_context():
    with pytest.raises(TelemetryError, match="bad value for TMP-001") as info:
        parse_reading({"sensor": "TMP-001"})
    assert isinstance(info.value.__context__, KeyError)


def test_parse_reading_non_numeric_value():
    with pytest.raises(TelemetryError, match="bad value for TMP-001"):
        parse_reading({"sensor": "TMP-001", "value": "warm"})


@pytest.mark.parametrize("flag", [1, "yes", None])
def test_parse_reading_calibrated_must_be_bool(flag):
    with pytest.raises(TelemetryError, match="calibrated flag must be a bool"):
        parse_reading({"sensor": "TMP-001", "value": 1, "calibrated": flag})


def test_new_batch_uses_current_time_each_call():
    before = datetime.now(timezone.utc)
    batch = new_batch("lab")
    assert isinstance(batch, Batch)
    assert batch.source == "lab"
    assert batch.readings == []
    assert batch.created_at.tzinfo is not None
    assert abs(batch.created_at - before) < timedelta(seconds=5)


def test_new_batch_explicit_timestamp():
    stamp = datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert new_batch("lab", stamp).created_at == stamp


def test_ingest(readings):
    batch = ingest(PAYLOAD, source="site-7")
    assert batch.source == "site-7"
    assert [r.value for r in readings] == [21.5, 19.5, 23.0, 40.0, 18.5]
    assert readings[2].tags == ["roof"]


def test_ingest_rejects_bad_json():
    with pytest.raises(TelemetryError, match="payload is not valid JSON") as info:
        ingest("{not json")
    assert isinstance(info.value.__context__, json.JSONDecodeError)


def test_ingest_rejects_non_array():
    with pytest.raises(TelemetryError, match="payload must be a JSON array"):
        ingest('{"sensor": "TMP-001"}')


def test_calibrated_only(readings):
    assert [r.sensor_id for r in calibrated_only(readings)] == ["TMP-001", "TMP-002", "TMP-001", "TMP-002"]


def test_flag_outliers_uses_each_limit(readings):
    flagged = flag_outliers(readings, {"warm": 20.0, "hot": 30.0, "cold": -5.0})
    assert flagged["warm"] == ["TMP-001", "TMP-001", "HUM-0042"]
    assert flagged["hot"] == ["HUM-0042"]
    assert len(flagged["cold"]) == 5


def test_by_sensor_key():
    assert by_sensor_key(Reading("ABC-123", 1.0)) == "ABC-123"


def test_group_by_sensor_is_stable(readings):
    groups = group_by_sensor(readings)
    assert list(groups) == ["HUM-0042", "TMP-001", "TMP-002"]
    assert groups["TMP-001"] == [21.5, 23.0]
    assert groups["TMP-002"] == [19.5, 18.5]


def test_summarize_excludes_uncalibrated(readings):
    summary = summarize(readings)
    assert set(summary) == {"TMP-001", "TMP-002"}
    assert summary["TMP-001"] == {"min": 21.5, "max": 23.0, "mean": 22.25}
    assert summary["TMP-002"]["mean"] == 19.0


def test_apply_transform(readings):
    assert apply_transform(readings[:2]) == [21.5, 19.5]
    assert apply_transform(readings[:2], lambda v: v * 9 / 5 + 32) == [70.7, 67.1]


def test_render_summary(readings):
    text = render_summary(summarize(readings))
    lines = text.splitlines()
    assert lines[0] == "sensor        min      max     mean"
    assert lines[1] == "TMP-001      21.50    23.00    22.25"
    assert lines[2] == "TMP-002      18.50    19.50    19.00"
