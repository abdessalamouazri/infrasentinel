"""Step 5: how dangerous is each incident? risk = likelihood x consequence (notebook 5)."""
import numpy as np
import pandas as pd

from infrasentinel.config import Settings
from infrasentinel.network import Network

MATERIAL_FRAGILITY = {"cast iron": 1.0, "steel": 0.7, "PVC": 0.4}
TASK_FOR_STATUS = {
    "silent (dead?)": "replace the battery / check the sensor",
    "low battery": "replace the battery",
    "was frozen": "check and recalibrate the sensor",
    "weak signal": "check the antenna / move the sensor or the gateway",
}


def places_table(net: Network, cfg: Settings) -> pd.DataFrame:
    rows = []
    for pl in cfg.places:
        lat, lon = net.near(pl.near_node, pl.north_m, pl.east_m)
        rows.append({"name": pl.name, "kind": pl.kind, "weight": pl.weight, "lat": lat, "lon": lon})
    return pd.DataFrame(rows)


def _exposure(lat, lon, net: Network, places: pd.DataFrame, cfg: Settings) -> tuple[float, str]:
    scores = {pl.name: pl.weight * np.exp(-net.metres(lat, lon, pl.lat, pl.lon) / cfg.impact_range_m)
              for pl in places.itertuples()}
    road = [tuple(net.pos.loc[n]) for n in cfg.main_road]
    d_road = min(net.distance_to_segment(lat, lon, a, b) for a, b in zip(road, road[1:], strict=False))
    scores["Main road"] = cfg.road_weight * np.exp(-d_road / cfg.impact_range_m)
    worst = max(scores, key=lambda name: scores[name])
    return round(float(scores[worst]), 3), worst


def pipe_risk(net: Network, places: pd.DataFrame, cfg: Settings) -> pd.DataFrame:
    """Preventive risk of every pipe, even without an alarm."""
    p = net.pipes.copy()
    exp = [_exposure(r.mid_lat, r.mid_lon, net, places, cfg) for r in p.itertuples()]
    p["exposure"] = [e[0] for e in exp]
    p["exposed_to"] = [e[1] for e in exp]
    p["fragility"] = (0.6 * (p["age_years"] / 70).clip(upper=1) + 0.4 * p["material"].map(MATERIAL_FRAGILITY)).round(3)
    p["size"] = (p["diameter_mm"] / 300).round(3)
    p["preventive_risk"] = (100 * p["fragility"] * (0.5 * p["size"] + 0.5 * p["exposure"])).round(1)
    return p.set_index("pipe_id")


def _extra_flow(clean: pd.DataFrame, cfg: Settings) -> pd.Series:
    flow = clean["F01"]
    slot = flow.index.hour * 4 + flow.index.minute // 15
    when = pd.MultiIndex.from_arrays([np.where(flow.index.dayofweek >= 5, "weekend", "weekday"), slot])
    typical = flow.set_axis(when)[flow.index < cfg.train_end].groupby(level=[0, 1]).median()
    return (flow - typical.reindex(when).set_axis(flow.index)).clip(lower=0)


def level_of(risk: float, cfg: Settings) -> tuple[str, str]:
    for threshold, level, action in cfg.levels:
        if risk >= threshold:
            return level, action
    return cfg.levels[-1][1], cfg.levels[-1][2]


def incident_risk(incidents, candidates, pipes_risk, clean, cfg: Settings) -> pd.DataFrame:
    if incidents.empty:
        return incidents.assign(main_pipe=[], leak_m3h=[], likelihood=[], consequence=[], risk=[], level=[], action=[])
    extra = _extra_flow(clean, cfg)
    top1 = candidates[candidates["rank"] == 1].set_index("incident_id")
    df = incidents.copy()
    df["main_pipe"] = df["incident_id"].map(top1["pipe_id"])
    df["leak_m3h"] = [round(float(extra.loc[max(s, e - pd.Timedelta("24h")):e].mean()), 1)
                      for s, e in zip(df["start"], df["end"], strict=False)]
    strength = (df["max_suspicion"] / 20).clip(upper=1).round(2)
    certainty = (df["incident_id"].map(top1["confidence_pct"]) / 100).round(2)
    df["likelihood"] = (0.5 * strength + 0.5 * certainty).round(2)

    def weighted(inc_id, column):
        c = candidates[candidates["incident_id"] == inc_id]
        return float(np.average(pipes_risk.loc[c["pipe_id"], column], weights=c["confidence_pct"]))

    parts = {col: df["incident_id"].map(lambda i, col=col: round(weighted(i, col), 2))
             for col in ["size", "fragility", "exposure"]}
    water = (df["leak_m3h"] / 40).clip(upper=1).round(2)
    df["consequence"] = (0.35 * water + 0.2 * parts["size"] + 0.15 * parts["fragility"] + 0.3 * parts["exposure"]).round(2)
    df["risk"] = (100 * df["likelihood"] * df["consequence"]).round(1)
    df[["level", "action"]] = [level_of(r, cfg) for r in df["risk"]]
    return df.sort_values("risk", ascending=False).reset_index(drop=True)


def maintenance_tasks(health: pd.DataFrame, sensors: pd.DataFrame) -> pd.DataFrame:
    problems = health[health["status"] != "ok"]
    tasks = pd.DataFrame({"sensor_id": problems.index, "status": problems["status"].to_numpy(),
                          "task": problems["status"].map(TASK_FOR_STATUS).to_numpy()})
    return tasks.merge(sensors[["sensor_id", "type", "location_id", "lat", "lon"]], on="sensor_id")
