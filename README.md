# Relaydesk Hub · مدیریت تونل

**Manage VLESS, WireGuard and OpenVPN across two servers you own.** Review SSH fingerprints, reserve available ports and collect your subscription QR or client profile from a private workspace. Switch between English and فارسی at any step.

[Open the web Hub](https://proxy.nsip.cam/) · [Download for macOS](https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/Relaydesk-2.0-macOS-arm64.zip) · [Download for Debian & Ubuntu](https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/relaydesk_2.0_amd64.deb) · [Install notes and checksums](https://github.com/AmirNaderi1997/proxyHUB/releases/tag/v2.0.0)

**Install from a public repository** · [APT for Debian & Ubuntu](#public-apt-repository) · [Homebrew for Mac](#homebrew-on-apple-silicon) · [Build your first tunnel](https://proxy.nsip.cam/?guide=connect)

<p align="center">
  <img src="tunnel_app/static/tour.gif" width="412" alt="Pip the courier checks two servers, draws the Native and BackPack routes, then delivers five VLESS profiles or a VPN file to a phone.">
</p>

<p align="center"><a href="https://proxy.nsip.cam/static/tour.mp4">Watch Pip’s first delivery · 60s</a> · <a href="design/flight.md">Story &amp; camera plan</a> · <a href="https://proxy.nsip.cam/static/tour-fa.mp4">فیلم فارسی</a></p>

<p align="center"><a href="tunnel_app/static/tour-fa.gif">تماشای راهنمای یک‌دقیقه‌ای فارسی</a> · <a href="https://proxy.nsip.cam/?guide=connect&amp;lang=fa">راهنمای ساخت اولین تونل</a></p>

## Choose where to run it

| Edition | Getting started |
| --- | --- |
| Hosted web | Choose **Create account** and enter a username and password. Administrators use [Operator sign-in](https://proxy.nsip.cam/operator/login). |
| macOS 14+ | Apple silicon. The app is ad-hoc signed and unnotarized. See the release notes before installing. |
| Debian 12+ and Ubuntu 24.04+ | One amd64 package. Launch **Relaydesk Hub** or run `relaydesk` as a regular user. |
| Self-hosted | Run the source or Docker setup below. The first username is `operator`. |

Accounts are local to each installation. Open the [Homebrew guide](https://proxy.nsip.cam/?guide=homebrew) or [APT guide](https://proxy.nsip.cam/?guide=apt) before signing in. The published 2.0 desktop packages retain their original local account flow. Desktop builds omit two optional transport binaries.

If Relaydesk helped you, star this repository to find it again. Report reproducible issues with the OS, client and step number. Keep real hostnames, passwords, private keys, QR codes and links out of reports.

<div dir="rtl" lang="fa">

## راهنمای فارسی

هاب را فقط یک بار نصب کنید. برای نصب روی یکی از سرورهای ایران یا خارج [راهنمای APT](https://proxy.nsip.cam/?guide=apt&lang=fa) و برای مک [راهنمای Homebrew](https://proxy.nsip.cam/?guide=homebrew&lang=fa) را باز کنید. اگر از سایت استفاده می‌کنید، نصب لازم نیست. حساب‌های محلی و سایت جدا هستند.

[راهنمای اولین تونل](https://proxy.nsip.cam/?guide=connect&lang=fa) از تنظیم دامنه تا دریافت لینک و کد QR برای V2Box یا فایل WireGuard و OpenVPN همراه شماست. رمز، کلید خصوصی، فایل اتصال یا لینک اشتراک را در گیت‌هاب منتشر نکنید.

</div>

## Homebrew on Apple silicon

Install from the [project tap](https://github.com/AmirNaderi1997/homebrew-relaydesk) on macOS 14 or newer. This is the same unnotarized app as the ZIP.

```sh
brew install --cask AmirNaderi1997/relaydesk/relaydesk-hub
```

Open **Relaydesk Hub** in Applications. If macOS blocks launch, keep your security settings in place and use the [web Hub](https://proxy.nsip.cam/). No GitHub login is needed to download the cask.

## Public APT repository

On Debian 12+ or Ubuntu 24.04+ (amd64), add the [signed Relaydesk repository](https://amirnaderi1997.github.io/relaydesk-apt/) once. The repository is maintained by this project. Use a regular account with sudo. The [illustrated product tour and bilingual guide](https://proxy.nsip.cam/?guide=apt) are public.

Install the Hub **once**. Either VPS works if it can reach GitHub Pages and both public SSH addresses, including its own. Otherwise use a separate trusted machine. In Terminal, connect with `ssh USER@HOST` using your chosen account and server. Skip SSH for a desktop install. Confirm `dpkg --print-architecture` prints `amd64`, then run the following in that terminal.

```sh
sudo apt-get update && sudo apt-get install -y ca-certificates wget
(
  set -e
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  wget -O "$work/relaydesk.gpg" https://amirnaderi1997.github.io/relaydesk-apt/relaydesk.gpg
  echo "5811a640bbd36803bb3c93c2bca7771d4a3ccdda662cf5a85f2addcac283ffaa  $work/relaydesk.gpg" | sha256sum -c -
  sudo install -d -m 0755 /etc/apt/keyrings
  sudo install -m 0644 "$work/relaydesk.gpg" /etc/apt/keyrings/relaydesk.gpg
  echo 'deb [arch=amd64 signed-by=/etc/apt/keyrings/relaydesk.gpg] https://amirnaderi1997.github.io/relaydesk-apt/ stable main' | sudo tee /etc/apt/sources.list.d/relaydesk.list
  sudo apt-get update
  sudo apt-get install relaydesk
)
```

Run `relaydesk` without sudo and leave it running. On a VPS, open a **second terminal on your own computer**. Replace USER and HOST with the same account and VPS used above. Leave this connection open too. Keep port 8787 private.

```sh
ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 USER@HOST
```

In that second SSH session (or a second local terminal on a Linux desktop), run `cat ~/.local/share/relaydesk/operator-access.txt` privately. Open http://127.0.0.1:8787 in your computer’s browser and sign in as **operator** with the generated password. For later upgrades, wait for deployments to finish and run `sudo apt update && sudo apt install --only-upgrade relaydesk`.

## From two servers to your first connection

1. Take snapshots. In your DNS panel create one DNS-only A record per server. Check sections 2–4 and 13 of the [web guide](https://proxy.nsip.cam/?guide=connect) for server and certificate requirements.
2. Select **New tunnel → Tunnel method**. Enter each server’s public IPv4, SSH port, connected domain and root SSH credentials. Use only a Hub you trust with those credentials.
3. Choose **Review servers** and compare both SSH fingerprints with the provider consoles. If both match, tick the confirmation and select **Deploy tunnel** once. Relaydesk chooses available ports. Wait for **Tunnel ready**.

| Method | What to import |
| --- | --- |
| Native reverse or BackPack | In V2Box, add the HTTPS subscription URL or scan its QR. Refresh to see five domain-based VLESS profiles. |
| Native + BackPack | Add both subscriptions. Each has five profiles for the same five device identities. Enable hourly refresh for rotation. |
| WireGuard | Choose **Download profile**, then import the `.conf` file with **Add tunnel** in WireGuard. |
| OpenVPN TCP or UDP | Choose **Download profile**, then select **Import Profile → File** in OpenVPN Connect and choose the `.ovpn` file. |

Connect and test a familiar site. Save your results privately. Find them again in **Deployments** on the same Hub. After deployment, sign out, stop the Hub with Ctrl+C and close both SSH sessions.

## Alternative manual download on a Debian or Ubuntu VPS

For an amd64 server, use the commands below from your regular SSH account. Continue only after the checksum passes. See section 14 in the web guide for installation and private browser access.

```sh
sudo apt-get update && sudo apt-get install --no-remove ca-certificates wget coreutils
cd ~ && wget -O relaydesk_2.0_amd64.deb https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/relaydesk_2.0_amd64.deb
echo 'b62b0e90fc88625cdef6fbab59d84ada40c6ee60a0a75255e7f5826e4b4708ae  relaydesk_2.0_amd64.deb' | sha256sum -c -
```

## Run locally

Use Python 3.12 or 3.13 on Linux or macOS with venv and pip installed. Run these commands from the repository root.

```sh
python3 -m venv .venv-web
.venv-web/bin/python -m pip install --require-hashes -r requirements-web.lock
./run-web.sh
```

Open http://127.0.0.1:8787 and read the generated operator password privately in `.private/relaydesk/operator-access.txt`. Rerun the pip command after pulling dependency updates. Keep the process running during installation. A restart ends web sessions and can interrupt unfinished work.

Docker users can run `docker compose -f compose.web.yaml up -d --build` instead. This uses a separate volume at /data in the container. The password file is inside that volume. Keep the port on loopback. For a hosted instance, use an HTTPS reverse proxy and set RELAYDESK_ORIGIN to its exact HTTPS origin. Use separate storage per instance.

## Before installing

Use only authorized hosts. Check the SSH host key fingerprints against your provider console. The Hub receives root SSH credentials for setup and can modify packages, firewall rules and services. Take snapshots first. Read [security notes](SECURITY.md).

Native reverse, BackPack, both routes together, Music, WARP, WireGuard and OpenVPN TCP/UDP are available in the source build. WARP needs a preconfigured exit. Rakhsh and C-Tunnel require [separately supplied assets](tunnel_app/assets/README.txt). Client files and subscription URLs are private credentials. Always test on the intended device.

## macOS and tests

For a Debian package, run `bash linux/build.sh` in a clean Debian 12 amd64 environment with binutils, dpkg, PyInstaller and the pinned dependencies. The result is under `.private/linux`.

With Swift command line tools, uv and the virtual environment above on Apple silicon, run `bash mac/build.sh`. The locally signed, unnotarized app is in `.private/hub-build/Relaydesk Hub.app`. Quit the browser server first if it uses the same port.

```sh
.venv-web/bin/python -m pip install -r requirements-web-dev.txt
.venv-web/bin/python -m pytest -q tests test_rotate_vless.py
```
