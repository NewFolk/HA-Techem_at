"""Calendar consumption derived from exact-date Austrian portal readings."""

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal
from typing import Any

from .models import normalize_reading, parse_reading_date

UNITS = {"Einh", "m³"}


def month_shift(month: date, offset: int) -> date:
    """Return the first day of a month relative to the given month."""
    year, index = divmod(month.year * 12 + month.month - 1 + offset, 12)
    return date(year, index + 1, 1)


def parse_dated(payload: Any, day: date) -> dict[str, dict]:
    """Accept unambiguous exact-date readings; never fall back to lastReading."""
    if not isinstance(payload, list):
        return {}
    kind = "TSS" if day.day == 1 else "A"
    expected_reset = kind == "A"
    results = {}
    seen = set()
    for item in payload:
        if not isinstance(item, dict):
            continue
        meters = item.get("listOfMeters")
        readings = item.get("readings")
        if not isinstance(meters, list) or not isinstance(readings, list):
            continue
        # The reading list is device-level; do not guess its meter on replacement.
        if len(meters) != 1 or not isinstance(meter := meters[0], dict):
            continue
        serial = meter.get("messgeraetenummer2") or item.get("messgeraetenummer2")
        unit = meter.get("measurementUnit")
        if not isinstance(serial, str) or not serial.strip() or unit not in UNITS:
            continue
        serial = serial.strip().upper()
        if serial in seen:
            results.pop(serial, None)
            continue
        seen.add(serial)
        values = set()
        for reading in readings:
            if not isinstance(reading, dict) or reading.get("readingType") != kind:
                continue
            if reading.get("reset") is not expected_reset:
                continue
            raw = reading.get("reading")
            try:
                stamp = parse_reading_date(reading.get("readingDate"))
                value = normalize_reading(raw)
            except (ValueError, OverflowError, OSError):
                continue
            if (
                stamp
                and stamp.date() == day
                and not isinstance(raw, bool)
                and isinstance(value, int | float)
                and math.isfinite(value)
                and value >= 0
            ):
                values.add(value)
        if len(values) == 1:
            results[serial] = {"value": values.pop(), "unit": unit}
    return results


def monthly_changes(
    snapshots: dict[str, dict], meter: str, unit: str
) -> dict[date, Decimal]:
    """Compute verified intervals; unknowns stay gaps, not zero consumption."""
    changes = {}
    for key in sorted(snapshots):
        start = date.fromisoformat(key)
        if start.day != 1:
            continue
        first = snapshots[key].get(meter)
        end = month_shift(start, 1)
        if unit == "Einh" and start.month == 12:
            end = date(start.year, 12, 31)
        last = snapshots.get(end.isoformat(), {}).get(meter)
        if not first or not last or first["unit"] != unit or last["unit"] != unit:
            continue
        delta = Decimal(str(last["value"])) - Decimal(str(first["value"]))
        if delta >= 0:
            changes[start] = delta
    return changes
