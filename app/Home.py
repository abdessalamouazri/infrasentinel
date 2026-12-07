"""InfraSentinel dashboard — overview page.  Run:  streamlit run app/Home.py"""
import common  # noqa: F401  (must come first: sets the page and the import path)
import maps
import streamlit as st

r = common.page_setup("Overview")
inc, health = r.incidents, r.cleaned.health

c1, c2, c3, c4 = st.columns(4)
c1.metric("Incidents", len(inc))
c2.metric("Critical / high", int(inc["level"].isin(["critical", "high"]).sum()) if len(inc) else 0)
c3.metric("Sensors OK", f"{(health['status'] == 'ok').sum()} / {len(health)}")
c4.metric("Jobs next week", len(r.plan))

st.subheader("Incidents, most dangerous first")
if inc.empty:
    st.success("No incident: the network behaves normally.")
for i in inc.itertuples():
    st.markdown(f"{common.LEVEL_ICON[i.level]} **{i.incident_id}** · {i.kind} since "
                f"{i.start:%d %b %H:%M} · pipe **{i.main_pipe}** · risk **{i.risk}** ({i.level}) → *{i.action}*")

st.subheader("Map")
m = maps.base_map(r)
maps.add_sensors(m, r)
maps.add_incidents(m, r)
maps.show(m)
st.caption("Pipes: yellow → red = preventive risk. Dots: sensors (green ok, orange/red problem). "
           "Big circles: suspected pipes, coloured by risk level. Blue markers: hospital, schools, market.")
