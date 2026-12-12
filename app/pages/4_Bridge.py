"""Bridge monitoring: thermal compensation, cracks, settlement and jobs."""
from __future__ import annotations

import altair as alt
import folium
import streamlit as st
import streamlit.components.v1 as components

from app import common

r = common.page_setup("Bridge")
bridge = r.bridge

if bridge is None:
    st.warning("Bridge data not found. Run `python scripts/generate_bridge_data.py`.")
    st.stop()

inc = bridge.incidents
alarms = bridge.alarms
c1, c2, c3, c4 = st.columns(4)
c1.metric("Damage incidents", len(inc))
c2.metric("First alarm", inc["first_alarm"].min().strftime("%d %b %H:%M") if len(inc) else "none")
c3.metric("Critical jobs", int((bridge.jobs["level"] == "critical").sum()) if len(bridge.jobs) else 0)
c4.metric("Sensors", len(bridge.sensors))

st.subheader("Risk timeline")
if bridge.timeline.empty:
    st.info("No bridge incident.")
else:
    timeline = bridge.timeline.copy()
    timeline["risk"] = timeline["risk"].astype(float)
    chart = alt.Chart(timeline).mark_line(point=True).encode(
        x=alt.X("when:T", title="date"),
        y=alt.Y("risk:Q", title="risk", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("incident_id:N", title="incident"),
        tooltip=["incident_id", "component", "when", "risk", "level", "likelihood", "consequence"],
    )
    st.altair_chart(chart, use_container_width=True)

st.subheader("Map")
sensors = bridge.sensors
center = [sensors["lat"].mean(), sensors["lon"].mean()]
m = folium.Map(location=center, zoom_start=18)
for row in sensors.itertuples():
    alarmed = row.sensor_id in set(alarms.index)
    folium.CircleMarker(
        [row.lat, row.lon], radius=7, color="red" if alarmed else "green", fill=True,
        fill_opacity=0.9, tooltip=f"{row.sensor_id} ({row.type}, {row.component})" + (" — ALARM" if alarmed else ""),
    ).add_to(m)
for incident in inc.itertuples():
    folium.Marker(
        [sensors["lat"].mean() - 0.00012, sensors["lon"].min() + (incident.x_m / 90) * (sensors["lon"].max() - sensors["lon"].min())],
        popup=f"<b>{incident.incident_id}</b> {incident.component}<br>sensors: {incident.sensors}",
        icon=folium.Icon(color="red" if incident.incident_id in set(bridge.jobs["source"]) else "orange", icon="warning-sign"),
    ).add_to(m)
components.html(m.get_root().render(), height=420)

st.subheader("Events and alarms")
st.dataframe(
    alarms.reset_index()[["sensor_id", "type", "component", "detector", "first_alarm"]],
    hide_index=True, use_container_width=True,
)
if len(bridge.jobs):
    st.subheader("Bridge jobs")
    st.dataframe(
        bridge.jobs[["source", "created", "level", "risk", "deadline", "job"]],
        hide_index=True, use_container_width=True,
    )
st.caption("Expected values are learned per sensor by linear regression on deck temperature; "
           "the daily thermal cycle is removed before the z-score.")
