import asyncio
import hashlib
import sys
from types import SimpleNamespace

import pytest

from gridflex.ledger import RoundLedger
from gridflex.chain import settle
from gridflex.weight_evidence import verify_weight_evidence
from scripts.subnet_lifecycle import command

BLOCK_HASH = "0x" + "a" * 64


def fixture(action="set_mechanism_weights", signer="validator", phase_index=1):
    async def recorded(value, **kwargs):
        return value

    proof = {
        "mode": "localnet",
        "network": "local",
        "uid": 0,
        "netuid": 2,
        "extrinsic_id": "100-0001",
        "block_hash": BLOCK_HASH,
        "hotkey": "validator",
        "commit_reveal": action.startswith("commit"),
        "proposed_weights": {"1": 0.4, "2": 0.6},
    }
    block = SimpleNamespace(
        number=100,
        hash=BLOCK_HASH,
        extrinsics=[
            {},
            {
                "address": signer,
                "extrinsic_hash": "0x" + "b" * 64,
                "call": {
                    "call_module": "SubtensorModule",
                    "call_function": action,
                    "call_args": [
                        {"name": key, "value": value}
                        for key, value in {
                            "netuid": 2,
                            "mecid": 0,
                            "dests": [1, 2],
                            "weights": [200, 300],
                            "reveal_round": 7,
                        }.items()
                    ],
                },
            },
        ],
    )
    event = {
        "phase": "ApplyExtrinsic",
        "extrinsic_idx": phase_index,
        "module_id": "System",
        "event_id": "ExtrinsicSuccess",
    }
    graph = SimpleNamespace(neurons=[SimpleNamespace(uid=0, hotkey="validator", validator_permit=True)])
    return proof, SimpleNamespace(
        network="local",
        finalized_block=lambda: recorded(105),
        block_info=lambda number: recorded(block),
        query=lambda *args, **kw: recorded([event]),
        subnets=SimpleNamespace(metagraph=lambda *args, **kw: recorded(graph)),
        weights=SimpleNamespace(weights=lambda *args, **kw: recorded({0: {1: 0.4, 2: 0.6}})),
    )


@pytest.mark.parametrize(
    ("action", "signer", "event", "status"),
    [
        ("set_mechanism_weights", "validator", 1, "verified"),
        ("set_weights", "wrong", 1, "signer-mismatch"),
        ("serve_axon", "validator", 1, "call-mismatch"),
        ("set_weights", "validator", 0, "execution-unverified"),
        ("commit_timelocked_mechanism_weights", "validator", 1, "commit-finalized-reveal-unverified"),
    ],
)
def test_independent_receipt_checks(action, signer, event, status):
    proof, chain = fixture(action, signer, event)
    report = asyncio.run(verify_weight_evidence(chain, proof))
    assert report["status"] == status
    assert report["verified"] == (status == "verified")


def test_finality_and_historical_divergence():
    proof, chain = fixture()

    async def finalized():
        return 99

    chain.finalized_block = finalized
    assert asyncio.run(verify_weight_evidence(chain, proof))["status"] == "pending-finality"

    proof, chain = fixture()

    async def divergent(netuid, *, block):
        assert block == 100
        return {0: {1: 0.5, 2: 0.5}}

    chain.weights.weights = divergent
    report = asyncio.run(verify_weight_evidence(chain, proof))
    assert report["receipt_matches"] and not report["verified"]


@pytest.mark.parametrize(
    "event,valid", [("NewAccount", True), ("ExtrinsicFailed", False), ("ExtrinsicSuccess", False)]
)
def test_execution_event_is_unique_even_for_first_hotkey_use(event, valid):
    proof, chain = fixture()
    success = asyncio.run(chain.query())[0]

    async def events(*args, **kw):
        return [{**success, "event_id": event}, success]

    chain.query = events
    assert asyncio.run(verify_weight_evidence(chain, proof))["verified"] is valid


def test_lifecycle_dry_run_and_confirmation():
    args = SimpleNamespace(
        operation="activate",
        mode="public-testnet",
        netuid=2,
        apply=False,
        wallet="gridflex",
        hotkey="validator",
        wallet_path=None,
        confirm=None,
    )
    assert command(args)[-1] == "--dry-run"
    args.apply = True
    with pytest.raises(ValueError, match="confirm"):
        command(args)
    args.confirm = "public-testnet:activate:2"
    assert "--dry-run" not in command(args)


def test_pending_submit_prevents_duplicate_after_restart(tmp_path):
    path = tmp_path / "proof.db"
    ledger = RoundLedger(path)
    round_one = {
        "mode": "localnet",
        "netuid": 2,
        "hotkey": "validator",
        "block": 1,
        "observed_at": 1,
        "challenge": {"challenge_id": "one"},
        "proposed_weights": {2: 1},
    }
    assert ledger.append(round_one)
    assert ledger.reserve_submission(round_one)
    restarted = RoundLedger(path)
    next_round = {**round_one, "block": 2, "challenge": {"challenge_id": "two"}}
    assert restarted.append(next_round)
    assert not restarted.reserve_submission(next_round)
    restarted.update_submission("one", {"status": "submitted"})
    assert restarted.reserve_submission(next_round)


@pytest.mark.parametrize(
    ("case", "status"),
    [
        ("exact", "verified-reveal"),
        ("quantized", "verified-reveal"),
        ("pending", "commit-finalized-pending-reveal"),
        ("wrong-digest", "commit-event-mismatch"),
        ("different-ciphertext", "commit-queue-mismatch"),
        ("two-candidates", "ambiguous-reveal"),
        ("missing-event", "reveal-events-unverified"),
        ("later-write", "reveal-events-unverified"),
        ("different-signer", "reveal-events-unverified"),
        ("wrong-epoch", "reveal-epoch-mismatch"),
        ("reassigned", "reveal-identity-mismatch"),
        ("wrong-values", "weight-mismatch"),
    ],
)
def test_timelock_reveal_proof(case, status):
    proof, chain = fixture("commit_timelocked_mechanism_weights")
    block = asyncio.run(chain.block_info(100))
    block.extrinsics[1]["call"]["call_args"].append({"name": "commit", "value": "0x01"})
    success = asyncio.run(chain.query())[0]
    digest = "0x" + hashlib.blake2b(b"\x01", digest_size=32).hexdigest()
    committed = {
        **success,
        "module_id": "SubtensorModule",
        "event_id": "TimelockedWeightsCommitted",
        "attributes": ("validator", 2, BLOCK_HASH if case == "wrong-digest" else digest, 7),
    }
    update = {
        "module_id": "SubtensorModule",
        "event_id": "WeightsSet",
        "attributes": (2, 0),
        "phase": "Initialization",
        "extrinsic_idx": None,
    }
    reveal = {
        **update,
        "event_id": "TimelockedWeightsRevealed",
        "attributes": (2, "other" if case == "different-signer" else "validator"),
    }
    entry = {
        "hotkey": "validator",
        "commit_block": 100,
        "reveal_round": 7,
        "ciphertext": "0x02" if case == "different-ciphertext" else "0x01",
    }

    async def block_info(height):
        assert height in (100, 104)
        return block if height == 100 else SimpleNamespace(number=height, hash="0x" + "c" * 64)

    async def query(key, args=None, *, block):
        if block == 100:
            return [success, committed]
        assert block == 104
        if key == ("System", "Events"):
            if case == "missing-event":
                return [update]
            if case == "later-write":
                return [update, reveal, {**update, "phase": "ApplyExtrinsic"}]
            return [update, reveal]
        return {
            "SubnetEpochIndex": 101 if case == "wrong-epoch" else 12,
            "RevealPeriodEpochs": 1,
            "Uids": 1 if case == "reassigned" else 0,
        }[key[1]]

    async def queue(netuid, *, block):
        assert netuid == 2 and 100 <= block <= 105
        if block >= 104 and case != "pending":
            return {}
        extra = [{**entry, "commit_block": 102}] if case == "two-candidates" and block >= 102 else []
        return {11: [entry, {**entry, "hotkey": "other"}, *extra]}

    async def weights(netuid, *, block):
        assert block == 104
        w = {"wrong-values": 0.39, "quantized": 0.400008}.get(case, 0.4)
        return {0: {1: w, 2: 1 - w}}

    chain.block_info, chain.query = block_info, query
    chain.weights = SimpleNamespace(timelocked_weight_commits=queue, weights=weights)
    report = asyncio.run(verify_weight_evidence(chain, proof))
    assert report["status"] == status
    assert report["verified"] == (status == "verified-reveal")
    if report["verified"]:
        assert report["verification_block"] == 104 and report["receipt_block"] == 100


@pytest.mark.parametrize("scenario", ["ok", "warning", "fee", "bad-signer", "no-estimate", "duplicate"])
def test_weight_policy_and_no_automatic_retry(monkeypatch, scenario):
    client = SimpleNamespace(network="test")
    wallet = SimpleNamespace(hotkey=SimpleNamespace(ss58_address="validator"))
    sdk = SimpleNamespace(CommitWeights=lambda netuid, **kw: kw, Policy=SimpleNamespace)
    monkeypatch.setitem(sys.modules, "bittensor", sdk)
    calls = []

    async def snapshot(*args):
        return dict(
            block=90,
            commit_reveal=True,
            network="test",
            weights=[],
            participants=[
                dict(uid=0, hotkey="validator", permit=True),
                dict(uid=1, hotkey="miner", permit=False),
            ],
        )

    async def query(*args, **kwargs):
        return 0

    async def plan(intent, wallet):
        return SimpleNamespace(
            ok=True,
            signer_address="other" if scenario == "bad-signer" else "validator",
            warnings=["clip"] if scenario == "warning" else [],
            fee=None if scenario == "no-estimate" else SimpleNamespace(rao=int(scenario == "fee")),
            extras={"reveal_round": 90},
        )

    def reserve():
        calls.append("reserve")
        return scenario != "duplicate"

    async def execute(intent, wallet, *, retries, wait_for_finalization, policy):
        calls.append("execute")
        assert retries == 0 and wait_for_finalization and policy.allowed_netuids == [2]
        assert policy.max_spend_tao == 0 and policy.max_fee_tao.rao == 0
        return SimpleNamespace(
            success=True, message="ok", block_hash=BLOCK_HASH, extrinsic_id="100-0001", data={}
        )

    client.query, client.plan, client.execute = query, plan, execute
    monkeypatch.setattr("gridflex.chain.snapshot", snapshot)
    result = asyncio.run(
        settle(
            client,
            "public-testnet",
            2,
            wallet,
            {1: 1},
            True,
            expected_hotkeys={1: "miner"},
            reserve=reserve,
            max_fee_rao=0,
        )
    )
    if scenario == "ok":
        assert result["verification"] == "pending-reveal" and calls == ["reserve", "execute"]
    elif scenario == "duplicate":
        assert result["status"] == "blocked-pending-reconciliation" and calls == ["reserve"]
    else:
        assert result["status"] == "blocked-preflight" and calls == []
