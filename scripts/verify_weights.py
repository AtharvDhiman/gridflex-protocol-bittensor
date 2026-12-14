"""Read finalized transaction and historical weight evidence without writing to the chain."""

import argparse
import asyncio
import json
from pathlib import Path

from gridflex.chain import client_for, save_json
from gridflex.weight_evidence import verify_weight_evidence


async def verify(args):
    import bittensor as bt

    proof = json.loads(args.proof.read_text(encoding="utf-8"))
    submission = proof.get("submission", proof)
    mode = submission["mode"]
    try:
        async with asyncio.timeout(45), client_for(mode, args.rpc) as chain:
            report = await verify_weight_evidence(chain, submission)
    except (bt.BittensorError, OSError, TimeoutError) as error:
        report = {
            "mode": mode,
            "netuid": submission["netuid"],
            "extrinsic_id": submission["extrinsic_id"],
            "verified": False,
            "status": "historical-read-unavailable",
            "reason": type(error).__name__,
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
