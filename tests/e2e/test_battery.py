"""The battery of the thermostat, from its own reports to the entities and the Device page."""

import pytest

POWER = '.deviceInformation .deviceRow:has-text("Güç kaynağı") .deviceValue'
UNKNOWN = ('unavailable', 'unknown')


@pytest.fixture(autouse=True)
def known_battery(ha):
    ha.device.report_battery(58.0, 3.9)
    ha.wait_until(lambda: batteries(ha) == (58.0, 3.9), 20)


def batteries(ha):
    """Percentage and voltage as Home Assistant shows them; None while unavailable."""
    found = {
        state['attributes']['device_class']: None if state['state'] in UNKNOWN else float(state['state'])
        for state in ha.states().values()
        if state['attributes'].get('device_class') in ('battery', 'voltage')
    }
    return found['battery'], found['voltage']


def reads(browser, text):
    row = browser.page.locator(POWER)
    browser.wait_until(lambda: row.count() == 1 and row.inner_text().strip() == text, timeout=20)


@pytest.mark.parametrize(
    ('ratio', 'voltage', 'text'), [(100.0, 4.2, '%100'), (57.6, 3.9, '%58'), (1, 3.0, '%1'), (0, 0, '%0')]
)
def test_an_open_page_follows_the_battery(ha, browser, ratio, voltage, text):
    browser.open_tab('device')
    reads(browser, 'Pille çalışıyor · %58')
    ha.device.report_battery(ratio, voltage)
    ha.wait_until(lambda: batteries(ha) == (ratio, voltage), 20)
    reads(browser, f'Pille çalışıyor · {text}')


@pytest.mark.parametrize(('ratio', 'voltage'), [(101, 11), (-1, -0.1), ('58', 'x'), (True, False), (None, None)])
def test_an_impossible_or_missing_value_keeps_the_last_one(ha, ratio, voltage):
    ha.device.report_battery(ratio, voltage)
    ha.device.set_room(20.1, 51.0)  # a later report has arrived too
    ha.wait_until(lambda: ha.state(ha.climate_entity())['attributes'].get('current_humidity') == 51.0, 20)
    assert batteries(ha) == (58.0, 3.9)
    ha.device.set_room(20.6, 48.0)
    ha.wait_until(lambda: ha.state(ha.climate_entity())['attributes'].get('current_humidity') == 48.0, 20)


def test_mains_power_forgets_the_battery(ha, browser):
    browser.open_tab('device')
    ha.device.report_battery(source='usb')
    reads(browser, 'USB ile çalışıyor')
    assert batteries(ha) == (None, None)
    ha.device.report_battery(source='battery')  # another battery perhaps: its level is not known yet
    reads(browser, 'Pille çalışıyor')
    assert batteries(ha) == (None, None)
    ha.device.report_battery(91.0, 4.1)
    reads(browser, 'Pille çalışıyor · %91')


@pytest.mark.parametrize('event', ['connection', 'reload', 'restart'])
def test_the_battery_is_kept_until_the_next_report(ha, event):
    """The thermostat leaves its battery out when it connects and reports it hours later."""
    ha.device.ROOM_SECONDS = 3600
    try:
        if event == 'connection':
            ha.device.disconnect()
            ha.wait_until(lambda: ha.state(ha.climate_entity())['state'] == 'unavailable', 20)
            assert batteries(ha) == (58.0, 3.9)
            ha.device.reconnect()
        elif event == 'reload':
            ha.api('POST', f'/api/config/config_entries/entry/{ha.entry_id}/reload')
        else:
            ha.restart_home_assistant()
        ha.wait_device_ready()
        assert batteries(ha) == (58.0, 3.9)
    finally:
        del ha.device.ROOM_SECONDS


def test_the_text_fits_a_phone(ha):
    ha.device.report_battery(100.0, 4.2)
    page = ha.open_browser(viewport='phone')
    try:
        page.open_tab('device')
        reads(page, 'Pille çalışıyor · %100')
        assert page.page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.page.locator(POWER).evaluate('e => e.scrollWidth <= e.clientWidth + 1')
        assert not page.errors
    finally:
        page.close()
