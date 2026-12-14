"""Verify direct, immediate Bittensor testnet registration against finalized chain data."""

import argparse
import asyncio
import json

from gridflex.chain import client_for, require_network, save_json, validate_netuid
from gridflex.weight_evidence import EXTRINSIC, HASH, signer_of


def event_netuid(value):
    if isinstance(value, dict):
        value = value.get("netuid")
    if isinstance(value, (tuple, list)):
        value = value[0] if value else None
    return value if type(value) is int else None


def check_creation(tx, events, index, netuid, owner, hotkey):
    call = tx.get("call", {})
    args = {arg["name"]: arg["value"] for arg in call.get("call_args", [])}
    if (
        signer_of(tx) != owner
        or call.get("call_module") != "SubtensorModule"
        or call.get("call_function") != "register_network"
        or args.get("hotkey") != hotkey
        or not HASH.fullmatch(tx.get("extrinsic_hash") or "")
    ):
        raise ValueError("Expected a direct registration signed by the owner for this hotkey")
    outcomes = []
    created = []
    for event in events:
        if event.get("phase") != "ApplyExtrinsic" or event.get("extrinsic_idx") != index:
            continue
        module, name = event.get("module_id"), event.get("event_id")
        if module == "System" and name in ("ExtrinsicSuccess", "ExtrinsicFailed"):
            outcomes.append(name)
        if module == "SubtensorModule" and name == "NetworkAdded":
            created.append(event_netuid(event.get("attributes")))
    if outcomes != ["ExtrinsicSuccess"] or created != [netuid]:
        raise ValueError("The indexed transaction lacks a matching immediate NetworkAdded and success")


async def verify(chain, extrinsic_id, block_hash, netuid, owner, hotkey):
    require_network(chain, "public-testnet")
    validate_netuid(netuid)
    match = EXTRINSIC.fullmatch(extrinsic_id)
    if not match or not HASH.fullmatch(block_hash):
        raise ValueError("Expected a block-index receipt and a block hash")
    height, index = map(int, match.groups())
    final = await chain.finalized_block()
    if height > final:
        raise ValueError("Registration block still awaits finality")
    block = await chain.block_info(height)
    if not block or block.number != height or block.hash != block_hash or index >= len(block.extrinsics):
        raise ValueError("Receipt and canonical block do not match")
    tx = block.extrinsics[index]
    events = await chain.query(("System", "Events"), block=height)
    check_creation(tx, events, index, netuid, owner, hotkey)
    for at in sorted({height, final}):
        for field, expected in (
            ("SubnetOwner", owner),
            ("SubnetOwnerHotkey", hotkey),
            ("NetworkRegisteredAt", height),
        ):
            actual = await chain.query(("SubtensorModule", field), [netuid], block=at)
            if actual != expected:
                raise ValueError(f"{field} mismatch at block {at}")
    price = await chain.query(("SubtensorModule", "SubnetLocked"), [netuid], block=height)
    return {
        "mode": "public-testnet",
        "network": chain.network,
        "endpoint": chain.endpoint,
        "netuid": netuid,
        "registration_verified": True,
        "extrinsic_id": extrinsic_id,
        "extrinsic_hash": tx["extrinsic_hash"],
        "block_hash": block.hash,
        "registered_at_block": height,
        "timestamp_utc": block.timestamp.isoformat() if block.timestamp else None,
        "finalized_block": final,
        "registration_cost_rao": price,
        "owner": owner,
        "owner_hotkey": hotkey,
        "call": "SubtensorModule.register_network",
        "event": "SubtensorModule.NetworkAdded",
    }


async def main(args):
    async with asyncio.timeout(60), client_for("public-testnet") as chain:
        result = await verify(
            chain, args.extrinsic_id, args.block_hash, args.netuid, args.owner, args.hotkey
        )
        if args.output:
            save_json(args.output, result)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extrinsic-id", required=True)
    parser.add_argument("--block-hash", required=True)
    parser.add_argument("--netuid", required=True, type=int)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--hotkey", required=True)
    parser.add_argument("--output")
    asyncio.run(main(parser.parse_args()))
