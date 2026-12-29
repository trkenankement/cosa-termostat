"""Private per-entry device files in ``.storage/cosa_termostat/<random>/`` (0600).

device.json  identity, HA address, login verifier, services, startup template
state.json   device's own last reported settings (re-stated on reconnect)
server.pem / server.key  generated TLS identity

No Wi-Fi password, device secret or raw MQTT credential is ever written.
"""

from __future__ import annotations

import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import ssl
from typing import Any

from .certs import generate, matches_address
from .protocol_core import protocol as p
from .protocol_core.addresses import is_lan_ipv4
from .protocol_core.private_files import open_private_dir, open_private_file, read_private_file, write_atomic
from .protocol_core.transport import PeerAuth, server_context

_LOGGER = logging.getLogger(__name__)
FORMAT = 3
MAX_FILE = 256 * 1024
MAX_TLS_FILE = 64 * 1024


class StoreError(ValueError):
    """Generic error without private content."""


def _dir_fd(path: Path) -> int:
    return open_private_dir(path, error=StoreError)


def write_private(directory: Path, name: str, data: bytes) -> None:
    if not re.fullmatch(r'[a-z_]+\.(json|pem|key)', name) or len(data) > MAX_FILE:
        raise StoreError('invalid private file')
    dfd = _dir_fd(directory)
    try:
        write_atomic(dfd, name, data)
    finally:
        os.close(dfd)


def read_private(directory: Path, name: str) -> bytes | None:
    dfd = _dir_fd(directory)
    try:
        try:
            return read_private_file(
                dfd, name, limit=MAX_FILE, error=StoreError, message='private file permissions invalid'
            )
        except FileNotFoundError:
            return None
    finally:
        os.close(dfd)


def _json(obj: Any) -> bytes:
    return (json.dumps(obj, separators=(',', ':'), ensure_ascii=False, allow_nan=False, sort_keys=True) + '\n').encode()


def _valid_login(record: Any) -> bool:
    """The stored login of the paired device; None while there is none."""
    if record is None:
        return True
    if not isinstance(record, dict) or not isinstance(record.get('client_id'), str):
        return False
    return 1 <= len(record['client_id']) <= 128 and all(
        re.fullmatch(r'[0-9a-f]{64}', str(record.get(name))) for name in ('credential_pbkdf2_sha256', 'credential_salt')
    )


def validate_profile(obj: Any) -> dict[str, Any]:
    if not isinstance(obj, dict) or obj.get('format') != FORMAT:
        raise StoreError('unsupported device profile')
    try:
        p.DeviceIdentity(**obj['template']['identity'])
        host = str(ipaddress.IPv4Address(obj['host']))
    except (KeyError, TypeError, ValueError):
        raise StoreError('invalid device profile') from None
    if not is_lan_ipv4(host, allow_loopback=True) or type(obj.get('port')) is not int or not 1 <= obj['port'] <= 65535:
        raise StoreError('invalid listener address')
    if not _valid_login(obj.get('login')):
        raise StoreError('invalid peer enrollment')
    services = obj.get('services')
    if (
        not isinstance(services, dict)
        or type(services.get('dns')) is not bool
        or type(services.get('clock')) is not bool
        or not isinstance(services.get('clients'), list)
    ):
        raise StoreError('invalid service settings')
    try:
        for client in services['clients']:
            ipaddress.IPv4Address(client)
    except (TypeError, ValueError):
        raise StoreError('invalid service settings') from None
    return obj


class DeviceStore:
    def __init__(self, directory: Path | str):
        self.directory = Path(directory)

    def create(
        self,
        template: dict,
        host: str,
        *,
        port: int = 8883,
        dns: bool = False,
        clock: bool = False,
        clients: list[str] | None = None,
    ) -> dict:
        cert, key = generate(host)
        write_private(self.directory, 'server.key', key)
        write_private(self.directory, 'server.pem', cert)
        profile = validate_profile(
            {
                'format': FORMAT,
                'host': host,
                'port': port,
                'login': None,
                'services': {'dns': dns, 'clock': clock, 'clients': list(clients or [])},
                'template': template,
            }
        )
        write_private(self.directory, 'device.json', _json(profile))
        return profile

    def change_host(self, host: str) -> dict:
        """New HA listen address: a new TLS certificate for it, then the profile.

        The certificate's subject alternative name carries the HA address, so
        it is regenerated together with the stored host. The device and the
        pairing stay as they are; the caller reloads the entry.
        """
        profile = self.load()
        profile['host'] = host
        validate_profile(profile)  # refuse before anything is written
        cert, key = generate(host)
        write_private(self.directory, 'server.key', key)
        write_private(self.directory, 'server.pem', cert)
        self.save(profile)
        return profile

    def load(self) -> dict:
        raw = read_private(self.directory, 'device.json')
        if raw is None:
            raise StoreError('device profile missing')
        try:
            return validate_profile(json.loads(raw))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise StoreError('device profile corrupt') from None

    def save(self, profile: dict) -> None:
        write_private(self.directory, 'device.json', _json(validate_profile(profile)))

    def load_state(self) -> dict | None:
        raw = read_private(self.directory, 'state.json')
        if raw is None:
            return None
        try:
            obj = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            obj = None
        if not isinstance(obj, dict):
            # Never silent: without it the next startup message falls back to the
            # setup-time values in the template instead of the device's own settings.
            _LOGGER.warning(
                'COSA Termostat: the stored device settings are unreadable; '
                'the startup message uses the setup-time values until the device reports its own'
            )
            return None
        return obj

    def save_state(self, state: dict) -> None:
        write_private(self.directory, 'state.json', _json(state))

    def _load_tls(self, host: str) -> ssl.SSLContext:
        dfd = _dir_fd(self.directory)
        fds = []
        try:
            for name in ('server.pem', 'server.key'):
                fds.append(
                    open_private_file(
                        dfd, name, limit=MAX_TLS_FILE, error=StoreError, message='TLS file permissions invalid'
                    )
                )
            # Inspect the same securely opened certificate that TLS will use.
            pem = os.pread(fds[0], MAX_TLS_FILE + 1, 0)
            if len(pem) > MAX_TLS_FILE:
                raise StoreError('TLS file too large')
            if not matches_address(pem, host):
                raise ssl.SSLError('TLS certificate does not match the stored address')
            return server_context(f'/proc/self/fd/{fds[0]}', f'/proc/self/fd/{fds[1]}')
        finally:
            for fd in fds:
                os.close(fd)
            os.close(dfd)

    def tls_context(self, host: str | None = None) -> ssl.SSLContext:
        # TLS settings the device firmware is known to accept.
        host = self.load()['host'] if host is None else host
        try:
            context = self._load_tls(host)
        except ssl.SSLError:
            # A host change writes three files. An interruption can leave even
            # a matching key/certificate pair for an address not present in the
            # committed profile. Rebuild only TLS files for that stored address.
            _LOGGER.warning('COSA Termostat: TLS identity did not match the stored profile; created a new pair')
            cert, key = generate(host)
            write_private(self.directory, 'server.key', key)
            write_private(self.directory, 'server.pem', cert)
            context = self._load_tls(host)
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.set_ciphers('ECDHE-RSA-AES128-GCM-SHA256:ECDHE-RSA-AES256-GCM-SHA384')
        return context

    @staticmethod
    def peer_auth(profile: dict) -> PeerAuth | None:
        record = profile.get('login')
        if not record:
            return None  # not paired
        return PeerAuth(
            record['client_id'],
            bytes.fromhex(record['credential_pbkdf2_sha256']),
            bytes.fromhex(record['credential_salt']),
        )
