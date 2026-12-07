"""Emergencies dispatched, and next week's plan for the teams."""
import altair as alt
import common
import maps
import streamlit as st

r = common.page_setup("Inspection plan")

st.subheader("Emergencies (critical and high)")
if r.emergencies.empty:
    st.write("No emergency.")
else:
    st.dataframe(r.emergencies[["source", "job", "level", "created", "team", "arrive", "deadline", "deadline_met"]],
                 hide_index=True, use_container_width=True)

st.subheader(f"Week of {r.plan_start:%A %d %B %Y}")
if r.plan.empty:
    st.write("Nothing planned.")
    st.stop()

plan = r.plan.assign(row=r.plan["date"].astype(str) + " · " + r.plan["team"])
gantt = alt.Chart(plan).mark_bar(cornerRadius=3).encode(
    x=alt.X("hoursminutes(start):T", title="hour"), x2="hoursminutes(end):T",
    y=alt.Y("row:N", title=None), color=alt.Color("kind:N", title="job"),
    tooltip=["job", "team", "start", "end", "drive_min"])
st.altair_chart(gantt, use_container_width=True)

st.dataframe(plan[["team", "start", "end", "job", "drive_min", "deadline", "deadline_met"]],
             hide_index=True, use_container_width=True)
st.download_button("Download the plan (CSV)", plan.to_csv(index=False), "inspection_plan.csv", "text/csv")

st.subheader("Routes (shortest paths on the street network)")
m = maps.base_map(r)
maps.add_routes(m, r)
maps.show(m, 480)
