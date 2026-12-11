"""The audit log is append-only and the approval gate requires a name."""
import pandas as pd
import pytest

from infrasentinel.audit import AuditLog


def test_run_and_approval_are_appended(tmp_path, result):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.record_run(result, pd.Timestamp("2026-04-30"))
    log.approve("Mouad Berrami", "checked the burst")
    frame = log.read()
    assert list(frame["action"]) == ["run", "approval"]
    assert set(frame["run_id"]) == {log.run_id}
    approval = frame[frame["action"] == "approval"].iloc[0]
    assert approval["reviewer"] == "Mouad Berrami"


def test_approval_requires_a_reviewer(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    with pytest.raises(ValueError):
        log.approve("   ")
    assert log.read().empty


def test_missing_log_is_an_empty_frame(tmp_path):
    assert AuditLog(tmp_path / "nope.jsonl").read().empty
