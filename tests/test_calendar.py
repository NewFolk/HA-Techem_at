"""Calendar history contract tests."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from custom_components.techem.calendar import monthly_changes, parse_dated


def _reading(day, value, kind="TSS", reset=False):
    return {
        "readingDate": int(
            datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp() * 1000
        ),
        "reading": value,
        "readingType": kind,
        "reset": reset,
    }


def _item(readings):
    return {
        "listOfMeters": [{"messgeraetenummer2": "meter1", "measurementUnit": "Einh"}],
        "lastReading": _reading("2027-01-01", 0),
        "readings": readings,
    }


def test_exact_date_and_archive_only():
    day = date(2026, 12, 1)
    assert not parse_dated([_item([])], day)
    valid = _reading("2026-12-01", 56)
    assert parse_dated([_item([_reading("2027-01-01", 0), valid])], day) == {
        "METER1": {"unit": "Einh", "value": 56},
    }
    assert not parse_dated([_item([valid, _reading("2026-12-01", 57)])], day)
    assert not parse_dated([_item([valid]), _item([valid])], day)


def test_rollover_needs_old_cycle_closing():
    snapshots = {
        day: {"M": {"unit": "Einh", "value": value}}
        for day, value in {
            "2025-11-01": 100,
            "2025-12-01": 130,
            "2026-01-01": 0,
            "2026-02-01": 15,
        }.items()
    }
    expected = {date(2025, 11, 1): Decimal(30), date(2026, 1, 1): Decimal(15)}
    assert monthly_changes(snapshots, "M", "Einh") == expected
    closing = date(2025, 12, 31)
    assert not parse_dated([_item([_reading(str(closing), 160, "A")])], closing)
    snapshots[str(closing)] = {"M": {"unit": "Einh", "value": 160}}
    assert monthly_changes(snapshots, "M", "Einh") == expected | {
        date(2025, 12, 1): Decimal(30),
    }


def test_water_uses_next_month_not_annual_closing():
    snapshots = {
        "2026-12-01": {"W": {"unit": "m³", "value": 10.101}},
        "2026-12-31": {"W": {"unit": "m³", "value": 12}},
        "2027-01-01": {"W": {"unit": "m³", "value": 12.976}},
    }
    assert monthly_changes(snapshots, "W", "m³") == {
        date(2026, 12, 1): Decimal("2.875"),
    }
    snapshots["2027-01-01"]["W"]["value"] = 0
    assert not monthly_changes(snapshots, "W", "m³")


@pytest.fixture
def mock_recorder_before_hass(recorder_db_url):
    """Prepare Recorder storage before the Home Assistant fixture."""


async def test_archive_import_monthly_recorder(recorder_mock, hass):
    """Late closing is backdated and repeated imports cannot double-count."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch

    from homeassistant.components.recorder.statistics import statistics_during_period
    from pytest_homeassistant_custom_component.components.recorder.common import (
        async_wait_recording_done,
    )

    from custom_components.techem.history import TechemHistory, statistic_id

    meter = SimpleNamespace(measurement_unit="Einh", device_name="Heat")
    data = SimpleNamespace(meters={"M": meter})
    runtime = SimpleNamespace(coordinator=SimpleNamespace(data=data))
    entry = SimpleNamespace(
        entry_id="test", data={"unit_id": "unit"}, runtime_data=runtime
    )
    state = {
        "attempts": {
            month.isoformat(): "2026-02-02"
            for month in [
                *(date(2025, i, 1) for i in range(1, 13)),
                date(2025, 12, 31),
                date(2026, 1, 1),
                date(2026, 2, 1),
            ]
        },
        "snapshots": {
            day: {"M": {"unit": "Einh", "value": value}}
            for day, value in {
                "2025-11-01": 100,
                "2025-12-01": 130,
                "2025-12-31": 160,
                "2026-01-01": 0,
                "2026-02-01": 15,
            }.items()
        },
    }
    for _ in range(2):
        history = TechemHistory(hass, entry)
        with patch.object(history.store, "async_load", AsyncMock(return_value=state)):
            await history._async_sync(date(2026, 2, 2))
            await async_wait_recording_done(hass)
    sid = statistic_id("unit", "M")
    query = await hass.async_add_executor_job(
        statistics_during_period,
        hass,
        datetime(2025, 11, 1, tzinfo=UTC),
        datetime(2026, 2, 1, tzinfo=UTC),
        {sid},
        "month",
        None,
        {"change"},
    )
    assert [point["change"] for point in query[sid]] == [30, 30, 15]


async def test_manual_archive_coverage(monkeypatch, hass):
    """Report gaps and reuse confirmed readings without fetching them again."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch

    from custom_components.techem.history import TechemHistory, statistic_id

    assert statistic_id("unit", "M").startswith("techem_at:")
    meter = SimpleNamespace(measurement_unit="Einh", device_name="Heat")
    data = SimpleNamespace(meters={"M": meter})
    runtime = SimpleNamespace(coordinator=SimpleNamespace(data=data))
    entry = SimpleNamespace(
        entry_id="test", data={"unit_id": "unit"}, runtime_data=runtime
    )
    history = TechemHistory(hass, entry)
    state = {
        "snapshots": {
            "2025-11-01": {"M": {"unit": "Einh", "value": 20}},
            "2025-12-01": {"M": {"unit": "Einh", "value": 35}},
        },
    }
    monkeypatch.setattr(
        "custom_components.techem.history.async_add_external_statistics",
        lambda *_: None,
    )
    with patch.object(history.store, "async_load", AsyncMock(return_value=state)):
        result = await history.async_import(date(2025, 11, 1), date(2025, 11, 1))
    assert result == {
        "months": {"2025-11": {"confirmed": 1, "missing_meters": []}},
        "attempted_dates": [],
    }
    assert history.latest["M"][0] == 15
    assert history.latest["M"][1]["period"] == "2025-11"
