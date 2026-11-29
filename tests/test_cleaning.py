"""Cleaning: small hand-made data, no files needed (unit tests)."""
import pandas as pd

from infrasentinel.cleaning import clean_readings
from infrasentinel.config import Settings

SENSORS = pd.DataFrame({"sensor_id": ["S01"], "type": ["pressure"], "valid_min": [0], "valid_max": [10]})


def make(values, start="2026-03-01 00:00"):
    t = pd.date_range(start, periods=len(values), freq="15min")
    return pd.DataFrame({"timestamp": t, "sensor_id": "S01", "value": values,
                         "battery_pct": 90.0, "rssi_dbm": -95})


def test_impossible_value_is_removed():
    r = clean_readings(make([4.0, 4.1, 9999, 4.2, 4.1]), SENSORS, Settings())
    assert r.clean["S01"].max() < 10
    assert (r.flags["S01"] == "filled").sum() == 1          # the hole left by 9999 is filled


def test_duplicates_are_removed():
    raw = make([4.0, 4.1, 4.2])
    r = clean_readings(pd.concat([raw, raw]), SENSORS, Settings())
    assert len(r.clean) == 3


def test_frozen_sensor_is_flagged():
    values = [4.0 + 0.01 * (i % 3) for i in range(20)] + [5.0] * 20 + [4.0 + 0.01 * (i % 3) for i in range(20)]
    r = clean_readings(make(values), SENSORS, Settings())
    assert (r.flags["S01"] == "frozen").sum() >= 12
    assert r.health.loc["S01", "status"] == "was frozen"
