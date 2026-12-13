"""Only the new instance's services, port rules, and network namespace."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import selectors
import socket
import subprocess as sp
import sys
import time


def run(*argv, **kw):
    return sp.run(argv, check=True, **kw)


def packages(role, method, certificate, logged):
    required = {
        "iptables": "iptables",
        "curl": "curl",
        "openssl": "openssl",
        "tar": "tar",
        "ip": "iproute2",
    }
    if method in ("wireguard", "openvpn-tcp", "openvpn-udp"):
        required.update(wg="wireguard-tools")
        if role == "foreign":
            required["slirp4netns"] = "slirp4netns"
            if method != "wireguard":
                required["openvpn"] = "openvpn"
    elif certificate["method"] == "issue":
        required["certbot"] = "certbot"
    if method == "ctunnel":
        required["ping"] = "iputils-ping"
    import shutil

    missing = [pkg for tool, pkg in required.items() if not shutil.which(tool)]
    if missing:
        apt = (
            "env",
            "DEBIAN_FRONTEND=noninteractive",
            "NEEDRESTART_MODE=l",
            "TMPDIR=/var/tmp",
            "apt-get",
        )
        logged(*apt, "update", "-qq", timeout=450)
        logged(
            *apt,
            "-y",
            "--no-upgrade",
            "--no-remove",
            "--no-install-recommends",
            "install",
            *missing,
            timeout=500,
        )


def rules(c):
    ir = c["role"] == "iran"
    p = c["ports"][c["role"]]
    peer = c["foreign" if ir else "iran"]["ip"]
    method = c["method"]
    if method == "ctunnel":
        yield "udp", p["carrier"], peer, None
        if not ir:
            yield "tcp", p["vless_local"], c["ct"][0], "ct" + c["deployment_id"][:10]
    elif method == "rakhsh" and ir:
        yield "udp", p["backpack_carrier"], peer, None
    elif method in ("openvpn-tcp", "openvpn-udp", "wireguard"):
        if ir:
            yield (
                "tcp" if method == "openvpn-tcp" else "udp",
                p["native_entry"],
                None,
                None,
            )
        if ir != (method == "wireguard"):
            yield "udp", p["carrier"], peer, None


def firewall(c, add):
    for proto, port, peer, dev in rules(c):
        args = [
            "-p",
            proto,
            "--dport",
            str(port),
            "-m",
            "comment",
            "--comment",
            "hub-" + c["deployment_id"],
        ]
        if peer:
            args += ["-s", peer]
        if dev:
            args += ["-i", dev]
        args += ["-j", "ACCEPT"]
        cmd = ["iptables", "-w", "10"]
        exists = sp.run(cmd + ["-C", "INPUT"] + args, stderr=sp.DEVNULL).returncode == 0
        if exists != add:
            run(*cmd, "-I" if add else "-D", "INPUT", *args)


def namespace(c, root):
    name = "rh" + c["deployment_id"][:12]
    wg = c["method"] == "wireguard"
    ir = c["role"] == "iran"

    def inside(*args):
        return run("ip", "netns", "exec", name, *args)

    run("ip", "netns", "add", name)
    # The UDP socket stays in the outer namespace. Only this instance gets routes.
    run("ip", "link", "add", name, "type", "wireguard")
    run("ip", "link", "set", name, "netns", name)
    inside("ip", "link", "set", "lo", "up")
    with (root / "wg.conf").open("rb") as f:
        run("ip", "netns", "exec", name, "wg", "setconf", name, "/dev/stdin", stdin=f)
    inside(
        "ip",
        "addr",
        "add",
        "10.97.0.1/30" if wg else ("10.96.0.1/30" if ir else "10.96.0.2/30"),
        "dev",
        name,
    )
    inside("ip", "link", "set", name, "mtu", "1280" if wg else "1420", "up")
    if ir:
        return name
    with os.fdopen(os.open("/dev/null", os.O_RDONLY), "rb") as null:
        child = sp.Popen(
            [
                "slirp4netns",
                "-c",
                "--disable-host-loopback",
                "--disable-dns",
                "--enable-seccomp",
                "--netns-type=path",
                "/run/netns/" + name,
                "tap0",
            ],
            stdin=null,
        )
    for _ in range(60):
        if sp.run(
            ["ip", "-n", name, "route", "show", "default"], capture_output=True
        ).stdout:
            break
        time.sleep(0.15)
    else:
        raise RuntimeError("No exit interface")
    dev = name if wg else "tun0"

    def ipt(*args):
        inside("iptables", *args)

    ipt("-P", "FORWARD", "DROP")
    ipt("-A", "INPUT", "-i", dev, "-j", "DROP")
    for subnet in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "224.0.0.0/3",
        c["foreign"]["ip"],
    ):
        ipt("-A", "FORWARD", "-i", dev, "-d", subnet, "-j", "DROP")
    ipt("-A", "FORWARD", "-i", dev, "-s", "10.97.0.0/24", "-o", "tap0", "-j", "ACCEPT")
    ipt(
        "-A",
        "FORWARD",
        "-i",
        "tap0",
        "-o",
        dev,
        "-m",
        "conntrack",
        "--ctstate",
        "ESTABLISHED,RELATED",
        "-j",
        "ACCEPT",
    )
    ipt(
        "-t",
        "nat",
        "-A",
        "POSTROUTING",
        "-o",
        "tap0",
        "-s",
        "10.97.0.0/24",
        "-j",
        "MASQUERADE",
    )
    inside("sysctl", "-qw", "net.ipv4.ip_forward=1")
    if not wg:
        sp.Popen(
            [
                "ip",
                "netns",
                "exec",
                name,
                "openvpn",
                "--config",
                str(root / "server.conf"),
            ]
        )
    os.wait()
    raise RuntimeError("Exit process stopped")


async def tcp(front, host, port):
    async def proxy(reader, writer):
        async def copy(a, b):
            try:
                while True:
                    data = await a.read(65536)
                    if not data:
                        break
                    b.write(data)
                    await b.drain()
            finally:
                b.close()

        try:
            r, w = await asyncio.wait_for(asyncio.open_connection(host, port), 12)
            await asyncio.gather(copy(reader, w), copy(r, writer))
        except (OSError, asyncio.TimeoutError):
            writer.close()

    async with await asyncio.start_server(proxy, sock=front) as server:
        await server.serve_forever()


def udp(front, host, port, wg):
    sel = selectors.DefaultSelector()
    sel.register(front, 1)
    clients = {}
    while True:
        for key, _ in sel.select(2):
            s = key.fileobj
            try:
                if s is front:
                    data, addr = s.recvfrom(4096)
                    if addr not in clients:
                        if len(clients) >= 128 or not data:
                            continue
                        if wg and (len(data) != 148 or data[:4] != bytes([1, 0, 0, 0])):
                            continue
                        if not wg and data[0] >> 3 != 7:
                            continue
                        back = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                        back.connect((host, port))
                        sel.register(back, 1, addr)
                    else:
                        back = clients[addr][0]
                    clients[addr] = (back, time.monotonic())
                    back.send(data)
                else:
                    front.sendto(s.recv(4096), key.data)
            except OSError:
                continue
        for addr, (sock, last) in list(clients.items()):
            if time.monotonic() - last > 150:
                sel.unregister(sock)
                sock.close()
                del clients[addr]


def start(c, root):
    if c["role"] == "foreign":
        namespace(c, root)
        return
    wg = c["method"] == "wireguard"
    stream = c["method"] == "openvpn-tcp"
    front = socket.socket(
        socket.AF_INET, socket.SOCK_STREAM if stream else socket.SOCK_DGRAM
    )
    front.bind(("0.0.0.0", c["ports"]["iran"]["native_entry"]))
    if stream:
        front.listen()
    cmd = ["python3", str(root / "hub_remote.py"), "relay", str(front.fileno())]
    if not wg:
        cmd = ["ip", "netns", "exec", namespace(c, root)] + cmd
    run(*cmd, pass_fds=(front.fileno(),))


def relay(c, fd):
    import pwd

    nobody = pwd.getpwnam("nobody")
    os.setgroups([])
    os.setgid(nobody.pw_gid)
    os.setuid(nobody.pw_uid)
    front = socket.socket(fileno=fd)
    if c["method"] == "wireguard":
        udp(front, c["foreign"]["ip"], c["ports"]["foreign"]["carrier"], True)
    elif c["method"] == "openvpn-tcp":
        asyncio.run(tcp(front, "10.96.0.2", c["ports"]["iran"]["native_entry"]))
    else:
        udp(front, "10.96.0.2", c["ports"]["iran"]["native_entry"], False)


def vpn(instance):
    c = instance.c
    name = "rh" + instance.id[:12]
    if "wg" in c:
        instance.write("wg.conf", c["wg"])
    if "ovpn" in c:
        instance.write("server.conf", c["ovpn"])
    if Path("/run/netns", name).exists() or Path("/sys/class/net", name).exists():
        raise RuntimeError("Name in use")
    root = instance.root
    unit = instance.unit(
        "vpn",
        f"""[Unit]
After=network-online.target ufw.service
Wants=network-online.target
[Service]
WorkingDirectory={root}
ExecStartPre=/usr/bin/python3 {root}/hub_remote.py allow
ExecStart=/usr/bin/python3 {root}/hub_remote.py start
ExecStopPost=-/usr/bin/python3 {root}/hub_remote.py remove
ExecStopPost=-/usr/sbin/ip netns del {name}
Restart=always
RestartSec=5
UMask=0077
[Install]
WantedBy=multi-user.target
""",
    )
    instance.run("systemctl", "daemon-reload")
    instance.run("systemctl", "enable", "--now", unit)


def verify_vpn(instance):
    c = instance.c
    name = "rh" + instance.id[:12]
    for _ in range(30):
        time.sleep(1)
        if c["role"] == "iran":
            kind = "tcp" if c["method"] == "openvpn-tcp" else "udp"
            p = c["ports"]["iran"]["native_entry"]
        else:
            kind = "tcp" if c["method"] == "openvpn-tcp" else "udp"
            p = c["ports"]["iran"]["native_entry"]
            if c["method"] == "wireguard":
                if sp.run(
                    ["ip", "netns", "exec", name, "wg", "show", name, "public-key"],
                    capture_output=True,
                ).returncode:
                    continue
                p = c["ports"]["foreign"]["carrier"]
        net = Path("/proc/net")
        if c["role"] == "foreign" and c["method"] != "wireguard":
            if (
                sp.run(
                    [
                        "ip",
                        "netns",
                        "exec",
                        name,
                        "ss",
                        "-H",
                        "-ln" + kind[0],
                        "sport = :" + str(p),
                    ],
                    capture_output=True,
                ).stdout
                == b""
            ):
                continue
        elif not any(
            int(line.split()[1].split(":")[1], 16) == p
            for line in (net / kind).read_text().splitlines()[1:]
        ):
            continue
        if c["method"] != "wireguard":
            hs = sp.run(
                ["ip", "netns", "exec", name, "wg", "show", name, "latest-handshakes"],
                capture_output=True,
            )
            if not hs.stdout or not int(hs.stdout.split()[-1]):
                continue
        instance.run("systemctl", "is-active", instance.prefix + "-vpn.service")
        instance.assert_preserved()
        return
    raise RuntimeError("VPN startup verification timed out")


def transport(instance):
    c, root = instance.c, instance.root
    ir = c["role"] == "iran"
    rak = c["method"] == "rakhsh"
    binary = root / ("rakhsh" if rak else "ctunnel-engine")
    digest = (
        "87b8ae0b27222d950fd2b9f38abf62d53b7d2d539a3d58fbc856e9ca8e5308e0"
        if rak
        else "57e937ea801556e3390eba7c9009736fecf2e1a4b6e8b441ca38a37370397bbb"
    )
    if hashlib.sha256(binary.read_bytes()).hexdigest() != digest:
        raise RuntimeError("Transport binary mismatch")
    binary.chmod(0o755)
    if rak:
        for kind in ("datagram", "stream"):
            path = instance.write(kind + ".toml", c["rak"][kind])
            creds = ""
            if ir and kind == "stream":
                creds = f"LoadCredential=cert:{root}/tls/fullchain.pem\nLoadCredential=key:{root}/tls/privkey.pem\n"
            instance.unit(
                kind,
                f"""[Unit]
After=network-online.target {instance.prefix}-firewall.service
[Service]
User={instance.user}
RuntimeDirectory={instance.prefix}-{kind}
RuntimeDirectoryMode=0700
LoadCredential=config:{path}
{creds}ExecStartPre={binary} check -c %d/config
ExecStart={binary} run -c %d/config
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
""",
            )
        return
    dev = "ct" + instance.id[:10]
    addr, peer = c["ct"][:: 1 if ir else -1]
    if Path("/sys/class/net", dev).exists():
        raise RuntimeError("Interface already exists")
    for ip in (addr, peer):
        routes = (
            sp.check_output(["ip", "route", "show", "match", ip + "/32"])
            .decode()
            .splitlines()
        )
        if any(not l.startswith("default ") for l in routes):
            raise RuntimeError("C-Tunnel address overlap")
    fields = dict(
        NAME=dev,
        DEV=dev,
        KIND="dtls-1.3",
        ROLE="iran" if ir else "kharej",
        INDEX=1,
        LOCAL_IP=c[c["role"]]["ip"],
        REMOTE_IP=c["foreign" if ir else "iran"]["ip"],
        TUN_LOCAL4=addr,
        TUN_REMOTE4=peer,
        PORT=instance.p["carrier"],
        MTU=1280,
        REVERSE=1,
        SECRET=c["backpack_token"],
        PADDING=16,
        LANES=1,
    )
    instance.write("engine.env", "".join(f"{k}={v}\n" for k, v in fields.items()))
    instance.unit(
        "ct",
        f"""[Unit]
After=network-online.target {instance.prefix}-firewall.service
[Service]
WorkingDirectory={root}
ExecStart=/usr/bin/python3 {root}/hub_remote.py ct
Restart=always
RestartSec=3
UMask=0077
[Install]
WantedBy=multi-user.target
""",
    )


def ct(c, root):
    import signal

    ir = c["role"] == "iran"
    dev = "ct" + c["deployment_id"][:10]
    addr, peer = c["ct"][:: 1 if ir else -1]
    port = c["ports"]["foreign"]["vless_local"]
    run("ip", "tuntap", "add", "dev", dev, "mode", "tun", "multi_queue")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        run("ip", "addr", "add", addr, "peer", peer + "/32", "dev", dev)
        run("ip", "link", "set", dev, "mtu", "1280", "up")
        engine = sp.Popen(
            [str(root / "ctunnel-engine"), "-config", str(root / "engine.env")]
        )
        if not ir:
            sp.run(["ping", "-c", "2", "-W", "1", "-I", dev, peer], check=False)
        front = socket.socket()
        front.bind(
            ("0.0.0.0", c["ports"]["iran"]["native_entry"]) if ir else (addr, port)
        )
        front.listen()

        async def watch():
            task = asyncio.create_task(tcp(front, peer if ir else "127.0.0.1", port))
            while engine.poll() is None and not task.done():
                await asyncio.sleep(1)
            raise RuntimeError("Transport exited")

        asyncio.run(watch())
    finally:
        sp.run(["ip", "link", "del", dev])


if __name__ == "__main__":
    root = Path(__file__).parent
    c = json.loads((root / "deployment.json").read_text())
    op = sys.argv[1]
    if op == "relay":
        relay(c, int(sys.argv[2]))
    elif op == "ct":
        ct(c, root)
    elif op == "start":
        start(c, root)
    elif op in ("allow", "remove"):
        firewall(c, op == "allow")
