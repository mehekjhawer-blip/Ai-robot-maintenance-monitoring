"""
Shared feature engineering for robot maintenance telemetry.

The model consumes the current sensor values plus short-term trends.
At 5 Hz, a 25-sample window is approximately 5 seconds.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

RAW = [
    "linear_speed", "angular_speed", "motor_current",
    "motor_temperature", "battery_voltage", "battery_soc"
]

def make_features(df: pd.DataFrame, window: int = 25) -> pd.DataFrame:
    x = df.copy()
    x = x.sort_values("timestamp").reset_index(drop=True)

    # First derivatives: change per second.
    t = x["timestamp"].astype(float)
    dt = t.diff().replace(0, np.nan).fillna(0.2).clip(lower=0.05)
    for c in ["motor_current", "motor_temperature", "battery_voltage", "battery_soc"]:
        x[c + "_rate"] = x[c].diff().fillna(0.0) / dt

    # Physically meaningful relationships.
    speed = x["linear_speed"].abs() + 0.05
    x["current_per_speed"] = x["motor_current"] / speed
    x["thermal_load"] = x["motor_current"] ** 2
    x["power_proxy"] = x["motor_current"] * x["battery_voltage"]

    # Rolling behavior catches sustained degradation, not just spikes.
    for c in RAW:
        r = x[c].rolling(window, min_periods=1)
        x[c + "_mean"] = r.mean()
        x[c + "_std"] = r.std().fillna(0.0)
        x[c + "_min"] = r.min()
        x[c + "_max"] = r.max()

    return x.replace([np.inf, -np.inf], np.nan).fillna(0.0)

FEATURE_COLUMNS = [
    c for c in [
        *RAW,
        "motor_current_rate", "motor_temperature_rate",
        "battery_voltage_rate", "battery_soc_rate",
        "current_per_speed", "thermal_load", "power_proxy",
        *[f"{c}_{stat}" for c in RAW for stat in ("mean","std","min","max")]
    ]
]
