"""Monthly local gas forecast: calibration, data coverage, costs and calendar bounds."""

from datetime import date, timedelta

from custom_components.cosa_termostat.gas import Period, periods as gas_periods
from custom_components.cosa_termostat.gas_forecast import forecast, valid_periods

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


def test_the_last_days_fade_into_the_same_days_of_earlier_years():
    daily, periods = calibrated()
    before = forecast(daily, periods, TODAY)
    span(daily, date(2025, 12, 12), date(2025, 12, 25), 320)
    assert forecast(daily, periods, TODAY) == before  # 13 of 17 days are too few
    span(daily, date(2025, 12, 12), date(2026, 1, 4), 320)
    found = forecast(daily, periods, TODAY)
    # 220 now against 320 then: the difference shrinks by a tenth a day.
    need = sum(320 - 100 * 0.9 ** (3 + i) for i in range(17))
    assert abs(found['kwh'] - (14 * 27 + 17 * 5 + 0.1 * need)) < 0.01
    assert found['measured_kwh'] == before['measured_kwh']
    span(daily, date(2024, 12, 12), date(2025, 1, 4), 120)  # all the years before count alike
    need = sum(220 for _ in range(17))
    assert abs(forecast(daily, periods, TODAY)['kwh'] - (14 * 27 + 17 * 5 + 0.1 * need)) < 0.01


def test_the_year_before_a_leap_day():
    daily, periods = {}, []
    for month, degree in ((8, 20), (9, 100), (10, 220), (11, 340), (12, 300)):
        first = date(2027, month, 1)
        end = (first + timedelta(days=32)).replace(day=1)
        span(daily, first, end, degree)
        periods.append(gas(first, end, 5 + degree * 0.1))
    today = date(2028, 2, 29)
    span(daily, date(2028, 1, 1), today, 220)
    span(daily, date(2027, 2, 25), date(2027, 3, 4), 320)
    periods += [gas(date(2028, 1, 1), date(2028, 2, 1), 27), gas(date(2028, 2, 1), today, 27)]
    assert abs(forecast(daily, periods, today)['kwh'] - (28 * 27 + 5 + 0.1 * (320 - 100 * 0.9**3))) < 0.01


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
