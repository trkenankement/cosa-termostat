"""Ten and twenty years of records: what the panel tells is compared with what really happened (long_history.py)."""

from datetime import date, timedelta
from functools import lru_cache
import json
from statistics import mean

import pytest

from custom_components.cosa_termostat import home_report
from custom_components.cosa_termostat.statistics import LocalStatistics

from . import long_history as t

ZONE = 'Europe/Istanbul'
ALL_YEARS = range(t.FIRST, t.FIRST + t.YEARS)
END = date(t.FIRST + t.YEARS, 1, 1)


@lru_cache(maxsize=1)
def past():
    stats, heated = t.hourly()
    return stats, heated, t.burnt(heated)


def unrecorded(day):
    return t.during('summer_off', day) or t.during('power_cut', day)


def month_after(first):
    return (first + timedelta(days=32)).replace(day=1)


@lru_cache(maxsize=1)
def reports():
    """{day: report} as the panel would have shown it on the 9th or the 20th, in turns, of every month."""
    stats, _heated, used = past()
    found = {}
    for year in ALL_YEARS:
        for day in (date(year, month, (9, 20)[(year + month) % 2]) for month in range(1, 13)):
            now = t.stamp(day)
            known = LocalStatistics(now=now)
            recent = range(int(now) - 600 * t.DAY, int(now), 3600)
            known.hours = {hour: stats.hours[hour] for hour in recent if hour in stats.hours}
            known.through = now
            found[day] = home_report.report(known, ZONE, now, t.meter(used, day))
    return found


def between(first, end):
    return [report for day, report in reports().items() if first <= day < end]


@pytest.mark.parametrize('year', ALL_YEARS)
def test_every_year_and_month_holds_the_real_heating_time(year):
    stats, heated, _used = past()
    now = t.stamp(END) - 1
    whole = stats.summary('calendar_year', 0.5, ZONE, now, start=f'{year}-01-01', end=f'{year}-12-31')
    total = 0
    for month in range(1, 13):
        first = date(year, month, 1)
        end = month_after(first)
        days = [first + timedelta(days=i) for i in range((end - first).days)]
        real = sum(heated[day] for day in days if not unrecorded(day))
        last = end - timedelta(days=1)
        shown = stats.summary('calendar_month', 0.5, ZONE, now, start=str(first), end=str(last))
        assert (shown['heat'] or 0) == pytest.approx(real, abs=2)
        # Days without records are named, never shown as days without heating.
        assert shown['without_records'] == [str(day) for day in days if unrecorded(day)]
        total += real
    assert whole['heat'] == pytest.approx(total, abs=2)


def test_the_minutes_of_a_year_agree_with_its_hours():
    """The year with the power cut, sample by sample through the recorder."""
    year = t.EVENTS['power_cut'][0].year
    stats, truth = t.minutes(year)
    shown = stats.summary(
        'calendar_year', 0.5, ZONE, t.stamp(date(year + 1, 1, 1)) - 1, start=f'{year}-01-01', end=f'{year}-12-31'
    )
    real = sum(seconds for day, (seconds, *_rest) in truth.items() if not unrecorded(day))
    assert shown['heat'] == pytest.approx(real, rel=0.002)  # a restart a week
    assert shown['expected'] - shown['valid'] == pytest.approx(5 * t.DAY, abs=3 * 3600)
    _stats, heated, _used = past()
    assert real == pytest.approx(
        sum(s for day, s in heated.items() if day.year == year and not unrecorded(day)), rel=0.05
    )


def test_the_home_itself_is_recognised():
    # From the second winter on; after the insulation only once the older records no longer count.
    for first, end in (
        (date(t.FIRST + 1, 1, 1), t.INSULATED),
        (t.INSULATED + timedelta(days=800), END),
    ):
        home = t.flat(first)
        found = between(first, end)
        losses = [report['loss']['kwh'] for report in found if report['loss']['available']]
        assert len(losses) == len(found)
        assert losses == pytest.approx([home.loss * 24 / t.BOILER] * len(losses), rel=0.08)
        waters = [report['hot_water']['kwh_per_day'] for report in found]
        assert mean(waters) == pytest.approx(t.HOT_WATER, rel=0.1)
        holds = [report['cooling']['time_constant'] for report in found if report['cooling']['available']]
        assert len(holds) > len(found) / 2 and holds == pytest.approx([home.holds] * len(holds), rel=0.12)


def test_the_month_end_estimate_is_there_every_year_and_near():
    _stats, _heated, used = past()
    errors, inside = [], 0
    for day, report in reports().items():
        found = report['gas_forecast']
        if day.year == t.FIRST:
            continue  # the first year has too few periods for the model
        cut = t.EVENTS['no_weather']
        if not found['available']:
            near_gap = any(first <= day <= end + timedelta(days=30) for first, end in t.EVENTS.values())
            # In August the first half without hot water tells nothing about the second one.
            assert (near_gap and found['reason'] == 'weather') or day.month == 8, (day, found['reason'], cut)
            continue
        first = day.replace(day=1)
        real = sum(used[first + timedelta(days=i)] for i in range((month_after(first) - first).days))
        errors.append(abs(found['kwh'] - real) / real)
        inside += found['low_kwh'] <= real <= found['high_kwh']
    assert len(errors) > 200
    assert mean(errors) < 0.18 and inside / len(errors) > 0.75


def test_the_same_month_a_year_ago_shows_what_changed_at_home_not_the_weather():
    """Nothing at home changed in most years; the insulation of 2033 saves a quarter of the heating."""
    same, raw, insulated = [], [], []
    for day, report in reports().items():
        year = report['month_comparison'].get('last_year', {})
        if 'own' not in year:
            continue
        before = date.fromisoformat(year['span'][0])
        if before < t.INSULATED <= day:
            insulated.append(year['own'])
        elif not before < t.WARMER <= day:
            same.append(abs(year['own']))
            raw.append(abs(year['total']))
    assert len(same) > 100 and mean(same) < 0.03
    assert sum(own > 0.1 for own in same) / len(same) < 0.06 < 0.3 < sum(total > 0.1 for total in raw) / len(raw)
    assert len(insulated) >= 5 and mean(insulated) == pytest.approx(-0.23, abs=0.05)


def test_the_month_before_is_only_shown_when_the_weather_is_told_apart():
    shown = [
        report['month_comparison']['last_month']
        for report in reports().values()
        if 'last_month' in report['month_comparison']
    ]
    assert len(shown) > 80
    assert mean(abs(month['own']) for month in shown) < 0.04 < 0.15 < mean(abs(month['total']) for month in shown)


@pytest.mark.parametrize('years', [10, 20])
def test_long_histories_survive_the_file(years):
    stats, _heated, _used = past()
    last = date(t.FIRST + years, 1, 1)
    now = t.stamp(last)
    shorter = LocalStatistics(now=now)
    shorter.hours = {hour: row for hour, row in stats.hours.items() if hour < now}
    shorter.through = now
    text = json.dumps(shorter.data())
    assert len(text) < 1_500_000 * years
    again = LocalStatistics(json.loads(text), now)
    again.prune(now, 36500)
    assert again.hours.keys() == shorter.hours.keys()
    for first in (date(t.FIRST, 1, 1), date(last.year - 3, 1, 1)):  # the oldest and the latest three years
        dates = {'start': str(first), 'end': f'{first.year + 2}-12-31'}
        old, new = (kept.summary('custom', 0.5, ZONE, now, **dates) for kept in (stats, again))
        assert new['heat'] == pytest.approx(old['heat'], abs=60)
    with pytest.raises(ValueError):  # one answer covers three years at most
        again.summary('custom', 0.5, ZONE, now, start=f'{t.FIRST}-01-01', end=f'{last.year - 1}-12-31')
