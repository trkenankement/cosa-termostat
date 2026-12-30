/* Hours, days and months with their names, and the table with the numbers of the chart (tab-statistics.js). */
import { h } from './dom.js';
import { range } from './program-model.js';

const DAY = 86400000;
const LONGEST_BY_DAY = 62; // more columns than that are too thin on a phone
const HOUR = 3600;

const isDay = label => /^\d{4}-\d{2}-\d{2}$/.test(label);
const isMonth = label => /^\d{4}-\d{2}$/.test(label);

const PARTLY = 0.9; // share of the hours; below it a column is marked as incomplete

/** One part for every hour, day or month from the first record on, also for those without records. ``missing``: labels
    without records; they can reach further than the last record. */
export function wholePeriod(parts, missing = []) {
  const labels = [...parts.map(part => part.label), ...missing].sort();
  if (!parts.length) return [];
  const all = labels.every(isDay) ? daysBetween(labels[0], labels.at(-1))
    : labels.every(isMonth) ? monthsBetween(labels[0], labels.at(-1))
      : range(0, 24).map(hour => String(hour).padStart(2, '0') + ':00');
  const known = new Map(parts.map(part => [part.label, part]));
  return all.map(label => known.get(label) ?? { label, seconds: 0, valid: 0 });
}

/** What the chart and the table show: many days are put together by month. */
export function columnsOf(parts, missing) {
  const columns = wholePeriod(parts, missing);
  return columns.length > LONGEST_BY_DAY ? byMonth(columns) : columns;
}

function daysBetween(first, last) {
  const from = Date.parse(first);
  return range(0, Math.round((Date.parse(last) - from) / DAY) + 1).map(i => new Date(from + i * DAY).toISOString().slice(0, 10));
}

function monthsBetween(first, last) {
  const number = label => Number(label.slice(0, 4)) * 12 + Number(label.slice(5)) - 1;
  return range(number(first), number(last) + 1)
    .map(month => `${Math.floor(month / 12)}-${String((month % 12) + 1).padStart(2, '0')}`);
}

function byMonth(days) {
  const months = new Map();
  for (const { label, seconds, valid, room, target, recorded_hours: recorded = valid / HOUR, expected_hours: expected = 24 } of days) {
    const name = label.slice(0, 7);
    const sum = months.get(name) ?? { label: name, seconds: 0, valid: 0, room: 0, target: 0, roomSeconds: 0, targetSeconds: 0, recorded_hours: 0, expected_hours: 0 };
    sum.seconds += seconds;
    sum.valid += valid;
    sum.recorded_hours += recorded;
    sum.expected_hours += expected;
    if (valid && Number.isFinite(room)) { sum.room += room * valid; sum.roomSeconds += valid; }
    if (valid && Number.isFinite(target)) { sum.target += target * valid; sum.targetSeconds += valid; }
    months.set(name, sum);
  }
  return [...months.values()].map(sum => ({
    ...sum, room: sum.roomSeconds ? sum.room / sum.roomSeconds : null, target: sum.targetSeconds ? sum.target / sum.targetSeconds : null,
  }));
}

/** "14:00–15:00", "17 Ara", "Aralık 2026"; ``short`` below the columns, ``years`` when they cover several. */
export function columnName(format, label, short = false, years = false) {
  if (isDay(label)) return format.date(label, { day: 'numeric', month: 'short' });
  if (isMonth(label)) return format.date(label + '-01', short ? { month: 'short', ...(years && { year: '2-digit' }) } : { month: 'long', year: 'numeric' });
  const hour = Number(label.slice(0, 2));
  return short ? label.slice(0, 2) : `${label}–${String(hour + 1).padStart(2, '0')}:00`;
}

/** "24 saatin 6 saati kayıtlı", or null when (nearly) everything was recorded. */
function partlyRecorded({ format, t: { statistics } }, { recorded_hours: recorded, expected_hours: expected }) {
  if (!(recorded < expected * PARTLY)) return null;
  return statistics.recordedHours(format.number(recorded), format.number(expected, '', expected % 1 ? 1 : 0));
}

export function columnTable(panel, columns, missing = []) {
  const { format, t: { statistics } } = panel;
  const isHour = label => !isDay(label) && !isMonth(label); // those still to come today are left out
  const shown = columns.filter(({ label, valid }) => valid > 0 || !isHour(label) || missing.includes(label));
  const names = [statistics.table.period, statistics.table.heating, statistics.table.room, statistics.table.target];
  return h('table', { id: 'stats-values' },
    h('thead', null, h('tr', null, names.map(name => h('th', { scope: 'col' }, name)))),
    h('tbody', null, shown.map(column => h('tr', { key: column.label },
      h('th', { scope: 'row' }, columnName(format, column.label), noteBelow(partlyRecorded(panel, column))),
      [column.valid ? format.duration(column.seconds) : statistics.notRecorded, format.celsius(column.room), format.celsius(column.target)].map(value => h('td', null, value))))));
}

const noteBelow = text => text && h('small.partly', null, text);
