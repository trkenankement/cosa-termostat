/* The home's heat report and the gas use; the method is described in docs/isi-karnesi.md. */
import { foldable, row } from './components.js';
import { h } from './dom.js';
import { dayIn } from './format.js';
import { glyph } from './icons.js';
import { SETTINGS } from './no-device.js';

/** An amount of gas in the unit in which it is entered on the Energy page. */
function amount(format, { unit, kind, per_kwh: perKwh, per_m3: perM3 }, kwh, m3) {
  const value = kind === 'volume' && Number.isFinite(m3) && Number.isFinite(perM3) ? m3 * perM3 : kwh * perKwh;
  return format.number(value, unit, Math.abs(value) >= 100 ? 0 : Math.abs(value) >= 1 ? 1 : 2);
}

function gasVolume(format, source, kwh, m3) {
  if (source.converted === false) return amount(format,source,kwh,m3);
  const volume=Number.isFinite(m3)?m3:Number.isFinite(source.factor)&&source.factor>0?kwh/source.factor:null;
  return Number.isFinite(volume)?format.number(volume,'m\u00b3',Math.abs(volume)>=100?0:Math.abs(volume)>=1?1:2):amount(format,source,kwh,m3);
}

// ---- how the home holds heat

export function homeReportCard(panel) {
  const { t: { report }, report: { answer, selected } } = panel;
  if (!answer?.available) return null;
  const cooling=selected?.cooling, warmingResult=selected?.warming, heatLoss=selected?.loss;
  return h('section.surface.folded',{id:'home-report'},
    foldable(panel,'selectedHome',report.heading,
      h('div.reportTiles',null,
        cooling?.available ? holding(panel,cooling) : tile('report-holding',report.coolingTitle,report.selectedUnavailable,report.selectedHoursMissing,null,true),
        warmingResult?.available ? warming(panel,warmingResult) : tile('report-warming',report.warmingTitle,report.selectedUnavailable,report.selectedWarmupsMissing,null,true),
        heatLoss?.available ? loss(panel,{loss:heatLoss,gas:answer.gas}) : tile('report-loss',report.loss,report.selectedUnavailable,report.selectedWeatherGasMissing,null,true))));
}

const tile = (id,name,value,note,secondary,missing) => h('div.reportMetric',{id},
  h('span.kpiLabel.small',null,glyph({'report-holding':'wind','report-warming':'flame','report-loss':'signal'}[id]),h('span',null,name)),value && h('b',{class:missing?'behaviorMissing':''},value),secondary && h('span.reportSecondary',null,secondary),
  note && h('span.small',null,note));

/** Seconds in steps of five minutes; an estimate is not known better than that. */
const roughly = seconds => Math.max(300, Math.round(seconds / 300) * 300);

function holding({ t: { report }, format }, { available, per_hour: perHour, outdoor, missing }) {
  if (!available) return tile('report-holding',report.coolingTitle,'—',missing?report.holdingMissing(missing):report.holdingUnclear);
  return tile('report-holding',report.coolingTitle,format.duration(roughly(3600/perHour)),report.coolingContext(format.celsius(outdoor,0)));
}

function warming({ t: { report }, format }, { available, minutes_per_degree:minutes,count,missing }) {
  if (!available) return tile('report-warming',report.warmingTitle,'—',report.warmingMissing(missing));
  return tile('report-warming',report.warmingTitle,format.duration(roughly(minutes*60)),report.warmingContext(count));
}

function loss({ t:{ report }, format }, { loss:{ available,kwh,cost_per_kwh:rate }, gas }) {
  if (!available) return tile('report-loss',report.loss,'—',gas.status==='ready'?report.lossUncovered:report.lossNoGas);
  const volume=gasVolume(format,gas,kwh)+report.dayUnitShort;
  const known=Number.isFinite(rate) && rate>0 && Number.isFinite(kwh);
  const cost=known?'≈ '+format.number(kwh*rate,gas.currency==='TRY'?'TL':gas.currency,1)+report.dayUnitShort:volume;
  return tile('report-loss',report.loss,cost,report.coldCostContext,known?volume:report.lossMoneyUnknown);
}

// ---- gas

function monthSpan(anchor,offset=0) {
  const stamp=new Date(anchor+'T00:00:00Z');
  if (!Number.isFinite(stamp.getTime())) return null;
  const year=stamp.getUTCFullYear(), month=stamp.getUTCMonth()+offset;
  const date=(y,m,d)=>new Date(Date.UTC(y,m,d)).toISOString().slice(0,10);
  return [date(year,month,1),date(year,month+1,0)];
}
const spanDays = span => (Date.parse(span[1])-Date.parse(span[0]))/86400000+1;
const validAmount=p=>p&&Number.isFinite(p.kwh)&&p.kwh>=0;
const nextDay = value=>new Date(Date.parse(value)+86400000).toISOString().slice(0,10);
function recordedInterval(periods,span) {
  if (span[0]>span[1]) return null;
  const rows=periods.filter(p=>validAmount(p)&&p.days===spanDays(p.span)&&p.days>0&&p.span[0]>=span[0]&&p.span[1]<=span[1]).sort((a,b)=>a.span[0].localeCompare(b.span[0]));
  if (!rows.length||rows[0].span[0]!==span[0]||rows.at(-1).span[1]!==span[1]||rows.some((p,i)=>i>0&&p.span[0]!==nextDay(rows[i-1].span[1]))) return null;
  const days=rows.reduce((n,p)=>n+p.days,0);
  const sum=key=>rows.every(p=>Number.isFinite(p[key]))?rows.reduce((n,p)=>n+p[key],0):null;
  return {span,days,kwh:sum('kwh'),m3:sum('m3'),cost:sum('cost'),outdoor:rows.every(p=>Number.isFinite(p.outdoor))?rows.reduce((n,p)=>n+p.outdoor*p.days,0)/days:null};
}
/** This month's gas up to its last record: readings and bills can arrive some days late. */
function monthSoFar(periods,first,through) {
  const ends=periods.filter(p=>validAmount(p)&&p.span[0]>=first&&p.span[1]<=through).map(p=>p.span[1]).sort();
  return ends.length?recordedInterval(periods,[first,ends.at(-1)]):null;
}
export function selectedRuns(panel) {
  const {start,end}=panel.stats.range;
  const zone=panel.format.zone;
  const local=stamp=>dayIn(zone,new Date(stamp*1000));
  return (panel.report.selected?.thermal?.runs??panel.report.answer?.thermal?.runs??[]).filter(run=>Number.isFinite(run.start)&&Number.isFinite(run.end)&&run.end>run.start&&local(run.start)>=start&&local(run.end)<=end).sort((a,b)=>b.end-a.end);
}

/** This month against the same month a year ago; last month only where the weather's part is known. */
export function gasCard(panel) {
  const { t: { gas }, report: { answer } } = panel;
  if (!answer?.available) return null;
  const { gas: source, month_comparison: found } = answer, words = gas.month;
  const card = (...body) => h('section.surface.folded', { id: 'gas' },
    foldable(panel, 'monthlyComparison', words.heading, h('div.smartGasCard', null, body)));
  if (source.status !== 'ready') return card(noGas(panel, source));
  if (!found?.available) {
    const text = found?.reason === 'early' ? words.early(found.days, found.needed)
      : { unit: gas.projection.reason.unit, last_year: words.noLastYear }[found?.reason] ?? words.missing;
    return card(h('p.small', null, text));
  }
  const { now, last_year: year, last_month: month } = found;
  return card(year ? againstLastYear(panel, now, year) : h('p.small', null, words.noLastYear),
    month && h('p.small.smartGasBasis', { id: 'gas-last-month' }, words.lastMonth + ' ', h('b', null, changeText(panel, month.total)),
      ' \u00b7 ', ...parts(panel, month)));
}

const isSame = change => Math.abs(change) < .005;

function changeText({ t: { gas: { month, use } }, format }, change) {
  return isSame(change) ? use.same : month[change < 0 ? 'less' : 'more'](format.share(Math.abs(change)));
}

const CLEAR = .05; // a smaller rest is within the error of the estimate: neither good nor bad, and worth no amount

/** The weather's part and what is left: only that one is good or bad. */
function parts({ t: { gas }, format, report: { answer } }, { weather, own, own_money: money }) {
  const isClear = Math.abs(own) >= CLEAR;
  const known = isClear && answer.gas.currency && Number.isFinite(money) && Math.abs(money) >= 1;
  return [
    gas.weather + ' ', h('b', null, format.change(weather)), ' \u00b7 ',
    gas.own + ' ', h('b', { class: !isClear ? '' : own < 0 ? 'gasFavourable' : 'gasUnfavourable' }, format.change(own)),
    known && ' (' + gas.month[money < 0 ? 'lessMoney' : 'moreMoney'](format.money(Math.abs(money), answer.gas.currency)) + ')',
  ];
}

function againstLastYear(panel, now, year) {
  const { t: { gas }, format, report: { answer: { gas: source } } } = panel, words = gas.month;
  const tile = (label, value, before, more) => h('div.forecastKpi.smartGasTile', null, h('span.small', null, label),
    h('b.statVal.big', null, value), before && h('span.small', null, words.lastYearValue(before), more && ' \u00b7 ' + more));
  const daily = ({ m3 }) => format.number(m3, 'm\u00b3' + gas.dailySuffix, 2);
  const cost = ({ cost: paid }) => source.currency && Number.isFinite(paid) ? format.money(paid, source.currency) + gas.dailySuffix : null;
  const price = cost(now) && cost(year) && year.cost > 0 ? now.cost / now.m3 / (year.cost / year.m3) - 1 : 0;
  const degrees = value => Number.isFinite(value) ? format.celsius(value) : null;
  return [
    h('div.smartGasHead', null, h('span.smartGasBadge', null, h('b', null, changeText(panel, year.total))),
      h('span.small', null, words.lastYear(format.date(year.span[0], { month: 'long' })))),
    h('p.small.smartGasBasis', null, words.basis(format.span(now.span), now.days)),
    h('div.forecastKpis.smartGasTiles.smartGasStrip', null,
      tile(words.gas, daily(now), daily(year)),
      tile(words.cost, cost(now) ?? '\u2014', cost(year), Math.abs(price) >= .01 && words.price(format.change(price))),
      tile(words.outdoor, degrees(now.outdoor) ?? '\u2014', degrees(year.outdoor)),
      tile(words.room, degrees(now.room) ?? '\u2014', degrees(year.room))),
    h('p.small.smartWeatherCaveat', null, Number.isFinite(year.weather) ? parts(panel, year) : words.noWeather),
  ];
}

export function gasProjection(panel) {
  const { answer }=panel.report;
  if (!answer?.available) return null;
  const {gas:source,gas_forecast:estimate,periods}=answer;
  if (source.status!=='ready') return null;
  const {t:{gas},format,stats}=panel,words=gas.projection;
  const today=stats.today(),monthly=monthSpan(today);
  const through=estimate?.through??new Date(Date.parse(today)-86400000).toISOString().slice(0,10);
  const record=monthSoFar(periods,monthly[0],through);
  const value=(kwh,m3)=>gasVolume(format,source,kwh,m3);
  const money=cost=>format.money(cost,source.currency);
  const range=(low,high)=>low+' \u2013 '+high;
  return h('section.surface.gasProjection',{id:'gas-projection'},
    h('h2',null,words.currentHeading),
    estimate&&h('p.small',null,format.span(estimate.month,true)),
    estimate?.available?h('div.forecastKpis',null,
      h('div.forecastKpi',null,h('span.small',null,words.monthCost),Number.isFinite(estimate.cost)?[h('div.statVal.big',null,money(estimate.cost)),h('span.small',null,range(money(estimate.low_cost),money(estimate.high_cost)))]:h('span.small',null,words.noCost)),
      h('div.forecastKpi',null,h('span.small',null,words.monthGas),h('div.statVal.big',{id:'gas-projection-value'},value(estimate.kwh)),h('span.small',null,range(value(estimate.low_kwh),value(estimate.high_kwh)))))
    : estimate&&[h('p.small',null,words.reason[estimate.reason]??words.reason.calibration),
      record&&row('flame',words.recorded,value(record.kwh,record.m3),format.span(record.span,true)),estimate.benchmark&&row('calendar',words.benchmark,value(estimate.benchmark.kwh,estimate.benchmark.m3),words.benchmarkNote(format.span(estimate.benchmark.span,true)))],
    gasSplit(panel,answer,record));
}

function gasSplit({t:{gas},format}, {gas:source,hot_water:hotWater}, period) {
  if (source.status!=='ready'||source.converted===false) return null;
  const base = hotWater?.kwh_per_day;
  if (!period || !Number.isFinite(base) || !Number.isFinite(period.days) || !(period.kwh > 0)) {
    return h('p.small', { id: 'gas-split' }, gas.splitUnavailable);
  }
  const water = Math.max(0, Math.min(period.kwh, base * period.days));
  const heat = period.kwh - water;
  const split = kwh => gasVolume(format, source, kwh, period.m3 == null ? null : period.m3 * kwh / period.kwh);
  // Allocate the actual recorded period's effective cost, not a guessed tariff.
  const costKnown = Number.isFinite(period.cost) && period.cost >= 0 && Number.isFinite(period.kwh) && period.kwh > 0;
  const cost = kwh => format.money(period.cost * kwh / period.kwh, source.currency);
  const tile = (label,key,kwh) => h('div.gasSplitValue',null,
    h('span.small',{class:key},label),
    h('b',null,'\u2248 '+(costKnown ? cost(kwh) : split(kwh))),
    costKnown ? h('span.small.gasSplitSecondary',null,'\u2248 '+split(kwh)) : h('span.small',null,gas.splitCostUnavailable));
  return h('div.gasSplit', { id: 'gas-split' },
    h('div.gasSplitHead', null, h('h3', null, gas.splitHeading), h('span.small', null, format.span(period.span, true))),
    h('div.gasShareBar', { role:'img','aria-label':gas.splitHeating+': '+split(heat)+'; '+gas.splitWater+': '+split(water) },
      h('span.gasHeatSegment',{style:'flex:'+heat}),h('span.gasWaterSegment',{style:'flex:'+water})),
    h('div.gasSplitValues', null,
      tile(gas.splitHeating,'gasHeatKey',heat),tile(gas.splitWater,'gasWaterKey',water)));

}

function noGas({ t: { gas } }, { status }) {
  if (status === 'off') return null;
  return h('div.gasHint', null,
    h('p.small', null, gas.status[status] ?? gas.status.error),
    status !== 'error' && h('a.button', { href: status === 'no_source' || status === 'empty' ? '/config/energy' : SETTINGS },
      status === 'no_source' || status === 'empty' ? gas.openEnergy : gas.openSettings));
}

export function cycleHistoryCard(panel) {
  const { answer } = panel.report;
  const { format, t: { report, unit } } = panel;
  const known = (value, age) => Number.isFinite(value) && Number.isFinite(age) && age >= 0 && age <= 300;
  const temperature = (value, age) => known(value, age) ? format.celsius(value) : '—';
  const interval = run => [format.dayTime(run.start), ' – ', format.dayTime(run.end, run.start)];
  const elapsed = run => (run.end - run.start) / 60;
  const duration = minutes => format.number(minutes, unit.minutes, 1);
  const change = value => Number.isFinite(value) ? (value >= 0.05 ? '+' : value <= -0.05 ? '−' : '') + format.celsius(Math.abs(value)) : '—';
  const rise = run => known(run.initial, run.initial_age) && known(run.final, run.final_age) ? run.final - run.initial : null;
  const empty = answer == null ? report.readingRuns : !answer.available ? report.unavailableRuns : report.selectedRunsMissing;
  const shown = selectedRuns(panel).slice(0,5);
  const longest = Math.max(1, ...shown.map(elapsed));
  const metric = (cls, title, value) => h('div.' + cls, null, h('span.small.runLabel', null, title), h('b', null, value));
  const recent = run => h('li.runItem', null,
    h('div.runWhen', null, h('span.small.runLabel', null, report.runWhen), h('b', null, interval(run)),
      !run.clean && h('span.small.runNote', null, report.runReasons[run.reason] ?? report.runReasons.unknown)),
    h('div.runDuration', null, h('span.small.runLabel', null, report.runDuration), h('b', null, duration(elapsed(run))),
      h('div.durationTrack', { role:'img', 'aria-label': report.runDuration + ': ' + duration(elapsed(run)) },
        h('span', { style:'width:' + 100 * elapsed(run) / longest + '%' }))),
    metric('runRoom', report.runRoom, [temperature(run.initial, run.initial_age), ' → ', temperature(run.final, run.final_age)]),
    metric('runDelta', report.runDelta, change(rise(run))));
  return h('section.surface.folded', { id: 'demand-runs' },
    foldable(panel, 'selectedRuns', report.selectedCyclesHeading,
    shown.length ? [
      h('p.small', null, report.selectedRecentRuns(shown.length)),
      h('div.runHeader', { 'aria-hidden': 'true' },
        [report.runWhen, report.runDuration, report.runRoom, report.runDelta].map(label => h('span.small', null, label))),
      h('ol.recentRuns', null, shown.map(recent)),
    ] : h('p.small', null, empty)));
}
