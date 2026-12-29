/* The home's heat report and the gas use; the method is described in docs/isi-karnesi.md. */
import { choice, foldable, row } from './components.js';
import { h } from './dom.js';
import { SETTINGS } from './no-device.js';

const HARDLY = 0.01; // a change of less than 1 % says nothing

/** An amount of gas in the unit in which it is entered on the Energy page. */
function amount(format, { unit, kind, per_kwh: perKwh, per_m3: perM3 }, kwh, m3) {
  const value = kind === 'volume' && Number.isFinite(m3) && Number.isFinite(perM3) ? m3 * perM3 : kwh * perKwh;
  return format.number(value, unit, Math.abs(value) >= 100 ? 0 : Math.abs(value) >= 1 ? 1 : 2);
}

// ---- how the home holds heat

export function homeReportCard(panel) {
  const { t: { report }, report: { answer } } = panel;
  if (!answer?.available) return null; // the statistics above already say what is wrong
  return h('section.surface', { id: 'home-report' },
    h('h2', null, report.heading),
    h('div.reportTiles', null, holding(panel, answer.cooling), warming(panel, answer.warming), loss(panel, answer)),
    forecast(panel, answer.forecast),
    timing(panel, answer),
    answer.thermal?.paused && h('p.small', null, report.paused),
    foldable(panel, 'report', report.how, h('p.small', null, report.method)));
}

const tile = (id, name, value, note) => h('div.fact', { id },
  h('span.muted', null, name), value && h('b', null, value), h('p.small', null, note));

function holding({ t: { report }, format }, { available, per_hour: perHour, outdoor, missing }) {
  if (!available) return tile('report-holding', report.holding, '', missing ? report.holdingMissing(missing) : report.holdingUnclear);
  return tile('report-holding', report.holding, report.perHour(format.celsius(perHour, 2)), report.holdingNote(format.celsius(outdoor, 0)));
}

function warming({ t: { report, unit }, format }, { available, minutes_per_degree: minutes, count, missing }) {
  if (!available) return tile('report-warming', report.warming, '', report.warmingMissing(missing));
  return tile('report-warming', report.warming, report.perDegree(minutes < 90 ? format.number(minutes, unit.minutes, 0) : format.duration(minutes * 60)), report.warmingNote(count));
}

function loss({ t: { report }, format }, { loss: { available, kwh }, gas, hot_water: hotWater }) {
  if (!available) return tile('report-loss', report.loss, '', gas.status === 'ready' ? report.lossUncovered : report.lossNoGas);
  return tile('report-loss', report.loss, report.perDay(amount(format, gas, kwh)), hotWater.source ? report.lossNote : report.lossWithWater);
}

function forecast({ t: { report }, format }, expected) {
  if (!expected) return null;
  return h('p.forecast', { id: 'report-forecast' },
    report.forecast(format.dayTime(expected.start), format.dayTime(expected.warm, expected.start), format.celsius(expected.target)),
    ' ', h('span.small', null, report.forecastNote));
}

// ---- gas

export function gasCard(panel) {
  const { t: { gas }, report: { answer } } = panel;
  if (!answer?.available) return null;
  const { periods, comparison } = answer;
  return h('section.surface.gasCard', { id: 'gas' },
    h('h2', null, comparison?.kind === 'time' ? gas.headingTime : gas.heading),
    comparisonPart(panel, answer),
    gasSplit(panel, answer),
    periods.length > 0 ? periodTable(panel, answer) : noGas(panel, answer.gas));
}

function comparisonPart({ t: { gas }, format }, { comparison, gas: source, hot_water: hotWater }) {
  if (!comparison) return null;
  if (comparison.kind === 'none') {
    return h('p.small', null, comparison.missing_days ? gas.moreDays(comparison.missing_days) : gas.nextMonth);
  }
  const { total, weather, own, money, first, second } = comparison;
  const words = comparison.kind === 'time' ? gas.time : gas.use;
  const share = format.percent(Math.round(Math.abs(total) * 100));
  const verdict = Math.abs(total) < HARDLY ? words.same : words[total < 0 ? 'less' : 'more'](share);
  const hasWeather = Number.isFinite(weather);
  const isYears = first[1].slice(0, 4) !== second[1].slice(0, 4);
  const ownText = format.change(own)
    + (Number.isFinite(money) && Math.abs(own) >= HARDLY ? ` · ${gas[money < 0 ? 'saved' : 'spent'](format.money(Math.abs(money), source.currency))}` : '');
  return [
    h('div.statVal.big', { id: 'gas-verdict' }, verdict),
    h('p.muted', null, gas.compared(format.span(second, isYears), format.span(first, isYears))),
    hasWeather
      ? [row('wind', gas.weather, format.change(weather)), row('home', gas.own, ownText, gas.ownNote)]
      : h('p.small', null, gas.noWeather),
    hasWeather && comparison.kind === 'gas' && h('p.small', null, waterNote(gas, format, source, hotWater)),
  ];
}

export function gasProjection(panel) {
  const { answer } = panel.report;
  if (!answer?.available) return null;
  const { gas: source, gas_forecast: estimate } = answer;
  if (!estimate || source.status !== 'ready') return null;
  const { t: { gas }, format } = panel;
  const words = gas.projection;
  const value = (kwh, m3) => amount(format, source, kwh, m3);
  const money = cost => format.money(cost, source.currency);
  return h('section.surface.gasProjection', { id: 'gas-projection' },
    h('h2', null, words.heading),
    h('p.small', null, format.span(estimate.month, true)),
    estimate.available ? [
      h('div.statVal.big', { id: 'gas-projection-value' }, value(estimate.kwh)),
      h('p.small', null, words.range(value(estimate.low_kwh), value(estimate.high_kwh))),
      h('div.dayCoverage', { 'aria-hidden': 'true' },
        h('span', { style: 'flex:' + estimate.measured_days }),
        h('span', { style: 'flex:' + estimate.modeled_days })),
      h('p.small', null, words.dayLegend),
      row('info', words.recorded,
        Number.isFinite(estimate.measured_kwh) ? value(estimate.measured_kwh, estimate.measured_m3) : words.noRecorded,
        words.recordedNote(estimate.measured_days, format.fullDate(estimate.through))),
      row('info', words.modeled, words.days(estimate.modeled_days)),
      Number.isFinite(estimate.cost) ? [
        row('info', words.cost, money(estimate.cost), words.range(money(estimate.low_cost), money(estimate.high_cost))),
        h('p.small', null, words.costBasis(format.number(estimate.cost_per_kwh, source.currency + '/kWh', 4), format.span(estimate.cost_reference, true))),
      ] : h('p.small', null, words.noCost),
      foldable(panel, 'gasProjection', words.method,
        estimate.method === 'degree_hours'
          ? h('p.small', null, words.regression(estimate.calibration_periods, format.number(estimate.r2, '', 2),
            format.number(estimate.base_kwh_day, 'kWh', 2), format.number(estimate.slope, 'kWh/(K·h)', 4),
            format.number(estimate.recent_need, 'K·h', 1), format.number(estimate.calibration, '', 3)))
          : h('p.small', null, words.seasonal(format.span(estimate.reference, true), value(estimate.reference_kwh_day))),
        h('p.small', null, words.limit)),
    ] : [
      h('p.small', null, words.reason[estimate.reason] ?? words.reason.calibration),
      estimate.benchmark && row('calendar', words.benchmark, value(estimate.benchmark.kwh, estimate.benchmark.m3),
        words.benchmarkNote(format.span(estimate.benchmark.span, true))),
    ]);
}

function gasSplit({ t: { gas }, format }, { periods, gas: source, hot_water: hotWater }) {
  if (source.status !== 'ready' || source.converted === false) return null;
  const period = periods.at(-1);
  const base = hotWater?.kwh_per_day;
  if (!period || !Number.isFinite(base) || !Number.isFinite(period.days) || !(period.kwh > 0)) {
    return h('p.small', { id: 'gas-split' }, gas.splitUnavailable);
  }
  const water = Math.max(0, Math.min(period.kwh, base * period.days));
  const heat = period.kwh - water;
  const split = kwh => amount(format, source, kwh, period.m3 == null ? null : period.m3 * kwh / period.kwh);
  return h('div.gasSplit', { id: 'gas-split' },
    h('h3', null, gas.splitHeading),
    h('p.small', null, format.span(period.span, true)),
    row('flame', gas.splitHeating, split(heat)),
    row('info', gas.splitWater, split(water)),
    h('p.small', null, waterNote(gas, format, source, hotWater), ' ', gas.splitNote));
}

function waterNote(gas, format, source, { kwh_per_day: perDay, source: known }) {
  return known ? gas.water[known](amount(format, source, perDay)) : gas.water.unknown;
}

function periodTable(panel, { periods, gas: source }) {
  const { t: { gas }, format } = panel;
  const hasCost = periods.some(period => Number.isFinite(period.cost));
  const other = ({ m3, kwh }) => (source.kind === 'energy' || source.unit === 'kWh') ? format.number(m3, 'm³') : format.number(kwh, 'kWh', 0);
  return foldable(panel, 'gas', gas.periods(periods.length),
    h('table', { id: 'gas-periods' },
      h('thead', null, h('tr', null,
        [gas.table.period, gas.table.gas, hasCost && gas.table.cost, gas.table.outdoor].filter(Boolean).map(name => h('th', { scope: 'col' }, name)))),
      h('tbody', null, [...periods].reverse().map(period => {
        return h('tr', { key: period.span[0] },
          h('th', { scope: 'row' }, format.span(period.span), h('span.small.partly', null, period.span[1].slice(0, 4))),
          h('td', null, amount(format, source, period.kwh, period.m3), source.converted && h('span.small.partly', null, other(period)),
            source.companion && h('span.small.partly', null, period.exact ? gas.measured : gas.estimated)),
          hasCost && h('td', null, format.money(period.cost, source.currency)),
          h('td', null, format.celsius(period.outdoor)));
      }))),
    h('p.small', null, source.companion
      ? gas[`companion_${source.companion.status}`](source.name, source.companion.name, format.number(source.factor, 'kWh', 2))
      : source.converted
      ? gas.source(source.name || gas.example, format.number(source.factor, 'kWh', 2))
      : gas.sourceOnly(source.name)));
}

function noGas({ t: { gas } }, { status }) {
  if (status === 'off') return null;
  return h('div.gasHint', null,
    h('p.small', null, gas.status[status] ?? gas.status.error),
    status !== 'error' && h('a.button', { href: status === 'no_source' || status === 'empty' ? '/config/energy' : SETTINGS },
      status === 'no_source' || status === 'empty' ? gas.openEnergy : gas.openSettings));
}

function timing(panel, answer) {
  const { format, t: { report, unit } } = panel;
  const score = answer.thermal?.accuracy;
  const plan = answer.forecast;
  if (!score && !plan?.near) return null;
  const minutes = seconds => format.number(seconds / 60, unit.minutes, 1);
  const ready = panel.report.readyAfter ?? 60;
  const time = stamp => format.dayTime(stamp);
  const due = plan?.start + ready * 60;
  const duration = plan?.near;
  const complete = score?.count > 0;
  const tested = score?.count >= 10;
  return foldable(panel, 'timing', report.timing,
    h('p.small', null, report.caution),
    duration > 0 && !answer.thermal?.paused && [
      h('label.field', null, report.ready, choice(panel, {
        id: 'ready-after', label: report.ready,
        value: ready,
        options: [0, 15, 30, 45, 60, 75, 90, 105, 120, 150, 180].map(m => [m, time(plan.start + m * 60)]),
        onchange: value => { panel.report.readyAfter = Number(value); panel.render(); },
      })),
      h('p.small', null, report.scenario(time(plan.start), time(due), minutes(duration))),
      h('p.forecast', { id: 'timing-suggestion' }, report.starts(time(due - 3600), time(due - duration))),
      duration > ready * 60 + 600 && h('p.small', null, report.lateWarning),
    ],
    !duration && h('p.small', null, report.waitPlan),
    complete && h('p.small', { id: 'timing-score' }, report.errors(score.count, minutes(score.fixed), minutes(score.mae))),
    complete && h('p.small', null, report.lateCount(score.fixed_late, score.late)),
    score && h('p.small', null, report.missed(score.timeouts, score.interrupted)),
    h('p.small', null, !tested ? report.waitScores :
      score.mae < score.fixed && score.late <= score.fixed_late ? report.better : report.keep),
  );
}

export function cycleHistoryCard(panel) {
  const { answer } = panel.report;
  const data = answer?.available ? answer.thermal : null;
  const { format, t: { report, unit } } = panel;
  const temperature = (value, age) => Number.isFinite(age) && age >= 0 && age <= 300 ? format.celsius(value) : '—';
  const interval = run => [format.dayTime(run.start), ' – ', format.dayTime(run.end, run.start)];
  const duration = run => format.number((run.end - run.start) / 60, unit.minutes, 1);
  const readings = run => [temperature(run.initial, run.initial_age), ' → ', temperature(run.final, run.final_age)];
  const runLine = run => h('p.small', null,
    h('b', null, interval(run)), ' · ', run.clean ? duration(run) : report.partialRun,
    ' · ', readings(run), ' · ', report.samples(run.readings),
    ' · ', report.runTarget, ' ', format.celsius(run.target));
  const empty = answer == null ? report.readingRuns : Array.isArray(data?.runs) ? report.noRuns : report.unavailableRuns;
  const complete = (data?.runs ?? []).filter(run => run.clean).slice(0, 5);
  const longest = Math.max(1, ...complete.map(run => run.end - run.start));
  const recent = run => h('li.runItem', null,
    h('div.runWhen', null, h('b', null, interval(run)), h('span.small', null, report.samples(run.readings))),
    h('div.runDuration', null,
      h('span.small', null, report.runDuration), h('b', null, duration(run)),
      h('div.durationTrack', { 'aria-hidden': 'true' },
        h('span', { style: 'width:' + 100 * (run.end - run.start) / longest + '%' }))),
    h('div.runRoom', null, h('span.small', null, report.runRoom), h('span', null, readings(run))),
    h('div.runTarget', null, h('span.small', null, report.runTarget), h('span', null, format.celsius(run.target))));
  return h('section.surface', { id: 'demand-runs' },
    h('h2', null, report.recentRuns), h('p.small', null, report.runScope),
    complete.length ? h('ol.recentRuns', null, complete.map(recent)) : h('p.small', null, empty),
    data?.runs?.length > 0 && foldable(panel, 'demandRuns', report.runs,
      h('p.small', null, report.runHint),
      data.complete > 0 && h('p.small', null, report.shortRuns, ' · ', data.short, ' / ', data.complete, ' · ', format.share(data.short / data.complete)),
      data.frequent && h('p.small', null, report.frequent),
      data.runs.map(runLine)));
}
