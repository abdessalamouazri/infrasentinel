"""Command line: python -m infrasentinel [--until 2026-03-25] [--approve --reviewer NAME]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from infrasentinel import CsvRepository, run_agent
from infrasentinel.audit import AuditLog
from infrasentinel.bridge import bridge_metrics
from infrasentinel.evaluation import false_alarms, grade
from infrasentinel.repository import DataError


def main() -> int:
    parser = argparse.ArgumentParser(prog="infrasentinel")
    parser.add_argument("--data", default="data", help="folder with the CSV files")
    parser.add_argument("--until", help="analyse data up to this date (replay)")
    parser.add_argument("--no-ml", action="store_true", help="run the statistical baseline only")
    parser.add_argument("--no-bridge", action="store_true", help="skip the bridge subsystem")
    parser.add_argument("--audit-log", default="logs/audit.jsonl", help="append-only JSONL audit log")
    parser.add_argument("--approve", action="store_true", help="approve emergency dispatch (human gate)")
    parser.add_argument("--reviewer", default="", help="name of the human approving the action")
    parser.add_argument("--note", default="", help="approval note")
    args = parser.parse_args()

    try:
        until = pd.Timestamp(args.until) if args.until else None
        result = run_agent(CsvRepository(args.data), until=until,
                           use_ml=not args.no_ml, include_bridge=not args.no_bridge)
    except (DataError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    pd.set_option("display.width", 160)
    print("INCIDENTS\n", result.incidents[["incident_id", "kind", "start", "main_pipe", "ml_score", "risk", "level"]], "\n")
    print("EMERGENCIES\n", result.emergencies[["source", "job", "team", "arrive", "deadline_met"]], "\n")
    print(f"PLAN (week of {result.plan_start:%d %b})\n", result.plan[["team", "start", "end", "job"]], "\n")
    print("GRADING\n", grade(result))
    print("false alarms:", list(false_alarms(result)["incident_id"]))
    if result.bridge is not None:
        print("BRIDGE\n", result.bridge.incidents[["incident_id", "component", "first_alarm"]], "\n")
        print("bridge metrics:", bridge_metrics(result.bridge), "\n")

    audit = AuditLog(Path(args.audit_log))
    audit.record_run(result, until)
    if args.approve:
        try:
            audit.approve(args.reviewer, args.note)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"APPROVED by {args.reviewer}: emergencies marked actionable (audit run {audit.run_id})")
    else:
        print(f"DRY RUN: no emergency dispatched. Use --approve --reviewer NAME "
              f"to record a human decision (audit run {audit.run_id}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
