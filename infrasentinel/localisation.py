"""Step 4: which pipe is leaking? (fingerprints on the graph, same as notebook 4)."""
import numpy as np
import pandas as pd

from infrasentinel.config import Settings
from infrasentinel.network import Network


def expected_fingerprints(net: Network, sensors: pd.DataFrame, cfg: Settings) -> pd.DataFrame:
    """How strongly each pressure sensor should react to a leak on each pipe."""
    pressure = sensors[sensors["type"] == "pressure"]
    dist = pd.DataFrame(index=net.pipes["pipe_id"], columns=pressure["sensor_id"], dtype=float)
    for s in pressure.itertuples():
        d = net.distances_from(s.location_id)
        for p in net.pipes.itertuples():
            dist.loc[p.pipe_id, s.sensor_id] = min(d[p.from_node], d[p.to_node]) + p.length_m / 2
    return np.exp(-dist / cfg.reach_m)


def observed_fingerprint(incident, fast: pd.DataFrame, night: pd.DataFrame) -> pd.Series:
    if incident["kind"] == "slow leak":
        reaction = night.loc[incident["start"].normalize():incident["end"].normalize()].mean()
    else:
        reaction = fast.loc[incident["start"]:incident["end"]].mean()
    return reaction.clip(lower=0)


def _scores(obs: pd.Series, expected: pd.DataFrame, acoustic_on_pipe: pd.Series, cfg: Settings) -> pd.Series:
    o = obs[expected.columns].dropna()
    score = expected[o.index].apply(lambda row: np.corrcoef(row, o)[0, 1], axis=1)
    for pipe_id, sensor_id in acoustic_on_pipe.items():
        level = obs.get(sensor_id, np.nan)
        if pd.notna(level) and level > cfg.heard:
            score[pipe_id] += cfg.bonus
        elif pd.notna(level) and level < cfg.quiet:
            score[pipe_id] -= cfg.penalty
    return score


def _confidence(scores: pd.Series, sharpness: float) -> pd.Series:
    e = np.exp(sharpness * (scores - scores.max()))
    return 100 * e / e.sum()


def locate(incidents, fast, night, net: Network, sensors, cfg: Settings) -> pd.DataFrame:
    """Top 3 candidate pipes per incident, with a confidence in %."""
    expected = expected_fingerprints(net, sensors, cfg)
    acoustic_on_pipe = sensors[sensors["type"] == "acoustic"].set_index("location_id")["sensor_id"]
    rows = []
    for inc in incidents.to_dict("records"):
        obs = observed_fingerprint(inc, fast, night)
        conf = _confidence(_scores(obs, expected, acoustic_on_pipe, cfg), cfg.sharpness)
        for rank, (pipe_id, c) in enumerate(conf.sort_values(ascending=False).head(3).items(), start=1):
            p = net.pipe.loc[pipe_id]
            rows.append({"incident_id": inc["incident_id"], "rank": rank, "pipe_id": pipe_id,
                         "confidence_pct": round(float(c), 1), "lat": p["mid_lat"], "lon": p["mid_lon"]})
    return pd.DataFrame(rows, columns=["incident_id", "rank", "pipe_id", "confidence_pct", "lat", "lon"])
