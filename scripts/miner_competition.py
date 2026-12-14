"""Run three independent signed miner processes in an explicitly off-chain simulation."""

import argparse
import asyncio
import json
import multiprocessing
import time
from pathlib import Path

import httpx
import uvicorn

from gridflex.energy import check
from gridflex.incentives import WeightBook, evaluate, fingerprint
from gridflex.optimization import baseline
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import miner_service, query
from scripts.signed_http_smoke import dev_wallet

STRATEGIES = ("GridAlpha", "LinearDispatch", "PowerX")


def serve(index, port, validator):
    wallet = dev_wallet(f"//Alice//OffchainMiner{index}")
    app = miner_service(wallet, STRATEGIES[index], {validator})
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


async def compete(base_port):
    validator = dev_wallet("//Alice//OffchainValidator")
    context = multiprocessing.get_context("spawn")
    processes = [
        context.Process(target=serve, args=(index, base_port + index, validator.hotkey.ss58_address))
        for index in range(len(STRATEGIES))
    ]
    try:
        for process in processes:
            process.start()
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:

            async def wait_for_miner(index, process):
                origin = f"http://127.0.0.1:{base_port + index}"
                expected_hotkey = dev_wallet(f"//Alice//OffchainMiner{index}").hotkey.ss58_address
                async with asyncio.timeout(20):
                    while process.is_alive():
                        try:
                            response = await client.get(origin + "/health/live")
                            data = response.json()
                            if response.is_success and data["hotkey"] == expected_hotkey:
                                return origin, expected_hotkey
                        except (httpx.HTTPError, ValueError):
                            pass
                        await asyncio.sleep(0.15)
                raise RuntimeError(f"Miner process {index} exited")

            peers = await asyncio.gather(
                *(wait_for_miner(index, process) for index, process in enumerate(processes))
            )
            challenge = make_challenge(ScenarioSettings(seed=37), "offchain").issued(int(time.time()))
            reference = check(challenge, baseline(challenge))
            replies = await asyncio.gather(
                *(query(client, validator, origin, hotkey, challenge) for origin, hotkey in peers)
            )
        book, results = WeightBook(), []
        for slot, (dispatch, latency, error) in enumerate(replies):
            if dispatch is None:
                raise RuntimeError(f"{STRATEGIES[slot]} did not return a signed schedule: {error}")
            result = evaluate(challenge, dispatch, reference, latency, [71, 72, 73, 74])
            if not result["report"]["valid"]:
                raise RuntimeError(
                    f"{dispatch.strategy} failed verification: {result['report']['violations']}"
                )
            book.add(slot, 0, result["reward"], fingerprint(dispatch))
            results.append(
                {
                    "slot": slot,
                    "pid": processes[slot].pid,
                    "strategy": dispatch.strategy,
                    "reward": result["reward"],
                    "latency_ms": latency,
                    "metrics": result["report"],
                }
            )
        return {
            "provenance": "offchain-signed-simulation",
            "challenge": challenge.challenge_id,
            "miners": results,
            "proposed_weights_by_slot": book.weights(0),
        }
    finally:
        for process in processes:
            if process.pid is not None:
                process.terminate()
                process.join(5)
                if process.is_alive():
                    process.kill()
                    process.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-port", type=int, default=9140)
    parser.add_argument("--output", type=Path, default=Path(".runtime/miner-competition.json"))
    args = parser.parse_args()
    result = asyncio.run(compete(args.base_port))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    print(
        json.dumps(
            {
                **result,
                "miners": [{k: v for k, v in row.items() if k != "metrics"} for row in result["miners"]],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
