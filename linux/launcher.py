"""Start an independent workspace for the current desktop user."""
import os
from pathlib import Path
import threading
import time
import webbrowser

import uvicorn

from tunnel_app.app import create_app


def main():
    if os.getuid() == 0:
        raise SystemExit("Run relaydesk as your desktop user.")
    os.umask(0o077)
    data = Path.home() / ".local/share/relaydesk"
    origin = "http://127.0.0.1:8787"
    app = create_app(data, origins={origin})
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8787,
                                           access_log=False, proxy_headers=False))

    def open_page():
        while not server.started:
            time.sleep(.1)
        print(f"Open {origin} as operator. Password file {data / 'operator-access.txt'}", flush=True)
        print("Keep this window open. Press Ctrl+C to stop Relaydesk.", flush=True)
        if os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"):
            webbrowser.open(origin)

    threading.Thread(target=open_page, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
