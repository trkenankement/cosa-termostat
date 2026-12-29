"""The heat report, the gas use and the dashboard card in a browser."""

import json

import pytest

pytest.importorskip('playwright', reason='needs playwright and Chromium (CI "browser" job)')
from playwright.sync_api import expect  # noqa: E402

import panel_page  # noqa: E402
import test_weekly_panel as base  # noqa: E402

REPORT = {
    'available': True,
    'simulation': False,
    'gas': {
        'status': 'ready',
        'name': 'Fatura',
        'unit': 'm³',
        'currency': 'TRY',
        'factor': 10.64,
        'per_kwh': 1 / 10.64,
        'converted': True,
    },
    'cooling': {'available': True, 'per_hour': 0.31, 'outdoor': 6.2, 'hours': 80, 'time_constant': 40},
    'warming': {'available': True, 'minutes_per_degree': 35.4, 'outdoor': 6, 'count': 12},
    'loss': {'available': True, 'kwh': 4.5, 'periods': 2},
    'hot_water': {'kwh_per_day': 6.384, 'source': 'summer'},
    'comparison': {
        'kind': 'gas',
        'first': ['2026-10-15', '2026-11-13'],
        'second': ['2026-11-14', '2026-12-13'],
        'total': -0.12,
        'weather': -0.08,
        'own': -0.04,
        'money': -61.2,
    },
    'periods': [
        {'span': ['2026-10-15', '2026-11-13'], 'm3': 90, 'kwh': 957.6, 'cost': 1500, 'days': 30, 'outdoor': None},
        {'span': ['2026-11-14', '2026-12-13'], 'm3': 79.2, 'kwh': 842.7, 'cost': 1320, 'days': 30, 'outdoor': 7.4},
    ],
    'forecast': {'start': 1798203600, 'warm': 1798209600, 'room': 18.5, 'target': 22},
}
ANSWER = """window.report=%s;
const withoutReport=fakeHass.callWS;
fakeHass.config={...fakeHass.config,time_zone:'Europe/Istanbul'};
fakeHass.callWS=async m=>{
  if(m.type==='cosa_termostat/home_report'){requests.push(structuredClone(m));if(report==='fails')throw {code:'unknown_error'};return structuredClone(report);}
  if(m.type==='cosa_termostat/statistics')return structuredClone(stats);
  return withoutReport(m);
};"""


def open_report(open_panel, language='tr', options=panel_page.DESKTOP, **changes):
    script = panel_page.FULL + ANSWER % json.dumps({**REPORT, **changes})
    page = open_panel(options, script, language)
    panel_page.tab(page, 'statistics')
    page.locator('#home-report').wait_for()
    return page


def test_the_same_month_of_two_years_shows_the_years(open_panel):
    spans = {'first': ['2026-12-01', '2026-12-31'], 'second': ['2027-12-01', '2027-12-31']}
    page = open_report(open_panel, comparison={**REPORT['comparison'], **spans})
    expect(page.locator('#gas')).to_contain_text('1 Ara – 31 Ara 2027, 1 Ara – 31 Ara 2026 dönemine göre')


def test_the_day_of_the_forecast_is_named_once(open_panel):
    page = open_panel(setup=panel_page.FULL + ANSWER % json.dumps(REPORT), now='2026-12-24T09:00:00Z')
    panel_page.tab(page, 'statistics')
    expect(page.locator('#report-forecast')).to_contain_text(
        'Programdaki 25 Ara 16:00 ısıtmasıyla ev yaklaşık 17:40 saatinde'
    )


def test_report_in_turkish(open_panel):
    page = open_report(open_panel)
    expect(page.locator('#report-holding')).to_contain_text('saatte 0,31 °C')
    expect(page.locator('#report-warming')).to_contain_text('1 °C için 35 dk')
    expect(page.locator('#report-loss')).to_contain_text('günde 0,42 m³')
    expect(page.locator('#report-forecast')).to_contain_text('16:00')
    expect(page.locator('#report-forecast')).to_contain_text('17:40')
    gas = page.locator('#gas')
    expect(page.locator('#gas-verdict')).to_have_text('%12 daha az gaz')
    expect(gas).to_contain_text('Kalan fark')
    expect(gas).to_contain_text('−%8')
    expect(gas).to_contain_text('−%4 · yaklaşık ₺61 tasarruf')
    gas.locator('summary').click()
    expect(page.locator('#gas-periods tbody tr')).to_have_count(2)
    expect(page.locator('#gas-periods tbody tr').first).to_contain_text('79,2 m³')
    expect(page.locator('#gas-periods tbody tr').first).to_contain_text('843 kWh')


def test_a_source_in_kwh_shows_kwh_first(open_panel):
    page = open_report(open_panel, 'en', gas={**REPORT['gas'], 'unit': 'kWh', 'per_kwh': 1})
    expect(page.locator('#report-loss')).to_contain_text('4.5 kWh a day')
    page.locator('#gas summary').click()
    expect(page.locator('#gas-periods tbody td').first).to_have_text('843 kWh79.2 m³')


def test_paired_source_shows_real_volume_instead_of_factor(open_panel):
    supply = {
        **REPORT['gas'],
        'kind': 'volume',
        'per_m3': 1,
        'companion': {'name': 'Energy record', 'status': 'measured'},
    }
    periods = [{**period, 'exact': True} for period in REPORT['periods']]
    periods[-1].update(m3=81.5, kwh=900)
    page = open_report(open_panel, gas=supply, periods=periods)
    page.locator('#gas summary').click()
    row = page.locator('#gas-periods tbody tr').first
    expect(row).to_contain_text('81,5 m³')
    expect(row).to_contain_text('900 kWh')
    expect(row).to_contain_text('İki kayıt')
    expect(page.locator('#gas')).to_contain_text('Energy record')


def test_any_other_unit_is_shown_as_it_is_entered(open_panel):
    page = open_report(open_panel, gas={**REPORT['gas'], 'unit': 'birim', 'per_kwh': 1, 'converted': False})
    expect(page.locator('#gas-verdict')).to_have_text('%12 daha az gaz')
    page.locator('#gas summary').click()
    expect(page.locator('#gas-periods tbody td').first).to_have_text('843 birim')
    expect(page.locator('#gas')).not_to_contain_text('m³')
    expect(page.locator('#gas-split')).to_have_count(0)


def test_missing_records_are_said_in_place_of_numbers(open_panel):
    page = open_report(
        open_panel,
        cooling={'available': False, 'missing': 5},
        warming={'available': False, 'missing': 3},
        loss={'available': False},
        gas={'status': 'no_source', 'factor': 10.64},
        comparison={'kind': 'none', 'missing_days': 4},
        periods=[],
        forecast=None,
    )
    expect(page.locator('#report-holding')).to_contain_text('5 saat daha')
    expect(page.locator('#report-warming')).to_contain_text('3 ısınma daha')
    expect(page.locator('#report-loss')).to_contain_text('gaz verisi gerekiyor')
    expect(page.locator('#report-forecast')).to_have_count(0)
    expect(page.locator('#gas')).to_contain_text('4 gün daha')
    expect(page.locator('#gas a')).to_have_attribute('href', '/config/energy')


def test_statistics_stay_when_the_report_fails(open_panel):
    script = panel_page.FULL + ANSWER % '"fails"'
    page = open_panel(setup=script)
    panel_page.tab(page, 'statistics')
    page.locator('.statHero').wait_for()
    page.wait_for_function("sent('home_report').length===1 && !ui().stats.isReading")
    expect(page.locator('#home-report')).to_have_count(0)
    expect(page.locator('#demand-runs')).to_contain_text('Çevrim kayıtları okunamadı')
    page.evaluate(f'report={json.dumps(REPORT)}')
    page.locator('#refresh').click()
    expect(page.locator('#home-report')).to_be_visible()


@pytest.mark.parametrize('theme', panel_page.THEME)
def test_nothing_is_wider_than_a_phone(open_panel, theme):
    script = panel_page.FULL + ANSWER % json.dumps(REPORT) + panel_page.THEME[theme]
    page = open_panel({**panel_page.PHONE, 'viewport': {'width': 320, 'height': 700}}, script)
    panel_page.tab(page, 'statistics')
    page.locator('#gas summary').click()
    assert page.evaluate('document.scrollingElement.scrollWidth') <= 320


# ---- the dashboard card ----

CARD = """
window.calls=[];window.admin=true;window.refuses=false;
const E='climate.cosa',B='button.start',C='button.stop';
window.day={available:true,today:'3'.repeat(26)+'2'.repeat(8)+'4'.repeat(34)+'2'.repeat(22)+'3'.repeat(6),
  profiles:{home:22,sleep:19,away:17,custom:23},profile:'away',next_change:{day:4,slot:68,profile:'home'},program:true,
  program_by_ha:false,ventilation_minutes:15,heat_today:7800};
window.attributes={friendly_name:'Salon',current_temperature:21.8,current_humidity:52.6,temperature:17,min_temp:5,max_temp:32,
  preset_mode:'schedule',hvac_action:'idle'};
window.climate='heat';
window.hass=()=>({language:LANGUAGE,config:{time_zone:'Europe/Istanbul'},themes:{darkMode:false},user:{is_admin:admin},
  entities:{[E]:{entity_id:E,device_id:'d',platform:'cosa_termostat'},[B]:{entity_id:B,device_id:'d',platform:'cosa_termostat',translation_key:'ventilation_start'},
    [C]:{entity_id:C,device_id:'d',platform:'cosa_termostat',translation_key:'ventilation_stop'}},
  states:{[E]:{state:climate,attributes:structuredClone(attributes)},[B]:{state:'unknown',attributes:{}},[C]:{state:'unavailable',attributes:{}}},
  callWS:async m=>{calls.push(m);if(!admin)throw {code:'unauthorized'};return structuredClone(day);},
  callService:async(...c)=>{calls.push(c);if(refuses)throw new Error('refused');}});
window.services=()=>calls.filter(Array.isArray);
window.update=()=>{card.hass=hass();};
"""
CARD_PAGE = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;font-family:Arial,sans-serif"><script>%s</script><script type="module">import './dashboard-card.js';
window.card=document.createElement('cosa-termostat-card');card.setConfig({entity:'climate.cosa',size:SIZE});card.hass=hass();
document.body.append(card);</script></body></html>"""


@pytest.fixture
def open_card(chromium):
    contexts, errors = [], []

    def open_page(size='large', setup='', language='tr', width=390):
        context = chromium.new_context(viewport={'width': width, 'height': 700})
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(4000)
        page.clock.install(time='2026-12-25T11:00:00Z')  # Friday, 14:00 in Istanbul
        page.on('pageerror', lambda error: errors.append(str(error)))
        script = f"const LANGUAGE='{language}',SIZE='{size}';{CARD}{setup}"
        base.serve(page, CARD_PAGE % script)
        page.goto(base.ORIGIN)
        page.locator('.cardBody').wait_for()
        return page

    yield open_page
    for context in contexts:
        context.close()
    assert errors == []


def test_card_shows_the_day(open_card):
    page = open_card()
    expect(page.locator('.dayBar i')).to_have_count(5)
    expect(page.locator('.planText')).to_have_text('Şimdi Dışarıda · sonraki: 17:00 Evde 22,0°')
    expect(page.locator('footer')).to_contain_text('Bugün 2 sa 10 dk ısıttı')
    expect(page.locator('#preset-schedule')).to_have_attribute('aria-pressed', 'true')
    bar, mark = page.locator('.dayBar').bounding_box(), page.locator('.nowMark').bounding_box()
    assert abs((mark['x'] - bar['x']) / bar['width'] - 14 / 24) < 0.01
    assert bar['width'] > 300


def test_several_taps_are_one_command(open_card):
    page = open_card()
    plus = page.locator('.step').last
    for _ in range(3):
        plus.click()
    expect(page.locator('.targetNow')).to_contain_text('18,5°')
    assert page.evaluate('services()') == []
    page.clock.run_for(1000)
    assert page.evaluate('services()') == [
        ['climate', 'set_temperature', {'entity_id': 'climate.cosa', 'temperature': 18.5}]
    ]
    expect(page.locator('.targetNow')).to_have_class('targetNow waiting')
    page.evaluate('attributes.temperature=18.5;update()')
    expect(page.locator('.targetNow')).to_have_class('targetNow')


def test_an_unconfirmed_target_is_not_kept_or_repeated(open_card):
    for setup in ('refuses=true;', ''):
        page = open_card(setup=setup)
        page.locator('.step').last.click()
        page.clock.run_for(17000)
        expect(page.locator('.targetNow')).to_contain_text('17,0°')
        assert len(page.evaluate('services()')) == 1


def test_presets_and_ventilation(open_card):
    page = open_card()
    page.locator('#preset-schedule').click()  # it runs already
    page.locator('#preset-home').click()
    page.locator('#ventilation').click()
    assert page.evaluate('services()') == [
        ['climate', 'set_preset_mode', {'entity_id': 'climate.cosa', 'preset_mode': 'home'}],
        ['button', 'press', {'entity_id': 'button.start'}],
    ]
    page.evaluate("attributes.preset_mode='ventilation';update()")
    expect(page.locator('#ventilation')).to_contain_text('bitir')
    expect(page.locator('.planText')).to_have_text('Havalandırma')
    expect(page.locator('#preset-schedule')).to_have_attribute('aria-pressed', 'false')
    expect(page.locator('.step').first).to_be_disabled()
    expect(page.locator('#preset-home')).to_be_disabled()


def test_card_without_administrator_rights(open_card):
    page = open_card(setup='admin=false;')
    expect(page.locator('.plan')).to_have_count(0)
    expect(page.locator('.roomValue')).to_contain_text('21,8')
    page.locator('#preset-away').click()
    assert page.evaluate('services()')[0][1] == 'set_preset_mode'


def test_a_choice_by_hand_and_no_connection(open_card):
    page = open_card(
        setup="attributes.preset_mode='home';Object.assign(day,{program:false,program_by_ha:true,profile:'home'});"
    )
    expect(page.locator('.planText')).to_have_text('Elle seçildi: Evde · 17:00 saatine kadar')
    expect(page.locator('#preset-home')).to_have_attribute('aria-pressed', 'true')
    page.evaluate("climate='unavailable';update()")
    expect(page.locator('.cardBody')).to_contain_text('Termostata ulaşılamıyor')


def test_small_card_fits_a_narrow_column(open_card):
    page = open_card('small', width=300, language='en')
    expect(page.locator('.lineText')).to_contain_text('21.8 °C · Salon')
    expect(page.locator('.lineText')).to_contain_text('next: 17:00 Home')
    assert page.evaluate('document.scrollingElement.scrollWidth') <= 300


# ---- the window that opens on a tap on the thermostat ----


@pytest.fixture
def open_window(open_card):
    def open_page(**options):
        page = open_card(**options)
        page.evaluate(
            "(()=>{card.remove();window.box=document.createElement('cosa-termostat-details');box.hass=hass();"
            'box.stateObj={entity_id:E};document.body.append(box);window.update=()=>{box.hass=hass();};calls.length=0;})()'
        )
        page.locator('.window').wait_for()
        return page

    return open_page


def test_window_has_the_dial_of_the_panel(open_window):
    page = open_window()
    expect(page.locator('.target')).to_have_text('17,0°')
    expect(page.locator('.roomNow')).to_contain_text('21,8 °C')
    expect(page.locator('.presets button')).to_have_count(5)
    expect(page.locator('.dayBar i')).to_have_count(5)
    expect(page.locator('.stateLine')).to_contain_text('Bugün 2 sa 10 dk ısıttı')
    page.locator('#target-dial').focus()
    page.keyboard.press('ArrowUp')
    page.keyboard.press('ArrowUp')
    expect(page.locator('.target')).to_have_text('18,0°')
    page.keyboard.press('Escape')
    expect(page.locator('.target')).to_have_text('17,0°')
    page.clock.run_for(1000)
    assert page.evaluate('services()') == []
    page.locator('.step').last.click()
    page.clock.run_for(1000)
    page.locator('#preset-custom').click()
    assert [(call[1], call[2].get('temperature')) for call in page.evaluate('services()')] == [
        ('set_temperature', 17.5),
        ('set_preset_mode', None),
    ]


def test_dragging_the_dial_sends_one_command(open_window):
    page = open_window()
    handle, ring = page.locator('.dialHandle').bounding_box(), page.locator('#target-dial').bounding_box()
    page.mouse.move(handle['x'] + 24, handle['y'] + 24)
    page.mouse.down()
    page.mouse.move(ring['x'] + ring['width'] / 2, ring['y'] + 20, steps=8)  # the top: half way from 5 to 32
    assert page.evaluate('services()') == []
    page.mouse.up()
    assert page.evaluate('services()') == [
        ['climate', 'set_temperature', {'entity_id': 'climate.cosa', 'temperature': 18.5}]
    ]


@pytest.mark.parametrize('admin', [True, False])
def test_window_fits_a_phone(open_window, admin):
    page = open_window(width=320, setup=f'admin={str(admin).lower()};')
    expect(page.locator('.openPanel')).to_have_count(int(admin))
    assert page.evaluate('document.scrollingElement.scrollWidth') <= 320


@pytest.mark.parametrize(
    ('end', 'shown'),
    [("'2026-12-25T11:12:59Z'", 'tahmini bitiş 14:12:59'), ("'2026-12-25T10:59:00Z'", None), ('null', None)],
)
def test_window_shows_only_a_current_end_of_ventilation(open_window, end, shown):
    page = open_window(setup=f"attributes.preset_mode='ventilation';day.ventilation_estimate={end};")
    expect(page.locator('.dayBar')).to_be_visible()  # the details were read
    if shown:
        expect(page.locator('#ventilation-end')).to_contain_text(shown)
    else:
        expect(page.locator('#ventilation-end')).to_have_count(0)


def test_window_during_ventilation(open_window):
    page = open_window(setup="attributes.preset_mode='ventilation';day.program=false;")
    expect(page.locator('.planText')).to_have_text('Havalandırma')
    expect(page.locator('.planText .dot')).to_have_count(0)
    expect(page.locator('.dialHandle')).to_have_count(0)
    expect(page.locator('.step').first).to_be_disabled()
    expect(page.locator('#ventilation')).to_contain_text('bitir')


def test_card_is_offered_and_opens_the_panel(open_card):
    page = open_card()
    offered = page.evaluate('customCards.map(c=>c.type)')
    assert offered == ['cosa-termostat-card']
    stub, form = page.evaluate(
        "(()=>{const c=customElements.get('cosa-termostat-card');return [c.getStubConfig(hass()),c.getConfigForm().schema.map(f=>f.name)]})()"
    )
    assert stub == {'entity': 'climate.cosa', 'size': 'large'} and form == ['entity', 'size']
    page.evaluate("window.moved=0;addEventListener('location-changed',()=>moved++)")
    page.locator('.plan').click()
    assert page.evaluate('[location.pathname,moved]') == ['/cosa-termostat', 1]


def test_timing_is_read_only_and_shows_filled_results(open_panel):
    thermal = {
        'accuracy': {
            'count': 12,
            'timeouts': 1,
            'interrupted': 2,
            'mae': 300,
            'fixed': 1200,
            'late': 0,
            'fixed_late': 3,
        },
        'runs': [
            {
                'start': 1798203600,
                'end': 1798207200,
                'initial': 20,
                'final': 22,
                'initial_age': 60,
                'final_age': 400,
                'target': 22,
                'clean': True,
                'readings': 8,
            }
        ],
        'complete': 1,
        'short': 0,
    }
    page = open_report(open_panel, thermal=thermal, forecast={**REPORT['forecast'], 'near': 4800})
    card = page.locator('#home-report')
    card.get_by_text('Ön ısıtma sürelerini karşılaştır', exact=True).click()
    expect(card.locator('#timing-suggestion')).to_contain_text('15:40')
    expect(card.locator('#timing-score')).to_contain_text('12 tamamlanmış')
    card.locator('#ready-after').select_option('90')
    expect(card.locator('#timing-suggestion')).to_contain_text('16:10')
    cycles = page.locator('#demand-runs')
    expect(cycles.locator('.recentRuns')).to_contain_text('8 sıcaklık bildirimi')
    cycles.get_by_text('Son 50 ısı talebi çevrimi', exact=True).click()
    expect(cycles.locator('details')).to_contain_text('8 sıcaklık bildirimi')


def test_english_timing_without_enough_history(open_panel):
    page = open_report(
        open_panel, 'en', thermal={'accuracy': {'count': 0, 'timeouts': 0, 'interrupted': 0}}, forecast=None
    )
    card = page.locator('#home-report')
    card.get_by_text('Compare warm-up times', exact=True).click()
    expect(card).to_contain_text('Keep your schedule')
    expect(card.locator('#timing-suggestion')).to_have_count(0)


@pytest.mark.parametrize('options', [panel_page.DESKTOP, panel_page.PHONE])
def test_recent_cycles_and_gas_split_are_visible_on_both_sizes(open_panel, options):
    run = {
        'start': 1798203600,
        'end': 1798207200,
        'initial': 20,
        'final': 22,
        'initial_age': 60,
        'final_age': 60,
        'target': 22,
        'clean': True,
        'readings': 8,
    }
    runs = [{**run, 'start': run['start'] - i * 7200, 'end': run['end'] - i * 7200} for i in range(8)]
    runs[1].update(end=runs[1]['start'] + 1800, initial_age=301, final_age=300)
    runs.insert(0, {**run, 'clean': False})
    page = open_report(open_panel, options=options, thermal={'runs': runs, 'complete': 8, 'short': 0})
    cycles = page.locator('#demand-runs')
    recent = cycles.locator('.recentRuns li')
    expect(recent).to_have_count(5)
    expect(recent.first.locator('.runDuration b')).to_have_text('60,0 dk')
    expect(recent.first.locator('.runRoom')).to_contain_text('20,0 °C → 22,0 °C')
    expect(recent.first.locator('.runTarget')).to_contain_text('22,0 °C')
    expect(recent.nth(1).locator('.runRoom')).to_contain_text('— → 22,0 °C')
    expect(recent.nth(1).locator('.runDuration b')).to_have_text('30,0 dk')
    bars = recent.locator('.durationTrack span')
    widths = bars.evaluate_all('(bars) => bars.map(bar => bar.getBoundingClientRect().width)')
    assert widths[0] > 0 and widths[1] == pytest.approx(widths[0] / 2, abs=1)
    expect(page.locator('.meanCycle')).to_have_text('Ortalama çevrim süresi · 52 dk')
    expect(cycles.locator('details')).not_to_have_attribute('open', '')
    cycles.locator('summary').click()
    expect(cycles.locator('details .body p')).to_have_count(11)
    split = page.locator('#gas-split')
    expect(split).to_contain_text('Isınma gazı (tahmini)')
    expect(split).to_contain_text('Sıcak su ve ocak (tahmini)')
    expect(split).to_contain_text('18,0 m³')
    expect(split).to_contain_text('61,2 m³')


@pytest.mark.parametrize('theme', panel_page.THEME)
def test_recent_cycle_across_midnight_and_missing_readings_on_small_phone(open_panel, theme):
    # The example runs from 23:50 to 00:20 in the HA time zone (UTC+3).
    run = {
        'start': 1797799800,
        'end': 1797801600,
        'initial': 19.5,
        'final': 21.5,
        'initial_age': None,
        'final_age': 360,
        'target': 22,
        'clean': True,
        'readings': 0,
    }
    report = {**REPORT, 'thermal': {'runs': [run], 'complete': 1, 'short': 0}}
    script = panel_page.FULL + ANSWER % json.dumps(report) + panel_page.THEME[theme]
    page = open_panel({**panel_page.PHONE, 'viewport': {'width': 320, 'height': 700}}, script, 'en')
    panel_page.tab(page, 'statistics')
    item = page.locator('.recentRuns li')
    expect(item.locator('.runWhen')).to_contain_text('23:50')
    expect(item.locator('.runWhen')).to_contain_text('00:20')
    expect(item.locator('.runDuration b')).to_have_text('30.0 min')
    expect(item.locator('.runRoom')).to_contain_text('— → —')
    expect(item.locator('.runWhen')).to_contain_text('0 temperature reports')
    assert page.evaluate('document.scrollingElement.scrollWidth') <= 320


def test_incomplete_cycles_remain_in_history_only(open_panel):
    partial = {'clean': False, 'start': 1798203600, 'end': 1798207200, 'target': 22, 'readings': 0}
    page = open_report(open_panel, thermal={'runs': [partial], 'complete': 0, 'short': 0})
    cycles = page.locator('#demand-runs')
    expect(cycles.locator('.recentRuns')).to_have_count(0)
    expect(cycles).to_contain_text('Henüz tamamlanmış çevrim kaydı yok.')
    cycles.locator('summary').click()
    expect(cycles.locator('details')).to_contain_text('Eksik veya değişen koşullar')


def test_gas_split_missing_baseline_is_not_reported_as_zero(open_panel):
    page = open_report(open_panel, hot_water={'source': None, 'kwh_per_day': None})
    expect(page.locator('#gas-split')).to_contain_text('yeterli kayıt yok')


@pytest.mark.parametrize('options', [panel_page.DESKTOP, panel_page.PHONE])
def test_projected_month_shows_measured_and_modelled_and_cost(open_panel, options):
    estimate = {
        'available': True,
        'month': ['2026-12-01', '2026-12-31'],
        'through': '2026-12-14',
        'kwh': 837,
        'low_kwh': 700,
        'high_kwh': 950,
        'measured_kwh': 378,
        'measured_days': 14,
        'modeled_days': 17,
        'method': 'degree_hours',
        'calibration_periods': 4,
        'r2': 0.9,
        'base_kwh_day': 5,
        'slope': 0.1,
        'recent_need': 220,
        'calibration': 1,
        'cost': 1674,
        'low_cost': 1400,
        'high_cost': 1900,
        'cost_per_kwh': 2,
        'cost_reference': ['2026-11-01', '2026-11-30'],
    }
    page = open_report(open_panel, options=options, gas_forecast=estimate)
    projection = page.locator('#gas-projection')
    expect(projection).to_contain_text('Ay sonu gaz ve maliyet tahmini')
    demand = page.locator('.statHero').bounding_box()
    gas = projection.bounding_box()
    if options == panel_page.DESKTOP:
        assert gas['x'] > demand['x'] and gas['y'] == pytest.approx(demand['y'], abs=1)
        assert gas['width'] == pytest.approx(demand['width'], abs=1)
    else:
        assert gas['y'] >= demand['y'] + demand['height']
        assert gas['x'] == pytest.approx(demand['x'], abs=1)
    assert page.locator('#gas').bounding_box()['y'] > gas['y']
    expect(projection).to_contain_text('78,7 m³')
    expect(projection).to_contain_text('35,5 m³')
    expect(projection).to_contain_text('17 gün')
    expect(projection.locator('.dayCoverage span')).to_have_count(2)
    expect(projection).to_contain_text('kesin fatura değildir')
    projection.locator('summary').click()
    expect(projection).to_contain_text('4 ayrı tamamlanmış tüketim')
    expect(projection).to_contain_text('Gelecek hava tahmini kullanılmaz')


def test_projection_without_weather_does_not_show_fake_values(open_panel):
    page = open_report(
        open_panel, gas_forecast={'available': False, 'month': ['2026-12-01', '2026-12-31'], 'reason': 'weather'}
    )
    expect(page.locator('#gas-projection')).to_contain_text('yeterli sıcaklık kaydı yok')
    expect(page.locator('#gas-projection-value')).to_have_count(0)


def test_prior_year_benchmark_is_not_a_weather_forecast(open_panel):
    page = open_report(
        open_panel,
        gas_forecast={
            'available': False,
            'month': ['2026-12-01', '2026-12-31'],
            'reason': 'weather',
            'benchmark': {'kwh': 930, 'span': ['2025-12-01', '2025-12-31']},
        },
    )
    projection = page.locator('#gas-projection')
    expect(projection).to_contain_text('Geçen yıl aynı ay (kayıtlı)')
    expect(projection).to_contain_text('hava koşullarına göre düzeltilmiş tahmin değildir', ignore_case=True)
    expect(page.locator('#gas-projection-value')).to_have_count(0)
