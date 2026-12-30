"""What the records say about the home itself: how it holds heat, how fast it warms up, what the cold costs.

Pure arithmetic on ``LocalStatistics`` and the gas periods. Formulas and limits: docs/isi-karnesi.md
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone, tzinfo
from math import ceil, isfinite
from statistics import median
from zoneinfo import ZoneInfo

from .efficiency import ASSUMED_GAINS, heated_days
from .gas import Period
from .gas_forecast import forecast as gas_forecast, valid_periods
from .statistics import OUTDOOR, LocalStatistics, WARM_AT, numeric

RECENT = 90 * 86400  # s; a home changes: new windows, another radiator
COMPARED = 520 * 86400  # s: a bill and the one a year before it; an older home may have been another one
FULL_HOUR = 3500  # s of records in an hour that is used for cooling
COOLING_HOURS = 12  # needed with the heating off
WARMUPS_NEEDED = 3
COVERED = 0.8  # share of a gas period that must be recorded
WEEK = 7 * 86400  # s of records before a month without gas is compared
COLD_DAY = 24.0  # K h a day: with less the home hardly needs heating
SHOWN = 13  # periods: a year and the same month before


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


def _pace(warmups) -> tuple[float, float, float]:
    """Hours for 1 C as ``base + slope * (outdoor - mean)``: (base, slope, mean outdoor).

    Without enough different weather the slope is 0 and the middle one counts.
    """
    paces = [(row[5], row[1] / 3600 / (row[3] - row[2])) for row in warmups]
    middle = median(pace for _out, pace in paces)
    known = [(out, pace) for out, pace in paces if out is not None]
    if not known:
        return middle, 0.0, 0.0
    mean = sum(out for out, _pace in known) / len(known)
    spread = sum((out - mean) ** 2 for out, _pace in known)
    if len(known) < 8 or spread < 4.0 * len(known):
        return middle, 0.0, mean
    level = sum(pace for _out, pace in known) / len(known)
    slope = sum((out - mean) * (pace - level) for out, pace in known) / spread
    # Warmer weather cannot slow a warm-up; such a slope is noise.
    return (level, slope, mean) if slope < 0 else (middle, 0.0, mean)


def warming(warmups, now: float, *, since=None) -> dict:
    """Minutes for 1 C more, from the timed warm-ups."""
    if since is None:
        rows = [row for row in warmups if now - RECENT <= row[0] <= now]
    else:
        rows = [row for row in warmups if since <= row[0] and row[0] + row[1] <= now]
    if len(rows) < WARMUPS_NEEDED:
        return {'available': False, 'missing': WARMUPS_NEEDED - len(rows)}
    base, _slope, mean = _pace(rows)
    return {'available': True, 'minutes_per_degree': base * 60, 'outdoor': mean, 'count': len(rows)}


def warm_up_seconds(warmups, now: float, rise: float, outdoor: float | None) -> float | None:
    """Expected time for ``rise`` C more at this outdoor temperature."""
    rows = [row for row in warmups if now - RECENT <= row[0] <= now]
    if len(rows) < WARMUPS_NEEDED or rise <= 0:
        return None
    base, slope, mean = _pace(rows)
    pace = base if outdoor is None else base + slope * (outdoor - mean)
    return max(pace, base / 3) * rise * 3600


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
    temperature. The fixed one tells the weather apart from what the owner changed: the mean of the days with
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
        day = days.setdefault(date_, [0.0] * 6)
        day[0] += valid
        day[1] += heat
        if covered:
            out = outdoor / covered
            day[2] += outdoor
            day[3] += covered
            if date_ in heated:
                day[4] += max(0.0, warmth / valid - gains - out) * covered / 3600
            day[5] += max(0.0, room - gains - out) * covered / 3600
    return days, room


def _measured(daily, first: date, end: date) -> dict:
    """The records of a span: means for a full day, so that gaps do not count as mild weather."""
    total = [0.0] * 6
    for day, row in daily.items():
        if first <= day < end:
            total = [a + b for a, b in zip(total, row)]
    valid, heat, outdoor, covered, own, fixed = total
    length = (end - first).days * 86400
    return {
        'recorded': valid,
        'covered': covered,
        'coverage': min(1.0, covered / length) if length else 0.0,
        'heat_per_day': heat / valid * 86400 if valid else None,
        'outdoor': outdoor / covered if covered else None,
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
        if data['recorded'] < COVERED * period.days * 86400 or data['heat_per_day'] != 0:
            continue
        days = [period.first + timedelta(days=i) for i in range(period.days)]
        if period.days >= 14 and sum(day.month in summer for day in days) >= 0.9 * len(days):
            warm.append(period.kwh / period.days)
    if warm:
        return median(warm), 'summer'
    points = [(m['need'], p.kwh / p.days) for p, m in zip(gas, measured) if m['coverage'] >= COVERED]
    if len(points) < 4:
        return None, None
    mean_x, mean_y = (sum(point[i] for point in points) / len(points) for i in (0, 1))
    spread = sum((x - mean_x) ** 2 for x, _y in points)
    if spread < len(points) * 48.0**2:  # 2 K between the periods
        return None, None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / spread
    rest = mean_y - slope * mean_x
    return (rest, 'fit') if slope > 0 and 0 <= rest < min(y for _x, y in points) else (None, None)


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


def _partner(spans, known, i: int) -> int | None:
    """The same period a year ago, else the latest one before."""
    earlier = [j for j in range(i) if known(j)]
    year = [j for j in earlier if abs((spans[i][0] - spans[j][0]).days - 365) <= 20]
    return year[-1] if year else earlier[-1] if earlier else None


def split_change(before: float, now: float, base: float, weather_before: float, weather_now: float) -> dict:
    """Relative change, and how much of it the weather explains. The residual includes all unmodelled effects."""
    weather = max(0.0, before - base) * (weather_now / weather_before - 1) / before
    total = now / before - 1
    return {'total': total, 'weather': weather, 'own': total - weather}


def compare_gas(gas: list[Period], measured, base: float | None) -> dict | None:
    """The latest gas period beside an earlier one."""
    if len(gas) < 2 or any(p.days <= 0 or p.kwh <= 0 for p in gas):
        return None
    last = len(gas) - 1
    spans = [(period.first, period.end) for period in gas]

    def covered(i):
        return measured[i]['coverage'] >= COVERED and measured[i]['weather'] >= COLD_DAY

    j = _partner(spans, covered, last) if base is not None and covered(last) else None
    knows_weather = j is not None
    if j is None:
        j = _partner(spans, lambda _i: True, last)
    if j is None:
        return None
    a, b = gas[last], gas[j]
    before, now = b.kwh / b.days, a.kwh / a.days
    result: dict = {'kind': 'gas', 'first': _span(b), 'second': _span(a), 'total': now / before - 1}
    if knows_weather and base is not None and before > base:
        result.update(split_change(before, now, base, measured[j]['weather'], measured[last]['weather']))
        if a.cost:
            result['money'] = result['own'] * before * a.days * a.cost / a.kwh
    return result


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


def current_month_comparison(periods, daily, today, base):
    """Weather attribution for the same current and prior-month records shown in the panel.

    Compare daily means across available complete preceding months, weighted
    by their actual calendar days. A missing month is not estimated, and a
    month included in the gas reference with missing weather invalidates
    attribution rather than changing the reference to different gas records.
    """
    if base is None:
        return None
    month = today.replace(day=1)
    # Meter readings and bills can arrive some days late; daily means compare the days there are.
    last = max((p.end for p in periods if month <= p.first < p.end <= today), default=month)
    current = _complete_span(periods, month, last)
    if not current:
        return None
    previous = []
    end = month
    for _ in range(3):
        first = (end - timedelta(days=1)).replace(day=1)
        found = _complete_span(periods, first, end)
        if found:
            previous.append((first, end, found))
        end = first
    if not previous:
        return None

    spans = [(month, last, current), *previous]
    measured = [_measured(daily, first, end) for first, end, _periods in spans]
    if any(m['coverage'] < COVERED or m['weather'] < COLD_DAY for m in measured):
        return None
    current_days = (last - month).days
    reference_days = sum((end - first).days for first, end, _found in previous)
    now_kwh = sum(p.kwh for p in current)
    before = sum(p.kwh for _, _, found in previous for p in found) / reference_days
    reference_weather = (
        sum(m['weather'] * (end - first).days for (first, end, _found), m in zip(previous, measured[1:]))
        / reference_days
    )
    if before <= base or now_kwh <= 0:
        return None
    result = split_change(before, now_kwh / current_days, base, reference_weather, measured[0]['weather'])
    result.update(
        months=[first.isoformat() for first, _end, _found in previous],
        reference_days=reference_days,
        current_days=current_days,
        through=(last - timedelta(days=1)).isoformat(),
    )
    if all(p.cost is not None and isfinite(p.cost) and p.cost >= 0 for p in current):
        rate = sum(p.cost for p in current) / now_kwh
        result['weather_money'] = result['weather'] * before * current_days * rate
        result['own_money'] = result['own'] * before * current_days * rate
    return result


def _span(period) -> list[str]:
    """First and last day."""
    return [period.first.isoformat(), (period.end - timedelta(days=1)).isoformat()]


def compare_heating(months: list[tuple[date, date]], measured) -> dict | None:
    """Without gas data: the heating time of this month beside an earlier one."""
    if len(months) < 2:
        return None

    def enough(i):
        m = measured[i]
        return m['covered'] >= WEEK and m['weather'] >= COLD_DAY and bool(m['heat_per_day'])

    # There may be several empty or insufficiently observed recent months.
    last = next((i for i in range(len(months) - 1, -1, -1) if enough(i)), None)
    if last is None or last == 0:
        return None
    j = _partner(months, enough, last)
    if j is None:
        return None
    a, b = measured[last], measured[j]
    parts = split_change(b['heat_per_day'], a['heat_per_day'], 0.0, b['weather'], a['weather'])
    spans = [[months[i][0].isoformat(), (months[i][1] - timedelta(days=1)).isoformat()] for i in (j, last)]
    return {'kind': 'time', 'first': spans[0], 'second': spans[1], **parts}


def calendar_months(daily, today: date) -> list[tuple[date, date]]:
    """The months with records, each with the day after its last one; the running month ends with today."""
    if not daily:
        return []
    month, found = min(daily).replace(day=1), []
    while month <= today:
        end = (month + timedelta(days=32)).replace(day=1)
        found.append((month, min(end, today + timedelta(days=1))))
        month = end
    return found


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
        training, _ = _daily(stats, zone, ASSUMED_GAINS, until)
        if simulated_base_kwh is None:
            base, _source = hot_water(closed, [_measured(training, p.first, p.end) for p in closed], summer)
        else:
            base = simulated_base_kwh
        daily, _ = _daily(stats, zone, ASSUMED_GAINS, until, since=first_stamp)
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
    start: str | None = None,
    end: str | None = None,
) -> dict:
    """Everything but the forecast. ``gas``: periods of ``gas.periods``, oldest first."""
    zone: tzinfo
    try:
        zone = ZoneInfo(zone_name)
    except (ValueError, TypeError, KeyError):
        zone = timezone.utc
    today = datetime.fromtimestamp(now, zone).date()
    gas = valid_periods(gas, today)
    daily, _room = _daily(stats, zone, ASSUMED_GAINS, now)
    if gas:
        measured = [_measured(daily, period.first, period.end) for period in gas]
        # The demo generates winter records only. Its known daily allowance
        # is labelled explicitly and must never be inferred from a summer date.
        if simulated_base_kwh is None:
            base, source = hot_water(gas, measured, summer)
        else:
            base, source = simulated_base_kwh, 'simulation'
        comparison, loss = compare_gas(gas, measured, base), heat_loss(gas, measured, base)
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
        months = calendar_months(daily, datetime.fromtimestamp(now, zone).date())
        measured = [_measured(daily, *month) for month in months]
        base, source, rows, loss = None, None, [], {'available': False}
        comparison = compare_heating(months, measured)
        if comparison is None:
            covered = sum(m['covered'] for m in measured[-1:])
            comparison = {'kind': 'none', 'missing_days': ceil(max(0.0, WEEK - covered) / 86400)}
    result = {
        'cooling': cooling(stats.hours, now, excluded=stats.thermal.excluded),
        'warming': warming(stats.warmups, now),
        'loss': loss,
        'hot_water': {'kwh_per_day': base, 'source': source},
        'comparison': comparison,
        'periods': rows,
        'gas_forecast': gas_forecast(daily, gas, today),
    }
    current_comparison = current_month_comparison(gas, daily, today, base)
    if current_comparison is not None:
        result['current_comparison'] = current_comparison
    if start is not None or end is not None:
        result['selected'] = _selected(stats, zone, now, start, end, gas, summer, simulated_base_kwh)
    return result
