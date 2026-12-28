from custom_components.cosa_termostat.statistics import LocalStatistics
from custom_components.cosa_termostat.thermal import Thermal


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


def test_restart_preserves_partial_cycle_without_inventing_observations():
    t = Thermal({}, 0)
    t.observe(0, reading(False))
    t.observe(30, reading(True))
    t = Thermal(t.data(), 60)
    t.observe(60, reading(True))
    t.observe(90, reading(False))
    assert len(t.runs) == 1 and not t.runs[0].clean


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


def afterheat(t, start, *, stale=False, pause=False, target=22):
    t.fresh = True
    t.observe(start, reading(False))
    t.observe(start + 60, reading(True))
    t.observe(start + 120, reading(False, 22.1))
    for sec in range(60, 901, 60):
        if not stale:
            t.reading = start + 120 + sec
        t.pause(pause)
        t.observe(start + 120 + sec, reading(False, 22.4 if sec == 720 else 22.2, target))
    t.observe(start + 1080, reading(True))


def test_afterheat_requires_real_updates_and_stable_conditions():
    t = Thermal({}, 0)
    for i, kw in enumerate([{'stale': True}, {'pause': True}, {'target': 23}]):
        t.pause(False)
        afterheat(t, i * 3000, **kw)
        assert t.runs[-1].peak is None
    for i in range(3, 6):
        afterheat(t, i * 3000)
    restored = Thermal(t.data(), 18000)
    result = restored.report(18000)['afterheat']
    assert result['count'] == 3 and round(result['rise'], 2) == 0.3 and result['delay'] == 720


def test_upper_band_only_counts_known_limits():
    t = Thermal({}, 0)
    for i, band in enumerate((None, 0.4, 0.2)):
        t.upper = band
        afterheat(t, 3000 * i)
    result = Thermal(t.data(), 10000).report(10000)['overshoot']
    assert round(result['mean'], 2) == round(result['max'], 2) == 0.4
    assert result['above'] == 1 and result['known'] == 2


def test_accuracy_freezes_prediction_before_outcome_and_compares_one_hour():
    s = LocalStatistics()
    s.warmups = [[i, 1800, 20, 21, 21, 5] for i in (1, 2, 3)]
    s.thermal.fresh = True
    s.observe(1000, reading(True, 20.8))
    s.warmups.clear()
    for minute in range(1, 36):
        s.observe(1000 + 60 * minute, reading(True, 21.8 if minute == 35 else 21))
    score = LocalStatistics(s.data(), 3200).thermal.accuracy(3200)
    assert round(score['mae']) == 300 and score['fixed'] == 1500 and score['within'] == 1
    assert not s.thermal.accuracy(100 * 86400)
    s.observe(3160, reading(True, 20))
    s.observe(3220, reading(True, 22, window=True))
    assert len(s.thermal.scores) == 1


def test_sun_needs_three_independent_pairs_with_similar_weather():
    from custom_components.cosa_termostat.exposure import compare_sun, Exposure

    t = Thermal({}, 0)
    t.fresh = True
    study = Exposure([], 0)
    for day in range(6):
        for minute in range(121):
            study.tick(
                day * 86400 + 60 * minute,
                reading(False, 21.4 if day % 2 == 0 and minute == 120 else 21),
                5,
                t,
                lambda: ('sun', 10 if day % 2 == 0 else 90),
            )
    rows = Exposure(study.rows, 6 * 86400).rows
    assert compare_sun(rows) == {'pairs': 3, 'effect': 0.4}
    rows[0][3] += 4
    assert compare_sun(rows)['effect'] is None
    t.pause(True)
    study.tick(600000, reading(False), 5, t, lambda: ('sun', 10))
    assert study.start is None and study.off_since is None


def test_wind_units_spread_and_duty():
    from custom_components.cosa_termostat.exposure import wind_speed, compare_wind, Exposure

    assert wind_speed({'wind_speed': 5, 'wind_speed_unit': 'm/s'}) == 18
    assert wind_speed({'wind_speed': 5}) is None
    t = Thermal({}, 0)
    t.fresh = True
    study = Exposure([], 0)
    for i in range(6):
        for m in range(61):
            study.tick(i * 86400 + 60 * m, reading(m < 20 + i, 22), 5, t, lambda: ('wind', i * 5))
    rows = Exposure(study.rows, 6 * 86400).rows
    assert abs(rows[0][4] - 1 / 3) < 0.001
    assert compare_wind(rows) == {'nights': 6, 'effect': 10.0}
    assert compare_wind(rows[:-1])['effect'] is None
    for row in rows:
        row[2] = 10
    assert compare_wind(rows)['effect'] is None


def test_progress_requires_fresh_measurements_and_sustained_demand():
    s = LocalStatistics()
    t = s.thermal
    t.fresh = True
    for minute in range(121):
        t.reading = minute
        s.observe(60 * minute, reading(True, 20))
    assert s.progress.slow
    s.observe(7260, reading(True, 20.2))
    assert not s.progress.slow
    t.fresh = False
    s.observe(7320, reading(True, 20))
    assert s.progress.slow is None
    t.fresh = True
    s.observe(7380, reading(True, 20, window=True))
    assert s.progress.watch is None
