"""Read-only calendar-month gas estimates; no external weather or additional storage."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from math import cos, isfinite, pi, sqrt
from statistics import median

from .efficiency import ASSUMED_GAINS

MIN_COVERAGE = 0.8
MIN_DAYS = 7
MIN_PERIODS = 4
MIN_SPREAD = 48.0  # degree-hours/day, 2 K difference
MIN_R2 = 0.65
COLD_DAY = 24.0  # K h a day: with less the home hardly needs heating
# Of the unheated periods, those with the least gas: holidays (Statistics Netherlands leaves out 2 of 5 months).
AWAY = 0.4
RATE_MAX_AGE = 90
CALIBRATION_MAX_AGE = 400
FADES = 0.9  # a day: how much of the last days' weather is left; checked with 20 years in five climates
SEASON_DAYS = 90  # recorded days that show the course of the year
SEASON_SPREAD = 0.05  # and how far apart in it they must be (variance of the cosine)
SEASON_SWING = 1.0  # K; with less there are no seasons
COLDEST = 25  # day of the year; in the south the warmest one
HEATED_DAYS = 30  # the last ones tell the room temperature
AHEAD = (
    7  # days of a weather forecast that are used; it is 1.4 C off on the seventh, and nobody measured the later ones
)
FEW_AHEAD = 3  # with fewer the last days tell more about the rest of the month


def _month_after(month):
    return (month + timedelta(days=32)).replace(day=1)


def valid_periods(periods, today):
    """No incomplete/future readings, invalid totals or overlapping bills."""
    found = sorted(
        (p for p in periods if p.first < p.end <= today and isfinite(p.kwh) and p.kwh > 0),
        key=lambda p: (p.first, p.end),
    )
    # Drop both ambiguous overlapping entries, rather than count either twice.
    return [
        p
        for i, p in enumerate(found)
        if not any(p.first < q.end and q.first < p.end for j, q in enumerate(found) if i != j)
    ]


def _covered(daily, day):
    row = daily.get(day)
    return row if row and row[3] >= MIN_COVERAGE * 86400 and row[0] >= MIN_COVERAGE * 86400 else None


def _values(daily, first, end, index):
    result = {}
    for n in range((end - first).days):
        day = first + timedelta(days=n)
        row = _covered(daily, day)
        if row:
            value = row[index] * 86400 / row[3]
            if isfinite(value) and value >= 0:
                result[day] = value
    return result


def at_home(used) -> list[float]:
    """Gas a day of unheated periods without the lowest ones: people were away then."""
    return sorted(used)[round(AWAY * len(used)) :]


def _without_holidays(rows):
    """The same for the periods of the model, as long as enough of them are left."""
    mild = [y for x, y, _w in rows if x < COLD_DAY]
    lowest = min(at_home(mild), default=0.0)
    kept = [row for row in rows if row[0] >= COLD_DAY or row[1] >= lowest]
    return kept if len(kept) >= MIN_PERIODS else rows


def _fit(rows):
    """Period-weighted least squares, with independent periods and weather range."""
    if len(rows) < MIN_PERIODS or sum(w for _x, _y, w in rows) < 60:
        return None
    weight = sum(w for _x, _y, w in rows)
    mx = sum(x * w for x, _y, w in rows) / weight
    my = sum(y * w for _x, y, w in rows) / weight
    xx = sum(w * (x - mx) ** 2 for x, _y, w in rows)
    yy = sum(w * (y - my) ** 2 for _x, y, w in rows)
    if xx < weight * MIN_SPREAD**2 or yy <= 0:
        return None
    slope = sum(w * (x - mx) * (y - my) for x, y, w in rows) / xx
    base = my - slope * mx
    if slope <= 0 or base < 0:
        return None
    residual = sum(w * (y - base - slope * x) ** 2 for x, y, w in rows)
    r2 = 1 - residual / yy
    # The base may exceed the smallest period: a month on holiday uses less hot water than the others.
    if r2 < MIN_R2:
        return None
    return base, slope, sqrt(residual / weight), r2, min(x for x, _y, _w in rows), max(x for x, _y, _w in rows)


def _same_month(periods, first):
    """Require complete calendar-month coverage; never prorate a crossing bill."""
    end = _month_after(first)
    inside = [p for p in periods if first <= p.first < p.end <= end]
    cursor = first
    for p in inside:
        if p.first != cursor:
            return None
        cursor = p.end
    return inside if cursor == end else None


def _comparable(a, b):
    return abs(a - b) <= max(24.0, 0.25 * max(a, b))


@dataclass(frozen=True)
class _Month:
    """What is known of the current month: its gas so far, and the heat need of its days."""

    start: date
    today: date
    remaining: int  # days that are still to come, with today
    past: list  # earlier gas periods
    actual: float  # kWh measured this month
    measured_days: set
    unobserved: list  # days so far without measured gas
    own: dict  # day: heat need
    recent: list  # heat need of the last days
    ahead: dict  # day: mean outdoor temperature by the weather forecast
    gains: float  # K that sun, people and appliances heat the home

    @property
    def elapsed(self) -> int:
        return (self.today - self.start).days

    @property
    def modeled_days(self) -> int:
        return self.remaining + len(self.unobserved)


def _season(day: date) -> float:
    return cos((day.timetuple().tm_yday - COLDEST) / 365.25 * 2 * pi)


def _enough(daily, today: date, gains: float) -> float | None:
    """Above this outdoor temperature the home needs no heat. None: it was never heated."""
    heated = [row for day, row in sorted(daily.items()) if day < today and row[4] > 0][-HEATED_DAYS:]
    if not heated:
        return None
    return sum(row[6] for row in heated) / sum(row[0] for row in heated) - gains


def _usual_need(daily, today: date, days: int, enough: float) -> list[float]:
    """Heat need of each of the next days in usual weather. Empty: the records do not show the seasons yet.

    A cosine through the recorded outdoor temperatures. Five months of them already show where the year is
    heading, and it does as well as the same days of many earlier years.
    """
    known = [
        (_season(day), row[2] / row[3]) for day in daily if day < today and (row := _covered(daily, day)) is not None
    ]
    if len(known) < SEASON_DAYS:
        return []
    mean_x, mean_y = (sum(point[i] for point in known) / len(known) for i in (0, 1))
    spread = sum((x - mean_x) ** 2 for x, _y in known)
    if spread < SEASON_SPREAD * len(known):
        return []
    swing = sum((x - mean_x) * (y - mean_y) for x, y in known) / spread
    if abs(swing) < SEASON_SWING:
        return []
    coming = (today + timedelta(days=i) for i in range(days))
    return [max(0.0, enough - mean_y - swing * (_season(day) - mean_x)) * 24 for day in coming]


def _need_to_come(daily, month: _Month, recent: float) -> tuple[float, int]:
    """(heat need of a day of the rest of the month, how many of its days the weather forecast tells)

    After the forecast its weather, or without one that of the last days, fades into what is usual for the
    season: spring gets warmer and autumn colder. Without enough records it stays as it is.
    """
    enough = _enough(daily, month.today, month.gains)
    if enough is None:
        return recent, 0
    told = {}
    # Today's forecast often covers only the hours that are left of it.
    for i in range(1, min(AHEAD + 1, month.remaining)):
        outdoor = month.ahead.get(month.today + timedelta(days=i))
        if outdoor is not None:
            told[i] = max(0.0, enough - outdoor) * 24
    usual = _usual_need(daily, month.today, month.remaining, enough) or [recent] * month.remaining
    if len(told) >= FEW_AHEAD:
        unusual = sum(need - usual[i] for i, need in told.items()) / len(told)
        middle = sum(told) / len(told)
    else:
        unusual, middle = recent - usual[0], -(MIN_DAYS // 2)
    needs = [told.get(i, max(0.0, need + unusual * FADES ** abs(i - middle))) for i, need in enumerate(usual)]
    return sum(needs) / len(needs), len(told)


def _model(daily, past):
    """(points, fit) of the gas of earlier periods against their heat need."""
    rows = []
    for p in past:
        if not 14 <= p.days <= 45:
            continue
        known = _values(daily, p.first, p.end, 4)
        if len(known) >= MIN_COVERAGE * p.days:
            rows.append((sum(known.values()) / len(known), p.kwh / p.days, p.days))
    rows = _without_holidays(rows)
    return rows, _fit(rows)


def _before(periods, start: date) -> list:
    return [p for p in periods if p.end <= start and p.end >= start - timedelta(days=CALIBRATION_MAX_AGE)]


def explained(daily, periods, today: date) -> float | None:
    """How well the heat need explains the gas of the earlier periods (R2). None: too few of them."""
    fit = _model(daily, _before(valid_periods(periods, today), today.replace(day=1)))[1]
    return fit[3] if fit else None


def _by_weather(daily, month: _Month) -> dict | None:
    """From the heat need, as earlier periods relate it to gas. None: they do not cover this weather."""
    x_now = median(month.recent)
    rows, fit = _model(daily, month.past)
    if not fit or not fit[4] - MIN_SPREAD <= x_now <= fit[5] + MIN_SPREAD:
        return None
    base, slope, rmse, r2, _lo, _hi = fit
    own, measured, modeled_days = month.own, month.measured_days, month.modeled_days
    calibration = 1.0
    covered = measured & own.keys()
    if len(measured) >= MIN_DAYS and len(covered) >= MIN_COVERAGE * len(measured):
        heating = slope * sum(own[d] for d in covered) / len(covered)
        share = heating / (base + heating) if heating else 0.0
        ratio = month.actual / (len(measured) * (base + heating)) if base + heating else 1.0
        # Little hot water so far means that nobody was at home, not that the coming days need less.
        # Only as far as the gas heats does this month tell something about the rest of it.
        if share >= 0.5 and not 0.5 <= ratio <= 1.5:
            return {'reason': 'calibration'}
        calibration = min(1.5, 1 + (ratio - 1) * share)
    heat = sum(own.get(d, x_now) for d in month.unobserved)
    missing_weather = sum(d not in own for d in month.unobserved)
    to_come, told = _need_to_come(daily, month, x_now)
    spread = max(x_now - min(month.recent), max(month.recent) - x_now, 24.0)
    kwh = month.actual + calibration * (base * modeled_days + slope * (heat + to_come * month.remaining))
    # Two sources of uncertainty: fit residual and observed recent weather variability.
    error = max(
        0.1 * (kwh - month.actual),
        calibration * (rmse * modeled_days + slope * spread * (month.remaining - told / 2 + missing_weather)),
    )
    return {
        'estimate': (kwh, error),
        'method': 'degree_hours',
        'calibration_periods': len(rows),
        'r2': round(r2, 2),
        'base_kwh_day': round(base, 2),
        'slope': round(slope, 4),
        'recent_need': round(x_now, 1),
        'calibration': round(calibration, 3),
        'weather_ahead': told,
    }


def _reference_rate(daily, month: _Month, ref, *, whole) -> float | None:
    """kWh a day of an earlier month if its weather was like now. ``whole``: compare with all of it."""
    history = _same_month(month.past, ref)
    current = _values(daily, month.start, month.today, 5)
    if not history or not current or len(current) < MIN_COVERAGE * month.elapsed:
        return None
    mean = sum(current.values()) / len(current)
    ref_end = _month_after(ref)
    window_end = ref_end if whole else min(ref_end, ref + timedelta(days=month.elapsed))
    # The matching days, and also the rest of that month: its season must not differ much.
    for first, end in ((ref, window_end), (window_end, ref_end)):
        if first == end:
            continue
        weather = _values(daily, first, end, 5)
        if len(weather) < MIN_COVERAGE * (end - first).days:
            return None
        if not _comparable(mean, sum(weather.values()) / len(weather)):
            return None
    return sum(p.kwh for p in history) / (ref_end - ref).days


def _by_season(daily, month: _Month, prior) -> dict:
    """From one earlier month with the same weather: last year's, else the one before this."""
    previous = (month.start - timedelta(days=1)).replace(day=1)
    for ref in (prior, previous):
        rate = None if ref is None else _reference_rate(daily, month, ref, whole=ref != prior)
        if rate is not None:
            break
    else:
        return {'reason': 'calibration'}
    # If there is sufficient measured part of the current month, it must support the reference too.
    measured = len(month.measured_days)
    if measured >= MIN_DAYS and abs(month.actual / measured - rate) > 0.35 * rate:
        return {'reason': 'calibration'}
    rest = rate * month.modeled_days
    return {
        'estimate': (month.actual + rest, 0.30 * rest),
        'method': 'seasonal',
        'reference': [ref.isoformat(), (_month_after(ref) - timedelta(days=1)).isoformat()],
        'reference_kwh_day': round(rate, 2),
    }


def _costs(past, today, kwh, low, high) -> dict:
    """Recorded recent effective spend/kWh, not an official tariff or bill."""
    oldest = today - timedelta(days=RATE_MAX_AGE)
    paid = [p for p in past if p.cost is not None and isfinite(p.cost) and p.cost > 0 and p.end >= oldest]
    if not paid:
        return {}
    last = paid[-1]
    rate = last.cost / last.kwh
    return {
        'cost': round(kwh * rate, 2),
        'low_cost': round(low * rate, 2),
        'high_cost': round(high * rate, 2),
        'cost_per_kwh': round(rate, 4),
        'cost_reference': [last.first.isoformat(), (last.end - timedelta(days=1)).isoformat()],
    }


def forecast(daily, periods, today, ahead=None, gains=ASSUMED_GAINS):
    """Current calendar month, as of the last completed local day.

    Historical completed periods calibrate the gas model. ``ahead``: {day: mean
    outdoor temperature in C} by a weather forecast. After it the weather fades
    into what the records show to be usual for the season. ``gains``: those that
    ``daily`` was made with.
    The range is an explicit scenario envelope, not a probability interval.
    """
    start = today.replace(day=1)
    end = _month_after(start)
    elapsed, remaining = (today - start).days, (end - today).days
    result = {
        'available': False,
        'month': [start.isoformat(), (end - timedelta(days=1)).isoformat()],
        'through': (today - timedelta(days=1)).isoformat(),
    }
    # Days with a reading of no gas are measured days too: nobody was at home.
    idle = [p for p in periods if p.kwh == 0 and start <= p.first < p.end <= today]
    periods = valid_periods(periods, today)
    if not periods:
        return {**result, 'reason': 'gas'}
    # A fully covered same calendar month last year is useful context even
    # without weather or sufficient current data. Never call it a forecast.
    prior = start.replace(year=start.year - 1) if start.year > 1 else None
    if prior is not None and (reference := _same_month(periods, prior)):
        result['benchmark'] = {
            'kwh': sum(p.kwh for p in reference),
            'm3': sum(p.m3 for p in reference),
            'span': [prior.isoformat(), (_month_after(prior) - timedelta(days=1)).isoformat()],
        }
    if elapsed < MIN_DAYS:
        return {**result, 'reason': 'early'}
    past = _before(periods, start)
    observed = [p for p in periods if start <= p.first < p.end <= today]
    measured_days = {p.first + timedelta(days=n) for p in [*observed, *idle] for n in range(p.days)}
    actual = sum(p.kwh for p in observed)
    own = _values(daily, start, today, 4)
    recent = _values(daily, today - timedelta(days=MIN_DAYS), today, 4)
    if len(own) < MIN_COVERAGE * elapsed or len(recent) < MIN_DAYS:
        return {**result, 'reason': 'weather'}
    # Missing weather days are never taken as zero demand.
    days = [start + timedelta(days=n) for n in range(elapsed)]
    unobserved = [d for d in days if d not in measured_days]
    month = _Month(
        start, today, remaining, past, actual, measured_days, unobserved, own, list(recent.values()), ahead or {}, gains
    )
    found = _by_weather(daily, month) or _by_season(daily, month, prior)
    if 'reason' in found:
        return {**result, **found}
    kwh, error = found.pop('estimate')
    low, high = max(actual, kwh - error), max(kwh + error, actual)
    return {
        **result,
        **found,
        'available': True,
        'kwh': round(kwh, 2),
        'low_kwh': round(low, 2),
        'high_kwh': round(high, 2),
        'measured_kwh': round(actual, 2) if measured_days else None,
        'measured_m3': round(sum(p.m3 for p in observed), 3) if measured_days else None,
        'measured_days': len(measured_days),
        'modeled_days': month.modeled_days,
        'weather_days': len(own),
        **_costs(past, today, kwh, low, high),
    }
