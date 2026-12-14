"""Read-only replay of GridFlex's signed round and its finalized testnet settlement."""

import argparse
import asyncio
import json
from pathlib import Path

from gridflex.chain import client_for, save_json
from gridflex.weight_evidence import verify_weight_evidence
from scripts.verify_gridflex_721 import ROOT, checked
from scripts.verify_signed_round import replay


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


async def readback_keys(chain, block_hash, expected):
    """Generate SCALE comparison anchors once, without shipping an SDK to browsers."""
    import bittensor as bt

    checked(bt.__version__ == "11.3.11", "Review the pinned SDK metadata adapter before upgrading")
    # The SDK query API returns decoded objects. Only its internal metadata
    # codec exposes the corresponding raw storage keys in this release.
    rpc = chain._substrate.raw
    codec = await rpc._runtimes.codec_at(block_hash)
    anchors = {}
    for label, field, params in [
        ("owner", "SubnetOwner", [721]),
        ("validator", "Keys", [721, 0]),
        ("miner1", "Keys", [721, 1]),
        ("miner2", "Keys", [721, 2]),
        ("weights", "Weights", [721, 0]),
    ]:
        entry = codec.storage_entry("SubtensorModule", field)
        key = "0x" + codec.storage_key(entry, params).hex()
        value = await rpc.rpc_request("state_getStorageAt", [key, block_hash])
        decoded = await chain.query(("SubtensorModule", field), params, block_hash=block_hash)
        checked(value and decoded and (field == "Weights" or decoded == expected[label]), label)
        anchors[label] = {"storage_path": key, "value": value}
    return {"genesis_hash": await rpc.get_block_hash(0), "anchors": anchors}


async def collect(chain, report, transcripts):
    deployment = load(ROOT / "deployment-721.json")
    registration = load(ROOT / "registration-721.json")
    validator = registration["owner_hotkey"]
    owner = registration["owner"]
    miners = {row["uid"]: row["hotkey"] for row in deployment["miners"]}
    checked(
        report["mode"] == "public-testnet"
        and report["network"] == "test"
        and report["netuid"] == 721
        and report["hotkey"] == validator
        and {r["uid"]: r["hotkey"] for r in report["ranking"]} == miners,
        "Unexpected participants or network",
    )
    signed = replay(report, transcripts)
    proof = await verify_weight_evidence(chain, report["submission"])
    checked(proof["verified"] and proof["status"] == "verified-reveal", proof["status"])
    start, end = proof["receipt_block"], proof["verification_block"]
    checked(
        deployment["balance_block"] <= report["finalized_permit_block"] <= report["block"] <= start < end
        and proof["validator_uid"] == deployment["owner_uid"],
        "Invalid block sequence or validator UID",
    )
    for height in {report["finalized_permit_block"], report["block"], start, end}:
        graph = await chain.subnets.metagraph(721, commitments=False, block=height)
        peers = {n.uid: n for n in graph.neurons}
        signer = peers[proof["validator_uid"]]
        checked(signer.hotkey == validator, "Validator key mismatch")
        if height <= start:
            checked(signer.validator_permit, "Missing validator permit")
        checked(all(peers[uid].hotkey == key for uid, key in miners.items()), "Miner key mismatch")
    index = int(proof["extrinsic_id"].split("-")[1])
    fees = [
        event["attributes"]
        for event in await chain.query(("System", "Events"), block=start)
        if event["phase"] == "ApplyExtrinsic"
        and event["extrinsic_idx"] == index
        and event["module_id"] == "TransactionPayment"
        and event["event_id"] == "TransactionFeePaid"
    ]
    checked(len(fees) == 1 and fees[0]["who"] in {validator, owner}, "Fee evidence unavailable")
    before = (await chain.balances.get(owner, block=start - 1)).rao
    after = (await chain.balances.get(owner, block=start)).rao
    fee = fees[0]["actual_fee"]
    checked(
        before == deployment["balance_after_deployment_rao"] and before - after == fee, "Balance delta"
    )
    return {
        **proof,
        "endpoint": chain.endpoint,
        "commit_time_utc": (await chain.block_info(start)).timestamp.isoformat(),
        "reveal_time_utc": (await chain.block_info(end)).timestamp.isoformat(),
        "round_block": report["block"],
        "permit_verified_at": report["finalized_permit_block"],
        "signed_round": signed,
        "weight_fee_rao": fee,
        "total_fees_rao": deployment["total_fees_rao"] + fee,
        "owner_balance_after_commit_rao": after,
        "readback": await readback_keys(
            chain,
            proof["verification_block_hash"],
            {"owner": owner, "validator": validator, "miner1": miners[1], "miner2": miners[2]},
        ),
        "operator_count": 1,
        "data_source": "Synthetic energy dispatch via temporary HTTPS endpoints",
    }


async def main(args):
    async with asyncio.timeout(135), client_for("public-testnet") as chain:
        proof = await collect(chain, load(args.report), load(args.transcripts))
    if args.output:
        save_json(args.output, proof)
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--report", type=Path, default=ROOT / "round-721.json")
    cli.add_argument("--transcripts", type=Path, default=ROOT / "signatures-721.json")
    cli.add_argument("--output", type=Path)
    asyncio.run(main(cli.parse_args()))
