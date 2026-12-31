"""Monthly local gas forecast: calibration, data coverage, costs and calendar bounds."""

from datetime import date, timedelta
from math import cos, pi

import pytest

from custom_components.cosa_termostat.gas import Period, periods as gas_periods
from custom_components.cosa_termostat.gas_forecast import _enough, _usual_need, forecast, valid_periods

START = date(2026, 12, 1)
TODAY = date(2026, 12, 15)


def span(daily, start, end, demand, coverage=86400):
    for n in range((end - start).days):
        daily[start + timedelta(days=n)] = [
            coverage,
            coverage / 2,
            0,
            coverage,
            demand * coverage / 86400,
            demand * coverage / 86400,
            20 * coverage,
        ]


def gas(start, end, rate, cost=None):
    value = rate * (end - start).days
    return Period(start, end, value / 10, value, cost)


def calibrated():
    daily, periods = {}, []
    for month, degree in zip((8, 9, 10, 11), (20, 100, 220, 340)):
        start = date(2026, month, 1)
        end = date(2026, month + 1, 1)
        span(daily, start, end, degree)
        rate = 5 + degree * 0.1
        periods.append(gas(start, end, rate, cost=rate * (end - start).days * 2))
    span(daily, START, TODAY, 220)
    periods.append(gas(START, TODAY, 27))
    return daily, periods


def test_period_regression_calibrates_and_anchors_measured_month():
    daily, periods = calibrated()
    found = forecast(daily, periods, TODAY)
    assert found['available'] and found['method'] == 'degree_hours'
    assert found['r2'] == 1 and found['calibration_periods'] == 4
    assert found['kwh'] == 31 * 27
    assert found['measured_days'] == 14 and found['measured_kwh'] == 14 * 27
    assert found['modeled_days'] == 17
    assert found['low_kwh'] >= found['measured_kwh'] and found['high_kwh'] > found['kwh'] > found['low_kwh']
    assert found['cost'] == found['kwh'] * 2 and found['cost_per_kwh'] == 2
    assert found['through'] == '2026-12-14'
    assert found['month'] == ['2026-12-01', '2026-12-31']


def test_a_month_on_holiday_does_not_refuse_the_model():
    daily, periods = {}, []
    for month, degree, rate in ((6, 0, 4.7), (7, 0, 5.4), (8, 0, 2.6), (9, 20, 7.2), (10, 200, 25), (11, 340, 39.2)):
        first, end = date(2026, month, 1), date(2026, month + 1, 1)
        span(daily, first, end, degree)
        periods.append(gas(first, end, rate))
    span(daily, START, TODAY, 220)
    periods.append(gas(START, TODAY, 27))
    found = forecast(daily, periods, TODAY)
    assert found['method'] == 'degree_hours'
    assert 4.9 < found['base_kwh_day'] < 5.5  # the month on holiday is left out
    assert abs(found['kwh'] - 31 * 27) < 10


def seasons(first, today, coldest=25, unusual=0.0, swing=-9.0):
    """(weather, gas periods) of a home at 20 C; ``unusual``: K warmer than the season in the last ten days."""
    daily, need = {}, {}
    for n in range((today - first).days + 31):
        day = first + timedelta(days=n)
        usual = 14 + swing * cos((day.timetuple().tm_yday - coldest) / 365.25 * 2 * pi)
        out = usual + (unusual if 0 < (today - day).days <= 10 else 0)
        need[day] = max(0.0, 17.2 - out) * 24
        if day < today:
            daily[day] = [86400, 40000, out * 86400, 86400, need[day], need[day], 20 * 86400]
    periods, start = [], first
    while start < today:
        end = min(today, (start + timedelta(days=32)).replace(day=1))
        heat = sum(need[start + timedelta(days=n)] for n in range((end - start).days))
        periods.append(gas(start, end, 5 + 0.1 * heat / (end - start).days))
        start = end
    return daily, periods, need


def still_to_come(found):
    return found['kwh'] - found['measured_kwh']


def test_the_last_days_fade_into_the_season():
    # Spring gets warmer and autumn colder, also in the first year and south of the equator (warm in January).
    for first, today, swing in (
        (date(2026, 11, 1), date(2027, 4, 10), -9.0),
        (date(2027, 2, 1), date(2027, 10, 10), -9.0),
        (date(2027, 5, 1), date(2027, 10, 10), 9.0),
        (date(2027, 9, 1), date(2028, 2, 20), -9.0),  # a leap year
    ):
        daily, periods, need = seasons(first, today, swing=swing)
        found = forecast(daily, periods, today)
        days = found['modeled_days']
        right = sum(5 + 0.1 * need[today + timedelta(days=i)] for i in range(days))
        assert found['method'] == 'degree_hours' and abs(still_to_come(found) / right - 1) < 0.04, today
        as_lately = days * (5 + 0.1 * found['recent_need'])
        assert abs(as_lately / right - 1) > 0.05 or today.month == 2, today


def test_a_warm_week_does_not_last_the_whole_month():
    today = date(2027, 1, 10)
    usual = forecast(*seasons(date(2026, 1, 1), today)[:2], today)
    warm = forecast(*seasons(date(2026, 1, 1), today, unusual=5)[:2], today)
    assert 118 < usual['recent_need'] - warm['recent_need'] < 122
    # 5 K at first, a tenth less every day: over 22 days about a third of it.
    less = (still_to_come(usual) - still_to_come(warm)) / (22 * 0.1 * 120)
    assert 0.25 < less < 0.4


def test_without_the_course_of_the_year_the_weather_stays_as_it_is():
    today = date(2027, 4, 10)
    daily, periods, _need = seasons(date(2026, 11, 1), today)
    short = {day: row for day, row in daily.items() if (today - day).days < 89}
    assert _usual_need(daily, today, 20, 17.2) and not _usual_need(short, today, 20, 17.2)
    never_heated = {day: [*row[:4], 0, *row[5:]] for day, row in daily.items()}
    assert _enough(daily, today, 2.8) == pytest.approx(17.2) and _enough(never_heated, today, 2.8) is None
    no_seasons, _periods, _need = seasons(date(2026, 11, 1), today, swing=0.5)
    assert not _usual_need(no_seasons, today, 20, 17.2)
    later = {**daily, today + timedelta(days=1): [86400, 0, 50 * 86400, 86400, 0, 0, 20 * 86400]}
    assert _usual_need(later, today, 20, 17.2) == _usual_need(daily, today, 20, 17.2)


def test_the_weather_forecast_tells_the_next_days():
    today = date(2027, 1, 10)
    daily, periods, need = seasons(date(2026, 1, 1), today)
    daily[today - timedelta(days=2)][4] += 100  # one cold day: the weather varies
    usual = forecast(daily, periods, today)
    assert usual['weather_ahead'] == 0

    def told(days, colder=5.0):
        out = {today + timedelta(days=i): 17.2 - need[today + timedelta(days=i)] / 24 - colder for i in days}
        return forecast(daily, periods, today, out)

    five = told(range(1, 6))
    assert five['weather_ahead'] == 5
    # 5 K colder for five days is 60 kWh more; after them it fades instead of ending at once.
    more = five['kwh'] - usual['kwh']
    assert 60 + 60 < more < 22 * 12 * 0.7
    # As usual: the same amount, but surer.
    as_usual = told(range(1, 6), colder=0)
    assert as_usual['kwh'] == pytest.approx(usual['kwh'], rel=0.01)
    assert as_usual['high_kwh'] - as_usual['low_kwh'] < usual['high_kwh'] - usual['low_kwh']
    # Today's own forecast, days after the seventh, of the past and of next month change nothing.
    assert told([-1, 0, 8, 9]) == usual
    assert told(range(-2, 20))['weather_ahead'] == 7
    # A day or two are used as they are, and do not speak for the whole month.
    two = told([1, 2])
    assert two['weather_ahead'] == 2 and two['kwh'] - usual['kwh'] == pytest.approx(24, abs=1)


def test_the_weather_forecast_ends_with_the_month():
    today = date(2027, 1, 30)
    daily, periods, need = seasons(date(2026, 1, 1), today)
    ahead = {today + timedelta(days=i): 0.0 for i in range(1, 8)}
    found = forecast(daily, periods, today, ahead)
    assert found['modeled_days'] == 2 and found['weather_ahead'] == 1


def summer(used):
    """(weather, gas periods) up to 20 August; ``used``: kWh a day of August so far, 5 in the summer months before."""
    daily, periods = {}, []
    for month, degree in ((3, 340), (4, 220), (5, 100), (6, 0), (7, 0)):
        first, end = date(2026, month, 1), date(2026, month + 1, 1)
        span(daily, first, end, degree)
        periods.append(gas(first, end, 5 + degree * 0.1))
    first, today = date(2026, 8, 1), date(2026, 8, 20)
    span(daily, first, today, 0)
    return daily, [*periods, gas(first, today, used)], today


def test_a_holiday_does_not_lower_the_days_to_come():
    for used in (5, 1.5, 0):  # at home, away for most of the days, away until now
        daily, periods, today = summer(used)
        found = forecast(daily, periods, today)
        assert found['available'] and found['measured_days'] == 19 and found['modeled_days'] == 12
        assert found['measured_kwh'] == 19 * used
        assert abs(found['kwh'] - (19 * used + 12 * 5)) < 0.01


def test_a_meter_that_stands_still_this_month_is_still_read():
    days = {date(2026, 7, 1) + timedelta(days=i): 5.0 for i in range(31)}
    still = {date(2026, 8, 1) + timedelta(days=i): 0.0 for i in range(9)}
    today = date(2026, 8, 10)
    found = gas_periods({**days, **still}, {}, False, 10, today, kind='meter')
    assert [(p.first.month, p.days, p.kwh) for p in found] == [(7, 31, 155), (8, 9, 0)]
    assert valid_periods(found, today) == found[:1]  # nothing to compare or to learn from
    # Zeroes alone are no gas source, and an older month without gas is left out as before.
    assert gas_periods(still, {}, False, 10, today, kind='meter') == []
    later = {date(2026, 9, 1) + timedelta(days=i): 5.0 for i in range(9)}
    found = gas_periods({**days, **still, **later}, {}, False, 10, date(2026, 9, 10), kind='meter')
    assert [p.first.month for p in found] == [7, 9]


def test_current_month_measurement_correction_is_applied_to_remaining_days():
    daily, periods = calibrated()
    periods[-1] = gas(START, TODAY, 30)
    found = forecast(daily, periods, TODAY)
    # 3 kWh a day more than the model's 27, of which 22 heat: only that share goes on for the rest of the month.
    correction = 1 + (30 / 27 - 1) * 22 / 27
    assert found['available'] and abs(found['kwh'] - (14 * 30 + 17 * 27 * correction)) < 0.01
    assert found['calibration'] == round(correction, 3)
    periods[-1] = gas(START, TODAY, 80)
    assert forecast(daily, periods, TODAY)['reason'] == 'calibration'


def test_future_weather_and_periods_cannot_influence_forecast():
    daily, periods = calibrated()
    expected = forecast(daily, periods, TODAY)
    span(daily, TODAY, date(2027, 1, 1), 100000)
    periods.append(gas(TODAY, date(2027, 1, 1), 20000, 1000000))
    assert forecast(daily, periods, TODAY) == expected


def test_lack_of_recent_or_current_weather_never_means_zero_gas():
    daily, periods = calibrated()
    assert forecast(daily, periods, date(2026, 12, 5))['reason'] == 'early'
    assert forecast(daily, [], TODAY)['reason'] == 'gas'
    daily.pop(TODAY - timedelta(days=1))
    assert forecast(daily, periods, TODAY)['reason'] == 'weather'


def test_seasonal_year_reference_only_with_comparable_complete_records():
    daily = {}
    old = date(2025, 12, 1)
    old_end = date(2026, 1, 1)
    span(daily, old, old_end, 220)
    span(daily, START, TODAY, 225)
    periods = [gas(old, old_end, 30)]
    found = forecast(daily, periods, TODAY)
    assert found['available'] and found['method'] == 'seasonal'
    assert found['kwh'] == 930 and found['measured_kwh'] is None
    assert found['low_kwh'] == 651 and found['high_kwh'] == 1209
    assert found['reference'] == ['2025-12-01', '2025-12-31']
    assert 'cost' not in found
    assert not forecast(daily, [gas(old + timedelta(days=1), old_end, 30)], TODAY)['available']
    span(daily, START, TODAY, 400)
    assert not forecast(daily, periods, TODAY)['available']


def test_comparable_previous_month_and_leap_calendar():
    daily = {}
    previous = date(2024, 1, 1)
    start = date(2024, 2, 1)
    today = date(2024, 2, 15)
    span(daily, previous, start, 200)
    span(daily, start, today, 200)
    found = forecast(daily, [gas(previous, start, 20)], today)
    assert found['reference'] == ['2024-01-01', '2024-01-31']
    assert found['month'] == ['2024-02-01', '2024-02-29']
    assert found['kwh'] == 29 * 20


def test_overlaps_and_zero_periods_are_not_valid():
    a = gas(date(2026, 11, 1), START, 5)
    b = gas(date(2026, 11, 15), START, 10)
    c = gas(START, TODAY, 0)
    assert valid_periods([a, b, c], TODAY) == []


def test_same_calendar_month_is_recorded_benchmark_without_weather():
    old = date(2025, 12, 1)
    old_end = date(2026, 1, 1)
    found = forecast({}, [gas(old, old_end, 30)], TODAY)
    assert not found['available'] and found['reason'] == 'weather'
    assert found['benchmark'] == {'kwh': 930, 'm3': 93, 'span': ['2025-12-01', '2025-12-31']}
    assert 'kwh' not in found and 'cost' not in found
    assert 'benchmark' not in forecast({}, [gas(old + timedelta(days=1), old_end, 30)], TODAY)
    assert 'benchmark' not in forecast({}, [gas(old - timedelta(days=2), old_end, 30)], TODAY)


def test_crossing_bill_not_used_as_measured_month_part():
    daily, periods = calibrated()
    periods[-1] = gas(date(2026, 11, 20), TODAY, 20)
    found = forecast(daily, periods, TODAY)
    assert not found['available'] or found['measured_kwh'] is None


def test_partial_month_cost_cannot_be_used_as_a_tariff():
    daily, periods = calibrated()
    meter = {date(2026, 11, i): 39 for i in range(1, 31)}
    periods[-2] = gas_periods(meter, {min(meter): 78}, False, 10, TODAY)[0]
    found = forecast(daily, periods, TODAY)
    assert found['cost_reference'] == ['2026-10-01', '2026-10-31']
    assert found['cost_per_kwh'] == 2
    periods = [p._replace(cost=None) for p in periods[:-2]] + periods[-2:]
    found = forecast(daily, periods, TODAY)
    assert found['available'] and 'cost' not in found
