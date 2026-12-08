"""Planning: deadlines, escalation and working hours."""
import pandas as pd

from infrasentinel.config import Settings
from infrasentinel.jobs import next_working_time


def test_every_emergency_meets_its_deadline(result):
    assert result.emergencies["deadline_met"].all()


def test_saturday_alarm_is_escalated(result):
    saturday = result.emergencies[result.emergencies["created"].dt.dayofweek == 5]
    assert (saturday["team"] == "on-call (escalated)").all()


def test_week_plan_meets_deadlines_and_hours(result):
    plan = result.plan
    assert not plan.empty and plan["deadline_met"].all()
    assert (plan["start"].dt.hour >= 8).all() and (plan["end"] <= plan["start"].dt.normalize() + pd.Timedelta("16h")).all()


def test_uncertain_alarm_gets_a_survey_not_a_repair(result):
    uncertain = result.plan[result.plan["source"] == "I04"]
    assert set(uncertain["kind"]) == {"survey"}


def test_next_working_time_skips_the_weekend():
    saturday = pd.Timestamp("2026-04-18 06:15")
    assert next_working_time(saturday, Settings()) == pd.Timestamp("2026-04-20 08:00")
