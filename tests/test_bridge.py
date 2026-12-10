"""The bridge subsystem finds both damage scenarios and ignores the truck."""
import pandas as pd

from infrasentinel.bridge import bridge_metrics, clean_bridge, load_bridge, run_bridge


def test_bridge_finds_both_damage_events(result):
    bridge = result.bridge
    assert bridge is not None
    assert set(bridge.incidents["component"]) == {"span 2", "pier 2"}
    span = bridge.incidents[bridge.incidents["component"] == "span 2"].iloc[0]
    pier = bridge.incidents[bridge.incidents["component"] == "pier 2"].iloc[0]
    assert pd.Timestamp("2026-03-20") <= span["first_alarm"] <= pd.Timestamp("2026-03-27")
    assert pd.Timestamp("2026-04-08 02:00") <= pier["first_alarm"] <= pd.Timestamp("2026-04-08 06:00")


def test_bridge_ignores_the_heavy_truck(result):
    metrics = bridge_metrics(result.bridge)
    assert metrics["damage_events"] == metrics["damage_detected"] == 2
    assert metrics["non_damage_ignored"] == 1


def test_bridge_raises_critical_jobs(result):
    jobs = result.bridge.jobs
    assert not jobs.empty
    assert (jobs["level"] == "critical").any()
    assert jobs["deadline"].notna().all()


def test_clean_bridge_removes_invalid_values():
    sensors, raw, _ = load_bridge("data")
    clean = clean_bridge(raw, sensors)
    for sensor in [s for s in raw.columns if s != "TMP1"]:
        limits = sensors.set_index("sensor_id").loc[sensor]
        valid = clean[sensor].dropna()
        assert valid.between(limits["valid_min"], limits["valid_max"]).all()


def test_bridge_is_deterministic():
    a, b = run_bridge("data"), run_bridge("data")
    pd.testing.assert_frame_equal(a.incidents, b.incidents)
    pd.testing.assert_frame_equal(a.timeline, b.timeline)
