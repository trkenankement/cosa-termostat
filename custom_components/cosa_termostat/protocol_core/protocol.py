"""Commands for the thermostat and their confirmation by its own fresh reports.

Pure rules: no network, no credentials, and no state is changed in advance.
``runtime.py`` supplies the reports of the authenticated session, a coherent
snapshot and the durable marker of an unconfirmed command.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import math
import re
from types import MappingProxyType
from typing import Any, Mapping, TypeGuard

PROFILES = ('home', 'sleep', 'away', 'custom')
PROFILE_CODES = MappingProxyType(dict(zip(PROFILES, '2345')))
CODE_PROFILES = MappingProxyType({v: k for k, v in PROFILE_CODES.items()})
DURATIONS = (15, 30, 45, 60, 75, 90)
# Vendor app limits for Cosa v5 (temperatureSetMin/Max/Interval in app 5.112.0).
MIN_TEMP = 5.0
MAX_TEMP = 32.0
TEMP_STEP = 0.1
DEFAULT_DURATION = 15
ON_BATTERY = ('battery', 'unplugged', 'discharging')
# Sent by the thermostat with its own reports, not when it connects.
BATTERY = {'batteryChargeRatio': (0, 100), 'batteryVoltage': (0, 10)}
POWER_SOURCES = ('battery', 'usb', 'adapter', 'plugged', 'unplugged', 'mains', 'charging', 'discharging')
NORMAL_MODES = ('manual', 'schedule')  # the thermostat takes settings
ROLLBACK_MODES = (*NORMAL_MODES, 'station', 'auto')  # what the thermostat itself goes back to after ventilation
READ_MODES = (*ROLLBACK_MODES, 'ventilation', 'turbo')
OFF = 'frozen'  # the option of manual mode while the heating is switched off; read only
HEATING = ('on', 'level1', 'level2', 'level3')  # combiState while the boiler is asked for heat
PAIRED = ('connected', 'paired')  # pairState while the control unit hears the thermostat
UNPAIRED = ('connectionLost', 'disconnected', 'unknown', 'unpaired')
CONTROL_FIELDS = frozenset(('mode', 'option', 'operationMode', 'targetTemperature'))
TEMPERATURE_FIELDS = MappingProxyType({k: k + 'Temperature' for k in PROFILES})
BAND_FIELDS = ('pidWindowLow', 'pidWindowHigh')
WINDOW_FIELDS = ('openWindowEnable', 'openWindowDuration', 'openWindowState')
ROLLBACK_FIELDS = ('rollback', 'rollbackAt')
# Everything a command can change, named as in the startup ``config``.
SETTING_FIELDS = frozenset(
    (*CONTROL_FIELDS, *TEMPERATURE_FIELDS.values(), *BAND_FIELDS, *WINDOW_FIELDS, *ROLLBACK_FIELDS, 'schedule')
)


def number(v: Any, lo: float, hi: float) -> TypeGuard[float]:
    return type(v) in (int, float) and lo <= v <= hi and math.isfinite(v)


def same_temp(a: Any, b: Any) -> bool:
    return number(a, -30, 60) and number(b, -30, 60) and abs(a - b) < 0.005


def timestamp(now: datetime) -> str:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return now.astimezone(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not 1 <= len(value) <= 64:
        raise ValueError('invalid timestamp')
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError('timezone-aware timestamp required')
        return result.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError('invalid timestamp') from None


@dataclass(frozen=True, repr=False)
class DeviceIdentity:
    endpoint: str
    receiver: str
    node: str

    def __post_init__(self) -> None:
        if not all(
            isinstance(v, str) and re.fullmatch(r'[a-f0-9]{24}', v) for v in (self.endpoint, self.receiver, self.node)
        ):
            raise ValueError('invalid 24-character device identity')

    @property
    def control_topic(self) -> str:
        return '/endpoint/' + self.endpoint

    @property
    def telemetry_topic(self) -> str:
        return '/telemetry/' + self.endpoint

    def receiver_echo(self, data: Mapping[str, Any]) -> bool:
        return (
            data.get('endpoint') == self.endpoint
            and 'node' not in data
            and data.get('device', self.receiver) == self.receiver
            and data.get('currentMaster', self.receiver) == self.receiver
        )

    def node_or_receiver(self, data: Mapping[str, Any]) -> bool:
        return (
            data.get('endpoint') == self.endpoint
            and data.get('node', self.node) == self.node
            and data.get('device', self.receiver) in (self.receiver, self.node)
            and data.get('currentMaster', self.receiver) == self.receiver
        )


@dataclass(frozen=True, repr=False)
class WeeklyProgram:
    """Seven rows from Monday to Sunday, each with 96 consecutive 15-minute slots."""

    rows: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            type(self.rows) is not tuple
            or len(self.rows) != 7
            or not all(isinstance(row, str) and re.fullmatch(r'[0-9]{96}', row) for row in self.rows)
        ):
            raise ValueError('expected seven 96-digit rows')

    @classmethod
    def decode(cls, value: Any) -> WeeklyProgram:
        if not isinstance(value, str):
            raise ValueError('program must be a string')
        return cls(tuple(value.split(',')))

    def encode(self) -> str:
        return ','.join(self.rows)

    def profile_at(self, day: int, slot: int) -> str | None:
        self._index(day, slot)
        return CODE_PROFILES.get(self.rows[day][slot])

    def next_change(self, day: int, slot: int) -> tuple[int, int, str] | None:
        """(day, slot, profile) of the first change after this slot, within a week."""
        self._index(day, slot)
        codes = ''.join(self.rows)
        now = day * 96 + slot
        for offset in range(1, len(codes)):
            later = (now + offset) % len(codes)
            if codes[later] != codes[now]:
                profile = CODE_PROFILES.get(codes[later])
                return None if profile is None else (*divmod(later, 96), profile)
        return None

    @classmethod
    def preset(cls, number: Any) -> WeeklyProgram | None:
        """A ready-made program of the thermostat (menu P02), or None."""
        return PRESET_PROGRAMS.get(number) if type(number) is int else None

    @staticmethod
    def _index(day: int, slot: int) -> None:
        if type(day) is not int or type(slot) is not int or not 0 <= day < 7 or not 0 <= slot < 96:
            raise ValueError('invalid day or 15-minute slot')


def _day(*changes: tuple[int, str]) -> str:
    """One row from the hours at which a profile begins; the first is 0."""
    ends = [hour for hour, _profile in changes[1:]] + [24]
    return ''.join(PROFILE_CODES[profile] * 4 * (end - start) for (start, profile), end in zip(changes, ends))


_WEEKEND = _day((0, 'sleep'), (9, 'home'))
# The device names these by number only and keeps its own program meanwhile.
PRESET_PROGRAMS = MappingProxyType(
    {
        1: WeeklyProgram((_day((0, 'sleep'), (7, 'away'), (18, 'home')),) * 5 + (_WEEKEND,) * 2),
        2: WeeklyProgram((_day((0, 'sleep'), (7, 'home'), (9, 'away'), (18, 'home')),) * 5 + (_WEEKEND,) * 2),
        3: WeeklyProgram((_day((0, 'sleep'), (7, 'home')),) * 7),
    }
)
OWN_PROGRAM = 4  # schedulePresetType of the user's own program


@dataclass(frozen=True, repr=False)
class Snapshot:
    """A gateway-supplied confirmed snapshot, never constructed from partial mode deltas."""

    mode: str
    option: str
    operation_mode: str
    target: float | None  # None while the heating is off, and in turbo when it reports none
    profiles: Mapping[str, float]
    program: WeeklyProgram
    open_window_enabled: bool
    open_window_duration: int
    open_window_state: bool
    child_lock: bool | None
    rollback: Mapping[str, str] | None = None
    rollback_at: str | None = None
    program_preset: int | None = None  # the ready-made program that ``program`` is, if it is one

    def __post_init__(self) -> None:
        if (
            self.mode not in READ_MODES
            or self.option not in (*PROFILES, OFF)
            or (self.option == OFF and self.mode not in ('manual', 'ventilation', 'turbo'))
            or self.operation_mode != 'heating'
        ):
            raise ValueError('unknown operating state')
        if set(self.profiles) != set(PROFILES) or not all(
            number(x, MIN_TEMP, MAX_TEMP) for x in self.profiles.values()
        ):
            raise ValueError('profile outside device 5-32 C range')
        # In manual/schedule the active target is the active profile value.
        # ``station``/``auto`` (seen after power-on) report their own target.
        if self.option == OFF or (self.mode == 'turbo' and not number(self.target, MIN_TEMP, MAX_TEMP)):
            object.__setattr__(self, 'target', None)  # there is nothing to heat to, whatever is reported
        elif self.mode in NORMAL_MODES and not same_temp(self.target, self.profiles[self.option]):
            raise ValueError('inconsistent active target')
        elif not number(self.target, MIN_TEMP, MAX_TEMP):
            raise ValueError('target outside device 5-32 C range')
        if (
            type(self.open_window_enabled) is not bool
            or type(self.open_window_state) is not bool
            or self.child_lock is not None
            and type(self.child_lock) is not bool
        ):
            raise ValueError('invalid boolean telemetry')
        if type(self.open_window_duration) is not int or self.open_window_duration not in DURATIONS:
            raise ValueError('invalid ventilation duration')
        object.__setattr__(self, 'profiles', MappingProxyType(dict(self.profiles)))
        if self.rollback is not None:
            object.__setattr__(self, 'rollback', MappingProxyType(dict(self.rollback)))

    @property
    def off(self) -> bool:
        """The heating was switched off on the thermostat."""
        return self.mode == 'manual' and self.option == OFF

    @property
    def window_open(self) -> bool:
        """The heating stands still because of an open window. A report while the
        detection is off changes nothing on the device, so it locks nothing."""
        return self.open_window_enabled and self.open_window_state

    @property
    def interrupted(self) -> bool:
        return bool(self.window_open or self.rollback or self.rollback_at)

    @property
    def normal(self) -> bool:
        """The thermostat heats to a profile or its program and takes settings."""
        return self.mode in NORMAL_MODES and not self.off and not self.interrupted

    @property
    def can_change_mode(self) -> bool:
        """Also out of ``station`` and ``auto`` (e.g. after the Wi-Fi setup) and
        when the heating is off; ventilation, turbo and an open window block."""
        return self.mode in ROLLBACK_MODES and not self.interrupted

    def require_normal(self) -> None:
        if not self.normal:
            raise ValueError('normal manual/schedule state required')


@dataclass(frozen=True, repr=False)
class Command:
    """Only the explicit builders below should construct these objects."""

    kind: str
    payload: bytes
    expected: bytes

    def updates(self) -> dict[str, Any]:
        return json.loads(self.payload)['updates']

    def expectation(self) -> dict[str, Any]:
        return json.loads(self.expected)


def _command(kind: str, updates: dict[str, Any], expected: dict[str, Any]) -> Command:
    def encode(x: Any) -> bytes:
        return json.dumps(x, separators=(',', ':'), allow_nan=False).encode('utf-8')

    return Command(kind, encode({'action': 'updates', 'updates': updates}), encode(expected))


def mode_command(s: Snapshot, mode: str, option: str | None = None) -> Command:
    if not s.can_change_mode:
        raise ValueError('normal manual/schedule state required')
    if (
        mode not in NORMAL_MODES
        or (mode == 'manual' and option not in PROFILES)
        or (mode == 'schedule' and option is not None)
    ):
        raise ValueError('manual with a profile, or schedule')
    u = {
        'mode': mode,
        'previousOption': s.option,
        'previousMode': s.mode,
        'previousOperationMode': 'heating',
        'rollback': None,
        'rollbackAt': None,
    }
    if mode == 'manual':
        u['option'] = option
    return _command('mode', u, {'mode': mode, 'option': option, 'profiles': dict(s.profiles)})


def can_adjust_manual_target(s: Snapshot) -> bool:
    """The target temperature can be changed: normal heating and a known program."""
    return s.normal and set(''.join(s.program.rows)) <= set(CODE_PROFILES)


def target_profile(s: Snapshot) -> str | None:
    """The profile whose temperature a new target changes permanently.

    ``None`` while the weekly program does not use Custom: Custom then takes
    the new target and the device switches to manual. Otherwise a changed
    Custom would also change the program, so the active profile is changed.
    """
    custom_in_use = PROFILE_CODES['custom'] in ''.join(s.program.rows) or (
        s.mode == 'schedule' and s.option == 'custom'
    )
    return s.option if custom_in_use else None


def temperature_command(s: Snapshot, profile: str, value: float, now: datetime) -> Command:
    s.require_normal()
    if profile not in PROFILES or not number(value, MIN_TEMP, MAX_TEMP):
        raise ValueError('one profile, 5-32 C')
    value = round(round(value / TEMP_STEP) * TEMP_STEP, 1)
    p = dict(s.profiles)
    p[profile] = value
    u: dict[str, Any] = {k + 'Temperature': p[k] for k in PROFILES}
    u['updatedAt'] = timestamp(now)
    return _command('profiles', u, {'mode': s.mode, 'option': s.option, 'profiles': p})


def program_command(s: Snapshot, program: WeeklyProgram) -> Command:
    """The device always receives the complete 7x96 program string.

    Editing is independent of the active manual/schedule mode. ``schedulePresetType``
    makes it the user's own program, so a ready-made one is left to the thermostat.
    """
    s.require_normal()
    if s.program_preset is not None:
        raise ValueError('a ready-made program is selected on the thermostat')
    if set(s.program.encode().replace(',', '') + program.encode().replace(',', '')) - set(CODE_PROFILES):
        raise ValueError('unsupported program code')
    if program == s.program:
        raise ValueError('program unchanged')
    return _command(
        'program',
        {'schedule': program.encode(), 'schedulePresetType': OWN_PROGRAM},
        {'schedule': program.encode(), 'schedulePresetType': OWN_PROGRAM},
    )


def detection_command(s: Snapshot, enabled: bool) -> Command:
    s.require_normal()
    if type(enabled) is not bool:
        raise ValueError('boolean required')
    return _command('setting', {'openWindowEnable': enabled}, {'openWindowEnable': enabled})


def duration_command(s: Snapshot, minutes: int = DEFAULT_DURATION) -> Command:
    s.require_normal()
    if type(minutes) is not int or minutes not in DURATIONS:
        raise ValueError('duration must be 15/30/45/60/75/90 minutes')
    return _command('setting', {'openWindowDuration': minutes}, {'openWindowDuration': minutes})


PID_MIN, PID_MAX = 0.1, 1.0  # K; the factory setting is 0.2


def pid_value(v: Any) -> bool:
    return number(v, PID_MIN, PID_MAX) and abs(round(v * 10) - v * 10) < 1e-6


def pid_command(
    s: Snapshot, combi: Mapping[str, Any] | None, low: float, high: float, fallback: Mapping[str, Any] | None = None
) -> Command:
    """Thermostat on/off band (combiSettings.pidWindowLow/High), 0.1 K steps.

    The whole combiSettings object is sent, so a device that replaces the
    object cannot lose heating/cooling: each flag as the device reported it in
    this session, else as the startup config gave it (``fallback``; the device
    does not report ``cooling`` in telemetry). Confirmed only by the device's
    own echo of the band and of the flags it reports.
    """
    s.require_normal()
    if not isinstance(combi, Mapping) or type(combi.get('heating')) is not bool:
        raise ValueError('current combiSettings not reported in this session')
    fallback = fallback if isinstance(fallback, Mapping) else {}
    flags = {k: combi[k] if type(combi.get(k)) is bool else fallback.get(k) for k in ('heating', 'cooling')}
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError('heating/cooling unknown')
    # Both values go together: 0 is only sent back when the device itself has it.
    unchanged = low == 0 and type(low) in (int, float) and same_temp(combi.get('pidWindowLow'), 0)
    if not ((pid_value(low) or unchanged) and pid_value(high)):
        raise ValueError('band 0.1-1.0 K in 0.1 K steps')
    low, high = float(round(low, 1)), float(round(high, 1))
    settings = {**flags, 'pidWindowLow': low, 'pidWindowHigh': high}
    expected = {k: v for k, v in settings.items() if k not in flags or type(combi.get(k)) is bool}
    return _command('combi', {'combiSettings': settings}, expected)


def combi_matches(combi: Mapping[str, Any] | None, expected: Mapping[str, Any]) -> bool:
    if not isinstance(combi, Mapping):
        return False
    return all(
        (type(combi.get(k)) is bool and combi[k] == v) if type(v) is bool else same_temp(combi.get(k), v)
        for k, v in expected.items()
    )


def can_start_ventilation(s: Snapshot) -> bool:
    return s.normal and s.open_window_enabled


def ventilation_start(s: Snapshot, now: datetime, *, clock_offset: int = 0) -> Command:
    if not can_start_ventilation(s):
        raise ValueError('ventilation requires normal manual or weekly mode and enabled detection')
    rollback = {'mode': s.mode, 'option': s.option}
    # A fast receiver reaches an absolute deadline early. Keep the HA estimate
    # separate from the wire time and from the receiver's rounded echo.
    end = now + timedelta(minutes=s.open_window_duration)
    u = {
        'mode': 'ventilation',
        'option': s.option,
        'previousMode': s.mode,
        'previousOption': s.option,
        'previousOperationMode': 'heating',
        'rollback': rollback,
        'rollbackAt': timestamp(end + timedelta(seconds=clock_offset)),
    }
    return _command(
        'ventilation_on',
        u,
        {
            'mode': 'ventilation',
            'option': s.option,
            'rollback': rollback,
            'requested_rollbackAt': u['rollbackAt'],
            'ha_end': timestamp(end),
        },
    )


def valid_rollback(back: object) -> TypeGuard[dict[str, str]]:
    """The device can choose the profile itself when resuming a program."""
    if not isinstance(back, dict):
        return False
    if set(back) == {'mode'}:
        return back['mode'] in ('schedule', 'auto')
    if set(back) != {'mode', 'option'}:
        return False
    return (back['mode'] in ROLLBACK_MODES and back['option'] in PROFILES) or back == {'mode': 'manual', 'option': OFF}


def can_stop_ventilation(s: Snapshot) -> bool:
    return (
        s.mode == 'ventilation'
        and s.rollback is not None
        and s.rollback.get('mode') in NORMAL_MODES
        and valid_rollback(dict(s.rollback))
        # Switching the heating off is not a command of ours; the device returns to it by itself.
        and s.rollback.get('option') != OFF
    )


def ventilation_stop(s: Snapshot) -> Command:
    if s.rollback is None or not can_stop_ventilation(s):
        raise ValueError('confirmed ventilation return state required')
    mode, option = s.rollback['mode'], s.rollback.get('option')
    u = {
        'mode': mode,
        'previousMode': 'ventilation',
        'previousOption': s.option,
        'previousOperationMode': 'heating',
        'rollback': None,
        'rollbackAt': None,
    }
    # The device selects the current slot on return to schedule, which can
    # differ from the slot saved when ventilation began.
    if mode == 'manual':
        u['option'] = option
    return _command(
        'ventilation_off',
        u,
        {
            'mode': mode,
            'option': option if mode == 'manual' else None,
            'profiles': dict(s.profiles),
            'schedule': s.program.encode(),
            'detection': s.open_window_enabled,
        },
    )


def ventilation_return_matches(expected: Mapping[str, Any], option: Any, target: Any) -> bool:
    return (
        isinstance(option, str)
        and option in PROFILES
        and (expected['option'] is None or option == expected['option'])
        and same_temp(target, expected['profiles'][option])
    )


@dataclass(frozen=True, repr=False)
class Telemetry:
    session: str
    sequence: int
    topic: str
    action: str
    data: Mapping[str, Any]


def written_fields(command: Command, base: Snapshot) -> frozenset[str]:
    """SETTING_FIELDS that a command sent in state ``base`` may have changed."""
    expected, kind = command.expectation(), command.kind
    if kind == 'program':
        return frozenset(('schedule',))
    if kind == 'setting':
        return frozenset(expected)
    if kind == 'combi':
        return frozenset(BAND_FIELDS)
    if kind == 'mode':
        return CONTROL_FIELDS
    if kind in ('ventilation_on', 'ventilation_off'):
        return CONTROL_FIELDS | set(ROLLBACK_FIELDS)
    if kind == 'profiles':
        changed = [k for k in PROFILES if not same_temp(expected['profiles'][k], base.profiles[k])]
        target = ('targetTemperature',) if base.option in changed else ()
        return frozenset((*(TEMPERATURE_FIELDS[k] for k in changed), *target))
    return SETTING_FIELDS


def reported_fields(identity: DeviceIdentity, action: str, data: Mapping[str, Any]) -> frozenset[str]:
    """SETTING_FIELDS whose current value this device message states."""
    if action == 'deviceSetTemp':
        temperatures = data.get('targetTemperatures')
        if isinstance(temperatures, Mapping) and all(number(temperatures.get(k), MIN_TEMP, MAX_TEMP) for k in PROFILES):
            return frozenset(TEMPERATURE_FIELDS.values())
        return frozenset()
    if action != 'telemetries' or not identity.receiver_echo(data):
        return frozenset()
    fields = {k for k in (*WINDOW_FIELDS, *ROLLBACK_FIELDS, 'schedule') if k in data}
    if CONTROL_FIELDS <= data.keys():  # a partial control report is not a coherent state
        fields |= CONTROL_FIELDS
    if isinstance(data.get('combiSettings'), Mapping):
        fields |= {k for k in BAND_FIELDS if k in data['combiSettings']}
    return frozenset(fields)


def sensor_projection(identity: DeviceIdentity, event: Telemetry) -> dict[str, Any]:
    """childLock is read-only: the receiver ignores it as a write; it is set on the thermostat (menu P04)."""
    if (
        event.topic != identity.telemetry_topic
        or event.action != 'telemetries'
        or not identity.node_or_receiver(event.data)
    ):
        return {}
    d = event.data
    out: dict[str, Any] = {}
    for key, lo, hi in (('temperature', -30, 60), ('humidity', 0, 100), ('rssi', -150, 0)):
        if number(d.get(key), lo, hi):
            out[key] = d[key]
    for key, bounds in BATTERY.items():
        if number(d.get(key), *bounds):
            out[key] = d[key]
    for key in ('childLock', 'openWindowState'):
        if type(d.get(key)) is bool:
            out[key] = d[key]
    # Store only bounded known enum values; do not expose arbitrary strings
    # supplied by a peer as HA sensor state/attributes.
    enums = {
        'powerSource': POWER_SOURCES,
        'combiState': (*HEATING, 'off'),
        'pairState': ('connected', 'disconnected', 'connectionLost', 'unknown', 'paired', 'unpaired', 'pairing'),
        'failState': ('true', 'false'),
    }
    for key, allowed in enums.items():
        if isinstance(d.get(key), str) and d[key] in allowed:
            out[key] = d[key]
    return out


class Confirmation:
    """Whether the thermostat itself has reported what a command asked for.

    ``Controller`` stores the pending marker before sending, sends one command
    at a time, reads the whole state back and never repeats an uncertain one.
    """

    def __init__(self, identity: DeviceIdentity, command: Command, session: str, after: int):
        self.identity = identity
        self.command = command
        self.session = session
        self.after = after
        self.control_echo = False
        self.profile_echo = False
        self.observed_rollback_at: str | None = None

    def observe(self, e: Telemetry) -> bool:
        if e.session != self.session or e.sequence <= self.after or e.topic != self.identity.telemetry_topic:
            return self.complete
        x, d, kind = self.command.expectation(), e.data, self.command.kind
        if e.action == 'deviceSetTemp' and kind in ('mode', 'profiles'):
            # deviceSetTemp belongs to the endpoint of the topic and may name none.
            if 'endpoint' in d and d['endpoint'] != self.identity.endpoint:
                return self.complete
            p = d.get('targetTemperatures')
            if isinstance(p, Mapping):
                self.profile_echo |= all(same_temp(p.get(k), x['profiles'][k]) for k in PROFILES)
            return self.complete
        if e.action != 'telemetries' or not self.identity.receiver_echo(d):
            return self.complete
        if kind in ('mode', 'profiles'):
            opt = d.get('option')
            self.control_echo |= (
                CONTROL_FIELDS <= d.keys()
                and d.get('mode') == x['mode']
                and d.get('operationMode') == 'heating'
                and opt in PROFILES
                and (x['option'] is None or opt == x['option'])
                and same_temp(d.get('targetTemperature'), x['profiles'][opt])
            )
        elif kind == 'combi':
            self.control_echo |= combi_matches(d.get('combiSettings'), x)
        elif kind in ('program', 'setting'):
            self.control_echo |= all(k in d and type(d[k]) is type(v) and d[k] == v for k, v in x.items())
        elif kind == 'ventilation_on':
            if d.get('mode') == x['mode'] and d.get('option') == x['option'] and d.get('rollback') == x['rollback']:
                try:
                    parse_timestamp(d.get('rollbackAt'))
                except (ValueError, TypeError):
                    pass
                else:
                    self.observed_rollback_at = d['rollbackAt']
                    self.control_echo = True
        elif kind == 'ventilation_off':
            self.control_echo |= (
                d.get('mode') == x['mode']
                and ventilation_return_matches(x, d.get('option'), d.get('targetTemperature'))
                and d.get('operationMode') == 'heating'
                and (d.get('openWindowState') is False or x['detection'] is False)
                and 'rollback' in d
                and d['rollback'] in ({}, None)
                and 'rollbackAt' in d
                and d['rollbackAt'] in ('', None)
            )
        return self.complete

    @property
    def complete(self) -> bool:
        return self.control_echo and (self.profile_echo if self.command.kind in ('mode', 'profiles') else True)

    @property
    def timer_delta_seconds(self) -> float | None:
        if self.observed_rollback_at is None:
            return None
        return (
            parse_timestamp(self.observed_rollback_at)
            - parse_timestamp(self.command.expectation()['requested_rollbackAt'])
        ).total_seconds()
