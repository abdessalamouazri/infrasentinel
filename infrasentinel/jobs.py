"""Step 6a: turn risks, doubts and broken sensors into jobs, and dispatch emergencies."""
import pandas as pd

from infrasentinel.config import Settings
from infrasentinel.network import Network

CLEAR_PIPE_PCT = 50
REPAIR_H, SURVEY_H, CHECK_H, SENSOR_H = 4.0, 1.5, 2.0, 1.0
ON_CALL_DELAY = pd.Timedelta("30min")


def access_node(net: Network, location_id: str, depot: str) -> str:
    """Where a team parks: for a pipe, the end closest to the depot."""
    if location_id in net.pipe.index:
        p = net.pipe.loc[location_id]
        dist = net.distances_from(depot)
        return min([p["from_node"], p["to_node"]], key=lambda node: dist[node])
    return location_id


def incident_jobs(risks: pd.DataFrame, candidates: pd.DataFrame, cfg: Settings) -> list[dict]:
    """Clear pipe -> repair it. Unclear -> listen to the 3 candidates first (survey)."""
    jobs = []
    for inc in risks.to_dict("records"):
        c = candidates[candidates["incident_id"] == inc["incident_id"]].sort_values("rank")
        base = {"source": inc["incident_id"], "risk": inc["risk"], "level": inc["level"],
                "created": inc["start"], "deadline": inc["start"] + cfg.deadlines[inc["level"]]}
        if c["confidence_pct"].iloc[0] >= CLEAR_PIPE_PCT:
            jobs.append({**base, "job": f"repair {inc['main_pipe']}", "kind": "repair",
                         "location_id": inc["main_pipe"], "hours": REPAIR_H})
        else:
            jobs += [{**base, "job": f"survey {pipe}", "kind": "survey", "location_id": pipe, "hours": SURVEY_H}
                     for pipe in c["pipe_id"]]
    return jobs


def routine_jobs(pipes_risk, maintenance, skip_pipes: set, start: pd.Timestamp, cfg: Settings) -> list[dict]:
    """Preventive checks of risky pipes + sensor repairs."""
    risky = pipes_risk[(pipes_risk["preventive_risk"] >= cfg.preventive_level) & ~pipes_risk.index.isin(skip_pipes)]
    jobs = [{"job": f"check {pid}", "kind": "preventive", "source": "pipe risk", "location_id": pid,
             "hours": CHECK_H, "risk": r, "level": "low", "created": start, "deadline": start + cfg.deadlines["low"]}
            for pid, r in risky["preventive_risk"].items()]
    jobs += [{"job": f"{t.task.split(' /')[0]} {t.sensor_id}", "kind": "sensor", "source": t.sensor_id,
              "location_id": t.location_id, "hours": SENSOR_H, "risk": 0.0, "level": "low",
              "created": start, "deadline": start + pd.Timedelta("7D")} for t in maintenance.itertuples()]
    return jobs


def next_working_time(t: pd.Timestamp, cfg: Settings) -> pd.Timestamp:
    first, last = cfg.work_hours
    while True:
        if t.dayofweek < 5 and first <= t.hour < last:
            return t
        if t.dayofweek < 5 and t.hour < first:
            return t.normalize() + pd.Timedelta(hours=first)
        t = t.normalize() + pd.Timedelta(days=1, hours=first)


def dispatch(job: dict, net: Network, cfg: Settings) -> dict:
    """Critical -> on-call team now. High -> day team, escalated if the deadline would be missed."""
    _, metres = net.shortest_path(cfg.depot, job["node"])
    drive = pd.Timedelta(minutes=metres / cfg.speed_m_per_min)
    if job["level"] == "critical":
        team, leave = "on-call", job["created"] + ON_CALL_DELAY
    else:
        team, leave = "day team", next_working_time(job["created"], cfg)
        if leave + drive > job["deadline"]:
            team, leave = "on-call (escalated)", job["created"] + ON_CALL_DELAY
    arrive = (leave + drive).round("min")
    return {**job, "team": team, "arrive": arrive, "deadline_met": arrive <= job["deadline"]}
