"""Instance-bound orchestration: one job owns its pair, no global VPS config."""
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import shlex
import uuid

from .security import DeploymentError, SSH, resolve_server

HERE = Path(__file__).parent
STAGES = ['Check both servers', 'Prepare certificates', 'Install Sanaei panels',
          'Build native reverse tunnel', 'Build BackPack tunnel', 'Secure network access',
          'Publish subscriptions', 'Enable rotation and verify']


def fresh_configuration(pair, pins):
    shared = {role: {'ip': pins[role]['ip'], 'domain': getattr(pair, role).domain}
              for role in ('iran', 'foreign')}
    shared.update(ws_path='/' + secrets.token_urlsafe(18), tunnel_uuid=str(uuid.uuid4()),
                  backpack_token=secrets.token_urlsafe(48), sub_path='/' + secrets.token_hex(16) + '/',
                  clients=[{'id': str(uuid.uuid4()), 'email': f'personal-device-{i}', 'enable': True,
                            'flow': '', 'limitIp': 0, 'totalGB': 0, 'expiryTime': 0,
                            'reset': 0, 'subId': secrets.token_hex(16)} for i in range(1, 6)])
    return {role: dict(shared, role=role, ssh_port=getattr(pair, role).port,
                       panel={'domain': getattr(pair, role).domain, 'username': 'admin_' + secrets.token_hex(4),
                              'password': secrets.token_urlsafe(24), 'path': secrets.token_urlsafe(24)})
            for role in ('iran', 'foreign')}


def rotation_config(configs, tokens):
    c = configs['iran']
    bundles = []
    for name, port, label in (('native', 443, 'Native'), ('backpack', 8443, 'BackPack')):
        sub_id = secrets.token_hex(20)
        bundles.append({'name': name, 'port': port, 'label': label, 'email': f'subscription-{name}-five',
                        'sub_id': sub_id, 'url': 'https://' + c['iran']['domain'] + ':2096'
                        + c['sub_path'] + sub_id})
    config = {role: {'base': 'https://' + configs[key]['panel']['domain'] + ':2053/'
                    + configs[key]['panel']['path'] + '/panel/api/', 'token': tokens[key]['token']}
              for role, key in (('germany', 'foreign'), ('iran', 'iran'))}
    config.update(managed_emails=[u['email'] for u in c['clients']],
                  inbound_id=tokens['foreign']['inbound_id'], interval_seconds=259200, grace_seconds=7200,
                  entry_domain=c['iran']['domain'], tls_domain=c['foreign']['domain'], ws_path=c['ws_path'],
                  exit_ip=c['foreign']['ip'], xray_binary='/usr/local/x-ui/bin/xray-linux-amd64',
                  runtime_dir='/run/vless-rotation', bundles=bundles)
    return config


class Deployer:
    def __init__(self, pair, pins, emit, cancelled=lambda: False, ssh_factory=SSH):
        self.pair, self.pins, self.emit = pair, pins, emit
        self.cancelled, self.ssh_factory = cancelled, ssh_factory
        self.connections = {}

    def boundary(self):
        if self.cancelled():
            raise DeploymentError('Stopped at a safe stage boundary. Completed server changes were retained.')

    def check(self):
        reports = {}
        for role in ('iran', 'foreign'):
            self.boundary()
            server = getattr(self.pair, role)
            if resolve_server(server) != self.pins[role]['ip']:
                raise DeploymentError('The destination address changed. Review the SSH fingerprints again.')
            try:
                connection = self.ssh_factory(server, self.pins[role])
            except DeploymentError as error:
                raise DeploymentError(role.title() + ': ' + str(error)) from None
            self.connections[role] = connection
            command = 'python3 - check ' + ' '.join(map(shlex.quote, [server.domain, self.pins[role]['ip'], role]))
            try:
                reports[role] = json.loads(connection.run(command, (HERE / 'remote.py').read_text(), timeout=45))
            except DeploymentError:
                raise DeploymentError(role.title() + ': read-only checks failed. Ensure Python 3 is installed '
                                      'and root SSH access is available. No installer step has run.') from None
        return reports

    def execute(self, role, stage, timeout=600):
        self.boundary()
        try:
            return json.loads(self.connections[role].run('python3 /opt/relaydesk/remote.py ' + stage, timeout=timeout))
        except DeploymentError:
            raise DeploymentError(f'{role.title()}: {stage} failed. Inspect /var/log/relaydesk/install.log on that VPS. '
                                  'Completed changes were retained; this app will not overwrite a partial installation.') from None

    def upload_config(self, role, config):
        self.connections[role].put('/etc/relaydesk/deployment.json', json.dumps(config))

    def deploy(self, job_id):
        if self.pair.deployment_mode == 'alongside':
            from .coexist import CoexistDeployer
            return CoexistDeployer(self.pair, self.pins, self.emit, self.cancelled,
                                   self.ssh_factory).deploy(job_id)
        try:
            self.emit(0, 'Checking OS, DNS, available ports, and existing installations on both servers.')
            reports = self.check()
            for role, report in reports.items():
                if not report['eligible']:
                    raise DeploymentError(role.title() + ': ' + ' '.join(report['reasons']))
            # Only claim and upload after BOTH read-only checks have passed.
            configs = fresh_configuration(self.pair, self.pins)
            for role, ssh in self.connections.items():
                self.boundary()
                ssh.run('umask 077; mkdir /var/lib/relaydesk-install.lock && '
                        'install -d -m 700 /etc/relaydesk /opt/relaydesk /var/log/relaydesk && '
                        '(if command -v iptables-save >/dev/null; then iptables-save > /etc/relaydesk/firewall-before.rules; fi) && '
                        'cp /etc/os-release /etc/relaydesk/os-before.txt')
                configs[role]['deployment_id'] = job_id
                self.upload_config(role, configs[role])
                files = {'remote.py': HERE / 'remote.py', 'rotate_vless.py': HERE.parent / 'rotate_vless.py',
                         'xray.json': HERE / 'templates/xray.json'}
                files.update({name: HERE / 'templates' / name for name in
                              ('backpack.service', 'vless-rotation.service', 'vless-rotation.timer')})
                for name, path in files.items():
                    ssh.put('/opt/relaydesk/' + name, path.read_bytes())
            for step, stage, message, timeout in [
                (1, 'packages', 'Installing packages and issuing trusted certificates.', 2600),
                (2, 'install', 'Installing checksum-verified Sanaei 3x-ui 3.12.0.', 600),
                (3, 'native', 'Creating panel-managed VLESS reverse routing and five accounts.', 240),
                (4, 'backpack', 'Installing the independent BackPack WSS Mux path.', 600),
            ]:
                self.emit(step, message)
                for role in ('iran', 'foreign'):
                    self.emit(step, role.title() + ': ' + message)
                    self.execute(role, stage, timeout)
            self.emit(5, 'Restricting carrier ports to the foreign peer and preserving SSH access.')
            tokens = {role: self.execute(role, 'firewall') for role in ('iran', 'foreign')}
            rotation = rotation_config(configs, tokens)
            configs['iran']['rotation'] = rotation
            self.upload_config('iran', configs['iran'])
            self.emit(6, 'Publishing two stable HTTPS subscriptions, each containing exactly five domain profiles.')
            subscriptions = self.execute('iran', 'subscriptions')
            self.emit(7, 'Testing all ten client paths and scheduling 72-hour rotation with a two-hour overlap.')
            status = self.execute('iran', 'rotation', 330)
            checks = self.execute('iran', 'verify', 180)
            # Foreign service must also be running. Do not equate panel HTTP with tunnel health.
            self.connections['foreign'].run('systemctl is-active --quiet x-ui && systemctl is-active --quiet backpack-second')
            return {'subscriptions': subscriptions,
                    'panels': [{'role': role, 'url': 'https://' + c['panel']['domain'] + ':2053/'
                                + c['panel']['path'] + '/', 'username': c['panel']['username'],
                                'password': c['panel']['password']} for role, c in configs.items()],
                    'rotation': status, 'checks': checks,
                    'domains': {role: getattr(self.pair, role).domain for role in ('iran', 'foreign')},
                    'completed_at': datetime.now(timezone.utc).isoformat()}
        finally:
            self.close()

    def close(self):
        for connection in self.connections.values():
            connection.close()
        self.connections.clear()
