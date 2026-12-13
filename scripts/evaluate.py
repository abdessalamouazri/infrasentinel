#!/usr/bin/env python
"""Reproduce the end-to-end evaluation and write results/ (DVC stage)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from infrasentinel import CsvRepository, run_agent  # noqa: E402
from infrasentinel.bridge import bridge_metrics  # noqa: E402
from infrasentinel.evaluation import false_alarms, grade  # noqa: E402


def metrics(result) -> dict:
    grading = grade(result)
    false = false_alarms(result)
    bridge = bridge_metrics(result.bridge) if result.bridge is not None else {}
    return {
        "leaks_total": len(grading),
        "leaks_detected": int(grading["detected"].sum()),
        "true_pipe_rank_1": int((grading["rank"] == 1).sum()),
        "false_alarms": len(false),
        "incidents": len(result.incidents),
        "critical_incidents": int((result.incidents["level"] == "critical").sum()),
        "emergencies": len(result.emergencies),
        "plan_jobs": len(result.plan),
        "ml_alarms": int((result.alarms["watch"] == "ml").sum()),
        "bridge": bridge,
    }


def main() -> int:
    repository = CsvRepository(ROOT / "data")
    l3 = run_agent(repository, use_ml=True)
    l2 = run_agent(repository, use_ml=False, include_bridge=False)
    report = {
        "l2_statistical": metrics(l2),
        "l3_ml_confirmation": metrics(l3),
        "grading": grade(l3).assign(delay=lambda d: d["delay"].astype(str)).to_dict("records"),
        "false_alarms": false_alarms(l3)[["incident_id", "main_pipe", "risk", "level"]].to_dict("records")
        if len(false_alarms(l3)) else [],
    }

    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "evaluation.json").write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    grade(l3).to_csv(results / "grading.csv", index=False)
    l3.incidents.to_csv(results / "incidents.csv", index=False)
    l3.plan.to_csv(results / "plan.csv", index=False)
    l3.emergencies.to_csv(results / "emergencies.csv", index=False)
    if l3.bridge is not None:
        l3.bridge.incidents.to_csv(results / "bridge_incidents.csv", index=False)
        l3.bridge.jobs.to_csv(results / "bridge_jobs.csv", index=False)
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
