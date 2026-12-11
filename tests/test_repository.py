"""The repository gives actionable errors instead of tracebacks."""
from pathlib import Path

import pandas as pd
import pytest

from infrasentinel import CsvRepository
from infrasentinel.repository import DataError


def test_missing_folder_is_a_data_error(tmp_path):
    with pytest.raises(DataError, match="not found"):
        CsvRepository(tmp_path).load()


def test_missing_columns_is_a_data_error(tmp_path):
    for name in ["nodes", "pipes", "sensors"]:
        (tmp_path / f"{name}.csv").write_text("wrong,columns\n1,2\n", encoding="utf-8")
    (tmp_path / "readings_raw.csv").write_text(
        "timestamp,sensor_id,value,battery_pct,rssi_dbm\n2026-03-01T00:00:00,S01,1,90,-80\n",
        encoding="utf-8")
    with pytest.raises(DataError, match="missing columns"):
        CsvRepository(tmp_path).load()


def test_empty_window_is_a_data_error(tmp_path):
    repo = CsvRepository(Path(__file__).resolve().parents[1] / "data")
    with pytest.raises(DataError, match="no readings before"):
        repo.load(pd.Timestamp("2020-01-01"))
