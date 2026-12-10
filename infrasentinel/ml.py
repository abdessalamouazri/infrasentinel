"""Unsupervised machine-learning layer (Isolation Forest).

The statistical detectors answer "is this reading far from its normal value?".
This module adds a second, multivariate opinion: an Isolation Forest learns the
shape of normal 15-minute windows and flags timestamps that are unusual across
several sensors at once.  It is deliberately trained on the normal period only
(``Settings.train_end``), so the labelled events are never seen during training.

The model is a normal scikit-learn estimator, versioned with MLflow by
``scripts/train_ml.py`` and stored as a joblib artifact under ``models/``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from infrasentinel.config import Settings
from infrasentinel.detectors import suspicion_score

MODEL_DIR = Path("models")
MODEL_PATH = MODEL_DIR / "isolation_forest.joblib"
METADATA_PATH = MODEL_DIR / "MODEL.json"
ROLLING_WINDOWS = (4, 24)  # 1 h and 6 h at a 15-minute sampling rate
ALARM_COLUMNS = ["watch", "start", "end", "sensors", "max_suspicion"]


@dataclass
class MLDetector:
    """A fitted scaler + Isolation Forest, plus the metadata needed to explain it."""

    model: IsolationForest
    scaler: StandardScaler
    threshold: float
    score_mean: float
    score_std: float
    feature_names: list[str]
    train_end: pd.Timestamp
    metadata: dict

    def raw_scores(self, features: pd.DataFrame) -> pd.Series:
        matrix = self.scaler.transform(features[self.feature_names])
        return pd.Series(-self.model.score_samples(matrix), index=features.index, name="raw_score")

    def suspicion(self, features: pd.DataFrame) -> pd.Series:
        """Normalise the anomaly score to a z-like scale (0 = normal, >3 = unusual)."""
        raw = self.raw_scores(features)
        return ((raw - self.score_mean) / max(self.score_std, 1e-9)).rename("ml")

    def is_alarm(self, features: pd.DataFrame, cfg: Settings) -> pd.Series:
        return self.suspicion(features) > cfg.ml_level


def build_features(clean: pd.DataFrame, sensor_types: pd.Series, cfg: Settings) -> pd.DataFrame:
    """Turn the cleaned wide table into the multivariate features used by the model.

    Features are the directional z-scores of every sensor, their short/long
    rolling means, the maximum absolute z-score and the number of missing
    sensors at that timestamp.
    """
    z = suspicion_score(clean, sensor_types, cfg)
    missing = z.isna().sum(axis=1).rename("missing_sensors")
    z = z.fillna(0.0)

    parts = [z.add_prefix("z_")]
    for window in ROLLING_WINDOWS:
        parts.append(z.rolling(window, min_periods=1).mean().add_prefix(f"mean{window}_"))
    parts.append(z.abs().max(axis=1).rename("abs_max"))
    parts.append(missing)

    features = pd.concat(parts, axis=1)
    features = features.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    features.index.name = "timestamp"
    return features


def train_detector(
    clean: pd.DataFrame,
    sensor_types: pd.Series,
    cfg: Settings,
    *,
    n_estimators: int | None = None,
    contamination: float | None = None,
    random_state: int = 42,
) -> MLDetector:
    """Fit the scaler and Isolation Forest on the normal period only."""
    features = build_features(clean, sensor_types, cfg)
    train = features.index < cfg.train_end
    if not train.any():
        raise ValueError("no training rows before cfg.train_end")

    scaler = StandardScaler().fit(features.loc[train])
    matrix = scaler.transform(features.loc[train])
    model = IsolationForest(
        n_estimators=n_estimators or cfg.ml_estimators,
        contamination=contamination if contamination is not None else cfg.ml_contamination,
        random_state=random_state,
        n_jobs=-1,
    ).fit(matrix)

    raw = -model.score_samples(matrix)
    threshold = float(np.quantile(raw, 1.0 - (contamination if contamination is not None else cfg.ml_contamination)))
    metadata = {
        "model": "IsolationForest",
        "library": "scikit-learn",
        "n_estimators": int(model.n_estimators),
        "contamination": float(model.contamination),
        "random_state": random_state,
        "train_end": str(cfg.train_end.date()),
        "n_train_rows": int(train.sum()),
        "n_features": int(features.shape[1]),
        "rolling_windows": list(ROLLING_WINDOWS),
        "threshold": threshold,
        "score_mean": float(raw.mean()),
        "score_std": float(raw.std(ddof=0)),
        "feature_names": list(features.columns),
    }
    return MLDetector(model, scaler, threshold, float(raw.mean()), float(raw.std(ddof=0)),
                      list(features.columns), cfg.train_end, metadata)


def save_detector(detector: MLDetector, folder: str | Path = MODEL_DIR) -> Path:
    """Persist the estimator (joblib) and its metadata (JSON)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    model_path = folder / MODEL_PATH.name
    meta_path = folder / METADATA_PATH.name
    joblib.dump(detector, model_path, compress=3)
    meta_path.write_text(json.dumps(detector.metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return model_path


def load_detector(folder: str | Path = MODEL_DIR) -> MLDetector:
    path = Path(folder) / MODEL_PATH.name
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `python scripts/train_ml.py` first")
    return joblib.load(path)


def load_or_train(clean: pd.DataFrame, sensor_types: pd.Series, cfg: Settings) -> MLDetector:
    """Load the versioned artifact when present, otherwise train a temporary model."""
    try:
        return load_detector()
    except FileNotFoundError:
        return train_detector(clean, sensor_types, cfg)


def _episodes(is_on: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    episode_id = (is_on != is_on.shift()).cumsum()
    return [(g.index.min(), g.index.max()) for _, g in is_on[is_on].groupby(episode_id[is_on])]


def _top_sensors(features: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> list[str]:
    z_columns = [c for c in features.columns if c.startswith("z_")]
    window = features.loc[start:end, z_columns]
    if window.empty:
        return []
    strength = window.abs().max()
    return [c.removeprefix("z_") for c in strength.sort_values(ascending=False).index[:5]]


def ml_watch(
    clean: pd.DataFrame,
    sensor_types: pd.Series,
    cfg: Settings,
    detector: MLDetector | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return ML alarms and a one-column suspicion score table.

    The detector is loaded from ``models/`` when available; otherwise a temporary
    model is fitted so notebooks/tests still work on a fresh clone.
    """
    detector = detector or load_or_train(clean, sensor_types, cfg)
    features = build_features(clean, sensor_types, cfg)
    suspicion = detector.suspicion(features)
    too_high = suspicion > cfg.ml_level
    alarm = too_high & too_high.shift(1, fill_value=False)

    rows = []
    for start, end in _episodes(alarm):
        strength = suspicion.loc[start:end].max()
        rows.append({
            "watch": "ml",
            "start": start,
            "end": end,
            "sensors": _top_sensors(features, start, end),
            "max_suspicion": round(float(strength), 1),
        })

    scores = suspicion.to_frame()
    return pd.DataFrame(rows, columns=ALARM_COLUMNS), scores
