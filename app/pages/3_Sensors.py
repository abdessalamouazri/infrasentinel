"""Health of the IoT sensors, and the raw data of one sensor."""
import streamlit as st

from app import common

r = common.page_setup("Sensors")
health = r.cleaned.health

st.subheader("Health")
st.dataframe(health[["status", "received_pct", "battery_last", "rssi_mean", "frozen_readings", "last_message"]],
             use_container_width=True)
if not r.maintenance.empty:
    st.warning("Maintenance needed: " + ", ".join(f"{t.sensor_id} ({t.task})" for t in r.maintenance.itertuples()))

st.subheader("Clean readings")
sensor = st.selectbox("Sensor", health.index)
unit = r.data.sensors.set_index("sensor_id").loc[sensor, "unit"]
st.line_chart(r.cleaned.clean[sensor], y_label=unit)
counts = r.cleaned.flags[sensor].value_counts()
st.caption(" · ".join(f"{k}: {v}" for k, v in counts.items()))
