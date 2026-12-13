# Relaydesk Hub

A bilingual, single-operator web and macOS app for managing a pair of servers you own. Open **Guide** at the top of the app for ten sections with examples, from domain setup through client import and troubleshooting. Switch languages inside the guide to keep your place.

<div dir="rtl" lang="fa">

## راهنمای فارسی

برای خواندن راهنما نیازی به ورود ندارید. برنامه را اجرا کنید، «فارسی» و سپس «راهنما» را بزنید. اگر لینک اشتراک، کد QR یا فایل دارید، بخش ۷ یا ۸ را بخوانید. برای ساخت اتصال جدید از بخش ۱ شروع کنید. اطلاعات ورود به سرور و لینک اشتراک را در گیت‌هاب منتشر نکنید.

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

With Swift command line tools, uv and the virtual environment above on Apple silicon, run `bash mac/build.sh`. The locally signed, unnotarized app is in `.private/hub-build/Relaydesk Hub.app`. Quit the browser server first if it uses the same port.

```sh
.venv-web/bin/python -m pip install -r requirements-web-dev.txt
.venv-web/bin/python -m pytest -q tests test_rotate_vless.py
```
