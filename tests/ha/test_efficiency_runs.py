"""The savings estimate needs a few heating starts; the mean itself does not."""

from types import SimpleNamespace

import pytest

pytest.importorskip('homeassistant')
from custom_components.cosa_termostat import panel  # noqa: E402


@pytest.mark.parametrize(('starts', 'expected'), [(None, None), (0, None), (2, None), (3, 600), (40, 600)])
def test_starting_costs_need_three_starts(monkeypatch, starts, expected):
    seen = []
    monkeypatch.setattr(panel.efficiency, 'for_boiler', lambda *args: seen.append(args[-1]))
    runtime = SimpleNamespace(snapshot=lambda: None, flow_report=None, boiler_set=None)
    stats = SimpleNamespace(hourly=lambda *_args, **_dates: [])
    entry = SimpleNamespace(options={})
    panel._efficiency(runtime, entry, stats, 1, 'UTC', {'cycle': 600, 'starts': starts}, {})
    assert seen == [expected]
