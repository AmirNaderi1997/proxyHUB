"""Failure/restart and revocation tests for the three-day credential lifecycle."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from rotate_vless import Rotator, atomic_json, make_links


class Germany:
    def __init__(self):
        self.rows = {f'personal-device-{i}': {'email': f'personal-device-{i}', 'id': f'old-{i}',
            'enable': True, 'subId': f'sub-{i}', 'totalGB': 0, 'expiryTime': 0, 'limitIp': 0,
            'comment': f'keep-{i}'} for i in range(1, 6)}
        self.rows['original'] = {'email': 'original', 'id': 'preserve-original', 'enable': True}
        self.fail_after = None
        self.added = []

    def call(self, path, data=None):
        if path == 'inbounds/list':
            return [{'id': 1, 'protocol': 'vless', 'settings': {'clients': deepcopy(list(self.rows.values()))}}]
        if path.startswith('clients/get/'):
            return {'client': dict(self.rows[path.rsplit('/', 1)[1]], limitHwid=0)}
        if path.startswith('clients/update/'):
            self.rows[path.rsplit('/', 1)[1]] = deepcopy(data)
        elif path == 'clients/add':
            client = data['client']
            assert client['email'] not in self.rows
            assert client['id'] not in [r['id'] for r in self.rows.values()]
            self.rows[client['email']] = deepcopy(client)
            self.added.append(client['id'])
        elif path.startswith('clients/del/'):
            del self.rows[path.rsplit('/', 1)[1]]
        else:
            raise AssertionError(path)
        if self.fail_after and self.fail_after(path):
            self.fail_after = None
            raise RuntimeError('simulated lost response after committed API mutation')


class Iran:
    def __init__(self, config, clients):
        self.config = config
        self.links = make_links(config, clients)
        self.fail_after = None

    def call(self, path, data=None):
        bundle = next(b for b in self.config['bundles'] if path == 'clients/' + b['email'] + '/externalLinks')
        self.links[bundle['name']] = [row['value'] for row in data['externalLinks']]
        if self.fail_after == bundle['name']:
            self.fail_after = None
            raise RuntimeError('simulated publication failure after first bundle')

    def fetch(self, url):
        bundle = next(b for b in self.config['bundles'] if b['url'] == url)
        return list(self.links[bundle['name']])


class RotationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'state.json'
        self.now = 1800000000
        self.config = {'managed_emails': [f'personal-device-{i}' for i in range(1, 6)],
            'inbound_id': 1, 'interval_seconds': 259200, 'grace_seconds': 7200,
            'entry_domain': 'iran.example', 'tls_domain': 'germany.example', 'ws_path': '/private',
            'bundles': [{'name': 'native', 'email': 'native-sub', 'url': 'https://iran.example/native',
                         'port': 443, 'label': 'Native'},
                        {'name': 'backpack', 'email': 'backpack-sub', 'url': 'https://iran.example/backpack',
                         'port': 8443, 'label': 'BackPack'}]}
        self.germany = Germany()
        self.iran = Iran(self.config, self.managed())
        self.probes = []
        self.rotator = self.new_rotator()
        self.rotator.initialize()

    def managed(self):
        return [self.germany.rows[e] for e in self.config['managed_emails']]

    def new_rotator(self):
        return Rotator(self.config, self.path, self.germany, self.iran, fetch=self.iran.fetch,
                       probe=lambda clients: self.probes.append(deepcopy(clients)), clock=lambda: self.now)

    def test_schedule_does_not_rotate_early(self):
        self.now += 259199
        self.assertEqual(self.rotator.run()['generation'], 0)
        self.assertEqual(len(self.germany.rows), 6)
        self.now += 1
        state = self.rotator.run()
        self.assertEqual(state['generation'], 1)
        self.assertEqual(state['next_rotation'], self.now + 259200)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_two_hour_overlap_then_old_credentials_removed(self):
        state = self.rotator.run(force=True)
        self.assertEqual(len(state['retiring']), 5)
        self.assertEqual(len(self.germany.rows), 11)
        for i, client in enumerate(self.managed(), 1):
            self.assertNotEqual(client['id'], f'old-{i}')
            self.assertEqual(client['subId'], f'sub-{i}')
            self.assertEqual(client['comment'], f'keep-{i}')
        aliases = [self.germany.rows[r['email']] for r in state['retiring']]
        self.assertEqual({c['id'] for c in aliases}, {f'old-{i}' for i in range(1, 6)})
        self.assertTrue(all(c['expiryTime'] == (self.now + 7200) * 1000 for c in aliases))
        self.assertTrue(all(len(links) == 5 for links in self.iran.links.values()))
        self.now += 7199
        self.assertEqual(len(self.rotator.run()['retiring']), 5)
        self.now += 1
        self.assertEqual(len(self.rotator.run()['retiring']), 0)
        self.assertEqual(len(self.germany.rows), 6)
        self.assertFalse(any(c['id'].startswith('old-') for c in self.germany.rows.values()))
        self.assertEqual(self.germany.rows['original']['id'], 'preserve-original')

    def test_resume_after_uuid_update_commits_but_response_is_lost(self):
        self.germany.fail_after = lambda path: path.startswith('clients/update/')
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        state = json.loads(self.path.read_text())
        wanted = [s['new_id'] for s in state['pending']['slots']]
        self.assertIsNotNone(state['pending'])
        self.rotator = self.new_rotator()
        state = self.rotator.run()
        self.assertEqual([c['id'] for c in self.managed()], wanted)
        self.assertEqual(len(state['retiring']), 5)

    def test_partial_publication_keeps_old_credentials_until_retry(self):
        self.iran.fail_after = 'native'
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        pending = json.loads(self.path.read_text())['pending']
        self.assertIsNone(pending['published_at'])
        self.assertTrue(all(self.germany.rows[s['alias_email']]['expiryTime'] == 0 for s in pending['slots']))
        self.now += 3600
        state = self.new_rotator().run()
        self.assertEqual(state['last_rotation'], self.now)
        self.assertEqual({r['at'] for r in state['retiring']}, {self.now + 7200})

    def test_resume_never_extends_a_persisted_grace_deadline(self):
        self.germany.fail_after = lambda path: path.startswith('clients/update/rotation-grace-')
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        deadline = json.loads(self.path.read_text())['pending']['revoke_at']
        self.now += 900
        state = self.new_rotator().run()
        self.assertEqual({r['at'] for r in state['retiring']}, {deadline})
        self.assertEqual(state['next_rotation'], deadline - 7200 + 259200)

    def test_resume_after_expiry_does_not_recreate_removed_old_credentials(self):
        self.germany.fail_after = lambda path: path.startswith('clients/update/rotation-grace-')
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        pending = json.loads(self.path.read_text())['pending']
        for slot in pending['slots']:
            del self.germany.rows[slot['alias_email']]
        additions = len(self.germany.added)
        self.now = pending['revoke_at'] + 1
        state = self.new_rotator().run()
        self.assertEqual(len(self.germany.added), additions)
        self.assertEqual(state['retiring'], [])

    def test_retirement_recovers_after_committed_delete_loses_response(self):
        self.rotator.run(force=True)
        self.now += 7200
        self.germany.fail_after = lambda path: path.startswith('clients/del/')
        with self.assertRaises(RuntimeError):
            self.rotator.run()
        state = self.new_rotator().run()
        self.assertEqual(state['retiring'], [])
        self.assertEqual(len(self.germany.rows), 6)

    def test_refuses_to_delete_an_unexpected_alias_identity(self):
        state = self.rotator.run(force=True)
        alias = state['retiring'][0]['email']
        self.germany.rows[alias]['id'] = 'another-account'
        self.now += 7200
        with self.assertRaises(RuntimeError):
            self.rotator.run()
        self.assertIn(alias, self.germany.rows)

    def test_probe_failure_does_not_publish_or_revoke(self):
        before = deepcopy(self.iran.links)
        def fail(clients):
            raise RuntimeError('new credentials not working')
        self.rotator.probe = fail
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        self.assertEqual(self.iran.links, before)
        state = json.loads(self.path.read_text())
        self.assertIsNone(state['pending']['published_at'])
        self.assertEqual(state['retiring'], [])

    def test_client_limits_pause_before_any_mutation(self):
        self.germany.rows['personal-device-1']['totalGB'] = 1024
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        self.assertEqual(len(self.germany.rows), 6)
        self.assertEqual(self.germany.rows['personal-device-1']['id'], 'old-1')

    def test_force_during_overlap_does_not_create_third_generation(self):
        self.rotator.run(force=True)
        with self.assertRaises(RuntimeError):
            self.rotator.run(force=True)
        self.assertEqual(len(self.germany.rows), 11)


if __name__ == '__main__':
    unittest.main()
