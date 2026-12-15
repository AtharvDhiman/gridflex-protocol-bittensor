import asyncio
import logging
import time
from collections import defaultdict
from importlib import import_module

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from gridflex.optimization import network_strategy
from gridflex.protocol import PROTOCOL, Challenge, Dispatch
from gridflex.scenarios import ScenarioSettings, make_challenge

PATH = "/v1/dispatch"
RESPONSE_PATH = PATH + "/response"
MAX_BODY = 64_000
log = logging.getLogger("gridflex.miner")


def miner_service(wallet, name, permitted):
    import bittensor as bt

    app = FastAPI(title="GridFlex miner", docs_url=None, redoc_url=None, openapi_url=None)
    hotkey = wallet.hotkey.ss58_address
    replay = bt.http_auth.InMemoryNonceStore()
    active = None
    served = {}
    counters = defaultdict(int)
    custom = None
    if ":" in name:
        module, function = name.split(":", 1)
        custom = getattr(import_module(module), function)
        if not callable(custom):
            raise ValueError("Custom solver must be callable")
    solver = custom or network_strategy(make_challenge(ScenarioSettings()), name)
    if solver is None:
        raise ValueError("Unknown or unavailable miner strategy")

    @app.get("/health/live")
    async def live():
        return {"status": "live", "hotkey": hotkey, "strategy": name, "busy": active is not None}

    @app.get("/health/ready")
    async def ready():
        return {
            "status": "ready",
            "hotkey": hotkey,
            "strategy": name,
            "protocol_version": PROTOCOL,
            "sdk_version": bt.__version__,
            "counts": dict(counters),
        }

    @app.post(PATH)
    async def dispatch(request: Request):
        size = request.headers.get("content-length", "")
        if len(size) > 8 or not size.isascii() or not size.isdigit() or not 0 < int(size) <= MAX_BODY:
            return JSONResponse({"error": "invalid body size"}, status_code=413)
        raw = bytearray()
        try:
            async with asyncio.timeout(3):
                async for chunk in request.stream():
                    raw.extend(chunk)
                    if len(raw) > int(size):
                        return JSONResponse({"error": "invalid body size"}, status_code=413)
        except TimeoutError:
            return JSONResponse({"error": "body deadline"}, status_code=408)
        raw = bytes(raw)
        try:
            caller = bt.http_auth.verify(
                request.headers,
                raw,
                method="POST",
                path=PATH,
                self_hotkey_ss58=hotkey,
                nonce_store=replay,
                expected_crypto_type=bt.CRYPTO_SR25519,
            )
        except bt.http_auth.AuthError:
            return JSONResponse({"error": "invalid request authentication"}, status_code=401)
        if caller.hotkey_ss58 not in permitted:
            return JSONResponse({"error": "validator unavailable"}, status_code=403)
        try:
            challenge = Challenge.model_validate_json(raw)
        except ValidationError:
            return JSONResponse({"error": "invalid challenge schema"}, status_code=422)
        now = time.time()
        if challenge.created_at > now + 2 or not 0 < challenge.expires_at - now <= 60:
            return JSONResponse({"error": "challenge expired"}, status_code=410)
        for key in [key for key, expiry in served.items() if expiry <= now]:
            del served[key]
        identity = (caller.hotkey_ss58, challenge.challenge_id)
        if identity in served:
            counters["duplicate"] += 1
            return JSONResponse({"error": "challenge already processed"}, status_code=409)
        nonlocal active
        if active is not None or len(served) >= 1024:
            counters["busy"] += 1
            return JSONResponse({"error": "solver busy"}, status_code=429)
        served[identity] = challenge.expires_at

        def release(task):
            nonlocal active
            active = None
            if not task.cancelled():
                task.exception()  # Observe a late solver failure after a request timed out.

        active = asyncio.create_task(asyncio.to_thread(solver, challenge))
        active.add_done_callback(release)
        try:
            async with asyncio.timeout(min(challenge.budget_ms / 1000, challenge.expires_at - now)):
                result = Dispatch.model_validate(await asyncio.shield(active))
        except TimeoutError:
            counters["deadline"] += 1
            return JSONResponse({"error": "solver deadline"}, status_code=504)
        except (ImportError, ValueError, RuntimeError):
            counters["failed"] += 1
            log.warning("solver failed strategy=%s challenge=%s", name, challenge.challenge_id)
            return JSONResponse({"error": "solver unavailable"}, status_code=503)
        if result.challenge_id != challenge.challenge_id:
            counters["failed"] += 1
            return JSONResponse({"error": "solver returned wrong challenge"}, status_code=503)
        if time.time() >= challenge.expires_at:
            return JSONResponse({"error": "challenge expired"}, status_code=410)
        payload = (
            result.model_copy(
                update={"miner": hotkey, "challenge_hash": challenge.integrity},
            )
            .model_dump_json()
            .encode()
        )
        headers = bt.http_auth.sign(
            wallet, method="POST", path=RESPONSE_PATH, body=payload, receiver_ss58=caller.hotkey_ss58
        )
        counters["completed"] += 1
        return Response(payload, headers=headers, media_type="application/json")

    return app


async def query(
    client: httpx.AsyncClient, wallet, peer_url, peer_hotkey, challenge: Challenge, *, transcript=None
):
    import bittensor as bt

    encoded = challenge.model_dump_json().encode()
    headers = bt.http_auth.sign(
        wallet, method="POST", path=PATH, body=encoded, receiver_ss58=peer_hotkey
    )
    started = time.perf_counter()
    try:
        async with asyncio.timeout(challenge.budget_ms / 1000):
            async with client.stream(
                "POST", peer_url + PATH, headers=headers, content=encoded
            ) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_BODY:
                        raise ValueError("oversized dispatch")
                latency = (time.perf_counter() - started) * 1000
                caller = bt.http_auth.verify(
                    response.headers,
                    bytes(body),
                    method="POST",
                    path=RESPONSE_PATH,
                    self_hotkey_ss58=wallet.hotkey.ss58_address,
                    expected_crypto_type=bt.CRYPTO_SR25519,
                )
        dispatch = Dispatch.model_validate_json(body)
        if caller.hotkey_ss58 != peer_hotkey or dispatch.miner != peer_hotkey:
            raise ValueError("peer identity mismatch")
        if (
            dispatch.challenge_id != challenge.challenge_id
            or dispatch.challenge_hash != challenge.integrity
        ):
            raise ValueError("dispatch does not refer to this challenge")
        if time.time() >= challenge.expires_at:
            raise ValueError("expired dispatch")
        if transcript is not None:
            # Opt-in for synthetic, expiring demonstrations. Never collect cookies,
            # connection metadata, or arbitrary headers from a remote miner.
            transcript.update(
                challenge=encoded.decode("utf-8"),
                dispatch=body.decode("utf-8"),
                request_auth=headers,
                response_auth={key: response.headers[key] for key in headers},
            )
        return dispatch, latency, None
    except httpx.HTTPStatusError as error:
        # Keep only the numeric status. A signed round must distinguish a
        # temporary gateway outage from a rejected request.
        return None, (time.perf_counter() - started) * 1000, f"HTTP{error.response.status_code}"
    except (TimeoutError, httpx.HTTPError, bt.http_auth.AuthError, ValueError) as error:
        return None, (time.perf_counter() - started) * 1000, type(error).__name__
