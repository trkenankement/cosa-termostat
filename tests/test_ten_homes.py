"""Ten different homes over three years: what the gas report tells of each, against what is known of it here.

A change that helps one kind of home can harm another; the average hides that. The climates have the mean,
the seasons and the spells of 20 years of real temperatures of their cities.
"""

from array import array
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from math import cos, pi
from random import Random
from statistics import mean
from typing import Callable

import pytest

from custom_components.cosa_termostat import gas, home_report
from custom_components.cosa_termostat.statistics import OUTDOOR, SIZE, LocalStatistics

ZONE = timezone(timedelta(hours=3))
BOILER = 0.93  # share of the gas that becomes heat
FIRST, END = date(2021, 10, 1), date(2025, 1, 1)
CLIMATES = {  # mean C, C between the mean and January, spread of the days around the season
    'Istanbul': (15.2, 9.4, 2.7),
    'Ankara': (13.0, 11.7, 3.4),
    'Erzurum': (6.3, 12.7, 3.4),
    'Izmir': (18.1, 10.7, 2.9),
    'Antalya': (18.6, 10.1, 2.4),
}


def always_at_home(_day):
    return False


def on_holiday(day):
    return day.month == 8 or (day.month == 2 and day.day <= 10)


@dataclass(frozen=True)
class Home:
    city: str = 'Istanbul'
    loss: float = 0.15  # kW for each K
    holds: float = 120.0  # h; time constant of cooling down
    gains: float = 3.0  # K; sun, people and appliances over the year
    sunny: float = 0.2  # how much of them changes with the season and the clouds
    power: float = 9.0  # kW
    water: float = 5.0  # kWh of gas a day that does not heat
    empty: Callable[[date], bool] = always_at_home
    targets: tuple = (22, 19, 18)  # home, sleep, away
    follows_weather: bool = False  # the boiler gives less heat an hour when it is mild
    bills: bool = False  # one on the 14th of a month, instead of a daily meter
    ahead: int = 5  # days of the weather forecast
    sensor: float = 0.0  # K that the outdoor sensor shows too much
    fireplace: float = 0.0  # share of the boiler's power, on half of the winter evenings


# (home, limits: month-end error % of the gas in the first year and later, extra gas for 1 C colder %)
HOMES = {
    'ordinary': (Home(), (13, 9, 5)),
    'empty in August and in February': (Home(empty=on_holiday), (17, 12, 5)),
    'shaded, not insulated': (Home('Ankara', 0.32, 60, 1.4, power=16, water=7), (13, 9, 19)),
    'new and sunny': (Home('Ankara', 0.08, 220, 6.5, 0.4, water=4), (20, 11, 22)),
    'very cold': (Home('Erzurum', 0.2, power=14, water=6), (9, 7, 5)),
    'mild': (Home('Izmir', 0.17, water=4), (14, 10, 6)),
    'hardly heated': (Home('Antalya', 0.13), (13, 10, 7)),
    'boiler that follows the weather': (Home(gains=4.5, follows_weather=True), (20, 11, 20)),
    'sensor in the sun, no forecast': (Home(targets=(21, 18, 16), sensor=1.5, ahead=0), (19, 12, 29)),
    'monthly bills and a fireplace': (Home('Ankara', bills=True, fireplace=0.35, water=9), (13, 11, 12)),
}


def weather(city):
    middle, swing, spread = CLIMATES[city]
    chance, spell, day, days = Random(city), 0.0, FIRST - timedelta(days=30), {}
    while day < END + timedelta(days=10):
        spell = 0.84 * spell + chance.gauss(0, spread * (1 - 0.84**2) ** 0.5)
        days[day] = middle - swing * cos((day.timetuple().tm_yday - 25) / 365.25 * 2 * pi) + spell
        day += timedelta(days=1)
    return days


def stamp(day):
    return datetime(day.year, day.month, day.day, tzinfo=ZONE).timestamp()


def live(home):
    """(hours as recorded, {day: kWh of gas}, weather)"""
    days, chance, hours, used = weather(home.city), Random(4), {}, {}
    room, stores = 21.0, home.loss * home.holds
    day = FIRST - timedelta(days=10)
    while day < END:
        season = -cos((day.timetuple().tm_yday - 25) / 365.25 * 2 * pi)
        gains = home.gains * (1 + home.sunny * season) * (1 + home.sunny * chance.uniform(-0.5, 0.5))
        fire = home.fireplace * home.power if day.month in (12, 1, 2) and chance.random() < 0.5 else 0.0
        empty, burned = home.empty(day), 0.0
        at_home, asleep, away = home.targets
        for hour in range(24):
            out = days[day] + 3.5 * cos((hour - 15) * pi / 12)
            if empty:
                wanted = 15
            elif hour < 7 or hour == 23:
                wanted = asleep
            else:
                wanted = away if day.weekday() < 5 and 9 <= hour < 17 else at_home
            lost = home.loss * (room - gains - out)
            need = max(0.0, (wanted - room) * stores + lost)
            wood = min(need, fire) if 18 <= hour < 23 else 0.0
            power = home.power * (min(1, max(0.4, 0.4 + 0.6 * (20 - out) / 25)) if home.follows_weather else 1)
            heat = min(power, need - wood)
            after = room + (heat + wood - lost) / stores
            burned += heat
            if day >= FIRST:
                row = array('d', bytes(8 * SIZE))
                row[0], row[1], row[4], row[5] = 3600, 3600 * heat / power, (room + after) * 1800, wanted * 3600
                row[OUTDOOR], row[OUTDOOR + 1] = (out + home.sensor) * 3600, 3600
                hours[int(stamp(day)) + hour * 3600] = row
            room = after
        if day >= FIRST:
            used[day] = burned / BOILER + (0 if empty else home.water * chance.uniform(0.6, 1.4))
        day += timedelta(days=1)
    return hours, used, days


def periods(home, used, today):
    known = {day: kwh for day, kwh in used.items() if day < today}
    if not home.bills:
        return gas.periods(known, {}, False, gas.KWH_PER_M3, today)
    bills, total = {}, 0.0
    for day, kwh in known.items():
        total += kwh
        if day.day == 14:
            bills[day], total = total, 0.0
    return gas.periods(bills, {}, False, gas.KWH_PER_M3, today, kind='bills')


def reports(home):
    """(day, real gas of its month, report) on the 9th and the 20th, in turns, of every month from January 2022."""
    hours, used, days = live(home)
    wrong = Random(9)
    for month in range(36):
        first = date(2022 + month // 12, month % 12 + 1, 1)
        end = (first + timedelta(days=32)).replace(day=1)
        today = first.replace(day=(9, 20)[month % 2])
        now = stamp(today)
        stats = LocalStatistics(now=now)
        stats.hours = {hour: row for hour, row in hours.items() if now - 600 * 86400 <= hour < now}
        stats.through = now
        # As far off as the forecasts for Istanbul of 2024-2026: 0.5 C on the first day, 1.2 C on the fifth.
        ahead = {
            today + timedelta(days=i): days[today + timedelta(days=i)] + wrong.gauss(0.3, 0.4 + 0.2 * i)
            for i in range(1, home.ahead + 1)
        }
        real = sum(used[first + timedelta(days=i)] for i in range((end - first).days))
        found = home_report.report(stats, 'Europe/Istanbul', now, periods(home, used, today), ahead=ahead)
        yield today, real, found


def error(rows):
    """Month-end error in % of the gas: a month with little gas does not count as much as one in winter."""
    known = [(real, found['gas_forecast']['kwh']) for _day, real, found in rows if found['gas_forecast']['available']]
    return 100 * sum(abs(real - kwh) for real, kwh in known) / sum(real for real, _kwh in known)


# Without a month that needs no heat the hot water can only be told from a line through the others.
WATER = {'very cold': 35}


@pytest.mark.parametrize('name', HOMES)
def test_home(name):
    home, (first_year, later, colder) = HOMES[name]
    rows = list(reports(home))
    young, old = rows[:12], rows[12:]
    estimates = [found['gas_forecast'] for _day, _real, found in old]
    right = home.loss * 24 / BOILER
    losses = [found['loss']['kwh'] / right - 1 for _day, _real, found in old if found['loss']['available']]
    water = mean(found['hot_water']['kwh_per_day'] for _day, _real, found in old)
    inside = [
        found['gas_forecast']['low_kwh'] <= real <= found['gas_forecast']['high_kwh']
        for _day, real, found in old
        if found['gas_forecast']['available']
    ]
    figures = {
        'first year': error(young),
        'later': error(old),
        'extra gas': 100 * mean(abs(loss) for loss in losses),
        'water': 100 * abs(water / home.water - 1),
        'inside': 100 * mean(inside),
        'told': 100 * mean(found['available'] for found in estimates),
    }
    assert figures['first year'] < first_year and figures['later'] < later, figures
    assert figures['extra gas'] < colder and figures['water'] < WATER.get(name, 15), figures
    assert figures['inside'] > 75 and figures['told'] > 90, figures
