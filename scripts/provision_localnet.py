"""Provision throwaway GridFlex identities on an isolated Subtensor development chain."""

import argparse
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from gridflex.chain import client_for, save_json
from scripts.signed_http_smoke import dev_wallet


async def provision(args):
    import bittensor as bt

    alice = dev_wallet("//Alice")
    validator = dev_wallet("//Alice//GridFlexValidator")
    owner = alice.hotkey.ss58_address
    async with client_for("localnet", args.rpc) as chain:
        if chain.network != "local" or await chain.query(("Sudo", "Key")) != owner:
            raise ValueError(
                "Expected an isolated local development chain with the standard genesis sudo key"
            )
        if not args.apply:
            print(await chain.plan(bt.RegisterSubnet(validator.hotkey.ss58_address), alice))
            return
        target = Path(args.output)
        state = json.loads(target.read_text(encoding="utf8")) if target.exists() else {}

        async def execute(intent, wallet=alice, **kwargs):
            result = await chain.execute(intent, wallet, wait_for_finalization=False, **kwargs)
            if not result.success:
                raise RuntimeError(result.message)
            return {
                "extrinsic_id": result.extrinsic_id,
                "block_hash": result.block_hash,
                "data": result.data,
            }

        def save(key, value):
            state[key] = value
            save_json(target, state)

        if "registration" not in state:
            save("registration", await execute(bt.RegisterSubnet(validator.hotkey.ss58_address)))
        netuid = state["registration"]["data"]["netuid"]
        graph = await chain.subnets.metagraph(netuid, commitments=False)
        if graph is None or graph.owner_hotkey != validator.hotkey.ss58_address:
            raise ValueError("Saved NetUID does not identify this local GridFlex subnet")
        if "activation" not in state:
            save("activation", await execute(bt.StartCall(netuid)))
        for name, value in [
            ("network_pow_registration_allowed", True),
            ("commit_reveal_weights_enabled", False),
        ]:
            if name not in state:
                save(name, await execute(bt.SetHyperparameter(netuid, name, value)))
        for tag in ("A", "B"):
            key = dev_wallet(f"//Alice//GridFlexMiner{tag}").hotkey
            wallet = SimpleNamespace(hotkey=key, coldkey=alice.hotkey, coldkeypub=alice.hotkey)
            hotkey = key.ss58_address
            observed = await chain.subnets.metagraph(netuid, commitments=False)
            if not any(node.hotkey == hotkey for node in observed.neurons):
                proof = await chain.mine_pow_registration(
                    netuid, hotkey, owner, workers=3, max_seconds=45, backend="cpu"
                )
                save("miner-" + tag, await execute(proof, wallet))
                await chain.wait_for_block(await chain.block() + 1)
        hotkey = validator.hotkey.ss58_address
        if "validator-stake" not in state:
            save(
                "validator-stake",
                await execute(bt.AddStake(hotkey, netuid, bt.tao(2500), False), shielded=False),
            )
        if "validator-funds" not in state:
            save(
                "validator-funds",
                await execute(bt.Transfer(dest_ss58=hotkey, amount_tao=bt.tao(2)), shielded=False),
            )
        if "epoch" not in state:
            result = await chain.submit_call(
                bt.calls.SubtensorModule.trigger_epoch(netuid), alice, wait_for_finalization=False
            )
            if not result.success:
                raise RuntimeError(result.message)
            save("epoch", {"extrinsic_id": result.extrinsic_id, "block_hash": result.block_hash})
        print(
            f"Localnet subnet {netuid} provisioned. Wait for the scheduled epoch and observe the validator permit."
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rpc")
    cli.add_argument("--output", default=".runtime/local-provision.json")
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--confirm")
    args = cli.parse_args()
    if args.apply and args.confirm != "localnet":
        cli.error("--apply requires --confirm localnet")
    asyncio.run(provision(args))
