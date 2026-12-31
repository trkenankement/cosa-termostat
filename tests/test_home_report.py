"""Gas periods, units and the home's heat report, checked against homes whose answer is known."""

from datetime import date, datetime, timedelta, timezone
import math
import unittest

from custom_components.cosa_termostat import demo, gas, home_report as hr
from custom_components.cosa_termostat.protocol_core import protocol as p
from custom_components.cosa_termostat.statistics import OUTDOOR, SIZE, LocalStatistics
from custom_components.cosa_termostat.thermal import BRIDGED

UTC = timezone.utc
START = datetime(2026, 11, 1, tzinfo=UTC)


def row(room, outdoor, heat=0.0, seconds=3600.0):
    values = [0.0] * SIZE
    values[0], values[1], values[4], values[5] = seconds, heat, room * seconds, room * seconds
    values[OUTDOOR], values[OUTDOOR + 1] = outdoor * seconds, seconds
    return values


def recorded(days, outdoor, heat, start=START, room=21.0):
    """Statistics with the same weather and heating for whole days."""
    stats = LocalStatistics(now=start.timestamp())
    for hour in range(days * 24):
        day = hour // 24
        value = outdoor(day) if callable(outdoor) else outdoor
        burning = heat(day) if callable(heat) else heat
        stats.hours[int(start.timestamp()) + hour * 3600] = row(room, value, burning)
    return stats


class GasPeriodTests(unittest.TestCase):
    today = date(2026, 12, 25)

    def periods(self, days, volume=True, costs=None, dates='auto', factor=10.0):
        return gas.periods(days, costs or {}, volume, factor, self.today, dates)

    def test_a_bill_covers_the_time_since_the_one_before(self):
        bills = {date(2026, 10, 14): 40.0, date(2026, 11, 15): 80.0, date(2026, 12, 14): 120.0}
        found = self.periods(bills, costs={date(2026, 12, 16): 1700.0})
        self.assertEqual([(x.first, x.end) for x in found][1:], [
            (date(2026, 10, 14), date(2026, 11, 15)), (date(2026, 11, 15), date(2026, 12, 14)),
        ])  # fmt: skip
        self.assertEqual(found[-1].cost, 1700.0)  # entered two days later than the gas
        self.assertIsNone(found[0].cost)

    def test_m3_and_kwh_give_the_same_periods(self):
        in_m3 = self.periods({date(2026, 11, 15): 80.0, date(2026, 12, 14): 120.0})
        in_kwh = self.periods({date(2026, 11, 15): 800.0, date(2026, 12, 14): 1200.0}, volume=False)
        self.assertEqual(in_m3, in_kwh)
        self.assertEqual((in_kwh[-1].m3, in_kwh[-1].kwh), (120.0, 1200.0))

    def test_entries_on_the_first_mean_that_month(self):
        found = self.periods({date(2026, m, 1): 50.0 for m in (10, 11, 12)})
        self.assertEqual(
            [(x.first, x.end) for x in found],
            [
                (date(2026, 10, 1), date(2026, 11, 1)),
                (date(2026, 11, 1), date(2026, 12, 1)),
            ],
        )  # fmt: skip  (December is not over)

    def test_date_can_be_the_start(self):
        found = self.periods({date(2026, 10, 14): 40.0, date(2026, 11, 15): 80.0}, dates='start')
        self.assertEqual((found[-1].first, found[-1].end), (date(2026, 11, 15), date(2026, 12, 15)))

    def test_a_missing_bill_does_not_stretch_the_next(self):
        found = self.periods({date(2026, 3, 14): 90.0, date(2026, 11, 15): 80.0})
        self.assertEqual(found[-1].first, date(2026, 10, 15))

    def test_a_meter_gives_calendar_months(self):
        daily = {date(2026, 11, 10) + timedelta(days=i): 2.0 for i in range(45)}
        found = self.periods(daily, costs={day: 28.0 for day in daily})
        self.assertEqual([(x.first, x.end, x.m3) for x in found], [
            (date(2026, 11, 10), date(2026, 12, 1), 42.0), (date(2026, 12, 1), date(2026, 12, 25), 48.0),
        ])  # fmt: skip
        self.assertEqual(found[0].cost, 21 * 28.0)

    def test_a_gap_within_a_month_comes_with_the_next_record(self):
        first = date(2026, 11, 1)
        days = {first + timedelta(days=i): 10.0 for i in range(54)}
        for i in range(9, 13):
            del days[first + timedelta(days=i)]
        days[first + timedelta(days=13)] = 50.0  # the difference to the last record before the gap
        costs = {day: amount * 2 for day, amount in days.items()}
        found = self.periods(days, costs=costs)
        self.assertEqual([(p.first, p.end, p.m3, p.cost) for p in found], [
            (first, date(2026, 12, 1), 300.0, 600.0), (date(2026, 12, 1), date(2026, 12, 25), 240.0, 480.0),
        ])  # fmt: skip

    def test_a_gap_over_the_end_of_a_month_is_not_divided(self):
        first = date(2026, 11, 1)
        days = {first + timedelta(days=i): 10.0 for i in range(54)}
        for i in range(28, 32):  # 29 November to 2 December
            del days[first + timedelta(days=i)]
        days[date(2026, 12, 3)] = 50.0
        found = self.periods(days, costs=days)
        self.assertEqual([(p.first, p.end, p.m3, p.cost) for p in found], [
            (first, date(2026, 11, 29), 280.0, 280.0), (date(2026, 12, 4), date(2026, 12, 25), 210.0, 210.0),
        ])  # fmt: skip

    def test_a_gap_that_goes_on_is_not_covered(self):
        first = date(2026, 12, 1)
        days = {first + timedelta(days=i): 10.0 for i in range(10)}
        days[self.today] = 150.0  # not over yet
        found = self.periods(days)
        self.assertEqual([(p.first, p.end, p.m3) for p in found], [(first, date(2026, 12, 11), 100.0)])

    def test_a_gap_in_one_unit_does_not_count_the_gas_twice(self):
        first = date(2026, 12, 1)
        m3 = {first + timedelta(days=i): 2.0 for i in range(10)}
        kwh = {day: 20.0 for day in m3}
        del kwh[first + timedelta(days=4)], kwh[first + timedelta(days=5)]
        kwh[first + timedelta(days=6)] = 60.0
        for args in ((kwh, {}, False), (m3, {}, True)):
            (period,) = gas.paired_periods(*args, 10, self.today, companion=m3 if args[0] is kwh else kwh)
            self.assertEqual((period.m3, period.kwh, period.exact), (20.0, 200.0, True))

    def test_monthly_bills_in_a_helper_with_a_record_every_day(self):
        days = {date(2026, 9, 1) + timedelta(days=i): 0.0 for i in range(110)}
        bills = {date(2026, 9, 14): 30.0, date(2026, 10, 14): 60.0, date(2026, 11, 14): 90.0, date(2026, 12, 14): 120.0}
        self.assertEqual(self.periods({**days, **bills}), self.periods(bills))
        kwh = {day: amount * 10 for day, amount in {**days, **bills}.items()}
        paired = gas.paired_periods({**days, **bills}, {}, True, 10, self.today, companion=kwh)
        self.assertEqual([(p.end, p.kwh, p.exact) for p in paired][-1], (date(2026, 12, 14), 1200.0, True))

    def test_the_owner_can_say_what_the_records_are(self):
        one = {date(2026, 12, 1) + timedelta(days=i): 120.0 if i == 13 else 0.0 for i in range(20)}
        (bill,) = gas.periods(one, {}, True, 10, self.today, kind='bills')
        self.assertEqual((bill.first, bill.end), (date(2026, 11, 14), date(2026, 12, 14)))
        (month,) = gas.periods(one, {}, True, 10, self.today, kind='meter')
        self.assertEqual((month.first, month.end), (date(2026, 12, 1), date(2026, 12, 21)))

    def test_infrequent_use_with_measured_zeroes_is_a_meter(self):
        days = {date(2026, 12, i): 10 if i in (1, 8) else 0 for i in range(1, 15)}
        expected = gas.Period(date(2026, 12, 1), date(2026, 12, 15), 20, 200, None)
        self.assertEqual(self.periods(days), [expected])
        companion = {day: value * 10 for day, value in days.items()}
        paired = gas.paired_periods(days, {}, True, 10, self.today, companion=companion)
        self.assertEqual(paired, [expected._replace(exact=True)])

    def test_meter_cost_requires_every_day_and_resets_at_month_boundary(self):
        first = date(2026, 11, 29)
        days = {first + timedelta(days=i): 1 for i in range(4)}
        for damaged in (None, float('nan'), float('inf'), False):
            costs = dict.fromkeys(days, 0)
            costs[first] = 5
            costs[date(2026, 11, 30)] = damaged
            self.assertEqual([p.cost for p in self.periods(days, costs=costs)], [None, None])

    def test_a_missing_cost_comes_with_the_next_one(self):
        first = date(2026, 11, 1)
        days = {first + timedelta(days=i): 10.0 for i in range(30)}
        costs = {day: 250.0 for day in days}
        del costs[date(2026, 11, 9)]
        costs[date(2026, 11, 10)] = 500.0
        self.assertEqual([p.cost for p in self.periods(days, costs=costs)], [7500.0])

    def test_partial_meter_day_excluded_from_both_totals(self):
        daily = {self.today - timedelta(days=i): 10 for i in range(35)}
        period = self.periods(daily, volume=False, costs=daily)[-1]
        self.assertEqual((period.kwh, period.cost), (10 * period.days, 10 * period.days))

    def test_nothing_entered(self):
        self.assertEqual(self.periods({}), [])
        self.assertEqual(self.periods({date(2026, 12, 1): 0.0, date(2026, 12, 2): -5.0}), [])

    def test_paired_records_prefer_both_actual_units_and_cost_once(self):
        first = date(2026, 12, 10)
        second, third = first + timedelta(days=1), first + timedelta(days=2)
        kwh = {first: 15, second: 22, third: 30}
        m3 = {first: 1.2, second: 2.4, third: 2.0}
        costs = {day: 5 for day in kwh}
        result = gas.paired_periods(kwh, costs, False, 10, self.today, companion=m3)
        self.assertEqual(len(result), 1)
        period = result[0]
        self.assertAlmostEqual(period.m3, 5.6)
        self.assertEqual((period.kwh, period.cost, period.exact), (67, 15, True))
        self.assertEqual(result, gas.paired_periods(m3, costs, True, 10, self.today, companion=kwh))

    def test_paired_records_estimate_only_missing_values_and_exclude_today(self):
        first = date(2026, 12, 10)
        second, third = first + timedelta(days=1), first + timedelta(days=2)
        kwh = {first: 15, second: 22, self.today: 500}
        m3 = {first: 1.2, third: 2}
        costs = {day: 5 for day in (first, second, third, self.today)}
        result = gas.paired_periods(kwh, costs, False, 10, self.today, companion=m3)
        self.assertEqual(len(result), 1)
        period = result[0]
        self.assertAlmostEqual(period.m3, 3.2)  # the third day's record also holds the second's gas
        self.assertEqual((period.kwh, period.cost, period.exact), (57, 15, False))
        self.assertEqual((period.first, period.end), (first, third + timedelta(days=1)))

    def test_sparse_bills_match_identical_spans_only(self):
        days = [date(2026, month, 14) for month in (10, 11, 12)]
        kwh = dict(zip(days, (400, 800, 1500)))
        m3 = dict(zip(days, (40, 80, 120)))
        result = gas.paired_periods(kwh, {days[-1]: 1800}, False, 10, self.today, companion=m3)
        self.assertEqual((result[-1].m3, result[-1].kwh, result[-1].cost, result[-1].exact), (120, 1500, 1800, True))
        shifted = {day + timedelta(days=1): amount for day, amount in m3.items()}
        result = gas.paired_periods(kwh, {}, False, 10, self.today, companion=shifted)
        self.assertEqual(sum(period.kwh for period in result), 2700)
        self.assertFalse(any(period.exact for period in result))


class CoolingTests(unittest.TestCase):
    def test_time_constant_of_a_known_home(self):
        hours, room, at = {}, 21.0, int(START.timestamp())
        for hour in range(30):
            after = room - (room - hr.ASSUMED_GAINS - 5.0) / 40.0
            hours[at + hour * 3600] = row((room + after) / 2, 5.0)
            room = after
        result = hr.cooling(hours, at + 31 * 3600)
        self.assertTrue(result['available'])
        self.assertAlmostEqual(result['time_constant'], 40.0, delta=0.6)

    def test_future_hours_do_not_train_cooling(self):
        now = int(START.timestamp())
        hours = {now + (i + 1) * 3600: row(24 - i * 0.2, 5.0) for i in range(20)}
        self.assertFalse(hr.cooling(hours, now)['available'])

    def test_heated_or_half_recorded_hours_do_not_count(self):
        at = int(START.timestamp())
        heated = {at + i * 3600: row(21 - i / 10, 5.0, heat=60.0 if i % 3 == 0 else 0.0) for i in range(60)}
        gaps = {at + i * 3600: row(21 - i / 10, 5.0, seconds=1800.0) for i in range(60)}
        sparse = {
            at + i * 3600: row(22 - i % 4, 5.0, seconds=1 if i % 4 == 0 else 3600) for i in range(60) if i % 4 != 3
        }
        unknown = {at + i * 3600: row(21 - i / 10, 5.0) for i in range(60)}
        for values in unknown.values():
            values[OUTDOOR + 1] = 600.0  # outdoor temperature known for ten minutes
        for hours in (heated, gaps, sparse, unknown):
            self.assertEqual(hr.cooling(hours, at + 61 * 3600), {'available': False, 'missing': hr.COOLING_HOURS})

    def test_a_room_that_stays_warm_has_no_time_constant(self):
        at = int(START.timestamp())
        steady = {at + i * 3600: row(21.0, 5.0) for i in range(60)}
        self.assertEqual(hr.cooling(steady, at + 61 * 3600), {'available': False, 'missing': 0})


class WarmingTests(unittest.TestCase):
    def test_a_warm_up_is_timed_to_the_target(self):
        t = START.timestamp()
        stats = LocalStatistics(now=t)
        for minute in range(121):
            room = round(17 + 5 * minute / 120, 1)
            stats.observe(t + minute * 60, (room, 22.0, True, 'schedule', 'home', False), 5.0)
        self.assertEqual(len(stats.warmups), 1)
        start, seconds, first, last, target, outdoor = stats.warmups[0]
        self.assertEqual((start, first, last, target, outdoor), (t, 17.0, 21.8, 22.0, 5.0))
        self.assertAlmostEqual(seconds, 115 * 60, delta=120)
        restored = LocalStatistics(stats.data(), t + 7200)
        self.assertEqual(restored.warmups, stats.warmups)

    def test_interrupted_warm_ups_are_not_timed(self):
        t = START.timestamp()
        for broken in ('gap', 'window', 'target', 'ventilation'):
            stats = LocalStatistics(now=t)
            at = t
            for minute in range(121):
                room = round(17 + 5 * minute / 120, 1)
                late = minute >= 100  # less than 1 C is left: no new timing starts
                at += 60 + (BRIDGED if broken == 'gap' and minute == 100 else 0)
                mode = 'ventilation' if broken == 'ventilation' and minute == 100 else 'schedule'
                target = 21.9 if broken == 'target' and late else 22.0
                stats.observe(at, (room, target, True, mode, 'home', broken == 'window' and minute == 100), 5.0)
            with self.subTest(broken):
                self.assertEqual(stats.warmups, [])

    def test_damaged_rows_are_left_out(self):
        t = START.timestamp()
        good = [t - 3600, 1800, 19.0, 21.0, 21.2, None]
        rows = [good, [t], None, [t, 'x', 1, 2, 3, 4], [t, 1800, 21.0, 19.0, 21.0, 5.0], [t, 1800, 19, 21, 21, 999]]
        self.assertEqual(LocalStatistics({'version': 2, 'hours': {}, 'warmups': rows}, t).warmups, [good])
        self.assertEqual(LocalStatistics({'version': 2, 'hours': {}, 'warmups': 'x'}, t).warmups, [])

    def test_colder_days_take_longer(self):
        now = START.timestamp()
        rows = [[now - i * 86400, 3600 * 2 * (1 - 0.03 * (out - 5)), 20.0, 22.0, 22.2, out]
                for i, out in enumerate((0, 2, 4, 6, 8, 10, 1, 9))]  # fmt: skip
        cold, mild = (hr.warm_up_seconds(rows, now, 2.0, out) for out in (0.0, 10.0))
        self.assertAlmostEqual(cold, 7200 * 1.15, delta=5)
        self.assertAlmostEqual(mild, 7200 * 0.85, delta=5)
        self.assertIsNone(hr.warm_up_seconds(rows[:2], now, 2.0, 5.0))
        inside = [[*values[:5], None] for values in rows]  # no outdoor source: the usual time
        self.assertAlmostEqual(hr.warm_up_seconds(inside, now, 2.0, 0.0), 7200, delta=300)

    def test_forecast_of_the_next_rise(self):
        now = datetime(2026, 11, 2, 12, 5, tzinfo=UTC)  # Monday
        profiles = {'home': 22.0, 'sleep': 19.0, 'away': 17.0, 'custom': 23.0}
        stats = LocalStatistics(now=now.timestamp())
        stats.warmups = [[now.timestamp() - i * 86400, 3600.0, 20.0, 22.0, 22.0, 5.0] for i in range(1, 4)]
        found = hr.forecast(stats, demo.PROGRAM, profiles, 18.0, 5.0, now)
        self.assertEqual(datetime.fromtimestamp(found['start'], UTC), datetime(2026, 11, 2, 17, tzinfo=UTC))
        self.assertEqual((found['room'], found['target']), (18.0, 22.0))
        self.assertAlmostEqual(found['warm'] - found['start'], 2 * 3600)
        brief = p.WeeklyProgram(('4' * 50 + '2' + '4' * 45,) * 7)
        self.assertIsNone(hr.forecast(stats, brief, profiles, 18.0, 5.0, now))
        always = p.WeeklyProgram(('2' * 96,) * 7)
        self.assertIsNone(hr.forecast(stats, always, profiles, 18.0, 5.0, now))
        stats.warmups = stats.warmups[:2]
        self.assertIsNone(hr.forecast(stats, demo.PROGRAM, profiles, 18.0, 5.0, now))


class WeatherTests(unittest.TestCase):
    """Gas = 1 kWh a day for each K below 18.2 C (room 21 - gains 2.8) + 5 kWh hot water."""

    def home(self, first, second):
        need = [18.2 - first, 18.2 - second]
        stats = recorded(60, lambda day: first if day < 30 else second, lambda day: 100 * need[day >= 30])
        begin = START.date()
        stats.hours.update(recorded(31, 25, 0, start=datetime(2026, 7, 1, tzinfo=UTC)).hours)
        summer = gas.Period(date(2026, 7, 1), date(2026, 8, 1), 15.5, 155.0, None)
        bills = [summer] + [
            gas.Period(begin + timedelta(days=30 * i), begin + timedelta(days=30 * (i + 1)), kwh / 10, kwh, kwh * 1.5)
            for i, kwh in enumerate(30 * (n + 5) for n in need)
        ]
        return stats, bills

    def report(self, stats, bills=()):
        return hr.report(stats, 'UTC', (START + timedelta(days=60)).timestamp(), bills)

    def test_summer_baseline_needs_recorded_absence_of_heating(self):
        start = datetime(2026, 7, 1, tzinfo=UTC)
        summer = gas.Period(start.date(), date(2026, 8, 1), 15.5, 155.0, None)
        for days, heat in ((0, 0), (24, 0), (31, 5)):  # heat: seconds of every hour
            stats = recorded(days, 25, heat, start=start)
            result = hr.report(stats, 'UTC', START.timestamp(), [summer])
            self.assertEqual(result['hot_water'], {'kwh_per_day': None, 'source': None})

    def test_one_short_demand_does_not_spoil_a_summer_month(self):
        start = datetime(2026, 7, 1, tzinfo=UTC)
        summer = gas.Period(start.date(), date(2026, 8, 1), 15.5, 155.0, None)
        stats = recorded(31, 25, 0, start=start)
        next(iter(stats.hours.values()))[1] = 1200.0
        result = hr.report(stats, 'UTC', START.timestamp(), [summer])
        self.assertEqual(result['hot_water'], {'kwh_per_day': 5.0, 'source': 'summer'})

    def test_winter_demo_uses_its_own_baseline_only_when_explicit(self):
        stats, bills = self.home(8.2, 3.2)
        now = (START + timedelta(days=60)).timestamp()
        live = hr.report(stats, 'UTC', now, bills[1:])
        simulated = hr.report(stats, 'UTC', now, bills[1:], simulated_base_kwh=demo.HOT_WATER * gas.KWH_PER_M3)
        self.assertEqual(live['hot_water'], {'kwh_per_day': None, 'source': None})
        self.assertFalse(live['loss']['available'])
        self.assertEqual(simulated['hot_water']['source'], 'simulation')
        self.assertTrue(simulated['loss']['available'])

    def test_loss_and_hot_water_of_a_known_home(self):
        result = self.report(*self.home(8.2, 3.2))
        self.assertEqual(result['hot_water'], {'kwh_per_day': 5.0, 'source': 'summer'})
        self.assertAlmostEqual(result['loss']['kwh'], 1.0)
        self.assertEqual(result['loss']['periods'], 2)

    def test_unknown_baseload_cannot_be_assumed_zero(self):
        stats, bills = self.home(8.2, -1.8)
        report = self.report(stats, bills[1:])
        self.assertFalse(report['loss']['available'])

    def test_colder_weather_is_not_blamed_on_the_owner(self):
        # 15 kWh a day at 10 K, 5 of them hot water; then 15 K with the same habits (20) or with a saving (17).
        for now, own in ((20, 0.0), (17, -3 / 15)):
            with self.subTest(now=now):
                found = hr.split_change(15, now, 5, 10 * 24, 15 * 24)
                self.assertAlmostEqual(found['total'], (now - 15) / 15)
                self.assertAlmostEqual(found['weather'], 5 / 15)
                self.assertAlmostEqual(found['own'], own)

    def test_bills_without_records_only_show_the_use(self):
        _stats, bills = self.home(8.2, 3.2)
        result = self.report(LocalStatistics(now=START.timestamp()), bills)
        self.assertFalse(result['loss']['available'])
        self.assertIsNone(result['periods'][-1]['outdoor'])

    def test_future_buckets_are_not_used_in_daily_heat_report(self):
        now = START.timestamp() + 1800
        stats = LocalStatistics(now=now)
        stats.hours = {
            int(START.timestamp()) - 3600: row(21, 5, heat=900),
            int(START.timestamp()): row(28, 5, heat=3600),
            int(START.timestamp()) + 3600: row(28, 5, heat=3600),
        }
        stats.through = now + 3600  # after a backward system clock correction
        daily, _room = hr._daily(stats, UTC, hr.ASSUMED_GAINS, now)
        self.assertEqual(set(daily), {date(2026, 10, 31)})
        self.assertEqual(daily[date(2026, 10, 31)][1], 900)

    def test_a_year_ago_is_still_known(self):
        stats = recorded(430, lambda day: 8.0 if day % 365 < 90 else 20.0, lambda day: 900.0 if day % 365 < 90 else 0.0)
        now = START + timedelta(days=430)
        stats.prune(now.timestamp(), math.inf)
        bills = [gas.Period(date(y, m, 1), date(y, m + 1, 1), 60.0, 600.0, None) for y, m in ((2026, 11), (2027, 11))]
        summer = gas.Period(date(2027, 7, 1), date(2027, 8, 1), 9.3, 93.0, None)
        found = hr.report(stats, 'UTC', now.timestamp(), [bills[0], summer, bills[1]])['periods']
        self.assertEqual(found[0]['span'], ['2026-11-01', '2026-11-30'])
        self.assertAlmostEqual(found[0]['outdoor'], 8.0)

    def test_records_of_years_ago_do_not_change_the_report(self):
        stats = recorded(430, lambda day: 8.0, lambda day: 900.0)
        now = (START + timedelta(days=430)).timestamp()
        before = hr.report(stats, 'UTC', now)
        old = next(iter(stats.hours.values()))
        stats.hours.update(
            {int(now // 3600) * 3600 - (600 * 24 + h) * 3600: [x * 0.5 for x in old] for h in range(2000)}
        )
        self.assertEqual(hr.report(stats, 'UTC', now), before)

    def without_summer(self, kwh_per_day):
        """Four recorded months, each colder than the one before, and their bills."""
        outdoor = (8.2, 5.2, 2.2, -0.8)  # 10, 13, 16 and 19 K below 18.2 C
        stats = recorded(120, lambda day: outdoor[day // 30], 900.0)
        first = START.date()
        bills = [
            gas.Period(first + timedelta(days=30 * i), first + timedelta(days=30 * (i + 1)), kwh * 3, kwh * 30, None)
            for i, kwh in enumerate(kwh_per_day)
        ]
        return hr.report(stats, 'UTC', (START + timedelta(days=120)).timestamp(), bills)

    def test_hot_water_without_a_summer_bill(self):
        result = self.without_summer([15, 18, 21, 24])
        self.assertEqual(result['hot_water']['source'], 'fit')
        self.assertAlmostEqual(result['hot_water']['kwh_per_day'], 5.0)
        self.assertAlmostEqual(result['loss']['kwh'], 1.0)
        # Less gas in the cold, or less than nothing without it: no line that means something.
        for bills in ([24, 21, 18, 15], [5, 10, 15, 20]):
            with self.subTest(bills=bills):
                self.assertEqual(self.without_summer(bills)['hot_water'], {'kwh_per_day': None, 'source': None})

    def test_a_month_on_holiday_does_not_refuse_the_line(self):
        outdoor = (17.2, 17.0, 8.2, 3.2)
        stats = recorded(120, lambda day: outdoor[day // 30], 900.0)
        first = START.date()
        bills = [
            gas.Period(first + timedelta(days=30 * i), first + timedelta(days=30 * (i + 1)), kwh * 3, kwh * 30, None)
            for i, kwh in enumerate((3.0, 6.2, 15.0, 20.0))
        ]
        result = hr.report(stats, 'UTC', (START + timedelta(days=120)).timestamp(), bills)
        self.assertEqual(result['hot_water']['source'], 'fit')
        self.assertAlmostEqual(result['hot_water']['kwh_per_day'], 3.7, delta=0.3)

    def test_equal_weather_tells_nothing_about_hot_water(self):
        stats = recorded(120, 5.0, 900.0)
        first = START.date()
        bills = [
            gas.Period(first + timedelta(days=30 * i), first + timedelta(days=30 * (i + 1)), 54.0, 540.0, None)
            for i in range(4)
        ]
        result = hr.report(stats, 'UTC', (START + timedelta(days=120)).timestamp(), bills)
        self.assertEqual(result['hot_water'], {'kwh_per_day': None, 'source': None})

    def test_unknown_time_zone_counts_as_utc(self):
        stats, bills = self.home(8.2, 3.2)
        now = (START + timedelta(days=60)).timestamp()
        self.assertEqual(hr.report(stats, 'Nowhere/Town', now, bills), self.report(stats, bills))

    def test_a_warm_summer_does_not_change_what_the_cold_costs(self):
        def loss(days):
            stats = recorded(days, lambda day: 8.0 if day < 60 else 20.0, lambda day: 900.0 if day < 60 else 0.0)
            for hour, values in stats.hours.items():
                if hour >= START.timestamp() + 60 * 86400:
                    stats.hours[hour] = row(26.0, 20.0)
            return hr._daily(stats, UTC, 2.8, stats.through or max(stats.hours))

        (winter, room), (year, room_after) = loss(60), loss(200)
        self.assertEqual((room, winter[date(2026, 11, 5)]), (room_after, year[date(2026, 11, 5)]))
        self.assertEqual(max(day[4] for key, day in year.items() if key.year == 2027), 0.0)

    def test_a_new_home_says_what_is_missing(self):
        result = self.report(LocalStatistics(now=START.timestamp()))
        self.assertEqual(result['warming'], {'available': False, 'missing': 3})
        self.assertEqual(result['cooling'], {'available': False, 'missing': 12})


if __name__ == '__main__':
    unittest.main()


def test_forecast_uses_local_calendar_and_excludes_current_day_on_dst():
    from zoneinfo import ZoneInfo

    zone = ZoneInfo('Europe/Berlin')
    # At 22:30 UTC this is already the first day of April in summer time.
    now = datetime(2026, 3, 31, 22, 30, tzinfo=UTC)
    stats = LocalStatistics(now=now.timestamp())
    prior = gas.Period(date(2025, 4, 1), date(2025, 5, 1), 30, 300, None)
    answer = hr.report(stats, zone.key, now.timestamp(), [prior])['gas_forecast']
    assert answer['month'] == ['2026-04-01', '2026-04-30']
    assert answer['through'] == '2026-03-31' and answer['reason'] == 'early'
    assert answer['benchmark']['kwh'] == 300


def test_selected_report_keeps_month_forecast_and_refuses_crossing_bills():
    stats, bills = WeatherTests().home(8.2, 3.2)
    now = (START + timedelta(days=60)).timestamp()
    original = hr.report(stats, 'UTC', now, bills)
    scoped = hr.report(stats, 'UTC', now, bills, start='2026-11-01', end='2026-11-30')
    selected = scoped.pop('selected')
    assert scoped == original  # including the current month forecast, gas split, and billing comparison
    assert selected['start'] == '2026-11-01' and selected['end'] == '2026-11-30'
    assert selected['available']
    assert selected['loss']['available'] and selected['loss']['periods'] == 1
    assert math.isclose(selected['loss']['kwh'], 1.0)
    assert math.isclose(selected['loss']['cost_per_kwh'], 1.5)

    # A bill must not be prorated to an arbitrary day; no historical price
    # without a complete observed cost on every qualifying period.
    partial = hr.report(stats, 'UTC', now, bills, start='2026-11-02', end='2026-11-30')['selected']
    assert partial['loss'] == {'available': False}
    without_cost = [*bills[:1], bills[1]._replace(cost=None), bills[2]]
    loss = hr.report(stats, 'UTC', now, without_cost, start='2026-11-01', end='2026-11-30')['selected']['loss']
    assert loss['available'] and 'cost_per_kwh' not in loss


def test_selected_report_does_not_use_future_baseload_and_missing_weather():
    stats, bills = WeatherTests().home(8.2, 3.2)
    now = (START + timedelta(days=60)).timestamp()
    # November's old bill cannot be explained with a summer allowance learned
    # from a subsequent period. Here all older baseload records are removed.
    no_base = hr.report(stats, 'UTC', now, bills[1:], start='2026-11-01', end='2026-11-30')['selected']
    assert no_base['loss'] == {'available': False}

    stats.hours = {hour: values for hour, values in stats.hours.items() if hour < START.timestamp()}
    missing = hr.report(stats, 'UTC', now, bills, start='2026-11-01', end='2026-11-30')['selected']
    assert missing['loss'] == {'available': False}
    assert not missing['warming']['available'] and not missing['cooling']['available']


def test_selected_report_requires_full_local_hours_and_completed_warmups():
    from zoneinfo import ZoneInfo

    zone = ZoneInfo('Europe/Istanbul')
    first = datetime(2026, 12, 28, tzinfo=zone).timestamp()
    end = first + 86400
    now = end + 2 * 86400
    stats = LocalStatistics(now=now)
    # This cooling pair crosses into the selected day: it must not count.
    for hour in range(-1, 27):
        stats.hours[int(first + hour * 3600)] = row(30 - hour * 0.1, 0)
    stats.warmups = [
        [first - 60, 3600, 20, 22, 22, 5],
        [first + 100, 3600, 20, 22, 22, 5],
        [first + 200, 7200, 20, 22, 22, 5],
        [end - 3600, 3600, 20, 22, 22, 5],
        [end - 30, 3600, 20, 22, 22, 5],
    ]
    selected = hr.report(stats, zone.key, now, start='2026-12-28', end='2026-12-28')['selected']
    assert selected['warming']['count'] == 3 and selected['warming']['minutes_per_degree'] == 30
    assert selected['cooling']['hours'] == 22
    assert math.isclose(selected['cooling']['per_hour'], 0.1)


def test_selected_bounds_are_local_and_reject_invalid_ranges():
    from zoneinfo import ZoneInfo
    import pytest

    tz = ZoneInfo('Europe/Berlin')
    now = datetime(2026, 3, 30, tzinfo=tz).timestamp()
    start, end = hr.selected_bounds(tz.key, now, '2026-03-29', '2026-03-29')
    assert end - start == 23 * 3600
    for first, last in [(None, '2026-03-29'), ('2026-03-30', '2026-03-29'), ('2026-03-29', '2026-04-01')]:
        with pytest.raises(ValueError):
            hr.selected_bounds(tz.key, now, first, last)


def january(*, price=1.5, room=20.0):
    """(gas periods, days of weather, today) of 10 days of January, the December before and the January a year ago."""
    today = date(2027, 1, 11)
    bills = [
        gas.Period(date(2026, 1, 1), date(2026, 2, 1), 62, 620, 620),
        gas.Period(date(2026, 12, 1), date(2027, 1, 1), 46.5, 465, 465),
        gas.Period(date(2027, 1, 1), today, 16, 160, 160 * price),
    ]
    cold = {(2026, 1): 15, (2026, 12): 10, (2027, 1): 12}
    daily = {}
    for period in bills:
        for i in range(period.days):
            need = cold[period.first.year, period.first.month] * 24
            warmth = (room if period is bills[-1] else 21.0) * 86400
            daily[period.first + timedelta(days=i)] = [86400, 9000, 5 * 86400, 86400, need, need, warmth]
    return bills, daily, today


def test_a_month_is_compared_with_the_same_month_a_year_ago():
    bills, daily, today = january()
    found = hr.month_comparison(bills, daily, today, 5)
    assert found['now'] == {
        'span': ['2027-01-01', '2027-01-10'],
        'days': 10,
        'm3': 1.6,
        'kwh': 16,
        'cost': 24,
        'outdoor': 5,
        'room': 20,
    }
    year = found['last_year']
    assert year['span'] == ['2026-01-01', '2026-01-31'] and year['m3'] == 2 and year['room'] == 21
    # 20 kWh a day, 15 of them for heating; a fifth less cold saves 3 of those.
    assert math.isclose(year['total'], -0.2) and math.isclose(year['weather'], -0.15)
    assert math.isclose(year['own'], -0.05)
    assert math.isclose(year['own_money'], -0.05 * 2 * 10 * 15)  # 1 m3 costs 15 now
    month = found['last_month']
    assert math.isclose(month['total'], 1.6 / 1.5 - 1) and math.isclose(month['weather'], 10 * 0.2 / 15)
    # The reading of the last day is late: the recorded days are compared, not nothing at all.
    assert hr.month_comparison(bills, daily, date(2027, 1, 12), 5) == found


def test_the_weather_is_only_told_apart_when_it_can_be():
    bills, daily, today = january()
    unknown = {day: row for day, row in daily.items() if day.year == 2027 or day.month != 1}
    mild = {day: [*row[:5], row[5] * (0.4 if day.year == 2027 else 1), row[6]] for day, row in daily.items()}
    for days, base in ((daily, None), (unknown, 5), (mild, 5), (daily, 8.1)):  # 8.1 of 20 kWh do not heat
        found = hr.month_comparison(bills, days, today, base)
        assert math.isclose(found['last_year']['total'], -0.2)
        assert 'weather' not in found['last_year'] and 'own_money' not in found['last_year']
    # Without the weather, one month against the one before it only shows the season.
    assert 'last_month' not in hr.month_comparison(bills, mild, today, 5)
    assert hr.month_comparison(bills[1:], mild, today, 5) == {'available': False, 'reason': 'last_year'}
    assert 'last_year' not in hr.month_comparison(bills[1:], daily, today, 5)


def test_a_month_that_cannot_be_compared_says_why():
    bills, daily, today = january()
    assert hr.month_comparison([bills[-1]], daily, today, 5)['reason'] == 'missing'
    late_start = [*bills[:2], bills[2]._replace(first=date(2027, 1, 2))]
    assert hr.month_comparison(late_start, daily, today, 5)['reason'] == 'missing'
    six = [*bills[:2], bills[2]._replace(end=date(2027, 1, 7))]
    early = {'available': False, 'reason': 'early', 'days': 6, 'needed': 7}
    assert hr.month_comparison(six, daily, date(2027, 1, 10), 5) == early
    assert hr.month_comparison(bills[:2], daily, date(2027, 1, 1), 5) == {**early, 'days': 0}
    assert hr.month_comparison(bills[:2], daily, date(2027, 1, 9), 5)['reason'] == 'missing'
    # A bill over the end of a month is not divided, and a missing cost is not taken from another month.
    crossing = [bills[0]._replace(first=date(2025, 12, 20)), *bills[1:]]
    assert 'last_year' not in hr.month_comparison(crossing, daily, today, 5)
    no_price = [*bills[:2], bills[2]._replace(cost=None)]
    found = hr.month_comparison(no_price, daily, today, 5)
    assert found['now']['cost'] is None and 'own_money' not in found['last_year']


def test_leap_february_has_a_year_before():
    bills = [
        gas.Period(date(2027, 2, 1), date(2027, 3, 1), 56, 560, None),
        gas.Period(date(2028, 2, 1), date(2028, 2, 29), 56, 560, None),
    ]
    found = hr.month_comparison(bills, {}, date(2028, 2, 29), None)
    assert found['last_year']['span'] == ['2027-02-01', '2027-02-28'] and found['last_year']['total'] == 0
