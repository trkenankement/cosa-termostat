"""The weather forecast for the month-end gas estimate, from any weather integration, through Home Assistant's own action."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

pytest.importorskip(
    'homeassistant', reason='needs homeassistant and pytest-homeassistant-custom-component (CI "ha" job)'
)
from homeassistant.components.weather import DOMAIN as WEATHER, WeatherEntity, WeatherEntityFeature  # noqa: E402
from homeassistant.exceptions import HomeAssistantError  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402

from custom_components.cosa_termostat import home_report, weather_ahead  # noqa: E402
from tests.ha import test_ha_errors  # noqa: E402

DAILY, TWICE, HOURLY = (
    WeatherEntityFeature.FORECAST_DAILY,
    WeatherEntityFeature.FORECAST_TWICE_DAILY,
    WeatherEntityFeature.FORECAST_HOURLY,
)
simulation = test_ha_errors.simulation


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """The recorder has to start before everything that uses ``hass``."""


class Weather(WeatherEntity):
    """A weather entity whose forecasts are given; one that is an exception is raised."""

    _attr_should_poll = False
    _attr_condition = 'sunny'

    def __init__(self, name, now=5.0, unit='°C', **forecasts):
        self.entity_id = f'weather.{name}'
        self._attr_native_temperature, self._attr_native_temperature_unit = now, unit
        self._attr_supported_features = WeatherEntityFeature(0)
        self.forecasts, self.asked = forecasts, []
        for kind, feature in (('daily', DAILY), ('twice_daily', TWICE), ('hourly', HOURLY)):
            if kind in forecasts:
                self._attr_supported_features |= feature

    def _give(self, kind):
        self.asked.append(kind)
        if isinstance(self.forecasts[kind], Exception):
            raise self.forecasts[kind]
        return self.forecasts[kind]

    async def async_forecast_daily(self):
        return self._give('daily')

    async def async_forecast_twice_daily(self):
        return self._give('twice_daily')

    async def async_forecast_hourly(self):
        return self._give('hourly')


@pytest.fixture
async def add(hass):
    await hass.config.async_set_time_zone('Europe/Istanbul')
    assert await async_setup_component(hass, WEATHER, {})

    async def add(*entities):
        await hass.data[WEATHER].async_add_entities(entities)
        await hass.async_block_till_done()

    return add


def day(ahead, hour=12):
    return dt_util.start_of_local_day() + timedelta(days=ahead, hours=hour)


def highs(high=10.0, low=2.0, days=5):
    return [
        {'datetime': day(i).isoformat(), 'native_temperature': high, 'native_templow': low} for i in range(1, days + 1)
    ]


def expected(value, days=5):
    return {day(i).date(): pytest.approx(value, abs=0.06) for i in range(1, days + 1)}


async def means(hass, wanted):
    return {day: told.mean for day, told in (await weather_ahead._read(hass, wanted)).items()}


async def test_every_kind_of_forecast_gives_the_mean_of_the_days(hass, add):
    twice = [
        {'datetime': day(i, hour).isoformat(), 'native_temperature': value, 'is_daytime': hour == 6}
        for i in (1, 2)
        for hour, value in ((6, 10.0), (18, 2.0))
    ]
    every_six = [{'datetime': day(1, hour).isoformat(), 'native_temperature': hour / 2} for hour in (0, 6, 12, 18)]
    part = [{'datetime': day(2, hour).isoformat(), 'native_temperature': 9.0} for hour in range(8)]
    only_highs = [{'datetime': day(1).isoformat(), 'native_temperature': 10.0}]  # say nothing about the nights
    await add(
        Weather('daily', daily=highs()),
        Weather('fahrenheit', unit='°F', daily=highs(50.0, 35.6)),
        Weather('twice', twice_daily=twice),
        Weather('hourly', hourly=[*every_six, *part]),  # the second day is told in part
        Weather('highs', daily=only_highs),
    )
    for name, found in (
        ('daily', expected(6)),
        ('fahrenheit', expected(6)),
        ('twice', expected(6, 2)),
        ('hourly', expected(4.5, 1)),
        ('highs', {}),
    ):
        assert await means(hass, f'weather.{name}') == found, name


async def test_a_date_stays_the_same_date_west_of_greenwich(hass):
    await hass.config.async_set_time_zone('America/New_York')
    temperatures = {'temperature': 10, 'templow': 2}
    for text in (
        '2027-01-12T00:00:00+00:00',
        '2027-01-12T12:00:00-05:00',
        '2027-01-12T05:00:00Z',
        '2027-01-12T00:00:00',
    ):
        found = weather_ahead.daily_values([{'datetime': text, **temperatures}], 'daily', '°C', '°C')
        assert list(found) == [datetime(2027, 1, 12).date()], text
    broken = [
        {'datetime': None, **temperatures},
        {'datetime': '2027-01-12T12:00:00Z', 'temperature': 'x', 'templow': 999},
    ]
    assert weather_ahead.daily_values(broken, 'daily', '°C', '°C') == {}


async def test_one_source_is_asked(hass, add):
    hass.states.async_set('sensor.balcony', '4.0', {'unit_of_measurement': '°C'})
    home = Weather('home', daily=highs(), hourly=[])
    await add(home)
    for wanted in (None, 'weather.home', 'sensor.balcony'):
        assert await means(hass, wanted) == expected(6), wanted
    assert home.asked == ['daily'] * 3
    # With another one only a chosen weather entity is read, also when it knows no future.
    await add(Weather('station'))
    assert await means(hass, 'weather.home') == expected(6)
    for wanted in (None, 'sensor.balcony', 'weather.station', 'weather.gone'):
        assert await means(hass, wanted) == {}, wanted


async def test_the_report_gets_the_forecast_and_does_not_need_it(hass, add, monkeypatch, caplog):
    runtime = SimpleNamespace(simulation=False, statistics_entry=SimpleNamespace(options={}), weather_ahead=None)
    source = Weather('home', daily=highs())
    await add(source)
    assert (
        await weather_ahead.coming_days(hass, runtime) == await weather_ahead.coming_days(hass, runtime) == expected(6)
    )
    assert source.asked == ['daily']  # asked once in ten minutes
    monkeypatch.setattr(weather_ahead, 'KEPT', -1)
    for broken in (HomeAssistantError('no connection'), None, []):
        source.forecasts['daily'] = broken
        assert await weather_ahead.coming_days(hass, runtime) == {}, broken
    assert 'no connection' not in caplog.text


async def test_the_coldest_night_of_the_week(hass, add, monkeypatch):
    options = {}
    runtime = SimpleNamespace(
        simulation=False, statistics_entry=SimpleNamespace(options=options), weather_ahead=None, week_ahead=None
    )
    monkeypatch.setattr(weather_ahead, 'KEPT', -1)
    days = highs(days=9)
    days[2]['native_templow'], days[8]['native_templow'] = -4.0, -20.0  # the last one is beyond the week
    source = Weather('home', daily=days)
    await add(source)
    assert await weather_ahead.coldest_ahead(hass, runtime) == -4.0
    source.forecasts['daily'] = HomeAssistantError('no connection')
    assert await weather_ahead.coldest_ahead(hass, runtime) == -4.0  # told yesterday
    now = dt_util.now()
    monkeypatch.setattr(weather_ahead.dt_util, 'now', lambda: now + timedelta(days=20))
    assert await weather_ahead.coldest_ahead(hass, runtime) is None  # too old
    monkeypatch.setattr(weather_ahead.dt_util, 'now', lambda: now)
    options['outdoor_entity'] = 'weather.gone'
    assert await weather_ahead.coldest_ahead(hass, runtime) is None  # another source
    options.clear()
    runtime.week_ahead = None
    source.forecasts['daily'] = highs(days=3)
    assert await weather_ahead.coldest_ahead(hass, runtime) is None  # says too little about a week


async def test_the_panel_hands_the_forecast_to_the_estimate(hass, add, simulation, hass_ws_client, monkeypatch):
    source = Weather('home', daily=highs())
    await add(source)
    assert await weather_ahead.coming_days(hass, simulation.runtime_data) == {} and source.asked == []  # made up
    given, real = [], home_report.report
    monkeypatch.setattr(home_report, 'report', lambda *a, **k: given.append(k['ahead']) or real(*a, **k))

    async def told(_hass, _runtime):
        return {day(1).date(): 6.0}

    monkeypatch.setattr(weather_ahead, 'coming_days', told)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({'type': 'cosa_termostat/home_report', 'entry_id': simulation.entry_id})
    assert (await client.receive_json())['result']['available'] and given == [{day(1).date(): 6.0}]
