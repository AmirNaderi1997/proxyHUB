"""Per-job plans. Never read credentials or endpoints from a previous deployment."""

import base64
import datetime as dt
import ipaddress
import secrets
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, x25519
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID as EKU

VPN = {"openvpn-tcp", "openvpn-udp", "wireguard"}
LABELS = {
    "native": "Native",
    "backpack": "BackPack",
    "music": "Music",
    "warp": "WARP",
    "rakhsh": "Rakhsh",
    "ctunnel": "C-Tunnel",
}


def bundles(method):
    return [
        (name, "backpack_entry" if name == "backpack" else "native_entry", LABELS[name])
        for name in (["native", "backpack"] if method == "both" else [method])
    ]


def keypair():
    key = x25519.X25519PrivateKey.generate()
    return tuple(
        base64.b64encode(b).decode()
        for b in (key.private_bytes_raw(), key.public_key().public_bytes_raw())
    )


def ovpn(host, port, tcp):
    now = dt.datetime.now(dt.timezone.utc)

    def issue(name, usage=None):
        key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        builder = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(ca.subject if usage else subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=10))
            .not_valid_after(now + dt.timedelta(days=825))
            .add_extension(
                x509.BasicConstraints(ca=not usage, path_length=None), critical=True
            )
            .add_extension(
                x509.KeyUsage(
                    True, False, False, False, False, not usage, not usage, False, False
                ),
                True,
            )
        )
        if usage:
            builder = builder.add_extension(x509.ExtendedKeyUsage([usage]), False)
        return key, builder.sign(ca_key if usage else key, hashes.SHA256())

    ca_key, ca = issue("Relaydesk CA")
    control = "\n".join(
        [
            "-----BEGIN OpenVPN Static key V1-----",
            *[secrets.token_hex(16) for _ in range(16)],
            "-----END OpenVPN Static key V1-----",
        ]
    )

    def config(server):
        key, cert = issue(
            "relay-exit" if server else "relay-client",
            EKU.SERVER_AUTH if server else EKU.CLIENT_AUTH,
        )
        lines = (
            [
                "local 10.96.0.2",
                f"port {port}",
                "proto " + ("tcp4-server" if tcp else "udp4"),
                "topology subnet",
                "server 10.97.0.0 255.255.255.0",
                "server-ipv6 fd35:aa72:4167::/64",
                'push "redirect-gateway def1 ipv6"',
                'push "block-ipv6"',
                'push "dhcp-option DNS 1.1.1.1"',
                'push "dhcp-option DNS 9.9.9.9"',
                "keepalive 10 45",
                "dh none",
                "remote-cert-tls client",
                "verify-x509-name relay-client name",
                "user nobody",
                "group nogroup",
                "dev tun0",
            ]
            if server
            else [
                "client",
                "dev tun",
                "nobind",
                "resolv-retry infinite",
                "proto " + ("tcp4-client" if tcp else "udp4"),
                f"remote {host} {port}",
                "remote-cert-tls server",
                "verify-x509-name relay-exit name",
            ]
        )
        lines += [
            "tun-mtu 1280",
            "persist-key",
            "persist-tun",
            "tls-version-min 1.2",
            "data-ciphers AES-256-GCM:CHACHA20-POLY1305:AES-128-GCM",
            "verb 3",
        ]
        if not tcp:
            lines += ["mssfix 1240"]
        for tag, text in [
            ("ca", ca.public_bytes(ser.Encoding.PEM).decode()),
            ("cert", cert.public_bytes(ser.Encoding.PEM).decode()),
            (
                "key",
                key.private_bytes(
                    ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()
                ).decode(),
            ),
            ("tls-crypt", control),
        ]:
            lines.extend([f"<{tag}>", text.strip(), f"</{tag}>"])
        return "\n".join(lines) + "\n"

    return config(True), config(False)


def configure(configs, method):
    ir, out = configs["iran"], configs["foreign"]
    for c in configs.values():
        c["method"] = method
    if method == "rakhsh":
        from .rakhsh import generate

        for role, files in generate(ir).items():
            configs[role]["rak"] = files
    if method == "ctunnel":
        base = int(ipaddress.IPv4Address("10.192.0.0")) + secrets.randbelow(2**18) * 4
        token = secrets.token_hex(32)
        for c in configs.values():
            c["backpack_token"] = token
            c["ct"] = [str(ipaddress.IPv4Address(base + i)) for i in (1, 2)]
    if method not in VPN:
        return
    host = ir["iran"]["domain"]
    port = ir["ports"]["iran"]["native_entry"]
    client, client_pub = keypair()
    private, public = keypair()
    psk = base64.b64encode(secrets.token_bytes(32)).decode()

    def wg(secret, peer, options):
        return f"[Interface]\nPrivateKey = {secret}\n{options[0]}\n[Peer]\nPublicKey = {peer}\nPresharedKey = {psk}\n{options[1]}\n"

    if method == "wireguard":
        out["wg"] = wg(
            private,
            client_pub,
            (
                f"ListenPort = {out['ports']['foreign']['carrier']}",
                "AllowedIPs = 10.97.0.2/32",
            ),
        )
        return {
            "filename": "Relay-" + ir["deployment_id"][:8] + ".conf",
            "content": wg(
                client,
                public,
                (
                    "Address = 10.97.0.2/32, fd35:aa72:4167::2/128\nDNS = 1.1.1.1, 9.9.9.9\nMTU = 1280",
                    f"Endpoint = {host}:{port}\nAllowedIPs = 0.0.0.0/0, ::/0\nPersistentKeepalive = 20",
                ),
            ),
        }
    carrier = ir["ports"]["iran"]["carrier"]
    ir["wg"] = wg(
        client, public, (f"ListenPort = {carrier}", "AllowedIPs = 10.96.0.2/32")
    )
    out["wg"] = wg(
        private,
        client_pub,
        (
            "",
            f"Endpoint = {ir['iran']['ip']}:{carrier}\nAllowedIPs = 10.96.0.1/32\nPersistentKeepalive = 10",
        ),
    )
    out["ovpn"], profile = ovpn(host, port, method == "openvpn-tcp")
    return {
        "filename": "Relay-" + ir["deployment_id"][:8] + ".ovpn",
        "content": profile,
    }
