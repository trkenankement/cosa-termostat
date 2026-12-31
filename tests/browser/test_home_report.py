"""The heat report, the gas use and the dashboard card in a browser."""

import json

import pytest

pytest.importorskip('playwright', reason='needs playwright and Chromium (CI "browser" job)')
from playwright.sync_api import expect  # noqa: E402

import panel_page  # noqa: E402
import test_weekly_panel as base  # noqa: E402

# Fixed synthetic calendar dates keep month and selected-period checks independent of the test runner clock.
NOW = '2026-12-25T20:00:00Z'
FORECAST = {
    'available': True,
    'month': ['2026-12-01', '2026-12-31'],
    'through': '2026-12-24',
    'kwh': 837,
    'low_kwh': 700,
    'high_kwh': 950,
    'measured_kwh': 510.72,
    'measured_days': 24,
    'modeled_days': 7,
    'cost': 1674,
    'low_cost': 1400,
    'high_cost': 1900,
    'cost_per_kwh': 2,
    'method': 'degree_hours',
    'cost_reference': ['2026-11-01', '2026-11-30'],
}
REPORT = {
    'available': True,
    'simulation': False,
    'gas': {
        'status': 'ready',
        'name': 'Fatura',
        'unit': 'm\u00b3',
        'currency': 'TRY',
        'factor': 10.64,
        'per_kwh': 1 / 10.64,
        'converted': True,
    },
    'cooling': {'available': True, 'per_hour': 0.31, 'outdoor': 6.2, 'hours': 80, 'time_constant': 40},
    'warming': {'available': True, 'minutes_per_degree': 35.4, 'outdoor': 6, 'count': 12},
    'loss': {'available': True, 'kwh': 4.5, 'periods': 2, 'cost_per_kwh': 2},
    'hot_water': {'kwh_per_day': 6.384, 'source': 'summer'},
    'periods': [
        {'span': ['2026-09-01', '2026-09-30'], 'm3': 90, 'kwh': 957.6, 'cost': 1500, 'days': 30, 'outdoor': 10},
        {'span': ['2026-10-01', '2026-10-31'], 'm3': 93, 'kwh': 989.52, 'cost': 1550, 'days': 31, 'outdoor': 10},
        {'span': ['2026-11-01', '2026-11-30'], 'm3': 90, 'kwh': 957.6, 'cost': 1500, 'days': 30, 'outdoor': 10},
        {'span': ['2026-12-01', '2026-12-24'], 'm3': 48, 'kwh': 510.72, 'cost': 840, 'days': 24, 'outdoor': 8},
    ],
    'gas_forecast': FORECAST,
    'month_comparison': {
        'available': True,
        'now': {
            'span': ['2026-12-01', '2026-12-24'],
            'days': 24,
            'm3': 4.6,
            'kwh': 48.9,
            'cost': 64.4,
            'outdoor': 5.1,
            'room': 21.2,
        },
        'last_year': {
            'span': ['2025-12-01', '2025-12-31'],
            'days': 31,
            'm3': 5.0,
            'kwh': 53.2,
            'cost': 50,
            'outdoor': 6.9,
            'room': 22.4,
            'total': -0.08,
            'weather': 0.14,
            'own': -0.22,
            'own_money': -370,
        },
        'last_month': {
            'span': ['2026-11-01', '2026-11-30'],
            'days': 30,
            'm3': 3.33,
            'kwh': 35.4,
            'cost': 46.6,
            'outdoor': 9.8,
            'room': 21.3,
            'total': 0.38,
            'weather': 0.36,
            'own': 0.02,
            'own_money': 22,
        },
    },
}
ANSWER = """window.report=%s;
const withoutReport=fakeHass.callWS;
fakeHass.config={...fakeHass.config,time_zone:'Europe/Istanbul'};
fakeHass.callWS=async m=>{
  if(m.type==='cosa_termostat/home_report'){
    requests.push(structuredClone(m));if(report==='fails')throw {code:'unknown_error'};
    const out=structuredClone(report);
    const local=stamp=>new Date(stamp*1000).toLocaleDateString('sv-SE',{timeZone:'Europe/Istanbul'});
    const runs=(out.thermal?.runs??[]).filter(r=>local(r.start)>=m.start&&local(r.end)<=m.end);
    const thermal={...out.thermal,runs,complete:runs.filter(r=>r.clean).length,short:runs.filter(r=>r.clean&&r.end-r.start<300).length};
    out.selected={start:m.start,end:m.end,available:true,cooling:out.cooling,warming:out.warming,loss:out.loss,thermal};
    if(out.selectedByStart?.[m.start])Object.assign(out.selected,out.selectedByStart[m.start]);
    return out;
  }
  if(m.type==='cosa_termostat/statistics')return structuredClone(stats);
  if(m.type==='cosa_termostat/statistics/clear'){
    requests.push(structuredClone(m));report.thermal={runs:[]};
    return {cleared:true};
  }
  return withoutReport(m);
};"""


def open_report(open_panel, language='tr', options=panel_page.DESKTOP, now=NOW, **changes):
    script = panel_page.FULL + ANSWER % json.dumps({**REPORT, **changes})
    page = open_panel(options, script, language, now=now)
    panel_page.tab(page, 'statistics')
    page.locator('#home-report').wait_for()
    return page


def expand(page, card):
    section = page.locator(card)
    expect(section.locator('summary')).to_be_visible()
    section.locator('summary').click()
    return section


def compared(**changes):
    """The month comparison with some of its parts changed; None leaves a part out."""
    found = {**REPORT['month_comparison'], **changes}
    return {key: value for key, value in found.items() if value is not None}


@pytest.mark.parametrize('size', [panel_page.PHONE, panel_page.DESKTOP])
def test_this_month_is_compared_with_the_same_month_last_year(open_panel, size):
    page = open_report(open_panel, options=size)
    gas = expand(page, '#gas')
    for text in (
        'Bu ayın gazı',
        '%8 daha az gaz',
        'Geçen yılın aralık ayına göre',
        '24 gün',
        '4,60 m³/gün',
        'geçen yıl 5,00 m³/gün',
        'geçen yıl ₺50/gün · gaz fiyatı +%40',
        'geçen yıl 6,9 °C',
        'geçen yıl 22,4 °C',
        'Havanın etkisi +%14',
        'Hava dışı fark −%22 (bu ay yaklaşık ₺370 daha az)',
        'Önceki aya göre: %38 daha çok gaz · Havanın etkisi +%36 · Hava dışı fark +%2',
    ):
        expect(gas).to_contain_text(text)
    expect(gas.locator('.smartGasTile')).to_have_count(4)
    expect(gas.locator('.smartWeatherCaveat .gasFavourable')).to_have_text('−%22')
    # 2 % is within the error of the estimate: neither good nor bad, and no amount.
    expect(gas.locator('#gas-last-month')).not_to_contain_text('₺')
    expect(gas.locator('#gas-last-month .gasFavourable, #gas-last-month .gasUnfavourable')).to_have_count(0)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')


def test_a_comparison_says_what_it_does_not_know(open_panel):
    year = REPORT['month_comparison']['last_year']
    bare = {key: value for key, value in year.items() if key not in ('weather', 'own', 'own_money')}
    bare.update(outdoor=None, room=None, cost=None, total=0.001)
    page = open_report(open_panel, 'en', month_comparison=compared(last_year=bare, last_month=None))
    gas = expand(page, '#gas')
    expect(gas).to_contain_text('About the same gas use')
    expect(gas).to_contain_text('Compared with December last year')
    expect(gas).to_contain_text('The weather’s part is not known')
    expect(gas).not_to_contain_text('NaN')
    expect(gas.locator('#gas-last-month')).to_have_count(0)


def test_the_first_year_shows_only_the_month_before(open_panel):
    month = {**REPORT['month_comparison']['last_month'], 'weather': 0.28, 'own': 0.1, 'own_money': 110}
    page = open_report(open_panel, 'en', month_comparison=compared(last_year=None, last_month=month))
    gas = expand(page, '#gas')
    expect(gas).to_contain_text('The gas of the same month last year is not recorded.')
    expect(gas.locator('#gas-last-month')).to_contain_text('38% more gas')
    expect(gas.locator('#gas-last-month')).to_contain_text('110 more this month')
    expect(gas.locator('#gas-last-month .gasUnfavourable')).to_have_text('+10%')
    expect(gas.locator('.smartGasTile')).to_have_count(0)


@pytest.mark.parametrize(
    'reason, text',
    [
        ({'reason': 'early', 'days': 6, 'needed': 7}, 'Bu ayın 6 günü kayıtlı; 7 gün dolunca karşılaştırılır.'),
        ({'reason': 'missing'}, 'Karşılaştırma için yeterli kayıt yok.'),
        ({'reason': 'last_year'}, 'Geçen yılın aynı ayının gazı kayıtlı değil.'),
    ],
)
def test_a_month_without_a_comparison_says_why(open_panel, reason, text):
    page = open_report(open_panel, month_comparison={'available': False, **reason})
    gas = expand(page, '#gas')
    expect(gas).to_contain_text(text)
    expect(gas.locator('.smartGasTile')).to_have_count(0)


def test_gas_records_that_come_a_day_late_are_still_shown(open_panel):
    periods = [dict(period) for period in REPORT['periods']]
    periods[-1].update(span=['2026-12-01', '2026-12-23'], days=23, m3=46, kwh=489.44)
    forecast = {'available': False, 'month': ['2026-12-01', '2026-12-31'], 'through': '2026-12-24', 'reason': 'weather'}
    page = open_report(open_panel, 'en', periods=periods, gas_forecast=forecast)
    projection = page.locator('#gas-projection')
    expect(projection).to_contain_text('Recorded consumption this month')
    expect(projection).to_contain_text('46.0 m³')


def test_noncalendar_bills_are_not_allocated_to_months(open_panel):
    periods = [
        {'span': ['2026-10-15', '2026-11-13'], 'm3': 90, 'kwh': 957.6, 'cost': 1500, 'days': 30},
        {'span': ['2026-11-14', '2026-12-24'], 'm3': 79.2, 'kwh': 842.7, 'cost': 1320, 'days': 41},
    ]
    page = open_report(open_panel, 'en', periods=periods)
    expect(page.locator('#gas-split')).to_contain_text('Insufficient records')


def test_report_in_turkish(open_panel):
    page = open_report(open_panel)
    card = page.locator('#home-report')
    expect(card.locator('details')).not_to_have_attribute('open', '')
    expand(page, '#home-report')
    expect(card.locator('#report-holding')).to_contain_text('1 °C soğuma süresi3 sa 15 dk')
    expect(card.locator('#report-warming')).to_contain_text('1 °C ısınma süresi35 dk')
    expect(card.locator('#report-loss')).to_contain_text('9,0')
    expect(card.locator('#report-loss')).to_contain_text('0,42')
    expect(page.locator('#gas')).not_to_contain_text('Kalan fark')  # old rolling comparison
    expect(page.locator('#gas-projection')).to_contain_text('Bu ay gaz ve maliyet')


def test_a_source_in_kwh_shows_converted_volume_and_cost(open_panel):
    page = open_report(open_panel, 'en', gas={**REPORT['gas'], 'unit': 'kWh', 'per_kwh': 1})
    expand(page, '#home-report')
    expect(page.locator('#report-loss')).to_contain_text('9.0 TL/day')
    expect(page.locator('#report-loss')).to_contain_text('0.42 m\u00b3/day')
    expect(page.locator('#gas-projection-value')).to_have_text('78.7 m\u00b3')


def test_paired_source_shows_real_volume_instead_of_factor(open_panel):
    supply = {
        **REPORT['gas'],
        'kind': 'volume',
        'per_m3': 1,
        'companion': {'name': 'Energy record', 'status': 'measured'},
    }
    periods = [{**period, 'exact': True} for period in REPORT['periods']]
    periods[-1].update(m3=72, kwh=510.72)
    forecast = {**FORECAST, 'available': False, 'reason': 'weather'}
    page = open_report(open_panel, 'en', gas=supply, periods=periods, gas_forecast=forecast)
    expect(page.locator('#gas-projection')).to_contain_text('72.0 m\u00b3')


def test_other_units_do_not_imply_a_known_conversion(open_panel):
    page = open_report(
        open_panel,
        'en',
        gas={**REPORT['gas'], 'unit': 'unknown-unit', 'per_kwh': 1, 'converted': False},
        gas_forecast={'available': False, 'month': FORECAST['month'], 'reason': 'unit'},
        month_comparison={'available': False, 'reason': 'unit'},
    )
    gas = expand(page, '#gas')
    expect(gas.locator('.smartGasTile')).to_have_count(0)
    expect(page.locator('#gas-split')).to_have_count(0)
    expect(page.locator('#gas-projection-value')).to_have_count(0)


def test_missing_records_are_said_in_place_of_numbers(open_panel):
    page = open_report(
        open_panel,
        'en',
        cooling={'available': False, 'missing': 5},
        warming={'available': False, 'missing': 3},
        loss={'available': False},
        gas={'status': 'no_source', 'factor': 10.64},
        periods=[],
        gas_forecast=None,
    )
    expand(page, '#home-report')
    for metric in ('#report-holding', '#report-warming', '#report-loss'):
        expect(page.locator(metric)).to_contain_text('Insufficient data')
    gas = expand(page, '#gas')
    expect(gas.locator('a')).to_have_attribute('href', '/config/energy')
    expect(page.locator('#gas-projection')).to_have_count(0)


def test_statistics_stay_when_the_report_fails(open_panel):
    script = panel_page.FULL + ANSWER % '"fails"'
    page = open_panel(setup=script, now=NOW)
    panel_page.tab(page, 'statistics')
    page.locator('.statHero').wait_for()
    page.wait_for_function("sent('home_report').length===1 && !ui().stats.isReading")
    expect(page.locator('#home-report')).to_have_count(0)
    expect(page.locator('#demand-runs')).to_be_visible()
    page.evaluate(f'report={json.dumps(REPORT)}')
    page.locator('#refresh').click()
    expect(page.locator('#home-report')).to_be_visible()


def test_nothing_is_wider_than_a_phone(open_panel):
    script = panel_page.FULL + ANSWER % json.dumps(REPORT)
    page = open_panel({**panel_page.PHONE, 'viewport': {'width': 320, 'height': 700}}, script, now=NOW)
    panel_page.tab(page, 'statistics')
    for card in ('#home-report', '#heating-behavior', '#gas', '#demand-runs'):
        expand(page, card)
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


@pytest.mark.parametrize('size', ['large', 'small'])
def test_heating_switched_off_on_the_thermostat(open_card, size):
    page = open_card(
        size,
        setup="climate='off';attributes.preset_mode=null;attributes.temperature=null;day.program=false;day.profile=null;",
    )
    expect(page.locator('ha-card')).to_contain_text('Isıtma kapalı')
    expect(page.locator('.step:enabled')).to_have_count(0)
    if size == 'large':
        expect(page.locator('[aria-pressed=true]')).to_have_count(0)
        page.locator('#preset-home').click()
        assert page.evaluate('services()')[0][:2] == ['climate', 'set_preset_mode']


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
    [("'2026-12-25T11:12:59Z'", 'tahmini bitiş 14:12:59'), ("'2026-12-25T10:59:00Z'", None)],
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


def test_selected_report_changes_and_forecast_does_not(open_panel):
    page = open_report(
        open_panel,
        'en',
        selectedByStart={
            '2026-12-01': {
                'cooling': {'available': True, 'per_hour': 0.52, 'outdoor': 5, 'hours': 40},
                'warming': {'available': False},
                'loss': {'available': False},
                'thermal': {'runs': [], 'complete': 0, 'short': 0},
            }
        },
        accuracy={'count': 12, 'mae': 300},
    )
    card = expand(page, '#home-report')
    behavior = expand(page, '#heating-behavior')
    expect(card.locator('#report-holding')).to_contain_text('3 h 15 min')
    expect(behavior).to_contain_text('5.0 min')
    projection = page.locator('#gas-projection')
    before = projection.inner_text()
    page.locator('#stats-30').click()
    expect(card.locator('#report-holding')).to_contain_text('1 h 55 min')
    expect(card.locator('#report-warming')).to_contain_text('Insufficient data')
    expect(behavior).to_contain_text('5.0 min')  # of 90 days, whatever period is shown
    assert projection.inner_text() == before
    assert page.evaluate("sent('home_report').at(-1).start") == '2026-12-01'
    assert page.evaluate("sent('home_report').at(-1).end") == '2026-12-25'


def test_recent_cycles_and_gas_split_are_visible(open_panel):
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
    page = open_report(open_panel, 'en', options=panel_page.PHONE, thermal={'runs': runs, 'complete': 8, 'short': 0})
    cycles = page.locator('#demand-runs')
    expect(cycles.locator('details')).not_to_have_attribute('open', '')
    expand(page, '#demand-runs')
    recent = cycles.locator('.recentRuns li')
    expect(recent).to_have_count(5)
    expect(recent.first.locator('.runDuration b')).to_have_text('60.0 min')
    expect(recent.first.locator('.runRoom')).to_contain_text('20.0 \u00b0C')
    expect(recent.nth(1).locator('.runRoom')).to_contain_text('\u2014')
    expect(recent.nth(1).locator('.runDuration b')).to_have_text('30.0 min')
    bars = recent.locator('.durationTrack span')
    widths = bars.evaluate_all('(bars) => bars.map(bar => bar.getBoundingClientRect().width)')
    assert widths[0] > 0 and widths[1] == pytest.approx(widths[0] / 2, abs=1)
    split = page.locator('#gas-split')
    expect(split).to_contain_text('Heating gas')
    expect(split).to_contain_text('Hot water and cooking')
    expect(split).to_contain_text('14.4 m\u00b3')
    expect(split).to_contain_text('33.6 m\u00b3')


def test_deleted_records_leave_the_report_at_once(open_panel):
    run = {'start': 1798203600, 'end': 1798207200, 'initial': 20, 'final': 22, 'target': 22, 'clean': True}
    page = open_report(open_panel, thermal={'runs': [run], 'complete': 1, 'short': 0})
    expand(page, '#demand-runs')
    cycles = page.locator('#demand-runs .recentRuns li')
    expect(cycles).to_have_count(1)
    page.locator('summary', has_text='Kay\u0131tlar\u0131 indir ya da sil').click()
    page.locator('#stats-clear').click()
    page.locator('#dialog-ok').click()
    expect(page.locator('#panelStatus')).to_have_text('Kayıtlar silindi.')
    expect(cycles).to_have_count(0)  # not after the ten minutes of a report that is still fresh
    assert page.evaluate("sent('statistics/clear').length") == 1


def test_recent_cycle_across_midnight_and_missing_readings_on_small_phone(open_panel):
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
    script = panel_page.FULL + ANSWER % json.dumps(report)
    page = open_panel(
        {**panel_page.PHONE, 'viewport': {'width': 320, 'height': 700}}, script, 'en', now='2026-12-21T11:00:00Z'
    )
    panel_page.tab(page, 'statistics')
    expand(page, '#demand-runs')
    item = page.locator('.recentRuns li')
    expect(item).to_have_count(0)  # A cycle crossing the selected week boundary is excluded.
    page.locator('#stats-period').select_option('30')
    expect(item).to_have_count(1)  # It belongs to the selected calendar month.
    expect(item.locator('.runWhen')).to_contain_text('23:50')
    expect(item.locator('.runWhen')).to_contain_text('00:20')
    expect(item.locator('.runDuration b')).to_have_text('30.0 min')
    expect(item.locator('.runRoom')).to_contain_text('\u2014')
    assert page.evaluate('document.scrollingElement.scrollWidth') <= 320, page.evaluate(
        """[...ui().shadowRoot.querySelectorAll('*')].map(e=>({c:e.className?.baseVal??e.className,r:e.getBoundingClientRect().right,w:e.getBoundingClientRect().width})).filter(e=>e.r>320).slice(0,20)"""
    )


def test_incomplete_cycles_are_listed_with_the_reason_but_not_averaged(open_panel):
    base = {'initial': 20, 'final': 21, 'initial_age': 1, 'final_age': 1, 'target': 22, 'readings': 5}
    end = 1798207200
    runs = [
        {**base, 'start': end - i * 7200 - minutes * 60, 'end': end - i * 7200, 'clean': reason == '', 'reason': reason}
        for i, (minutes, reason) in enumerate([(100, None), (90, 'gap'), (80, 'start'), (40, 'changed'), (20, '')])
    ]
    page = open_report(open_panel, options=panel_page.PHONE, thermal={'runs': runs, 'complete': 1, 'short': 0})
    cycles = expand(page, '#demand-runs')
    expect(cycles.locator('.recentRuns li')).to_have_count(5)
    expect(cycles.locator('.runNote')).to_have_text(
        ['Kaydı eksik', 'Kayıt kesildi, süre yaklaşık', 'Başlangıcı görülmedi', 'Hedef ya da mod değişti']
    )
    expect(cycles).to_contain_text('Son 5 çevrim')
    behavior = expand(page, '#heating-behavior')
    expect(behavior.locator('.behaviorMetric').first).to_have_text(
        'Kısa çevrimYok5 dakikadan kısa · 1 tam çevrim içinde'
    )
    assert page.evaluate('document.scrollingElement.scrollWidth') <= page.viewport_size['width']


def test_the_program_tells_when_the_home_will_be_warm(open_panel):
    rise = 1798203600  # 25 December, 16:00 in Istanbul
    report = {**REPORT, 'forecast': {'start': rise, 'warm': rise + 7140, 'room': 21, 'target': 22, 'near': 5700}}
    page = open_panel(panel_page.PHONE, panel_page.FULL + ANSWER % json.dumps(report), now='2026-12-25T09:00:00Z')
    panel_page.tab(page, 'program')
    line = page.locator('#warm-forecast')
    expect(line).to_have_text(
        '16:00 başlangıcında oda 18:00 civarında 22,0 °C olur. O saatte sıcak olması için başlangıcı 14:00 civarına alın.'
    )
    page.evaluate("ui().draft.selectDays([0]);ui().draft.paint('away')")
    expect(line).to_have_count(0)  # it is about the saved program
    page.evaluate('ui().draft.reset();ui().render()')
    expect(line).to_have_count(1)
    page.evaluate('report=>{ui().report.answer={...ui().report.answer,forecast:null};ui().render()}')
    expect(line).to_have_count(0)


def test_the_warm_time_follows_the_saved_program(open_panel):
    rise = 1798203600
    report = {**REPORT, 'forecast': {'start': rise, 'warm': rise + 7140, 'room': 21, 'target': 22, 'near': 5700}}
    page = open_panel(panel_page.PHONE, panel_page.FULL + ANSWER % json.dumps(report), now='2026-12-25T09:00:00Z')
    panel_page.tab(page, 'program')
    line = page.locator('#warm-forecast')
    expect(line).to_contain_text('16:00')
    asked = page.evaluate("sent('home_report').length")
    page.evaluate('ui().poll()')
    page.evaluate('ui().poll()')
    assert page.evaluate("sent('home_report').length") == asked  # nothing changed
    # The program was saved: the old hour goes at once, the new one comes with the next reading.
    page.evaluate(
        """()=>{report.forecast={...report.forecast,start:report.forecast.start+7200,warm:report.forecast.warm+7200};
        ui().view={...ui().view,profiles:{...ui().view.profiles,home:21.5}};ui().report.isForecastOld=()=>false;ui().render()}"""
    )
    expect(line).to_have_count(0)
    page.evaluate('delete ui().report.isForecastOld')
    page.evaluate("ui().view={...ui().view,profiles:{...ui().view.profiles,home:21.5}};ui().go('program')")
    page.wait_for_function(f"sent('home_report').length>{asked}")


def test_out_of_range_cycles_are_not_counted(open_panel):
    partial = {'clean': False, 'start': 1798203600, 'end': 1798203600, 'target': 22, 'readings': 0}
    outside = {**partial, 'clean': True, 'start': 1798203600 - 40 * 86400, 'end': 1798207200 - 40 * 86400}
    page = open_report(open_panel, 'en', thermal={'runs': [partial, outside], 'complete': 1, 'short': 0})
    cycles = expand(page, '#demand-runs')
    expect(cycles.locator('.recentRuns')).to_have_count(0)
    expect(cycles).to_contain_text('No finished cycle recorded in selected period')


def test_gas_split_missing_baseline_is_not_reported_as_zero(open_panel):
    page = open_report(open_panel, 'en', hot_water={'source': None, 'kwh_per_day': None})
    expect(page.locator('#gas-split')).to_contain_text('Insufficient records')


@pytest.mark.parametrize('options', [panel_page.DESKTOP, panel_page.PHONE])
def test_projected_month_has_two_primary_tiles_and_stays_current(open_panel, options):
    page = open_report(open_panel, 'en', options=options)
    projection = page.locator('#gas-projection')
    expect(projection).to_contain_text('Gas and cost this month')
    expect(projection.locator('.forecastKpis > .forecastKpi')).to_have_count(2)
    expect(projection.locator('#gas-projection-value')).to_have_text('78.7 m\u00b3')
    expect(projection).to_contain_text('1,674')
    demand = page.locator('.statHero').bounding_box()
    gas = projection.bounding_box()
    assert gas['y'] >= demand['y'] + demand['height']
    assert gas['x'] == pytest.approx(demand['x'], abs=1)
    assert page.locator('#gas').bounding_box()['y'] > gas['y']
    if options == panel_page.DESKTOP:
        efficiency = page.locator('#stats-efficiency').bounding_box()
        assert gas['y'] == pytest.approx(efficiency['y'], abs=1)
        assert gas['x'] < efficiency['x']
    assert projection.locator('.dayCoverage').count() == 0


def test_projection_without_weather_does_not_show_fake_values(open_panel):
    page = open_report(
        open_panel, gas_forecast={'available': False, 'month': ['2026-12-01', '2026-12-31'], 'reason': 'weather'}
    )
    expect(page.locator('#gas-projection')).to_contain_text('yeterli s\u0131cakl\u0131k kayd\u0131 yok')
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
    expect(projection).to_contain_text('Geçen yıl aynı ay1 Ara')
    expect(projection).to_contain_text('Hava farkı hesaba katılmadı.')
    expect(projection.locator('#gas-projection-value')).to_have_count(0)
