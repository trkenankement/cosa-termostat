"""Gas use from the Energy page: found, chosen, converted and shown, with Home Assistant's own recorder."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

pytest.importorskip(
    'homeassistant', reason='needs homeassistant and pytest-homeassistant-custom-component (CI "ha" job)'
)
from homeassistant.components.recorder.models import StatisticMeanType  # noqa: E402
from homeassistant.components.recorder.statistics import async_add_external_statistics  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.components.recorder.common import (  # noqa: E402
    async_wait_recording_done,
)

from custom_components.cosa_termostat import gas_ha, panel  # noqa: E402
from tests.ha import test_ha_errors  # noqa: E402
from tests.ha.test_setup_dialogs import (  # noqa: E402,F401
    open_options,
    ports,
    running_entry,
)

FT3 = 0.0283168466


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """The recorder has to start before everything that uses ``hass``."""


simulation = test_ha_errors.simulation


@pytest.fixture
async def energy(hass):
    await hass.config.async_set_time_zone('Europe/Istanbul')
    assert await async_setup_component(hass, 'energy', {})
    await hass.async_block_till_done()


async def add_bills(hass, statistic, unit, unit_class, amounts, *, name=None):
    """One entry a month, on the 14th at noon, the last one in the past."""
    today = dt_util.now()
    days, total = [], 0.0
    for back in range(1, len(amounts) + 1):
        month = (today.replace(day=1) - timedelta(days=28 * back + 3 * (back - 1))).replace(day=14)
        days.insert(0, datetime(month.year, month.month, 14, 12, tzinfo=dt_util.get_default_time_zone()))
    rows = []
    for day, amount in zip(days, amounts):
        total += amount
        rows.append({'start': day, 'state': amount, 'sum': total})
    async_add_external_statistics(
        hass,
        {
            'mean_type': StatisticMeanType.NONE,
            'has_sum': True,
            'name': name or statistic,
            'source': statistic.split(':')[0],
            'statistic_id': statistic,
            'unit_class': unit_class,
            'unit_of_measurement': unit,
        },
        rows,
    )
    await async_wait_recording_done(hass)
    return days


def energy_sources_key():
    from homeassistant.components.energy.data import EnergyManager

    return 'sources' if 'sources' in EnergyManager.default_preferences() else 'energy_sources'


async def use_in_energy(hass, *sources):
    from homeassistant.components.energy.data import async_get_manager

    key = energy_sources_key()
    kind = {'resource': 'gas', 'type': 'meter'} if key == 'sources' else {'type': 'gas'}
    await (await async_get_manager(hass)).async_update(
        {
            key: [
                {
                    **kind,
                    'stat_energy_from': statistic,
                    'stat_cost': cost,
                    'entity_energy_price': None,
                    'number_energy_price': None,
                }
                for statistic, cost in sources
            ]
        }
    )


@pytest.mark.parametrize(
    ('unit', 'unit_class', 'factor'),
    [
        ('m³', 'volume', 1),
        ('ft³', 'volume', 1 / FT3),
        ('kWh', 'energy', 10.64),
        ('MWh', 'energy', 0.01064),
        ('m³', None, 1),  # imported without a class
    ],
)
async def test_units_end_in_the_same_bills(energy, hass, unit, unit_class, factor):
    days = await add_bills(hass, 'bills:gas', unit, unit_class, [40 * factor, 80 * factor, 120 * factor])
    await add_bills(hass, 'bills:cost', 'TRY', None, [600, 1200, 1800])
    await use_in_energy(hass, ('bills:gas', 'bills:cost'))
    result = await gas_ha.read(hass, {})
    assert (result['status'], result['unit']) == ('ready', unit)
    last = result['periods'][-1]
    assert last.kwh * result['per_kwh'] == pytest.approx(120 * factor, rel=1e-4)  # shown as it was entered
    assert (last.first, last.end) == (days[-2].date(), days[-1].date())
    assert (last.m3, last.kwh, last.cost) == (pytest.approx(120, rel=1e-4), pytest.approx(1276.8, rel=1e-4), 1800)


async def test_a_month_with_a_recorder_gap_keeps_its_gas(energy, hass):
    """Home Assistant itself puts the gas of days without a record on the next one."""
    first = (dt_util.now().replace(day=1) - timedelta(days=1)).replace(
        day=1, hour=12, minute=0, second=0, microsecond=0
    )
    rows = [{'start': first + timedelta(days=i), 'sum': 10.0 * (i + 1)} for i in range(28) if not 9 <= i < 13]
    about = {'mean_type': StatisticMeanType.NONE, 'has_sum': True, 'name': 'Meter', 'source': 'meter'}
    about |= {'statistic_id': 'meter:gas', 'unit_class': 'volume', 'unit_of_measurement': 'm³'}
    async_add_external_statistics(hass, about, rows)
    await async_wait_recording_done(hass)
    await use_in_energy(hass, ('meter:gas', None))
    (period,) = (await gas_ha.read(hass, {}))['periods']
    assert (period.first, period.days, period.m3) == (first.date(), 28, pytest.approx(280))


async def test_actual_gas_volume_and_energy_are_read_together(energy, hass):
    await add_bills(hass, 'bills:gas_energy', 'kWh', 'energy', [400, 800, 1500])
    await add_bills(hass, 'bills:gas_volume', 'ft³', 'volume', [40 / FT3, 80 / FT3, 120 / FT3])
    await add_bills(hass, 'bills:cost', 'TRY', None, [600, 1200, 1800])
    await use_in_energy(hass, ('bills:gas_energy', 'bills:cost'))
    result = await gas_ha.read(hass, {gas_ha.COMPANION: 'bills:gas_volume'})
    last = result['periods'][-1]
    assert last.m3 == pytest.approx(120, rel=1e-4)
    assert (last.kwh, last.cost, last.exact) == (1500, 1800, True)
    assert result['companion']['status'] == 'measured'
    assert len(await gas_ha.sources(hass)) == 1
    assert await gas_ha.errors(hass, {gas_ha.COMPANION: 'bills:gas_volume'}) == {}
    assert await gas_ha.errors(hass, {gas_ha.COMPANION: 'bills:gas_energy'}) == {
        gas_ha.COMPANION: 'invalid_gas_companion'
    }
    unavailable = await gas_ha.read(hass, {gas_ha.COMPANION: 'bills:removed'})
    assert unavailable['companion']['status'] == 'unavailable'
    assert unavailable['periods'][-1].kwh == 1500


async def test_companion_selection_does_not_add_an_energy_source(energy, hass, ports):  # noqa: F811
    await add_bills(hass, 'bills:gas_energy', 'kWh', 'energy', [400, 800, 1500])
    await add_bills(hass, 'bills:gas_volume', 'm³', 'volume', [40, 80, 120])
    await use_in_energy(hass, ('bills:gas_energy', None))
    entry = await running_entry(hass)
    options = hass.config_entries.options
    form = await open_options(hass, entry, 'gas')
    assert gas_ha.COMPANION in form['data_schema'].schema
    saved = await options.async_configure(form['flow_id'], {gas_ha.COMPANION: 'bills:gas_volume'})
    assert saved['type'] is FlowResultType.CREATE_ENTRY
    assert entry.options[gas_ha.COMPANION] == 'bills:gas_volume'
    assert len(await gas_ha.sources(hass)) == 1
    form = await open_options(hass, entry, 'gas')
    await options.async_configure(form['flow_id'], {})
    assert gas_ha.COMPANION not in entry.options


async def test_without_a_usable_source_it_says_why(energy, hass):
    assert (await gas_ha.read(hass, {}))['status'] == 'no_source'
    await use_in_energy(hass, ('bills:gas', None))
    assert (await gas_ha.read(hass, {}))['status'] == 'empty'  # chosen there, but without any record
    await use_in_energy(hass, ('bills:gas', None), ('bills:other', None))
    assert (await gas_ha.read(hass, {}))['status'] == 'choose'
    assert (await gas_ha.read(hass, {'gas_statistic': 'bills:removed'}))['status'] == 'gone'
    assert (await gas_ha.read(hass, {'gas_enabled': False}))['status'] == 'off'
    await add_bills(hass, 'bills:gas', 'kg', None, [1, 2, 3])
    odd = await gas_ha.read(hass, {'gas_statistic': 'bills:gas'})  # compared with itself, not converted
    assert (odd['status'], odd['unit'], odd['converted']) == ('ready', 'kg', False)
    assert [period.kwh * odd['per_kwh'] for period in odd['periods']] == [1, 2, 3]


async def test_source_name_comes_from_recorder_metadata_and_keeps_its_id(energy, hass):
    label = 'Doğal gaz tüketimi (kWh)'
    await add_bills(hass, 'bills:friendly_gas', 'kWh', 'energy', [400, 800, 1200], name=label)
    await use_in_energy(hass, ('bills:friendly_gas', None))
    source = (await gas_ha.sources(hass))[0]
    assert (source.statistic, source.name) == ('bills:friendly_gas', label)
    assert (await gas_ha.read(hass, {gas_ha.SOURCE: source.statistic}))['name'] == label
    assert await gas_ha.in_use(hass, {}) == label

    from homeassistant.components.energy.data import async_get_manager

    manager = await async_get_manager(hass)
    key = energy_sources_key()
    await manager.async_update({key: [{**manager.data[key][0], 'name': 'Benim gaz sayacım'}]})
    assert (await gas_ha.sources(hass))[0].name == 'Benim gaz sayacım'


async def test_new_energy_format_keeps_gas_separate_from_heat_and_other_meters(energy, hass):
    if energy_sources_key() != 'sources':
        pytest.skip('Resource-tagged preferences require Home Assistant 2027.1')
    from homeassistant.components.energy.data import async_get_manager

    await use_in_energy(hass, ('bills:gas', 'bills:cost'))
    manager = await async_get_manager(hass)
    meter = manager.data['sources'][0]
    heat = {**meter, 'resource': 'heat', 'stat_energy_from': 'bills:heat'}
    water = {**meter, 'resource': 'water', 'stat_energy_from': 'bills:water'}
    tagged = [heat, water, {**meter, 'name': 'Gaz sayacı'}]
    await manager.async_update({'sources': tagged})
    assert await gas_ha.sources(hass) == [gas_ha.Source('bills:gas', 'bills:cost', 'Gaz sayacı')]
    assert manager.data['sources'] == tagged  # Cosa reads, never rewrites Energy.
    assert gas_ha.pick({gas_ha.SOURCE: 'bills:heat'}, await gas_ha.sources(hass)) is None


async def test_without_the_energy_page(hass):
    assert (await gas_ha.read(hass, {}))['status'] == 'no_source'


async def test_source_is_chosen_in_the_settings(energy, hass, ports):  # noqa: F811
    entry = await running_entry(hass)
    options = hass.config_entries.options
    form = await open_options(hass, entry, 'gas')
    assert form['description_placeholders'] == {'source': '–'}
    assert 'gas_statistic' in form['data_schema'].schema  # its text tells where to add a source
    done = await options.async_configure(form['flow_id'], {})
    assert done['type'] is FlowResultType.CREATE_ENTRY
    await use_in_energy(hass, ('bills:gas', None), ('bills:other', None))
    form = await open_options(hass, entry, 'gas')
    values = {'gas_statistic': 'bills:other', 'gas_kind': 'bills', 'gas_dates': 'end', 'gas_kwh_per_m3': 10.2}
    done = await options.async_configure(form['flow_id'], {'gas_enabled': True, **values})
    assert 'gas_enabled' not in entry.options  # not chosen, so not stored
    assert done['type'] is FlowResultType.CREATE_ENTRY
    assert {key: entry.options[key] for key in values} == values
    form = await open_options(hass, entry, 'gas')
    assert form['description_placeholders'] == {'source': 'bills:other'}
    await options.async_configure(form['flow_id'], {})
    assert 'gas_statistic' not in entry.options


async def test_report_and_card_answer_only_administrators(
    hass,
    simulation,
    hass_ws_client,
    hass_read_only_access_token,
):
    climate = next(state.entity_id for state in hass.states.async_all('climate'))
    asked = (
        {'type': 'cosa_termostat/home_report', 'entry_id': simulation.entry_id},
        {'type': 'cosa_termostat/card', 'entity_id': climate},
    )
    admin, other = await hass_ws_client(hass), await hass_ws_client(hass, hass_read_only_access_token)
    answers = []
    for message in asked:
        await admin.send_json_auto_id(message)
        answers.append((await admin.receive_json())['result'])
        await other.send_json_auto_id(message)
        assert (await other.receive_json())['error']['code'] == 'unauthorized'
    report, card = answers
    # Names an element that the card's module defines; else the window of Home Assistant would stay empty.
    element = hass.states.get(climate).attributes['custom_ui_more_info']
    module = (panel.FRONTEND / 'dashboard-card.js').read_text('utf-8')
    assert f"= '{element}';" in module
    assert report['available'] and report['gas']['status'] == 'ready' and len(report['periods']) == 13
    assert report['cooling']['available'] and report['warming']['available'] and report['loss']['available']
    assert report['hot_water'] == {'kwh_per_day': pytest.approx(6.384), 'source': 'simulation'}
    assert card['program'] is True and len(card['today']) == 96 and card['profiles']['home'] == 22.0
    # A selected report is optional and does not select a different gas forecast month.
    start = report['gas_forecast']['month'][0]
    scoped = {**asked[0], 'start': start, 'end': start}
    await admin.send_json_auto_id(scoped)
    selected = (await admin.receive_json())['result']
    assert selected['selected']['available'] and selected['selected']['start'] == start
    assert selected['gas_forecast']['month'] == report['gas_forecast']['month']
    assert selected['periods'] == report['periods']
    await admin.send_json_auto_id({**asked[0], 'start': start})
    assert (await admin.receive_json())['error']['code'] == 'invalid_format'
    await other.send_json_auto_id(scoped)
    assert (await other.receive_json())['error']['code'] == 'unauthorized'

    await admin.send_json_auto_id({'type': 'cosa_termostat/card', 'entity_id': 'climate.other'})
    assert (await admin.receive_json())['error']['code'] == 'not_found'


async def test_going_through_the_periods_reads_the_gas_once(hass, monkeypatch):
    reads, clock = [], [1000.0]

    async def read(_hass, options):
        reads.append(options)
        return {'status': 'ready', 'periods': [len(reads)]}

    monkeypatch.setattr(panel.gas_ha, 'read', read)
    monkeypatch.setattr(panel, 'monotonic', lambda: clock[0])
    entry = SimpleNamespace(options={'gas_statistic': 'a'})
    runtime = SimpleNamespace(simulation=False, statistics_entry=entry, gas_read=None)

    async def number(fresh=False):
        return (await panel._gas(hass, runtime, None, fresh)).pop('periods')[0]

    assert [await number(), await number()] == [1, 1]
    assert await number(fresh=True) == 2  # the refresh button
    clock[0] += 61
    assert await number() == 3
    entry.options = {'gas_statistic': 'b'}
    assert await number() == 4


async def test_a_broken_gas_source_does_not_hide_the_report(hass, simulation, hass_ws_client, monkeypatch):
    async def broken(*_):
        raise RuntimeError('recorder')

    monkeypatch.setattr('custom_components.cosa_termostat.panel._gas', broken)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({'type': 'cosa_termostat/home_report', 'entry_id': simulation.entry_id})
    result = (await client.receive_json())['result']
    assert result['available'] and result['gas']['status'] == 'error' and result['cooling']['available']
