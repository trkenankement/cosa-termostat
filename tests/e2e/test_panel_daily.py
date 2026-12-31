"""Daily use of the panel: messages, lost confirmations, kept drafts, polling.

Every step is a click in the real frontend against the synthetic device.
"""

import pytest

from .device import DEFAULT_PROGRAM, Thermostat
from .harness import start_instance

PROGRAM = [''.join(row) for row in DEFAULT_PROGRAM]
RESTORED = 'Kaydedilmemiş taslağınız geri yüklendi.'


# ---- fixtures and helpers -------------------------------------------------


@pytest.fixture(scope='module')
def ha():
    """The simulation entry gives the panel a device selector."""
    with start_instance(simulation=True, thermostat=Thermostat(mode='manual')) as instance:
        yield instance


@pytest.fixture(autouse=True)
def known_state(ha):
    device = ha.device
    device.set_heating(False)
    device.set_profile('home')
    for profile, value in Thermostat().profiles.items():
        device.set_temperature(profile, value)
    device.set_program(PROGRAM)
    yield
    device.reply_delay, device.on_command = 0.3, None
    device.drop_commands = device.drop_replies = False
    device.disconnect()  # the full report of a new connection releases every lock
    device.reconnect()
    ha.wait_device_ready()


def shown(browser, selector):
    """Text of an element, None if it is not there."""
    texts = browser.page.locator(selector).all_inner_texts()  # in one step: it can go at any moment
    return texts[0].strip() if texts else None


def message(browser):
    return shown(browser, '#panelStatus')


def pill(browser):
    return shown(browser, '.localStatus')


def is_enabled(browser, selector):
    element = browser.page.locator(selector)
    return element.count() == 1 and element.is_enabled()


def is_pressed(browser, profile):
    return browser.page.locator(f'#profile-{profile}').get_attribute('aria-checked') == 'true'


def paint(browser, day=5, profile='away'):
    """A draft that changes a whole day."""
    browser.open_tab('program')
    browser.wait_until(lambda: is_enabled(browser, f'#grid-day-{day}'))
    browser.page.click(f'#grid-day-{day}')
    browser.page.click(f'#paint-{profile}')
    assert is_enabled(browser, '#draft-save')


def has_draft(browser):
    return is_enabled(browser, '#draft-save')


def leave_panel(browser):
    """To another Home Assistant page, without a reload."""
    navigate(browser, '/profile')
    browser.wait_until(lambda: browser.panel.count() == 0)


def navigate(browser, path):
    browser.page.evaluate(
        """path => {
      history.pushState(null, '', path);
      window.dispatchEvent(new CustomEvent('location-changed', {detail: {replace: false}}));
    }""",
        path,
    )


def return_to_panel(browser):
    navigate(browser, '/cosa-termostat')
    browser.page.wait_for_selector('#tab-general')


def lose_confirmation(ha, browser, how, button='#profile-sleep'):
    setattr(ha.device, how, True)
    browser.click(button)
    setattr(ha.device, how, False)


# ---- no confirmation ------------------------------------------------------


@pytest.mark.parametrize(
    ('how', 'result', 'profile'),
    [
        ('drop_replies', 'Cihaz değişikliği doğruladı.', 'sleep'),
        ('drop_commands', 'Profil değişikliği uygulanmadı', 'home'),
    ],
)
def test_button_releases_the_lock(ha, browser, how, result, profile):
    lose_confirmation(ha, browser, how)
    sent = len(ha.device.commands)
    browser.page.click('#resync-here')
    browser.wait_until(lambda: shown(browser, '#pendingNotice') is None, timeout=30)
    assert (message(browser) or '').startswith(result)
    assert pill(browser) == 'Bağlı'
    assert is_pressed(browser, profile)
    assert ha.device.thermostat.option == profile
    assert len(ha.device.commands) == sent  # nothing is repeated


def test_error_survives_a_lost_connection(ha, browser):
    ha.device.drop_commands = True
    browser.page.click('#profile-sleep')
    ha.device.wait_command(lambda updates: updates.get('option') == 'sleep')
    ha.device.disconnect()
    # One box while the thermostat is away: its card also tells what became of the command.
    browser.wait_until(lambda: 'Termostata ulaşılamıyor' in browser.text(), timeout=20)
    browser.wait_until(lambda: 'Profil değişikliği' in browser.page.locator('#no-device').inner_text(), timeout=20)
    assert pill(browser) == 'Bağlı değil'
    assert not message(browser)
    ha.device.drop_commands = False
    ha.device.reconnect()
    browser.wait_until(lambda: pill(browser) == 'Bağlı', timeout=20)
    assert message(browser).startswith('Profil değişikliği uygulanmadı')


def test_home_assistant_stops_during_a_command(ha, browser):
    ha.device.drop_commands = True
    browser.page.click('#profile-sleep')
    ha.device.wait_command(lambda updates: updates.get('option') == 'sleep')
    ha.stop_home_assistant()
    try:
        browser.wait_until(lambda: (message(browser) or '').startswith('Home Assistant bağlantısı koptu'))
    finally:
        ha.start_home_assistant()


def test_click_after_a_change_at_the_thermostat(ha, browser):
    sent = len(ha.device.commands)
    ha.device.set_profile('away')
    ha.wait_until(lambda: ha.state(ha.climate_entity())['attributes'].get('temperature') == 17.0)
    if is_pressed(browser, 'away'):
        pytest.fail('the panel read the change before the click; the test needs a stale page')
    calls = browser.click('#profile-sleep')
    assert calls[0].answer['error']['code'] == 'stale'
    assert shown(browser, '#panelStatus .statusText') == (
        'Durum bu sırada değişti, komut gönderilmedi. Yeni durumu görüp tekrar deneyin.'
    )
    assert is_pressed(browser, 'away')
    assert len(ha.device.commands) == sent
    browser.click('#profile-sleep')
    assert is_pressed(browser, 'sleep')


def test_click_right_after_the_thermostat_came_back(ha, browser):
    ha.device.disconnect()
    ha.device.reconnect()
    ha.wait_device_ready()
    calls = browser.click('#profile-sleep')
    assert calls[-1].result == {'result': 'confirmed'}
    assert is_pressed(browser, 'sleep')
    assert len([call for call in calls if call.result]) == 1


def test_battery_is_kept_over_a_restart(ha):
    """The thermostat leaves its battery out when it connects and reports it later."""

    def batteries():
        states = ha.states()
        return {
            state['attributes']['device_class']: float(state['state'])
            for state in states.values()
            if state['attributes'].get('device_class') in ('battery', 'voltage')
            and 'sim' not in state['entity_id']
            and state['state'] not in ('unavailable', 'unknown')
        }

    ha.wait_until(lambda: batteries() == {'battery': 58.0, 'voltage': 3.9}, 40)
    ha.device.ROOM_SECONDS = 3600  # no further report
    try:
        ha.restart_home_assistant()
        ha.wait_device_ready()
        assert batteries() == {'battery': 58.0, 'voltage': 3.9}
    finally:
        del ha.device.ROOM_SECONDS


# ---- the draft stays ------------------------------------------------------


def test_draft_survives_another_page_and_a_reload(ha, browser):
    paint(browser)
    leave_panel(browser)
    return_to_panel(browser)
    browser.wait_until(lambda: has_draft(browser))
    assert RESTORED in browser.text()
    assert browser.page.locator('#device-select').input_value() == ha.entry_id
    browser.page.reload()
    browser.page.wait_for_selector('#tab-general')
    browser.wait_until(lambda: has_draft(browser))
    browser.click('#draft-save')
    assert ha.device.thermostat.program[5] == '4' * 96
    assert browser.panel_errors == []


def test_draft_survives_a_restart_of_home_assistant(ha, browser):
    paint(browser)
    ha.restart_home_assistant()
    ha.wait_device_ready(60)
    if browser.panel.count() == 0:
        return_to_panel(browser)
    browser.wait_until(lambda: has_draft(browser), timeout=60)
    assert browser.page.locator('#device-select').input_value() == ha.entry_id
    assert browser.page.locator('#tab-program').get_attribute('aria-selected') == 'true'


# ---- waiting temperatures -------------------------------------------------


def test_target_is_sent_when_leaving_at_once(ha, browser):
    browser.page.click('#target-inc')
    leave_panel(browser)
    ha.device.wait_command(lambda updates: updates.get('customTemperature') == 22.1, timeout=3)


# ---- program and Custom profile -------------------------------------------
