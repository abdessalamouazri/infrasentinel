"""Where the data comes from (Repository pattern).

The agent only asks the repository for tables. Today they come from CSV files;
tomorrow a BattLeDIM or LoRaWAN repository can return the same tables
and nothing else in the code changes.
"""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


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
        path = self.folder / name
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run infra_monitoring.ipynb first")
        return pd.read_csv(path, **kwargs)

    def load(self, until: pd.Timestamp | None = None) -> RawData:
        readings = self._read("readings_raw.csv", parse_dates=["timestamp"])
        if until is not None:
            readings = readings[readings["timestamp"] <= until]
        events_path = self.folder / "events.csv"
        events = pd.read_csv(events_path, parse_dates=["start", "end"]) if events_path.exists() else None
        return RawData(
            nodes=self._read("nodes.csv"),
            pipes=self._read("pipes.csv"),
            sensors=self._read("sensors.csv"),
            readings=readings,
            events=events,
        )
