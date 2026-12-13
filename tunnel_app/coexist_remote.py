#!/usr/bin/env python3
"""Standalone isolated installer. Inspection runs over stdin, without imports
from an installed Relaydesk or writes to existing panels and tunnel services.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request

INSTANCE_PARENT = Path('/opt/relaydesk-instances')
PROTECTED_FILES = ('/usr/local/x-ui/bin/config.json', '/etc/backpack/second.toml',
                   '/etc/systemd/system/x-ui.service', '/etc/systemd/system/backpack-second.service')


def command(*args, check=True, **kwargs):
    result = subprocess.run(args, capture_output=True, timeout=kwargs.pop('timeout', 30), **kwargs)
    if check and result.returncode:
        raise RuntimeError('Required command failed: ' + Path(args[0]).name)
    return result


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snapshot(before=None):
    if before is None:
        paths = [path for path in PROTECTED_FILES if Path(path).exists()]
        if INSTANCE_PARENT.exists():
            for pattern in ('*/x-ui/bin/config.json', '*/backpack/config.toml'):
                paths.extend(str(path) for path in INSTANCE_PARENT.glob(pattern))
        raw = command('systemctl', 'list-units', '--type=service', '--state=running',
                      '--no-legend', '--plain').stdout.decode()
        units = [line.split()[0] for line in raw.splitlines() if line.split()
                 and re.search(r'x-ui|xray|backpack|rakhsh|rdwg|rdpersonal|rdudp|vless|ctunnel|frp|rathole|sing-box|gost|tunnel|relaydesk-[a-f0-9]+-panel', line.split()[0], re.I)]
    else:
        paths, units = before['files'], before['services']
    return {'files': {path: file_hash(path) if Path(path).exists() else None for path in paths},
            'services': {unit: command('systemctl', 'show', unit, '-p', 'MainPID', '-p', 'ActiveState',
                                      '-p', 'NRestarts').stdout.decode() for unit in units}}


def configured_ports(value):
    ports = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key.lower().endswith('port') and isinstance(child, (str, int)) and str(child).isdigit():
                if 0 < int(child) < 65536:
                    ports.add(int(child))
            ports.update(configured_ports(child))
    elif isinstance(value, list):
        for child in value:
            ports.update(configured_ports(child))
    elif isinstance(value, str):
        ports.update(int(p) for p in re.findall(r':(\d{1,5})(?!\d)', value) if 0 < int(p) < 65536)
        if value.lstrip().startswith(('{', '[')):
            try:
                ports.update(configured_ports(json.loads(value)))
            except ValueError:
                pass
    return ports


def used_ports():
    ports = set()
    for name in ('tcp', 'tcp6', 'udp', 'udp6'):
        path = Path('/proc/net') / name
        if path.exists():
            for line in path.read_text().splitlines()[1:]:
                port = int(line.split()[1].split(':')[1], 16)
                if port:
                    ports.add(port)
    # Reserve disabled inbounds and pending instances as well as live sockets.
    db_path = Path('/etc/x-ui/x-ui.db')
    if db_path.exists():
        with sqlite3.connect('file:' + str(db_path) + '?mode=ro', uri=True) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'inbounds' in tables:
                ports.update(int(row[0]) for row in db.execute('SELECT port FROM inbounds') if row[0])
            if 'settings' in tables:
                for key, value in db.execute('SELECT key,value FROM settings'):
                    ports.update(configured_ports({key: value}))
    paths = [Path('/usr/local/x-ui/bin/config.json')]
    paths.extend(Path('/etc/backpack').glob('*.toml'))
    for path in paths:
        if path.exists():
            raw = path.read_text()
            ports.update(configured_ports(json.loads(raw) if path.suffix == '.json' else raw))
    if INSTANCE_PARENT.exists():
        for path in INSTANCE_PARENT.glob('*/lease.json'):
            ports.update(json.loads(path.read_text())['ports'])
    return sorted(ports)


def certificate_plan(domain, ports):
    candidates = [Path('/etc/letsencrypt/live') / domain / 'fullchain.pem']
    candidates.extend(Path('/etc/letsencrypt/live').glob('*/fullchain.pem'))
    for cert in dict.fromkeys(candidates):
        key = cert.parent / 'privkey.pem'
        if not cert.exists() or not key.exists():
            continue
        # OpenSSL treats several x509 checking flags as alternative operations;
        # a combined -checkhost/-checkend invocation can skip hostname checking.
        host = command('openssl', 'x509', '-in', str(cert), '-noout', '-checkhost', domain, check=False)
        expiry = command('openssl', 'x509', '-in', str(cert), '-noout', '-checkend', '86400', check=False)
        if host.returncode == 0 and b'does match certificate' in host.stdout and expiry.returncode == 0:
            pub_cert = command('openssl', 'x509', '-in', str(cert), '-pubkey', '-noout').stdout
            pub_key = command('openssl', 'pkey', '-in', str(key), '-pubout').stdout
            if pub_cert == pub_key:
                return {'method': 'reuse', 'cert': str(cert), 'key': str(key)}, None
    if 80 in ports:
        return None, ('TCP 80 is occupied and no usable existing certificate matches this hostname. '
                      'Use a hostname with a valid certificate already on this VPS, or prepare its certificate first. '
                      'No existing web server will be stopped for issuance.')
    if not shutil.which('certbot'):
        return None, 'Certbot is required to issue a certificate for this hostname. No packages will be installed on an existing VPS automatically.'
    return {'method': 'issue'}, None


def inspect(domain, ip, method='both', role='iran'):
    reasons = []
    release = Path('/etc/os-release').read_text()
    if os.getuid() != 0:
        reasons.append('Root SSH access is required.')
    if not re.search(r'^ID="?(ubuntu|debian)"?$', release, re.M):
        reasons.append('Use an Ubuntu or Debian VPS.')
    if os.uname().machine != 'x86_64' or not Path('/run/systemd/system').exists():
        reasons.append('An x86_64 VPS with systemd is required.')
    for tool in ('systemctl', 'useradd', 'runuser', 'apt-get'):
        if not shutil.which(tool):
            reasons.append('Required existing tool is missing: ' + tool + '.')
    if {r[4][0] for r in socket.getaddrinfo(domain, None, type=socket.SOCK_STREAM)} != {ip}:
        reasons.append('The domain must resolve to this VPS from its own resolver.')
    if shutil.disk_usage('/').free < 1024 ** 3:
        reasons.append('At least 1 GiB of free disk space is required.')
    ports = used_ports()
    cert, problem = certificate_plan(domain, ports) if shutil.which('openssl') else (None, None)
    if method in ('wireguard','openvpn-tcp','openvpn-udp'):
        cert, problem = {}, None
        if role=='foreign' and not Path('/dev/net/tun').exists():
            reasons.append('Enable TUN on the foreign VPS before deploying a VPN.')
    elif problem and problem.startswith('Certbot is required'):
        cert, problem = {'method':'issue'},None
    elif not shutil.which('openssl'):
        if 80 in ports:
            reasons.append('Install OpenSSL first to check the existing certificate.')
        cert={'method':'issue'}
    if method=='warp' and role=='foreign':
        try:
            trace=command('curl','--noproxy','','--socks5-hostname','127.0.0.1:40000','-fsS','--max-time','10',
                          'https://www.cloudflare.com/cdn-cgi/trace').stdout
            if b'warp=on' not in trace.splitlines(): raise ValueError()
        except Exception:
            reasons.append('WARP requires an active foreign WARP SOCKS proxy on 127.0.0.1 port 40000.')
    if problem:
        reasons.append(problem)
    protected = snapshot() if shutil.which('systemctl') and Path('/run/systemd/system').exists() else {'files': {}, 'services': {}}
    return {'eligible': not reasons, 'reasons': reasons, 'used_ports': ports,
            'certificate': cert, 'protected': protected}


class Instance:
    def __init__(self, root):
        self.root = Path(root)
        if self.root.parent != INSTANCE_PARENT or not re.fullmatch('[a-f0-9]{24}', self.root.name):
            raise RuntimeError('Invalid instance path')
        self.c = json.loads((self.root / 'deployment.json').read_text())
        if self.c['deployment_id'] != self.root.name or self.c['root'] != str(self.root):
            raise RuntimeError('Instance identity mismatch')
        self.role, self.id = self.c['role'], self.root.name
        self.p = self.c['ports'][self.role]
        if set(self.p) != {'panel', 'subscription', 'native_entry', 'backpack_entry', 'carrier',
                           'backpack_carrier', 'vless_local', 'api', 'metrics'}:
            raise RuntimeError('Invalid port plan')
        if len(set(self.p.values())) != len(self.p) or any(type(p) is not int or not 20000 <= p < 30000 for p in self.p.values()):
            raise RuntimeError('Invalid selected ports')
        self.prefix = 'relaydesk-' + self.id
        self.user = 'rd-' + self.id[:16]
        self.chain = 'RD' + self.id[:16]
        self.env = dict(os.environ, XUI_DB_FOLDER=str(self.root / 'db'), XUI_DB_TYPE='sqlite',
                        XUI_BIN_FOLDER=str(self.root / 'x-ui/bin'), XUI_LOG_FOLDER=str(self.root / 'logs'),
                        XUI_MAIN_FOLDER=str(self.root / 'x-ui'), XUI_PORT=str(self.p['panel']),
                        XUI_NODE_TOKEN_KEY_FILE=str(self.root / 'db/node-token.key'), NODE_TOKEN_ENCRYPTION='')

    def run(self, *args, check=True, timeout=600, panel=False):
        with (self.root / 'install.log').open('ab') as log:
            actual = ('runuser', '-u', self.user, '--', *args) if panel else args
            result = subprocess.run(actual, stdout=log, stderr=log, timeout=timeout, check=check,
                                    env=self.env if panel else os.environ,
                                    cwd=str(self.root / 'x-ui') if panel else None)
        return result

    def write(self, name, value, mode=0o600):
        path = self.root / name
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value, indent=2))
        path.chmod(mode)
        return path

    def assert_preserved(self):
        if snapshot(self.c['protected']) != self.c['protected']:
            raise RuntimeError('Existing tunnel configuration or service identity changed')

    def claim(self):
        with open('/run/relaydesk-port-allocation.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assert_preserved()
            busy = set(used_ports())
            if busy.intersection(self.p.values()):
                raise RuntimeError('Selected ports were reserved by another service')
            for port in self.p.values():
                for kind in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
                    with socket.socket(type=kind) as sock:
                        sock.bind(('0.0.0.0', port))
            for suffix in ('panel','backpack','firewall','rotation','certificates','vpn','ct','stream','datagram'):
                if Path('/etc/systemd/system/' + self.prefix + '-' + suffix + '.service').exists():
                    raise RuntimeError('Refuse to replace an existing unit')
            self.run('useradd', '--system', '--user-group', '--home-dir', '/nonexistent', '--shell', '/usr/sbin/nologin', self.user)
            self.write('lease.json', {'ports': list(self.p.values()), 'id': self.id})

    def packages(self):
        import hub_remote
        hub_remote.packages(self.role,self.c['method'],self.c['certificate'],self.run)

    def vpn(self):
        import hub_remote
        hub_remote.vpn(self)

    def verify_vpn(self):
        import hub_remote
        hub_remote.verify_vpn(self)

    def transport(self):
        import hub_remote
        hub_remote.transport(self)

    def certbot_args(self):
        return ['--config', '/dev/null', '--config-dir', str(self.root / 'acme'),
                '--work-dir', str(self.root / 'acme-work'), '--logs-dir', str(self.root / 'acme-logs'),
                '--no-directory-hooks']

    def certificates(self):
        cert = self.c['certificate']
        if cert['method'] == 'issue':
            # Never stop a listener or use existing certbot renewal hooks.
            with socket.socket() as sock:
                sock.bind(('0.0.0.0', 80))
            self.run('certbot', 'certonly', *self.certbot_args(), '--standalone', '--non-interactive',
                     '--agree-tos', '--register-unsafely-without-email', '--preferred-challenges', 'http',
                     '-d', self.c['panel']['domain'], timeout=600)
            cert = {'method': 'issue', 'cert': str(self.root / 'acme/live' / self.c['panel']['domain'] / 'fullchain.pem'),
                    'key': str(self.root / 'acme/live' / self.c['panel']['domain'] / 'privkey.pem')}
            self.c['certificate'] = cert
            self.write('deployment.json', self.c)
        self.copy_certificates()

    def copy_certificates(self):
        cert = self.c['certificate']
        for source, target in ((cert['cert'], 'tls/fullchain.pem'), (cert['key'], 'tls/privkey.pem')):
            path = self.write(target, Path(source).read_text(), 0o640)
            self.run('chown', 'root:' + self.user, str(path))
        (self.root / 'tls').chmod(0o750)
        self.run('chown', 'root:' + self.user, str(self.root / 'tls'))
        if (self.root / 'backpack').exists():
            for name in ('fullchain.pem', 'privkey.pem'):
                self.write('backpack/' + name, (self.root / 'tls' / name).read_text(), 0o640)
                self.run('chown', 'root:' + self.user, str(self.root / 'backpack' / name))

    def base_template(self):
        template = json.loads((self.root / 'xray.json').read_text())
        template['inbounds'][0]['port'] = self.p['api']
        template['metrics']['listen'] = '127.0.0.1:' + str(self.p['metrics'])
        return template

    def download(self, url, digest, path):
        self.run('curl', '-fL', '--retry', '2', '--connect-timeout', '15', '--max-time', '300',
                 '--proto', '=https', '--proto-redir', '=https', url, '-o', str(path), timeout=360)
        if file_hash(path) != digest:
            raise RuntimeError('Release checksum mismatch')

    def unit(self, suffix, body, timer=False):
        name = self.prefix + '-' + suffix + ('.timer' if timer else '.service')
        path = Path('/etc/systemd/system') / name
        # claim() checked names before any writes. Every filename contains the
        # full deployment identifier; no legacy unit is ever addressed.
        path.write_text(body)
        path.chmod(0o644)
        return name

    def panel(self):
        from remote import XUI_URL, XUI_SHA
        archive = self.root / 'x-ui.tar.gz'
        self.download(XUI_URL, XUI_SHA, archive)
        if (self.root / 'x-ui').exists():
            raise RuntimeError('Refuse to replace an instance panel')
        self.run('tar', '-xzf', str(archive), '-C', str(self.root))
        for name in ('db', 'logs', 'probe'):
            (self.root / name).mkdir(mode=0o700)
            self.run('chown', self.user + ':' + self.user, str(self.root / name))
        self.run('chown', '-R', self.user + ':' + self.user, str(self.root / 'x-ui/bin'))
        panel = self.c['panel']
        self.run(str(self.root / 'x-ui/x-ui'), 'setting', '-username', panel['username'],
                 '-password', panel['password'], '-webBasePath', '/' + panel['path'] + '/',
                 '-port', str(self.p['panel']), '-listenIP', '0.0.0.0',
                 '-webCert', str(self.root / 'tls/fullchain.pem'),
                 '-webCertKey', str(self.root / 'tls/privkey.pem'), panel=True)
        settings = {'subEnable': 'true' if self.role == 'iran' else 'false', 'subListen': '0.0.0.0',
                    'subPort': str(self.p['subscription']), 'subPath': self.c['sub_path'],
                    'subCertFile': str(self.root / 'tls/fullchain.pem'), 'subKeyFile': str(self.root / 'tls/privkey.pem'),
                    'subUpdates': '1', 'xrayTemplateConfig': json.dumps(self.base_template())}
        with sqlite3.connect(self.root / 'db/x-ui.db') as db:
            for key, value in settings.items():
                row = db.execute('UPDATE settings SET value=? WHERE key=?', (value, key))
                if not row.rowcount:
                    db.execute('INSERT INTO settings (key,value) VALUES (?,?)', (key, value))
        # sqlite3's context manager commits but does not close. Close before
        # starting the unprivileged panel and hand off any WAL/SHM files too.
        db.close()
        self.run('chown', '-R', self.user + ':' + self.user, str(self.root / 'db'))
        environment = '\n'.join('Environment=' + key + '=' + self.env[key]
                                for key in ('XUI_DB_FOLDER', 'XUI_DB_TYPE', 'XUI_BIN_FOLDER', 'XUI_LOG_FOLDER',
                                            'XUI_MAIN_FOLDER', 'XUI_PORT', 'XUI_NODE_TOKEN_KEY_FILE', 'NODE_TOKEN_ENCRYPTION'))
        self.unit('panel', f'''[Unit]
Description=Relaydesk isolated Sanaei panel {self.id}
After=network-online.target
[Service]
User={self.user}
Group={self.user}
WorkingDirectory={self.root}/x-ui
{environment}
ExecStart={self.root}/x-ui/x-ui
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths={self.root}/db {self.root}/logs {self.root}/x-ui/bin
CapabilityBoundingSet=
[Install]
WantedBy=multi-user.target
''')
        self.run('systemctl', 'daemon-reload')
        self.run('systemctl', 'enable', '--now', self.prefix + '-panel.service')
        raw = command('runuser', '-u', self.user, '--', str(self.root / 'x-ui/x-ui'), 'setting', '-getApiToken', '-tokenName', 'relaydesk',
                      '-tokenScope', 'admin', env=self.env, cwd=str(self.root / 'x-ui')).stdout.decode()
        self.write('panel-token', re.search(r'apiToken: (\S+)', raw).group(1))
        for attempt in range(20):
            try:
                self.api('inbounds/list')
                break
            except Exception:
                if attempt == 19:
                    raise
                time.sleep(1)

    def api(self, path, data=None, form=False):
        panel = self.c['panel']
        base = 'https://' + panel['domain'] + ':' + str(self.p['panel']) + '/' + panel['path'] + '/panel/api/'
        headers = {'Authorization': 'Bearer ' + (self.root / 'panel-token').read_text()}
        body = None
        if data is not None:
            body = (urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
            headers['Content-Type'] = 'application/x-www-form-urlencoded' if form else 'application/json'
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(urllib.request.Request(base + path, data=body, headers=headers), timeout=35) as response:
            result = json.load(response)
        if not result.get('success'):
            raise RuntimeError('Isolated panel API rejected an operation')
        return result.get('obj')

    def tls(self, ws=False):
        stream = {'network': 'ws' if ws else 'tcp', 'security': 'tls', 'tlsSettings': {
            'minVersion': '1.2', 'serverName': self.c['panel']['domain'], 'alpn': ['http/1.1'],
            'certificates': [{'certificateFile': str(self.root / 'tls/fullchain.pem'),
                              'keyFile': str(self.root / 'tls/privkey.pem')}]}}
        if ws:
            stream['wsSettings'] = {'path': self.c['ws_path'], 'host': self.c['foreign']['domain']}
        return stream

    def native(self):
        from remote import Installer
        inbound = Installer.inbound
        c, p, template = self.c, self.p, self.base_template()
        method=c.get('method','both')
        reverse=method in ('native','both','music','warp')
        if self.role=='iran' and not reverse:
            return
        if self.api('inbounds/list'):
            raise RuntimeError('Isolated panel already has inbounds')
        if self.role == 'foreign':
            row = inbound(p['vless_local'], 'vless', {'clients': c['clients'], 'decryption': 'none', 'fallbacks': []},
                          self.tls(True), 'Isolated foreign VLESS service', True)
            row['listen'] = '127.0.0.1'
            rows = [row]
            template['outbounds'].extend([
                {'tag': 'reverse-local', 'protocol': 'freedom', 'settings': {
                    'redirect': '127.0.0.1:' + str(p['vless_local']), 'finalRules': [
                        {'action': 'allow', 'network': 'tcp', 'ip': ['127.0.0.1/32'], 'port': p['vless_local']}, {'action': 'block'}]}},
                {'tag': 'reverse-connect', 'protocol': 'vless', 'settings': {
                    'address': c['iran']['domain'], 'port': c['ports']['iran']['carrier'], 'id': c['tunnel_uuid'],
                    'encryption': 'none', 'reverse': {'tag': 'from-iran'}}, 'streamSettings': {
                        'network': 'tcp', 'security': 'tls', 'tlsSettings': {'serverName': c['iran']['domain'],
                        'allowInsecure': False, 'alpn': ['http/1.1']}}}])
            rule = {'type': 'field', 'inboundTag': ['from-iran'], 'outboundTag': 'reverse-local'}
        else:
            client = {'id': c['tunnel_uuid'], 'email': 'isolated-reverse-peer', 'enable': True, 'flow': '',
                      'limitIp': 0, 'totalGB': 0, 'expiryTime': 0, 'reset': 0,
                      'subId': secrets.token_hex(16), 'reverse': {'tag': 'to-foreign'}}
            rows = [inbound(p['carrier'], 'vless', {'clients': [client], 'decryption': 'none', 'fallbacks': []},
                            self.tls(), 'Isolated reverse carrier'),
                    inbound(p['native_entry'], 'tunnel', {'rewriteAddress': '127.0.0.1',
                        'rewritePort': c['ports']['foreign']['vless_local'], 'allowedNetwork': 'tcp', 'followRedirect': False},
                        {'network': 'tcp', 'security': 'none'}, 'Isolated Iran entry')]
            template['outbounds'][0] = {'tag': 'deny', 'protocol': 'blackhole', 'settings': {}}
            rule = {'type': 'field', 'inboundTag': ['inbound-' + str(p['native_entry'])], 'outboundTag': 'to-foreign'}
        if reverse:
            template['routing']['rules'].insert(1, rule)
        else:
            template['outbounds']=template['outbounds'][:2]
        if self.role=='foreign' and method in ('music','warp'):
            template['routing']['rules'].insert(2,{'type':'field','domain':[
                'domain:'+domain for domain in ('doubleclick.net','googlesyndication.com','googleadservices.com','googletagservices.com')],
                'outboundTag':'blocked'})
            if method=='warp':
                template['outbounds'][0]={'tag':'direct','protocol':'socks','settings':{
                    'servers':[{'address':'127.0.0.1','port':40000}]}}
        for row in rows:
            added = self.api('inbounds/add', row)
            if row['protocol'] == 'vless' and self.role == 'foreign':
                self.write('inbound-id', str(added['id']))
                for order, key in enumerate(self.entries()):
                    self.api('hosts/add', {'inboundIds': [added['id']], 'remark': 'Isolated ' + key,
                        'hosts': [c['iran']['domain']], 'port': c['ports']['iran'][key], 'security': 'tls',
                        'sni': c['foreign']['domain'], 'hostHeader': c['foreign']['domain'],
                        'path': c['ws_path'], 'alpn': ['http/1.1'], 'fingerprint': 'chrome', 'sortOrder': order})
        self.api('xray/update', {'xraySetting': json.dumps(template)}, form=True)
        self.run('systemctl', 'restart', self.prefix + '-panel.service')
        time.sleep(2)
        self.run(str(self.root / 'x-ui/bin/xray-linux-amd64'), 'run', '-test', '-config', str(self.root / 'x-ui/bin/config.json'), panel=True)

    def backpack(self):
        from remote import BACKPACK_URL, BACKPACK_SHA
        folder = self.root / 'backpack'
        if folder.exists():
            raise RuntimeError('Isolated BackPack already exists')
        folder.mkdir(mode=0o750)
        folder.chmod(0o750)
        self.run('chown', 'root:' + self.user, str(folder))
        archive = self.root / 'backpack.tar.gz'
        self.download(BACKPACK_URL, BACKPACK_SHA, archive)
        with tarfile.open(archive, 'r:gz') as tar:
            binary = folder / 'backpack'
            binary.write_bytes(tar.extractfile('backpack').read())
            binary.chmod(0o755)
        options = {'transport': 'wssmux', 'token': self.c['backpack_token'], 'nodelay': True,
                   'keepalive_period': 30, 'mux_session': 2, 'mux_version': 2, 'mux_framesize': 32768,
                   'mux_recievebuffer': 4194304, 'mux_streambuffer': 262144, 'sniffer': False,
                   'web_port': 0, 'pprof': False, 'log_level': 'info', 'skip_optz': True,
                   'simple_auth': False, 'peer_auth': 'required'}
        if self.role == 'iran':
            options.update(bind_addr='0.0.0.0:' + str(self.p['backpack_carrier']), heartbeat=10,
                           channel_size=256, mux_con=8, accept_udp=False, proxy_protocol=False,
                           ports=['0.0.0.0:' + str(self.p['backpack_entry']) + '=127.0.0.1:' + str(self.c['ports']['foreign']['vless_local'])],
                           tls_cert=str(folder / 'fullchain.pem'), tls_key=str(folder / 'privkey.pem'))
        else:
            options.update(remote_addr=self.c['iran']['domain'] + ':' + str(self.c['ports']['iran']['backpack_carrier']),
                           connection_pool=4, retry_interval=3, dial_timeout=10, aggressive_pool=False)
        section = 'server' if self.role == 'iran' else 'client'
        path = self.write('backpack/config.toml', '[' + section + ']\n' + '\n'.join(k + ' = ' + json.dumps(v) for k, v in options.items()) + '\n')
        self.run('chown', self.user + ':' + self.user, str(path))
        self.copy_certificates()
        self.run('runuser', '-u', self.user, '--', str(binary), 'check', '-c', str(path))
        self.unit('backpack', f'''[Unit]
Description=Relaydesk isolated BackPack {self.id}
After=network-online.target
[Service]
User={self.user}
Group={self.user}
ExecStart={binary} -c {path}
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths={folder}
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
CapabilityBoundingSet=
UMask=0077
[Install]
WantedBy=multi-user.target
''')

    def entries(self):
        method=self.c.get('method','both')
        if method=='both':
            return ('native_entry','backpack_entry')
        return ('backpack_entry',) if method=='backpack' else ('native_entry',)

    def public_ports(self):
        if self.role=='iran':
            return [self.p[k] for k in ('panel','subscription',*self.entries())]
        return [self.p['panel']]

    def carriers(self):
        if self.role!='iran': return []
        method=self.c.get('method','both')
        if method=='ctunnel': return []
        ports=[] if method=='backpack' else [self.p['carrier']]
        if method in ('both','backpack'): ports.append(self.p['backpack_carrier'])
        return ports

    def transports(self):
        return {'both':['backpack.service'],'backpack':['backpack.service'],
                'rakhsh':['datagram.service','stream.service'],'ctunnel':['ct.service']}.get(self.c.get('method','both'),[])

    def firewall_apply(self):
        if self.c.get('method') in ('rakhsh','ctunnel'):
            import hub_remote
            hub_remote.firewall(self.c,True)
        # Only packets for newly allocated ports enter this new chain. Existing
        # policies, rules, NAT, routes, and unrelated traffic are untouched.
        if self.run('iptables', '-w', '10', '-S', self.chain, check=False).returncode == 0:
            self.firewall_check()
            return  # A persisted copy of this instance's rules is already active.
        public = self.public_ports()
        carriers = self.carriers()
        self.run('iptables', '-w', '10', '-N', self.chain)
        self.run('iptables', '-w', '10', '-A', self.chain, '-p', 'tcp', '-m', 'multiport', '--dports',
                 ','.join(map(str, public)), '-j', 'ACCEPT')
        if carriers:
            self.run('iptables', '-w', '10', '-A', self.chain, '-p', 'tcp', '-s', self.c['foreign']['ip'],
                     '-m', 'multiport', '--dports', ','.join(map(str, carriers)), '-j', 'ACCEPT')
        self.run('iptables', '-w', '10', '-A', self.chain, '-j', 'DROP')
        self.run('iptables', '-w', '10', '-I', 'INPUT', '1', '-p', 'tcp', '-m', 'multiport', '--dports',
                 ','.join(map(str, public + carriers)), '-j', self.chain)

    def firewall_check(self):
        public = self.public_ports()
        carriers = self.carriers()
        self.run('iptables', '-w', '10', '-C', 'INPUT', '-p', 'tcp', '-m', 'multiport', '--dports',
                 ','.join(map(str, public + carriers)), '-j', self.chain)
        self.run('iptables', '-w', '10', '-C', self.chain, '-p', 'tcp', '-m', 'multiport', '--dports',
                 ','.join(map(str, public)), '-j', 'ACCEPT')
        if carriers:
            self.run('iptables', '-w', '10', '-C', self.chain, '-p', 'tcp', '-s', self.c['foreign']['ip'],
                     '-m', 'multiport', '--dports', ','.join(map(str, carriers)), '-j', 'ACCEPT')
        self.run('iptables', '-w', '10', '-C', self.chain, '-j', 'DROP')

    def firewall_remove(self):
        if self.c.get('method') in ('rakhsh','ctunnel'):
            import hub_remote
            hub_remote.firewall(self.c,False)
        ports = self.public_ports() + (self.carriers())
        self.run('iptables', '-w', '10', '-D', 'INPUT', '-p', 'tcp', '-m', 'multiport', '--dports',
                 ','.join(map(str, ports)), '-j', self.chain, check=False)
        self.run('iptables', '-w', '10', '-F', self.chain, check=False)
        self.run('iptables', '-w', '10', '-X', self.chain, check=False)

    def activate(self):
        self.assert_preserved()
        self.unit('firewall', f'''[Unit]
Description=Firewall for Relaydesk instance {self.id} ports only
After=network-online.target ufw.service netfilter-persistent.service
Before={self.prefix}-panel.service {self.prefix}-backpack.service
[Service]
Type=oneshot
RemainAfterExit=true
ExecStart=/usr/bin/python3 {self.root}/coexist_remote.py firewall_apply {self.root}
ExecStop=/usr/bin/python3 {self.root}/coexist_remote.py firewall_remove {self.root}
[Install]
WantedBy=multi-user.target
''')
        self.unit('certificates', f'''[Unit]
Description=Refresh isolated Relaydesk certificates {self.id}
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 {self.root}/coexist_remote.py renew {self.root}
UMask=0077
''')
        self.unit('certificates', '[Timer]\nOnCalendar=daily\nPersistent=true\n[Install]\nWantedBy=timers.target\n', timer=True)
        self.run('systemctl', 'daemon-reload')
        for suffix in ('firewall.service', *self.transports(), 'certificates.timer'):
            self.run('systemctl', 'enable', '--now', self.prefix + '-' + suffix)
        return {'token': (self.root / 'panel-token').read_text(),
                'inbound_id': int((self.root / 'inbound-id').read_text()) if self.role == 'foreign' else None}

    def subscriptions(self):
        from remote import Installer
        return Installer.subscriptions(self)

    def set_rotation(self):
        self.c['rotation'] = json.loads((self.root / 'rotation-input.json').read_text())
        self.write('deployment.json', self.c)
        (self.root / 'rotation-input.json').unlink()

    def rotation_args(self):
        return ['runuser', '-u', self.user, '--', 'python3', str(self.root / 'rotate_vless.py'),
                '--config', str(self.root / 'rotation/config.json'), '--state', str(self.root / 'rotation/state.json')]

    def rotation(self):
        folder = self.root / 'rotation'
        folder.mkdir(mode=0o700)
        self.run('chown', self.user + ':' + self.user, str(folder))
        for name, value in (('config.json', self.c['rotation']), ('clients.json', self.c['clients'])):
            path = self.write('rotation/' + name, value)
            self.run('chown', self.user + ':' + self.user, str(path))
        # The user-readable rotation script and imports are root-owned and
        # immutable to the panel account; all Xray execution drops privileges.
        (self.root / 'rotate_vless.py').chmod(0o644)
        self.run(*self.rotation_args(), '--init', timeout=300)
        # The instance directory grants traversal, but module discovery needs
        # permission to list it. Load the root-owned script by its exact path.
        probe = '''import json
import runpy
import sys
from pathlib import Path

script, config, clients = map(Path, sys.argv[1:])
xray_probe = runpy.run_path(str(script))['XrayProbe']
xray_probe(json.loads(config.read_text()))(json.loads(clients.read_text()))
'''
        self.run('runuser', '-u', self.user, '--', 'python3', '-c', probe,
                 str(self.root / 'rotate_vless.py'), str(folder / 'config.json'),
                 str(folder / 'clients.json'), timeout=300)
        self.unit('rotation', f'''[Unit]
Description=Rotate isolated Relaydesk clients {self.id}
After=network-online.target {self.prefix}-panel.service
[Service]
Type=oneshot
User={self.user}
Group={self.user}
ExecStart=/usr/bin/python3 {self.root}/rotate_vless.py --config {self.root}/rotation/config.json --state {self.root}/rotation/state.json
TimeoutStartSec=300
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths={self.root}/rotation {self.root}/probe
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
CapabilityBoundingSet=
''')
        self.unit('rotation', '[Timer]\nOnCalendar=minutely\nAccuracySec=1s\nPersistent=true\n[Install]\nWantedBy=timers.target\n', timer=True)
        self.run('systemctl', 'daemon-reload')
        self.run('systemctl', 'enable', '--now', self.prefix + '-rotation.timer')
        return json.loads(command(*self.rotation_args(), '--status').stdout)

    def renew(self):
        before = file_hash(self.root / 'tls/fullchain.pem')
        if self.c['certificate']['method'] == 'issue':
            self.run('certbot', 'renew', *self.certbot_args(), '--non-interactive', timeout=600)
        self.copy_certificates()
        if before != file_hash(self.root / 'tls/fullchain.pem'):
            for suffix in ('panel.service', *self.transports()):
                self.run('systemctl', 'try-restart', self.prefix + '-' + suffix)

    def verify(self):
        from rotate_vless import subscription_links, make_links
        self.assert_preserved()
        for suffix in ('panel.service', *self.transports(), 'firewall.service'):
            self.run('systemctl', 'is-active', self.prefix + '-' + suffix)
        self.firewall_check()
        if self.role == 'iran':
            expected = make_links(self.c['rotation'], self.c['clients'])
            for bundle in self.c['rotation']['bundles']:
                if subscription_links(bundle['url']) != expected[bundle['name']]:
                    raise RuntimeError('New subscription does not match the five new profiles')
        return {'existing_services_preserved': True}

    def rollback(self):
        if not (self.root/'lease.json').exists() and self.c.get('method'): return
        for suffix in ('rotation.timer', 'certificates.timer', 'rotation.service', 'certificates.service',
                       'vpn.service', *self.transports(), 'panel.service', 'firewall.service'):
            self.run('systemctl', 'disable', '--now', self.prefix + '-' + suffix, check=False)
        if self.c.get('method') not in ('wireguard','openvpn-tcp','openvpn-udp'):
            self.firewall_remove()
        self.assert_preserved()
        self.write('cleanup.json', {'new_instance_stopped': True, 'existing_services_preserved': True})
        self.write('lease.json', {'id': self.id, 'ports': [], 'released': True})


def main():
    os.umask(0o077)
    if sys.argv[1] == 'inspect':
        print(json.dumps(inspect(*sys.argv[2:6])))
        return
    instance = Instance(sys.argv[2])
    allowed = {'packages','vpn','verify_vpn','transport','claim', 'certificates', 'panel', 'native', 'backpack', 'activate', 'subscriptions',
               'rotation', 'verify', 'rollback', 'renew', 'firewall_apply', 'firewall_remove', 'set_rotation'}
    if sys.argv[1] not in allowed:
        raise SystemExit(1)
    try:
        print(json.dumps(getattr(instance, sys.argv[1])()))
    except Exception as error:
        with (instance.root / 'install.log').open('a') as log:
            log.write('\nOperation ' + sys.argv[1] + ' stopped: ' + type(error).__name__ + '\n')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
