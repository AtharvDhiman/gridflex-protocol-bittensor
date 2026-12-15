"""Exercise the actual mounted solver paths with ephemeral development identities."""

import asyncio
import json
import os
import time

import httpx
import pytest

from gridflex.round_delegation import issue
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import query
from scripts import energy_worker as worker, hosted_721
from scripts.live_status import LiveStatus
from scripts.public_energy import PublicMonitor, public_app


@pytest.mark.skipif(os.name == "nt", reason="Linux session volume semantics")
def test_public_solvers(tmp_path, monkeypatch):
    pytest.importorskip("bittensor")
    from scripts.signed_http_smoke import dev_wallet

    monkeypatch.delenv("GRIDFLEX_AUTHORIZATION", raising=False)
    owners = {i: dev_wallet(f"//Alice//PublicEnergy{i}") for i in range(3)}
    registered = {i: w.hotkey.ss58_address for i, w in owners.items()}
    for module in (hosted_721, worker):
        monkeypatch.setattr(module, "IDENTITIES", registered)
    folder = tmp_path / "volume"
    deployment, wallets = worker.session_wallets(folder)
    request = worker.public_request(deployment, wallets)
    cert = issue(owners, registered, request["sessions"], deployment)
    status = LiveStatus(folder, cert)
    monitor = PublicMonitor(status, cert, "public-https")
    solvers = worker.make_solvers(wallets)
    app = public_app(solvers, monitor)
    state = {
        "mode": "public-testnet",
        "network": "test",
        "netuid": 721,
        "block": 200,
        "snapshot_at": time.time(),
        "participants": [
            {"uid": uid, "permit": uid == 0, "hotkey": addr} for uid, addr in registered.items()
        ],
    }

    async def run():
        async with httpx.AsyncClient(
            base_url="https://test.invalid", transport=httpx.ASGITransport(app=app)
        ) as http:
            assert (await http.get("/health/ready")).status_code == 503
            assert (await http.post("/miners/1/v1/dispatch", json={})).status_code == 503
            monitor.observed(hosted_721.pinned_state(state))
            challenge = make_challenge(ScenarioSettings(seed=21)).issued(int(time.time()))
            for uid in (1, 2):
                path = f"/miners/{uid}"
                ready = (await http.get(path + "/health/ready")).json()
                assert ready["hotkey"] == request["sessions"][uid]
                assert ready["strategy"] == hosted_721.STRATEGIES[uid]
                assert (await http.post(path + "/v1/dispatch", json={})).status_code == 401
                for who, expected in ((owners[1], False), (wallets[0], True), (wallets[0], False)):
                    dispatch, _, error = await query(http, who, path, ready["hotkey"], challenge)
                    assert (dispatch is not None) == expected
                    assert (error is None) == expected
            report = await worker.evaluate(
                state, request, cert, wallets, solvers, None, ScenarioSettings(seed=28)
            )
            status.record(report)
            page = await http.get(
                "/v1/live", headers={"Origin": "https://gridflex-protocol.onrender.com"}
            )
            assert page.headers["access-control-allow-origin"] == "*"
            assert page.headers["cache-control"] == "no-store"
            assert page.json()["last_round"]["verified_replies"] == 2
            assert (await http.get("/health/ready")).status_code == 200
            for uid in (1, 2):
                assert (await http.get(f"/miners/{uid}")).json()["result"]["uid"] == uid
            for path in ("/miners/0", "/miners/1/docs", "/last.json", "/sessions.json", "/openapi.json"):
                assert (await http.get(path)).status_code == 404
            for secret in [
                deployment,
                *cert["signatures"].values(),
                *json.loads((folder / "sessions.json").read_text())["seeds"],
            ]:
                assert secret not in page.text
            monitor.authorized_until = time.time() - 1
            assert (await http.get("/v1/live")).json()["status"] == "paused"
            assert (await http.post("/miners/2/v1/dispatch", json={})).status_code == 503
            monitor.pause()
            assert (await http.get("/health/ready")).status_code == 503

    asyncio.run(run())
