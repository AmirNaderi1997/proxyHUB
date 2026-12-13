"""Private child of the Mac application. Session handoff only via its pipe."""

import asyncio
import os
from pathlib import Path
import secrets
import sys
import socket
import time
import uvicorn
from tunnel_app.app import create_app


async def run():
    os.umask(0o077)
    data = Path.home() / "Library/Application Support/Relaydesk Hub"
    # Reserve the socket before creating any credentials or starting the UI.
    # A standalone helper can be tested on a free port alongside the desktop app.
    probe = "--check" in sys.argv and "--desktop" not in sys.argv
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0 if probe else 8787))
    port = listener.getsockname()[1]
    app = create_app(directory=data, origins={f"http://127.0.0.1:{port}"})
    config = uvicorn.Config(
        app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False
    )
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve(sockets=[listener]))
    while not server.started:
        if task.done():
            return await task
        await asyncio.sleep(0.1)
    if probe:
        print(port, flush=True)
    if "--desktop" in sys.argv:
        token = secrets.token_urlsafe(32)
        app.state.manager.sessions[token] = dict(
            username="operator", csrf=secrets.token_urlsafe(32), expires=time.monotonic() + 28800
        )
        print(token, flush=True)
    await task


if __name__ == "__main__":
    asyncio.run(run())
