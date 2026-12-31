"""Gas use from Home Assistant's Energy page: bills or a meter, in m³ or kWh. Pure arithmetic.

An owner who types in bills gives one jump a month; a meter gives a little every day. Both become
periods with a first day, the day after the last one, the gas and its cost.
"""

from __future__ import annotations

from datetime import date, timedelta
import math
from statistics import median
from typing import NamedTuple

# Heating value of the gas that Turkish bills count with, 9155 kcal/m³ (EPDK decision 4416). A bill counts with
# the upper heating value of its own month, so this can be changed in the settings.
KWH_PER_M3 = 10.64
FACTOR_LIMITS = (5.0, 35.0)  # also other gases
BILL_GAP = 5  # days; entries further apart than this are bills, not a meter
LONGEST_BILL = 130  # days; a longer pause is a missing bill, not one long period
DATES = ('auto', 'end', 'start')
KINDS = ('auto', 'bills', 'meter')
BILL_USE_GAP = 20  # days between amounts; a meter that is read daily does not stand still that long, again and again


class Period(NamedTuple):
    first: date
    end: date  # the first day that no longer belongs to it
    m3: float
    kwh: float
    cost: float | None
    exact: bool = False  # both volume and energy were recorded, not inferred

    @property
    def days(self) -> int:
        return (self.end - self.first).days


def is_billed(days) -> bool:
    """Whether ``days`` (sorted, including observed zeroes) are single entries, one for each bill."""
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    return not gaps or median(gaps) >= BILL_GAP


def _billed(values, today, kind='auto'):
    if kind != 'auto':
        return kind == 'bills'
    # Today's unfinished meter reading must not change an established cadence.
    closed = sorted(day for day in values if day < today)
    if is_billed(closed if len(closed) >= 2 else sorted(values)):
        return True
    # Bills typed into a helper: it has a record every day, but an amount only once a month.
    used = [day for day in sorted(values) if values[day] > 0]
    return len(used) >= 2 and median((b - a).days for a, b in zip(used, used[1:])) >= BILL_USE_GAP


def _month_after(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


def _month_before(day: date) -> date:
    last = day.replace(day=1) - timedelta(days=1)
    return last.replace(day=min(day.day, last.day))


def bill_spans(days, dates='auto') -> list[tuple[date, date]]:
    """First day and end of each bill. ``dates``: what the entry's date is, the end or the start of the period.

    Entries that all stand on the first of a month mean that month: the Energy page shows them there.
    """
    by_month = dates == 'auto' and len(days) > 1 and all(day.day == 1 for day in days)
    if by_month:
        return [(day, _month_after(day)) for day in days]
    spans = []
    for i, day in enumerate(days):
        if dates == 'start':
            end = days[i + 1] if i + 1 < len(days) else day + timedelta(days=30)
            spans.append((day, end if (end - day).days <= LONGEST_BILL else day + timedelta(days=30)))
        else:
            first = days[i - 1] if i else _month_before(day)
            spans.append((first if (day - first).days <= LONGEST_BILL else _month_before(day), day))
    return spans


def periods(daily, costs, is_volume: bool, factor: float, today: date, dates='auto', *, kind='auto') -> list[Period]:
    """``daily``: {day: gas in m³ or kWh}, ``costs``: {day: money}; both hold what was added since the record before.

    ``kind``: what the records are, bills or a meter; 'auto' finds out.
    """
    daily = _valid_days(daily, today)
    if _billed(daily, today, kind):
        return _paired_bills(daily, {}, costs, is_volume, factor, today, dates)
    # The same calendar-month spans as with two units, keeping observed zeroes.
    return _paired_daily(daily, {}, costs, is_volume, factor, today)


def _valid_days(daily, today) -> dict[date, float]:
    """Keep observed zeroes (coverage), but not a missing or damaged reading."""
    return {
        day: amount
        for day, amount in daily.items()
        if day <= today and type(amount) in (float, int) and math.isfinite(amount) and amount >= 0
    }


def _both(amount, companion, is_volume, factor):
    """Amounts in base units; infer only the missing side, never add the two."""
    if amount > 0 and companion > 0:
        m3, kwh = (amount, companion) if is_volume else (companion, amount)
        return m3, kwh, True
    if amount > 0:
        m3, kwh = (amount, amount * factor) if is_volume else (amount / factor, amount)
    else:
        m3, kwh = (companion / factor, companion) if is_volume else (companion, companion * factor)
    return m3, kwh, False


def _paired_bills(primary, companion, costs, is_volume, factor, today, dates):
    """Pair bills only when both their dates match. Never count an overlapping bill twice."""
    first: dict = {}
    second: dict = {}
    for values, found in ((primary, first), (companion, second)):
        days = [day for day in sorted(values) if values[day] > 0]
        for span, day in zip(bill_spans(days, dates), days):
            if span[0] < span[1] <= today:
                found[span] = day, values[day]
    combined = [(span, day, value, second.get(span, (None, 0.0))[1]) for span, (day, value) in first.items()]
    for (start, end), (day, value) in second.items():
        if not any(start < stop and begin < end for begin, stop in first):
            combined.append(((start, end), day, 0.0, value))
    paid = dict.fromkeys((row[1] for row in combined), 0.0)
    for day, cost in costs.items():
        if paid and day <= today and type(cost) in (float, int) and math.isfinite(cost):
            nearest = min(paid, key=lambda known: abs((known - day).days))
            if abs((nearest - day).days) <= 10:
                paid[nearest] += cost
    result = []
    for (start, end), day, amount, other in sorted(combined):
        m3, kwh, exact = _both(amount, other, is_volume, factor)
        result.append(Period(start, end, m3, kwh, paid[day] or None, exact))
    return result


def _settled(values, today) -> tuple[dict[date, float], set[date]]:
    """({day: amount}, days whose amount stands in a later record) of the finished days.

    Home Assistant's amounts are differences of a running total: after days without a
    record, the next one also holds what was used on them. Within a month nothing is
    lost, so those days count with 0. Across a month's end the amount cannot be divided:
    neither those days nor the record after them are known.
    """
    days = sorted(day for day in values if day < today)
    known, held = {day: values[day] for day in days}, set()
    for before, after in zip(days, days[1:]):
        missing = [before + timedelta(days=i) for i in range(1, (after - before).days)]
        if not missing:
            continue
        if missing[0].replace(day=1) == after.replace(day=1):
            known.update(dict.fromkeys(missing, 0.0))
            held.update(missing)
        else:
            del known[after]
    return known, held


def _paired_daily(primary, companion, costs, is_volume, factor, today):
    """Month totals of the recorded days; do not stretch a period over days that nobody knows."""
    primary, held = _settled(primary, today)
    companion, other_held = _settled(companion, today)
    costs, _ = _settled(
        {day: cost for day, cost in costs.items() if type(cost) in (float, int) and math.isfinite(cost)}, today
    )
    result: list[Period] = []
    start = end = None
    m3 = kwh = cost = 0.0
    exact = cost_complete = True

    def finish():
        if start is None or end is None:
            return
        # This month without any gas so far is known too, after earlier use: the meter works, nobody is at home.
        idle = result and m3 == kwh == 0 and start.replace(day=1) == today.replace(day=1)
        if (m3 > 0 and kwh > 0) or idle:
            result.append(Period(start, end, m3, kwh, cost if cost_complete else None, exact))

    for day in sorted(primary.keys() | companion.keys()):
        if start is None or day != end or day.month != start.month:
            finish()
            start = day
            m3 = kwh = cost = 0.0
            exact = cost_complete = True
        end = day + timedelta(days=1)
        amount, other = primary.get(day, 0.0), companion.get(day, 0.0)
        in_both = day in primary and day in companion
        if in_both and (day in held or day in other_held):
            # The missing side comes with a later record: inferring it here would count it twice.
            (volume, energy), measured = (amount, other) if is_volume else (other, amount), True
        else:
            volume, energy, measured = _both(amount, other, is_volume, factor)
        m3 += volume
        kwh += energy
        # Never divide a partial cost by the full period's consumption.
        if day in costs:
            cost += costs[day]
        else:
            cost_complete = False
        # Both zero readings are a covered day, never inferred gas.
        exact &= measured or (amount == other == 0 and in_both)
    finish()
    return result


def paired_periods(
    daily, costs, is_volume: bool, factor: float, today: date, dates='auto', *, companion, kind='auto'
) -> list[Period]:
    """Opposite-unit gas statistics deliberately selected for the very same consumption.

    Meter/daily sources are aligned on the local calendar day. Sparse bills are
    aligned on identical period bounds. Mixing these cadences could count the
    same gas twice, so in that case the Energy source alone is used.
    """
    primary, other = _valid_days(daily, today), _valid_days(companion, today)
    if not any(other.values()):
        return periods(primary, costs, is_volume, factor, today, dates, kind=kind)
    if not any(primary.values()):
        return periods(other, costs, not is_volume, factor, today, dates, kind=kind)
    billed = _billed(primary, today, kind)
    if billed != _billed(other, today, kind):
        return periods(primary, costs, is_volume, factor, today, dates, kind=kind)
    if billed:
        return _paired_bills(primary, other, costs, is_volume, factor, today, dates)
    return _paired_daily(primary, other, costs, is_volume, factor, today)
