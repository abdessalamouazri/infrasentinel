"""The whole agent on the simulated network (integration tests, checked against the answer key)."""
from infrasentinel.evaluation import false_alarms, grade


def test_every_real_leak_is_detected(result):
    g = grade(result)
    assert len(g) == 3
    assert g["detected"].all()


def test_true_pipe_is_ranked_first(result):
    assert (grade(result)["rank"] == 1).all()


def test_sudden_leaks_found_within_one_hour(result):
    g = grade(result)
    sudden = g[g["type"] != "slow_leak"]
    assert (sudden["delay"].dt.total_seconds() <= 3600).all()


def test_at_most_one_false_alarm_and_ranked_last(result):
    fa = false_alarms(result)
    assert len(fa) <= 1
    if len(fa):
        assert fa["risk"].iloc[0] == result.incidents["risk"].min()


def test_burst_is_critical(result):
    first = result.incidents.iloc[0]
    assert first["main_pipe"] == "P08" and first["level"] == "critical"


def test_broken_sensors_become_tasks(result):
    assert set(result.maintenance["sensor_id"]) >= {"S05", "A07"}
