"""Shared fixtures: the agent runs once for the whole test session (about 10 s)."""
from pathlib import Path

import pytest

from infrasentinel import CsvRepository, run_agent

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="session")
def result():
    if not (DATA / "readings_raw.csv").exists():
        pytest.skip("data/readings_raw.csv missing: run infra_monitoring.ipynb first")
    return run_agent(CsvRepository(DATA))
