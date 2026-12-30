/* Current-month gas figures stay independent; selected thermal metrics are tied to a calendar range. */
import { isPassing, reportFailure } from './failures.js';

const REFRESH = 10 * 60000;

export class HomeReport {
  #panel;
  #request = null;
  #readAt = 0;
  #answerFor = null;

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

  /** ``fresh``: also the gas of the last minute is read again. */
  async read({ fresh = false } = {}) {
    const panel = this.#panel;
    const key = this.#key();
    if (!panel.admin || !panel.entry || this.#request?.key === key) return;
    const { entry } = panel;
    const { start, end } = panel.stats.range;
    const request = this.#request = { key };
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
    this.answer = answer ?? { available: false };
    if (panel.tab === 'program') panel.render(); // it tells when the home will be warm
    else panel.drawStatistics();
  }
}
