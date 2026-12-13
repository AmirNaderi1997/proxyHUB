"""Deployment contracts for the selectable hub. SSH is an in-memory server pair."""

import base64
import json
import re
import time
from urllib.parse import urlsplit
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from fastapi.testclient import TestClient

from tunnel_app import app, coexist, deployment, hub, hub_remote
from tunnel_app.security import Pair
from test_coexist import OccupiedSSH, pair, pins, reports, JOB
from rotate_vless import make_links


@pytest.fixture(autouse=True)
def servers(monkeypatch):
    OccupiedSSH.all = []
    OccupiedSSH.fail = None
    OccupiedSSH.blocked = False
    for module in (app, coexist):
        monkeypatch.setattr(module, "resolve_server", lambda s: s.address)
    monkeypatch.setattr(
        app,
        "inspect_key",
        lambda ip, port: next(p for p in pins().values() if p["ip"] == ip),
    )


def deploy(method):
    target = pair()
    target.method = method
    result = deployment.Deployer(
        target, pins(), lambda *args: None, ssh_factory=OccupiedSSH
    ).deploy(JOB)
    configs = {
        ssh.role: json.loads(
            ssh.files["/opt/relaydesk-instances/" + JOB + "/deployment.json"]
        )
        for ssh in OccupiedSSH.all
    }
    return result, configs


@pytest.mark.parametrize("method", [*hub.LABELS, "both"])
def test_choice(method, monkeypatch):
    # The fake SSH receiver never executes optional third-party binaries.
    if method in ("ctunnel", "rakhsh"):
        binary = "ctunnel-engine" if method == "ctunnel" else "rakhsh"
        asset = coexist.HERE / "assets" / binary
        if not asset.exists():
            path_type = type(asset)
            read = path_type.read_bytes
            monkeypatch.setattr(path_type, "read_bytes",
                                lambda path: b"test transport" if path == asset else read(path))
    result, configs = deploy(method)
    c = configs["iran"]
    names = ["native", "backpack"] if method == "both" else [method]
    assert [b["name"] for b in result["subscriptions"]] == names
    assert result["checks"]["tunnels"] == len(names)
    assert c["rotation"]["warp"] == (method == "warp")
    for links in make_links(c["rotation"], c["clients"]).values():
        assert len(set(links)) == 5
        for link in links:
            u = urlsplit(link)
            assert (
                u.hostname == "ir.example.com"
                and u.port not in reports()["iran"]["used_ports"]
            )
            assert "sni=exit.example.com" in link
    for ssh in OccupiedSSH.all:
        assert any(" backpack " in cmd for cmd in ssh.commands) == (
            method in ("backpack", "both")
        )
        assert any(" transport " in cmd for cmd in ssh.commands) == (
            method in ("ctunnel", "rakhsh")
        )
    if method == "rakhsh":
        assert 'carrier = "shabdiz-udp"' in c["rak"]["datagram"]
        assert 'carrier = "wss"' in c["rak"]["stream"]
        assert "resume = true" in c["rak"]["stream"]
        assert c["foreign"]["ip"] in str(list(hub_remote.rules(c)))
    if method == "ctunnel":
        assert c["ports"]["iran"]["carrier"] == c["ports"]["foreign"]["carrier"]


@pytest.mark.parametrize("method", sorted(hub.VPN))
def test_profiles(method):
    result, configs = deploy(method)
    profile = result["profile"]
    assert not result["subscriptions"] and not result["panels"]
    assert "ir.example.com" in profile["content"]
    assert not any(
        " panel " in cmd or " certificates " in cmd
        for ssh in OccupiedSSH.all
        for cmd in ssh.commands
    )
    c = configs["iran"]
    port = c["ports"]["iran"]["native_entry"]
    assert str(port) in profile["content"]
    assert list(hub_remote.rules(c))[0][:2] == (
        "tcp" if method.endswith("tcp") else "udp",
        port,
    )
    if method == "wireguard":
        assert profile["filename"].endswith(".conf")
        private = re.search("PrivateKey = (.*)", profile["content"])[1]
        assert private not in str(configs)
        public = (
            X25519PrivateKey.from_private_bytes(base64.b64decode(private))
            .public_key()
            .public_bytes_raw()
        )
        assert base64.b64encode(public).decode() in configs["foreign"]["wg"]
    else:
        assert profile["filename"].endswith(".ovpn")

        def block(data, name):
            return (
                data.split("<" + name + ">")[1]
                .split("</" + name + ">")[0]
                .strip()
                .encode()
            )

        ca = x509.load_pem_x509_certificate(block(profile["content"], "ca"))
        for data in [profile["content"], configs["foreign"]["ovpn"]]:
            cert = x509.load_pem_x509_certificate(block(data, "cert"))
            cert.verify_directly_issued_by(ca)
            key = serialization.load_pem_private_key(block(data, "key"), None)
            assert key.public_key() == cert.public_key()
        assert block(profile["content"], "key").decode() not in str(configs)
        assert block(profile["content"], "tls-crypt") == block(
            configs["foreign"]["ovpn"], "tls-crypt"
        )


@pytest.mark.parametrize("method", ["wireguard", "native", "openvpn-udp"])
def test_access(tmp_path, monkeypatch, method):
    original = deployment.Deployer
    monkeypatch.setattr(
        app, "Deployer", lambda *args: original(*args, ssh_factory=OccupiedSSH)
    )
    origin = "http://localhost:8787"
    with TestClient(
        app.create_app(tmp_path, "unit-test-password-2026"),
        base_url=origin,
        headers={"origin": origin},
    ) as client:
        auth = client.post("/api/operator/login", json={"password": "unit-test-password-2026"})
        client.headers["x-csrf-token"] = auth.json()["csrf"]
        body = {"method": method}
        for role in pins():
            s = getattr(pair(), role)
            body[role] = dict(
                address="root@" + s.address,
                domain=s.domain,
                auth="password",
                password="test-secret",
            )
        review = client.post("/api/preflight", json=body).json()
        job_id = client.post(
            "/api/reviews/" + review["review_id"] + "/deploy", json={}
        ).json()["job_id"]
        path = "/api/jobs/" + job_id
        for _ in range(100):
            job = client.get(path).json()
            if job["status"] == "complete":
                break
            time.sleep(0.025)
        assert job["status"] == "complete" and job["method"] == method
        assert "test-secret" not in str(job)
        download = client.get(path + "/download")
        assert download.status_code == 200
        if method == "native":
            assert client.get(path + "/qr/native").content.startswith(b"<?xml")
            assert "https://ir.example.com:" in download.text
        else:
            assert download.text == job["result"]["profile"]["content"]
            assert (
                download.content
                not in (tmp_path / ("job-" + job_id + ".enc")).read_bytes()
            )
        client.post("/api/logout", json={})
        assert client.get(path + "/download").status_code == 401
