import json

import pytest

from custom_components.cosa_termostat.statistics import LocalStatistics
from custom_components.cosa_termostat.thermal import Run, Thermal


def reading(heat, room=21, target=22, window=False):
    return room, target, heat, 'manual', 'home', window


def test_runs_old_store_restore_cap_and_prune():
    s = LocalStatistics({'version': 2, 'hours': {}}, now=100)
    s.observe(100, reading(False))
    for i in range(51):
        s.observe(101 + i * 60, reading(True))
        s.observe(135 + i * 60, reading(False, 21.5))
    saved = s.data()
    loaded = LocalStatistics(saved, now=4000)
    rows = loaded.thermal.report(4000)['runs']
    assert len(rows) == 50 and rows[0]['end'] == 3135 and rows[-1]['start'] == 161
    loaded.prune(200000, 1)
    assert not loaded.thermal.runs
    assert not Thermal({'runs': [None, {}, {'start': 'bad'}]}, 4000).runs


@pytest.mark.parametrize(
    'gap, still_on, clean, reason, end',
    [
        (30, True, True, None, 960),  # a restart
        (900, True, True, None, 1830),
        (901, True, False, 'gap', 1831),
        (90, False, True, None, 120),  # as between two ordinary readings
        (600, False, False, 'gap', 30),  # it ended somewhere in the gap: only the part that was seen
    ],
)
def test_a_run_survives_a_short_gap_when_it_heats_before_and_after(gap, still_on, clean, reason, end):
    t = Thermal({}, 0)
    t.observe(0, reading(False))
    t.observe(10, reading(True))
    t.observe(30, reading(True))
    t.observe(40, None)
    t = Thermal(t.data(), 30 + gap)
    now = 30 + gap
    t.observe(now, reading(still_on))
    if still_on:
        for now in range(now + 60, now + 901, 60):
            t.observe(now, reading(True))
        end = now + 30
        t.observe(end, reading(False))
    assert [(r.start, r.end, r.clean, r.reason) for r in t.runs] == [(10, end, clean, reason)]
    assert (t.runs[0].final_age is None) is (reason == 'gap' and not still_on)


def test_an_incomplete_run_tells_why():
    def run(first, *rest):
        t = Thermal({}, 0)
        for i, sample in enumerate((first, *rest)):
            t.observe(60 * i, sample)
        return Thermal(t.data(), 1000).runs[0].reason

    on, off = reading(True), reading(False)
    assert run(off, on, on, off) is None
    assert run(on, on, off) == 'start'
    assert run(off, on, reading(True, target=23), off) == 'changed'
    assert run(off, on, reading(True, window=True), off) == 'changed'
    assert run(off, on, reading(False, target=17)) == 'changed'  # the program or a person ended it
    old = {'start': 10, 'initial': 20, 'target': 22, 'end': 90, 'final': 21, 'clean': False}
    assert Thermal({'runs': [old]}, 1000).runs[0].reason is None  # of an older version
    assert not Thermal({'runs': [{**old, 'reason': 'x'}, {**old, 'seen': 'x'}]}, 1000).runs


def test_short_runs_need_three_complete_consecutive_cycles():
    t = Thermal({}, 0)
    t.observe(0, reading(False))
    for i in range(3):
        t.observe(30 + 120 * i, reading(True))
        t.observe(90 + 120 * i, reading(False))
    assert t.report(340)['frequent']
    t.runs[1].clean = False
    result = t.report(340)
    assert not result['frequent'] and result['short'] == result['complete'] == 2
    t.runs[0].end = t.runs[0].start + 300
    assert t.report(340)['short'] == 1


def test_pause_cancels_warmup_keeps_demand_and_excludes_cooling():
    from custom_components.cosa_termostat.home_report import cooling

    s = LocalStatistics()
    s.observe(3600, reading(True, 20))
    assert s.warming
    s.thermal.pause(True)
    s.observe(3660, reading(True, 21.9))
    assert not s.warmups and s.warming is None and s.hours[3600][1] == 60
    copy = LocalStatistics(s.data(), 3700)
    assert copy.thermal.excluded == {3600}
    assert not cooling(copy.hours, 3700, excluded=copy.thermal.excluded)['available']
    s.thermal.pause(False)
    s.observe(3720, reading(True, 20))
    assert s.warming['start'] == 3720


def test_timeout_or_unreached_target_never_trains_even_after_loading():
    from custom_components.cosa_termostat.home_report import warming

    s = LocalStatistics()
    for index in range(3):
        at = 100 + 50000 * index
        for minute in range(722):
            s.observe(at + 60 * minute, reading(True, 20 if minute < 360 else 20.2))
        s.observe(at + 722 * 60, None)
    assert not warming(s.warmups, 150000)['available']
    assert not s.warmups
    bad = [[100, 43260, 20, 20.2, 22, 5], [100, 43000, 20, 20.2, 22, 5]]
    good = [100, 43200, 20, 21.8, 22, 5]
    copy = LocalStatistics({'version': 2, 'warmups': bad + [good]}, 150000)
    assert copy.warmups == [good]


def test_cached_values_do_not_count_as_new_readings_or_start_training():
    s = LocalStatistics()
    s.observe(100, reading(True, 20), reading_age=450)
    assert not s.warming
    for minute in range(1, 6):
        s.observe(100 + 60 * minute, reading(True, 20), reading_age=minute * 60)
    s.observe(460, reading(False, 20), reading_age=360)
    row = s.thermal.runs[0]
    assert not row.clean and row.readings == 1
    assert row.initial_age == 450 and row.final_age == 360
    assert s.thermal.report(460)['complete'] == 0


def scheduled_start():
    s = LocalStatistics()
    s.warmups = [[i, 1800, 20, 21, 21, 5] for i in range(1, 4)]
    s.observe(5000, reading(False, 20.8, 19))
    s.observe(5060, reading(True, 20.8), scheduled=True)
    return s


def test_predictions_use_only_prior_data_and_compare_equal_endpoints():
    s = scheduled_start()
    s.warmups.clear()
    for m in range(1, 36):
        s.observe(5060 + m * 60, reading(True, 21.8 if m == 35 else 21))
    score = LocalStatistics(s.data(), 7500).thermal.accuracy(7500)
    assert score['count'] == 1 and round(score['mae']) == 300 and score['fixed'] == 1500
    assert not s.thermal.accuracy(100 * 86400)['count']
    s.prune(400000, 1)
    assert not s.thermal.scores


def test_interrupted_and_timed_out_predictions_are_not_successes():
    for reason in ('window', 'target', 'stale', 'timeout', 'gap', 'pause'):
        s = scheduled_start()
        if reason == 'timeout':
            for m in range(1, 722):
                s.observe(5060 + m * 60, reading(True, 21))
        else:
            s.thermal.pause(reason == 'pause')
            s.observe(
                5060 + (1000 if reason == 'gap' else 60),
                reading(True, 21, 23 if reason == 'target' else 22, reason == 'window'),
                reading_age=1900 if reason == 'stale' else 0,
            )
        result = s.thermal.accuracy(60000)
        assert result['count'] == 0 and result['mae'] is None
        assert result['timeouts' if reason == 'timeout' else 'interrupted'] == 1


def test_no_scheduled_score_for_manual_command():
    s = LocalStatistics()
    s.warmups = [[i, 1800, 20, 21, 21, 5] for i in range(1, 4)]
    s.observe(5000, reading(False, 20.8, 19))
    s.observe(5060, reading(True, 20.8))
    assert 'estimate' not in s.warming


def test_demand_may_follow_the_program_change_but_must_be_observed():
    for delay in (120, 360):
        s = LocalStatistics()
        s.warmups = [[i, 1800, 20, 21, 21, 5] for i in range(1, 4)]
        s.observe(5000, reading(False, 20.8, 19))
        for seconds in range(0, 1860, 60):
            s.observe(5060 + seconds, reading(seconds >= delay, 21.8 if seconds == 1800 else 20.8), scheduled=True)
        result = s.thermal.accuracy(7000)
        assert result['count'] == int(delay == 120)
        assert result['interrupted'] == int(delay == 360)
        if delay == 120:
            assert round(result['mae']) == 0


def test_never_train_on_the_tail_of_a_timed_out_demand():
    s = scheduled_start()
    for minute in range(1, 731):
        s.observe(5060 + minute * 60, reading(True, 21.9 if minute == 730 else 20.8))
    assert len(s.warmups) == 3 and s.thermal.accuracy(55000)['timeouts'] == 1


def test_only_scheduled_rises_match_the_two_sides_of_the_slot():
    from datetime import datetime, timezone
    from custom_components.cosa_termostat.home_report import matches_program_rise
    from custom_components.cosa_termostat.protocol_core.protocol import PROFILE_CODES, WeeklyProgram

    program = WeeklyProgram((PROFILE_CODES['away'] * 32 + PROFILE_CODES['home'] * 64,) * 7)
    profiles = {'away': 17, 'home': 22}
    for minute, match in [(54, False), (58, True), (60, True), (63, True), (67, False), (75, False)]:
        at = datetime(2026, 1, 1, 7 + minute // 60, minute % 60, tzinfo=timezone.utc)
        assert matches_program_rise(program, profiles, at, 17, 22) is match
        assert not matches_program_rise(program, profiles, at, 17, 23)
        assert not matches_program_rise(program, profiles, at, 19, 22)


def test_selected_thermal_uses_complete_events_and_enough_observations():
    from custom_components.cosa_termostat.thermal import Run

    t = Thermal({}, 20000)
    t.runs = [
        Run(900, 20, 22, 1050, 21),
        Run(1000, 20, 22, 1200, 21),
        Run(2000, 20, 22, 2600, 21),
        Run(3000, 20, 22, 3100, 21, clean=False),
        Run(9900, 20, 22, 10100, 21),
        Run(10000, 20, 22, 10150, 21),
    ]
    t.scores = [[1000 + i * 600, 120, 180] for i in range(10)]
    t.scores += [[900, 120, 180], [9900, 120, 180], [8000, 120, 'interrupted']]
    selected = t.report(10000, since=1000)
    assert selected['complete'] == 2 and selected['short'] == 1
    assert len(selected['runs']) == 3  # incomplete cycles remain marked clean=False
    assert t.accuracy(20000)['count'] == 12 and t.accuracy(20000)['mae'] == 60


@pytest.mark.parametrize(
    'gap, room_after, learned',
    [
        (13, 21, [100, 1800]),  # the restart of 29 December 2026 lost a measurement of 113 minutes
        (900, 21, [100, 1800]),
        (901, 21, None),
        (300, 21.8, None),  # it became warm inside the gap: nobody knows when
    ],
)
def test_a_restart_does_not_lose_the_warm_up_that_goes_on(gap, room_after, learned):
    s = LocalStatistics(now=100)
    for t in range(100, 701, 60):
        s.observe(t, reading(True, 20.5))
    s.observe(701, None)
    s = LocalStatistics(json.loads(json.dumps(s.data())), now=700 + gap)
    for t in [*range(700 + gap, 1900, 60), 1900]:
        s.observe(t, reading(True, 21.8 if t == 1900 else room_after))
    measured = [row[:2] for row in s.warmups if row[0] == 100]
    assert measured == ([learned] if learned else [])


def test_a_damaged_warm_up_is_not_restored():
    s = LocalStatistics(now=100)
    s.observe(100, reading(True, 20.5))
    good = json.loads(json.dumps(s.data()))
    assert LocalStatistics(good, now=110).warming == s.warming
    for change in ({'seen': 99}, {'start': 'x'}, {'mode': 'x'}, {'target': None}, {'waiting': 1}, {'estimate': -1}):
        damaged = {**good, 'warming': {**good['warming'], **change}}
        assert LocalStatistics(damaged, now=110).warming is None
    assert LocalStatistics({**good, 'warming': [1]}, now=110).warming is None


def test_which_runs_warmed_the_room():
    hour = 3600
    t = Thermal({}, 0)
    t.runs = [
        Run(0, 20, 22, hour, 22.2),  # before the asked time
        Run(1 * hour, 20, 22, 2 * hour, 21.8),  # reached
        Run(3 * hour, 20, 22, 4 * hour, 21.0),  # short: the target went down
        Run(5 * hour, 20, 22, 8 * hour, 21.0),  # three hours were not enough
        Run(9 * hour, 20, 22, 20 * hour, 22.2),  # after the asked time
    ]
    assert t.outcomes(10 * hour, hour) == (1, 1)
    assert t.outcomes(10 * hour, 9 * hour) == (0, 0)
