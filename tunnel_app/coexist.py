"""Deploy a separate pair of instances without reconfiguring existing panels."""
from datetime import datetime, timezone
import json
import re
import secrets
import shlex

from .hub import VPN, bundles as method_bundles, configure
from .deployment import Deployer, HERE, fresh_configuration
from .security import DeploymentError, resolve_server

PORT_NAMES = ('panel', 'subscription', 'native_entry', 'backpack_entry', 'carrier',
              'backpack_carrier', 'vless_local', 'api', 'metrics')


def allocate_ports(used, count=len(PORT_NAMES)):
    """Stay outside privileged and usual ephemeral ranges; never reuse a port."""
    occupied = set(used)
    available = [port for port in range(20000, 30000) if port not in occupied]
    if len(available) < count:
        raise DeploymentError('Not enough unused ports between 20000 and 29999. No existing listener will be replaced.')
    return dict(zip(PORT_NAMES[:count], available[:count]))


def instance_configuration(pair, pins, reports, job_id):
    if not re.fullmatch(r'[a-f0-9]{24}', job_id):
        raise DeploymentError('Invalid isolated deployment identifier.')
    configs = fresh_configuration(pair, pins)
    ports = {role: allocate_ports(reports[role]['used_ports']) for role in configs}
    if pair.method == 'ctunnel':
        common = allocate_ports({p for role in reports for p in reports[role]['used_ports']} |
                                {p for values in ports.values() for p in values.values()}, 1)['panel']
        for values in ports.values():
            values['carrier'] = common
    for role, config in configs.items():
        config.update(deployment_mode='alongside', deployment_id=job_id,
                      root='/opt/relaydesk-instances/' + job_id, ports=ports,
                      certificate=reports[role]['certificate'],
                      protected=reports[role]['protected'])
    return configs


def isolated_rotation(configs, tokens):
    c = configs['iran']
    bundles = []
    for name, key, label in method_bundles(c.get('method','both')):
        sub_id = secrets.token_hex(20)
        bundles.append({'name': name, 'port': c['ports']['iran'][key], 'label': label,
                        'email': 'subscription-' + name + '-five', 'sub_id': sub_id,
                        'url': 'https://' + c['iran']['domain'] + ':' + str(c['ports']['iran']['subscription'])
                        + c['sub_path'] + sub_id})
    config = {name: {'base': 'https://' + configs[role]['panel']['domain'] + ':'
                    + str(c['ports'][role]['panel']) + '/' + configs[role]['panel']['path'] + '/panel/api/',
                    'token': tokens[role]['token']} for name, role in (('germany', 'foreign'), ('iran', 'iran'))}
    config.update(managed_emails=[u['email'] for u in c['clients']], inbound_id=tokens['foreign']['inbound_id'],
                  interval_seconds=259200, grace_seconds=7200, entry_domain=c['iran']['domain'],
                  tls_domain=c['foreign']['domain'], ws_path=c['ws_path'], exit_ip=c['foreign']['ip'],
                  xray_binary=c['root'] + '/x-ui/bin/xray-linux-amd64', runtime_dir=c['root'] + '/probe', bundles=bundles)
    config["warp"] = c.get("method") == "warp"
    return config


class CoexistDeployer(Deployer):
    def check(self):
        reports = {}
        for role in ('iran', 'foreign'):
            self.boundary()
            server = getattr(self.pair, role)
            if resolve_server(server) != self.pins[role]['ip']:
                raise DeploymentError('DNS changed. Review the connection again.')
            connection = self.ssh_factory(server, self.pins[role])
            self.connections[role] = connection
            command = 'python3 - inspect ' + ' '.join(map(shlex.quote, [server.domain, self.pins[role]['ip'], self.pair.method, role]))
            reports[role] = json.loads(connection.run(command, (HERE / 'coexist_remote.py').read_text(), timeout=60))
        return reports

    def execute(self, role, stage, timeout=600):
        self.boundary()
        try:
            return json.loads(self.connections[role].run('python3 ' + self.root + '/coexist_remote.py '
                                                        + stage + ' ' + self.root, timeout=timeout))
        except DeploymentError:
            raise DeploymentError(role.title() + ': isolated ' + stage + ' failed. Inspect '
                                  + self.root + '/install.log. Only this new instance will be stopped.') from None

    def upload_config(self, role, config):
        self.connections[role].put(self.root + '/deployment.json', json.dumps(config))

    def deploy(self, job_id):
        claimed = []
        try:
            self.emit(0, 'Checking both servers for available ports and existing installations.')
            reports = self.check()
            for role, report in reports.items():
                if not report['eligible']:
                    raise DeploymentError(role.title() + ': ' + ' '.join(report['reasons']))
            configs = instance_configuration(self.pair, self.pins, reports, job_id)
            method = self.pair.method
            profile = configure(configs, method)
            self.root = configs['iran']['root']
            for role, connection in self.connections.items():
                self.boundary()
                ports = configs[role]['ports'][role]
                self.emit(0, role.title() + ' unused ports: ' + ', '.join(f'{name}={port}' for name, port in ports.items()))
                # Atomic mkdir protects instance names; a remote lease then
                # serializes port claims across independent application hosts.
                connection.run('umask 077; install -d -m 711 /opt/relaydesk-instances; mkdir -m 711 ' + self.root)
                claimed.append(role)
                self.upload_config(role, configs[role])
                connection.put(self.root+'/hub_remote.py', (HERE/'hub_remote.py').read_bytes())
                if method in ('rakhsh','ctunnel'):
                    binary='rakhsh' if method=='rakhsh' else 'ctunnel-engine'
                    connection.put(self.root+'/'+binary, (HERE/'assets'/binary).read_bytes())
                for name, path in {'coexist_remote.py': HERE / 'coexist_remote.py', 'remote.py': HERE / 'remote.py',
                                   'rotate_vless.py': HERE.parent / 'rotate_vless.py',
                                   'xray.json': HERE / 'templates/xray.json'}.items():
                    connection.put(self.root + '/' + name, path.read_bytes())
                self.execute(role, 'claim')
            self.emit(1, 'Preparing missing system packages for this method.')
            for role in self.connections:
                self.execute(role,'packages',1000)
            if method in VPN:
                self.emit(3, 'Starting the isolated entry and foreign exit.')
                for role in ('iran','foreign'):
                    self.execute(role,'vpn')
                self.emit(6, 'Checking the new services, ports and protected configurations.')
                for role in self.connections:
                    self.execute(role,'verify_vpn',90)
                return dict(profile=profile,subscriptions=[],panels=[],instance_root=self.root,
                            ports=configs['iran']['ports'],checks={'existing_services_preserved':True})
            for stage, operation, message, timeout in [
                (1, 'certificates', 'Preparing certificates in this instance only; existing certificate services keep running.', 650),
                (2, 'panel', 'Installing separate Sanaei binaries, databases, and internal API ports.', 600),
                (3, 'native', 'Configuring the private VLESS endpoint and selected route.', 180),
                (4, 'backpack', 'Building independent BackPack services with unique names.', 600),
            ]:
                if operation=='backpack' and method not in ('both','backpack'):
                    if method not in ('rakhsh','ctunnel'):
                        continue
                    operation, message = 'transport', 'Installing the selected '+method+' transport.'
                self.emit(stage, message)
                for role in ('iran', 'foreign'):
                    self.execute(role, operation, timeout)
            self.emit(5, 'Adding firewall rules restricted to the new ports; existing rules and default policies stay intact.')
            tokens = {role: self.execute(role, 'activate') for role in ('iran', 'foreign')}
            configs['iran']['rotation'] = isolated_rotation(configs, tokens)
            self.connections['iran'].put(self.root + '/rotation-input.json', json.dumps(configs['iran']['rotation']))
            self.execute('iran', 'set_rotation')
            self.emit(6, 'Publishing five domain profiles per subscription.')
            subscriptions = self.execute('iran', 'subscriptions')
            self.emit(7, 'Testing every new client path, scheduling isolated rotation, and comparing existing service identities and configuration hashes.')
            status = self.execute('iran', 'rotation', 330)
            for role in ('iran', 'foreign'):
                self.execute(role, 'verify', 180)
            return {'subscriptions': subscriptions,
                    'panels': [{'role': role, 'url': 'https://' + config['panel']['domain'] + ':'
                                + str(config['ports'][role]['panel']) + '/' + config['panel']['path'] + '/',
                                'username': config['panel']['username'], 'password': config['panel']['password']}
                               for role, config in configs.items()],
                    'rotation': status, 'ports': configs['iran']['ports'], 'deployment_mode': 'alongside',
                    'instance_root': self.root,
                    'checks': {'profiles_per_tunnel': 5, 'tunnels': len(subscriptions), 'egress_verified': True,
                               'existing_services_preserved': True},
                    'domains': {role: getattr(self.pair, role).domain for role in ('iran', 'foreign')},
                    'completed_at': datetime.now(timezone.utc).isoformat()}
        except Exception:
            # Fixed instance ID/root scope; never run the old deployment scripts
            # or stop a preexisting unit, even during failure recovery.
            for role in claimed:
                try:
                    self.connections[role].run('python3 ' + self.root + '/coexist_remote.py rollback ' + self.root, timeout=90)
                except Exception:
                    self.emit(0, role.title() + ': automatic cleanup could not finish; inspect the new instance at ' + self.root)
            raise
        finally:
            self.close()
