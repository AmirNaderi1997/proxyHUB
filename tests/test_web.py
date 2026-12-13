"""No production mutations: SSH fixtures and installer contracts are isolated."""
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import time

import paramiko
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from tunnel_app.app import create_app
from tunnel_app import deployment, remote, security
from tunnel_app.deployment import Deployer, fresh_configuration
from tunnel_app.security import DeploymentError, Pair, Server, SSH
from rotate_vless import make_links

PASSWORD = 'test-operator-password-12345'
ORIGIN = 'http://localhost:8787'


def pair_data():
    return {'iran': {'address': '8.8.8.8', 'domain': 'ir.example.com', 'auth': 'password', 'password': 'iran-test-secret'},
            'foreign': {'address': '1.1.1.1', 'domain': 'exit.example.com', 'auth': 'key',
                        'private_key': 'test-only-private-key'}}


def pins():
    return {role: {'ip': ip, 'port': 22, 'algorithm': 'ssh-ed25519', 'key': 'test', 'fingerprint': 'SHA256:test-only'}
            for role, ip in [('iran', '8.8.8.8'), ('foreign', '1.1.1.1')]}


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path, PASSWORD, {ORIGIN})
    with TestClient(app, base_url=ORIGIN) as client:
        client.headers['Origin'] = ORIGIN
        yield client


def login(client):
    response = client.post('/api/operator/login', json={'password': PASSWORD})
    assert response.status_code == 200
    client.headers['X-CSRF-Token'] = response.json()['csrf']


def test_authentication_csrf_origin_and_host(client):
    assert client.get('/api/jobs').status_code == 401
    assert client.post('/api/operator/login', json={'password': 'wrong'}).status_code == 401
    login(client)
    csrf = client.headers.pop('X-CSRF-Token')
    assert client.post('/api/preflight', json=pair_data()).status_code == 403
    client.headers['X-CSRF-Token'] = csrf
    assert client.post('/api/preflight', json=pair_data(), headers={'Origin': 'https://attacker.example'}).status_code == 403
    assert client.get('/api/jobs', headers={'Host': 'attacker.example'}).status_code == 403
    assert client.get('/api/jobs').headers['cache-control'] == 'no-store'
    assert 'frame-ancestors' in client.get('/').headers['content-security-policy']


def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post('/api/operator/login', json={'password': 'wrong'}).status_code == 401
    assert client.post('/api/operator/login', json={'password': PASSWORD}).status_code == 429


@pytest.mark.parametrize('address', ['127.0.0.1', '10.1.2.3', '169.254.169.254', 'root@root@8.8.8.8',
                                     '8.8.8.8;id', 'https://example.com', '::1'])
def test_reject_unsafe_destinations(address):
    data = pair_data()['iran']; data['address'] = address
    with pytest.raises(ValidationError):
        Server(**data)


def test_normalizes_root_address_and_rejects_ip_as_domain():
    data = pair_data()['iran']; data['address'] = 'root@8.8.8.8'
    assert Server(**data).address == '8.8.8.8'
    data['domain'] = '8.8.8.8'
    with pytest.raises(ValidationError):
        Server(**data)


def test_dns_blocks_mixed_private_and_public_and_stale_aaaa(monkeypatch):
    def resolve(host, *_args, **_kwargs):
        return [(None, None, None, None, (ip, 0)) for ip in ['8.8.8.8', '10.0.0.1']]
    monkeypatch.setattr(socket, 'getaddrinfo', resolve)
    with pytest.raises(DeploymentError, match='public'):
        security.public_addresses('example.com')
    monkeypatch.setattr(security, 'public_addresses', lambda host: {'8.8.8.8'} if host == '8.8.8.8' else {'8.8.8.8', '2001:4860:4860::8888'})
    with pytest.raises(DeploymentError, match='AAAA'):
        security.resolve_server(Server(**pair_data()['iran']))


@pytest.mark.parametrize('address', ['8.8.8.8', 'root@8.8.8.8'])
@pytest.mark.parametrize('domain', ['ir.example.com', 'fresh-vps.another-domain.test'])
def test_cloudflare_dns_only_and_cname_resolution_are_supported(monkeypatch, address, domain):
    # DNS hosting provider and CNAME hops do not matter when the final answer
    # is the intended public VPS. No Cloudflare-specific bypass is necessary.
    monkeypatch.setattr(security, 'public_addresses', lambda _host: {'8.8.8.8'})
    data = dict(pair_data()['iran'], address=address, domain=domain)
    assert security.resolve_server(Server(**data)) == '8.8.8.8'


def test_dns_mismatch_reports_domain_expected_and_observed_addresses(monkeypatch):
    monkeypatch.setattr(security, 'public_addresses', lambda host: {'8.8.8.8'} if host == '8.8.8.8' else {'1.1.1.1'})
    with pytest.raises(DeploymentError) as failure:
        security.resolve_server(Server(**pair_data()['iran']))
    message = str(failure.value)
    assert 'ir.example.com' in message
    assert '8.8.8.8' in message and '1.1.1.1' in message
    assert 'Cloudflare DNS-only is supported' in message


def test_dns_aaaa_error_distinguishes_matching_a_record(monkeypatch):
    monkeypatch.setattr(security, 'public_addresses', lambda host: {'8.8.8.8'} if host == '8.8.8.8' else {'8.8.8.8', '2001:4860:4860::8888'})
    with pytest.raises(DeploymentError) as failure:
        security.resolve_server(Server(**pair_data()['iran']))
    message = str(failure.value)
    assert 'ir.example.com' in message and '2001:4860:4860::8888' in message
    assert 'IPv4 matches' in message and 'AAAA' in message


def test_dns_mismatch_stops_api_before_any_ssh_handshake(client, monkeypatch):
    login(client)
    monkeypatch.setattr(security, 'public_addresses', lambda host: {'8.8.8.8'} if host == '8.8.8.8' else {'1.1.1.1'})
    def unexpected_ssh(*_args):
        pytest.fail('A DNS mismatch must stop before an SSH handshake.')
    monkeypatch.setattr('tunnel_app.app.inspect_key', unexpected_ssh)
    response = client.post('/api/preflight', json=pair_data())
    assert response.status_code == 400
    assert 'ir.example.com' in response.json()['detail']
    assert 'A answers: 1.1.1.1' in response.json()['detail']
    assert not client.app.state.manager.pending
    assert not client.app.state.manager.jobs
    assert 'iran-test-secret' not in response.text


def test_validation_never_echoes_credentials(client):
    login(client)
    data = pair_data(); data['iran']['extra'] = 'do-not-echo-this-secret'
    response = client.post('/api/preflight', json=data)
    assert response.status_code == 422
    assert 'do-not-echo' not in response.text
    assert 'iran-test-secret' not in response.text


def stage_review(client, monkeypatch):
    login(client)
    monkeypatch.setattr('tunnel_app.app.resolve_server', lambda server: server.address)
    monkeypatch.setattr('tunnel_app.app.inspect_key', lambda ip, port: next(pin for pin in pins().values() if pin['ip'] == ip))
    response = client.post('/api/preflight', json=pair_data())
    assert response.status_code == 200
    return response.json()['review_id']


def test_reviews_expire_and_logout_discards_secrets(client, monkeypatch):
    review_id = stage_review(client, monkeypatch)
    state = client.app.state.manager
    assert 'iran-test-secret' not in json.dumps(client.get('/api/jobs').json())
    assert not list(state.directory.glob('job-*'))
    state.pending[review_id]['expires'] = time.monotonic() - 1
    assert client.post(f'/api/reviews/{review_id}/deploy', json={}).status_code == 410
    assert review_id not in state.pending
    review_id = stage_review(client, monkeypatch)
    assert client.post('/api/logout', json={}).status_code == 200
    assert not state.pending


def test_review_owned_by_session(client, monkeypatch):
    review_id = stage_review(client, monkeypatch)
    # A new login rotates the session and cannot consume an older session's key.
    login(client)
    assert client.post(f'/api/reviews/{review_id}/deploy', json={}).status_code == 410


class FakeSSH:
    all = []
    blocked = False

    def __init__(self, server, pin):
        self.ip, self.commands, self.files, self.closed = pin['ip'], [], {}, False
        self.role = 'iran' if self.ip == '8.8.8.8' else 'foreign'
        self.all.append(self)

    def run(self, command, data=None, timeout=None):
        self.commands.append(command)
        if command.startswith('python3 - check'):
            return json.dumps({'eligible': not (self.blocked and self.role == 'foreign'), 'reasons': ['Existing panel detected.']})
        stage = command.split()[-1]
        if '/remote.py ' not in command:
            return ''
        if stage == 'firewall':
            return json.dumps({'token': 'test-' + self.role, 'inbound_id': 9 if self.role == 'foreign' else None})
        config = json.loads(self.files['/etc/relaydesk/deployment.json'])
        if stage == 'subscriptions':
            return json.dumps([dict(b, count=5) for b in config['rotation']['bundles']])
        if stage == 'rotation':
            return json.dumps({'generation': 0, 'next_rotation_utc': '2026-12-05T12:00:00+00:00'})
        if stage == 'verify':
            return json.dumps({'profiles_per_tunnel': 5, 'tunnels': 2, 'egress_verified': True})
        return 'null'

    def put(self, path, value, mode=0o600):
        self.files[path] = value

    def close(self):
        self.closed = True


def test_both_checks_precede_any_mutation_and_existing_pair_untouched(monkeypatch):
    FakeSSH.all = []; FakeSSH.blocked = True
    monkeypatch.setattr(deployment, 'resolve_server', lambda server: server.address)
    d = Deployer(Pair(**pair_data()), pins(), lambda *_: None, ssh_factory=FakeSSH)
    with pytest.raises(DeploymentError, match='Existing panel'):
        d.deploy('test')
    assert len(FakeSSH.all) == 2
    assert all(not ssh.files and len(ssh.commands) == 1 and ssh.closed for ssh in FakeSSH.all)
    FakeSSH.blocked = False


def test_deployment_pipeline_subscriptions_rotation_and_encrypted_persistence(client, monkeypatch):
    FakeSSH.all = []; FakeSSH.blocked = False
    monkeypatch.setattr(deployment, 'resolve_server', lambda server: server.address)
    monkeypatch.setattr('tunnel_app.app.Deployer', lambda pair, pins, emit, cancelled: Deployer(pair, pins, emit, cancelled, FakeSSH))
    review_id = stage_review(client, monkeypatch)
    response = client.post(f'/api/reviews/{review_id}/deploy', json={})
    assert response.status_code == 200
    job_id = response.json()['job_id']
    for _ in range(100):
        job = client.get('/api/jobs/' + job_id).json()
        if job['status'] not in ('running', 'queued'):
            break
        time.sleep(.02)
    assert job['status'] == 'complete', job
    assert [b['count'] for b in job['result']['subscriptions']] == [5, 5]
    assert {b['port'] for b in job['result']['subscriptions']} == {443, 8443}
    assert all('ir.example.com' in b['url'] for b in job['result']['subscriptions'])
    assert all(ssh.closed for ssh in FakeSSH.all)
    config = json.loads(FakeSSH.all[0].files['/etc/relaydesk/deployment.json'])
    assert config['rotation']['interval_seconds'] == 259200
    assert config['rotation']['grace_seconds'] == 7200
    assert config['rotation']['inbound_id'] == 9
    links = make_links(config['rotation'], config['clients'])
    assert all(len(group) == 5 for group in links.values())
    assert all('@ir.example.com:' in link and 'sni=exit.example.com' in link for group in links.values() for link in group)
    stored = (client.app.state.manager.directory / ('job-' + job_id + '.enc')).read_bytes()
    assert b'ir.example.com' not in stored
    assert job['result']['panels'][0]['password'].encode() not in stored
    assert b'iran-test-secret' not in stored
    assert b'test-only-private-key' not in stored
    assert not client.app.state.manager.pending
    assert 'password' not in client.get('/api/jobs').text
    assert client.get('/api/jobs/' + job_id + '/qr/native').headers['content-type'].startswith('image/svg+xml')
    downloaded = client.get('/api/jobs/' + job_id + '/download')
    assert downloaded.status_code == 200
    assert 'attachment' in downloaded.headers['content-disposition']
    assert job['result']['subscriptions'][0]['url'] in downloaded.text
    assert client.post(f'/api/reviews/{review_id}/deploy', json={}).status_code == 410


def test_changed_dns_stops_before_authentication(monkeypatch):
    monkeypatch.setattr(deployment, 'resolve_server', lambda server: '9.9.9.9')
    FakeSSH.all = []
    with pytest.raises(DeploymentError, match='changed'):
        Deployer(Pair(**pair_data()), pins(), lambda *_: None, ssh_factory=FakeSSH).deploy('test')
    assert not FakeSSH.all


def test_cancel_before_authentication(monkeypatch):
    FakeSSH.all = []
    with pytest.raises(DeploymentError, match='safe stage'):
        Deployer(Pair(**pair_data()), pins(), lambda *_: None, lambda: True, FakeSSH).deploy('test')
    assert not FakeSSH.all


@pytest.mark.parametrize('role', ['iran', 'foreign'])
def test_native_installer_payload_contract(monkeypatch, role):
    configs = fresh_configuration(Pair(**pair_data()), pins())
    installer = object.__new__(remote.Installer)
    installer.c = configs[role]; installer.role = role
    calls = []

    def api(path, data=None, form=False):
        calls.append((path, data, form))
        if path == 'inbounds/list':
            return []
        if path == 'inbounds/add':
            return {'id': data['port']}
    installer.api = api
    monkeypatch.setattr(remote, 'ROOT', Path('tunnel_app/templates'))
    monkeypatch.setattr(remote, 'run', lambda *_args, **_kwargs: None)
    monkeypatch.setattr(remote, 'write', lambda *_args, **_kwargs: None)
    monkeypatch.setattr(remote.time, 'sleep', lambda *_: None)
    installer.native()
    template = json.loads(next(data for path, data, form in calls if path == 'xray/update')['xraySetting'])
    inbounds = [data for path, data, _ in calls if path == 'inbounds/add']
    if role == 'foreign':
        assert len(json.loads(inbounds[0]['settings'])['clients']) == 5
        assert json.loads(inbounds[0]['streamSettings'])['tlsSettings']['serverName'] == 'exit.example.com'
        assert len([p for p, *_ in calls if p == 'hosts/add']) == 2
        reverse = next(o for o in template['outbounds'] if o['tag'] == 'connect-to-iran')
        assert reverse['settings']['address'] == 'ir.example.com'
        assert reverse['streamSettings']['tlsSettings']['allowInsecure'] is False
    else:
        assert [i['port'] for i in inbounds] == [9443, 443]
        assert template['outbounds'][0]['protocol'] == 'blackhole'
        assert json.loads(inbounds[1]['settings'])['rewriteAddress'] == '127.0.0.1'


def test_pinned_host_key_is_checked_before_password_auth():
    """Real Paramiko SSH handshake against a local test-only socket."""
    key = paramiko.RSAKey.generate(2048)
    wrong = paramiko.RSAKey.generate(2048)
    listener = socket.socket(); listener.bind(('127.0.0.1', 0)); listener.listen(1)
    port = listener.getsockname()[1]
    calls = []

    class ServerAuth(paramiko.ServerInterface):
        def check_auth_password(self, username, password):
            calls.append((username, password)); return paramiko.AUTH_FAILED

    def serve():
        conn, _ = listener.accept()
        transport = paramiko.Transport(conn); transport.add_server_key(key)
        try:
            transport.start_server(server=ServerAuth())
            transport.accept(timeout=2)
        except EOFError:
            pass  # The client closes as soon as the untrusted host key is seen.
        finally:
            transport.close(); listener.close()
    thread = threading.Thread(target=serve); thread.start()
    pin = {'ip': '127.0.0.1', 'port': port, 'algorithm': wrong.get_name(), 'key': wrong.get_base64()}
    server = Server(**dict(pair_data()['iran'], port=port))
    try:
        with pytest.raises(DeploymentError, match='host key changed'):
            SSH(server, pin)
    finally:
        thread.join(timeout=4)
    assert calls == []


def test_restart_marks_running_job_interrupted_without_credentials(tmp_path):
    app = create_app(tmp_path, PASSWORD, {ORIGIN})
    state = app.state.manager
    job = {'id': 'test', 'status': 'running', 'events': [], 'stage': 3, 'created_at': 'now', 'domains': {}}
    state.save(job); state.close()
    app = create_app(tmp_path, PASSWORD, {ORIGIN})
    assert app.state.manager.jobs['test']['status'] == 'interrupted'
    assert 'credentials were discarded' in app.state.manager.jobs['test']['error']
    app.state.manager.close()


def test_certificate_copy_before_service_exists_and_restart_after_renewal(tmp_path):
    """The first TLS copy must not try to restart a nonexistent unit."""
    unit = tmp_path / 'backpack-second.service'
    invoked = tmp_path / 'restart-called'
    install = tmp_path / 'install'
    install.write_text('#!/bin/sh\nexit 0\n'); install.chmod(0o755)
    systemctl = tmp_path / 'systemctl'
    systemctl.write_text(f'#!/bin/sh\ntest -f "{unit}" || exit 5\ntouch "{invoked}"\n')
    systemctl.chmod(0o755)
    hook = remote.backpack_certificate_hook('ir.example.com').replace('/etc/systemd/system/backpack-second.service', str(unit))
    env = dict(os.environ, PATH=str(tmp_path) + ':' + os.environ['PATH'])
    subprocess.run(['sh'], input=hook, text=True, env=env, check=True)
    assert not invoked.exists()
    unit.touch()
    subprocess.run(['sh'], input=hook, text=True, env=env, check=True)
    assert invoked.exists()


def test_hosted_guards(tmp_path):
    origin = 'https://hub.example.com'
    with TestClient(create_app(tmp_path, PASSWORD, {origin}), base_url=origin) as c:
        c.headers['Origin'] = origin
        assert 'max-age=' in c.get('/').headers['strict-transport-security']
        assert c.post('/api/operator/login', json=[]).status_code == 400
        login(c)
        assert all(cookie.secure for cookie in c.cookies.jar)
        assert c.post('/api/preflight', json=pair_data()).status_code == 422
        assert c.post('/api/logout', json={}).status_code == 200
        assert c.get('/api/jobs').status_code == 401


def test_multicast_is_not_a_server(monkeypatch):
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *args, **kwargs: [(0, 0, 0, '', ('224.0.0.1', 0))])
    with pytest.raises(DeploymentError):
        security.resolve_server(Server(**pair_data()['iran']))


def test_missing_transport_stops_before_review(client, tmp_path, monkeypatch):
    from tunnel_app import app
    monkeypatch.setattr(app, 'HERE', tmp_path)
    login(client)
    for method in ('rakhsh', 'ctunnel'):
        response = client.post('/api/preflight', json={**pair_data(), 'method': method})
        assert response.status_code == 422
        assert 'unavailable' in response.json()['detail']
    assert not client.app.state.manager.pending
