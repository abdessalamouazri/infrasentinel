"""Bridge monitoring: cracks, pier settlement and thermal compensation.

This is the deployment version of ``07_bridge_cracks.ipynb``.  The bridge is
modelled as a set of components (spans, piers, abutments) with strain, crack,
tilt and frequency sensors.  The expected value of every structural sensor is
learned by linear regression on deck temperature during the normal period, so
the daily thermal cycle is removed before looking for damage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from infrasentinel.config import Settings

TODAY = "2026-04-30 23:30"
FAST_LEVEL = 6.0
FAST_PERSIST = 4
DAY_LEVEL = 6.0
COMPONENT_IMPORTANCE = {"pier": 1.0, "span": 0.8, "abutment": 0.9}
LEVELS = [(50, "critical", "close to heavy trucks + engineer on site (< 4 h)"),
          (25, "high", "engineer inspection within 48 h"),
          (10, "medium", "visual inspection within 2 weeks"),
          (0, "low", "keep watching")]
DEADLINES = {"critical": pd.Timedelta("4h"), "high": pd.Timedelta("48h"),
             "medium": pd.Timedelta("14D"), "low": pd.Timedelta("30D")}


@dataclass
class BridgeResult:
    sensors: pd.DataFrame
    raw: pd.DataFrame
    clean: pd.DataFrame
    events: pd.DataFrame
    z: pd.DataFrame
    residual: pd.DataFrame
    alarms: pd.DataFrame
    incidents: pd.DataFrame
    timeline: pd.DataFrame
    jobs: pd.DataFrame
    last_day: pd.Series
    fit: dict[str, tuple[float, float]] = field(default_factory=dict)


def load_bridge(folder: str | Path = "data") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    folder = Path(folder)
    sensors = pd.read_csv(folder / "bridge_sensors.csv")
    raw = pd.read_csv(folder / "bridge_readings_raw.csv", index_col="timestamp", parse_dates=["timestamp"])
    events = pd.read_csv(folder / "bridge_events.csv", parse_dates=["start", "end"])
    return sensors, raw, events


def clean_bridge(raw: pd.DataFrame, sensors: pd.DataFrame, max_gap: int = 4) -> pd.DataFrame:
    limits = sensors.set_index("sensor_id")
    clean = raw.copy()
    for sensor in clean.columns:
        bad = (clean[sensor] < limits.loc[sensor, "valid_min"]) | (clean[sensor] > limits.loc[sensor, "valid_max"])
        clean.loc[bad, sensor] = np.nan
    return clean.interpolate(method="time", limit=max_gap)


def fit_thermal_model(clean: pd.DataFrame, sensors: pd.DataFrame, train_end: pd.Timestamp) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Fit sensor = a + b * temperature on the normal period, then compute z-scores."""
    structural = [s for s in clean.columns if s != "TMP1"]
    train = clean.index < train_end
    fit: dict[str, tuple[float, float]] = {}
    for sensor in structural:
        ok = train & clean[sensor].notna() & clean["TMP1"].notna()
        b, a = np.polyfit(clean.loc[ok, "TMP1"], clean.loc[ok, sensor], 1)
        fit[sensor] = (float(a), float(b))

    residual = pd.DataFrame(
        {s: clean[s] - (fit[s][0] + fit[s][1] * clean["TMP1"]) for s in structural},
        index=clean.index,
    )
    sigma = residual[train].std().replace(0, np.nan)
    z = (residual / sigma).replace([np.inf, -np.inf], np.nan)
    return fit, residual, z


def detect_bridge(z: pd.DataFrame, sensors: pd.DataFrame) -> pd.DataFrame:
    big = z.abs() > FAST_LEVEL
    fast_alarm = big.rolling(FAST_PERSIST).sum() == FAST_PERSIST
    first_fast = fast_alarm.apply(lambda column: column[column].index.min())

    counts = z.notna().resample("D").sum()
    z_day = z.resample("D").mean() * np.sqrt(counts)
    day_alarm = (z_day.abs() > DAY_LEVEL) & (z_day.abs().shift(1) > DAY_LEVEL)
    first_day = day_alarm.apply(lambda column: column[column].index.min()) + pd.Timedelta("1D")

    alarms = pd.DataFrame({"fast": first_fast, "daily": first_day}).dropna(how="all")
    alarms["first_alarm"] = alarms.min(axis=1)
    alarms["detector"] = np.where(alarms["fast"] == alarms["first_alarm"], "fast", "daily")
    alarms = alarms.join(sensors.set_index("sensor_id")[["type", "component", "x_m"]])
    alarms.index.name = "sensor_id"
    return alarms.sort_values("first_alarm")


def build_bridge_incidents(alarms: pd.DataFrame, today: pd.Timestamp, z: pd.DataFrame) -> pd.DataFrame:
    incidents = (alarms.reset_index(names="sensor_id")
                 .groupby("component")
                 .agg(first_alarm=("first_alarm", "min"), sensors=("sensor_id", ", ".join),
                      types=("type", lambda values: ", ".join(sorted(set(values)))))
                 .sort_values("first_alarm").reset_index())
    incidents.insert(0, "incident_id", [f"BI{i + 1}" for i in range(len(incidents))])
    last_day = z.loc[today - pd.Timedelta("1D"):].mean() * np.sqrt(48)
    incidents["x_m"] = incidents["component"].map(
        lambda component: _component_position(component, alarms, last_day)
    )
    return incidents, last_day


def _component_position(component: str, alarms: pd.DataFrame, last_day: pd.Series) -> float:
    subset = alarms[alarms["component"] == component]
    weights = last_day[subset.index].abs().fillna(0)
    if weights.sum() == 0:
        return float(subset["x_m"].mean())
    return round(float(np.average(subset["x_m"], weights=weights)), 1)


def level_of(risk: float) -> tuple[str, str]:
    for threshold, level, action in LEVELS:
        if risk >= threshold:
            return level, action
    return LEVELS[-1][1], LEVELS[-1][2]


def assess_component(component: str, when: pd.Timestamp, sensors: pd.DataFrame,
                     z: pd.DataFrame, residual: pd.DataFrame, alarms: pd.DataFrame) -> dict:
    on_component = sensors[(sensors["component"] == component) & (sensors["type"] != "temperature")]
    ids = on_component["sensor_id"]
    recent = z.loc[when - pd.Timedelta("1D"):when, ids]
    zday_now = (recent.mean() * np.sqrt(recent.notna().sum())).abs()
    strength = min(float(zday_now.max()) / 20, 1)
    alarmed = alarms[(alarms["component"] == component) & (alarms["first_alarm"] <= when)]
    agreement = alarmed["type"].nunique() / max(on_component["type"].nunique(), 1)
    likelihood = 0.5 * strength + 0.5 * agreement

    change = residual.loc[when - pd.Timedelta("2h"):when, ids].mean().abs()
    allowed = on_component.set_index("sensor_id")["allowed_change"]
    severity = min(float((change / allowed).max()), 1)
    importance = COMPONENT_IMPORTANCE[component.split()[0]]
    consequence = 0.3 * importance + 0.7 * severity

    risk = round(100 * likelihood * consequence, 1)
    level, action = level_of(risk)
    return {"when": when, "likelihood": round(likelihood, 2), "consequence": round(consequence, 2),
            "risk": risk, "level": level, "action": action}


def build_timeline(incidents: pd.DataFrame, sensors: pd.DataFrame, z: pd.DataFrame,
                   residual: pd.DataFrame, alarms: pd.DataFrame, today: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    timeline, jobs = [], []
    order = [level for _, level, _ in LEVELS][::-1]
    for incident in incidents.itertuples():
        moments = [incident.first_alarm] + list(
            pd.date_range(incident.first_alarm.normalize() + pd.Timedelta("1D 8h"), today, freq="D")
        )
        previous = "low"
        for when in moments:
            assessment = assess_component(incident.component, when, sensors, z, residual, alarms)
            timeline.append({"incident_id": incident.incident_id, "component": incident.component, **assessment})
            if order.index(assessment["level"]) > order.index(previous):
                jobs.append({
                    "job": f"bridge {incident.component}: {assessment['action']}",
                    "kind": "bridge", "source": incident.incident_id, "location_id": incident.component,
                    "level": assessment["level"], "risk": assessment["risk"], "created": when,
                    "deadline": when + DEADLINES[assessment["level"]], "hours": 3.0,
                })
                previous = assessment["level"]
    return pd.DataFrame(timeline), pd.DataFrame(jobs)


def run_bridge(folder: str | Path = "data", cfg: Settings | None = None) -> BridgeResult:
    cfg = cfg or Settings()
    sensors, raw, events = load_bridge(folder)
    clean = clean_bridge(raw, sensors)
    fit, residual, z = fit_thermal_model(clean, sensors, cfg.bridge_train_end)
    alarms = detect_bridge(z, sensors)
    today = pd.Timestamp(TODAY)
    incidents, last_day = build_bridge_incidents(alarms, today, z)
    timeline, jobs = build_timeline(incidents, sensors, z, residual, alarms, today)
    return BridgeResult(sensors, raw, clean, events, z, residual, alarms, incidents, timeline, jobs, last_day, fit)


def bridge_metrics(result: BridgeResult) -> dict:
    """Detection delays against the hidden bridge events (answer key)."""
    rows = []
    for event in result.events.itertuples():
        incident = result.incidents[result.incidents["component"] == event.component]
        delay = None
        if not incident.empty:
            delay = incident["first_alarm"].iloc[0] - event.start
        rows.append({"event_id": event.event_id, "type": event.type, "kind": event.kind,
                     "detected": not incident.empty, "delay": delay})
    detected = [row for row in rows if row["detected"] and row["kind"] == "damage"]
    non_damage = result.events[result.events["kind"] != "damage"]
    ignored = 0
    for event in non_damage.itertuples():
        near = result.alarms[(result.alarms["first_alarm"] >= event.start) &
                             (result.alarms["first_alarm"] <= event.end + pd.Timedelta("1D"))]
        ignored += int(near.empty)
    return {
        "damage_events": int((result.events["kind"] == "damage").sum()),
        "damage_detected": len(detected),
        "incidents": int(len(result.incidents)),
        "jobs": int(len(result.jobs)),
        "non_damage_ignored": ignored,
    }
