"""Explicit public HTTPS profile for the two session-signed energy solvers."""

import asyncio
import time
from collections import deque

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from scripts.hosted_721 import IDENTITIES, STRATEGIES

PUBLIC_PORT = 8080
PREFIX = "/miners"


class SignedIngress:
    """Limit public dispatch traffic before reading a body or invoking the SDK."""

    def __init__(self, solver, status):
        self.solver = solver
        self.status = status
        self.attempts = deque()
        self.busy = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return
        if scope["method"] == "GET":
            return await self.solver(scope, receive, send)
        now = time.monotonic()
        while self.attempts and self.attempts[0] <= now - 60:
            self.attempts.popleft()
        if not self.status.permitted():
            response = JSONResponse({"error": "validator unavailable"}, status_code=503)
        elif self.busy >= 3 or len(self.attempts) >= 30:
            response = JSONResponse({"error": "rate limited"}, 429, headers={"Retry-After": "60"})
        else:
            self.attempts.append(now)
            self.busy += 1
            try:
                return await self.solver(scope, receive, send)
            finally:
                self.busy -= 1
        await response(scope, receive, send)


class PublicMonitor:
    def __init__(self, status, certificate, transport):
        self.status = status
        self.expires = certificate["expires_at"]
        self.authorized_until = 0
        self.transport = transport

    def observed(self, observation):
        # Called only after pinned_state validates all three UIDs and the validator permit.
        self.authorized_until = min(self.expires, observation["snapshot_at"] + 300)

    def permitted(self):
        return time.time() < self.authorized_until

    def pause(self):
        self.authorized_until = 0
        self.status.pause()

    def snapshot(self):
        data = self.status.snapshot()
        if data["status"] == "online" and not self.permitted():
            data["status"] = "paused"
            data["validator"]["permit"] = None
        return {**data, "transport": self.transport}


def public_app(solvers, monitor):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET"],
        allow_credentials=False,
    )

    @app.middleware("http")
    async def response_headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/")
    async def index():
        return {
            "name": "GridFlex Protocol",
            "netuid": 721,
            "mode": "offchain-delegated",
            "chain_writes": False,
            "monitor": "/v1/live",
            "miners": {uid: f"{PREFIX}/{uid}" for uid in STRATEGIES},
        }

    @app.get("/health/live")
    async def health():
        return {"status": "live", "rounds": monitor.snapshot()["status"]}

    @app.get("/health/ready")
    async def ready():
        status = monitor.snapshot()["status"]
        ok = status == "online" and monitor.permitted()
        return JSONResponse({"status": "ready" if ok else status}, status_code=200 if ok else 503)

    @app.get("/v1/live")
    async def live():
        return monitor.snapshot()

    @app.get("/miners/{uid}")
    async def public_miner(uid: int):
        if uid not in STRATEGIES:
            return JSONResponse({"error": "unknown miner"}, 404)
        snapshot = monitor.snapshot()
        latest = snapshot["last_round"]
        return {
            "netuid": 721,
            "mode": "offchain-delegated",
            "chain_writes": False,
            "uid": uid,
            "strategy": STRATEGIES[uid],
            "registered_hotkey": IDENTITIES[uid],
            "status": snapshot["status"],
            "accepting_signed_requests": monitor.permitted(),
            "health": f"{PREFIX}/{uid}/health/ready",
            "dispatch": f"{PREFIX}/{uid}/v1/dispatch",
            "authentication": "Bittensor signed POST to the session key, authorized validator only",
            "block": latest["block"] if latest else None,
            "evaluated_at": latest["evaluated_at"] if latest else None,
            "result": next((m for m in latest["miners"] if m["uid"] == uid), None) if latest else None,
        }

    for uid in STRATEGIES:
        app.mount(f"{PREFIX}/{uid}", SignedIngress(solvers[uid], monitor))
    return app


async def serve(solvers, monitor, cycles):
    import uvicorn

    server = uvicorn.Server(
        uvicorn.Config(
            public_app(solvers, monitor),
            host="0.0.0.0",
            port=PUBLIC_PORT,
            access_log=False,
            proxy_headers=False,
            server_header=False,
            ws="none",
            limit_concurrency=48,
            timeout_keep_alive=4,
            timeout_graceful_shutdown=8,
            log_level="warning",
        )
    )
    task = asyncio.create_task(server.serve())
    worker = None
    try:
        while not server.started:
            if task.done():
                await task
                raise RuntimeError("Public worker failed to start")
            await asyncio.sleep(0.05)
        print("GridFlex public energy service listening on port 8080", flush=True)
        worker = asyncio.create_task(cycles())
        done, _ = await asyncio.wait([task, worker], return_when=asyncio.FIRST_COMPLETED)
        for completed in done:
            await completed
    finally:
        server.should_exit = True
        if worker:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
        await task
