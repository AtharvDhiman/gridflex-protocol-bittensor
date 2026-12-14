"""Run read-only GridFlex deployment checks and export their observed results."""

import argparse
import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

MODES = ("simulation", "public-demo", "localnet", "public-testnet")


def origin(value):
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use a valid HTTP(S) origin") from error
    if (
        parsed.scheme not in ("https", "http")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or port == 0
    ):
        raise argparse.ArgumentTypeError("Use a plain HTTP(S) origin without credentials or a path")
    return value.rstrip("/")


def record_response(client, name, url, accept: Callable[[httpx.Response], bool]):
    started = time.monotonic()
    result = {"check": name, "status": "FAIL"}
    try:
        response = client.get(url)
        result["http_status"] = response.status_code
        if response.is_success and accept(response):
            result["status"] = "PASS"
        else:
            result["reason"] = "Unexpected status or response contents"
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        result["reason"] = type(error).__name__
    result["elapsed_ms"] = round((time.monotonic() - started) * 1_000, 2)
    return result


def verify(web, api, *, expect_mode=None, expect_profile=None, expect_netuid=None, timeout=30):
    observed = {}

    def ready(response):
        data = response.json()
        observed["profile"] = data["profile"]
        observed["persistent_storage"] = data["persistent_storage"]
        return data["status"] == "ready" and (
            expect_profile is None or data["profile"] == expect_profile
        )

    def network(response):
        data = response.json()
        observed["network"] = {
            key: data.get(key) for key in ("mode", "status", "network", "netuid", "block", "fresh")
        }
        return (
            data["mode"] in MODES
            and (expect_mode is None or data["mode"] == expect_mode)
            and (
                expect_netuid is None
                or (data.get("netuid") == expect_netuid and data.get("fresh") is True)
            )
        )

    def benchmark(response):
        data = response.json()
        observed["benchmark_cases"] = data["scenario_count"]
        return data["scenario_count"] > 0 and isinstance(data["summary"], list)

    with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        probes = [
            ("Liveness", api + "/health/live", lambda r: r.json()["status"] == "live"),
            ("Readiness", api + "/health/ready", ready),
            ("Network provenance", api + "/api/v1/network/status", network),
            (
                "Round index",
                api + "/api/v1/network/rounds?limit=1",
                lambda r: isinstance(r.json()["rounds"], list),
            ),
            ("Recorded benchmarks", api + "/api/v1/benchmarks", benchmark),
        ]
        if web:
            probes.extend(
                [
                    ("Landing", web + "/", lambda r: "GridFlex" in r.text),
                    ("GridFlex mark", web + "/gridflex-mark.svg", lambda r: "<svg" in r.text),
                    (
                        "Bundled scenario",
                        web + "/demo.json",
                        lambda r: r.json()["provenance"] == "simulation",
                    ),
                ]
            )
        checks = [record_response(client, *probe) for probe in probes]
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "api_origin": api,
        "web_origin": web,
        "method": "read-only HTTP",
        "observed": observed,
        "checks": checks,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--web", type=origin, help="Check the frontend at this origin")
    cli.add_argument("--api", type=origin, help="Defaults to --web or http://127.0.0.1:8000")
    cli.add_argument("--expect-mode", choices=MODES)
    cli.add_argument("--expect-profile")
    cli.add_argument("--expect-netuid", type=int, help="Require a fresh read for the specified NetUID")
    cli.add_argument("--timeout", type=float, default=30, help="Per-request timeout in seconds")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    if not 0 < args.timeout <= 120:
        cli.error("--timeout must be above zero and at most 120 seconds")
    if args.expect_netuid is not None and (
        args.expect_netuid <= 0 or args.expect_mode not in ("localnet", "public-testnet")
    ):
        cli.error("--expect-netuid requires a positive value and a chain mode")
    result = verify(
        args.web,
        args.api or args.web or "http://127.0.0.1:8000",
        expect_mode=args.expect_mode,
        expect_profile=args.expect_profile,
        expect_netuid=args.expect_netuid,
        timeout=args.timeout,
    )
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    if any(row["status"] == "FAIL" for row in result["checks"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
