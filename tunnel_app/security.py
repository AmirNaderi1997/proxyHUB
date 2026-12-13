"""Validate destinations before SSH and pin the key before sending credentials."""
import base64
import hashlib
import io
import ipaddress
import re
import socket
import time
from typing import Literal

import paramiko
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator


class DeploymentError(Exception):
    """Only these deliberately worded messages may reach a user or job log."""


def public_unicast(ip):
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


class Server(BaseModel):
    model_config = ConfigDict(extra='forbid')
    address: str = Field(min_length=1, max_length=253)
    domain: str = Field(min_length=3, max_length=253)
    port: int = Field(default=22, ge=1, le=65535)
    auth: str = 'key'
    private_key: SecretStr = SecretStr('')
    password: SecretStr = SecretStr('')
    passphrase: SecretStr = SecretStr('')

    @field_validator('address', 'domain')
    @classmethod
    def hostname(cls, value, info):
        value = value.strip().lower().rstrip('.')
        if info.field_name == 'address' and value.startswith('root@'):
            value = value[5:]
        try:
            ip = ipaddress.ip_address(value)
            if info.field_name == 'domain' or ip.version != 4 or not public_unicast(ip):
                raise ValueError('Use a public IPv4 VPS address and a DNS hostname for its domain.')
            return str(ip)
        except ValueError:
            if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}', value):
                raise ValueError('Enter a public IPv4 address or a complete DNS hostname, without a URL or port.')
            return value

    @model_validator(mode='after')
    def authentication(self):
        if self.auth not in ('key', 'password'):
            raise ValueError('Choose SSH key or password.')
        value = self.private_key if self.auth == 'key' else self.password
        if not value.get_secret_value() or len(value.get_secret_value()) > 32768:
            raise ValueError('Supply the selected SSH credential (maximum 32 KiB).')
        if self.auth == 'password':
            self.private_key = SecretStr('')
            self.passphrase = SecretStr('')
        else:
            self.password = SecretStr('')
        return self


class Pair(BaseModel):
    model_config = ConfigDict(extra='forbid')
    iran: Server
    foreign: Server
    method: Literal['both','native','backpack','music','warp','rakhsh','ctunnel','openvpn-tcp','openvpn-udp','wireguard'] = 'both'
    deployment_mode: Literal['fresh', 'alongside'] = 'fresh'


    @model_validator(mode='after')
    def isolate(self):
        if self.method != 'both':
            self.deployment_mode = 'alongside'
        return self


def public_addresses(host):
    try:
        addresses = {row[4][0] for row in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
    except OSError:
        raise DeploymentError('DNS lookup failed. Check both VPS addresses and domains.') from None
    if not addresses or any(not public_unicast(ipaddress.ip_address(ip)) for ip in addresses):
        raise DeploymentError('Only public VPS destinations are allowed. Private and local networks are blocked.')
    return addresses


def resolve_server(server):
    addresses = public_addresses(server.address)
    ipv4 = sorted(ip for ip in addresses if ipaddress.ip_address(ip).version == 4)
    if len(ipv4) != 1:
        raise DeploymentError('The VPS address must resolve to one public IPv4 address.')
    # DNS hosting provider and CNAME aliases are fine. Compare their final
    # answers with the entered VPS, and explain which requirement failed.
    domain_addresses = public_addresses(server.domain)
    if domain_addresses != {ipv4[0]}:
        domain_ipv4 = sorted(ip for ip in domain_addresses if ipaddress.ip_address(ip).version == 4)
        domain_ipv6 = sorted(ip for ip in domain_addresses if ipaddress.ip_address(ip).version == 6)
        detail = (f'DNS check for {server.domain}: expected VPS IPv4 {ipv4[0]}; '
                  f'A answers: {", ".join(domain_ipv4) or "none"}; '
                  f'AAAA answers: {", ".join(domain_ipv6) or "none"}. ')
        if domain_ipv4 == ipv4 and domain_ipv6:
            detail += ('IPv4 matches, but this installer currently configures IPv4-only listeners. '
                       'Use a hostname without an AAAA record for this deployment. ')
        else:
            detail += ('Check the domain\'s A/CNAME target against the VPS address you entered, '
                       'and allow DNS caches to refresh after a change. ')
        detail += 'Cloudflare DNS-only is supported; keep the deployment hostname gray-clouded.'
        raise DeploymentError(detail)
    return ipv4[0]


def fingerprint(key):
    return 'SHA256:' + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip('=')


def inspect_key(ip, port):
    transport = None
    try:
        transport = paramiko.Transport(socket.create_connection((ip, port), timeout=12))
        transport.start_client(timeout=12)
        key = transport.get_remote_server_key()
        return {'ip': ip, 'port': port, 'algorithm': key.get_name(),
                'key': key.get_base64(), 'fingerprint': fingerprint(key)}
    except Exception:
        raise DeploymentError('SSH handshake failed. Check the address, SSH port, and network firewall.') from None
    finally:
        if transport:
            transport.close()


def parse_key(server):
    for kind in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
        try:
            return kind.from_private_key(io.StringIO(server.private_key.get_secret_value()),
                                         password=server.passphrase.get_secret_value() or None)
        except (ValueError, paramiko.SSHException):
            pass
    raise DeploymentError('The SSH key could not be opened. Use an OpenSSH or PEM key and its correct passphrase.')


class SSH:
    def __init__(self, server, pin):
        self.client = paramiko.SSHClient()
        # A supplied pin is the only trusted key. RejectPolicy runs before auth.
        key = paramiko.PKey.from_type_string(pin['algorithm'], base64.b64decode(pin['key']))
        host = pin['ip'] if server.port == 22 else f"[{pin['ip']}]:{server.port}"
        self.client.get_host_keys().add(host, pin['algorithm'], key)
        self.client.set_missing_host_key_policy(paramiko.RejectPolicy())
        try:
            self.client.connect(pin['ip'], port=server.port, username='root',
                                pkey=parse_key(server) if server.auth == 'key' else None,
                                password=server.password.get_secret_value() if server.auth == 'password' else None,
                                allow_agent=False, look_for_keys=False,
                                timeout=15, auth_timeout=20, banner_timeout=15)
            self.client.get_transport().set_keepalive(15)
        except DeploymentError:
            self.close()
            raise
        except paramiko.BadHostKeyException:
            self.close()
            raise DeploymentError('The SSH host key changed. Stop and verify it with your VPS provider.') from None
        except Exception:
            self.close()
            raise DeploymentError('SSH authentication failed. Check root access, the credential, and its passphrase.') from None

    def run(self, command, data=None, timeout=600):
        """Drain both streams to avoid deadlock, with an absolute deadline and cap."""
        channel = self.client.get_transport().open_session(timeout=15)
        try:
            channel.settimeout(20)
            channel.exec_command(command)
            if data is not None:
                channel.sendall(data.encode() if isinstance(data, str) else data)
            channel.shutdown_write()
            deadline, stdout, stderr = time.monotonic() + timeout, bytearray(), bytearray()
            while True:
                if time.monotonic() > deadline:
                    raise DeploymentError('A server operation timed out. Inspect the saved server log before retrying.')
                for ready, receive, target in ((channel.recv_ready, channel.recv, stdout),
                                               (channel.recv_stderr_ready, channel.recv_stderr, stderr)):
                    while ready():
                        target.extend(receive(32768))
                        if len(target) > 2 * 1024 * 1024:
                            raise DeploymentError('A server returned too much output. Inspect its installation log.')
                if channel.exit_status_ready() and not channel.recv_ready() and not channel.recv_stderr_ready():
                    break
                time.sleep(.025)
            if channel.recv_exit_status() != 0:
                # Remote stderr can contain passwords, URLs, or echoed config.
                raise DeploymentError('A server operation failed. Details are saved in /var/log/relaydesk/install.log on that VPS.')
            return stdout.decode()
        finally:
            channel.close()

    def put(self, path, value, mode=0o600):
        with self.client.open_sftp() as sftp:
            with sftp.open(path, 'wb') as stream:
                stream.chmod(mode)
                stream.set_pipelined(True)
                stream.write(value.encode() if isinstance(value, str) else value)

    def close(self):
        self.client.close()
