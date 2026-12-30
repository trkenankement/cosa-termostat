/* Statistics: how long the boiler was asked to heat, comfort, and an estimate of the savings. */
import { columnName, columnTable, columnsOf } from './chart.js';
import { choice, foldable, noticeBox, row } from './components.js';
import { h } from './dom.js';
import { glyph } from './icons.js';
import { efficiencyCard } from './efficiency-card.js';
import { cycleHistoryCard, gasCard, gasProjection, homeReportCard, selectedRuns } from './report-card.js';
import { PERIODS } from './prefs.js';
import { isEnough, recordedPeriods } from './statistics.js';

const DAY = 86400;
const COMPARABLE = 0.9; // share of the time with records; with less, a difference may only be a gap
const HARDLY = 60; // seconds

export function statisticsTab(panel) {
  const { t, stats } = panel;
  const answer = stats.current;
  return [
    answer?.available && stats.isReading && h('p.small.updating', { role: 'status' }, t.statistics.updating),
    answer?.available ? results(panel, answer) : noResults(panel, answer),
  ];
}

// ---- the period

export function periodChoice(panel) {
  const { stats, t:{statistics},format }=panel;
  const isOpen=panel.open.dates===true;
  const focus=id=>panel.shadowRoot?.getElementById(id)?.focus({preventScroll:true});
  const closeDates=()=>{
    panel.open.dates=false;panel.feedback.dropAt('dates');panel.render();
    focus(stats.period==='custom'?'stats-edit-custom':panel.isPhone?'stats-period':'stats-dates');
  };
  const openDates=()=>{
    if(isOpen){closeDates();return;}
    if(!stats.dates.start)stats.dates.start=stats.range.start;
    if(!stats.dates.end)stats.dates.end=stats.range.end;
    panel.open.dates=true;panel.render();focus('stats-start');
  };
  return h('div.stack.periods',null,
    panel.isPhone?periodList(panel,isOpen,openDates):periodButtons(panel,isOpen,openDates),
    stats.period!=='custom'?calendarNavigation(panel):h('div.customRangeBar.calendarNavigation',{role:'group','aria-label':statistics.calendarNavigation},
      h('div.calendarRange',{id:'shown-range','aria-live':'polite'},h('b',null,format.span([stats.range.start,stats.range.end],true))),
      h('button.quiet',{id:'stats-edit-custom','aria-expanded':isOpen,onclick:openDates},statistics.editDates)),
    isOpen&&dateRange(panel,closeDates));
}

function choosePeriod(panel, period) {
  panel.open.dates = false;
  panel.feedback.dropAt('dates');
  panel.stats.choose(period);
}

function periodButtons(panel, isOpen, openDates) {
  const { t: { statistics }, stats } = panel;
  return h('div.chips.periodChoices', { role: 'group', 'aria-label': statistics.periodLabel },
    PERIODS.map(period => h('button', {
      id: 'stats-' + period, 'aria-pressed': stats.period === period, onclick: () => choosePeriod(panel, period),
    }, statistics.period[period])),
    h('button', { id: 'stats-dates', 'aria-expanded': isOpen, 'aria-pressed': stats.period === 'custom', onclick: openDates }, statistics.customRange));
}

function periodList(panel, isOpen, openDates) {
  const { t: { statistics }, stats } = panel;
  return h('label.field', null, h('span.sr-only',null,statistics.periodLabel), choice(panel, {
    id: 'stats-period', label: statistics.periodLabel,
    options: [...PERIODS.map(period => [period, statistics.period[period]]), ['custom', statistics.customRange]],
    value: isOpen ? 'custom' : stats.period,
    onchange: value => (value === 'custom' ? openDates() : choosePeriod(panel, PERIODS.find(period => String(period) === value))),
  }));
}

function calendarNavigation(panel) {
  const { t: { statistics }, stats, format } = panel;
  const { start, end } = stats.range;
  const label = stats.period === 1 ? format.date(start, { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' })
    : stats.period === 30 ? format.date(start, { month: 'long', year: 'numeric' })
      : stats.period === 'year' ? start.slice(0, 4)
        : start.slice(0, 4) === end.slice(0, 4) ? format.span([start, end], true)
          : `${format.fullDate(start)} – ${format.fullDate(end)}`;
  const move = direction => {
    panel.open.dates = false;
    panel.feedback.dropAt('dates');
    stats.move(direction);
  };
  return h('div.calendarNavigation', { role: 'group', 'aria-label': statistics.calendarNavigation },
    h('button', { id: 'stats-prev', 'aria-label': statistics.previous, title: statistics.previous, onclick: () => move(-1), disabled: start <= '0001-01-01' }, '‹'),
    h('div.calendarRange', { id: 'stats-range', 'aria-live': 'polite' }, h('b', null, label),
      stats.atCurrent && h('small.muted', null, statistics.untilToday)),
    h('button', { id: 'stats-next', 'aria-label': statistics.next, title: statistics.next, onclick: () => move(1), disabled: stats.atCurrent }, '›'));
}

function dateRange(panel, closeDates) {
  const { t: { statistics }, stats } = panel;
  const field = (key, label) => h('label.field', null, label, h('input', {
    type: 'date', id: 'stats-' + key, value: stats.dates[key] ?? '',
    oninput: event => { stats.dates[key] = event.target.value; },
  }));
  return h('section.surface.stack.dateRangeEditor',{role:'region','aria-label':statistics.customRange,onkeydown:e=>{if(e.key==='Escape'){e.preventDefault();closeDates();}}},
    h('div.pair', null, field('start', statistics.start), field('end', statistics.end)),
    panel.feedback.at('dates'),
    h('div.actions', null,
      h('button.primary',{id:'stats-custom',onclick:()=>{stats.chooseDates();if(!panel.open.dates)requestAnimationFrame(()=>panel.shadowRoot?.getElementById('stats-edit-custom')?.focus({preventScroll:true}));}},statistics.show),
      h('button.quiet',{id:'stats-cancel-custom',onclick:closeDates},statistics.cancelDates)));

}

// ---- without results

function noResults({ t: { statistics, common, shell }, stats, message }, answer) {
  if (answer?.simulation) return h('p.notice', null, statistics.simulation);
  if (message === 'lost' && (!answer || answer.failure === 'lost')) return null; // the box above says it; nothing is being read
  if (!answer) {
    return h('div', { role: 'status', 'aria-busy': 'true' },
      [1, 2, 3].map(() => h('div.skeleton', null)), h('p.small', null, statistics.reading));
  }
  const { failure = 'unavailable', reason } = answer;
  const text = reason === 'storage' ? statistics.storageFailed
    : failure === 'unavailable' ? statistics.unavailable : shell.failure[failure];
  return noticeBox('error', 'info', { role: 'alert' },
    h('b', null, statistics.failed), h('p', null, text),
    h('button', { id: 'stats-retry', onclick: () => stats.retry() }, common.retry));
}

// ---- results

function results(panel, answer) {
  const projection = gasProjection(panel);
  const { t: { statistics } } = panel;
  return [
    answer.simulation === true && h('p.notice', { id: 'exampleNote' }, statistics.example),
    answer.recording === false && h('p.notice', null, statistics.recordingOff),
    answer.clock_question === true && clockQuestion(statistics),
    summaryTiles(panel, answer),
    demandCard(panel, answer),
    h('div.statColumns.gasGrid.alternativeGasGrid', null, projection, efficiencyCard(panel, answer.efficiency)),
    homeReportCard(panel),
    heatingBehavior(panel, answer),
    gasCard(panel),
    cycleHistoryCard(panel),
    details(panel, answer),
    storage(panel, answer),
  ];
}

function summaryTiles({ t: { statistics }, format }, answer) {
  const tile = (name, value) => h('div.surface.statSummaryTile', null, h('span.muted', null, name), h('b.statVal', null, value));
  return h('div.statSummary', null,
    tile(statistics.demandTotal, format.duration(answer.heat)),
    tile(statistics.startsSummary, format.number(answer.starts, '', 0)),
    tile(statistics.comfort, isEnough(answer.eligible) ? format.share(answer.comfort) : statistics.notRecorded),
    tile(statistics.cycleHeader, Number.isFinite(answer.cycle) ? format.duration(answer.cycle) : statistics.notRecorded));
}

/** Recording waits until the user says in Repairs which clock was right. */
function clockQuestion(statistics) {
  return noticeBox('warn', 'info', { id: 'clock-question' },
    h('p', null, statistics.clockQuestion), h('a.button', { href: '/config/repairs' }, statistics.openRepairs));
}

/** What a homeowner asks first: how long did the boiler run? Over several days the day's mean says more than the sum. */
function demandCard(panel, answer) {
  const { t: { statistics }, format, stats } = panel;
  const perDay = !stats.isOneDay() && answer.valid >= DAY;
  const columns = columnsOf(recordedPeriods(answer), answer.without_records);
  const isTable = panel.open.statsTable === true;
  const running = columns.length > 1 ? columns.find(column => stats.isNow(column.label))?.label : null;
  const toggle = () => {
    panel.open.statsTable = !isTable;
    panel.render();
  };
  const selected = columns.find(column => column.label === stats.picked);
  return h('section.surface.statHero', null,
    h('div.demandTop.compactDemandTop',null,
      h('h2',null,statistics.combinedChartHeading),
      h('div.demandMetric.compactDemandMetric',null,
        h('div.demandAverage.small',null,h('span',null,perDay ? statistics.dailyAverageShort : stats.isOneDay() ? statistics.dailyDurationShort : statistics.periodDurationShort),
          h('b',null,format.duration(perDay ? (answer.heat / answer.valid) * DAY : answer.heat))),
        isEnough(answer.valid) && h('div.demandRatio',null,h('span.small',null,statistics.shareShort),h('b',null,format.share(answer.ratio))))),
    !isEnough(answer.valid) && tooEarly(panel, answer),
    comparisonLine(panel, answer),
    recordedNote(panel, answer),
    columns.length > 0 ? [
      h('div.stackedHistory', null,
        combinedHistory(panel, columns, selected, running),
        sharedDates(panel, columns), h('div.chartLegend.small', null, h('span.demandLabel', null, statistics.demand),
          h('span.roomLabel', null, statistics.roomTrace), h('span.targetLabel', null, statistics.targetTrace))),
      running && running === columns.at(-1).label && h('p.small', null, statistics.stillRunning),
      h('button.quiet', { id: 'stats-table', 'aria-expanded': isTable, onclick: toggle }, isTable ? statistics.hideTable : statistics.showTable),
      isTable && columnTable(panel, columns, answer.without_records),
    ] : h('p.small', null, statistics.noRecords),
    answer.years && yearsTable(panel, answer.years));
}

/** Compact, contextual selected-point tooltip, never consuming layout space. */
function chartTooltip(panel, part, index, count) {
  if (!part) return null;
  const { t: { statistics, unit }, format } = panel;
  const metric = (label, value, cls) => h('div.tooltipMetric',null,
    h('span',{class:cls},label),h('b',null,value));
  const partial = Number.isFinite(part.recorded_hours) && Number.isFinite(part.expected_hours)
    && part.recorded_hours < part.expected_hours * 0.9;
  const known = key => part.valid > 0 && Number.isFinite(part[key]);
  return h('div.chartTooltip',{id:'point-tooltip',role:'tooltip',style:'--point:'+100*(index+.5)/count+'%'},
    h('b.tooltipDate',null,columnName(format,part.label,false,true)),
    metric(statistics.table.heating, known('seconds') ? format.duration(part.seconds) : '—','tooltipDemand'),
    metric(statistics.table.room, known('room') ? format.celsius(part.room) : '—','tooltipRoom'),
    metric(statistics.table.target, known('target') ? format.celsius(part.target) : '—','tooltipTarget'),
    !part.valid ? h('span.small',null,statistics.notRecorded) : partial && h('span.small',null,
      statistics.chartCoverage(format.number(part.recorded_hours,unit.hours,1),format.number(part.expected_hours,unit.hours,0))));
}

function sharedDates({ format, isPhone }, columns) {
  const fontSize = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
  const count = Math.max(1,Math.floor((isPhone?4:8)*(16/fontSize)**1.5));
  const every=Math.max(1,Math.ceil(columns.length/count));
  // Each label has its own intrinsic width, anchored at the same x coordinate as its data point.
  return h('div.sharedDates.small',{'aria-hidden':'true'},columns.flatMap((part,i)=>
    (i%every===0 || (count>1&&i===columns.length-1&&i%every>=Math.max(2,Math.ceil(every*.8)))) ?
      [h('span',{style:'left:'+100*(i+.5)/columns.length+'%'},columnName(format,part.label,true,columns.length>12))] : []));
}

const chartGestures=new WeakMap();
/** One shared time axis; demand and temperature keep independent, explicitly labelled scales. */
function combinedHistory(panel, columns, selected, running) {
  const { t: { statistics, unit }, format, stats, isPhone } = panel;
  const amount = part => part.valid > 0 && Number.isFinite(part.seconds) && part.seconds >= 0;
  const present = (part, key) => part.valid > 0 && Number.isFinite(part[key]);
  const values = columns.flatMap(part=>['room','target'].filter(key=>present(part,key)).map(key=>part[key]));
  const largest = Math.max(60,...columns.filter(amount).map(part=>part.seconds));
  const steps = [300,600,900,1200,1800,3600,7200,18000,36000,72000,180000,360000,720000];
  const step = steps.find(value=>largest/value<=4) ?? Math.ceil(largest/(4*3600))*3600;
  const top = Math.ceil(largest/step)*step;
  const timeUnit = top<=3600 ? unit.minutes : unit.hours;
  const divisor = top<=3600 ? 60 : 3600;
  const leftTicks = Array.from({ length:Math.round(top/step)+1 },(_,i)=>i*step);
  const minTemp = values.length ? Math.min(...values) : null;
  const maxTemp = values.length ? Math.max(...values) : null;
  const span = values.length ? maxTemp-minTemp : 0;
  const tStep = span<=2 ? .5 : span<=4 ? 1 : Math.ceil(span/4);
  const lo = values.length ? Math.floor(minTemp/tStep)*tStep : 0;
  const topTick = values.length ? Math.max(lo+tStep,Math.ceil(maxTemp/tStep)*tStep) : 1;
  const hi = topTick + tStep*.35;
  const rightTicks = values.length ? Array.from({length:Math.round((topTick-lo)/tStep)+1},(_,i)=>lo+i*tStep) : [];
  const x = i=>300*(i+.5)/columns.length;
  const yDemand = value=>184-168*value/top;
  const yTemp = value=>184-168*(value-lo)/(hi-lo);
  const at = columns.findIndex(part=>part.label===selected?.label);
  const select = part => { const label = part?.label ?? null; if (stats.picked!==label) {stats.picked=label;panel.render();} };
  const clear = () => select(null);
  const pointAt=(node,clientX)=>{const rect=node.getBoundingClientRect();return columns[Math.max(0,Math.min(columns.length-1,Math.floor((clientX-rect.left)/Math.max(1,rect.width)*columns.length)))];};
  const down=e=>{if(e.pointerType!=='touch')return;chartGestures.set(e.currentTarget,{id:e.pointerId,x:e.clientX,y:e.clientY,drag:false,vertical:false,suppressUntil:0});};
  const move=e=>{
    const g=chartGestures.get(e.currentTarget);if(!g||g.id!==e.pointerId||g.vertical)return;
    const dx=Math.abs(e.clientX-g.x),dy=Math.abs(e.clientY-g.y);
    if(!g.drag){
      if(dy>=10&&dy>dx*1.2){g.vertical=true;return;}
      if(dx>=10&&dx>dy*1.2){g.drag=true;try{e.currentTarget.setPointerCapture(e.pointerId);}catch { /* Pointer capture may end before the redraw. */ }}
    }
    if(g.drag){e.preventDefault();select(pointAt(e.currentTarget,e.clientX));}
  };
  const up=e=>{
    const g=chartGestures.get(e.currentTarget);if(!g||g.id!==e.pointerId)return;
    if(g.drag){g.suppressUntil=Date.now()+500;select(pointAt(e.currentTarget,e.clientX));try{e.currentTarget.releasePointerCapture(e.pointerId);}catch { /* Pointer capture may end before the redraw. */ }}
    else if(g.vertical)g.suppressUntil=Date.now()+500;
  };
  const cancel=e=>{const g=chartGestures.get(e.currentTarget);if(g){g.vertical=true;g.suppressUntil=Date.now()+500;}};
  const tap=(e,part)=>{const g=chartGestures.get(e.currentTarget.parentElement);if(g?.suppressUntil>Date.now())return;select(part);};

  const onkey = event => {
    if (event.key==='Escape') { event.preventDefault(); clear(); return; }
    const next = {ArrowLeft:Math.max(0,at-1),ArrowRight:Math.min(columns.length-1,at+1),Home:0,End:columns.length-1}[event.key];
    if (next===undefined) return;
    event.preventDefault();select(columns[next]);
  };
  const barWidth = Math.min(isPhone?32:17,300/columns.length*.62);
  const series = (key,lineClass) => columns.flatMap((part,i)=>!present(part,key)?[]:[
    i>0 && present(columns[i-1],key) && h('line',{class:lineClass,x1:x(i-1),y1:yTemp(columns[i-1][key]),x2:x(i),y2:yTemp(part[key])}),
    h('line',{class:lineClass+' pointMarker',x1:x(i),x2:x(i),y1:yTemp(part[key]),y2:yTemp(part[key]),style:'stroke-width:'+(i===at?8:5)}),
  ]);
  const axisLabel = (part,y) => h('span',{style:'top:'+y/2+'%'},part);
  const describe = part => [columnName(format,part.label,false,true),
    amount(part)?format.duration(part.seconds):statistics.notRecorded,
    present(part,'room')?statistics.roomTrace+' '+format.celsius(part.room):null,
    present(part,'target')?statistics.targetTrace+' '+format.celsius(part.target):null].filter(Boolean).join(', ');
  return h('div.combinedHistory',null,
    h('div.combinedPlot',null,
      h('div.combinedAxis.leftAxis.small',{'aria-hidden':'true'},leftTicks.map(v=>axisLabel(format.number(v/divisor,v===top?timeUnit:'',step%divisor?1:0),yDemand(v)))),
      h('div.combinedCanvas',null,
        h('svg',{viewBox:'0 0 300 200',preserveAspectRatio:'none','aria-hidden':'true'},
          leftTicks.map(v=>h('line.tempGrid',{x1:0,x2:300,y1:yDemand(v),y2:yDemand(v)})),
          at>=0 && h('rect.chartSelection',{x:at*300/columns.length,width:300/columns.length,y:16,height:168}),
          columns.map((part,i)=>amount(part)
            ? part.seconds>0 ? h('rect',{class:part.label===running?'demandBar partialBar':'demandBar',x:x(i)-barWidth/2,y:yDemand(part.seconds),width:barWidth,height:184-yDemand(part.seconds),rx:1.1})
              : h('line.demandZero',{x1:x(i)-barWidth/2,x2:x(i)+barWidth/2,y1:184,y2:184})
            : h('line.missingMark',{x1:x(i)-barWidth/3,x2:x(i)+barWidth/3,y1:184,y2:184})),
          at>=0 && h('line.chartCursor',{x1:x(at),x2:x(at),y1:16,y2:184}),
          series('room','roomTrace'),series('target','targetTrace')),
        h('div.combinedHitArea',{id:'chart',role:'listbox',tabindex:0,'aria-label':statistics.combinedChartLabel,
          'aria-orientation':'horizontal','aria-activedescendant':selected?'column-'+selected.label:undefined,
          'aria-describedby':selected?'point-tooltip':undefined,onkeydown:onkey,
          onfocus:e=>{if(e.target.matches(':focus-visible')&&!selected)select(columns[0]);},onblur:()=>requestAnimationFrame(()=>{if(panel.shadowRoot?.activeElement?.id!=='chart')clear();}),
          onpointerleave:e=>{if(e.pointerType==='mouse')clear();},onpointerdown:down,onpointermove:move,onpointerup:up,onpointercancel:cancel},
          columns.map(part=>h('div.combinedHit.column',{id:'column-'+part.label,role:'option','aria-label':describe(part),
            'aria-selected':part.label===selected?.label,onpointerenter:e=>{if(e.pointerType==='mouse')select(part);},onclick:e=>tap(e,part)}))),
        chartTooltip(panel,selected,at,columns.length)),
      h('div.combinedAxis.rightAxis.small',{'aria-hidden':'true'},rightTicks.length
        ? rightTicks.map(v=>axisLabel(format.number(v,v===topTick?'\u00b0C':'',tStep<1?1:0),yTemp(v))) : h('span',{style:'top:50%'},'—'))));
}

/** This year and the last one side by side: what a day of each month needed. */
function yearsTable({ t: { statistics: { years, notRecorded } }, format, stats }, months) {
  const year = Number(stats.today().slice(0, 4));
  if (!months.some(({ before }) => before)) return h('p.small', { id: 'stats-years' }, h('b', null, years.heading), h('br'), years.none);
  const cell = means => h('td', null, means
    ? [format.duration(means.heat_per_day), h('small.partly', null, years.weather(means.outdoor === null ? null : format.celsius(means.outdoor), format.celsius(means.room)))]
    : notRecorded);
  return h('div', { id: 'stats-years' },
    h('h3', null, years.heading),
    h('table', null,
      h('thead', null, h('tr', null, [years.month, year, year - 1].map(name => h('th', { scope: 'col' }, String(name))))),
      h('tbody', null, months.map(({ month, now, before }) => h('tr', { key: month },
        h('th', { scope: 'row' }, format.date(`${year}-${String(month).padStart(2, '0')}-01`, { month: 'long' })), cell(now), cell(before))))),
    h('p.small', null, years.note));
}

/** A period that still runs is compared with the equally long first part of the one before, or not at all: beside a
    whole day, half a day would always look like a saving. */
function comparisonLine(panel, { comparison, heat, coverage, years }) {
  const part = comparison?.same_part;
  if (!part) return null;
  const { t: { statistics: { compare } }, format } = panel;
  const words = years ? compare.year : compare.day; // of the numbers shown: another period may have been chosen since
  const line = text => h('p', { id: 'stats-comparison' }, text);
  const before = format.duration(part.heat);
  if (!(coverage >= COMPARABLE && part.coverage >= COMPARABLE)) return line(words.gaps(before));
  const difference = heat - part.heat;
  if (Math.abs(difference) < HARDLY) return line(words.same(before));
  return line(words[difference > 0 ? 'more' : 'less'](format.duration(Math.abs(difference)), before));
}

/** Says how much of the period is missing in the results. */
function recordedNote({ t: { statistics }, format }, { coverage, valid }) {
  if (typeof coverage !== 'number' || coverage >= 0.9 || !isEnough(valid)) return null;
  const text = coverage < 0.01 ? statistics.hardlyRecorded(format.duration(valid)) : statistics.partlyRecorded(format.share(coverage));
  return h('p.small', { id: 'stats-coverage' }, text);
}

/** In place of a share that a few minutes of records cannot give. */
function tooEarly({ t: { statistics }, stats }, answer) {
  if (answer.recording === false || !stats.isPeriodOpen()) return h('p', null, statistics.tooFewRecords);
  return [h('p.collecting', null, h('b', null, statistics.collecting)), h('p.small', null, statistics.collectingNote)];
}

/** Expose only existing verified diagnostic fields, with their original time scope. */
function heatingBehavior(panel, answer) {
  const { format, t: { statistics, unit } } = panel;
  const runs=selectedRuns(panel).filter(run=>run.clean), count=runs.length;
  const short=runs.filter(run=>run.end-run.start<300).length;
  const shortKnown=count>0;
  // Aggregate prediction accuracy has no per-event timestamp in the fixture.
  const score=panel.report.selected?.thermal?.accuracy;
  const scoreKnown=Number.isFinite(score?.count)&&score.count>=10&&Number.isFinite(score.mae);
  const deviationKnown = isEnough(answer.controlled) && Number.isFinite(answer.deviation);
  const metric = (icon, label, value, note) => h('div.behaviorMetric', null, h('span.kpiLabel.small', null, glyph(icon),h('span',null,label)), h('b', { class: value === statistics.behaviorUnknown ? 'behaviorMissing' : '' }, value), note && h('span.small', null, note));
  return h('section.surface.folded', { id:'heating-behavior' },
    foldable(panel,'selectedBehavior',statistics.behaviorHeading,
    h('div.behaviorGrid.withAccuracy', null,
      metric('refresh',statistics.shortDemandTitle, shortKnown ? (short ? format.number(short, '', 0) : statistics.shortDemandNone) : statistics.behaviorUnknown,
        shortKnown ? statistics.shortDemandNote(format.number(count, '', 0)) : statistics.shortDemandMissing),
      metric('signal',statistics.targetDeviationTitle, deviationKnown ? format.celsius(answer.deviation, 2) : statistics.behaviorUnknown, statistics.targetDeviationScope),
      metric('timer',statistics.accuracyTitle, scoreKnown ? format.number(score.mae / 60, unit.minutes, 1) : statistics.behaviorUnknown, scoreKnown ? statistics.accuracyErrorNote : statistics.selectedAccuracyScope))));
}

function details(panel, answer) {
  const { t: { statistics, common, unit }, format } = panel;
  return h('section.surface.folded', null, foldable(panel, 'statistics', common.details, h('div', null,
    row('flame', statistics.cycle, format.duration(answer.cycle)),
    row('info', statistics.below, format.number(answer.cold, unit.degreeHours, 2)),
    row('info', statistics.above, format.number(answer.hot, unit.degreeHours, 2)),
    row('timer', statistics.recorded, recordedTime(format, answer))),
  ));
}

function recordedTime(format, { coverage, valid }) {
  return isEnough(valid) ? `${format.share(coverage)} · ${format.duration(valid)}` : format.duration(valid);
}

function storage(panel, answer) {
  const { t: { statistics }, stats } = panel;
  return h('section.surface.folded', null, foldable(panel, 'storage', statistics.storage,
    panel.feedback.at('storage'),
    h('div.actions', null,
      h('button', {
        id: 'stats-csv', disabled: !recordedPeriods(answer).length || stats.isReading, onclick: () => stats.download(answer),
      }, statistics.download),
      answer.simulation !== true && h('button.quiet.danger', {
        id: 'stats-clear', disabled: panel.busy || stats.isReading, onclick: () => void stats.clear(),
      }, statistics.clear))));
}
