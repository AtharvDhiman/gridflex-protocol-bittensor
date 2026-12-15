import asyncio
import concurrent.futures
from types import SimpleNamespace

from fastapi.testclient import TestClient

from apps.api import main
from apps.api.main import app
from apps.api.store import Store
from gridflex.scenarios import ScenarioSettings


def test_credentials_require_headers_and_are_scoped_to_local_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "scope.db"))
    monkeypatch.setattr(main, "SUPA_URL", "")
    monkeypatch.setattr(main, "LOCAL_TOKEN", "local-fixture")
    monkeypatch.setattr(main, "INLINE", True)
    url = "/api/v1/scenarios"
    headers = {"Authorization": "Bearer local-fixture"}
    with TestClient(app) as api:
        assert api.get(url, params={"authorization": headers["Authorization"]}).status_code == 401
        assert api.get(url, headers={"Authorization": "local-fixture"}).status_code == 401
        result = api.get(url, headers=headers)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "private, no-store"
        monkeypatch.setattr(main, "INLINE", False)
        assert api.get(url, headers=headers).status_code == 401


def test_fastapi_job_and_resource_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "gridflex.db"))
    with TestClient(app) as api:
        assert api.get("/health/ready").json()["persistent_storage"]
        assert api.get("/health/resources").json()["rss_mib"] > 0
        model = ScenarioSettings(name="Test microgrid", seed=42).model_dump()
        created = api.post("/api/v1/scenarios", json=model)
        assert created.status_code == 201
        assert api.get("/api/v1/scenarios").json()["saved"][0]["id"] == created.json()["id"]
        path = "/api/v1/simulations"
        for key in ("", "   "):
            assert api.post(path, json=model, headers={"Idempotency-Key": key}).status_code == 422
        assert (
            api.post(path, json=model, headers={"Origin": "https://unauthorized.example"}).status_code
            == 403
        )
        nonfinite = api.post(
            path, content='{"battery_kwh": NaN}', headers={"Content-Type": "application/json"}
        )
        assert nonfinite.status_code == 422
        assert nonfinite.json()["detail"] == "Request validation failed"
        created = api.post(path, json=model, headers={"Idempotency-Key": "fixture-job"})
        assert created.status_code == 202
        job = created.json()["id"]
        assert api.post(path, json=model, headers={"Idempotency-Key": "fixture-job"}).json()["id"] == job
        assert (
            api.post(
                path, json={**model, "seed": 99}, headers={"Idempotency-Key": "fixture-job"}
            ).status_code
            == 409
        )
        result = api.get(path + "/" + job + "/results").json()
        assert result["provenance"] == "simulation"
        assert result["winner"]
        assert api.post("/api/v1/worker/claim", json={}).status_code == 401
        assert (
            api.post("/api/v1/scenarios/import", content="name,kind\nCSV Campus,campus").status_code
            == 201
        )
        assert api.post("/api/v1/scenarios/import", content="x" * 16385).status_code == 413
        assert api.post(path, content="x" * 3_200_000).status_code == 413
        assert (
            api.post("/api/v1/forecasts/demand", json={"features": [[1, 0, 30, 0, 0.08]]}).status_code
            == 200
        )


def test_job_claim_is_atomic_and_lease_token_is_checked(tmp_path):
    store = Store(str(tmp_path / "lease.db"))
    job = store.enqueue("owner", "simulation", {"value": 1}, "key")
    assert store.get("other", job) is None
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        claims = list(pool.map(lambda _: store.claim(), range(8)))
    [accepted] = [claim for claim in claims if claim]
    assert accepted["id"] == job
    assert not store.complete(job, "wrong", {})
    assert store.complete(job, accepted["token"], {"value": 2})
    assert not store.complete(job, accepted["token"], {"value": 3})


def test_inline_submissions_wait_while_recovery_polls_skip_busy_worker(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "queue.db"))
    job = store.enqueue("local", "simulation", {}, None)
    monkeypatch.setattr(main, "HEAVY", False)

    async def exercise():
        state = SimpleNamespace(store=store, inline_work=asyncio.Lock())
        async with state.inline_work:
            task = asyncio.create_task(main.do_job(state, job))
            await asyncio.sleep(0)
            assert not task.done()
            await asyncio.wait_for(main.do_job(state, job, retry=True), timeout=2)
            assert store.get("local", job)["attempts"] == 0
        await task

    asyncio.run(exercise())
    result = store.get("local", job)
    assert result["status"] == "complete"
    assert result["attempts"] == 1


def test_inline_poll_recovers_expired_claim_only(tmp_path, monkeypatch):
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "recover.db"))
    monkeypatch.setattr(main, "HEAVY", False)
    with TestClient(app) as api:
        db = app.state.store
        path = "/api/v1/simulations/"
        active = db.enqueue("local", "simulation", {}, None)
        db.claim(job=active)
        api.get(path + active).raise_for_status()
        assert db.get("local", active)["attempts"] == 1
        expired = db.enqueue("local", "simulation", {}, None)
        first = db.claim(lease=-1, job=expired)
        api.get(path + expired).raise_for_status()
        recovered = db.get("local", expired)
        assert recovered["status"] == "complete"
        assert recovered["attempts"] == 2
        assert not db.complete(expired, first["token"], {})
