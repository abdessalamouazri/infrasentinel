"""The Isolation Forest is a confirmation layer, not an incident generator."""
import numpy as np
import pandas as pd

from infrasentinel.ml import load_detector


def test_model_metadata_and_reload():
    detector = load_detector("models")
    meta = detector.metadata
    assert meta["n_features"] == 62
    assert meta["n_estimators"] == 200
    assert 0 < meta["contamination"] < 0.1
    neutral = pd.DataFrame(np.zeros((1, meta["n_features"])), columns=detector.feature_names,
                           index=pd.DatetimeIndex(["2026-01-01"], name="timestamp"))
    raw = detector.raw_scores(neutral)
    assert isinstance(raw, pd.Series)
    assert np.isfinite(raw).all()


def test_ml_confirms_every_real_leak(result):
    assert result.ml_used
    assert "ml_score" in result.incidents
    assert result.incidents["ml_score"].notna().all()
    assert (result.incidents["ml_score"] > 0).all()


def test_ml_never_invents_an_incident(result):
    statistical = result.alarms[result.alarms["watch"].isin(["fast", "night"])]
    ml = result.alarms[result.alarms["watch"] == "ml"]
    assert len(ml) < 100
    for alarm in ml.itertuples():
        close = ((statistical["start"] <= alarm.end + pd.Timedelta("2h")) &
                 (statistical["end"] >= alarm.start - pd.Timedelta("2h")))
        assert close.any()


def test_ml_score_is_finite(result):
    values = result.incidents["ml_score"].dropna().to_numpy(dtype=float)
    assert np.isfinite(values).all()
    assert (values >= 0).all()
