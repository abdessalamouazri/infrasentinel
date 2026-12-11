"""Where the data comes from (Repository pattern).

The agent only asks the repository for tables. Today they come from CSV files;
tomorrow a BattLeDIM or LoRaWAN repository can return the same tables and
nothing else in the code changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

REQUIRED = {
    "nodes": {"node_id", "lat", "lon", "elevation_m", "type"},
    "pipes": {"pipe_id", "from_node", "to_node", "length_m", "diameter_mm", "material", "age_years"},
    "sensors": {"sensor_id", "type", "unit", "location_id", "lat", "lon", "valid_min", "valid_max"},
    "readings_raw": {"timestamp", "sensor_id", "value", "battery_pct", "rssi_dbm"},
}


class DataError(RuntimeError):
    """A user-facing data problem (missing file, corrupt CSV, empty window)."""


@dataclass
class RawData:
    nodes: pd.DataFrame
    pipes: pd.DataFrame
    sensors: pd.DataFrame
    readings: pd.DataFrame          # long format: timestamp, sensor_id, value, battery_pct, rssi_dbm
    events: pd.DataFrame | None     # answer key (only for simulated data)


class CsvRepository:
    """Reads the tables written by notebook 1 (data/*.csv)."""

    def __init__(self, folder: str | Path = "data"):
        self.folder = Path(folder)

    def _read(self, name: str, **kwargs) -> pd.DataFrame:
        path = self.folder / f"{name}.csv"
        if not path.exists():
            raise DataError(f"{path} not found: run `make data` or `infra_monitoring.ipynb` first")
        try:
            frame = pd.read_csv(path, **kwargs)
        except (pd.errors.ParserError, ValueError, UnicodeDecodeError) as exc:
            raise DataError(f"cannot read {path}: {exc}") from exc
        missing = REQUIRED.get(name, set()) - set(frame.columns)
        if missing:
            raise DataError(f"{path} is missing columns: {', '.join(sorted(missing))}")
        if frame.empty:
            raise DataError(f"{path} is empty")
        return frame

    def load(self, until: pd.Timestamp | None = None) -> RawData:
        readings = self._read("readings_raw", parse_dates=["timestamp"])
        if until is not None:
            readings = readings[readings["timestamp"] <= until]
            if readings.empty:
                raise DataError(f"no readings before {until}: choose a later replay date")
        events_path = self.folder / "events.csv"
        events = pd.read_csv(events_path, parse_dates=["start", "end"]) if events_path.exists() else None
        return RawData(
            nodes=self._read("nodes"),
            pipes=self._read("pipes"),
            sensors=self._read("sensors"),
            readings=readings,
            events=events,
        )
