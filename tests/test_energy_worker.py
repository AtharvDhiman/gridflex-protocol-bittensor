import asyncio
import json
import os
import time

import pytest

from gridflex.round_delegation import issue
from gridflex.scenarios import ScenarioSettings
from scripts import energy_worker as worker
from scripts import hosted_721


pytestmark = pytest.mark.skipif(os.name == "nt", reason="Linux private volume semantics")


def test_delegated_solver_pair(tmp_path, monkeypatch):
    pytest.importorskip("bittensor")
    from scripts.signed_http_smoke import dev_wallet

    monkeypatch.delenv("GRIDFLEX_AUTHORIZATION", raising=False)
    owners = {uid: dev_wallet(f"//Alice//Energy{uid}") for uid in (0, 1, 2)}
    registered = {uid: w.hotkey.ss58_address for uid, w in owners.items()}
    monkeypatch.setattr(hosted_721, "IDENTITIES", registered)
    monkeypatch.setattr(worker, "IDENTITIES", registered)
    root = tmp_path / "private"
    deployment, wallets = worker.session_wallets(root)
    public = worker.public_request(deployment, wallets)
    assert public == worker.public_request(*worker.session_wallets(root))
    certificate = issue(owners, registered, public["sessions"], deployment)
    apps = worker.make_solvers(wallets)
    settings = ScenarioSettings(seed=21)
    state = {
        "mode": "public-testnet",
        "network": "test",
        "netuid": 721,
        "block": 1234,
        "snapshot_at": time.time(),
        "participants": [
            {"uid": uid, "permit": uid == 0, "hotkey": addr} for uid, addr in registered.items()
        ],
    }

    async def check():
        args = (state, public, certificate, wallets, apps)
        record = await worker.evaluate(*args, None, settings)
        assert record["network"] == "offchain" and record["mode"] == "offchain-delegated"
        assert "submission" not in record
        assert worker.signed_pair(record, public["sessions"])
        assert not worker.signed_pair(record, registered)
        assert record["observation"]["registered"] == registered
        assert worker.summary(record)["verified_replies"] == 2
        assert all(row["report"]["valid"] for row in record["ranking"])
        previous = json.loads(json.dumps(record))
        assert await worker.evaluate(*args, previous, settings) is None
        state["block"] += 1
        next_report = await worker.evaluate(*args, previous, settings)
        assert all(len(scores) == 2 for scores in next_report["history"].values())
        state["participants"][0]["permit"] = False
        with pytest.raises(ValueError):
            await worker.evaluate(*args, None, settings)
        state["participants"][0]["permit"] = True
        certificate["scope"] = "anything-else"
        with pytest.raises(ValueError):
            await worker.evaluate(*args, None, settings)

    asyncio.run(check())
    monkeypatch.setenv("GRIDFLEX_AUTHORIZATION", "bound")
    with pytest.raises(RuntimeError):
        worker.session_wallets(tmp_path / "missing")
    (root / "sessions.json").chmod(0o644)
    with pytest.raises(RuntimeError):
        worker.session_wallets(root)
