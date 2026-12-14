import argparse
import asyncio
import json
import math
from pathlib import Path

from gridflex.chain import client_for, save_json, settle, snapshot, validate_netuid, wallet_for


async def run(args):
    import bittensor as bt

    if args.refresh_seconds is not None:
        delay = args.refresh_seconds
        while True:
            try:
                async with asyncio.timeout(45), client_for(args.mode, args.rpc) as chain:
                    record = await snapshot(chain, args.mode, args.netuid)
                    save_json(args.output, record)
                    print(f"Observed {record['mode']} block {record['block']}", flush=True)
                    delay = args.refresh_seconds
            except (bt.BittensorError, OSError, TimeoutError) as error:
                print(f"Refresh delayed: {type(error).__name__}", flush=True)
                delay = min(300, delay * 2)
            await asyncio.sleep(delay)
    async with asyncio.timeout(120), client_for(args.mode, args.rpc) as chain:
        if args.action == "status":
            record = await snapshot(chain, args.mode, args.netuid)
        else:
            data = json.loads(Path(args.weights).read_text(encoding="utf8"))
            weights = {int(uid): float(weight) for uid, weight in data.items()}
            if not weights or any(
                uid < 0 or not math.isfinite(w) or w <= 0 for uid, w in weights.items()
            ):
                raise ValueError("Weights must be finite and positive with nonnegative UIDs")
            record = await settle(
                chain,
                args.mode,
                args.netuid,
                wallet_for(args.wallet, args.hotkey, args.wallet_path),
                weights,
                args.submit,
            )
    if args.output:
        save_json(args.output, record)
    print(json.dumps(record, indent=2, default=str))


def main():
    cli = argparse.ArgumentParser(description="Read the GridFlex metagraph or plan a weight transaction")
    cli.add_argument("action", choices=["status", "weights"])
    cli.add_argument("--mode", choices=["localnet", "public-testnet"], default="localnet")
    cli.add_argument("--netuid", type=int, required=True)
    cli.add_argument("--rpc")
    cli.add_argument("--refresh-seconds", type=int, help="Refresh a status snapshot on disk")
    cli.add_argument("--output")
    cli.add_argument("--weights")
    cli.add_argument("--wallet")
    cli.add_argument("--hotkey")
    cli.add_argument("--wallet-path")
    cli.add_argument("--submit", action="store_true")
    cli.add_argument("--confirm")
    args = cli.parse_args()
    try:
        validate_netuid(args.netuid)
    except ValueError as error:
        cli.error(str(error))
    if args.refresh_seconds is not None and (
        args.action != "status" or not args.output or args.refresh_seconds < 15
    ):
        cli.error("Periodic refresh requires status, --output and an interval of at least 15 seconds")
    if args.action == "weights" and not (args.weights and args.wallet and args.hotkey):
        cli.error("weights requires --weights, --wallet and --hotkey")
    if args.submit and args.confirm != f"{args.mode}:{args.netuid}":
        cli.error("--submit requires exact --confirm MODE:NETUID")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
