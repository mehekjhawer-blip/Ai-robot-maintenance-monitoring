"""Simple descriptive statistics and chart helpers for dashboard pages."""

from statistics import fmean


METRICS = {
    "Motor temperature": ("motor_temperature", "°C"),
    "Motor current": ("motor_current", "A"),
    "Battery voltage": ("battery_voltage", "V"),
    "Battery SOC": ("battery_soc", "%"),
}


def statistics(readings, field):
    values = [getattr(reading, field) for reading in readings if getattr(reading, field) is not None]
    if not values:
        return None
    return {
        "Current": values[-1],
        "Average": fmean(values),
        "Minimum": min(values),
        "Maximum": max(values),
    }
