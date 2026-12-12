"""Machine-learning model card and L2/L3 comparison."""
from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app import common
from infrasentinel.evaluation import false_alarms, grade

r = common.page_setup("ML model")
root = Path(__file__).resolve().parents[2]
meta_path = root / "models" / "MODEL.json"
last_run_path = root / "models" / "LAST_RUN.json"

st.subheader("Isolation Forest — confirmation layer")
st.markdown(
    "The statistical detectors answer *how far from normal* a sensor is. "
    "The Isolation Forest adds a **multivariate** opinion: it learns the shape of normal "
    "15-minute windows on the normal period and flags timestamps that are unusual across "
    "several sensors at once. Its alarms are kept only when they are close to a statistical "
    "alarm, so it cannot invent incidents on its own."
)

if meta_path.exists():
    meta = json.loads(meta_path.read_text())
    st.json({key: meta[key] for key in ["model", "library", "n_estimators", "contamination",
                                        "random_state", "train_end", "n_train_rows", "n_features"]})
else:
    st.warning("Model metadata missing: run `python scripts/train_ml.py`.")

st.subheader("ML suspicion over the two months")
ml = r.scores.get("ml")
if ml is not None:
    chart = alt.Chart(ml.reset_index()).mark_line().encode(
        x=alt.X("timestamp:T", title="date"),
        y=alt.Y("ml:Q", title="ML suspicion (z-like)"),
    )
    rule = alt.Chart(pd.DataFrame({"y": [4.0]})).mark_rule(color="red", strokeDash=[4, 4]).encode(y="y:Q")
    st.altair_chart(chart + rule, use_container_width=True)

st.subheader("L2 (z-score only) vs L3 (z-score + ML confirmation)")
baseline = common.get_result_no_ml(common.st.session_state["day"])
l3 = r
rows = []
for label, result in [("L2 statistical", baseline), ("L3 + ML", l3)]:
    g = grade(result)
    rows.append({
        "version": label,
        "leaks detected": f"{int(g['detected'].sum())}/{len(g)}",
        "rank #1": int((g["rank"] == 1).sum()),
        "false alarms": len(false_alarms(result)),
        "ML alarms": int((result.alarms.get("watch", pd.Series(dtype=str)) == "ml").sum()),
    })
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

if last_run_path.exists():
    st.caption("Last training run: " + last_run_path.read_text().replace("\n", " ")[:400])
