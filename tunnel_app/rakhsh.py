import base64
import json
import secrets

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey


def identity(left, right):
    def encode(raw):
        return base64.b64encode(raw).decode()

    keys = {host: X25519PrivateKey.generate() for host in (left, right)}
    token = encode(secrets.token_bytes(32))
    return {
        host: {
            "token": token,
            "static_secret": encode(
                keys[host].private_bytes(
                    serialization.Encoding.Raw,
                    serialization.PrivateFormat.Raw,
                    serialization.NoEncryption(),
                )
            ),
            "peer_public": encode(
                keys[peer]
                .public_key()
                .public_bytes(
                    serialization.Encoding.Raw, serialization.PublicFormat.Raw
                )
            ),
        }
        for host, peer in ((left, right), (right, left))
    }


def render(fields, tables=()):
    def lines(mapping):
        return ["{} = {}".format(k, json.dumps(v)) for k, v in mapping.items()]

    config = lines(fields)
    for name, mapping in tables:
        config.extend(["", f"[[{name}]]", *lines(mapping)])
    return "\n".join(config) + "\n"


def generate(c):
    hosts = {role: c[role]["domain"] for role in ("iran", "foreign")}
    a, b = c["ports"]["iran"], c["ports"]["foreign"]
    ports = dict(
        client=a["native_entry"],
        wss=a["carrier"],
        udp=a["backpack_carrier"],
        quic=a["vless_local"],
        udp_bridge=b["backpack_carrier"],
        xray=b["vless_local"],
    )
    prefix = "relaydesk-" + c["deployment_id"]
    stream_keys = identity("iran", "foreign")
    datagram_keys = identity("iran", "foreign")
    tls_host = hosts["iran"]
    listen = "0.0.0.0"
    configs = {}
    for role in ("iran", "foreign"):
        iran = role == "iran"

        def control(kind):
            return f"/run/{prefix}-{kind}/control.sock"

        stream = {
            "role": "entry" if iran else "exit",
            **stream_keys[role],
            "carrier": "quic",
            "encryption": "full",
            "resume": True,
            "resume_grace": 60,
            "lanes": 4,
            "heartbeat": 5,
            "link_policy": "failover",
            "link_timeout": 5,
            "link_probe": 10,
            "max_connections": 256,
            "sni": tls_host,
            "control_socket": control("stream"),
        }
        if iran:
            stream["tunnel_listen"] = f"127.0.0.1:{ports['quic']}"
        else:
            stream["tunnel_connect"] = f"127.0.0.1:{ports['udp_bridge']}"
        datagrams = {
            "role": "exit" if iran else "entry",
            **datagram_keys[role],
            "carrier": "shabdiz-udp",
            "dial": "entry",
            "encryption": "full",
            "control_socket": control("datagram"),
        }
        if iran:
            datagrams["tunnel_listen"] = f"{listen}:{ports['udp']}"
        else:
            peer = c["iran"]["ip"]
            datagrams["tunnel_connect"] = f"{peer}:{ports['udp']}"
        configs[role] = {"stream": stream, "datagram": datagrams}
    ws_path = "/" + secrets.token_urlsafe(24)
    ws_secret = secrets.token_urlsafe(32)
    result = {}
    for role, config in configs.items():
        iran = role == "iran"
        link = {
            "carrier": "wss",
            "addr": f"{listen if iran else tls_host}:{ports['wss']}",
            "sni": tls_host,
            "ws_path": ws_path,
            "ws_credential": ws_secret,
        }
        if iran:
            link.update(
                cert_path=f"/run/credentials/{prefix}-stream.service/cert",
                key_path=f"/run/credentials/{prefix}-stream.service/key",
            )
        stream_tables = [("link", link)]
        if iran:
            stream_tables.append(
                (
                    "forward",
                    {
                        "listen": f"{listen}:{ports['client']}",
                        "target": f"127.0.0.1:{ports['xray']}",
                    },
                )
            )
        result[role] = {
            "stream": render(config["stream"], stream_tables),
            "datagram": render(
                config["datagram"],
                [
                    (
                        "forward",
                        {
                            "listen": f"127.0.0.1:{ports['udp_bridge']}",
                            "target": f"127.0.0.1:{ports['quic']}",
                            "udp": True,
                        },
                    )
                ],
            ),
        }
    return result
