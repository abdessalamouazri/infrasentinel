"""The agent loop behind one function (Facade pattern).

    result = run_agent(CsvRepository("data"))

The app, the command line and the tests all call this one function;
none of them needs to know the order of the steps.
"""
from dataclasses import dataclass

import pandas as pd

from infrasentinel import jobs as J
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


def next_monday(t: pd.Timestamp) -> pd.Timestamp:
    return (t.normalize() + pd.Timedelta(days=7 - t.dayofweek)).replace(hour=8)


def run_agent(repository, until: pd.Timestamp | None = None, cfg: Settings | None = None) -> AgentResult:
    cfg = cfg or Settings()
    data = repository.load(until)
    net = Network(data.nodes, data.pipes)
    sensor_types = data.sensors.set_index("sensor_id")["type"]

    cleaned = clean_readings(data.readings, data.sensors, cfg)                          # 1. clean
    found = {name: detect(cleaned.clean, sensor_types, cfg) for name, detect in DETECTORS.items()}
    alarms = pd.concat([a for a, _ in found.values() if not a.empty] or [pd.DataFrame()], ignore_index=True)
    scores = {name: s for name, (_, s) in found.items()}
    incidents = build_incidents(alarms, cfg.merge_gap)                                  # 2. detect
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

    return AgentResult(data, net, cleaned, scores, alarms, risks, candidates, pipes_risk, places,
                       maintenance, pd.DataFrame(urgent), plan, plan_start)
