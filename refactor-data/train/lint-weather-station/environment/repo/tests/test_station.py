"""Behavioural tests for station.py (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from station import (  # noqa: E402
    ObservationError,
    celsius_to_fahrenheit,
    daily_summary,
    dew_point,
    format_report,
    is_frost_risk,
    load_observations,
    parse_observation,
    readings_of,
    stations_in,
    strongest_gust,
    to_kmh,
    wind_direction_label,
)

RAW = [
    "# header comment",
    "abq|temp|6|-1.5",
    "ABQ|temp|14|8.5",
    "ABQ|humidity|6|80",
    "ABQ|rain|10|1.25",
    "ABQ|rain|11|0.5",
    "ABQ|wind_speed|12|5.0",
    "ABQ|wind_speed|15|9.0",
    "",
    "ZRH|temp|9|3.0",
    "ZRH|temp|15|5.0",
    "ZRH|bogus|9|3.0",
    "ZRH|temp|xx|3.0",
]


def test_parse_observation_normalises_station():
    obs = parse_observation(" lhr|pressure|7|1013.2 ")
    assert obs == {"station": "LHR", "kind": "pressure", "hour": 7, "value": 1013.2}


def test_parse_rejects_wrong_field_count():
    with pytest.raises(ObservationError, match="expected 4 fields, got 3"):
        parse_observation("A|temp|3")


def test_parse_rejects_unknown_kind():
    with pytest.raises(ObservationError, match="unknown kind"):
        parse_observation("A|snow|3|1")


def test_parse_rejects_bad_number():
    with pytest.raises(ObservationError, match="bad number"):
        parse_observation("A|temp|3|warm")


def test_parse_rejects_hour_out_of_range():
    with pytest.raises(ObservationError, match="hour out of range: 24"):
        parse_observation("A|temp|24|1")


def test_observation_error_is_value_error():
    assert issubclass(ObservationError, ValueError)


def test_load_collects_skipped_lines():
    skipped = []
    obs = load_observations(RAW, skipped)
    assert len(obs) == 9
    assert skipped == ["ZRH|bogus|9|3.0", "ZRH|temp|xx|3.0"]


def test_load_without_skip_list():
    assert len(load_observations(["X|temp|1|2"])) == 1
    assert len(load_observations(["Y|temp|1|2", "bad"])) == 1


def test_stations_in_sorted():
    assert stations_in(load_observations(RAW, [])) == ["ABQ", "ZRH"]


def test_readings_of_filters():
    obs = load_observations(RAW, [])
    assert readings_of(obs, "temp") == [-1.5, 8.5, 3.0, 5.0]
    assert readings_of(obs, "temp", "ZRH") == [3.0, 5.0]
    assert readings_of(obs, "pressure") == []


def test_unit_conversions():
    assert celsius_to_fahrenheit(100) == 212.0
    assert celsius_to_fahrenheit(-40) == -40.0
    assert to_kmh(10) == 36.0


@pytest.mark.parametrize("deg,label", [(0, "N"), (44, "NE"), (180, "S"), (350, "N"), (-90, "W")])
def test_wind_direction_label(deg, label):
    assert wind_direction_label(deg) == label


def test_dew_point():
    assert dew_point(20.0, 50.0) == 9.3
    assert dew_point(10.0, 100.0) == 10.0


def test_strongest_gust():
    obs = load_observations(RAW, [])
    assert strongest_gust(obs, "ABQ") == 32.4
    assert strongest_gust(obs, "ZRH") is None


def test_daily_summary_full():
    obs = load_observations(RAW, [])
    s = daily_summary(obs, "ABQ")
    assert s["min_temp"] == -1.5
    assert s["max_temp"] == 8.5
    assert s["mean_temp"] == 3.5
    assert s["rain_total"] == 1.8
    assert s["gust_kmh"] == 32.4
    assert s["dew_point"] == 0.4


def test_daily_summary_without_humidity():
    s = daily_summary(load_observations(RAW, []), "ZRH")
    assert "dew_point" not in s
    assert s["rain_total"] == 0


def test_daily_summary_requires_temperatures():
    with pytest.raises(ObservationError, match="no temperature readings for station"):
        daily_summary([], "ABQ")


def test_frost_risk():
    assert is_frost_risk({"min_temp": -0.5}, wet=True) is True
    assert is_frost_risk({"min_temp": -0.5}) is False
    assert is_frost_risk({"min_temp": -3.0}) is True
    assert is_frost_risk({"min_temp": 1.0}, wet=True) is False


def test_format_report_sorted_and_aligned():
    obs = load_observations(RAW, [])
    text = format_report([daily_summary(obs, "ZRH"), daily_summary(obs, "ABQ")])
    assert text.splitlines() == [
        "ABQ      -1.5    8.5   1.8mm",
        "ZRH       3.0    5.0   0.0mm",
    ]
