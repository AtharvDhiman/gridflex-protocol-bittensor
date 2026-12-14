"""Read-only readiness check against the official Bittensor testnet."""

import argparse
import asyncio
import json

from gridflex.chain import client_for, require_network, save_json, snapshot, validate_netuid


async def run(args):
    import bittensor as bt

    async with asyncio.timeout(45), client_for("public-testnet") as chain:
        require_network(chain, "public-testnet")
        cost = await chain.subnets.subnet_registration_cost()
        evidence = {
            "mode": "public-testnet",
            "sdk": bt.__version__,
            "network": chain.network,
            "endpoint": chain.endpoint,
            "block": await chain.block(),
            "finalized_block": await chain.finalized_block(),
            "create_cost": str(cost),
        }
        if args.netuid is not None:
            evidence["metagraph"] = await snapshot(chain, "public-testnet", validate_netuid(args.netuid))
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
