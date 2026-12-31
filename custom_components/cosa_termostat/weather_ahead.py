"""The coming days' outdoor temperature, from the weather entity that Home Assistant already has.

Read only for the month-end gas estimate, and only when the report is opened. Any weather integration
will do: they give a day's highest and lowest value, two values a day or one every few hours. Without
a forecast the estimate uses the records alone.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from time import monotonic
from typing import Any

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
KINDS = (  # the first one that the entity has is asked for
    ('daily', WeatherEntityFeature.FORECAST_DAILY),
    ('twice_daily', WeatherEntityFeature.FORECAST_TWICE_DAILY),
    ('hourly', WeatherEntityFeature.FORECAST_HOURLY),
)


def daily_means(items, kind: str, unit: str | None, ha_unit: str) -> dict[date, float]:
    """{local day: mean temperature in C}. Days that are not told as a whole are left out."""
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
    means = {}
    for day, told in found.items():
        values = [value for _when, value in told]
        if kind != 'hourly':
            if len(values) > 1:
                means[day] = (min(values) + max(values)) / 2
        elif len(values) >= MIN_VALUES and max(told)[0] - min(told)[0] >= WHOLE_DAY:
            means[day] = sum(values) / len(values)
    return means


async def _read(hass: HomeAssistant, wanted: str | None) -> dict[date, float]:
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
    return daily_means(given.get('forecast') or [], kind, unit, ha_unit)


async def coming_days(hass: HomeAssistant, runtime) -> dict[date, float]:
    """{day: mean outdoor temperature in C}; empty when nothing tells it."""
    if runtime.simulation:
        return {}
    wanted, now = runtime.statistics_entry.options.get(OPTION), monotonic()
    kept = runtime.weather_ahead
    if kept is None or kept[0] != wanted or now - kept[1] > KEPT:
        try:
            days = await _read(hass, wanted)
        except Exception as err:  # of any weather integration: the estimate works without it
            _LOGGER.debug('No weather forecast for the gas estimate (%s)', type(err).__name__)
            days = {}
        kept = runtime.weather_ahead = (wanted, now, days)
    return kept[2]
