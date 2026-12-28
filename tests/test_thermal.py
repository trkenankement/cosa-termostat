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
