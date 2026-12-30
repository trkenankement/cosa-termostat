"""Startup template of an entry and the messages sent on every connection.

The device expects, on every MQTT connection, what the vendor server sends:
``config`` after it subscribes to its control topic, ``subscription`` on the
subscription topic, and ``nodeSetup`` in reply to the thermostat's node
request. The weekly ``configSchedule`` is not sent: the device keeps and
reports its own program. The ``config`` is rebuilt for each connection from the
entry's stored template overlaid with the device's own last reported state, so
a reconnect re-states the device's current settings instead of an old snapshot.
"""

from __future__ import annotations

import time as _time

from copy import deepcopy
import json
import re
import secrets
from typing import Any, Collection, Mapping

from . import protocol as p

_MAC = re.compile(r'[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}')
_VERSION = re.compile(r'[0-9A-Za-z][0-9A-Za-z._+-]{0,31}')


def _encode(obj: Any) -> bytes:
    return json.dumps(obj, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def fresh_template(time_zone: str, mac: str | None = None, *, token=secrets.token_hex) -> dict[str, Any]:
    """Startup template for a new or factory-reset device, generated locally (no account).

    Endpoint, receiver and thermostat ids are random: the device is told the endpoint id in
    ``/configure`` and takes the receiver id from the first ``config``. The thermostat's own
    hardware identity is learned from its first ``nodeSetup`` request. No location and no
    schedule are sent; the device keeps its own program and reports its own state.

    The receiver version, hardware and MAC in ``config`` are placeholders the device accepts;
    they are not what the device runs. The thermostat's firmware version is learned from its
    ``nodeSetup`` request like its MAC and serial number.
    """
    endpoint_id, receiver, node_id = token(12), token(12), token(12)
    mac = mac if isinstance(mac, str) and _MAC.fullmatch(mac) else '00:00:00:00:00:00'
    config = {
        'action': 'config',
        'device': {'id': receiver, 'macAddress': mac, 'version': '3.4.0', 'hardwareVersion': 'KKU1_230V'},
        'endpoint': {
            'homeTemperature': 21.0,
            'sleepTemperature': 18.0,
            'awayTemperature': 16.0,
            'customTemperature': 23.0,
            'targetTemperature': 21.0,
            'rollback': {},
            'rollbackAt': None,
            'option': 'home',
            'mode': 'schedule',
            'operationMode': 'heating',
            'schedulePresetType': 4,
            'openWindowDuration': 15,
            'openWindowEnable': True,
            'openWindowState': False,
            'timeZone': time_zone,
            'combiSettings': {'heating': True, 'cooling': False, 'pidWindowHigh': 0.2, 'pidWindowLow': 0.2},
        },
    }
    node = {
        'endpoint': endpoint_id,
        'id': node_id,
        'device': receiver,
        'macAddress': '00:00:00:00:00:00',
        'serialNo': 'pending',
        'name': 'thermostat',
        'version': '3.4.0',
        'details': None,
    }
    return {
        'identity': {'endpoint': endpoint_id, 'receiver': receiver, 'node': node_id},
        'config': config,
        'nodeSetup': {'action': 'nodeSetup', 'node': node},
        'subscription': {'action': 'subscription', 'updates': {'combi': {'subscriptionLength': -1}}},
    }


# Fields copied from the device's own telemetry into the next ``config``.
_CONTROL = (
    'mode',
    'option',
    'operationMode',
    'targetTemperature',
    'rollback',
    'rollbackAt',
    'openWindowEnable',
    'openWindowDuration',
    'openWindowState',
    'schedulePresetType',
)
_PROFILE_KEYS = {k: k + 'Temperature' for k in p.PROFILES}
_SMALL_JSON = 512  # bytes; any single stored value larger than this is not replayed


def _valid(key: str, value: Any) -> bool:
    """Shape check for values that are stored and re-sent in every ``config``.

    The device (or a stale file) must not be able to grow the startup packet past
    the wire limit or replay wrong types on every reconnect.
    """
    if key in ('openWindowEnable', 'openWindowState'):
        return type(value) is bool
    if key in ('openWindowDuration', 'schedulePresetType'):
        return type(value) is int and 0 <= value <= 1440
    if key == 'targetTemperature' or key in _PROFILE_KEYS.values():
        return p.number(value, 5, 35)
    if key in ('mode', 'option', 'operationMode', 'rollbackAt'):
        return value is None or (isinstance(value, str) and len(value) <= 64)
    if key in ('heating', 'cooling'):  # combiSettings members
        return type(value) is bool
    if key in ('pidWindowLow', 'pidWindowHigh'):
        return p.number(value, 0, 5)
    if key == 'combiSettings':
        return isinstance(value, Mapping) and all(
            _valid(k, v) for k, v in value.items() if k in ('heating', 'cooling', 'pidWindowLow', 'pidWindowHigh')
        )
    try:
        return len(_encode(value)) <= _SMALL_JSON  # rollback, combiSettings members
    except (TypeError, ValueError):
        return False


def _valid_node(node: Any) -> bool:
    return (
        isinstance(node, Mapping)
        and isinstance(node.get('macAddress'), str)
        and bool(_MAC.fullmatch(node['macAddress']))
        and isinstance(node.get('serialNo'), str)
        and 0 < len(node['serialNo']) <= 64
    )


class DeviceState:
    """Last device-reported settings, persisted by the HA layer (no sensors)."""

    def __init__(self, identity: p.DeviceIdentity, stored: Mapping[str, Any] | None = None):
        self.identity = identity
        self.endpoint: dict[str, Any] = {}
        if isinstance(stored, Mapping) and isinstance(stored.get('endpoint'), Mapping):
            for key, value in stored['endpoint'].items():
                if (key in _CONTROL or key in _PROFILE_KEYS.values() or key == 'combiSettings') and _valid(key, value):
                    self.endpoint[key] = deepcopy(value)
        self.extra: dict[str, Any] = {}
        # Thermostat hardware identity learned from its first nodeSetup request (fresh-device setup).
        self.node: dict[str, str] | None = None
        if isinstance(stored, Mapping) and _valid_node(stored.get('node')):
            self.node = {k: stored['node'][k] for k in ('macAddress', 'serialNo')}
            version = stored['node'].get('version')
            if isinstance(version, str) and _VERSION.fullmatch(version):
                self.node['version'] = version
        # Settings that a sent but unconfirmed command may have changed; the
        # marker itself is in pending.json.
        names = stored.get('unconfirmed') if isinstance(stored, Mapping) else None
        self.unconfirmed = (
            frozenset(name for name in names if isinstance(name, str)) & p.SETTING_FIELDS
            if isinstance(names, list)
            else frozenset()
        )

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {'version': 1, 'endpoint': deepcopy(self.endpoint)}
        if self.node:
            out['node'] = dict(self.node)
        if self.unconfirmed:
            out['unconfirmed'] = sorted(self.unconfirmed)
        return out

    def update(self, action: str, data: Mapping[str, Any]) -> bool:
        before = deepcopy(self.endpoint)
        if action == 'deviceSetTemp':
            temps = data.get('targetTemperatures')
            if isinstance(temps, Mapping) and all(p.number(temps.get(k), 5, 35) for k in p.PROFILES):
                for profile, key in _PROFILE_KEYS.items():
                    self.endpoint[key] = temps[profile]
        elif action == 'telemetries' and self.identity.receiver_echo(data):
            for key in _CONTROL:
                if key in data:
                    value = data[key]
                    if key == 'rollbackAt' and value == '':
                        value = None
                    if _valid(key, value):
                        self.endpoint[key] = deepcopy(value)
            if isinstance(data.get('combiSettings'), Mapping):
                merged = dict(self.endpoint.get('combiSettings') or {})
                for key in ('heating', 'cooling', 'pidWindowLow', 'pidWindowHigh'):
                    if (
                        key in data['combiSettings']
                        and data['combiSettings'][key] is not None
                        and _valid(key, data['combiSettings'][key])
                    ):
                        merged[key] = data['combiSettings'][key]
                self.endpoint['combiSettings'] = merged
            prev_time = self.extra.get('time')
            for key in ('hasTime', 'time', 'calibration'):
                if key in data:
                    self.extra[key] = data[key]
            if 'time' in data and data['time'] != prev_time:
                # The device re-reports the same clock value in routine telemetry,
                # not only on connect. Re-anchor the reception moment only when the
                # value actually changes, so the offset to the HA clock stays fixed
                # within a session instead of drifting ~1 s per second.
                self.extra['time_received'] = _time.time()
        return self.endpoint != before


def _rollback_elapsed(value: Any) -> bool:
    """True when a stored ``rollbackAt`` lies in the past."""
    try:
        return p.parse_timestamp(value) <= p.datetime.now(p.timezone.utc)
    except (ValueError, AttributeError, TypeError):
        return False


class AutoStartup:
    """Startup provider for one enrolled device (template + live overlay)."""

    def __init__(self, template: Mapping[str, Any], state: DeviceState):
        self.identity = p.DeviceIdentity(**template['identity'])
        if state.identity != self.identity:
            raise ValueError('state identity mismatch')
        self.template, self.state = template, state
        self.learned = False
        self.subscription_topic = '/subscription/' + self.identity.receiver

    def combi_settings(self) -> dict[str, Any]:
        """combiSettings exactly as the startup ``config`` gives them to the device."""
        base = self.template['config']['endpoint'].get('combiSettings')
        stored = self.state.endpoint.get('combiSettings')
        return {**(base if isinstance(base, Mapping) else {}), **(stored if isinstance(stored, Mapping) else {})}

    def config(self, unknown: Collection[str] = ()) -> bytes:
        """The startup ``config`` with the settings the device reported last.

        ``unknown`` (protocol.SETTING_FIELDS) names settings that an unconfirmed
        write may have changed. They are left out: the stored value could be the
        old one and would undo the write, the written one would repeat it.
        """
        cfg = deepcopy(self.template['config'])
        endpoint = cfg['endpoint']
        stored = dict(self.state.endpoint)
        if _rollback_elapsed(stored.get('rollbackAt')):
            # Never replay a timed mode without its timer. If we cannot
            # safely resume a known mode, let the device report its state.
            back = stored.get('rollback')
            if stored.get('mode') in ('ventilation', 'turbo'):
                # A target from the temporary mode must not override the resumed profile.
                unknown = set(unknown) | {'targetTemperature'}
                if p.valid_rollback(back) and back['mode'] in p.NORMAL_MODES:
                    stored['mode'] = back['mode']
                    if 'option' in back:
                        stored['option'] = back['option']
                    else:
                        unknown.add('option')
                else:
                    unknown.update(('mode', 'option'))
            stored['rollback'], stored['rollbackAt'] = {}, None
        if stored.get('option') == p.OFF:
            unknown = set(unknown) | {'targetTemperature'}  # there is none; the stored one is from before
        if stored.get('openWindowState') and not stored.get('rollbackAt'):
            # An old report would stop the heating with nothing to end it; the
            # thermostat detects a window that is still open by itself.
            stored['openWindowState'] = False
        for key, value in stored.items():
            if key == 'combiSettings' and isinstance(endpoint.get(key), dict) and isinstance(value, dict):
                endpoint[key] = {**endpoint[key], **value}
            else:
                endpoint[key] = deepcopy(value)
        for key in set(unknown) - {'operationMode'}:  # heating only, never written
            endpoint.pop(key, None)
            if isinstance(endpoint.get('combiSettings'), dict):
                endpoint['combiSettings'].pop(key, None)
        return _encode(cfg)

    def subscription(self) -> bytes | None:
        msg = self.template.get('subscription')
        return _encode(msg) if msg else None

    def node_reply(self, request: Any) -> bytes | None:
        """Reply only to the enrolled thermostat; echo its current version/name."""
        if not isinstance(request, Mapping):
            return None
        node = deepcopy(self.template['nodeSetup']['node'])
        # The thermostat's hardware identity is not known in advance. The first request
        # that names our receiver is adopted and stored; after that it must match.
        if self.state.node is None:
            if request.get('device') != self.identity.receiver or not _valid_node(request):
                return None
            self.state.node = {'macAddress': request['macAddress'], 'serialNo': request['serialNo']}
            self.learned = True
        node.update(self.state.node)
        for key in ('device', 'macAddress', 'serialNo'):
            if not isinstance(request.get(key), str) or str(request[key]).lower() != str(node.get(key)).lower():
                return None
        version, thermostat = request.get('version'), self.state.node
        if isinstance(version, str) and _VERSION.fullmatch(version) and thermostat.get('version') != version:
            # The thermostat's own firmware version (shown in HA and diagnostics), kept with its identity.
            thermostat['version'] = version
            self.learned = True
        for key in ('version', 'name'):
            if isinstance(request.get(key), str) and 0 < len(request[key]) <= 64:
                node[key] = request[key]
        return _encode({'action': 'nodeSetup', 'node': node})
