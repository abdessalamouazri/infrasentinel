"""The agent loop behind one function (Facade pattern).

    result = run_agent(CsvRepository("data"))

The app, the command line and the tests all call this one function;
none of them needs to know the order of the steps.
"""
from dataclasses import dataclass

import pandas as pd

from infrasentinel import jobs as J
from infrasentinel.bridge import BridgeResult, run_bridge
from infrasentinel.cleaning import CleanResult, clean_readings
from infrasentinel.config import Settings
from infrasentinel.detectors import DETECTORS
from infrasentinel.incidents import build_incidents
from infrasentinel.localisation import locate
from infrasentinel.network import Network
from infrasentinel.repository import RawData
from infrasentinel.risk import incident_risk, maintenance_tasks, pipe_risk, places_table
from infrasentinel.scheduler import Scheduler


@dataclass
class AgentResult:
    data: RawData
    network: Network
    cleaned: CleanResult
    scores: dict[str, pd.DataFrame]   # suspicion per detector ("fast", "night")
    alarms: pd.DataFrame
    incidents: pd.DataFrame           # with risk, level and action
    candidates: pd.DataFrame          # top 3 pipes per incident
    pipes_risk: pd.DataFrame
    places: pd.DataFrame
    maintenance: pd.DataFrame
    emergencies: pd.DataFrame         # urgent jobs with arrival time
    plan: pd.DataFrame                # next week's plan
    plan_start: pd.Timestamp
    ml_used: bool = False
    bridge: BridgeResult | None = None


def next_monday(t: pd.Timestamp) -> pd.Timestamp:
    return (t.normalize() + pd.Timedelta(days=7 - t.dayofweek)).replace(hour=8)


def run_agent(repository, until: pd.Timestamp | None = None, cfg: Settings | None = None,
              *, use_ml: bool = True, include_bridge: bool = True) -> AgentResult:
    cfg = cfg or Settings()
    data = repository.load(until)
    net = Network(data.nodes, data.pipes)
    sensor_types = data.sensors.set_index("sensor_id")["type"]

    cleaned = clean_readings(data.readings, data.sensors, cfg)                          # 1. clean
    detectors = {name: detect for name, detect in DETECTORS.items() if use_ml or name != "ml"}
    found = {name: detect(cleaned.clean, sensor_types, cfg) for name, detect in detectors.items()}

    # The ML model is a confirmation layer: keep its alarms only when they are
    # close to a statistical alarm, so it cannot invent incidents on its own.
    statistical = [a for name, (a, _) in found.items() if name != "ml" and not a.empty]
    if "ml" in found and statistical:
        reference = pd.concat(statistical, ignore_index=True)
        ml_alarms, ml_scores = found["ml"]
        if not ml_alarms.empty:
            close = ml_alarms.apply(
                lambda a: bool(((reference["start"] <= a["end"] + pd.Timedelta("2h")) &
                                (reference["end"] >= a["start"] - pd.Timedelta("2h"))).any()), axis=1)
            found["ml"] = (ml_alarms[close].reset_index(drop=True), ml_scores)

    alarms = pd.concat([a for a, _ in found.values() if not a.empty] or [pd.DataFrame()], ignore_index=True)
    scores = {name: s for name, (_, s) in found.items()}
    # Incidents are built from the statistical alarms only; ML confirms them and
    # provides a score, but never shifts an incident boundary or creates one.
    incident_alarms = pd.concat(statistical, ignore_index=True) if statistical else pd.DataFrame()
    incidents = build_incidents(incident_alarms, cfg.merge_gap)                         # 2. detect
    if "ml" in scores and not incidents.empty:
        ml_series = scores["ml"]["ml"]
        incidents["ml_score"] = [
            round(float(ml_series.loc[max(s - pd.Timedelta("2h"), ml_series.index[0]):
                                      min(e + pd.Timedelta("2h"), ml_series.index[-1])].max()), 1)
            for s, e in zip(incidents["start"], incidents["end"], strict=False)
        ]
    if "ml_score" not in incidents:
        incidents["ml_score"] = pd.NA
    candidates = locate(incidents, scores["fast"], scores["night"], net, data.sensors, cfg)  # 3. localise

    places = places_table(net, cfg)                                                     # 4. risk
    pipes_risk = pipe_risk(net, places, cfg)
    risks = incident_risk(incidents, candidates, pipes_risk, cleaned.clean, cfg)
    maintenance = maintenance_tasks(cleaned.health, data.sensors)

    all_jobs = [{**j, "node": J.access_node(net, j["location_id"], cfg.depot)}           # 5. plan
                for j in J.incident_jobs(risks, candidates, cfg)]
    urgent = [J.dispatch(j, net, cfg) for j in all_jobs if j["level"] in ("critical", "high")]
    plan_start = next_monday(cleaned.clean.index[-1])
    later = [j for j in all_jobs if j["level"] not in ("critical", "high")]
    routine = J.routine_jobs(pipes_risk, maintenance, {j["location_id"] for j in urgent}, plan_start, cfg)
    routine = [{**j, "node": J.access_node(net, j["location_id"], cfg.depot)} for j in routine]
    plan = Scheduler(net, cfg, plan_start).plan(later + routine)

    bridge = None
    if include_bridge:
        try:
            bridge = run_bridge(getattr(repository, "folder", "data"), cfg)
        except FileNotFoundError:
            bridge = None

    return AgentResult(data, net, cleaned, scores, alarms, risks, candidates, pipes_risk, places,
                       maintenance, pd.DataFrame(urgent), plan, plan_start, ml_used=use_ml, bridge=bridge)
