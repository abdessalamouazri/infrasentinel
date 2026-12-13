"""End-to-end metrics used in the report are reproducible."""
from infrasentinel.evaluation import false_alarms, grade


def test_three_labelled_leaks_are_graded(result):
    grading = grade(result)
    assert len(grading) == 3
    assert grading["detected"].all()
    assert (grading["rank"] == 1).all()


def test_at_most_one_false_alarm(result):
    assert len(false_alarms(result)) <= 1


def test_bridge_metrics_are_consistent(result):
    from infrasentinel.bridge import bridge_metrics
    metrics = bridge_metrics(result.bridge)
    assert metrics["damage_detected"] == metrics["damage_events"] == 2
    assert metrics["non_damage_ignored"] == 1
