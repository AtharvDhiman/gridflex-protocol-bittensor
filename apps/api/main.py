import csv
import json
import logging
import os
import secrets
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from threading import BoundedSemaphore, Lock

import httpx
import psutil
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from apps.api.store import Store
from gridflex.adversarial import CASES
from gridflex.economics import Assumptions, simulate
from gridflex.forecasting import KINDS, metadata, predict
from gridflex.ledger import RoundLedger, summarize_round
from gridflex.protocol import Record, WEIGHTS
from gridflex.scenarios import Kind, ScenarioSettings
from workers.jobs import process

log = logging.getLogger("uvicorn.error")
PROFILE = os.getenv("GRIDFLEX_PROFILE", "local")
SUPA_URL = os.getenv("GRIDFLEX_SUPABASE_URL", "").rstrip("/")
INLINE = PROFILE == "local"
RENDER_PREVIEW = PROFILE == "render-preview"
HEAVY = not RENDER_PREVIEW and os.getenv("GRIDFLEX_HEAVY", "1" if INLINE else "0") == "1"
CAP = 3 * 1024**2
START = time.monotonic()
API = "/api/v1"
LOCAL_TOKEN = os.getenv("GRIDFLEX_LOCAL_TOKEN", "")
WORKER_TOKEN = os.getenv("GRIDFLEX_WORKER_TOKEN", "")
work = BoundedSemaphore(1)
rate_lock = Lock()
counts = {}
worker_seen = None


@asynccontextmanager
async def lifespan(app):
    if RENDER_PREVIEW:
        app.state.store = Store(os.getenv("GRIDFLEX_DB", "/tmp/gridflex/preview.db"))
    elif SUPA_URL:
        from apps.api.supabase import SupabaseStore

        app.state.store = SupabaseStore()
    elif INLINE:
        app.state.store = Store(os.getenv("GRIDFLEX_DB", ".runtime/gridflex.db"))
    else:
        app.state.store = None
    yield


app = FastAPI(title="GridFlex Protocol API", version="1.0", lifespan=lifespan)
origins = os.getenv("GRIDFLEX_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000").split(",")
if RENDER_PREVIEW and (public_url := os.getenv("RENDER_EXTERNAL_URL")):
    origins.append(public_url.rstrip("/"))
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError):
    problems = [
        {"loc": item["loc"], "type": item["type"], "msg": item["msg"]} for item in error.errors()
    ]
    return JSONResponse({"detail": "Request validation failed", "errors": problems}, status_code=422)


@app.middleware("http")
async def bounds(request: Request, call_next):
    started = time.perf_counter()
    request_id = uuid.uuid4().hex
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and origin not in origins:
            return JSONResponse({"detail": "Origin denied"}, status_code=403)
        size = request.headers.get("content-length")
        if size is None or len(size) > 8 or not size.isascii() or not size.isdigit():
            return JSONResponse({"detail": "Content-Length required"}, status_code=411)
        if int(size) > CAP:
            return JSONResponse({"detail": "Payload too large"}, status_code=413)
        if not request.url.path.startswith(API + "/worker/") and not INLINE:
            ip = request.client.host if request.client else "unknown"
            tick = int(time.monotonic() // 60)
            with rate_lock:
                if len(counts) > 2048:
                    old = [key for key in counts if key[0] != tick]
                    for key in old:
                        del counts[key]
                    if len(counts) > 2048:
                        return JSONResponse({"detail": "Rate limit"}, status_code=429)
                key = (tick, ip)
                counts[key] = counts.get(key, 0) + 1
                if counts[key] > 16:
                    return JSONResponse({"detail": "Rate limit"}, status_code=429)
                if RENDER_PREVIEW and request.url.path in (
                    API + "/simulations",
                    API + "/adversarial-tests",
                ):
                    total_key = (tick, "preview-jobs")
                    counts[total_key] = counts.get(total_key, 0) + 1
                    if counts[total_key] > 12:
                        return JSONResponse(
                            {"detail": "Preview quota reached. Try again in a minute."}, status_code=429
                        )
    try:
        response = await call_next(request)
    except (httpx.RequestError, httpx.HTTPStatusError):
        log.warning("storage unavailable request=%s", request_id)
        response = JSONResponse({"detail": "Storage is temporarily unavailable"}, status_code=503)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    log.debug(
        "request=%s path=%s status=%s ms=%0.1f",
        request_id,
        request.url.path,
        response.status_code,
        (time.perf_counter() - started) * 1000,
    )
    return response


def store(request: Request):
    if request.app.state.store is None:
        raise HTTPException(503, "Persistent storage is unconfigured")
    return request.app.state.store


async def owner(request: Request, authorization: str = ""):
    if INLINE and not LOCAL_TOKEN:
        if not request.client or request.client.host not in ("127.0.0.1", "::1", "testclient"):
            raise HTTPException(401, "Local workspace is loopback only")
        return "local"
    auth = request.headers.get("authorization", authorization)
    token = auth.removeprefix("Bearer ")
    if token and LOCAL_TOKEN and secrets.compare_digest(token, LOCAL_TOKEN):
        return "local"
    if SUPA_URL and token and auth.startswith("Bearer "):
        async with httpx.AsyncClient(timeout=6) as client:
            response = await client.get(
                SUPA_URL + "/auth/v1/user",
                headers={"Authorization": auth, "apikey": os.environ["GRIDFLEX_SUPABASE_ANON_KEY"]},
            )
        if response.is_success:
            return str(uuid.UUID(response.json()["id"]))
    raise HTTPException(401, "Authentication required")


def worker(authorization: str = Header(default="")):
    if not WORKER_TOKEN or not secrets.compare_digest(authorization, f"Bearer {WORKER_TOKEN}"):
        raise HTTPException(401, "Worker authentication required")


async def job_owner(request: Request, response: Response):
    if not RENDER_PREVIEW:
        return await owner(request)
    session = request.cookies.get("gridflex-preview")
    if not session or len(session) != 48 or any(ch not in "0123456789abcdef" for ch in session):
        session = secrets.token_hex(24)
        response.set_cookie(
            "gridflex-preview", session, max_age=3600, httponly=True, secure=True, samesite="strict"
        )
    response.headers["Cache-Control"] = "no-store"
    return "preview:" + session


def artifact(file, default):
    from pathlib import Path

    path = Path(file)
    return json.loads(path.read_text(encoding="utf8")) if path.is_file() else default


@app.get("/health/live")
def live():
    return {"status": "live"}


@app.get("/health/ready")
def ready(request: Request):
    return {
        "status": "ready",
        "profile": PROFILE,
        "persistent_storage": request.app.state.store is not None and not RENDER_PREVIEW,
        "worker_inline": INLINE or RENDER_PREVIEW,
        "worker_heartbeat_age_s": round(time.monotonic() - worker_seen, 2) if worker_seen else None,
    }


@app.get("/health/resources")
def resources():
    proc = psutil.Process()
    return {
        "rss_mib": round(proc.memory_info().rss / 1024**2, 2),
        "threads": proc.num_threads(),
        "cpu_s": sum(proc.cpu_times()[:2]),
        "uptime_s": round(time.monotonic() - START, 2),
        "optimizer": HEAVY,
        "worker_inline": INLINE or RENDER_PREVIEW,
    }


@app.get(API + "/network/status")
def network_status():
    if snapshot := os.getenv("GRIDFLEX_CHAIN_SNAPSHOT"):
        try:
            state = artifact(snapshot, {})
            if state and state["mode"] in ("localnet", "public-testnet"):
                age = time.time() - state["snapshot_at"]
                fresh = 0 <= age < 180
                return {**state, "fresh": fresh, "status": "observed" if fresh else "stale"}
        except (OSError, ValueError, TypeError, KeyError):
            log.warning("Configured chain snapshot could not be read")
        return {
            "mode": "simulation" if INLINE else "public-demo",
            "network": None,
            "netuid": None,
            "block": None,
            "fresh": False,
            "status": "disconnected",
            "participants": [],
        }
    return {
        "mode": "simulation" if INLINE else "public-demo",
        "network": None,
        "netuid": None,
        "block": None,
        "fresh": False,
        "status": "unconfigured",
        "participants": [],
    }


@app.get(API + "/network/rounds")
def network_rounds(limit: int = Query(10, ge=1, le=20), offset: int = Query(0, ge=0)):
    state = network_status()
    mode, netuid = state["mode"], state["netuid"]
    path = os.getenv("GRIDFLEX_ROUND_LEDGER")
    if not path or mode not in ("localnet", "public-testnet") or netuid is None:
        return {"status": "unconfigured", "mode": mode, "rounds": [], "next_offset": None}
    try:
        rows = RoundLedger(path, read_only=True).page(mode, netuid, limit + 1, offset)
        records = [summarize_round(row) for row in rows[:limit]]
    except (sqlite3.Error, ValueError, TypeError, KeyError):
        log.warning("Configured validator ledger could not be read")
        raise HTTPException(503, "Validator history is temporarily unavailable") from None
    return {
        "status": "observed" if state["fresh"] else "recorded",
        "mode": mode,
        "rounds": records,
        "next_offset": offset + limit if len(rows) > limit else None,
    }


@app.get(API + "/network/{section}")
def network_section(section: str):
    state = network_status()
    if section == "miners":
        return [p for p in state.get("participants", []) if not p["permit"]]
    if section == "validators":
        return [p for p in state.get("participants", []) if p["permit"]]
    if section == "weights":
        return state.get("weights", [])
    if section == "metagraph":
        return state
    raise HTTPException(404, "Network view unavailable")


@app.get(API + "/scenarios")
def list_scenarios(request: Request, principal: str = Depends(owner)):
    return {"templates": [kind.value for kind in Kind], "saved": store(request).scenarios(principal)}


@app.post(API + "/scenarios", status_code=201)
def save_scenario(request: Request, data: ScenarioSettings, principal: str = Depends(owner)):
    return {"id": store(request).save(principal, data.model_dump()), **data.model_dump()}


@app.post(API + "/scenarios/import", status_code=201)
async def import_scenarios(request: Request, principal: str = Depends(owner)):
    payload = await request.body()
    if len(payload) > 16_384:
        raise HTTPException(413, "Scenario CSV exceeds 16 KiB")
    try:
        rows = list(csv.DictReader(payload.decode("utf-8-sig").splitlines()))
        if not 1 <= len(rows) <= 25:
            raise ValueError("Expected 1 to 25 rows")
        settings = [
            ScenarioSettings.model_validate({k: v for k, v in row.items() if v != ""}) for row in rows
        ]
    except (ValidationError, ValueError, UnicodeError, csv.Error):
        raise HTTPException(422, "Invalid scenario CSV") from None
    db = store(request)
    return [db.save(principal, row.model_dump()) for row in settings]


def do_job(db, job):
    if work.acquire(blocking=False):
        try:
            process(db, db.claim(job=job), HEAVY)
        finally:
            work.release()


def enqueue(request, tasks, principal, kind, payload, key):
    if key and (len(key) > 96 or not key.isascii()):
        raise HTTPException(422, "Invalid idempotency key")
    db = store(request)
    if RENDER_PREVIEW:
        db.prune_jobs(time.time() - 3600)
    try:
        job = db.enqueue(principal, kind, payload, key)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    if INLINE or RENDER_PREVIEW:
        tasks.add_task(do_job, db, job)
    return {"id": job, "status": "queued"}


@app.post(API + "/simulations", status_code=202)
def new_job(
    request: Request,
    tasks: BackgroundTasks,
    data: ScenarioSettings,
    principal: str = Depends(job_owner),
    idempotency_key: str | None = Header(default=None),
):
    return enqueue(request, tasks, principal, "simulation", data.model_dump(), idempotency_key)


@app.get(API + "/simulations/{job}")
def job_status(
    request: Request, job: uuid.UUID, tasks: BackgroundTasks, principal: str = Depends(job_owner)
):
    db = store(request)
    data = db.get(principal, job.hex)
    if not data:
        raise HTTPException(404, "Job unavailable")
    if (INLINE or RENDER_PREVIEW) and data["status"] == "queued":
        tasks.add_task(do_job, db, job.hex)
    return data


@app.get(API + "/simulations/{job}/results")
def job_result(
    request: Request, job: uuid.UUID, tasks: BackgroundTasks, principal: str = Depends(job_owner)
):
    data = job_status(request, job, tasks, principal)
    if data["status"] != "complete":
        return JSONResponse(data, status_code=202)
    return data["result"]


@app.get(API + "/benchmarks")
def benchmarks():
    return artifact(
        "apps/web/public/benchmarks.json",
        {"provenance": "unavailable", "scenario_count": 0, "summary": []},
    )


class BenchmarkRequest(Record):
    count: int = Field(default=15, ge=1, le=15)


@app.post(API + "/benchmarks", status_code=202)
def benchmark_job(
    request: Request, tasks: BackgroundTasks, data: BenchmarkRequest, principal: str = Depends(owner)
):
    return enqueue(request, tasks, principal, "benchmark", data.model_dump(), None)


class AttackRequest(Record):
    case: str | None = Field(default=None, max_length=80)


@app.get(API + "/adversarial-tests")
def attack_cases():
    return {"cases": CASES}


@app.post(API + "/adversarial-tests", status_code=202)
def attack_job(
    request: Request,
    tasks: BackgroundTasks,
    data: AttackRequest | None = None,
    principal: str = Depends(job_owner),
):
    case = data.case if data else None
    if case and case not in CASES:
        raise HTTPException(422, "Unknown validation case")
    return enqueue(request, tasks, principal, "adversarial", {"case": case or None}, None)


@app.get(API + "/adversarial-tests/{job}")
def attack_result(
    request: Request, job: uuid.UUID, tasks: BackgroundTasks, principal: str = Depends(job_owner)
):
    return job_status(request, job, tasks, principal)


@app.get(API + "/models")
def models():
    return metadata()


@app.get(API + "/models/{kind}")
def model(kind: str):
    row = next((r for r in metadata() if r["id"] == kind), None)
    if row is None:
        raise HTTPException(404, "Model unavailable")
    return row


class ForecastRequest(Record):
    features: list[list[float]] = Field(min_length=1, max_length=96)


@app.post(API + "/forecasts/{kind}")
def forecast(kind: str, data: ForecastRequest):
    if kind not in KINDS:
        raise HTTPException(404, "Model unavailable")
    if any(len(row) != 5 or any(abs(value) > 100_000 for value in row) for row in data.features):
        raise HTTPException(422, "Expected five bounded features per interval")
    try:
        values = predict(kind, data.features)
    except (ImportError, StopIteration):
        raise HTTPException(503, "Inference is unconfigured") from None
    return {"model": kind, "values": values, "provider": "onnx-cpu"}


@app.get(API + "/incentives/config")
def scoring():
    return {"version": "1.0", "weights": WEIGHTS, "gate": "strict", "tail_fraction": 0.25}


@app.get(API + "/incentives/scores")
def scores():
    return {"provenance": "recorded-synthetic-benchmark", "scores": benchmarks()["summary"]}


@app.get(API + "/economics/scenarios")
def economics():
    return [
        simulate(a)
        for a in [
            Assumptions(),
            Assumptions(miners=4, buildings=2, jobs_per_month=1500),
            Assumptions(miners=20, buildings=28, jobs_per_month=30_000),
        ]
    ]


@app.post(API + "/economics/simulate")
def economics_run(data: Assumptions):
    return simulate(data)


class WorkerResult(Record):
    job: uuid.UUID
    token: uuid.UUID
    result: dict | list
    success: bool


@app.post(API + "/worker/claim", dependencies=[Depends(worker)])
def worker_claim(request: Request):
    global worker_seen
    worker_seen = time.monotonic()
    return store(request).claim()


@app.post(API + "/worker/complete", dependencies=[Depends(worker)])
def worker_complete(request: Request, data: WorkerResult):
    if not store(request).complete(data.job.hex, data.token.hex, data.result, data.success):
        raise HTTPException(409, "Stale or closed lease")
    return {"status": "accepted"}


@app.get("/health/ping", include_in_schema=False)
def ping():
    return Response("ready", media_type="text/plain")


if site := os.getenv("GRIDFLEX_STATIC_DIR"):
    app.mount("/", StaticFiles(directory=site, html=True), name="site")
