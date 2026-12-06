"""Command line: python -m infrasentinel [--until 2026-03-25]"""
import argparse
import sys

import pandas as pd

from infrasentinel import CsvRepository, run_agent
from infrasentinel.evaluation import false_alarms, grade


def main() -> int:
    parser = argparse.ArgumentParser(prog="infrasentinel")
    parser.add_argument("--data", default="data", help="folder with the CSV files")
    parser.add_argument("--until", help="analyse data up to this date (replay)")
    args = parser.parse_args()

    until = pd.Timestamp(args.until) if args.until else None
    r = run_agent(CsvRepository(args.data), until=until)
    pd.set_option("display.width", 160)
    print("INCIDENTS\n", r.incidents[["incident_id", "kind", "start", "main_pipe", "risk", "level"]], "\n")
    print("EMERGENCIES\n", r.emergencies[["source", "job", "team", "arrive", "deadline_met"]], "\n")
    print(f"PLAN (week of {r.plan_start:%d %b})\n", r.plan[["team", "start", "end", "job"]], "\n")
    print("GRADING\n", grade(r))
    print("false alarms:", list(false_alarms(r)["incident_id"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
