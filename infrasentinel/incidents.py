"""Step 3: merge alarms that are close in time into incidents."""
import pandas as pd

KIND = {"fast": "sudden leak", "night": "slow leak", "ml": "ML anomaly"}


def build_incidents(alarms: pd.DataFrame, merge_gap: pd.Timedelta) -> pd.DataFrame:
    columns = ["incident_id", "start", "end", "first_seen_by", "alarms", "max_suspicion", "kind", "sensors"]
    if alarms.empty:
        return pd.DataFrame(columns=columns)

    incidents: list[dict] = []
    for alarm in alarms.sort_values("start").to_dict("records"):
        if incidents and alarm["start"] <= incidents[-1]["end"] + merge_gap:
            cur = incidents[-1]
            cur["end"] = max(cur["end"], alarm["end"])
            cur["alarms"] += 1
            cur["max_suspicion"] = max(cur["max_suspicion"], alarm["max_suspicion"])
            for s in alarm["sensors"]:
                cur["votes"][s] = cur["votes"].get(s, 0) + 1
        else:
            incidents.append({"start": alarm["start"], "end": alarm["end"], "first_seen_by": alarm["watch"],
                              "alarms": 1, "max_suspicion": alarm["max_suspicion"],
                              "votes": {s: 1 for s in alarm["sensors"]}})

    df = pd.DataFrame(incidents)
    df.insert(0, "incident_id", [f"I{i + 1:02d}" for i in range(len(df))])
    df["kind"] = df["first_seen_by"].map(KIND)
    df["sensors"] = df["votes"].apply(lambda v: ",".join(sorted(v, key=v.get, reverse=True)))
    return df[columns]
