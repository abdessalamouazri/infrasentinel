"""Grading against the answer key (only possible with simulated data)."""
import pandas as pd


def grade(result) -> pd.DataFrame:
    """For each hidden leak: was it found, how fast, and at which rank is the true pipe?"""
    events = result.data.events
    if events is None:
        return pd.DataFrame()
    inc, cand = result.incidents, result.candidates
    rows = []
    for ev in events[events["type"] != "sensor_fault"].itertuples():
        found = inc[(inc["start"] <= ev.end) & (inc["end"] >= ev.start)] if not inc.empty else inc
        row = {"event_id": ev.event_id, "type": ev.type, "true_pipe": ev.location_id,
               "detected": not found.empty, "incident": None, "delay": None, "rank": None}
        if not found.empty:
            first = found.sort_values("start").iloc[0]
            ranks = cand[(cand["incident_id"] == first["incident_id"]) & (cand["pipe_id"] == ev.location_id)]["rank"]
            row.update(incident=first["incident_id"], delay=max(first["start"], ev.start) - ev.start,
                       rank=int(ranks.iloc[0]) if len(ranks) else None)
        rows.append(row)
    return pd.DataFrame(rows)


def false_alarms(result) -> pd.DataFrame:
    events = result.data.events
    inc = result.incidents
    if events is None or inc.empty:
        return inc.iloc[0:0]
    leaks = events[events["type"] != "sensor_fault"]
    real = inc.apply(lambda i: ((leaks["start"] <= i["end"]) & (leaks["end"] >= i["start"])).any(), axis=1)
    return inc[~real]
