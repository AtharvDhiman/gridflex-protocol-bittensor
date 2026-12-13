"""Read transaction and weight evidence from the selected Bittensor chain."""

import argparse
import asyncio
import json
from pathlib import Path

from gridflex.chain import client_for, save_json, snapshot


async def verify(args):
    proof = json.loads(args.proof.read_text(encoding="utf-8"))
    submission = proof.get("submission", proof)
    mode = submission["mode"]
    netuid = submission["netuid"]
    extrinsic = submission["extrinsic_id"]
    block_number, index = map(int, extrinsic.split("-"))
    async with client_for(mode, args.rpc) as chain:
        pinned = await chain.block_info(block_number)
        state = await snapshot(chain, mode, netuid)
        finalized = await chain.finalized_block()
        event = pinned.extrinsics[index] if pinned and index < len(pinned.extrinsics) else None
        receipt_matches = bool(pinned and pinned.hash == submission["block_hash"] and event is not None)
        validator = next((x for x in state["participants"] if x["hotkey"] == submission["hotkey"]), None)
        row = next(
            (dict(x["weights"]) for x in state["weights"] if validator and x["uid"] == validator["uid"]),
            {},
        )
    proposed = {int(uid): value for uid, value in submission["proposed_weights"].items()}
    total = sum(proposed.values())
    expected = {uid: value / total for uid, value in proposed.items()}
    delta = (
        max((abs(row[uid] - value) for uid, value in expected.items()), default=None)
        if row.keys() == expected.keys()
        else None
    )
    report = {
        "mode": mode,
        "netuid": netuid,
        "validator_uid": validator["uid"] if validator else None,
        "block": state["block"],
        "finalized_block": finalized,
        "extrinsic_id": extrinsic,
        "receipt_block_hash": pinned.hash if pinned else None,
        "receipt_matches": receipt_matches,
        "observed_normalized_weights": row,
        "proposal_max_absolute_delta": delta,
        "verified": receipt_matches
        and finalized >= block_number
        and delta is not None
        and delta <= 0.0001,
    }
    if args.output:
        save_json(args.output, report)
    print(json.dumps(report, indent=2))
    return report["verified"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("proof", type=Path)
    cli.add_argument("--rpc")
    cli.add_argument("--output")
    raise SystemExit(0 if asyncio.run(verify(cli.parse_args())) else 1)
