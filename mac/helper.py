"""Private child of the Mac application. Session handoff only via its pipe."""

import asyncio
import os
from pathlib import Path
import secrets
import sys
import time
import uvicorn
from tunnel_app.app import create_app


async def run():
    os.umask(0o077)
    data = Path.home() / "Library/Application Support/Relaydesk Hub"
    app = create_app(directory=data, origins={"http://127.0.0.1:8787"})
    config = uvicorn.Config(
        app, host="127.0.0.1", port=8787, access_log=False, proxy_headers=False
    )
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        if task.done():
            return await task
        await asyncio.sleep(0.1)
    if "--desktop" in sys.argv:
        token = secrets.token_urlsafe(32)
        app.state.manager.sessions[token] = dict(
            csrf=secrets.token_urlsafe(32), expires=time.monotonic() + 28800
        )
        print(token, flush=True)
    await task


if __name__ == "__main__":
    asyncio.run(run())
