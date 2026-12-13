"""Read-only readiness check against the official Bittensor testnet."""

import argparse
import asyncio
import json

from gridflex.chain import client_for, save_json, snapshot


async def run(args):
    import bittensor as bt

    async with client_for("public-testnet") as chain:
        cost = await chain.subnets.subnet_registration_cost()
        evidence = {
            "mode": "public-testnet",
            "sdk": bt.__version__,
            "network": chain.network,
            "endpoint": chain.endpoint,
            "block": await chain.block(),
            "create_cost": str(cost),
        }
        if args.netuid is not None:
            evidence["metagraph"] = await snapshot(chain, "public-testnet", args.netuid)
        if args.coldkey_address:
            evidence["balance"] = str(await chain.balances.get(args.coldkey_address))
        if args.output:
            save_json(args.output, evidence)
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netuid", type=int)
    parser.add_argument("--coldkey-address")
    parser.add_argument("--output")
    asyncio.run(run(parser.parse_args()))
