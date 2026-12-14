"""Measure signed loopback traffic with 10, 25, 50 and 100 simulated peers."""

import argparse
import asyncio
import json
import time
from statistics import median, quantiles

import httpx

from gridflex.chain import save_json
from gridflex.energy import check
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import miner_service, query
from scripts.signed_http_smoke import dev_wallet


async def size_sample(count, concurrency):
    validator = dev_wallet("//Alice//MeasureValidator")
    permitted = {validator.hotkey.ss58_address}
    challenge = make_challenge(ScenarioSettings(seed=23), "load").issued(int(time.time()))
    transports = []
    for index in range(count):
        wallet = dev_wallet(f"//Alice//MeasureMiner{index}")
        app = miner_service(wallet, "GridAlpha", permitted)
        transports.append((wallet.hotkey.ss58_address, httpx.ASGITransport(app=app)))
    semaphore = asyncio.Semaphore(concurrency)

    async def sample(peer):
        hotkey, transport = peer
        async with semaphore, httpx.AsyncClient(transport=transport) as http:
            response, latency, error = await query(http, validator, "http://local", hotkey, challenge)
            verified = bool(response and check(challenge, response).valid)
            return latency, verified, error

    before = time.perf_counter()
    rows = await asyncio.gather(*(sample(peer) for peer in transports))
    duration = time.perf_counter() - before
    latencies = [row[0] for row in rows]
    return {
        "peers": count,
        "verified": sum(row[1] for row in rows),
        "median_ms": median(latencies),
        "p95_ms": quantiles(latencies, n=20, method="inclusive")[-1],
        "wall_seconds": duration,
        "errors": [row[2] for row in rows if row[2]],
    }


async def measure(concurrency):
    return {
        "provenance": "in-process-signed-asgi-simulation",
        "concurrency": concurrency,
        "strategy": "GridAlpha",
        "samples": [await size_sample(size, concurrency) for size in (10, 25, 50, 100)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concurrency", type=int, default=8, choices=range(1, 33))
    parser.add_argument("--output", default=".runtime/subnet-scale.json")
    args = parser.parse_args()
    report = asyncio.run(measure(args.concurrency))
    save_json(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
