"""All the agent's settings in one place (Config object pattern).

Changing a threshold means changing one line here, never hunting through the code.
"""
from dataclasses import dataclass, field

import pandas as pd


@dataclass(frozen=True)
class Place:
    """A sensitive place near the network (GIS layer)."""

    name: str
    kind: str
    weight: float
    near_node: str
    north_m: float = 0
    east_m: float = 0


DEFAULT_PLACES = (
    Place("Hospital", "hospital", 1.0, "N14", 80, 120),
    Place("Primary school", "school", 0.7, "N08", -90, 60),
    Place("High school", "school", 0.7, "N17", 70, -100),
    Place("Market", "market", 0.5, "N02", 100, 50),
)


@dataclass(frozen=True)
class Settings:
    # cleaning
    step: str = "15min"
    frozen_window: int = 12          # 12 x 15 min = 3 h without any change
    max_gap: int = 4                 # fill holes up to 4 x 15 min = 1 h

    # detection
    train_end: pd.Timestamp = pd.Timestamp("2026-03-11")
    fast_level: float = 5.0
    night_level: float = 6.0
    merge_gap: pd.Timedelta = pd.Timedelta("24h")

    # machine learning (Isolation Forest second opinion)
    ml_level: float = 4.0          # z-like anomaly score threshold
    ml_contamination: float = 0.005
    ml_estimators: int = 200

    # bridge (notebook 7)
    bridge_train_end: pd.Timestamp = pd.Timestamp("2026-03-15")

    # localisation
    reach_m: float = 600
    heard: float = 5
    quiet: float = 2
    bonus: float = 0.5
    penalty: float = 0.3
    sharpness: float = 10

    # risk
    places: tuple = DEFAULT_PLACES
    main_road: tuple = ("N06", "N07", "N08", "N09", "N10")
    road_weight: float = 0.6
    impact_range_m: float = 200
    levels: tuple = ((50, "critical", "send a team now (< 4 h)"),
                     (25, "high", "repair within 48 h"),
                     (10, "medium", "inspect within 2 weeks"),
                     (0, "low", "no visit, keep watching"))

    # planning
    depot: str = "N01"
    teams: tuple = ("Team 1", "Team 2")
    speed_m_per_min: float = 250
    work_hours: tuple = (8, 16)
    preventive_level: float = 30
    deadlines: dict = field(default_factory=lambda: {
        "critical": pd.Timedelta("4h"), "high": pd.Timedelta("48h"),
        "medium": pd.Timedelta("14D"), "low": pd.Timedelta("30D")})
