"""Loopback-only desktop launcher. The browser never needs Node or a local API install."""

import argparse
import asyncio
import mimetypes
import multiprocessing
import os
import socket
import sys
import time
import webbrowser
from pathlib import Path

import httpx
import uvicorn
from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.staticfiles import StaticFiles
from starlette.types import Message, Receive, Scope, Send

from portable_replays import teaching_replays

HOST = "127.0.0.1"
API = {
    "options",
    "example",
    "examples",
    "evaluation-summary",
    "replay-example",
    "preview",
    "compare",
    "desktop-session",
}
UI = (
    Path(__file__).resolve().parent / "ui"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1] / "build/ui"
)


class Workbench:
    """Only expose the public workbench routes on this launch's random port."""

    def __init__(self, port: int, ui: Path = UI):
        from app.main import create_app

        self.host = f"{HOST}:{port}"
        self.origin = f"http://{self.host}"
        self.api = create_app(desktop=True, desktop_replays=teaching_replays())
        self.files = StaticFiles(directory=ui, html=True)
        self.last_seen = time.monotonic()
        self.stopping = False
        self.tabs = 0
        self.close_at: float | None = None

    def expired(self, now: float) -> bool:
        if self.tabs:
            return False
        return now >= (
            self.close_at if self.close_at is not None else self.last_seen + 300
        )

    async def heartbeat(self, scope: Scope, receive: Receive, send: Send) -> None:
        # One SSE connection per page. A tab crash also closes its connection.
        async def stream():
            while not self.stopping:
                yield b": online\n\n"
                await asyncio.sleep(2)

        self.tabs += 1
        self.close_at = None
        try:
            response = StreamingResponse(stream(), media_type="text/event-stream")
            await response(scope, receive, send)
        finally:
            self.tabs -= 1
            if not self.tabs:
                self.close_at = time.monotonic() + 6

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def secure(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["cache-control"] = "no-store"
                headers["x-content-type-options"] = "nosniff"
                headers["referrer-policy"] = "no-referrer"
                headers["content-security-policy"] = (
                    "default-src 'self'; connect-src 'self'; script-src 'self' 'unsafe-inline'; "
                    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; "
                    "object-src 'none'; base-uri 'none'; form-action 'none'"
                )
            await send(message)

        req = Request(scope, receive)
        path, method = scope["path"], scope["method"]
        origin = req.headers.getlist("origin")
        response: Response
        if (
            req.headers.getlist("host") != [self.host]
            or (origin and origin != [self.origin])
            or (method not in ("GET", "HEAD") and origin != [self.origin])
            or req.headers.get("sec-fetch-site") not in (None, "none", "same-origin")
        ):
            response = Response(status_code=403)
        elif path == "/api/desktop-quit":
            if (
                method != "POST"
                or req.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                response = Response(status_code=400)
            else:
                self.stopping = True
                response = JSONResponse({"stopped": True})
        elif path == "/heartbeat" and method == "GET":
            await self.heartbeat(scope, receive, secure)
            return
        elif path.startswith("/api/") and path[5:] in API:
            self.last_seen = time.monotonic()
            mapped = "/api/v1/" + path[5:]
            await self.api(
                {**scope, "path": mapped, "raw_path": mapped.encode()}, receive, secure
            )
            return
        elif method in ("GET", "HEAD") and not path.startswith("/api/"):
            if path == "/":
                self.close_at = None
                self.last_seen = time.monotonic()
            await self.files(scope, receive, secure)
            return
        else:
            response = Response(status_code=404)
        await response(scope, receive, secure)


async def self_test(origin: str) -> None:
    """Smoke-test the frozen build, including its static files, without cloud traffic."""
    async with httpx.AsyncClient(
        base_url=origin, trust_env=False, headers={"Origin": origin}, timeout=20
    ) as client:

        async def get(path: str):
            return (await client.get(path)).raise_for_status().json()

        async def post(path: str, data: dict):
            return (await client.post(path, json=data)).raise_for_status().json()

        page = (await client.get("/")).raise_for_status()
        script = (await client.get("/heartbeat.js")).raise_for_status()
        if "EventSource" not in script.text:
            raise RuntimeError("Missing desktop lifecycle script")
        async with client.stream("GET", "/heartbeat") as stream:
            stream.raise_for_status()
            if await anext(stream.aiter_lines()) != ": online":
                raise RuntimeError("Missing desktop heartbeat")
        options = await get("/api/options")
        if (
            "/_next/static/" not in page.text
            or "heartbeat.js" not in page.text
            or options["model_available"]
            or len(options["desktop_models"]) != 3
            or len(options["replays"]) != 3
        ):
            raise RuntimeError("Incomplete portable build")
        example = await get("/api/example")
        await post("/api/preview", example)
        local = await post("/api/compare", example)
        if (
            local["mode"] != "local"
            or local["units"][0]["calculation"]["result"] != "-1000"
        ):
            raise RuntimeError("Local comparison failed")
        for item in options["replays"]:
            saved = await get("/api/replay-example?id=" + item["id"])
            result = await post("/api/compare", {**saved, "direct_baseline": True})
            if (
                result["mode"] != "fixture_replay"
                or result["direct_baseline"]["source"] != "saved_replay"
            ):
                raise RuntimeError("Replay failed")


async def launch(check: bool, no_browser: bool) -> None:
    # Never inherit the machine's cloud credentials, research paths, or model settings.
    for name in list(os.environ):
        if name.startswith(("MIGRANT_", "OPENAI_")):
            del os.environ[name]
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    with socket.socket() as listener:
        listener.bind((HOST, 0))
        app = Workbench(listener.getsockname()[1])
        config = uvicorn.Config(
            app,
            host=HOST,
            log_config=None,
            access_log=False,
            proxy_headers=False,
            ws="none",
            loop="asyncio",
            http="h11",
            lifespan="off",
            interface="asgi3",
            timeout_graceful_shutdown=3,
        )
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("Unable to start")
                await asyncio.sleep(0.05)
            if check:
                await self_test(app.origin)
                return
            if sys.stdout:
                print(app.origin, flush=True)
            if not no_browser:
                await asyncio.to_thread(webbrowser.open, app.origin)
            # Allow time to load the first tab and to reconnect on a refresh.
            while (
                not task.done()
                and not app.stopping
                and not app.expired(time.monotonic())
            ):
                await asyncio.sleep(0.25)
        finally:
            server.should_exit = True
            await task


if __name__ == "__main__":
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    asyncio.run(launch(args.check, args.no_browser))
