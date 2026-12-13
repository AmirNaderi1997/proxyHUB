#!/usr/bin/env python3
"""Rotate panel-managed UUIDs, publish fixed subscriptions, then retire old UUIDs."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import time
from urllib.parse import quote, urlencode
import urllib.request
import uuid


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Panel:
    def __init__(self, base, token, name='panel'):
        if not base.startswith('https://'):
            raise ValueError('Panel HTTPS is required')
        self.base, self.token, self.name = base, token, name
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'}
        try:
            with self.opener.open(urllib.request.Request(self.base + path, data=body, headers=headers), timeout=25) as r:
                result = json.load(r)
        except Exception as error:
            raise RuntimeError(self.name + ' API request failed: ' + type(error).__name__) from None
        if not result.get('success'):
            # API errors can echo supplied credentials: keep them out of journald.
            raise RuntimeError(self.name + ' API rejected operation ' + path.split('/')[0])
        return result.get('obj')


def subscription_links(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'v2rayNG', 'Accept': '*/*'})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            body = response.read(1024 * 1024)
        return [s for s in base64.b64decode(body, validate=True).decode().splitlines() if s]
    except Exception as error:
        raise RuntimeError('Subscription verification failed: ' + type(error).__name__) from None


def make_links(config, clients):
    output = {}
    for bundle in config['bundles']:
        query = urlencode({'encryption': 'none', 'security': 'tls', 'sni': config['tls_domain'],
                           'fp': 'chrome', 'alpn': 'http/1.1', 'type': 'ws',
                           'host': config['tls_domain'], 'path': config['ws_path']}, quote_via=quote)
        output[bundle['name']] = [
            'vless://' + client['id'] + '@' + config['entry_domain'] + ':' + str(bundle['port'])
            + '?' + query + '#' + bundle['label'] + '-Device-' + str(i)
            for i, client in enumerate(clients, 1)]
    return output


class XrayProbe:
    def __init__(self, config):
        self.config = config

    def __call__(self, clients):
        """Authenticate each new UUID through both public tunnel entries."""
        self.check(clients, expect_success=True)

    def check_rejected(self, clients):
        self.check(clients, expect_success=False)

    def check(self, clients, expect_success):
        Path(self.config['runtime_dir']).mkdir(mode=0o700, parents=True, exist_ok=True)
        config = {'log': {'loglevel': 'warning'}, 'inbounds': [], 'outbounds': [], 'routing': {'rules': []}}
        sockets, ports = [], []
        try:
            for client in clients:
                if not client.get('enable', True):
                    continue
                for bundle in self.config['bundles']:
                    reserved = socket.socket()
                    reserved.bind(('127.0.0.1', 0))
                    sockets.append(reserved)
                    port = reserved.getsockname()[1]
                    ports.append(port)
                    tag = 'probe-' + str(port)
                    config['inbounds'].append({'tag': tag, 'listen': '127.0.0.1', 'port': port,
                        'protocol': 'socks', 'settings': {'auth': 'noauth'}})
                    config['outbounds'].append({'tag': tag, 'protocol': 'vless', 'settings': {'vnext': [
                        {'address': self.config['entry_domain'], 'port': bundle['port'],
                         'users': [{'id': client['id'], 'encryption': 'none'}]}]},
                        'streamSettings': {'network': 'ws', 'security': 'tls',
                            'tlsSettings': {'serverName': self.config['tls_domain'], 'allowInsecure': False,
                                            'fingerprint': 'chrome', 'alpn': ['http/1.1']},
                            'wsSettings': {'path': self.config['ws_path'], 'host': self.config['tls_domain']}}})
                    config['routing']['rules'].append({'type': 'field', 'inboundTag': [tag], 'outboundTag': tag})
            with tempfile.TemporaryDirectory(prefix='vless-probe-', dir=self.config['runtime_dir']) as directory:
                path = Path(directory) / 'client.json'
                atomic_json(path, config)
                for reserved in sockets:
                    reserved.close()
                with (Path(directory) / 'client.log').open('wb') as log:
                    process = subprocess.Popen([self.config['xray_binary'], 'run', '-config', str(path)],
                                               stdout=log, stderr=log)
                    try:
                        if not ports:
                            return
                        for _ in range(50):
                            if process.poll() is not None:
                                raise RuntimeError('Credential probe could not start')
                            try:
                                with socket.create_connection(('127.0.0.1', ports[0]), timeout=.2):
                                    break
                            except OSError:
                                time.sleep(.1)
                        else:
                            raise RuntimeError('Credential probe listener unavailable')

                        def probe(port):
                            for _ in range(3 if expect_success else 1):
                                result = subprocess.run(['curl', '-fsS', '--max-time', '15' if expect_success else '6',
                                    '--socks5-hostname', '127.0.0.1:' + str(port), 'https://www.cloudflare.com/cdn-cgi/trace' if self.config.get('warp') else 'https://api.ipify.org'],
                                    capture_output=True, timeout=20)
                                if not expect_success:
                                    if result.returncode != 0:
                                        return
                                    raise RuntimeError('Retired credential is still accepted')
                                if result.returncode == 0 and (b'warp=on' in result.stdout.splitlines() if self.config.get('warp') else result.stdout.decode().strip() == self.config['exit_ip']):
                                    return
                                time.sleep(2)
                            raise RuntimeError('New credential failed tunnel authentication')
                        with ThreadPoolExecutor(max_workers=4) as executor:
                            list(executor.map(probe, ports))
                    finally:
                        process.terminate()
                        try:
                            process.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
        finally:
            for reserved in sockets:
                reserved.close()


class Rotator:
    def __init__(self, config, state_path, germany, iran, fetch=subscription_links, probe=None, clock=time.time):
        self.config, self.path, self.germany, self.iran = config, Path(state_path), germany, iran
        self.fetch, self.probe, self.clock = fetch, probe or XrayProbe(config), clock

    def save(self, state):
        atomic_json(self.path, state)

    def clients(self):
        inbound = next(i for i in self.germany.call('inbounds/list') if i['id'] == self.config['inbound_id'])
        if inbound['protocol'] != 'vless':
            raise RuntimeError('Managed inbound protocol changed')
        settings = inbound['settings']
        if isinstance(settings, str):
            settings = json.loads(settings)
        return {c['email']: c for c in settings['clients']}

    def verify_publication(self, links):
        for bundle in self.config['bundles']:
            actual = self.fetch(bundle['url'])
            expected = links[bundle['name']]
            if len(actual) != len(expected) or set(actual) != set(expected):
                raise RuntimeError('Published subscription does not match managed profiles')

    def initialize(self):
        if self.path.exists():
            raise RuntimeError('Rotation state already exists')
        current = self.clients()
        managed = [current[email] for email in self.config['managed_emails']]
        self.verify_publication(make_links(self.config, managed))
        state = {'version': 1, 'generation': 0, 'next_rotation': self.clock() + self.config['interval_seconds'],
                 'pending': None, 'retiring': [], 'last_rotation': None, 'last_revocation': None}
        self.save(state)
        return state

    def prepare(self, state):
        current = self.clients()
        batch = secrets.token_hex(6)
        slots = []
        for i, email in enumerate(self.config['managed_emails'], 1):
            client = deepcopy(current[email])
            # Grace aliases must not sidestep quota/IP limits. Existing five
            # accounts are unlimited; pause safely if their policy is changed.
            detail = self.germany.call('clients/get/' + quote(email, safe=''))
            if client.get('totalGB', 0) or client.get('limitIp', 0) or detail['client'].get('limitHwid', 0):
                raise RuntimeError('Managed client limits require a rotation policy update')
            if client.get('expiryTime', 0) != 0:
                raise RuntimeError('Managed client expiry requires a rotation policy update')
            slots.append({'old': client, 'new_id': str(uuid.uuid4()),
                          'alias_email': 'rotation-grace-' + batch + '-' + str(i),
                          'alias_sub_id': secrets.token_urlsafe(24)})
        self.verify_publication(make_links(self.config, [slot['old'] for slot in slots]))
        state['pending'] = {'slots': slots, 'published_at': None, 'revoke_at': None}
        self.save(state)

    def resume(self, state):
        pending = state['pending']
        new_clients = []
        for slot in pending['slots']:
            current = self.clients()
            email = slot['old']['email']
            canonical = deepcopy(current[email])
            if canonical['id'] not in [slot['old']['id'], slot['new_id']]:
                raise RuntimeError('Managed credential changed outside the pending rotation')
            if canonical['id'] != slot['new_id']:
                canonical['id'] = slot['new_id']
                self.germany.call('clients/update/' + quote(email, safe=''), canonical)
            alias = current.get(slot['alias_email'])
            if alias is None and pending['published_at'] is None:
                alias = deepcopy(slot['old'])
                alias.update(email=slot['alias_email'], subId=slot['alias_sub_id'], expiryTime=0,
                             comment='Temporary previous credential; managed by vless-rotation',
                             reset=0, resetDay=0, resetWeekday=0, resetMax=0)
                self.germany.call('clients/add', {'client': alias, 'inboundIds': [self.config['inbound_id']]})
            elif alias is not None and alias['id'] != slot['old']['id']:
                raise RuntimeError('Grace alias identity mismatch')
            new_clients.append(canonical)
        links = make_links(self.config, new_clients)
        if pending['published_at'] is None:
            self.probe(new_clients)
            for bundle in self.config['bundles']:
                self.iran.call('clients/' + quote(bundle['email'], safe='') + '/externalLinks', {
                    'externalLinks': [{'kind': 'link', 'value': link, 'enable': True, 'expiryTime': 0}
                                      for link in links[bundle['name']]]})
            self.verify_publication(links)
            pending['published_at'] = self.clock()
            pending['revoke_at'] = self.clock() + self.config['grace_seconds']
            self.save(state)
        self.verify_publication(links)
        # Persist the deadline before arming server-side expiry. Retrying never
        # extends the agreed overlap, including after a process/VPS restart.
        for slot in pending['slots']:
            current = self.clients()
            alias = deepcopy(current.get(slot['alias_email']))
            if alias is None:
                continue  # already expired/removed after an interrupted finalization
            if alias['id'] != slot['old']['id']:
                raise RuntimeError('Grace alias identity mismatch')
            expiry = int(pending['revoke_at'] * 1000)
            if alias.get('expiryTime') != expiry:
                alias['expiryTime'] = expiry
                self.germany.call('clients/update/' + quote(alias['email'], safe=''), alias)
        state['retiring'].extend({'email': s['alias_email'], 'id': s['old']['id'], 'at': pending['revoke_at']}
                                 for s in pending['slots'])
        state['last_rotation'] = pending['published_at']
        state['next_rotation'] = pending['published_at'] + self.config['interval_seconds']
        state['generation'] += 1
        state['pending'] = None
        self.save(state)

    def retire(self, state):
        for entry in list(state['retiring']):
            if self.clock() < entry['at']:
                continue
            current = self.clients().get(entry['email'])
            if current:
                if current['id'] != entry['id']:
                    raise RuntimeError('Refusing to delete an unexpected grace account')
                self.germany.call('clients/del/' + quote(entry['email'], safe=''), {})
            state['retiring'].remove(entry)
            state['last_revocation'] = self.clock()
            self.save(state)

    def run(self, force=False):
        state = json.loads(self.path.read_text())
        self.retire(state)
        if state['pending'] is not None:
            self.resume(state)
        elif force or self.clock() >= state['next_rotation']:
            if state['retiring']:
                raise RuntimeError('Previous overlap is still active')
            self.prepare(state)
            self.resume(state)
        self.retire(state)
        return state


def summary(state):
    def when(value):
        return datetime.fromtimestamp(value, timezone.utc).isoformat() if value is not None else None
    return {'generation': state['generation'], 'next_rotation_utc': when(state['next_rotation']),
            'last_rotation_utc': when(state['last_rotation']), 'last_revocation_utc': when(state['last_revocation']),
            'pending': state['pending'] is not None, 'grace_accounts': len(state['retiring']),
            'old_credentials_expire_utc': when(min((r['at'] for r in state['retiring']), default=None))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='/etc/vless-rotation/config.json')
    parser.add_argument('--state', default='/var/lib/vless-rotation/state.json')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--init', action='store_true')
    action.add_argument('--status', action='store_true')
    action.add_argument('--force', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    path = Path(args.state)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Rotation already running')
            return
        config = json.loads(Path(args.config).read_text())
        germany, iran = (Panel(config[name]['base'], config[name]['token'], name) for name in ['germany', 'iran'])
        rotator = Rotator(config, path, germany, iran)
        if args.init:
            state = rotator.initialize()
        elif args.status:
            state = json.loads(path.read_text())
        else:
            state = rotator.run(force=args.force)
        print(json.dumps(summary(state)))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('VLESS rotation failed: ' + str(error), file=__import__('sys').stderr)
        raise SystemExit(1)
