"""Step 1: clean the raw LoRaWAN messages (same recipe as notebook 2)."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from infrasentinel.config import Settings


@dataclass
class CleanResult:
    clean: pd.DataFrame        # wide: one column per sensor, one row per 15 min
    flags: pd.DataFrame        # ok / filled / missing / frozen
    health: pd.DataFrame       # one row per sensor, with a status


def _remove_impossible(readings: pd.DataFrame, sensors: pd.DataFrame) -> pd.DataFrame:
    limits = readings.merge(sensors[["sensor_id", "valid_min", "valid_max"]], on="sensor_id", how="left")
    bad = (limits["value"] < limits["valid_min"]) | (limits["value"] > limits["valid_max"])
    return readings[~bad.to_numpy()]


def _frozen(wide: pd.DataFrame, window: int) -> pd.DataFrame:
    """True where a sensor sent exactly the same value for a whole window."""
    flat_end = wide.rolling(window, min_periods=8).std() < 1e-6
    frozen = flat_end.copy()
    for k in range(1, window):
        frozen |= flat_end.shift(-k, fill_value=False)
    return frozen & wide.notna()


def _hole_length(column: pd.Series) -> pd.Series:
    missing = column.isna()
    hole_id = (missing != missing.shift()).cumsum()
    return missing.groupby(hole_id).transform("sum").where(missing, 0)


def _health(readings, flags, grid, sensors) -> pd.DataFrame:
    h = (readings.sort_values("timestamp").groupby("sensor_id")
         .agg(messages=("value", "size"), last_message=("timestamp", "max"),
              battery_last=("battery_pct", "last"), rssi_mean=("rssi_dbm", "mean")))
    h = h.reindex(sensors["sensor_id"])
    h["received_pct"] = (100 * h["messages"] / len(grid)).round(1)
    h["rssi_mean"] = h["rssi_mean"].round(1)
    h["frozen_readings"] = (flags == "frozen").sum()
    h["status"] = np.select(
        [h["last_message"].isna() | (h["last_message"] < grid[-1] - pd.Timedelta("1D")),
         h["battery_last"] < 20, h["frozen_readings"] > 0, h["rssi_mean"] < -110],
        ["silent (dead?)", "low battery", "was frozen", "weak signal"], default="ok")
    return h


def clean_readings(readings: pd.DataFrame, sensors: pd.DataFrame, cfg: Settings) -> CleanResult:
    r = readings.drop_duplicates()
    r = _remove_impossible(r, sensors).copy()
    r["timestamp"] = r["timestamp"].dt.round(cfg.step)

    grid = pd.date_range(r["timestamp"].min().normalize(), r["timestamp"].max(), freq=cfg.step, name="timestamp")
    wide = (r.pivot_table(index="timestamp", columns="sensor_id", values="value", aggfunc="mean")
            .reindex(index=grid, columns=sensors["sensor_id"]))

    frozen = _frozen(wide, cfg.frozen_window)
    flags = pd.DataFrame("ok", index=grid, columns=wide.columns)
    flags[wide.isna()] = "missing"
    flags[frozen] = "frozen"
    wide = wide.mask(frozen)

    holes = wide.apply(_hole_length)
    short = (holes >= 1) & (holes <= cfg.max_gap)
    clean = wide.where(~short, wide.interpolate(method="time", limit_area="inside"))
    flags[short & clean.notna()] = "filled"

    return CleanResult(clean, flags, _health(r, flags, grid, sensors))
