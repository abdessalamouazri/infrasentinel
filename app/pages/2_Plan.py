"""Emergencies dispatched, and next week's plan for the teams."""
from pathlib import Path

import altair as alt
import streamlit as st

from app import common, maps
from infrasentinel.audit import AuditLog

r = common.page_setup("Inspection plan")
audit = AuditLog(Path("logs") / "audit.jsonl")

st.subheader("Emergencies (critical and high)")
if r.emergencies.empty:
    st.write("No emergency.")
else:
    st.dataframe(r.emergencies[["source", "job", "level", "created", "team", "arrive", "deadline", "deadline_met"]],
                 hide_index=True, use_container_width=True)

st.subheader("Human approval gate")
st.caption("The agent proposes; a named person approves before any field dispatch. "
           "The decision is written to the append-only local audit log.")
with st.form("approve"):
    reviewer = st.text_input("Reviewer", placeholder="name of the operator")
    note = st.text_area("Note", placeholder="why this decision?")
    approved = st.form_submit_button("Record approval")
if approved:
    try:
        audit.record_run(r)
        entry = audit.approve(reviewer, note)
        st.success(f"Approved by {entry['reviewer']} — run {entry['run_id']} logged.")
    except ValueError as exc:
        st.error(str(exc))
log = audit.read()
if not log.empty:
    st.dataframe(log.tail(5), hide_index=True, use_container_width=True)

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
