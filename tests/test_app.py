"""Every page of the dashboard runs without error (Streamlit AppTest, no browser)."""
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app"
PAGES = ["Home.py", "pages/1_Incidents.py", "pages/2_Plan.py", "pages/3_Sensors.py",
         "pages/4_Bridge.py", "pages/5_Model.py"]


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("day", [date(2026, 4, 30), date(2026, 3, 11)])   # full period, and before any leak
def test_page_runs(page, day, result):
    at = AppTest.from_file(str(APP / page), default_timeout=120)
    at.session_state["day"] = day
    at.run()
    assert not at.exception, at.exception


def test_home_lists_the_burst_first(result):
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=120).run()
    texts = " ".join(m.value for m in at.markdown)
    assert "I01" in texts and "critical" in texts
