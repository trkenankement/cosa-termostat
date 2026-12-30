"""Changing the HA listen address in the private device store (no HA needed)."""

import ipaddress
import os
import tempfile
import unittest

from custom_components.cosa_termostat.device_store import MAX_FILE, DeviceStore, StoreError, write_private
from custom_components.cosa_termostat.protocol_core import mqtt_wire as w
from custom_components.cosa_termostat.protocol_core.transport import PeerAuth
from tests.test_local_auto import E, stored_template


def san_addresses(pem):
    from cryptography import x509

    cert = x509.load_pem_x509_certificate(pem)
    return cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(
        x509.IPAddress
    )


class CertificateAddressTests(unittest.TestCase):
    def test_certificate_covers_the_configured_address(self):
        from custom_components.cosa_termostat.certs import generate, matches_address

        cert, _key = generate('192.168.0.10')
        self.assertTrue(matches_address(cert, '192.168.0.10'))
        self.assertFalse(matches_address(cert, '192.168.0.77'))
        self.assertFalse(matches_address(b'not a certificate', '192.168.0.10'))


class ChangeHostTests(unittest.TestCase):
    def setUp(self):
        try:
            import cryptography  # noqa: F401  (ships with HA Core)
        except ImportError as exc:  # pragma: no cover
            self.skipTest(str(exc))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.chmod(tmp.name, 0o700)
        self.dir = tmp.name
        self.store = DeviceStore(tmp.name)
        self.store.create(stored_template(), '192.168.0.10', dns=True, clients=['192.168.0.50'])
        profile = self.store.load()
        profile['login'] = {
            'client_id': 'cosa-client',
            'credential_pbkdf2_sha256': 'ab' * 32,
            'credential_salt': 'cd' * 32,
        }
        self.store.save(profile)

    def read(self, name):
        with open(os.path.join(self.dir, name), 'rb') as file:
            return file.read()

    def test_new_certificate_and_host(self):
        old_cert, old_key = self.read('server.pem'), self.read('server.key')
        self.assertEqual(san_addresses(old_cert), [ipaddress.IPv4Address('192.168.0.10')])
        profile = self.store.change_host('10.1.2.3')
        self.assertEqual(profile['host'], '10.1.2.3')
        loaded = self.store.load()
        self.assertEqual(loaded['host'], '10.1.2.3')
        # Pairing, services and template are kept.
        self.assertEqual(loaded['login']['client_id'], 'cosa-client')
        self.assertEqual(loaded['services'], {'dns': True, 'clock': False, 'clients': ['192.168.0.50']})
        self.assertEqual(loaded['template'], stored_template())
        self.assertEqual(san_addresses(self.read('server.pem')), [ipaddress.IPv4Address('10.1.2.3')])
        self.assertNotEqual(self.read('server.key'), old_key)
        self.store.tls_context()  # still loads and matches
        for name in ('server.pem', 'server.key', 'device.json'):
            self.assertEqual(os.stat(os.path.join(self.dir, name)).st_mode & 0o777, 0o600)

    def test_invalid_host_writes_nothing(self):
        before = {name: self.read(name) for name in ('server.pem', 'server.key', 'device.json')}
        for host in ('198.18.0.1', '8.8.8.8', 'not-an-ip', ''):
            with self.subTest(host=host), self.assertRaises(StoreError):
                self.store.change_host(host)
        self.assertEqual({name: self.read(name) for name in before}, before)


if __name__ == '__main__':
    unittest.main()


class StoreRecoveryTests(unittest.TestCase):
    """A damaged state file is reported, a mismatched certificate pair is replaced."""

    setUp = ChangeHostTests.setUp
    read = ChangeHostTests.read

    def test_corrupt_state_is_reported_not_silent(self):
        with open(os.path.join(self.dir, 'state.json'), 'wb') as file:
            file.write(b'{not json')
        os.chmod(os.path.join(self.dir, 'state.json'), 0o600)
        with self.assertLogs('custom_components.cosa_termostat.device_store', 'WARNING') as logs:
            self.assertIsNone(self.store.load_state())
        self.assertNotIn('not json', ' '.join(logs.output))

    def test_missing_state_is_not_a_warning(self):
        self.assertIsNone(self.store.load_state())

    def test_incomplete_login_is_refused(self):
        good = {'client_id': 'x', 'credential_pbkdf2_sha256': 'ab' * 32, 'credential_salt': 'cd' * 32}
        profile = self.store.load()
        for key in good:
            login = {name: value for name, value in good.items() if name != key}
            with self.subTest(missing=key), self.assertRaises(StoreError):
                self.store.save({**profile, 'login': login})

    def test_persisted_enrollment_checks_the_device_credentials(self):
        connect = w.Connect('cosa-client', E, b'fixture-secret', 60)
        auth = PeerAuth.enroll(connect)
        profile = self.store.load()
        profile['login'] = {
            'client_id': auth.client_id,
            'credential_pbkdf2_sha256': auth.credential_digest.hex(),
            'credential_salt': auth.credentials_salt.hex(),
        }
        self.store.save(profile)
        restored = self.store.peer_auth(self.store.load())
        self.assertIsNotNone(restored)
        self.assertTrue(restored.accepts(connect))
        self.assertFalse(restored.accepts(w.Connect('cosa-client', E, b'other-secret', 60)))

    @unittest.skipUnless(os.path.isdir('/proc/self/fd'), 'TLS files are opened through /proc (Linux)')
    def test_mismatched_certificate_and_key_are_replaced(self):
        from custom_components.cosa_termostat.certs import generate

        _cert, other_key = generate('192.168.0.77')
        with open(os.path.join(self.dir, 'server.key'), 'wb') as file:
            file.write(other_key)
        os.chmod(os.path.join(self.dir, 'server.key'), 0o600)
        with self.assertLogs('custom_components.cosa_termostat.device_store', 'WARNING'):
            context = self.store.tls_context()
        self.assertIsNotNone(context)
        self.assertEqual(san_addresses(self.read('server.pem')), [ipaddress.IPv4Address('192.168.0.10')])

    @unittest.skipUnless(os.path.isdir('/proc/self/fd'), 'TLS files are opened through /proc (Linux)')
    def test_matching_pair_for_an_uncommitted_address_is_replaced(self):
        from custom_components.cosa_termostat.certs import generate

        original = self.store.load()
        cert, key = generate('192.168.0.77')
        # A host-change interruption can leave both new TLS files but the old profile.
        write_private(self.store.directory, 'server.pem', cert)
        write_private(self.store.directory, 'server.key', key)
        with self.assertLogs('custom_components.cosa_termostat.device_store', 'WARNING'):
            self.store.tls_context()
        self.assertEqual(self.store.load(), original)
        self.assertEqual(san_addresses(self.read('server.pem')), [ipaddress.IPv4Address(original['host'])])
        recovered = self.read('server.pem'), self.read('server.key')
        self.store.tls_context()
        self.assertEqual((self.read('server.pem'), self.read('server.key')), recovered)

    def test_damaged_profile_is_refused(self):
        good = self.store.load()
        for change in (
            {'format': 9},
            {'template': {}},
            {'host': '8.8.8.8'},
            {'host': 'home'},
            {'port': 0},
            {'port': '8883'},
            {'login': {'client_id': 'x', 'credential_pbkdf2_sha256': 'short', 'credential_salt': 'cd' * 32}},
            {'login': {'client_id': 'x', 'credential_pbkdf2_sha256': 'ab' * 32, 'credential_salt': 'short'}},
            {'login': {'client_id': '', 'credential_pbkdf2_sha256': 'ab' * 32, 'credential_salt': 'cd' * 32}},
            {'login': {'client_id': 'x', 'credential_pbkdf2_sha256': 'ab' * 32}},
            {'login': 'cosa-client'},
            {'services': None},
            {'services': {'dns': True, 'clock': 1, 'clients': []}},
            {'services': {'dns': True, 'clock': False, 'clients': ['phone']}},
        ):
            with self.subTest(change=change), self.assertRaises(StoreError):
                self.store.save({**good, **change})
        self.assertEqual(self.store.load(), good)

    def test_unreadable_profile_is_reported(self):
        path = os.path.join(self.dir, 'device.json')
        with open(path, 'wb') as file:
            file.write(b'{')
        with self.assertRaises(StoreError):
            self.store.load()
        os.unlink(path)
        with self.assertRaises(StoreError):
            self.store.load()

    def test_only_its_own_files_are_written(self):
        for name, data in (('../device.json', b''), ('Device.json', b''), ('device.json', b'x' * (MAX_FILE + 1))):
            with self.assertRaises(StoreError):
                write_private(self.store.directory, name, data)
