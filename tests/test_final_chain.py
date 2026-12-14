import asyncio
from types import SimpleNamespace

import pytest

from gridflex.ledger import RoundLedger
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
