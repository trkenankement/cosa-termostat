"""What the records say about the home itself: how it holds heat, how fast it warms up, what the cold costs.

Pure arithmetic on ``LocalStatistics`` and the gas periods. Formulas and limits: docs/isi-karnesi.md
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone, tzinfo
from math import isfinite
from zoneinfo import ZoneInfo

from .efficiency import ASSUMED_GAINS, heated_days
from .gas import Period
from .gas_forecast import COLD_DAY, MIN_R2, at_home, explained, forecast as gas_forecast, valid_periods
from .statistics import OUTDOOR, LocalStatistics, WARM_AT, numeric
from .warm_up import RECENT, WARMUPS_NEEDED, pace_of, warm_up_seconds

COMPARED = 520 * 86400  # s: a bill and the one a year before it; an older home may have been another one
FULL_HOUR = 3500  # s of records in an hour that is used for cooling
COOLING_HOURS = 12  # needed with the heating off
LEARNED_DAYS = 400
LEARNED_WEEKS = 5  # with heating
MAX_GAINS = 10  # K
CLEARLY = 0.6  # of the unexplained gas may be left before the learned gains replace the assumed ones
COVERED = 0.8  # share of a gas period that must be recorded
UNHEATED = 60  # s of demand a day, on average; a single short demand does not make a summer month a heated one
SHOWN = 13  # periods: a year and the same month before
COMPARED_DAYS = (
    7  # of this month: one cold day against a whole month says nothing; the month-end estimate waits as long
)
# The weather can be told apart when most of the gas heats and neither month is far colder than the other.
# Twenty simulated years: 1.5 % off on average, 3 % without these limits last year and 7 % against the month before.
HEATING_SHARE = 0.6
SIMILAR_COLD = 2.0


# --- Holding and gaining heat --------------------------------------------------


def cooling(hours: dict, now: float, gains: float = ASSUMED_GAINS, *, excluded=(), since=None) -> dict:
    """How fast the room cools with the heating off, from pairs of full hours.

    The hour before the pair has no heating either: the radiators are cold by
    then. The time constant is ``sum(room - gains - outdoor) / sum(drop)``, the
    home as one heat store.
    """
    count, drop, excess, outside = 0, 0.0, 0.0, 0.0
    earliest = now - RECENT if since is None else since + 3600
    for hour, row in hours.items():
        if any(h in excluded for h in (hour - 3600, hour, hour + 3600)):
            continue
        before, after = hours.get(hour - 3600), hours.get(hour + 3600)
        if hour < earliest or hour + 7200 > now or before is None or after is None:
            continue
        if before[1] or row[1] or after[1] or min(before[0], row[0], after[0]) < FULL_HOUR:
            continue
        if min(row[OUTDOOR + 1], after[OUTDOOR + 1]) < FULL_HOUR:
            continue
        room, later = row[4] / row[0], after[4] / after[0]
        out = (row[OUTDOOR] / row[OUTDOOR + 1] + after[OUTDOOR] / after[OUTDOOR + 1]) / 2
        above = (room + later) / 2 - gains - out
        if above < 3:  # hardly colder outside: sun and people decide
            continue
        count, drop, excess, outside = count + 1, drop + room - later, excess + above, outside + out
    if count < COOLING_HOURS:
        return {'available': False, 'missing': COOLING_HOURS - count}
    if drop / count < 0.01:
        return {'available': False, 'missing': 0}  # something else warms the home
    return {
        'available': True,
        'per_hour': drop / count,
        'outdoor': outside / count,
        'hours': count,
        'time_constant': excess / drop,
    }


def warming(warmups, now: float, *, since=None) -> dict:
    """Minutes for 1 C more, from the timed warm-ups."""
    if since is None:
        rows = [row for row in warmups if now - RECENT <= row[0] <= now]
    else:
        rows = [row for row in warmups if since <= row[0] and row[0] + row[1] <= now]
    if len(rows) < WARMUPS_NEEDED:
        return {'available': False, 'missing': WARMUPS_NEEDED - len(rows)}
    base, _slope, mean = pace_of(rows)
    return {'available': True, 'minutes_per_degree': base * 60, 'outdoor': mean, 'count': len(rows)}


def _scheduled(program, profiles, at: datetime):
    return profiles.get(program.profile_at(at.weekday(), at.hour * 4 + at.minute // 15))


def matches_program_rise(program, profiles, now, previous, target):
    """Check both sides of a slot boundary, allowing five minutes of clock skew."""
    if not numeric(previous, 5, 32) or not numeric(target, 5, 32) or target - previous < 0.5:
        return False
    offset = now.minute % 15 * 60 + now.second
    if offset > 450:
        offset -= 900
    if abs(offset) > 300:
        return False
    boundary = now.timestamp() - offset
    before = datetime.fromtimestamp(boundary - 1, now.tzinfo)
    after = datetime.fromtimestamp(boundary, now.tzinfo)
    return _scheduled(program, profiles, before) == previous and _scheduled(program, profiles, after) == target


def next_warm_up(program, profiles: dict, now: datetime) -> tuple[datetime, float, float] | None:
    """(start, target before, target after) of the program's next rise within a day."""
    start = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    before = _scheduled(program, profiles, start)
    for step in range(1, 97):
        at = datetime.fromtimestamp(start.timestamp() + step * 900, now.tzinfo)
        after = _scheduled(program, profiles, at)
        if before is not None and after is not None and after - before >= 0.5:
            return at, before, after
        before = after
    return None


def forecast(stats: LocalStatistics, program, profiles, room, outdoor, now: datetime) -> dict | None:
    """When the home will be warm after the program's next rise. Only told, never sent to the thermostat."""
    found = next_warm_up(program, profiles, now)
    if found is None or room is None:
        return None
    at, before, after = found
    stamp = now.timestamp()
    cool = cooling(stats.hours, stamp, excluded=stats.thermal.excluded)
    start_room = room
    if cool['available']:
        start_room -= cool['per_hour'] * (at.timestamp() - stamp) / 3600
    # The thermostat keeps the lower target until then, and a room above it cannot get warmer by itself.
    start_room = min(max(start_room, before), max(room, before))
    seconds = warm_up_seconds(stats.warmups, stamp, after - start_room, outdoor)
    if seconds is None:
        return None
    # A later slot can interrupt the rise even if the final target matches again.
    for step in range(1, min(7 * 96, int(seconds // 900)) + 1):
        slot = datetime.fromtimestamp(at.timestamp() + step * 900, now.tzinfo)
        if _scheduled(program, profiles, slot) != after:
            return None
    near = warm_up_seconds(stats.warmups, stamp, after - WARM_AT - start_room, outdoor)
    return {
        'start': at.timestamp(),
        'warm': at.timestamp() + seconds,
        'room': start_room,
        'target': after,
        'near': near if near and near <= 12 * 3600 else None,
    }


# --- Gas and weather -----------------------------------------------------------


def _daily(
    stats: LocalStatistics, zone, gains: float, now: float, *, since=None
) -> tuple[dict[date, list[float]], float]:
    """Per local day: recorded s, heating s, outdoor C s, its s, K h of this home, K h at one fixed room
    temperature, C s of the room. The fixed one tells the weather apart from what the owner changed: the mean of the days with
    heating, for a warm summer says nothing about it. A day without heating needed no heat."""
    # The clock may be behind the last persisted observation. Do not use a
    # future bucket, or a current bucket that already contains future samples.
    latest = int(now // 3600) * 3600 if stats.through is not None and stats.through > now else now
    known = [
        (datetime.fromtimestamp(hour, zone).date(), row[0], row[1], row[4], row[OUTDOOR], row[OUTDOOR + 1])
        for hour, row in sorted(stats.hours.items())
        if row[0] > 0
        and (now - COMPARED <= hour < latest if since is None else since <= hour and hour + 3600 <= latest)
    ]
    heated = heated_days((day, heat, valid) for day, valid, heat, *_rest in known)
    seconds = sum(row[1] for row in known if row[0] in heated)
    room = sum(row[3] for row in known if row[0] in heated) / seconds if seconds else 20.0
    days: dict[date, list[float]] = {}
    for date_, valid, heat, warmth, outdoor, covered in known:
        day = days.setdefault(date_, [0.0] * 7)
        day[0] += valid
        day[1] += heat
        day[6] += warmth
        if covered:
            out = outdoor / covered
            day[2] += outdoor
            day[3] += covered
            if date_ in heated:
                day[4] += max(0.0, warmth / valid - gains - out) * covered / 3600
            day[5] += max(0.0, room - gains - out) * covered / 3600
    return days, room


def learned_gains(daily) -> float | None:
    """K that sun, people and appliances keep this home warm without heating, from its own weeks.

    The variable base of the degree-day method (PRISM, Fels 1986), but with the hours of heating instead
    of the bills: of all bases the one whose degree-days explain them best. Weeks, because the walls
    carry heat from one day to the next. None: too few weeks with heating, or it did not follow the weather.
    """
    days = [
        (row[6] / row[0] - row[2] / row[3], row[1] / row[0])
        for _day, row in sorted(daily.items())
        if min(row[0], row[3]) >= COVERED * 86400
    ][-LEARNED_DAYS:]
    weeks = [
        (sum(x for x, _y in week) / 7, sum(y for _x, y in week) / 7)
        for week in (days[i : i + 7] for i in range(0, len(days) - 6, 7))
    ]
    if sum(heat > 0 for _warmer, heat in weeks) < LEARNED_WEEKS:
        return None
    best = None
    for step in range(MAX_GAINS * 5 + 1):
        gains = step / 5
        points = [(max(0.0, warmer - gains), heat) for warmer, heat in weeks]
        square = sum(x * x for x, _y in points)
        if not square:
            break
        slope = sum(x * y for x, y in points) / square
        error = sum((y - slope * x) ** 2 for x, y in points)
        if best is None or error < best[0]:
            best = error, gains
    average = sum(heat for _warmer, heat in weeks) / len(weeks)
    total = sum((heat - average) ** 2 for _warmer, heat in weeks)
    # Heating that does not follow the weather tells nothing about the home.
    return best[1] if best and total > 0 and best[0] <= (1 - MIN_R2) * total else None


def _own_daily(stats, zone, now: float, gas, today: date) -> tuple[dict[date, list[float]], float]:
    """(``_daily``, the gains it was made with): the home's own ones if the gas meter agrees.

    A boiler does not give the same heat in every hour, so the hours of heating alone could mislead.
    """
    daily, _room = _daily(stats, zone, ASSUMED_GAINS, now)
    usual = explained(daily, gas, today)
    learned = None if usual is None else learned_gains(daily)
    if learned is not None:
        own, _room = _daily(stats, zone, learned, now)
        better = explained(own, gas, today)
        if usual is not None and better is not None and 1 - better < CLEARLY * (1 - usual):
            return own, learned
    return daily, ASSUMED_GAINS


def _measured(daily, first: date, end: date) -> dict:
    """The records of a span: means for a full day, so that gaps do not count as mild weather."""
    total = [0.0] * 7
    for day, row in daily.items():
        if first <= day < end:
            total = [a + b for a, b in zip(total, row)]
    valid, heat, outdoor, covered, own, fixed, warmth = total
    length = (end - first).days * 86400
    return {
        'recorded': valid,
        'covered': covered,
        'coverage': min(1.0, covered / length) if length else 0.0,
        'heat_per_day': heat / valid * 86400 if valid else None,
        'outdoor': outdoor / covered if covered else None,
        'room': warmth / valid if valid else None,
        'need': own / covered * 86400 if covered else None,  # K h a day
        'weather': fixed / covered * 86400 if covered else None,  # K h a day
    }


def hot_water(gas: list[Period], measured, summer) -> tuple[float | None, str | None]:
    """(kWh a day that is not for heating, where it comes from).

    Only use summers with recorded heating inactivity. Without them a line through
    gas against cold gives it at no cold, if enough periods were recorded.
    """
    warm = []
    for period, data in zip(gas, measured):
        if data['recorded'] < COVERED * period.days * 86400 or data['heat_per_day'] > UNHEATED:
            continue
        days = [period.first + timedelta(days=i) for i in range(period.days)]
        if period.days >= 14 and sum(day.month in summer for day in days) >= 0.9 * len(days):
            warm.append(period.kwh / period.days)
    if warm:
        usual = at_home(warm)
        return sum(usual) / len(usual), 'summer'
    points = [(m['need'], p.kwh / p.days) for p, m in zip(gas, measured) if m['coverage'] >= COVERED]
    if len(points) < 4:
        return None, None
    mean_x, mean_y = (sum(point[i] for point in points) / len(points) for i in (0, 1))
    spread = sum((x - mean_x) ** 2 for x, _y in points)
    if spread < len(points) * 48.0**2:  # 2 K between the periods
        return None, None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / spread
    rest = mean_y - slope * mean_x
    left = sum((y - rest - slope * x) ** 2 for x, y in points)
    total = sum((y - mean_y) ** 2 for _x, y in points)
    if slope <= 0 or rest < 0 or left > (1 - MIN_R2) * total:
        return None, None
    return rest, 'fit'


def heat_loss(gas: list[Period], measured, base: float | None, *, with_cost=False) -> dict:
    """Gas a day for each degree that it is colder outside."""
    used = [(p, m) for p, m in zip(gas, measured) if m['coverage'] >= COVERED and m['need'] >= COLD_DAY]
    if not used or base is None:
        return {'available': False}
    kwh = sum(max(0.0, p.kwh - base * p.days) for p, _m in used)
    need = sum(m['need'] * p.days for p, m in used)  # K h
    result = {'available': True, 'kwh': kwh / need * 24, 'periods': len(used)}
    costs = [p.cost for p, _m in used if p.cost is not None and isfinite(p.cost) and p.cost >= 0]
    if with_cost and len(costs) == len(used):
        result['cost_per_kwh'] = sum(costs) / sum(p.kwh for p, _m in used)
    return result


def split_change(before: float, now: float, base: float, weather_before: float, weather_now: float) -> dict:
    """Relative change, and how much of it the weather explains. The residual includes all unmodelled effects."""
    weather = max(0.0, before - base) * (weather_now / weather_before - 1) / before
    total = now / before - 1
    return {'total': total, 'weather': weather, 'own': total - weather}


def _complete_span(periods, first, end):
    """Actual contiguous periods: not an allocation of a crossing invoice."""
    if first >= end:
        return []
    inside = [p for p in periods if first <= p.first < p.end <= end]
    cursor = first
    for period in inside:
        if period.first != cursor:
            return []
        cursor = period.end
    return inside if cursor == end else []


def _month_use(periods, daily, first: date, end: date) -> dict | None:
    """A day's gas, cost, weather and room of a month whose gas is recorded without a gap."""
    found = _complete_span(periods, first, end)
    if not found:
        return None
    days = (end - first).days
    measured = _measured(daily, first, end)
    known = measured['coverage'] >= COVERED
    paid = all(p.cost is not None and isfinite(p.cost) and p.cost >= 0 for p in found)
    return {
        'span': [first.isoformat(), (end - timedelta(days=1)).isoformat()],
        'days': days,
        'm3': sum(p.m3 for p in found) / days,
        'kwh': sum(p.kwh for p in found) / days,
        'cost': sum(p.cost for p in found) / days if paid else None,
        **{key: measured[key] if known else None for key in ('outdoor', 'room', 'weather')},
    }


def _against(now: dict, before: dict, base: float | None) -> dict:
    """The month before, the change since then and, where it can be told, the weather's part of it."""
    result = {key: value for key, value in before.items() if key != 'weather'}
    result['total'] = now['m3'] / before['m3'] - 1
    cold = before['weather'], now['weather']
    if base is None or None in cold or min(cold) < COLD_DAY or max(cold) > SIMILAR_COLD * min(cold):
        return result
    if before['kwh'] - base < HEATING_SHARE * before['kwh']:
        return result
    result['weather'] = split_change(before['kwh'], now['kwh'], base, *cold)['weather']
    result['own'] = result['total'] - result['weather']
    if now['cost'] is not None:  # so far this month, at this month's price
        result['own_money'] = result['own'] * before['m3'] * now['days'] * now['cost'] / now['m3']
    return result


def month_comparison(periods, daily, today: date, base: float | None) -> dict:
    """This month's gas a day against the same month a year ago and, when the weather can be told apart, last month.

    Seasons change the gas from one month to the next more than anything at home does, so without the
    weather that comparison is left out. Bills that cross the end of a month are not divided.
    """
    month = today.replace(day=1)
    # Meter readings and bills can arrive some days late; daily means compare the days there are.
    last = max((p.end for p in periods if month <= p.first < p.end <= today), default=month)
    now = _month_use(periods, daily, month, last)
    year_ago, before = month.replace(year=month.year - 1), (month - timedelta(days=1)).replace(day=1)
    last_year = _month_use(periods, daily, year_ago, (year_ago + timedelta(days=32)).replace(day=1))
    last_month = _month_use(periods, daily, before, month)
    if last_year is None and last_month is None:
        return {'available': False, 'reason': 'missing'}
    if (now['days'] if now else (today - month).days) < COMPARED_DAYS:
        return {'available': False, 'reason': 'early', 'days': now['days'] if now else 0, 'needed': COMPARED_DAYS}
    if now is None:
        return {'available': False, 'reason': 'missing'}
    result = {'available': True, 'now': {key: value for key, value in now.items() if key != 'weather'}}
    if last_year is not None:
        result['last_year'] = _against(now, last_year, base)
    if last_month is not None:
        found = _against(now, last_month, base)
        if 'weather' in found:
            result['last_month'] = found
    if len(result) == 2:
        return {'available': False, 'reason': 'last_year'}
    return result


def _span(period) -> list[str]:
    """First and last day."""
    return [period.first.isoformat(), (period.end - timedelta(days=1)).isoformat()]


def selected_bounds(zone_name, now, start, end):
    """Same inclusive local-date validation and half-open interval as statistics."""
    if start is None or end is None:
        raise ValueError('both dates are required')
    return LocalStatistics.bounds('custom', zone_name, now, start, end)


def _selected(stats, zone, now, start, end, gas, summer, simulated_base_kwh):
    first_stamp, until = selected_bounds(zone.key if isinstance(zone, ZoneInfo) else 'UTC', now, start, end)
    first_day, last_day = date.fromisoformat(start), date.fromisoformat(end)
    after_day = last_day + timedelta(days=1)

    # Only completed gas periods fully within the chosen interval. A monthly
    # bill cannot be apportioned to a week or a day without an actual reading.
    closed = valid_periods(gas, min(after_day, datetime.fromtimestamp(until, zone).date()))
    in_range = [p for p in closed if p.first >= first_day]
    loss = {'available': False}
    if in_range:
        # Learn the non-heating allowance only from observations available by
        # the selected end. No future bill is used to explain historical heat.
        training, gains = _own_daily(stats, zone, until, closed, after_day)
        if simulated_base_kwh is None:
            base, _source = hot_water(closed, [_measured(training, p.first, p.end) for p in closed], summer)
        else:
            base = simulated_base_kwh
        daily, _ = _daily(stats, zone, gains, until, since=first_stamp)
        loss = heat_loss(in_range, [_measured(daily, p.first, p.end) for p in in_range], base, with_cost=True)
    return {
        'available': True,
        'start': start,
        'end': end,
        'cooling': cooling(stats.hours, until, excluded=stats.thermal.excluded, since=first_stamp),
        'warming': warming(stats.warmups, until, since=first_stamp),
        'loss': loss,
        'thermal': stats.thermal.report(until, since=first_stamp),
    }


# --- One report for the panel ----------------------------------------------------


def report(
    stats: LocalStatistics,
    zone_name: str,
    now: float,
    gas=(),
    summer=(6, 7, 8, 9),
    *,
    simulated_base_kwh: float | None = None,
    ahead: dict[date, float] | None = None,
    start: str | None = None,
    end: str | None = None,
) -> dict:
    """Everything but the forecast. ``gas``: periods of ``gas.periods``, oldest first;
    ``ahead``: {day: mean outdoor temperature} by the weather forecast."""
    zone: tzinfo
    try:
        zone = ZoneInfo(zone_name)
    except (ValueError, TypeError, KeyError):
        zone = timezone.utc
    today = datetime.fromtimestamp(now, zone).date()
    readings, gas = gas, valid_periods(gas, today)
    daily, gains = _own_daily(stats, zone, now, gas, today)
    if gas:
        measured = [_measured(daily, period.first, period.end) for period in gas]
        # The demo generates winter records only. Its known daily allowance
        # is labelled explicitly and must never be inferred from a summer date.
        if simulated_base_kwh is None:
            base, source = hot_water(gas, measured, summer)
        else:
            base, source = simulated_base_kwh, 'simulation'
        loss = heat_loss(gas, measured, base)
        rows = [
            {
                'span': _span(period),
                'm3': period.m3,
                'kwh': period.kwh,
                'exact': period.exact,
                'cost': period.cost,
                'days': period.days,
                'heat_per_day': m['heat_per_day'] if m['coverage'] >= COVERED else None,
                'outdoor': m['outdoor'] if m['coverage'] >= COVERED else None,
            }
            for period, m in zip(gas, measured)
        ][-SHOWN:]
    else:
        base, source, rows, loss = None, None, [], {'available': False}
    result = {
        'cooling': cooling(stats.hours, now, excluded=stats.thermal.excluded),
        'warming': warming(stats.warmups, now),
        'loss': loss,
        'hot_water': {'kwh_per_day': base, 'source': source},
        'periods': rows,
        'gas_forecast': gas_forecast(daily, readings, today, ahead, gains),
        'month_comparison': month_comparison(gas, daily, today, base),
    }
    if start is not None or end is not None:
        result['selected'] = _selected(stats, zone, now, start, end, gas, summer, simulated_base_kwh)
    return result
