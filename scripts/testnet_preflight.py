"""Read-only readiness check against the official Bittensor testnet."""

import argparse
import asyncio
import json
from types import SimpleNamespace

from gridflex.chain import client_for, require_network, save_json, snapshot, validate_netuid


def registration_window(height, last, interval):
    if any(type(n) is not int or n < 0 for n in (height, last, interval)) or last > height:
        raise ValueError("Invalid network registration schedule")
    earliest = last + interval if last else 0
    return {
        "observed_block": height,
        "last_network_registration": last,
        "network_rate_limit": interval,
        "earliest_block": earliest,
        "blocks_remaining": max(0, earliest - height),
        "rate_limit_satisfied": height >= earliest,
    }


async def read_registration_window(chain, height):
    last = await chain.query(
        ("SubtensorModule", "LastRateLimitedBlock"), ["NetworkLastRegistered"], block=height
    )
    interval = await chain.query(("SubtensorModule", "NetworkRateLimit"), block=height)
    return registration_window(height, last, interval)


def funding_summary(cost, balance, fee, reserve, blocks):
    """Compare integer RAO, keeping the existential deposit separate from the fee."""
    if fee is None:
        raise ValueError("The chain did not return a registration fee estimate")
    if any(type(value) is not int or value < 0 for value in (cost, balance, fee, reserve)):
        raise ValueError("Funding estimates require nonnegative integer RAO")
    total = cost + fee + reserve
    return {
        "create_cost_rao": cost,
        "estimated_fee_rao": fee,
        "existential_deposit_rao": reserve,
        "target_balance_rao": total,
        "free_balance_rao": balance,
        "shortfall_rao": max(total - balance, 0),
        "covers_estimate": balance >= total,
        "sdk_blocks": [str(reason) for reason in blocks],
    }


async def quote_registration(chain, cold_address, hot_address, cost, balance):
    import bittensor as bt
    from bittensor.sp_core import Keypair

    # Use only public keys. The CLI may ask for passwords even for dry runs.
    cold = Keypair(ss58_address=cold_address)
    hot = Keypair(ss58_address=hot_address)
    if hot.ss58_address == cold.ss58_address:
        raise ValueError("Choose a separate owner hotkey")
    public = SimpleNamespace(coldkeypub=cold, coldkey=cold, hotkeypub=hot, hotkey=hot)
    preview = await chain.preflight(bt.RegisterSubnet(hotkey_ss58=hot.ss58_address), public)
    reserve = await chain.balances.existential_deposit()
    fee = preview.estimated_fee
    return funding_summary(
        cost.rao, balance.rao, fee.rao if fee is not None else None, reserve.rao, preview.blocks
    )


async def run(args):
    import bittensor as bt

    if args.owner_hotkey and not args.coldkey_address:
        raise ValueError("--owner-hotkey needs --coldkey-address")
    async with asyncio.timeout(45), client_for("public-testnet") as chain:
        require_network(chain, "public-testnet")
        finalized = await chain.finalized_block()
        cost = await chain.subnets.subnet_registration_cost(block=finalized)
        evidence = {
            "mode": "public-testnet",
            "sdk": bt.__version__,
            "network": chain.network,
            "endpoint": chain.endpoint,
            "block": await chain.block(),
            "finalized_block": finalized,
            "create_cost": str(cost),
            "registration_window": await read_registration_window(chain, finalized),
        }
        if args.netuid is not None:
            evidence["metagraph"] = await snapshot(chain, "public-testnet", validate_netuid(args.netuid))
        if args.coldkey_address:
            balance = await chain.balances.get(args.coldkey_address, block=finalized)
            evidence["balance"] = str(balance)
            if args.owner_hotkey:
                evidence["registration_estimate"] = await quote_registration(
                    chain, args.coldkey_address, args.owner_hotkey, cost, balance
                )
        if args.output:
            save_json(args.output, evidence)
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netuid", type=int)
    parser.add_argument("--coldkey-address")
    parser.add_argument("--owner-hotkey", help="Public sr25519 SS58 address for the new subnet")
    parser.add_argument("--output")
    asyncio.run(run(parser.parse_args()))
