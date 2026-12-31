"""The coming days' outdoor temperature, from the weather entity that Home Assistant already has.

Read for the month-end gas estimate when the report is opened, and once a day for the flow temperature
of a boiler that is set by hand. Any weather integration will do: they give a day's highest and lowest
value, two values a day or one every few hours. Without a forecast both use the records alone.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from time import monotonic
from typing import Any, NamedTuple

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from . import outdoor
from .outdoor_choice import OPTION

_LOGGER = logging.getLogger(__name__)
KEPT = 600  # s that a forecast is used again
WAIT = 5  # s; the report does not wait longer for a slow weather service
WHOLE_DAY = timedelta(hours=18)  # from the first to the last value of a day; some sources give one every 3 or 6 hours
MIN_VALUES = 4
WEEK = 7  # days
MIN_DAYS = 4  # fewer say too little about a week
KINDS = (  # the first one that the entity has is asked for
    ('daily', WeatherEntityFeature.FORECAST_DAILY),
    ('twice_daily', WeatherEntityFeature.FORECAST_TWICE_DAILY),
    ('hourly', WeatherEntityFeature.FORECAST_HOURLY),
)


class Day(NamedTuple):
    mean: float
    low: float


def daily_values(items, kind: str, unit: str | None, ha_unit: str) -> dict[date, Day]:
    """{local day: temperatures in C}. Days that are not told as a whole are left out."""
    found: dict[date, list[tuple[datetime, float]]] = {}
    for item in items:
        text = str(item.get('datetime'))
        when = dt_util.parse_datetime(text)
        if when is None:
            continue
        # Midnight UTC, or no time at all, stands for the date itself; west of Greenwich it would be the day before.
        whole = kind == 'daily' and when.utcoffset() == timedelta(0) and when.hour == when.minute == 0
        day = when.date() if whole else dt_util.as_local(when).date()
        for key in ('temperature', 'templow'):
            attributes = {'temperature': item.get(key), 'temperature_unit': unit}
            value = outdoor.read_state('weather', '', attributes, default_unit=None, ha_unit=ha_unit)
            if value is not None:
                found.setdefault(day, []).append((when, value))
    days = {}
    for day, told in found.items():
        values = [value for _when, value in told]
        if kind != 'hourly':
            if len(values) > 1:
                days[day] = Day((min(values) + max(values)) / 2, min(values))
        elif len(values) >= MIN_VALUES and max(told)[0] - min(told)[0] >= WHOLE_DAY:
            days[day] = Day(sum(values) / len(values), min(values))
    return days


async def _read(hass: HomeAssistant, wanted: str | None) -> dict[date, Day]:
    # A chosen temperature sensor knows no future: then the home's only weather entity tells it.
    chosen = wanted if wanted and wanted.startswith('weather.') else None
    state = outdoor.pick_source(chosen, hass.states.get, hass.states.async_all('weather'))
    features = state.attributes.get('supported_features') or 0 if state else 0
    kind = next((kind for kind, feature in KINDS if features & feature), None)
    if state is None or kind is None:
        return {}
    async with asyncio.timeout(WAIT):
        answer = await hass.services.async_call(
            'weather',
            'get_forecasts',
            {'entity_id': state.entity_id, 'type': kind},
            blocking=True,
            return_response=True,
        )
    given: Any = (answer or {}).get(state.entity_id) or {}
    unit, ha_unit = state.attributes.get('temperature_unit'), hass.config.units.temperature_unit
    return daily_values(given.get('forecast') or [], kind, unit, ha_unit)


async def _told(hass: HomeAssistant, runtime, wanted: str | None) -> dict[date, Day]:
    if runtime.simulation:
        return {}
    now = monotonic()
    kept = runtime.weather_ahead
    if kept is None or kept[0] != wanted or now - kept[1] > KEPT:
        try:
            days = await _read(hass, wanted)
        except Exception as err:  # of any weather integration: everything works without it
            _LOGGER.debug('No weather forecast (%s)', type(err).__name__)
            days = {}
        kept = runtime.weather_ahead = (wanted, now, days)
    return kept[2]


async def coming_days(hass: HomeAssistant, runtime) -> dict[date, float]:
    """{day: mean outdoor temperature in C}; empty when nothing tells it."""
    wanted = runtime.statistics_entry.options.get(OPTION)
    return {day: told.mean for day, told in (await _told(hass, runtime, wanted)).items()}


async def coldest_ahead(hass: HomeAssistant, runtime, wanted: str | None) -> float | None:
    """The lowest temperature of the coming week in C, or None when too few days are told."""
    told = await _told(hass, runtime, wanted)
    if told:
        runtime.week_ahead = (wanted, told)
    kept = runtime.week_ahead  # a service that does not answer today said enough yesterday
    if kept is None or kept[0] != wanted:
        return None
    today = dt_util.now().date()
    lows = [day.low for when, day in kept[1].items() if 0 <= (when - today).days < WEEK]
    return min(lows) if len(lows) >= MIN_DAYS else None
