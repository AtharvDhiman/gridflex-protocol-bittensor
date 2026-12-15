import asyncio
import time
from types import SimpleNamespace

import httpx
from fastapi import FastAPI

from scripts import public_energy


def solver(uid):
    app = FastAPI()
    app.state.healthy = True

    @app.get("/health/ready")
    async def ready():
        if not app.state.healthy:
            raise RuntimeError("private failure")
        return {
            "status": "ready",
            "strategy": public_energy.STRATEGIES[uid],
            "hotkey": f"local-{uid}",
        }

    return app


def test_automatic_samples_and_recovery(monkeypatch):
    state = {
        "status": "online",
        "validator": {"permit": True},
        "last_round": {
            "block": 101,
            "verified_replies": 2,
            "miners": [{"uid": i, "session": f"local-{i}"} for i in (1, 2)],
        },
    }
    monkeypatch.setenv("GRIDFLEX_REVISION", "f" * 40)
    solvers = {uid: solver(uid) for uid in (1, 2)}
    app = public_energy.public_app(solvers, SimpleNamespace(snapshot=lambda: state))
    sampled, advance = asyncio.Event(), asyncio.Event()

    async def tick(interval):
        assert interval == 60
        sampled.set()
        await advance.wait()
        advance.clear()

    async def run():
        # Drive only the monitor's clock. Requests cannot advance the timer.
        monkeypatch.setattr(
            public_energy,
            "asyncio",
            SimpleNamespace(
                sleep=tick,
                timeout=asyncio.timeout,
                create_task=asyncio.create_task,
                gather=asyncio.gather,
            ),
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test.local"
        ) as client:
            path = "/health/monitor"

            async def next_sample():
                advance.set()
                await asyncio.wait_for(sampled.wait(), 3)
                sampled.clear()
                return await client.get(path)

            initial = await client.get(path)
            assert initial.status_code == 503 and initial.json()["samples"] == []
            async with app.router.lifespan_context(app):
                await asyncio.wait_for(sampled.wait(), 3)
                sampled.clear()
                ok = await client.get(path)
                assert ok.status_code == 200
                assert ok.json()["revision"] == "f" * 40
                assert ok.json()["samples"][0]["ready_miners"] == [1, 2]
                assert ok.json() == (await client.get(path)).json()
                solvers[1].state.healthy = False
                failed = await next_sample()
                assert failed.status_code == 503 and "private failure" not in failed.text
                assert failed.json()["samples"][-1]["ready_miners"] == [2]
                solvers[1].state.healthy = True
                state["validator"]["permit"] = None
                assert (await next_sample()).status_code == 503
                state["validator"]["permit"] = True
                state["last_round"]["miners"][0]["session"] = "unexpected"
                assert (await next_sample()).status_code == 503
                state["last_round"]["miners"][0]["session"] = "local-1"
                for _ in range(8):
                    recovered = await next_sample()
                assert recovered.status_code == 200
                assert len(recovered.json()["samples"]) == 10
                now = time.time()
                monkeypatch.setattr(public_energy, "time", SimpleNamespace(time=lambda: now + 121))
                stale = await client.get(path)
                assert stale.status_code == 503 and stale.json()["status"] == "stale"

    asyncio.run(run())
