"""States that are chosen on the thermostat itself: off, turbo and a lost radio link; and what comes next."""

from datetime import timedelta

import pytest

pytest.importorskip(
    'homeassistant', reason='needs homeassistant and pytest-homeassistant-custom-component (CI "ha" job)'
)
from homeassistant.helpers import device_registry as dr  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from tests.ha.test_ha_errors import (  # noqa: E402,F401
    CALLS,
    DOMAIN,
    auto_enable_custom_integrations,
    entity_id,
    refusals,
    simulation,
    state,
)


def shown(hass, entry, domain, key):
    return hass.states.get(entity_id(hass, domain, entry, key))


async def test_heating_switched_off_on_the_thermostat(hass, simulation, state):  # noqa: F811
    """Every entity was unavailable, and nothing said why."""
    simulation.runtime_data.controller.live.health['combiState'] = 'off'
    state(mode='manual', option='frozen', target=None)
    climate = shown(hass, simulation, 'climate', 'climate')
    assert climate.state == 'off'
    assert climate.attributes['hvac_modes'] == ['heat', 'off']
    assert (climate.attributes['temperature'], climate.attributes['preset_mode']) == (None, None)
    assert climate.attributes['hvac_action'] == 'off'
    assert float(shown(hass, simulation, 'sensor', 'temperature').state)
    assert [key async for key in refusals(hass, simulation, CALLS[1:])] == ['preset_needed'] * 4


async def test_heat_leads_from_off_back_to_the_weekly_program(hass, simulation, state, monkeypatch):  # noqa: F811
    """A scene asks for "heat" before its preset; a refusal there kept the heating off."""
    state(mode='manual', option='frozen', target=None)
    asked = []

    async def execute(operation, **parameters):
        asked.append((operation, parameters))

    monkeypatch.setattr(simulation.runtime_data, 'execute', execute)
    climate = entity_id(hass, 'climate', simulation, 'climate')
    await hass.services.async_call(
        'climate', 'set_hvac_mode', {'entity_id': climate, 'hvac_mode': 'heat'}, blocking=True
    )
    await hass.services.async_call(
        'climate', 'set_temperature', {'entity_id': climate, 'hvac_mode': 'heat', 'temperature': 21}, blocking=True
    )
    assert asked == [('schedule', {}), ('schedule', {}), ('manual_target', {'value': 21})]
    state(mode='manual', option='home', target=22.0)
    await hass.services.async_call(
        'climate', 'set_hvac_mode', {'entity_id': climate, 'hvac_mode': 'heat'}, blocking=True
    )
    assert len(asked) == 3  # it heats already


async def test_off_is_not_offered_while_heating(hass, simulation):  # noqa: F811
    climate = shown(hass, simulation, 'climate', 'climate')
    assert climate.state == 'heat' and climate.attributes['hvac_modes'] == ['heat']


async def test_turbo_is_shown_and_takes_no_setting(hass, simulation, state):  # noqa: F811
    state(mode='turbo', rollback={'mode': 'manual', 'option': 'home'}, rollback_at='2099-01-01T00:00:00Z')
    assert shown(hass, simulation, 'sensor', 'mode').state == 'turbo'
    assert [key async for key in refusals(hass, simulation)] == ['turbo_running'] * len(CALLS)


async def test_lost_radio_link_stays_visible(hass, simulation):  # noqa: F811
    """It is the reason why everything else is unavailable."""
    runtime = simulation.runtime_data
    ids = {'endpoint': runtime.backend.identity.endpoint, 'device': runtime.backend.identity.receiver}
    assert shown(hass, simulation, 'binary_sensor', 'thermostat_link').state == 'on'
    for reported, link in (('connectionLost', 'off'), ('unpaired', 'off'), ('pairing', 'unknown')):
        runtime.backend._emit({**ids, 'pairState': reported})
        runtime.refresh()
        assert shown(hass, simulation, 'binary_sensor', 'thermostat_link').state == link
        assert shown(hass, simulation, 'climate', 'climate').state == 'unavailable'
    runtime.backend._emit({**ids, 'pairState': 'connected'})
    runtime.refresh()
    assert shown(hass, simulation, 'binary_sensor', 'thermostat_link').state == 'on'


async def test_what_comes_next_is_a_point_in_time(hass, simulation):  # noqa: F811
    now = dt_util.utcnow()
    change = dt_util.parse_datetime(shown(hass, simulation, 'sensor', 'next_program_change').state)
    assert now < change <= now + timedelta(days=7)
    assert change.minute % 15 == 0 and change.second == 0
    assert shown(hass, simulation, 'sensor', 'ventilation_end').state == 'unknown'
    start = entity_id(hass, 'button', simulation, 'ventilation_start')
    await hass.services.async_call('button', 'press', {'entity_id': start}, blocking=True)
    end = dt_util.parse_datetime(shown(hass, simulation, 'sensor', 'ventilation_end').state)
    assert timedelta(minutes=13) < end - dt_util.utcnow() <= timedelta(minutes=15)


async def test_a_missing_value_is_unknown_not_unavailable(hass, simulation, state, monkeypatch):  # noqa: F811
    """Unavailable made a working thermostat look broken."""
    runtime = simulation.runtime_data
    empty = (('binary_sensor', 'child_lock'), ('sensor', 'next_program_change'), ('sensor', 'ventilation_end'))
    state(mode='manual', option='home', target=22.0, child_lock=None)
    assert [shown(hass, simulation, *name).state for name in empty] == ['unknown'] * 3
    monkeypatch.setattr(runtime, 'snapshot', lambda: None)
    runtime.refresh()
    await hass.async_block_till_done()
    assert [shown(hass, simulation, *name).state for name in empty] == ['unavailable'] * 3


async def test_device_page_names_the_firmware_of_the_thermostat(hass, simulation, monkeypatch):  # noqa: F811
    monkeypatch.setattr(type(simulation.runtime_data), 'thermostat_firmware', lambda _self: '3.4.0')
    assert await hass.config_entries.async_reload(simulation.entry_id)
    await hass.async_block_till_done()
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), simulation.entry_id)
    assert device.sw_version == '3.4.0'
