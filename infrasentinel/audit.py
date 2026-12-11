"""Audit trail and human approval gate.

The agent never dispatches a field team by itself in this MVP. Every run can be
recorded and every emergency must be approved by a named reviewer before it is
considered actionable. The log is append-only JSON Lines, easy to inspect and
easy to ship to a SIEM later.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:  # pragma: no cover
    from infrasentinel.agent import AgentResult

DEFAULT_LOG = Path("logs") / "audit.jsonl"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class AuditLog:
    path: Path = DEFAULT_LOG
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def _append(self, action: str, **payload) -> dict:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": _now(), "run_id": self.run_id, "action": action, **payload}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, default=str) + "\n")
        return entry

    def record_run(self, result: AgentResult, until: pd.Timestamp | None = None) -> dict:
        incidents = result.incidents
        return self._append(
            "run",
            until=str(until) if until is not None else None,
            ml_used=result.ml_used,
            incidents=int(len(incidents)),
            critical=int((incidents.get("level", pd.Series(dtype=str)) == "critical").sum()),
            emergencies=int(len(result.emergencies)),
            plan_jobs=int(len(result.plan)),
            bridge_incidents=int(len(result.bridge.incidents)) if result.bridge is not None else 0,
        )

    def approve(self, reviewer: str, note: str = "") -> dict:
        if not reviewer.strip():
            raise ValueError("a named reviewer is required")
        return self._append("approval", reviewer=reviewer.strip(), note=note.strip())

    def read(self) -> pd.DataFrame:
        if not self.path.exists():
            return pd.DataFrame(columns=["ts", "run_id", "action"])
        rows = [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return pd.DataFrame(rows)
