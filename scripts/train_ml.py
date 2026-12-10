#!/usr/bin/env python
"""Train and version the Isolation Forest detector.

Usage:
    python scripts/train_ml.py
    mlflow ui --backend-store-uri file:./mlruns   # inspect the run locally
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import mlflow
import mlflow.sklearn
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from infrasentinel import CsvRepository, run_agent  # noqa: E402
from infrasentinel.cleaning import clean_readings  # noqa: E402
from infrasentinel.config import Settings  # noqa: E402
from infrasentinel.evaluation import false_alarms, grade  # noqa: E402
from infrasentinel.ml import build_features, save_detector, train_detector  # noqa: E402


def main() -> int:
    cfg = Settings()
    repository = CsvRepository(ROOT / "data")
    data = repository.load()
    sensor_types = data.sensors.set_index("sensor_id")["type"]
    cleaned = clean_readings(data.readings, data.sensors, cfg)

    detector = train_detector(cleaned.clean, sensor_types, cfg)
    model_path = save_detector(detector, ROOT / "models")
    features = build_features(cleaned.clean, sensor_types, cfg)
    train_scores = detector.raw_scores(features[features.index < cfg.train_end])

    # Evaluate the end-to-end agent with the freshly saved model.
    result = run_agent(repository, cfg=cfg, use_ml=True)
    grading = grade(result)
    false = false_alarms(result)

    metrics = {
        "leaks_detected": int(grading["detected"].sum()),
        "leaks_total": int(len(grading)),
        "true_pipe_rank_1": int((grading["rank"] == 1).sum()),
        "false_alarms": int(len(false)),
        "ml_alarms": int((result.alarms["watch"] == "ml").sum()),
        "train_score_mean": float(train_scores.mean()),
        "train_score_std": float(train_scores.std(ddof=0)),
        "threshold": float(detector.threshold),
        "normalised_threshold": float((detector.threshold - detector.score_mean) / detector.score_std),
    }

    mlflow.set_tracking_uri(f"file:{ROOT / 'mlruns'}")
    mlflow.set_experiment("infrasentinel-water")
    with mlflow.start_run(run_name="isolation-forest-water") as run:
        mlflow.log_params({
            "model": "IsolationForest",
            "n_estimators": detector.metadata["n_estimators"],
            "contamination": detector.metadata["contamination"],
            "random_state": detector.metadata["random_state"],
            "train_end": str(cfg.train_end.date()),
            "n_features": detector.metadata["n_features"],
            "ml_level": cfg.ml_level,
        })
        mlflow.log_metrics(metrics)
        mlflow.log_artifact(str(model_path), artifact_path="artifact")
        mlflow.log_artifact(str(ROOT / "models" / "MODEL.json"), artifact_path="artifact")
        pipeline = Pipeline([("scaler", detector.scaler), ("isolation_forest", detector.model)])
        mlflow.sklearn.log_model(pipeline, artifact_path="model",
                                 registered_model_name="infrasentinel-isolation-forest")
        (ROOT / "models" / "LAST_RUN.json").write_text(
            json.dumps({"run_id": run.info.run_id, "metrics": metrics}, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"model": str(model_path), "run_id": run.info.run_id, "metrics": metrics}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
