"""Step 2: detect anomalies (Strategy pattern).

Every detector is a plain function with the same shape:
    detector(clean, sensor_types, cfg) -> (alarms, scores)
The agent runs all of them. Adding a new method (for example an Isolation Forest)
means writing one more function and adding it to DETECTORS.
"""
import numpy as np
import pandas as pd

from infrasentinel.config import Settings

DIRECTION = {"flow": 1, "pressure": -1, "acoustic": 1}   # leak: flow up, pressure down, noise up
ALARM_COLUMNS = ["watch", "start", "end", "sensors", "max_suspicion"]


def _episodes(is_on: pd.Series) -> list[tuple]:
    """Group consecutive True values into (start, end) episodes."""
    episode_id = (is_on != is_on.shift()).cumsum()
    return [(g.index.min(), g.index.max()) for _, g in is_on[is_on].groupby(episode_id[is_on])]


def suspicion_score(clean: pd.DataFrame, sensor_types: pd.Series, cfg: Settings) -> pd.DataFrame:
    """z-score against the normal value of the same weekday/weekend 15-min slot."""
    train = clean.index < cfg.train_end
    slot = clean.index.hour * 4 + clean.index.minute // 15
    day_type = np.where(clean.index.dayofweek >= 5, "weekend", "weekday")
    when = pd.MultiIndex.from_arrays([day_type, slot])

    typical = clean.set_axis(when)[train].groupby(level=[0, 1]).median()
    expected = typical.reindex(when).set_axis(clean.index)
    residual = clean - expected

    hour = clean.index.hour
    wiggle = (residual[train].groupby(hour[train]).std()
              .rolling(3, center=True, min_periods=1).mean().clip(lower=1e-3))
    z = residual / wiggle.reindex(hour).set_axis(clean.index)
    return z * sensor_types.map(DIRECTION)[z.columns]


def fast_watch(clean, sensor_types, cfg: Settings):
    """Big change on two readings in a row."""
    suspicion = suspicion_score(clean, sensor_types, cfg)
    too_high = suspicion > cfg.fast_level
    alarm = too_high & too_high.shift(1, fill_value=False)
    rows = []
    for start, end in _episodes(alarm.any(axis=1)):
        strength = suspicion.loc[start:end].where(alarm.loc[start:end]).max().dropna()
        rows.append({"watch": "fast", "start": start, "end": end,
                     "sensors": list(strength.sort_values(ascending=False).index),
                     "max_suspicion": round(float(strength.max()), 1)})
    return pd.DataFrame(rows, columns=ALARM_COLUMNS), suspicion


def night_watch(clean, sensor_types, cfg: Settings):
    """Small change that shows at night (02:00-04:00), when almost nobody uses water."""
    is_night = (clean.index.hour >= 2) & (clean.index.hour < 4)
    night = clean[is_night].groupby(clean.index[is_night].normalize()).mean()
    base = night[night.index < cfg.train_end]
    suspicion = (night - base.mean()) / base.std() * sensor_types.map(DIRECTION)[night.columns]
    alarm = suspicion > cfg.night_level
    rows = []
    for day in alarm.index[alarm.any(axis=1)]:
        strength = suspicion.loc[day].where(alarm.loc[day]).dropna().sort_values(ascending=False)
        decided_at = day + pd.Timedelta("4h")          # known only when the night window ends
        rows.append({"watch": "night", "start": decided_at, "end": decided_at,
                     "sensors": list(strength.index), "max_suspicion": round(float(strength.max()), 1)})
    return pd.DataFrame(rows, columns=ALARM_COLUMNS), suspicion


def ml_watch_wrapper(*args, **kwargs):
    """Lazy import to keep the ML module optional and avoid a circular import."""
    from infrasentinel.ml import ml_watch
    return ml_watch(*args, **kwargs)


DETECTORS = {"fast": fast_watch, "night": night_watch, "ml": ml_watch_wrapper}
