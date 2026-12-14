import asyncio
import logging
import time
from importlib import import_module

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from gridflex.optimization import network_strategy
from gridflex.protocol import Challenge, Dispatch

PATH = "/v1/dispatch"
RESPONSE_PATH = PATH + "/response"
MAX_BODY = 64_000
log = logging.getLogger("gridflex.miner")


def miner_service(wallet, name, permitted):
    import bittensor as bt

    app = FastAPI(title="GridFlex miner", docs_url=None, redoc_url=None, openapi_url=None)
    hotkey = wallet.hotkey.ss58_address
    replay = bt.http_auth.InMemoryNonceStore()
    lock = asyncio.Lock()
    custom = None
    if ":" in name:
        module, function = name.split(":", 1)
        custom = getattr(import_module(module), function)
        if not callable(custom):
            raise ValueError("Custom solver must be callable")

    @app.get("/health/live")
    async def live():
        return {"status": "live", "hotkey": hotkey, "strategy": name, "busy": lock.locked()}

    @app.post(PATH)
    async def dispatch(request: Request):
        size = request.headers.get("content-length", "")
        if len(size) > 8 or not size.isascii() or not size.isdigit() or not 0 < int(size) <= MAX_BODY:
            return JSONResponse({"error": "invalid body size"}, status_code=413)
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > MAX_BODY:
                return JSONResponse({"error": "invalid body size"}, status_code=413)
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
        solver = custom or network_strategy(challenge, name)
        if solver is None:
            return JSONResponse({"error": "strategy unavailable"}, status_code=503)
        if lock.locked():
            return JSONResponse({"error": "solver busy"}, status_code=429)
        async with lock:
            try:
                result = Dispatch.model_validate(await asyncio.to_thread(solver, challenge))
            except (ImportError, ValueError, RuntimeError):
                log.warning("solver failed strategy=%s challenge=%s", name, challenge.challenge_id)
                return JSONResponse({"error": "solver unavailable"}, status_code=503)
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
        return Response(payload, headers=headers, media_type="application/json")

    return app


async def query(client: httpx.AsyncClient, wallet, peer_url, peer_hotkey, challenge: Challenge):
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
        return dispatch, latency, None
    except (TimeoutError, httpx.HTTPError, bt.http_auth.AuthError, ValueError) as error:
        return None, (time.perf_counter() - started) * 1000, type(error).__name__
