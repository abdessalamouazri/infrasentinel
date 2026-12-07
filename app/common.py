"""Shared by every page: the date selector and the cached agent run."""
import sys
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from infrasentinel import CsvRepository, run_agent  # noqa: E402

FIRST_DAY, LAST_DAY = date(2026, 3, 11), date(2026, 4, 30)
LEVEL_ICON = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}


@st.cache_resource(show_spinner="The agent is analysing the sensors…")
def get_result(until: datetime):
    return run_agent(CsvRepository(ROOT / "data"), until=pd.Timestamp(until))


def page_setup(title: str):
    st.set_page_config(page_title=f"InfraSentinel · {title}", page_icon="🛰️", layout="wide")
    st.session_state.setdefault("day", LAST_DAY)
    with st.sidebar:
        st.markdown("## 🛰️ InfraSentinel")
        st.caption("IoT infrastructure monitoring agent")
        day = st.slider("Replay: analyse data up to", FIRST_DAY, LAST_DAY, st.session_state["day"],
                        format="DD MMM YYYY")
        st.session_state["day"] = day
        st.caption("Move the slider to see what the agent knew on that day.")
    st.title(title)
    return get_result(datetime.combine(day, time(23, 45)))
