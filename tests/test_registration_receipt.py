import asyncio
from types import SimpleNamespace

import pytest

from scripts.verify_testnet_registration import verify


def mock_chain():
    transaction = {
        "address": "owner",
        "extrinsic_hash": "0x" + "a" * 64,
        "call": {
            "call_module": "SubtensorModule",
            "call_function": "register_network",
            "call_args": [{"name": "hotkey", "value": "validator"}],
        },
    }
    success = {
        "phase": "ApplyExtrinsic",
        "extrinsic_idx": 1,
        "module_id": "System",
        "event_id": "ExtrinsicSuccess",
    }
    created = dict(success, module_id="SubtensorModule", event_id="NetworkAdded", attributes=[17, 0])
    block_hash = "0x" + "b" * 64
    fields = {
        "Events": [created, success],
        "SubnetOwner": "owner",
        "SubnetOwnerHotkey": "validator",
        "NetworkRegisteredAt": 40,
        "SubnetLocked": 123,
    }

    async def block_info(n):
        return SimpleNamespace(number=n, hash=block_hash, extrinsics=[{}, transaction], timestamp=None)

    async def query(item, *args, block):
        if block == 44 and item[1] == "SubnetOwner":
            return fixture.current_owner
        return fields[item[1]]

    async def finalized():
        return fixture.height

    fixture = SimpleNamespace(
        network="test",
        endpoint="test fixture",
        height=44,
        finalized_block=finalized,
        current_owner="owner",
        block_info=block_info,
        query=query,
    )
    return fixture, transaction, created, success, block_hash


def test_registration_needs_both_finalized_receipt_and_current_ownership():
    chain, _, _, _, block_hash = mock_chain()
    report = asyncio.run(verify(chain, "40-0001", block_hash, 17, "owner", "validator"))
    assert report["registration_verified"] and report["registration_cost_rao"] == 123
    chain.current_owner = "different"
    with pytest.raises(ValueError, match="SubnetOwner mismatch"):
        asyncio.run(verify(chain, "40-0001", block_hash, 17, "owner", "validator"))


@pytest.mark.parametrize("fault", ["signer", "event", "netuid", "execution", "finality", "network"])
def test_bad_registration_evidence_fails_closed(fault):
    chain, tx, created, success, block_hash = mock_chain()
    if fault == "signer":
        tx["address"] = "other"
    elif fault == "event":
        created["extrinsic_idx"] = 2
    elif fault == "netuid":
        created["attributes"] = {"netuid": 19}
    elif fault == "execution":
        success["event_id"] = "ExtrinsicFailed"
    elif fault == "finality":
        chain.height = 39
    elif fault == "network":
        chain.network = "local"
    with pytest.raises(ValueError):
        asyncio.run(verify(chain, "40-0001", block_hash, 17, "owner", "validator"))
