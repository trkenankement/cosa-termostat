"""Twenty made-up years of one flat, for the tests of the statistics and the gas estimates.

The flat's own figures are known here, so every estimate can be compared with the right answer.
Each year brings something else: see ``EVENTS``. ``minutes`` sends a year through the real recorder,
sample by sample; ``hourly`` makes the same kind of rows directly and is quick enough for every test run.
"""

from __future__ import annotations

from array import array
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from math import cos, pi
from random import Random
from typing import NamedTuple

from custom_components.cosa_termostat import gas
from custom_components.cosa_termostat.statistics import BASE, OUTDOOR, SIZE, TOLERANCES, LocalStatistics

FIRST, YEARS = 2027, 20
ZONE = timezone(timedelta(hours=3))  # Istanbul has no summer time
DAY = 86400
STEP = 60

GAINS = 3.0  # K; sun, people and appliances
HOLDS = 120.0  # h; time constant of cooling down
LOSS = 0.15  # kW for each K
POWER = 9.0  # kW of the radiators
BOILER = 0.93  # share of the gas that becomes heat
HOT_WATER = 5.0  # kWh of gas a day
INSULATED = date(FIRST + 6, 9, 1)  # from then on the flat loses a quarter less
WARMER = date(FIRST + 8, 1, 1)  # from then on 1 C more

EVENTS = {  # (first day, day after the last one): what is not recorded
    'summer_off': (date(FIRST + 2, 6, 10), date(FIRST + 2, 7, 5)),
    'power_cut': (date(FIRST + 4, 2, 10), date(FIRST + 4, 2, 15)),
    'no_weather': (date(FIRST + 5, 3, 1), date(FIRST + 5, 4, 1)),
}
COLDER = (0, -2.0, 0, 1.5, 0, -1.0, 0, 0, 2.0, 0)  # K; the winters differ


class Flat(NamedTuple):
    loss: float  # kW/K
    holds: float  # h
    raised: float  # C more than the usual targets


def flat(day: date) -> Flat:
    loss = LOSS * (0.75 if day >= INSULATED else 1)
    return Flat(loss, HOLDS * LOSS / loss, 1.0 if day >= WARMER else 0.0)


def during(event: str, day: date) -> bool:
    first, end = EVENTS[event]
    return first <= day < end


@lru_cache(maxsize=1)
def weather() -> dict[date, float]:
    """Mean outdoor temperature of every day: the season, the kind of winter and spells of a few days."""
    chance, spell, days = Random(10), 0.0, {}
    day = date(FIRST - 1, 12, 1)
    while day.year < FIRST + YEARS:
        spell = 0.8 * spell + chance.gauss(0, 1.5)
        season = cos((day.timetuple().tm_yday - 25) / 365 * 2 * pi)  # 1 in January, -1 in July
        kind = COLDER[(day.year - FIRST) % len(COLDER)] if day.year >= FIRST else 0
        days[day] = 15 - 9.5 * season + kind * max(0, season) + spell
        day += timedelta(days=1)
    return days


def outside(day: date, hour: float) -> float:
    return weather()[day] + 3.5 * cos((hour - 15) * pi / 12)


def target(day: date, hour: float) -> tuple[float, str]:
    raised = flat(day).raised
    if hour < 6.5 or hour >= 23:
        return 19.0 + raised, 'sleep'
    if day.weekday() < 5 and 8.5 <= hour < 17:
        return 18.0 + raised, 'away'
    return 22.0 + raised, 'home'


def minutes(year: int) -> tuple[LocalStatistics, dict[date, list[float]]]:
    """(records of the year, {day: [heating s, mean room, mean outdoor]} as they really were)"""
    begin = datetime(year, 1, 1, tzinfo=ZONE).timestamp()
    end = datetime(year + 1, 1, 1, tzinfo=ZONE).timestamp()
    stats, truth = LocalStatistics(now=begin), {}
    room, heating, chance = 21.0, False, Random(year)
    at = begin - 10 * DAY  # the flat settles first
    while at < end:
        midnight = datetime.fromtimestamp(at, ZONE)
        day, home, seconds, rooms = midnight.date(), flat(midnight.date()), 0, 0.0
        silent = during('summer_off', day) or during('power_cut', day)
        restart = chance.randrange(1440) if chance.random() < 1 / 7 else None  # once a week, for three minutes
        before = None
        for minute in range(1440):
            hour = minute / 60
            if minute % 10 == 0:
                out = outside(day, hour)
            wanted, profile = target(day, hour)
            if room < wanted - 0.2:
                heating = True
            elif room >= wanted + 0.2:
                heating = False
            if at >= begin and not silent and not (restart is not None and restart <= minute < restart + 3):
                known = None if during('no_weather', day) else out
                sample = (round(room, 1), wanted, heating, 'schedule', profile, False)
                stats.observe(at, sample, known, scheduled=before is not None and wanted - before >= 0.5)
            before = wanted
            heat = POWER if heating else 0.0
            room += (heat - home.loss * (room - GAINS - out)) / (home.loss * home.holds) / 60
            seconds += STEP if heating else 0
            rooms += room
            at += STEP
        if day.year == year:
            truth[day] = [seconds, rooms / 1440, weather()[day]]
    return stats, truth


def hourly() -> tuple[LocalStatistics, dict[date, float]]:
    """(records of all the years, {day: heating s}) from whole hours: no starts and no warm-ups in them."""
    stats, heated = LocalStatistics(now=0), {}
    at, room = int(datetime(FIRST, 1, 1, tzinfo=ZONE).timestamp()), 21.0
    for day in weather():
        if day.year < FIRST:
            continue
        home, total = flat(day), 0.0
        capacity = home.loss * home.holds
        for hour in range(24):
            out, (wanted, profile) = outside(day, hour), target(day, hour)
            lost = home.loss * (room - GAINS - out)
            power = min(POWER, max(0.0, (wanted - room) * capacity + lost))
            after = room + (power - lost) / capacity
            seconds, mean = 3600 * power / POWER, (room + after) / 2
            total += seconds
            if not during('summer_off', day) and not during('power_cut', day):
                stats.hours[at] = _row(mean, wanted, seconds, profile, None if during('no_weather', day) else out)
            at, room = at + 3600, after
        heated[day] = total
    stats.through = at
    return stats, heated


def _row(room, wanted, seconds, profile, out):
    row = array('d', bytes(8 * SIZE))
    row[0], row[1], row[4], row[5] = 3600, seconds, room * 3600, wanted * 3600
    if out is not None:
        row[OUTDOOR], row[OUTDOOR + 1] = out * 3600, 3600
    if profile != 'away':
        error = room - wanted
        row[2], row[3] = 3600, abs(error) * 3600
        for i, tolerance in enumerate(TOLERANCES):
            row[BASE + 3 * i] = 3600 if abs(error) <= tolerance else 0
            row[BASE + 3 * i + 1] = max(0, -error - tolerance) * 3600
            row[BASE + 3 * i + 2] = max(0, error - tolerance) * 3600
    return row


def burnt(heated: dict[date, float]) -> dict[date, float]:
    """kWh of gas of each day: the radiators' heat through the boiler, and hot water that differs from day to day.

    Nobody uses any in the first half of August.
    """
    chance = Random(3)
    return {
        day: seconds / 3600 * POWER / BOILER
        + HOT_WATER * chance.uniform(0.7, 1.3) * ((day.month, day.day > 15) != (8, False))
        for day, seconds in sorted(heated.items())
    }


def upto(stats: LocalStatistics, now: float, days: int = 600) -> LocalStatistics:
    """What was recorded at ``now``: the last days, and this season of all the years before."""
    known = LocalStatistics(now=now)
    for years in range(YEARS + 1):
        end = int(now) - round(years * 365.25) * DAY + (40 * DAY if years else 0)
        first = end - (80 if years else days) * DAY
        known.hours.update((hour, stats.hours[hour]) for hour in range(first, end, 3600) if hour in stats.hours)
    known.through = now
    return known


def price(day: date) -> float:
    """Money for 1 kWh; a third more every year."""
    return 1.5 * 1.33 ** (day.year - FIRST)


def meter(used: dict[date, float], today: date) -> list[gas.Period]:
    """The gas periods as the integration makes them from a daily meter; the Energy page is read 800 days back."""
    known = {day: kwh for day, kwh in used.items() if today - timedelta(days=800) <= day < today}
    costs = {day: kwh * price(day) for day, kwh in known.items()}
    return gas.periods(known, costs, False, gas.KWH_PER_M3, today)


def stamp(day: date, hour: int = 0) -> float:
    return datetime(day.year, day.month, day.day, hour, tzinfo=ZONE).timestamp()


def show() -> None:
    """The years as a table: python3 -m tests.long_history"""
    from custom_components.cosa_termostat import home_report

    stats, heated = hourly()
    used = burnt(heated)
    print('year  heating h  gas kWh  hot water kWh/day  1 C colder kWh/day  time constant h')
    for year in range(FIRST, FIRST + YEARS):
        today = date(year, 12, 20)
        now = stamp(today)
        known = LocalStatistics(now=now)
        known.hours = {hour: row for hour, row in stats.hours.items() if hour < now}
        report = home_report.report(known, 'Europe/Istanbul', now, meter(used, today))
        hours, burned = (sum(v for day, v in values.items() if day.year == year) for values in (heated, used))
        figures = report['hot_water']['kwh_per_day'], report['loss'].get('kwh'), report['cooling'].get('time_constant')
        shown = '  '.join('-' if value is None else f'{value:.2f}' for value in figures)
        print(f'{year}  {hours / 3600:9.0f}  {burned:7.0f}  {shown}')


if __name__ == '__main__':
    show()
