import argparse
import concurrent.futures
import json
import time
from pathlib import Path
from statistics import mean

import httpx


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--base", default="http://127.0.0.1:8001")
    cli.add_argument("--output", default="benchmarks/api-measured.json")
    args = cli.parse_args()
    with httpx.Client(base_url=args.base, timeout=5, trust_env=False) as client:
        config = client.get("/health/ready").raise_for_status().json()
        before = client.get("/health/resources").raise_for_status().json()
        paths = ["/health/live", "/api/v1/network/status", "/api/v1/benchmarks", "/api/v1/models"]

        def request(index):
            start = time.perf_counter()
            outbound = client.get(paths[index % len(paths)])
            outbound.raise_for_status()
            return (time.perf_counter() - start) * 1000

        runs = []
        for concurrency in (1, 4, 8):
            with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
                readings = sorted(pool.map(request, range(96)))
            runs.append(
                {
                    "concurrency": concurrency,
                    "requests": len(readings),
                    "mean_ms": mean(readings),
                    "p95_ms": readings[int(0.95 * (len(readings) - 1))],
                    "max_ms": readings[-1],
                }
            )
        after = client.get("/health/resources").raise_for_status().json()
    result = {
        "profile": config["profile"],
        "provenance": "local-loopback",
        "before": before,
        "after": after,
        "runs": runs,
    }
    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
