"""One card per incident: why the agent raised it, where, and what to do."""
import altair as alt
import pandas as pd
import streamlit as st

from app import common

r = common.page_setup("Incidents")
if r.incidents.empty:
    st.success("No incident so far.")
    st.stop()

choice = st.selectbox("Incident", r.incidents["incident_id"],
                      format_func=lambda i: f"{i} · " + r.incidents.set_index("incident_id").loc[i, "kind"])
inc = r.incidents.set_index("incident_id").loc[choice]

a, b, c, d, e = st.columns(5)
a.metric("Level", f"{common.LEVEL_ICON[inc['level']]} {inc['level']}")
b.metric("Risk", inc["risk"])
c.metric("Likelihood", inc["likelihood"])
d.metric("Consequence", inc["consequence"])
ml_score = inc.get("ml_score")
e.metric("ML score", f"{ml_score:.1f}" if pd.notna(ml_score) else "n/a")
st.info(f"**Action:** {inc['action']} · leak ≈ {inc['leak_m3h']} m³/h · sensors: {inc['sensors']}")
if pd.notna(ml_score):
    st.caption("ML score is the Isolation Forest confirmation (z-like); it supports, but does not replace, the statistical alarm.")

st.subheader("Where? Top 3 candidate pipes")
cand = r.candidates[r.candidates["incident_id"] == choice][["rank", "pipe_id", "confidence_pct"]]
st.dataframe(cand, hide_index=True, use_container_width=True)

st.subheader("Why? Suspicion score of the sensors that reacted")
top = inc["sensors"].split(",")[:3]
window = r.scores["fast"].loc[inc["start"] - pd.Timedelta("2D"):inc["end"] + pd.Timedelta("2D"), top]
long = window.reset_index().melt("timestamp", var_name="sensor", value_name="suspicion")
line = alt.Chart(long).mark_line().encode(x="timestamp:T", y="suspicion:Q", color="sensor:N")
rule = alt.Chart(pd.DataFrame({"y": [5]})).mark_rule(color="red", strokeDash=[4, 4]).encode(y="y:Q")
st.altair_chart(line + rule, use_container_width=True)
st.caption("Red dashed line = alarm level (z = 5). A slow leak is seen by the night watch, not by this curve.")
