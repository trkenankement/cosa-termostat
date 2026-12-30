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

  isOld() {
    const key = this.#key();
    return this.#request?.key !== key && (this.#answerFor !== key || Date.now() - this.#readAt >= REFRESH);
  }

  async read() {
    const panel = this.#panel;
    const key = this.#key();
    if (!panel.admin || !panel.entry || panel.tab !== 'statistics' || this.#request?.key === key) return;
    const { entry } = panel;
    const { start, end } = panel.stats.range;
    const request = this.#request = { key };
    let answer;
    try {
      answer = await panel.read({ type: 'cosa_termostat/home_report', entry_id: entry, start, end });
    } catch (error) {
      answer = { available: false, failure: reportFailure('reading the heat report', error) };
    }
    if (this.#request !== request) return; // a different interval, device or user meanwhile
    this.#request = null;
    this.#readAt = isPassing(answer?.failure) ? 0 : Date.now();
    this.#answerFor = key;
    this.answer = answer ?? { available: false };
    const { stats } = panel;
    const statisticsFollow = stats.isReading && !stats.current; // they draw the page themselves, within a moment
    if (panel.isConnected && panel.tab === 'statistics' && !statisticsFollow) panel.render();
  }
}
