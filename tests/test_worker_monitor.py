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


def online():
    return {
        "status": "online",
        "validator": {"permit": True},
        "last_round": {
            "block": 101,
            "verified_replies": 2,
            "miners": [{"uid": i, "session": f"local-{i}"} for i in (1, 2)],
        },
    }


def test_automatic_samples_and_recovery(monkeypatch):
    state = online()
    monkeypatch.setenv("GRIDFLEX_REVISION", "f" * 40)
    solvers = {uid: solver(uid) for uid in (1, 2)}
    app = public_energy.public_app(
        solvers, SimpleNamespace(snapshot=lambda: state, changed=asyncio.Event())
    )
    sampled, advance = asyncio.Event(), asyncio.Event()

    async def tick(changed, deadline):
        assert 0 < deadline - asyncio.get_running_loop().time() <= 60
        sampled.set()
        await advance.wait()
        advance.clear()

    async def run():
        # Drive only the monitor's clock. Requests cannot advance the timer.
        monkeypatch.setattr(public_energy, "wait_for_probe", tick)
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


def test_validator_transitions_wake_probe_and_invalidate_old_pass(monkeypatch):
    state = {"status": "starting", "last_round": None}
    status = SimpleNamespace(snapshot=lambda: state, pause=lambda: state.update(status="paused"))
    monitor = public_energy.PublicMonitor(status, {"expires_at": time.time() + 3600}, "public-https")
    app = public_energy.public_app({i: solver(i) for i in (1, 2)}, monitor)
    sampled, blocked, resume = asyncio.Event(), asyncio.Event(), asyncio.Event()
    wait, probe = public_energy.wait_for_probe, public_energy.probe
    calls = 0

    async def watch_sample(changed, deadline):
        sampled.set()
        await wait(changed, deadline)

    async def controlled_probe(client, monitor):
        nonlocal calls
        calls += 1
        sample = await probe(client, monitor)
        if calls == 3:
            blocked.set()
            await resume.wait()
        return sample

    def recover():
        monitor.observed({"snapshot_at": time.time()})
        state.update(online())
        monitor.recorded()

    async def run():
        monkeypatch.setattr(public_energy, "wait_for_probe", watch_sample)
        monkeypatch.setattr(public_energy, "probe", controlled_probe)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test.local"
            ) as client,
        ):
            path = "/health/monitor"

            async def next_sample():
                await asyncio.wait_for(sampled.wait(), 3)
                sampled.clear()
                return await client.get(path)

            assert (await next_sample()).status_code == 503
            recover()
            assert (await next_sample()).status_code == 200
            monitor.recorded()
            assert (await client.get(path)).status_code == 200
            assert calls == 2
            monitor.pause()
            await asyncio.wait_for(blocked.wait(), 3)
            paused = await client.get(path)
            assert paused.status_code == 503 and paused.json()["status"] == "stale"
            assert paused.json()["samples"][-1]["status"] == "pass"
            recover()
            # The pre-pause success cannot certify the new online phase.
            assert (await client.get(path)).json()["status"] == "stale"
            resume.set()
            recovered = await next_sample()
            assert recovered.status_code == 200 and calls == 4
            assert [s["status"] for s in recovered.json()["samples"]] == ["fail", "pass", "pass"]
            monitor.pause()
            paused = await next_sample()
            assert paused.status_code == 503 and paused.json()["status"] == "fail"
            assert paused.json()["samples"][-1]["status"] == "fail"
            monitor.pause()
            assert (await client.get(path)).status_code == 503
            assert calls == 5
            recover()
            assert (await next_sample()).status_code == 200
            monitor.authorized_until = time.time() - 1
            expired = await client.get(path)
            assert expired.status_code == 503 and expired.json()["status"] == "stale"

    asyncio.run(run())
