/* Current-month gas figures stay independent; selected thermal metrics are tied to a calendar range. */
import { isPassing, reportFailure } from './failures.js';

const REFRESH = 10 * 60000;

export class HomeReport {
  #panel;
  #request = null;
  #readAt = 0;
  #answerFor = null;
  #program = null; // what the thermostat ran when the answer was asked for

  answer = null; // null: not read yet

  constructor(panel) {
    this.#panel = panel;
  }

  readyAfter = 60;

  forget() {
    this.readyAfter = 60;
    this.#request = null;
    this.#readAt = 0;
    this.answer = null;
    this.#answerFor = null;
  }

  #key() {
    const { start, end } = this.#panel.stats.range;
    return JSON.stringify([this.#panel.entry, start, end]);
  }

  get selected() {
    return this.#answerFor === this.#key() ? this.answer?.selected : null;
  }

  get isReading() {
    return this.#request !== null;
  }

  /** Nothing was asked yet about what is chosen now. */
  isMissing() {
    return this.#answerFor !== this.#key() && !this.isReading;
  }

  isOld() {
    const key = this.#key();
    return this.#request?.key !== key && (this.#answerFor !== key || Date.now() - this.#readAt >= REFRESH);
  }

  #running() {
    const { rows, profiles, mode } = this.#panel.view ?? {};
    return JSON.stringify([rows, profiles, mode]);
  }

  /** When the home will be warm; nothing after the program or the mode has changed since. */
  get forecast() {
    return this.#program === this.#running() ? this.answer?.forecast : null;
  }

  /** The Program tab shows the forecast: it is read again after a change, after its rise and like all else. */
  isForecastOld() {
    if (this.isReading) return false;
    const passed = this.answer?.forecast?.start <= Date.now() / 1000 && Date.now() - this.#readAt >= 60000;
    return this.isOld() || this.#program !== this.#running() || passed;
  }

  /** ``fresh``: also the gas of the last minute is read again. */
  async read({ fresh = false } = {}) {
    const panel = this.#panel;
    const key = this.#key();
    if (!panel.admin || !panel.entry || this.#request?.key === key) return;
    const { entry } = panel;
    const { start, end } = panel.stats.range;
    const request = this.#request = { key };
    const program = this.#running();
    let answer;
    try {
      answer = await panel.read({ type: 'cosa_termostat/home_report', entry_id: entry, start, end, ...(fresh && { fresh }) });
    } catch (error) {
      answer = { available: false, failure: reportFailure('reading the heat report', error) };
    }
    if (this.#request !== request) return; // a different interval, device or user meanwhile
    this.#request = null;
    this.#readAt = isPassing(answer?.failure) ? 0 : Date.now();
    this.#answerFor = key;
    this.#program = program;
    this.answer = answer ?? { available: false };
    if (panel.tab === 'program') panel.render(); // it tells when the home will be warm
    else panel.drawStatistics();
  }
}
