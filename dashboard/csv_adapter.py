"""Read and validate the existing maintenance logger CSV format."""

import csv
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import List

try:
    from .telemetry import TelemetryReading
except ImportError:  # Also support ``streamlit run dashboard/app.py``.
    from telemetry import TelemetryReading


REQUIRED_COLUMNS = (
    "timestamp",
    "linear_speed",
    "angular_speed",
    "motor_current",
    "motor_temperature",
    "battery_voltage",
    "battery_soc",
)


class CsvDataError(ValueError):
    """Raised when the historical telemetry file cannot be used."""


def load_csv(path: Path) -> List[TelemetryReading]:
    if not path.is_file():
        raise CsvDataError(f"Historical data file not found: {path}")

    readings = []
    try:
        with path.open("r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise CsvDataError("The CSV file is empty or has no header row.")
            missing = [column for column in REQUIRED_COLUMNS if column not in reader.fieldnames]
            if missing:
                raise CsvDataError("CSV is missing required columns: " + ", ".join(missing))

            for line_number, row in enumerate(reader, start=2):
                try:
                    epoch = float(row["timestamp"])
                    values = {column: float(row[column]) for column in REQUIRED_COLUMNS[1:]}
                    if not math.isfinite(epoch) or not all(math.isfinite(value) for value in values.values()):
                        raise ValueError("values must be finite numbers")
                    timestamp = datetime.fromtimestamp(epoch, tz=timezone.utc)
                except (TypeError, ValueError, OverflowError, OSError) as exc:
                    raise CsvDataError(f"Invalid value on CSV line {line_number}: {exc}") from exc
                readings.append(TelemetryReading(timestamp=timestamp, **values))
    except (OSError, UnicodeError, csv.Error) as exc:
        raise CsvDataError(f"Could not read historical data: {exc}") from exc

    if not readings:
        raise CsvDataError("The CSV file contains no telemetry readings.")
    return sorted(readings, key=lambda reading: reading.timestamp)
