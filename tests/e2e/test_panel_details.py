"""Details of the panel that depend on the real backend's answers."""

import pytest

from .device import DEFAULT_PROGRAM, Thermostat
from .harness import start_instance

PROGRAM = [''.join(row) for row in DEFAULT_PROGRAM]


@pytest.fixture(scope='module')
def ha():
    with start_instance(simulation=True, thermostat=Thermostat(mode='manual')) as instance:
        yield instance


def enabled(browser, selector):
    element = browser.page.locator(selector)
    return element.count() == 1 and element.is_enabled()


def test_a33_second_half_of_a_target_change_is_lost(ha, browser):
    ha.device.on_command = lambda updates: 'mode' not in updates  # only the temperature of Custom arrives
    try:
        browser.page.click('#target-inc')
        browser.wait_until(lambda: enabled(browser, '#resync-here'), timeout=45)
    finally:
        ha.device.on_command = None
    assert ha.device.thermostat.profiles['custom'] == 22.1
    browser.page.click('#resync-here')
    browser.wait_until(lambda: 'ama termostat bu profile geçmedi' in browser.text(), timeout=30)
    assert ha.device.thermostat.option == 'home'
    browser.click('#profile-custom')
    assert ha.device.thermostat.option == 'custom'


def test_e03_an_entry_that_is_not_loaded_is_named(ha, browser):
    browser.call_ws({'type': 'config_entries/disable', 'entry_id': ha.entry_id, 'disabled_by': 'user'})
    try:
        browser.wait_until(lambda: 'Bu cihaz devre dışı bırakılmış' in browser.text(), timeout=40)
    finally:
        browser.call_ws({'type': 'config_entries/disable', 'entry_id': ha.entry_id, 'disabled_by': None})
    browser.wait_until(lambda: enabled(browser, '#profile-home'), timeout=60)
    assert browser.panel_errors == []


def test_own_templates_stay_in_home_assistant(ha, browser):
    browser.open_tab('program')
    browser.wait_until(lambda: enabled(browser, '#grid-day-5'))
    sent = len(ha.device.commands)
    browser.page.locator('summary', has_text='Hazır programlar').click()
    browser.page.click('#own-new')
    browser.page.fill('#own-name', 'Kış 🏠')
    calls = browser.click('#own-save')
    assert [call.type for call in calls] == ['cosa_termostat/templates/save']
    [template] = calls[0].result['templates']
    browser.page.reload()
    browser.wait_panel()
    browser.page.locator('summary', has_text='Hazır programlar').click()
    browser.page.wait_for_selector(f'#template-{template["id"]}')
    browser.click('#template-early')
    browser.click(f'#template-{template["id"]}')
    browser.click(f'#own-edit-{template["id"]}')
    browser.page.fill('#own-name', 'Yaz')
    browser.click('#own-save')
    assert browser.page.locator(f'#template-{template["id"]}').get_attribute('aria-label') == 'Uygula: Yaz'
    browser.click(f'#own-edit-{template["id"]}')
    browser.click('#own-remove')
    assert browser.page.locator(f'#template-{template["id"]}').count() == 0
    assert browser.dialogs[-1] == '“Yaz” şablonu silinsin mi?'
    assert len(ha.device.commands) == sent  # the thermostat knows nothing of it
    assert browser.panel_errors == []
