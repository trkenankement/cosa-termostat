/* Commands to the thermostat. One at a time, each sent once: a write is never repeated by itself.
   Only one that was refused unsent, for a new connection with the same state, is asked for again. */
import { reasonOf, reportFailure } from './failures.js';
import { isRunByHomeAssistant } from './view.js';

/** Where the result of an operation appears, see feedback.js. */
const SLOTS = {
  manual_target: 'dial', manual: 'profiles', schedule: 'mode', ventilation_on: 'vent', ventilation_off: 'vent',
  temperature: 'legend', window_detection: 'device', window_duration: 'device', pid_window: 'device',
};
const SHOWS_SENDING_ITSELF = ['manual_target', 'temperature'];

export class Commands {
  #panel;

  constructor(panel) {
    this.#panel = panel;
  }

  isPossible() {
    const { busy, admin, view } = this.#panel;
    return !busy && admin && Boolean(view?.available && view.control);
  }

  async control(operation, parameters = {}, { okText, revision, slot = SLOTS[operation], button = '' } = {}) {
    const panel = this.#panel;
    if (!this.isPossible()) return false;
    if (panel.temperatures.isWaiting()) {
      if (!await panel.temperatures.sendFirst() || !this.isPossible()) return false;
      revision = undefined; // that write made it old
    }
    const { result } = panel.t;
    revision ??= panel.view.revision;
    return this.run(
      { type: 'cosa_termostat/control', revision, operation, ...parameters },
      {
        operation, slot, button,
        seen: revision === panel.view.revision ? settingsOf(panel.view) : null,
        retry: () => this.control(operation, parameters, { okText, slot, button }), // with the state the user sees then
        okText: okText ?? result.confirmed,
        sameText: result.alreadySet,
        value: valueText(panel, parameters),
        wanted: wantedState(panel.view, operation, parameters),
        half: operation === 'manual_target' ? halfState(panel.view, parameters.value) : undefined,
        quiet: SHOWS_SENDING_ITSELF.includes(operation),
      },
    );
  }

  /** Sends ONE command, reads the state at once and says what became of it. */
  async run(message, details) {
    const panel = this.#panel;
    const command = { ...details, tab: panel.tab };
    const visit = panel.beginWork();
    panel.feedback.say('busy', panel.t.common.sending, command);
    panel.render();
    let { result, error } = await this.#send(message, visit);
    if (!panel.isCurrent(visit)) return false;
    if (error?.code === 'stale' && command.seen && panel.view?.revision !== message.revision
      && settingsOf(panel.view) === command.seen) {
      ({ result, error } = await this.#send({ ...message, revision: panel.view.revision }, visit));
      if (!panel.isCurrent(visit)) return false;
    }
    panel.busy = false;
    const code = this.#outcome(result, error);
    const done = ['confirmed', 'already_set'].includes(code);
    if (done) panel.feedback.succeed(code === 'confirmed' ? command.okText : command.sameText, command);
    else panel.feedback.fail(code, command, error?.code);
    panel.render();
    return done;
  }

  /** One request and the state after it. */
  async #send(message, visit) {
    const panel = this.#panel;
    let result = null;
    let error = null;
    try {
      result = await panel.hass.callWS({ ...message, entry_id: panel.entry });
    } catch (reason) {
      error = reason ?? {};
      reportFailure(`the command ${message.operation ?? 'program'}`, error);
    }
    if (panel.isCurrent(visit)) await panel.readAgain(visit);
    return { result, error };
  }

  #outcome(result, error) {
    const pending = this.#panel.isPending();
    if (error) {
      const code = failureCode(error);
      return code === 'lost' && pending ? 'unconfirmed' : code;
    }
    if (result?.conflict === true) return 'conflict';
    if (['confirmed', 'already_set'].includes(result?.result)) return result.result;
    if (result?.pending === true || pending) return 'unconfirmed';
    return result?.result === 'interrupted' ? 'not_applied' : 'failed';
  }
}

/** Every setting the user sees, without readings; null while the thermostat is away. */
function settingsOf(view) {
  if (!view?.available || !view.control) return null;
  const { option, target, target_profile: targetProfile, detection, duration, ventilation, window_detected: open,
    rollback_at: end, program_by_ha: byHa, program_hold: hold, off, capabilities } = view.control;
  return JSON.stringify([view.mode, view.profiles, view.program_revision, view.pid, option, target, targetProfile,
    detection, duration, ventilation, open, end, byHa, hold, off, capabilities]);
}

const isNear = (a, b) => Math.abs(a - b) < 0.05;

// Only the two codes named by the backend say something about the write.
function failureCode(error) {
  if (['stale', 'unconfirmed'].includes(error?.code)) return error.code;
  return { lost: 'lost', notLoaded: 'not_loaded' }[reasonOf(error)] ?? 'failed';
}

/** A new target can take two commands: the temperature of Custom, then the switch to it. Returns a function that tells
    the temperature when only the first one arrived. */
function halfState(before, value) {
  if (before.control.target_profile || isNear(before.profiles.custom, value)) return undefined;
  return view => (isNear(view.profiles.custom, value) && !(view.mode === 'manual' && view.control.option === 'custom') ? value : null);
}

/** A function that tells later whether the device has the requested state after all. */
function wantedState(before, operation, parameters) {
  const permanent = before.control.target_profile;
  return {
    manual_target: view => isNear(permanent ? view.profiles[permanent] : view.control.target, parameters.value),
    manual: view => view.mode === 'manual' && view.control.option === parameters.profile,
    schedule: view => view.mode === 'schedule' || (isRunByHomeAssistant(view) && !view.control.program_hold),
    ventilation_on: view => view.control.ventilation,
    ventilation_off: view => !view.control.ventilation,
    temperature: view => isNear(view.profiles[parameters.profile], parameters.value),
    window_detection: view => view.control.detection === parameters.enabled,
    window_duration: view => view.control.duration === parameters.minutes,
    pid_window: view => isNear(view.pid?.pidWindowLow, parameters.low) && isNear(view.pid?.pidWindowHigh, parameters.high),
  }[operation];
}

/** What a command sets, in words for its button; nothing for a plain on or off. */
function valueText({ format, t }, { value, profile, minutes }) {
  if (value !== undefined) return format.celsius(value);
  if (profile) return t.profile[profile];
  return minutes ? `${minutes} ${t.unit.minutes}` : null;
}
