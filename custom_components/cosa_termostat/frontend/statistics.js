/* Reading the locally stored statistics: the chosen period, the last answer and the CSV file. */
import { wholePeriod } from './chart.js';
import { isPassing, reportFailure } from './failures.js';
import { dayIn } from './format.js';

const DAY = 86400000;
const LONGEST_RANGE = 1096;
const REFRESH = 60000;
const PATIENCE = 150; // ms; an answer normally takes less, and the page would only collapse and open again
const ENOUGH = 3600; // seconds of records before shares mean anything

export class Statistics {
  #panel;
  #request = null;
  #answer = null;
  #answerFor = null; // the device, period and tolerance the answer belongs to
  #readAt = 0;

  constructor(panel) {
    this.#panel = panel;
    this.resetPeriod();
  }

  tolerance = 0.5; // comfort: how far from the target still counts as warm enough, °C
  picked = null; // label of the column whose values are shown

  resetPeriod() {
    this.period = 7; // calendar week
    this.anchor = null; // null follows the current calendar period
    this.dates = {}; // as typed
    this.customRange = {}; // as chosen
  }

  forget() {
    this.#request = null;
    this.#answer = null;
    this.#readAt = 0;
    this.picked = null;
  }

  get isReading() {
    return this.#request !== null;
  }

  /** The answer for what is chosen now, otherwise null. Another tolerance changes one card only, so until its answer
      is here the previous one stays; ``shownTolerance`` tells which it is. */
  get current() {
    const wanted = this.#key();
    return ['entry', 'period', 'start', 'end'].every(name => this.#answerFor?.[name] === wanted[name]) ? this.#answer : null;
  }

  get shownTolerance() {
    return this.#answerFor?.tolerance ?? this.tolerance;
  }

  isOld() {
    return Date.now() - this.#readAt >= REFRESH;
  }

  choose(period) {
    this.period = period;
    this.anchor = null;
    this.picked = null;
    this.#readAgain();
  }

  get range() {
    if (this.period === 'custom') return this.customRange;
    const today = this.today();
    return calendarRange(this.period, this.anchor ?? today, today);
  }

  get atCurrent() {
    return this.period !== 'custom' && this.range.end === this.today();
  }

  /** Move by a whole calendar period, never into the future. */
  move(direction) {
    if (this.period === 'custom' || (direction > 0 && this.atCurrent)) return;
    const { start, end } = this.range;
    const day = direction < 0 ? shiftedDay(start, -1) : shiftedDay(end, 1);
    if (!day || day > this.today()) return;
    const dates = calendarRange(this.period, day, this.today());
    this.anchor = dates.end === this.today() ? null : dates.start;
    this.picked = null;
    this.#readAgain();
  }

  restorePeriod(period, anchor) {
    this.period = period;
    if (validDay(anchor) && anchor <= this.today()) {
      const dates = calendarRange(period, anchor, this.today());
      this.anchor = dates.end === this.today() ? null : dates.start;
    } else this.anchor = null;
  }

  chooseTolerance(tolerance) {
    this.tolerance = tolerance;
    this.#readAgain();
  }

  #readAgain() {
    this.#readAt = 0;
    this.#panel.keepPreferences();
    void this.read();
    if(this.#panel.report.isOld()) void this.#panel.report.read();
  }

  restoreDates(start, end) {
    if (this.#problemOf(start, end)) return;
    this.dates = { start, end };
    this.customRange = { start, end };
    this.period = 'custom';
  }

  chooseDates() {
    const { start, end } = this.dates;
    const { feedback, t: { statistics } } = this.#panel;
    const problem = this.#problemOf(start, end);
    if (problem) {
      feedback.say('error', statistics.dates[problem], { slot: 'dates' });
      this.#panel.render();
      return;
    }
    feedback.dropAt('dates');
    this.customRange = { start, end };
    this.#panel.open.dates=false;
    this.choose('custom');
    this.#panel.render(); // the closed editor hands its focus over
  }

  #problemOf(start, end) {
    if (!validDay(start) || !validDay(end)) return 'missing';
    const days = (Date.parse(end) - Date.parse(start)) / DAY;
    if (days < 0) return 'reversed';
    if (end > this.today()) return 'future';
    return days >= LONGEST_RANGE ? 'tooLong' : null;
  }

  /** Keep day/year comparisons for their current periods; request explicit calendar ranges elsewhere. */
  get asked() {
    const { start, end } = this.range;
    if (this.period === 'year') return this.atCurrent ? 'year' : 'calendar_year';
    if (this.period === 7) return 'calendar_week';
    if (this.period === 30) return 'calendar_month';
    if (start !== end) return 'custom';
    if (start === this.today()) return 1;
    return start === this.#yesterday() ? 'yesterday' : 'custom';
  }

  isOneDay() {
    return this.period === 1 || (this.period === 'custom' && this.range.start === this.range.end);
  }

  /** Whether the hour, day or month of a column still goes on. */
  isNow(label) {
    if (!this.isPeriodOpen()) return false;
    return label.includes(':') ? label.slice(0, 2) === this.#panel.format.time(new Date()).slice(0, 2) : this.today().startsWith(label);
  }

  /** The chosen period still goes on, so more records will follow. */
  isPeriodOpen() {
    return this.range.end >= this.today();
  }

  today() {
    return dayIn(this.#panel.hass.config?.time_zone);
  }

  #yesterday() {
    return new Date(Date.parse(this.today()) - DAY).toISOString().slice(0, 10);
  }

  retry() {
    this.#answer = null;
    this.#readAt = 0;
    this.#panel.render();
    void this.read();
  }

  #key() {
    const { start, end } = this.range;
    return { entry: this.#panel.entry, period: this.asked, start, end, tolerance: this.tolerance };
  }

  async read() {
    const panel = this.#panel;
    if (!panel.admin || !panel.entry || panel.tab !== 'statistics') return;
    const visit = panel.epoch;
    const key = this.#key();
    if (this.#request?.visit === visit && isSame(this.#request.key, key)) return;
    // An earlier device or date range may still be waiting for an answer.
    const request = { visit, key };
    this.#request = request;
    if (this.current) panel.render();
    else setTimeout(() => { if (this.#request === request) panel.render(); }, PATIENCE);
    let answer;
    try {
      answer = await panel.read({
        type: 'cosa_termostat/statistics', entry_id: panel.entry, days: key.period, tolerance: key.tolerance,
        ...(['custom', 'calendar_week', 'calendar_month', 'calendar_year'].includes(key.period) ? { start: key.start, end: key.end } : {}),
      });
    } catch (error) {
      answer = { available: false, failure: reportFailure('reading the statistics', error) };
    }
    if (this.#request !== request) return;
    this.#request = null;
    if (panel.isCurrent(visit) && isSame(key, this.#key())) {
      this.#answer = answer;
      this.#answerFor = key;
      this.#readAt = isPassing(answer?.failure) ? 0 : Date.now();
    }
    if (panel.isConnected && panel.tab === 'statistics') panel.render();
  }

  async clear() {
    const panel = this.#panel;
    const { t: { statistics }, entry, dialogs } = panel;
    const agreed = await dialogs.ask({
      title: statistics.clearQuestion, lines: [statistics.clearNote], confirm: statistics.clear, danger: true,
    });
    if (!agreed || panel.busy || panel.entry !== entry) return;
    const visit = panel.beginWork();
    panel.render();
    try {
      await panel.hass.callWS({ type: 'cosa_termostat/statistics/clear', entry_id: entry, confirm: true });
      if (panel.isCurrent(visit)) {
        this.#answer = null;
        this.#readAt = 0;
        panel.report.forget(); // it was made from the deleted records
        void panel.report.read();
        panel.feedback.say('ok', statistics.cleared, { slot: 'storage', tab: 'statistics' });
        await this.read();
      }
    } catch (error) {
      reportFailure('clearing the statistics', error);
      if (panel.isCurrent(visit)) panel.feedback.say('error', statistics.clearFailed, { slot: 'storage', tab: 'statistics' });
    }
    if (panel.isCurrent(visit)) {
      panel.busy = false;
      panel.render();
    }
  }

  /** For a spreadsheet in the user's language: Turkish ones expect a semicolon and a decimal comma. */
  download(answer) {
    if (this.isReading || this.current !== answer) return;
    const { format, t: { statistics: { csv, notRecorded } } } = this.#panel;
    const parts = wholePeriod(recordedPeriods(answer), answer.without_records)
      .filter(({ label, valid }) => valid || !label.includes(':') || answer.without_records?.includes(label));
    const value = number => (Number.isFinite(number) ? format.plain(number) : '');
    const lines = [
      [csv.period, csv.heating, csv.recorded, csv.room, csv.target],
      ...parts.map(({ label, seconds, valid, room, target }) => [
        label, valid ? value(Math.round(seconds)) : notRecorded, value(Math.round(valid)), value(room), value(target),
      ]),
    ];
    const text = lines.map(line => line.join(format.turkish ? ';' : ',')).join('\r\n');
    const url = URL.createObjectURL(new Blob(['\uFEFF' + text], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `cosa-${this.#fileDates(parts)}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  #fileDates(parts) {
    if (this.asked === 1) return this.today();
    if (this.asked === 'yesterday') return this.#yesterday();
    return [...new Set([parts[0].label, parts.at(-1).label])].join('_');
  }
}

/** Date-only arithmetic in UTC, independent of the browser's zone and daylight-saving changes.
    today is derived from Home Assistant's zone; no future calendar day is queried. */
function validDay(value) {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) && value >= '0001-01-01' &&
    Number.isFinite(Date.parse(value)) && new Date(Date.parse(value)).toISOString().slice(0, 10) === value;
}

function shiftedDay(day, count) {
  const shifted = new Date(Date.parse(day) + count * DAY).toISOString().slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(shifted) && shifted >= '0001-01-01' ? shifted : null;
}

function calendarRange(period, day, today) {
  const anchor = new Date(day + 'T00:00:00Z');
  let start = day, end = day;
  if (period === 7) {
    start = shiftedDay(day, -((anchor.getUTCDay() + 6) % 7));
    end = shiftedDay(start, 6);
  } else if (period === 30 || period === 'year') {
    anchor.setUTCDate(1);
    if (period === 'year') anchor.setUTCMonth(0);
    start = anchor.toISOString().slice(0, 10);
    anchor.setUTCMonth(anchor.getUTCMonth() + (period === 30 ? 1 : 12));
    end = shiftedDay(anchor.toISOString().slice(0, 10), -1);
  }
  return { start, end: end > today ? today : end };
}

const isSame = (a, b) => JSON.stringify(a) === JSON.stringify(b);
export const isEnough = seconds => !Number.isFinite(seconds) || seconds >= ENOUGH;

/** The hours, days or months of an answer that have records. */
export function recordedPeriods(answer) {
  if (!Array.isArray(answer.series)) return [];
  return answer.series.filter(part => typeof part?.label === 'string' && Number.isFinite(part.seconds) && part.valid > 0);
}
