"""Shared telemetry model used by ROS 2 and CSV adapters."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class TelemetryReading:
    timestamp: datetime
    linear_speed: Optional[float]
    angular_speed: Optional[float]
    motor_current: Optional[float]
    motor_temperature: Optional[float]
    battery_voltage: Optional[float]
    battery_soc: Optional[float]


@dataclass(frozen=True)
class ConditionAssessment:
    """Optional future AI output; no assessment is produced by this dashboard."""

    status: Optional[str] = None
    confidence: Optional[float] = None
    reason: Optional[str] = None
    recommendation: Optional[str] = None
    anomaly_score: Optional[float] = None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
