"""Persistent, rate-limited archive sync, isolated from the live poll."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import aiohttp
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import slugify

from .api import DEFAULT_HEADERS, TechemClient
from .calendar import UNITS, month_shift, monthly_changes, parse_dated
from .const import CONF_UNIT_ID
from .data import TechemConfigEntry
from .exceptions import TechemError

_LOGGER = logging.getLogger(__name__)
_WINDOW_MONTHS = 13
_BATCH_SIZE = 4
_AUSTRIA = ZoneInfo("Europe/Vienna")


class TechemHistory:
    """Maintain an archive independent of the live sensor lifecycle."""

    def __init__(self, hass: HomeAssistant, entry: TechemConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store = Store[dict](hass, 1, f"techem.calendar.{entry.entry_id}")
        self.status: dict = {}
        self._published: dict = {}

    async def async_run(self) -> None:
        """Run once on setup, then daily, without increasing the live poll rate."""
        while True:
            try:
                await self._async_sync(datetime.now(_AUSTRIA).date())
            except Exception:
                _LOGGER.exception(
                    "Techem calendar sync failed; live readings unaffected"
                )
            await asyncio.sleep(timedelta(days=1).total_seconds())

    async def _async_sync(self, today: date) -> None:
        state = await self.store.async_load() or {}
        snapshots = state.setdefault("snapshots", {})
        attempts = state.setdefault("attempts", {})
        latest = self.entry.runtime_data.coordinator.data
        meters = {
            serial.upper(): meter
            for serial, meter in latest.meters.items()
            if meter.measurement_unit in UNITS
        }
        if not meters:
            return

        days = {month_shift(today, -i) for i in range(_WINDOW_MONTHS + 1)}
        expected = {day: set(meters) for day in days}
        heat = {
            serial
            for serial, meter in meters.items()
            if meter.measurement_unit == "Einh"
        }
        if heat:
            for day in days.copy():
                if day.month == 12:
                    closing = date(day.year, 12, 31)
                    if closing <= today:
                        expected[closing] = heat

        for key in list(attempts):
            if date.fromisoformat(key) not in expected:
                del attempts[key]

        pending = [
            day
            for day, serials in expected.items()
            if not serials.issubset(snapshots.get(day.isoformat(), {}))
        ]
        due = [
            day for day in pending if attempts.get(day.isoformat()) != today.isoformat()
        ]
        # Reserve capacity for current month / closing and rotate older gaps.
        selected = sorted(due, reverse=True)[:2]
        backlog = sorted(
            set(due) - set(selected),
            key=lambda day: (attempts.get(day.isoformat(), ""), -day.toordinal()),
        )
        selected += backlog[: _BATCH_SIZE - len(selected)]
        if selected:
            for day in selected:
                attempts[day.isoformat()] = today.isoformat()
            try:
                async with aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=45),
                    headers=DEFAULT_HEADERS,
                ) as session:
                    client = TechemClient(
                        username=self.entry.data[CONF_USERNAME],
                        password=self.entry.data[CONF_PASSWORD],
                        unit_id=self.entry.data[CONF_UNIT_ID],
                        session=session,
                    )
                    payloads = await client.async_fetch_dated(selected)
                for day, payload in payloads.items():
                    records = parse_dated(payload, day)
                    old = snapshots.get(day.isoformat(), {})
                    for serial, record in records.items():
                        if (
                            serial in expected[day]
                            and record["unit"] == meters[serial].measurement_unit
                        ):
                            old.setdefault(serial, record)
                    if old:
                        snapshots[day.isoformat()] = old
            except (TimeoutError, aiohttp.ClientError, TechemError, ValueError) as err:
                _LOGGER.debug(
                    "Techem archive request unavailable: %s", type(err).__name__
                )
            await self.store.async_save(state)

        self.status = {
            "pending_dates": sum(
                not ids.issubset(snapshots.get(day.isoformat(), {}))
                for day, ids in expected.items()
            ),
            "confirmed_dates": len(snapshots),
            "last_attempt": today.isoformat(),
        }
        for serial, meter in meters.items():
            unit = meter.measurement_unit
            if not unit:
                continue
            changes = monthly_changes(snapshots, serial, unit)
            if not changes or changes == self._published.get(serial):
                continue
            stat_id = statistic_id(self.entry.data[CONF_UNIT_ID], serial)
            rows = []
            running_sum = 0
            for month, delta in changes.items():
                running_sum += delta
                # A safe hourly bucket inside the consumption month in Austria.
                hour = datetime.combine(
                    month_shift(month, 1) - timedelta(days=1), time(12), _AUSTRIA
                )
                rows.append({"start": hour, "sum": float(running_sum)})
            async_add_external_statistics(
                self.hass,
                {
                    "source": "techem",
                    "statistic_id": stat_id,
                    "name": f"{meter.device_name} monthly ({serial})",
                    "has_sum": True,
                    "mean_type": StatisticMeanType.NONE,
                    "unit_class": "volume" if unit == "m³" else None,
                    "unit_of_measurement": unit,
                },
                rows,
            )
            self._published[serial] = changes


def statistic_id(unit_id: str, serial: str) -> str:
    """Use a stable identity across config entry recreation and room renames."""
    digest = hashlib.sha256(f"{unit_id}:{serial}".encode()).hexdigest()[:16]
    return f"techem:monthly_{slugify(serial)}_{digest}"
