"""Measure the signed ASGI data path and soak persistent miner services in one event loop."""

import argparse
import asyncio
import json
import time
from collections import Counter
from contextlib import AsyncExitStack
from datetime import datetime, timezone
from statistics import mean, median, quantiles

import httpx
import psutil

from gridflex.chain import save_json
from gridflex.energy import check
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import miner_service, query
from scripts.final_benchmark import environment
from scripts.signed_http_smoke import dev_wallet


def header_bytes(headers):
    return sum(len(name) + len(value) + 4 for name, value in headers.raw) + 2


class MeteredASGI(httpx.ASGITransport):
    def __init__(self, app):
        super().__init__(app=app)
        self.body_bytes = 0
        self.header_bytes = 0
        self.unavailable = False

    async def handle_async_request(self, request):
        self.body_bytes += len(await request.aread())
        self.header_bytes += header_bytes(request.headers)
        if self.unavailable:
            response = httpx.Response(503, content="controlled downtime")
        else:
            response = await super().handle_async_request(request)
        self.body_bytes += len(await response.aread())
        self.header_bytes += header_bytes(response.headers)
        return response


async def setup_peers(count, resources, validator_address):
    peers = []
    for index in range(count):
        wallet = dev_wallet(f"//Alice//MeasureMiner{index}")
        transport = MeteredASGI(miner_service(wallet, "GridAlpha", {validator_address}))
        client = await resources.enter_async_context(httpx.AsyncClient(transport=transport))
        peers.append((wallet.hotkey.ss58_address, client, transport))
    return peers


def percentile(samples, n, index):
    return quantiles(samples, n=n, method="inclusive")[index] if len(samples) > 1 else samples[0]


async def challenge_round(peers, validator, concurrency, round_number):
    challenge = make_challenge(ScenarioSettings(seed=23), "load", nonce=str(round_number)).issued(
        int(time.time())
    )
    semaphore = asyncio.Semaphore(concurrency)
    process = psutil.Process()
    cpu = process.cpu_times()
    before_rss = process.memory_info().rss
    body = sum(transport.body_bytes for _, _, transport in peers)
    headers = sum(transport.header_bytes for _, _, transport in peers)

    async def sample(peer):
        hotkey, http, _ = peer
        async with semaphore:
            response, latency, error = await query(http, validator, "http://local", hotkey, challenge)
            begin = time.perf_counter()
            verified = bool(response and check(challenge, response).valid)
            verifier_ms = (time.perf_counter() - begin) * 1000 if response else 0
            return latency, verified, error, verifier_ms

    before = time.perf_counter()
    rows = await asyncio.gather(*(sample(peer) for peer in peers))
    duration = time.perf_counter() - before
    latencies = [row[0] for row in rows]
    errors = Counter(row[2] for row in rows if row[2])
    after_cpu = process.cpu_times()
    verified = sum(row[1] for row in rows)
    return {
        "peers": len(peers),
        "verified": verified,
        "median_ms": median(latencies),
        "p95_ms": percentile(latencies, 20, -1),
        "p99_ms": percentile(latencies, 100, -1),
        "mean_validation_ms": mean(row[3] for row in rows if row[1]) if verified else None,
        "wall_seconds": duration,
        "verified_per_second": verified / duration,
        "cpu_seconds": after_cpu.user + after_cpu.system - cpu.user - cpu.system,
        "rss_before_bytes": before_rss,
        "rss_after_bytes": process.memory_info().rss,
        "http_body_bytes": sum(transport.body_bytes for _, _, transport in peers) - body,
        "http_header_bytes": sum(transport.header_bytes for _, _, transport in peers) - headers,
        "timeout_rate": errors["TimeoutError"] / len(peers),
        "errors": dict(errors),
    }


async def soak(args, validator):
    async with AsyncExitStack() as resources:
        peers = await setup_peers(args.soak_peers, resources, validator.hotkey.ss58_address)
        start, round_id, count, peak_rss = time.perf_counter(), 1000, 0, 0
        first = last = None
        error_counts = Counter()
        worst_p95 = 0
        while time.perf_counter() - start < args.soak_seconds or first is None:
            last = await challenge_round(peers, validator, args.concurrency, round_id)
            first = last if first is None else first
            count += last["verified"]
            peak_rss = max(peak_rss, last["rss_after_bytes"])
            error_counts.update(last["errors"])
            worst_p95 = max(worst_p95, last["p95_ms"])
            round_id += 1
            remaining = args.soak_seconds - (time.perf_counter() - start)
            if remaining > 0:
                await asyncio.sleep(min(args.pause_seconds, remaining))
        return {
            "requested_seconds": args.soak_seconds,
            "observed_seconds": time.perf_counter() - start,
            "rounds": round_id - 1000,
            "peers": len(peers),
            "verified_total": count,
            "worst_round_p95_ms": worst_p95,
            "errors": dict(error_counts),
            "peak_boundary_rss_bytes": peak_rss,
            "first_round": first,
            "last_round": last,
        }


async def measure(args):
    validator = dev_wallet("//Alice//MeasureValidator")
    samples = []
    for size in (3, 5, 10, 25, 50, 100):
        async with AsyncExitStack() as resources:
            peers = await setup_peers(size, resources, validator.hotkey.ss58_address)
            samples.append(await challenge_round(peers, validator, args.concurrency, size))
    async with AsyncExitStack() as resources:
        peers = await setup_peers(5, resources, validator.hotkey.ss58_address)
        baseline = await challenge_round(peers, validator, args.concurrency, 101)
        peers[0][2].unavailable = True
        interruption = await challenge_round(peers, validator, args.concurrency, 102)
        peers[0][2].unavailable = False
        recovered = await challenge_round(peers, validator, args.concurrency, 103)
    data = {
        "provenance": "in-process-signed-asgi-simulation",
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "environment": environment("bittensor", "httpx", "fastapi", "pydantic", "psutil"),
        "concurrency": args.concurrency,
        "strategy": "GridAlpha",
        "scenario_seed": 23,
        "samples": samples,
        "recovery": {"initial": baseline, "unavailable_peer": interruption, "next_round": recovered},
    }
    if args.soak_seconds:
        data["soak"] = await soak(args, validator)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concurrency", type=int, default=8, choices=range(1, 33))
    parser.add_argument("--soak-seconds", type=int, default=0)
    parser.add_argument("--soak-peers", type=int, default=5, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--pause-seconds", type=float, default=0.5)
    parser.add_argument("--output", default=".runtime/subnet-scale.json")
    args = parser.parse_args()
    if args.soak_seconds < 0 or not 0.05 <= args.pause_seconds <= 3600:
        parser.error("Soak duration must be nonnegative and interval must be within 0.05–3600 seconds")
    report = asyncio.run(measure(args))
    save_json(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
