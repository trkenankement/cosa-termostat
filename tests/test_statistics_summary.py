"""Read-only dashboard summaries from the existing hourly COSA statistics."""

from datetime import datetime
import unittest
from zoneinfo import ZoneInfo

from custom_components.cosa_termostat.statistics import SIZE, LocalStatistics


class SummaryValuesTests(unittest.TestCase):
    def setUp(self):
        self.t = 1796601600
        self.stats = LocalStatistics(now=self.t)
        self.on = (21.0, 22.0, True, 'manual', 'home', False)
        self.off = (22.0, 22.0, False, 'manual', 'home', False)

    def test_summary_sensors_have_calendar_boundaries_and_weighted_observed_temperature(self):
        tz = ZoneInfo('Europe/Istanbul')
        now = datetime(2027, 2, 1, 12, 30, tzinfo=tz).timestamp()

        def hour(month, day, h):
            return int(datetime(2027, month, day, h, tzinfo=tz).timestamp())

        s = LocalStatistics(now=now)

        def recorded(stamp, valid, heat, room, starts=0):
            row = [0.0] * SIZE
            row[0], row[1], row[4], row[6] = valid, heat, room * valid, starts
            s.hours[stamp] = row

        # Previous month's partly overlapping oldest hour is excluded; only the
        # actual time of the subsequent samples contributes to the mean.
        recorded(hour(1, 31, 12), 3600, 900, 30)
        recorded(hour(1, 31, 13), 1800, 600, 20)
        recorded(hour(2, 1, 0), 3600, 1800, 22, 2)
        recorded(hour(2, 1, 12), 900, 0, 24)
        expected = (1800, 1800, round((1800 * 20 + 3600 * 22 + 900 * 24) / 6300, 2), 2, None)
        self.assertEqual(s.summary_values('Europe/Istanbul', now), expected)
        report = s.summary(1, 0.5, 'Europe/Istanbul', now)
        self.assertEqual((report['heat'], report['starts']), (expected[0], expected[3]))
        # Reload from the same existing statistics; no summary state persisted.
        restored = LocalStatistics(s.data(), now)
        self.assertEqual(restored.summary_values('Europe/Istanbul', now), expected)
        # Rollover: no actual observation in the new day/month is unknown,
        # while the rolling mean still contains recorded preceding hours.
        next_day = datetime(2027, 2, 2, 0, tzinfo=tz).timestamp()
        self.assertEqual(s.summary_values('Europe/Istanbul', next_day)[:2], (None, 1800))
        later = datetime(2027, 3, 1, 0, tzinfo=tz).timestamp()
        self.assertEqual(s.summary_values('Europe/Istanbul', later), (None, None, None, None, None))

    def test_summary_zero_requires_a_valid_measurement(self):
        s = self.stats
        self.assertEqual(s.summary_values('UTC', self.t + 60), (None, None, None, None, None))
        s.observe(self.t, self.off)
        s.observe(self.t + 60, self.off)
        self.assertEqual(s.summary_values('UTC', self.t + 60), (0, 0, 22.0, 0, None))
        # An HA clock rewind makes the range untrustworthy, not newly zero.
        self.assertEqual(s.summary_values('UTC', self.t + 30), (None, None, None, None, None))

    def test_summary_counts_only_observed_heating_demand_starts(self):
        s = self.stats
        s.observe(self.t, self.on)  # already heating when connected: no observed start
        s.observe(self.t + 30, self.on)
        s.observe(self.t + 60, self.off)
        s.observe(self.t + 90, self.on)  # observed off > on
        s.observe(self.t + 120, None)
        s.observe(self.t + 150, self.on)  # renewed connection: no invented start
        s.observe(self.t + 180, self.on)
        self.assertEqual(s.summary_values('UTC', self.t + 180)[3], 1)

    def test_summary_cycle_duration_uses_exactly_the_panel_safeguards(self):
        s = self.stats
        row = [0.0] * SIZE
        row[0], row[1], row[4] = 3600, 1800, 21 * 3600
        s.hours[self.t] = row
        now = self.t + 3600
        for cycles, duration, expected in ((3, 1800, 600), (2, 1800, None), (3, 200, None), (3, 5000, None)):
            with self.subTest(cycles=cycles, duration=duration):
                row[7], row[8] = cycles, duration
                self.assertEqual(s.summary(1, 0.5, 'UTC', now)['cycle'], expected)
                self.assertEqual(s.summary_values('UTC', now)[4], expected)
