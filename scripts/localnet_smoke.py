"""Run a signed miner round on an isolated GridFlex localnet and optionally submit weights."""

import argparse
import asyncio
import json

import uvicorn

from gridflex.chain import client_for, save_json, settle, snapshot
from gridflex.incentives import WeightBook
from gridflex.ledger import RoundLedger
from gridflex.optimization import optimize
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import miner_service
from neurons.validator import round_scores
from scripts.signed_http_smoke import dev_wallet


async def run(args):
    validator = dev_wallet("//Alice//GridFlexValidator")
    identity = validator.hotkey.ss58_address
    settings = ScenarioSettings(seed=21)
    optimize(make_challenge(settings))
    async with client_for("localnet", args.rpc) as chain:
        state = await snapshot(chain, "localnet", args.netuid)
        if not any(p["permit"] and p["hotkey"] == identity for p in state["participants"]):
            raise RuntimeError("The local validator hotkey has no observed validator permit")
        mapping = {}
        servers = []
        for index, (label, strategy) in enumerate([("A", "PowerX"), ("B", "GridAlpha")]):
            miner = dev_wallet(f"//Alice//GridFlexMiner{label}")
            hotkey = miner.hotkey.ss58_address
            participant = next((n for n in state["participants"] if n["hotkey"] == hotkey), None)
            if participant is None:
                raise RuntimeError(f"Development miner {label} is not registered")
            port = 9110 + index
            mapping[participant["uid"]] = f"http://127.0.0.1:{port}"
            app = miner_service(miner, strategy, {identity})
            servers.append(
                uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
            )
        running = [asyncio.create_task(server.serve()) for server in servers]
        try:
            async with asyncio.timeout(8):
                while not all(server.started for server in servers):
                    await asyncio.sleep(0.05)
            book = WeightBook()
            proof = await round_scores(
                chain, "localnet", args.netuid, validator, book, mapping, settings
            )
            if proof["status"] != "evaluated" or len(proof["proposed_weights"]) != len(mapping):
                raise RuntimeError(f"Signed round failed: {proof}")
            if args.submit:
                proof["submission"] = await settle(
                    chain, "localnet", args.netuid, validator, proof["proposed_weights"], True
                )
            if args.ledger:
                proof["history"] = dict(book.history)
                RoundLedger(args.ledger).append(proof)
            save_json(args.output, proof)
            save_json(args.snapshot, await snapshot(chain, "localnet", args.netuid))
            print(
                json.dumps(
                    {
                        key: proof[key]
                        for key in ("mode", "status", "block", "netuid", "proposed_weights")
                    },
                    indent=2,
                )
            )
            if args.submit:
                print(json.dumps(proof["submission"], indent=2, default=str))
        finally:
            for server in servers:
                server.should_exit = True
            await asyncio.gather(*running)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netuid", type=int, required=True)
    parser.add_argument("--rpc")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--confirm")
    parser.add_argument("--output", default=".runtime/local-round.json")
    parser.add_argument("--snapshot", default=".runtime/local-snapshot.json")
    parser.add_argument("--ledger", help="Persist a round for the local dashboard")
    arguments = parser.parse_args()
    if arguments.submit and arguments.confirm != f"localnet:{arguments.netuid}":
        parser.error("--submit requires --confirm localnet:NETUID")
    asyncio.run(run(arguments))
