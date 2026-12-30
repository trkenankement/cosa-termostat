"""Read-only calendar-month gas estimates; no external weather or additional storage."""

from datetime import timedelta
from math import isfinite, sqrt
from statistics import median

MIN_COVERAGE = 0.8
MIN_DAYS = 7
MIN_PERIODS = 4
MIN_SPREAD = 48.0  # degree-hours/day, 2 K difference
RATE_MAX_AGE = 90
CALIBRATION_MAX_AGE = 400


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
    if slope <= 0 or base < 0 or base > min(y for _x, y, _w in rows):
        return None
    residual = sum(w * (y - base - slope * x) ** 2 for x, y, w in rows)
    r2 = 1 - residual / yy
    if r2 < 0.65:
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


def forecast(daily, periods, today):
    """Current calendar month, as of the last completed local day.

    Historical completed periods calibrate the gas model. No future weather
    is known: remaining days hold the recent recorded weather/heat behavior.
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
    past = [p for p in periods if p.end <= start and p.end >= start - timedelta(days=CALIBRATION_MAX_AGE)]
    observed = [p for p in periods if start <= p.first < p.end <= today]
    measured_days = {p.first + timedelta(days=n) for p in observed for n in range(p.days)}
    actual = sum(p.kwh for p in observed)
    own = _values(daily, start, today, 4)
    recent = _values(daily, today - timedelta(days=MIN_DAYS), today, 4)
    if len(own) < MIN_COVERAGE * elapsed or len(recent) < MIN_DAYS:
        return {**result, 'reason': 'weather'}
    # Missing weather days are never taken as zero demand.
    x_now = median(recent.values())
    most = max(recent.values())
    least = min(recent.values())
    unobserved = [start + timedelta(days=n) for n in range(elapsed) if start + timedelta(days=n) not in measured_days]
    rows = []
    for p in past:
        if not 14 <= p.days <= 45:
            continue
        known = _values(daily, p.first, p.end, 4)
        if len(known) >= MIN_COVERAGE * p.days:
            rows.append((sum(known.values()) / len(known), p.kwh / p.days, p.days))
    fit = _fit(rows)
    if fit and fit[4] - MIN_SPREAD <= x_now <= fit[5] + MIN_SPREAD:
        base, slope, rmse, r2, _lo, _hi = fit
        calibration = 1.0
        covered_measured = measured_days & own.keys()
        if len(measured_days) >= MIN_DAYS and len(covered_measured) >= MIN_COVERAGE * len(measured_days):
            expected = len(measured_days) * (
                base + slope * sum(own[d] for d in covered_measured) / len(covered_measured)
            )
            if expected <= 0 or not 0.5 <= actual / expected <= 1.5:
                return {**result, 'reason': 'calibration'}
            calibration = actual / expected
        heat = sum(own.get(d, x_now) for d in unobserved)
        modeled_days = remaining + len(unobserved)
        missing_weather = sum(d not in own for d in unobserved)
        spread = max(x_now - least, most - x_now, 24.0)
        kwh = actual + calibration * (base * modeled_days + slope * (heat + x_now * remaining))
        # Two sources of uncertainty: fit residual and observed recent weather variability.
        error = max(
            0.1 * (kwh - actual), calibration * (rmse * modeled_days + slope * spread * (remaining + missing_weather))
        )
        result.update(
            method='degree_hours',
            calibration_periods=len(rows),
            r2=round(r2, 2),
            base_kwh_day=round(base, 2),
            slope=round(slope, 4),
            recent_need=round(x_now, 1),
            calibration=round(calibration, 3),
        )
    else:
        previous = (start - timedelta(days=1)).replace(day=1)
        reference = None
        # Current weather vs matching earlier days, then the recent previous month.
        current_fixed = _values(daily, start, today, 5)
        current_mean = sum(current_fixed.values()) / len(current_fixed) if current_fixed else None
        if current_mean is not None and len(current_fixed) >= MIN_COVERAGE * elapsed:
            for ref in (prior, previous):
                if ref is None:
                    continue
                history = _same_month(past, ref)
                if not history:
                    continue
                ref_end = _month_after(ref)
                window_end = min(ref_end, ref + timedelta(days=elapsed)) if ref == prior else ref_end
                weather = _values(daily, ref, window_end, 5)
                if len(weather) < MIN_COVERAGE * (window_end - ref).days:
                    continue
                if not _comparable(current_mean, sum(weather.values()) / len(weather)):
                    continue
                # Also reject a substantially different remaining season within that reference month.
                rest = _values(daily, window_end, ref_end, 5)
                if window_end < ref_end and (
                    len(rest) < MIN_COVERAGE * (ref_end - window_end).days
                    or not _comparable(current_mean, sum(rest.values()) / len(rest))
                ):
                    continue
                reference = ref, ref_end, sum(p.kwh for p in history) / (ref_end - ref).days
                break
        if reference is None:
            return {**result, 'reason': 'calibration'}
        ref, ref_end, rate = reference
        # If there is sufficient measured part of the current month, it must support the reference too.
        if len(measured_days) >= MIN_DAYS and abs(actual / len(measured_days) - rate) > 0.35 * rate:
            return {**result, 'reason': 'calibration'}
        modeled_days = remaining + len(unobserved)
        kwh = actual + rate * modeled_days
        error = 0.30 * rate * modeled_days
        result.update(
            method='seasonal',
            reference=[ref.isoformat(), (ref_end - timedelta(days=1)).isoformat()],
            reference_kwh_day=round(rate, 2),
        )
    low, high = max(actual, kwh - error), max(kwh + error, actual)
    result.update(
        available=True,
        kwh=round(kwh, 2),
        low_kwh=round(low, 2),
        high_kwh=round(high, 2),
        measured_kwh=round(actual, 2) if measured_days else None,
        measured_m3=round(sum(p.m3 for p in observed), 3) if measured_days else None,
        measured_days=len(measured_days),
        modeled_days=modeled_days,
        weather_days=len(own),
    )
    # Recorded recent effective spend/kWh, not an official tariff or bill.
    paid = [
        p
        for p in past
        if p.cost is not None and isfinite(p.cost) and p.cost > 0 and p.end >= today - timedelta(days=RATE_MAX_AGE)
    ]
    if paid:
        rate = paid[-1].cost / paid[-1].kwh
        result.update(
            cost=round(kwh * rate, 2),
            low_cost=round(low * rate, 2),
            high_cost=round(high * rate, 2),
            cost_per_kwh=round(rate, 4),
            cost_reference=[paid[-1].first.isoformat(), (paid[-1].end - timedelta(days=1)).isoformat()],
        )
    return result
