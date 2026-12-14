#!/usr/bin/env python
"""Generate the deterministic bridge dataset used by notebook 7 and the app.

The generator is a direct extraction of the simulation cells of
``07_bridge_cracks.ipynb`` (seed 7), so the committed CSVs can be reproduced.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SPAN = 30
COMPONENT_X = {"abutment A": 0, "span 1": 15, "pier 1": 30, "span 2": 45,
               "pier 2": 60, "span 3": 75, "abutment B": 90}
BRIDGE_START = (33.5845, -7.5960)


def bridge_sensors() -> pd.DataFrame:
    sensors = pd.DataFrame([
        ("TMP1", "temperature", "degC", "span 2", 45, -20, 60, None),
        ("SG1", "strain", "ue", "span 1", 15, -1000, 1000, 100),
        ("SG2", "strain", "ue", "span 2", 45, -1000, 1000, 100),
        ("SG3", "strain", "ue", "span 3", 75, -1000, 1000, 100),
        ("SG4", "strain", "ue", "pier 1", 30, -1000, 1000, 100),
        ("SG5", "strain", "ue", "pier 2", 60, -1000, 1000, 100),
        ("CR1", "crack", "mm", "span 2", 48, 0, 5, 0.15),
        ("CR2", "crack", "mm", "pier 2", 60, 0, 5, 0.15),
        ("TL1", "tilt", "mrad", "pier 1", 30, -5, 5, 0.5),
        ("TL2", "tilt", "mrad", "pier 2", 60, -5, 5, 0.5),
        ("ACC1", "frequency", "Hz", "span 2", 42, 0.5, 20, 0.16),
    ], columns=["sensor_id", "type", "unit", "component", "x_m",
                "valid_min", "valid_max", "allowed_change"])
    m_per_deg_lon = 111_000 * np.cos(np.radians(BRIDGE_START[0]))
    k = sensors.groupby("component").cumcount()
    sensors["y_draw"] = np.where(sensors["component"].str.startswith("pier"), -2.5 - 2.2 * k, 1.5 + 1.8 * k)
    sensors["lat"] = BRIDGE_START[0]
    sensors["lon"] = BRIDGE_START[1] + sensors["x_m"] / m_per_deg_lon
    return sensors


def simulate(sensors: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(7)
    t = pd.date_range("2026-03-01", "2026-04-30 23:30", freq="30min", name="timestamp")
    n = len(t)
    day = (t - t[0]).total_seconds().to_numpy() / 86400
    hour = t.hour.to_numpy() + t.minute.to_numpy() / 60

    weather = (pd.Series(np.repeat(rng.normal(0, 1.5, 61), 48)[:n])
               .rolling(96, min_periods=1, center=True).mean().to_numpy())
    temperature = 15 + 4 * day / 61 + weather + 5 * np.sin(2 * np.pi * (hour - 9) / 24) + rng.normal(0, 0.3, n)
    traffic = np.where((hour >= 7) & (hour < 21), 1.0, 0.3)

    def growth(start: str, end: str, power: float = 1.5) -> np.ndarray:
        x = ((t - pd.Timestamp(start)) / (pd.Timestamp(end) - pd.Timestamp(start))).to_numpy().astype(float)
        return np.clip(x, 0, 1) ** power

    crack = growth("2026-03-20", "2026-04-30")
    settle = (t >= pd.Timestamp("2026-04-08 02:00")).astype(float)
    truck = (t == pd.Timestamp("2026-03-17 14:00")).astype(float)
    d_temp = temperature - 15

    truth = pd.DataFrame({
        "TMP1": temperature,
        "SG1": 120 + 6 * d_temp + traffic * rng.normal(0, 6, n) + 90 * truck,
        "SG2": 135 + 6 * d_temp + traffic * rng.normal(0, 6, n) + 110 * truck + 45 * crack,
        "SG3": 118 + 6 * d_temp + traffic * rng.normal(0, 6, n) + 80 * truck,
        "SG4": -60 - 4 * d_temp + traffic * rng.normal(0, 4, n),
        "SG5": -62 - 4 * d_temp + traffic * rng.normal(0, 4, n) + 30 * settle,
        "CR1": 0.15 - 0.006 * d_temp + rng.normal(0, 0.004, n) + 0.22 * crack,
        "CR2": 0.10 - 0.004 * d_temp + rng.normal(0, 0.004, n) + 0.12 * settle,
        "TL1": 0.05 + 0.01 * d_temp + rng.normal(0, 0.01, n),
        "TL2": -0.03 + 0.01 * d_temp + rng.normal(0, 0.01, n) + 0.25 * settle,
        "ACC1": 3.20 * (1 - 0.003 * d_temp) * (1 - 0.03 * crack) + rng.normal(0, 0.006, n),
    }, index=t)

    raw = truth.copy()
    raw = raw.mask(rng.random(raw.shape) < 0.03)
    for sensor, value in [("SG3", 9999), ("CR1", -1), ("TL1", -999), ("ACC1", 0)]:
        raw.iloc[rng.integers(0, n), raw.columns.get_loc(sensor)] = value

    limits = sensors.set_index("sensor_id")
    clean = raw.copy()
    for sensor in clean.columns:
        bad = (clean[sensor] < limits.loc[sensor, "valid_min"]) | (clean[sensor] > limits.loc[sensor, "valid_max"])
        clean.loc[bad, sensor] = np.nan
    clean = clean.interpolate(method="time", limit=4)

    events = pd.DataFrame([
        ("B1", "crack growth", "span 2", "2026-03-20 00:00", "2026-04-30 23:30", "damage"),
        ("B2", "pier settlement", "pier 2", "2026-04-08 02:00", "2026-04-30 23:30", "damage"),
        ("B3", "heavy truck", "all spans", "2026-03-17 14:00", "2026-03-17 14:30", "not damage"),
    ], columns=["event_id", "type", "component", "start", "end", "kind"])
    return raw, clean, events


def main() -> int:
    DATA.mkdir(exist_ok=True)
    sensors = bridge_sensors()
    raw, clean, events = simulate(sensors)
    sensors.to_csv(DATA / "bridge_sensors.csv", index=False)
    raw.round(4).to_csv(DATA / "bridge_readings_raw.csv")
    clean.round(4).to_csv(DATA / "bridge_readings_clean.csv")
    events.to_csv(DATA / "bridge_events.csv", index=False)
    print(f"wrote bridge data to {DATA}: {len(raw)} timestamps x {len(sensors)} sensors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
