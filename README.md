# Relaydesk Hub · مدیریت تونل

**Manage VLESS, WireGuard and OpenVPN across two servers you own.** Review SSH fingerprints, reserve available ports and collect your subscription QR or client profile from a private workspace. Switch between English and فارسی at any step.

[Open the web Hub](https://proxy.nsip.cam/) · [Download for macOS](https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/Relaydesk-2.0-macOS-arm64.zip) · [Download for Debian & Ubuntu](https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/relaydesk_2.0_amd64.deb) · [Install notes and checksums](https://github.com/AmirNaderi1997/proxyHUB/releases/tag/v2.0.0)

![Relaydesk sign-in screen and desktop downloads](docs/relaydesk.png)

## Choose where to run it

| Edition | Getting started |
| --- | --- |
| Hosted web | Choose **Create account** and enter a username and password. Administrators use [Operator sign-in](https://proxy.nsip.cam/operator/login). |
| macOS 14+ | Apple silicon. The app is ad-hoc signed and unnotarized. See the release notes before installing. |
| Debian 12+ and Ubuntu 24.04+ | One amd64 package. Launch **Relaydesk Hub** or run `relaydesk` as a regular user. |
| Self-hosted | Run the source or Docker setup below. The first username is `operator`. |

Accounts are local to each installation. Use **Guide** for desktop installation (11–12), VPS prerequisites (13) and optional remote Hub installation (14). The published 2.0 desktop packages retain their original local account flow. Desktop builds omit two optional transport binaries.

If Relaydesk helped you, star this repository to find it again. Report reproducible issues with the OS, client and step number. Keep real hostnames, passwords, private keys, QR codes and links out of reports.

<div dir="rtl" lang="fa">

## راهنمای فارسی

برای ثبت‌نام در سایت «ساخت حساب» را بزنید و نام کاربری و رمز عبور را وارد کنید. برای نصب روی سرور به بخش‌های ۱۳ و ۱۴ راهنما بروید. حساب نسخهٔ محلی از سایت جداست. برای خواندن راهنما نیازی به ورود ندارید. برنامه را اجرا کنید، «فارسی» و سپس «راهنما» را بزنید. اگر لینک اشتراک، کد QR یا فایل دارید، بخش ۷ یا ۸ را بخوانید. برای ساخت اتصال جدید از بخش ۱ شروع کنید. اطلاعات ورود به سرور و لینک اشتراک را در گیت‌هاب منتشر نکنید.

</div>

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
