"""Details of the panel, one by one."""

import json

import pytest

pytest.importorskip('playwright', reason='needs playwright and Chromium (CI "browser" job)')
from playwright.sync_api import expect  # noqa: E402

from panel_page import commands, paint, poll, save, status, tab  # noqa: E402

THREE = """entries=[{entry_id:'sim',simulation:true,title:'Simülasyon'},{entry_id:'fixture-entry',simulation:false,title:'Salon'},
  {entry_id:'second',simulation:false,title:'Ofis'}];"""
DAY = {
    'available': True,
    'valid': 80000,
    'expected': 86400,
    'heat': 30000,
    'ratio': 0.35,
    'coverage': 0.95,
    'comfort': 0.9,
    'eligible': 70000,
    'deviation': 0.2,
    'controlled': 60000,
    'cold': 0.1,
    'hot': 0.1,
    'starts': 40,
    'cycle': 300,
    'room': 21,
    'target': 21,
    'series': [],
}
FLOW = {
    'flow': 50,
    'curve': 48,
    'room_correction': 2,
    'trim': 0,
    'outdoor': 3,
    'condensing': True,
    'manual': 52,
    'boiler_set': 48,
    'boiler_mode': 'fixed',
    'adequacy': 'short',
    'raise_to': 51,
}


def text(page):
    return page.locator('#tabpanel').inner_text()


def open_section(page, name):
    page.locator('summary', has_text=name).click()


def statistics(page, answer):
    page.evaluate(f'window.stats={json.dumps(answer)}')
    tab(page, 'statistics')
    page.wait_for_function('ui().stats.current')


def with_flow(page, **values):
    """The device tab with a boiler card; the values are saved in entities of Home Assistant."""
    page.evaluate(
        """flow => {
      window.flow = flow; window.services = [];
      const get = fakeHass.callWS;
      fakeHass.callWS = async msg => {
        const result = await get(msg);
        if (msg.type === 'cosa_termostat/program/get') Object.assign(result, {flow: {...flow}, boiler_entity: 'number.boiler'});
        return result;
      };
      fakeHass.callService = async (domain, service, data) => { services.push(data.value); flow.boiler_set = data.value; };
    }""",
        {**FLOW, **values},
    )
    tab(page, 'device')
    poll(page)


def undo_steps(page):
    return page.evaluate('ui().draft.undoSteps.length')


# ---- the right device and the last place ----------------------------------


def test_a07_real_device_comes_before_the_simulation(open_panel):
    page = open_panel(setup=THREE)
    expect(page.locator('#device-select')).to_have_value('fixture-entry')
    assert page.locator('#device-select option').all_inner_texts() == ['Salon', 'Ofis', 'Simülasyon']


def test_a07_last_device_and_tab_after_closing_the_browser_tab(open_panel):
    page = open_panel(setup=THREE)
    page.locator('#device-select').select_option('second')
    page.wait_for_function('!ui().busy')
    tab(page, 'device')
    page.evaluate('sessionStorage.clear()')  # what closing the tab or the app does
    page.reload()
    page.wait_for_function('window.ui && ui()?.entry && !ui().busy')
    expect(page.locator('#device-select')).to_have_value('second')
    expect(page.locator('#tab-device')).to_have_attribute('aria-selected', 'true')


# ---- selecting and copying ------------------------------------------------


def test_a10_a16_copying_needs_days_chosen_by_the_user(page):
    tab(page, 'program')
    open_section(page, 'Başka günlere kopyala')
    # Select a known source day so Friday is always an available copy target.
    page.locator('#grid-day-0').click()
    assert page.locator('[id^=copy-day-][aria-pressed=true]').count() == 0
    page.locator('#copy-apply').click()
    expect(status(page).locator('.statusText')).to_have_text('Önce kopyalanacak günleri seçin.')
    assert undo_steps(page) == 0
    page.locator('#copy-day-4').click()
    expect(status(page)).to_have_count(0)


def test_a16_a_new_source_starts_without_target_days(page):
    tab(page, 'program')
    open_section(page, 'Başka günlere kopyala')
    page.locator('#grid-day-0').click()
    page.locator('#copy-day-1').click()
    expect(page.locator('#copy-day-1')).to_have_attribute('aria-pressed', 'true')
    page.locator('#grid-day-5').click()  # the shown day is the source
    assert page.locator('[id^=copy-day-][aria-pressed=true]').count() == 0


def test_a47_painting_the_same_profile_changes_nothing(page):
    tab(page, 'program')
    page.locator('[data-cell="0"]').dispatch_event('click')
    page.locator('#paint-sleep').click()  # it is sleep already
    assert undo_steps(page) == 0
    expect(page.locator('[data-cell].selected')).to_have_count(1)
    expect(status(page)).to_have_text('Seçilen saatler zaten böyle, bir şey değişmedi.')


def test_a47_copying_an_equal_day_changes_nothing(page):
    tab(page, 'program')
    open_section(page, 'Başka günlere kopyala')
    page.locator('#grid-day-0').click()
    page.locator('#copy-day-1').click()  # all days are equal
    page.locator('#copy-apply').click()
    assert undo_steps(page) == 0
    expect(page.locator('#draft-undo')).to_have_count(0)
    expect(status(page)).to_have_text('Bu günler zaten aynı, bir şey değişmedi.')


# ---- statistics -----------------------------------------------------------


def test_a11_date_range_names_the_real_problem(page):
    statistics(page, DAY)
    page.locator('#stats-dates').click()

    def choose(start, end):
        page.evaluate(
            "d=>{d.forEach(([k,v])=>{const e=ui().shadowRoot.getElementById(k);e.value=v;e.dispatchEvent(new Event('input'))})}",
            [['stats-start', start], ['stats-end', end]],
        )
        page.locator('#stats-custom').click()

    for start, end, message in (
        ('2026-05-10', '2026-05-01', 'Bitiş, başlangıçtan önce olamaz.'),
        ('2023-01-01', '2026-01-02', 'Bir seferde en fazla 3 yıl seçebilirsiniz.'),
        ('2026-05-01', '2999-01-01', 'Bitiş bugünden sonra olamaz.'),
        ('', '2026-05-01', 'Başlangıç ve bitiş tarihini seçin.'),
    ):
        choose(start, end)
        expect(status(page).locator('.statusText')).to_have_text(message)
        expect(page.get_by_role('alert')).to_have_text(message)
    choose('2026-05-01', '2026-05-10')
    expect(status(page)).to_have_count(0)
    page.wait_for_function("sent('statistics').at(-1).start==='2026-05-01'")


def test_a12_saving_is_only_called_a_saving_when_it_is_one(page):
    estimate = {
        'available': True,
        'hours': 100,
        'gains': 2.8,
        'gains_source': 'assumed',
        'signature': None,
        'degree_hours': 633,
        'outdoor': 5,
        'per_kelvin': 7.6,
    }
    statistics(page, DAY)
    card = page.locator('#stats-efficiency .efficiencyMetric').last
    for saving, expected, unexpected in (
        (-0.2, 'Gaz farkı belirgin değil.', 'Öneri daha çok gaz yakar.'),
        (2.1, 'Mevcut ayara göre gaz tasarrufu.', 'Öneri daha çok gaz yakar.'),
        (0.3, 'Gaz farkı belirgin değil.', 'gaz tasarrufu.'),
        (-3.1, 'Öneri daha çok gaz yakar.', 'Mevcut ayara göre gaz tasarrufu.'),
    ):
        flow = {'saving': saving, 'efficiency_now': 87, 'efficiency_recommended': 88}
        page.evaluate(f'window.stats={json.dumps({**DAY, "efficiency": {**estimate, "flow": flow}})}')
        page.locator('#refresh').click()
        expect(card).to_contain_text(expected)
        expect(card).not_to_contain_text(unexpected)


@pytest.mark.parametrize(
    'answer',
    [
        {'valid': 300, 'heat': 60, 'ratio': 0.2, 'coverage': 0.0005, 'comfort': 0, 'eligible': 300, 'starts': 1},
        {'valid': 0, 'heat': None, 'ratio': None, 'coverage': 0, 'comfort': None, 'eligible': 0, 'starts': None},
    ],
    ids=['five minutes', 'nothing'],
)
def test_a13_no_shares_from_a_few_minutes(page, answer):
    statistics(page, {**DAY, **answer})
    shown = text(page)
    assert 'Veri toplanıyor' in shown
    assert '%' not in shown


def test_a13_a_finished_period_does_not_collect_any_more(page):
    page.evaluate(f'window.stats={json.dumps({**DAY, "valid": 300, "coverage": 0.003, "eligible": 300, "comfort": 0})}')
    tab(page, 'statistics')
    page.locator('#stats-1').click()
    page.locator('#stats-prev').click()
    page.wait_for_function('ui().stats.current')
    assert 'Veri toplanıyor' not in text(page)
    assert 'Bu dönemde oran hesaplamaya yetecek kayıt yok.' in text(page)


def test_a13_little_of_a_long_period_is_given_as_time(page):
    statistics(page, {**DAY, 'valid': 7200, 'coverage': 0.002, 'eligible': 7000})
    assert 'Bu dönemin yalnız 2 sa 0 dk kadarı kayıtlı' in text(page)
    assert '%0' not in page.locator('#stats-coverage').inner_text()


def test_a38_unreadable_statistics_file_is_named(page):
    statistics(page, {'available': False, 'reason': 'storage'})
    assert 'İstatistik dosyası okunamadı' in text(page)


# ---- overview and boiler --------------------------------------------------


def test_a27_says_why_ventilation_is_not_possible(page):
    page.evaluate('detection=false')
    poll(page)
    expect(page.locator('#ventilation')).to_be_disabled()
    expect(page.locator('#ventilationNote')).to_have_text('Önce Cihaz sekmesinde “Açık pencere algılama” ayarını açın.')
    expect(page.locator('#ventilation')).to_have_attribute('aria-describedby', 'ventilationNote')


def test_a28_other_modes_explain_what_works(page):
    page.evaluate("""() => {
      const get = fakeHass.callWS;
      fakeHass.callWS = async msg => {
        const result = await get(msg);
        if (result.control) result.control.capabilities.mode_change = !pending;
        return result;
      };
    }""")
    for mode, name in (('station', 'İstasyon'), ('auto', 'Otomatik')):
        page.evaluate(f"mode='{mode}'")
        poll(page)
        shown = text(page)
        assert 'Diğer modlarda kontrol kapalıdır' not in shown
        assert f'Termostat {name} modunda' in shown
        assert 'Haftalık program ya da bir profil seçince' in shown
        expect(page.locator('#ventilation')).to_be_disabled()
        expect(page.locator('#ventilationNote')).to_contain_text('haftalık programı ya da bir profili seçin')
        expect(page.locator('#target-inc')).to_have_count(0)
        page.locator('#profile-sleep').click()
        expect(page.locator('#target-inc')).to_be_enabled()


def test_a32_the_limits_can_be_reached_with_any_step(page):
    for start, button, end in ((31.9, 'inc', 32), (5.1, 'dec', 5)):
        page.evaluate(f"profiles.home={start};option='home';ui().dialStep=0.2")
        poll(page)
        page.locator('#target-' + button).click()
        page.wait_for_function(f'profiles.custom==={end}')
        expect(page.locator('#target-' + button)).to_be_disabled()


def test_a33_half_of_the_target_change_is_said(page):
    page.evaluate("""() => {
      const answer = fakeHass.callWS;
      fakeHass.callWS = async msg => {
        if (msg.operation !== 'manual_target') return answer(msg);
        requests.push(structuredClone(msg));
        profiles.custom = msg.value; pending = true;
        throw {code: 'unconfirmed', message: 'second half lost'};
      };
    }""")
    page.locator('#target-inc').click()
    expect(status(page)).to_contain_text('termostat onaylamadı')
    page.locator('#resync-here').click()
    expect(status(page).locator('.statusText')).to_have_text(
        'Özel profilinin sıcaklığı 22,1 °C oldu ama termostat bu profile geçmedi; hâlâ önceki hedefle çalışıyor. '
        'Geçmek için “Özel”i seçin.',
        timeout=8000,
    )
    assert commands(page) == ['manual_target']
    page.locator('#profile-custom').click()
    expect(status(page)).to_have_text('Cihaz değişikliği doğruladı.')


def test_a35_keyboard_choice_of_a_profile_keeps_the_focus(page):
    page.locator('#profile-sleep').focus()
    page.keyboard.press('Enter')
    expect(page.locator('#profile-sleep')).to_have_attribute('aria-checked', 'true')
    page.wait_for_function('!ui().busy')
    assert page.evaluate('ui().shadowRoot.activeElement?.id') == 'profile-sleep'
    page.keyboard.press('Enter')  # it is active already
    page.keyboard.press('Tab')
    assert page.evaluate('ui().shadowRoot.activeElement?.id') == 'profile-away'
    assert commands(page) == ['manual']


def test_a36_unknown_boiler_value_is_asked_first(page):
    with_flow(page, boiler_set=None, raise_to=51)
    card = page.locator('.flowAdvice')
    expect(card).not_to_contain_text('yetmiyor')
    expect(card).to_contain_text('Kombinizde ayarlı kalorifer suyu sıcaklığını girin')
    expect(page.locator('#boiler-raise')).to_have_count(0)
    page.locator('#boiler-inc').click()
    page.wait_for_function('services.length===1')
    expect(card).to_contain_text('yetmiyor')


@pytest.mark.parametrize(
    'heated, manual, told',
    [
        ({'reached': 4, 'missed': 0}, 52, 'Ev 48 °C ile ısınıyor, kombide bir şey değiştirmenize gerek yok.'),
        ({'reached': 1, 'missed': 2}, 52, '48 °C evi ısıtmaya yetmiyor, kombide 52 °C deneyin.'),
        ({'reached': 0, 'missed': 2}, 45, '48 °C evi ısıtmaya yetmiyor.'),
        ({'reached': 2, 'missed': 2}, 52, None),
        ({'reached': 0, 'missed': 0}, 52, None),
        (None, 52, None),
    ],
)
def test_a36_the_card_says_what_to_do_or_nothing(page, heated, manual, told):
    with_flow(page, heated=heated, adequacy=None, manual=manual)
    expect(page.locator('.flowAdvice')).to_contain_text('Sabit değer')
    if told:
        expect(page.locator('#boiler-verdict')).to_have_text(told)
    else:
        expect(page.locator('#boiler-verdict')).to_have_count(0)


def test_a36_what_is_measured_now_comes_first(page):
    with_flow(page, heated={'reached': 4, 'missed': 0})
    expect(page.locator('.flowAdvice')).to_contain_text('yetmiyor')
    expect(page.locator('#boiler-verdict')).to_have_count(0)


def test_a36_the_first_press_starts_at_the_recommended_value(page):
    with_flow(page, boiler_set=None)
    page.locator('#boiler-dec').click()
    page.wait_for_function('services.length===1')
    assert page.evaluate('services') == [52]


# ---- the program was changed in both places -------------------------------


def conflicting(page):
    """Slots 200 and 201 painted here; the thermostat changed 201 and 300 meanwhile."""
    paint(page, 200)
    paint(page, 201)
    page.evaluate("""() => {
      const week = [...rows.join('')]; week[201] = '5'; week[300] = '5';
      rows = Array.from({length: 7}, (_, d) => week.slice(d * 96, d * 96 + 96).join('')); rev = 'd'.repeat(64);
    }""")
    poll(page)


def test_a44_conflicting_slots_are_shown(page):
    conflicting(page)
    expect(page.locator('.cell.conflict')).to_have_count(1)
    expect(page.locator('[data-cell="201"]')).to_have_class('cell segment away changed conflict')
    expect(page.locator('[data-cell="201"]')).to_have_attribute(
        'aria-label', 'Çarşamba 02:15–02:30 · Dışarıda · termostatta: Özel'
    )
    expect(page.locator('#conflict')).to_contain_text('Çar 02:15–02:30')
    expect(page.locator('#conflict-mine')).to_have_text('Benimki kalsın')


@pytest.mark.parametrize(('button', 'code'), [('conflict-mine', '4'), ('conflict-device', '5')])
def test_a44_the_user_decides_which_one_stays(page, button, code):
    conflicting(page)
    page.locator('#' + button).click()
    expect(page.locator('.cell.conflict')).to_have_count(0)
    save(page)
    expect(status(page)).to_have_text('Program kaydedildi.')
    assert page.evaluate("[200,201,300].map(slot=>rows.join('')[slot])") == ['4', code, '5']


# ---- the timetable with the keyboard --------------------------------------


def focused_cell(page):
    return page.evaluate('Number(ui().shadowRoot.activeElement?.dataset.cell)')


def test_a46_keys_stay_inside_the_week_and_the_day(page):
    tab(page, 'program')
    for cell, key, wanted in (
        (30, 'ArrowUp', 30),
        (6 * 96 + 30, 'ArrowDown', 6 * 96 + 30),
        (130, 'End', 191),
        (130, 'Home', 96),
    ):
        page.locator(f'[data-cell="{cell}"]').focus()
        page.keyboard.press(key)
        assert focused_cell(page) == wanted


def test_a46_shift_and_arrows_select_a_block_and_painting_returns(page):
    tab(page, 'program')
    page.locator('[data-cell="10"]').focus()
    for key in ('ArrowRight', 'ArrowRight', 'ArrowDown'):
        page.keyboard.press('Shift+' + key)
    assert page.evaluate('[...ui().draft.chosen].sort((a,b)=>a-b)') == [10, 11, 12, 106, 107, 108]
    page.keyboard.press('Shift+ArrowLeft')  # smaller again
    assert page.evaluate('[...ui().draft.chosen].sort((a,b)=>a-b)') == [10, 11, 106, 107]
    page.locator('#paint-away').focus()
    page.keyboard.press('Enter')
    expect(page.locator('.cell.changed')).to_have_count(4)
    assert focused_cell(page) == 107


# ---- failures have their real reason --------------------------------------


READ_FAILURES = [
    (
        "Promise.reject({type:'result',success:false,error:{code:3,message:'Connection lost'}})",
        'Home Assistant bağlantısı koptu',
    ),
    (
        "Promise.reject({code:'not_found',message:'Cosa entry unavailable'})",
        'Bu cihaz şu anda Home Assistant’ta yüklü değil',
    ),
    ("Promise.resolve({available:true,rows:['x']})", 'Beklenmeyen bir yanıt geldi'),
    ("Promise.reject({code:'unknown_error',message:'secret-id-123'})", 'Güncel cihaz durumu alınamadı.'),
]


@pytest.mark.parametrize(('answer', 'message'), READ_FAILURES)
def test_e03_a_failed_read_says_why(page, answer, message):
    log = []
    page.on('console', lambda entry: log.append(entry.text))
    page.evaluate(f"""() => {{
      const get = fakeHass.callWS;
      fakeHass.callWS = msg => msg.type === 'cosa_termostat/program/get' ? {answer} : get(msg);
    }}""")
    for _ in range(3):  # single missed polls keep the last screen
        poll(page)
    assert message in page.get_by_role('alert').inner_text()
    for name in ('general', 'program'):
        tab(page, name)
        assert message in page.locator('main').inner_text()
    assert any('COSA Termostat' in line for line in log)
    assert not any(word in line for line in log for word in ('secret-id', 'fixture-entry', 'fixture-user'))


def test_e03_a_command_to_an_entry_that_is_not_loaded(page):
    page.evaluate("refuse='not_found'")
    page.locator('#profile-sleep').click()
    expect(status(page)).to_contain_text('Profil değişikliği gönderilmedi')
    expect(status(page)).to_contain_text('yüklü değil')


def test_e03_statistics_say_why_they_failed(page):
    page.evaluate("""() => {
      const get = fakeHass.callWS;
      fakeHass.callWS = msg => msg.type === 'cosa_termostat/statistics' ? (requests.push(msg), Promise.reject(3)) : get(msg);
    }""")
    tab(page, 'statistics')
    expect(page.locator('#tabpanel')).to_contain_text('Home Assistant bağlantısı koptu')
    asked = page.evaluate("sent('statistics').length")
    page.locator('#stats-retry').click()
    page.wait_for_function("asked=>sent('statistics').length>asked", arg=asked)


# ---- only what changed is drawn -------------------------------------------


def test_e10_a_poll_changes_only_what_is_different(page):
    tab(page, 'program')
    page.locator('#grid-day-0').click()  # the list beside the timetable shows another day than the one that changes
    page.locator('#quick-clear').click()
    page.evaluate("""() => {
      window.changes = 0;
      window.cells = [...ui().shadowRoot.querySelectorAll('[data-cell]')];
      new MutationObserver(list => { changes += list.length; })
        .observe(ui().shadowRoot, {childList: true, subtree: true, attributes: true, characterData: true});
    }""")
    poll(page)
    assert page.evaluate('changes') <= 2  # the time of the last reading
    page.evaluate("rows=rows.map((row,day)=>day===3?'4'+row.slice(1):row);rev='c'.repeat(64)")
    poll(page)
    assert page.evaluate('changes') < 20
    assert page.evaluate(
        'cells.length===672&&cells.every((cell,i)=>cell===ui().shadowRoot.querySelector(`[data-cell="${i}"]`))'
    )


# ---- the made-up history of the simulation --------------------------------


def test_f01_history_of_the_simulation_is_marked_as_an_example(page):
    statistics(page, {**DAY, 'simulation': True})
    expect(page.locator('#exampleNote')).to_have_text(
        'Örnek kayıtlar: simülasyonun geçmişi uydurmadır, gerçek ölçüm değildir.'
    )
    open_section(page, 'Kayıtları indir ya da sil')
    expect(page.locator('#stats-csv')).to_be_visible()
    expect(page.locator('#stats-clear')).to_have_count(0)
