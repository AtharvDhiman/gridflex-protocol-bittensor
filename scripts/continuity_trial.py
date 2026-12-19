"""Run an isolated outage and recovery drill. Uses no RPC or operator credentials."""

import argparse
import asyncio
import json
import multiprocessing
import socket
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import uvicorn

from gridflex.incentives import EQUIVALENT_POLICY, WeightBook
from gridflex.optimization import network_strategy
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import miner_service
from neurons.validator import TRIAL_MODE, round_scores
from scripts.compare_trials import validate_summary
from scripts.energy_worker import select_advisory
from scripts.hosted_721 import STRATEGIES
from scripts.verify_signed_round import replay


def identity(uid):
    from scripts.signed_http_smoke import dev_wallet

    return dev_wallet(f"//Alice//GridFlexLocalDrill{uid}")


def serve(uid, validator, listener):
    # Import optimizer libraries before reporting ready, just as a warmed service would.
    warmup = make_challenge(ScenarioSettings(seed=72))
    network_strategy(warmup, STRATEGIES[uid])(warmup)
    app = miner_service(identity(uid), STRATEGIES[uid], {validator})
    config = uvicorn.Config(app, log_level="error", access_log=False, proxy_headers=False)
    uvicorn.Server(config).run(sockets=[listener])


def stop(process):
    if process and process.is_alive():
        process.terminate()
        process.join(8)
        if process.is_alive():
            process.kill()
            process.join(5)
        if process.is_alive():
            raise RuntimeError("Could not stop the local test process")


async def boot(uid, sessions):
    # Keep the ephemeral port reserved until the new child owns the listener.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        child = multiprocessing.get_context("spawn").Process(
            target=serve, args=(uid, sessions[0], listener)
        )
        child.start()
    try:
        async with asyncio.timeout(60), httpx.AsyncClient(timeout=2, trust_env=False) as client:
            while child.is_alive():
                try:
                    result = (await client.get(url + "/health/ready")).raise_for_status().json()
                    if result["hotkey"] == sessions[uid] and result["strategy"] == STRATEGIES[uid]:
                        return child, url
                    raise RuntimeError("Unexpected local miner")
                except httpx.HTTPError:
                    await asyncio.sleep(0.1)
        raise RuntimeError("Miner stopped during startup")
    except BaseException:
        stop(child)
        raise


async def drill():
    validator = identity(0)
    sessions = {uid: identity(uid).hotkey.ss58_address for uid in (0, *STRATEGIES)}
    roster = [{"uid": k, "hotkey": v, "permit": k == 0} for k, v in sessions.items()]
    children, peers, steps, samples = {}, {}, [], {}
    started = time.perf_counter()

    async def launch(uid):
        children[uid], peers[uid] = await boot(uid, sessions)

    async def step(name, absent):
        number = len(steps) + 1
        evidence = {}
        t = time.perf_counter()
        report = await round_scores(
            None,
            TRIAL_MODE,
            0,
            validator,
            WeightBook(duplicate_policy=EQUIVALENT_POLICY),
            peers=dict(peers),
            settings=ScenarioSettings(seed=721, kind="normal", building="campus"),
            state={"network": "offchain", "block": number, "participants": roster},
            concurrency=2,
            transcripts=evidence,
        )
        elapsed = (time.perf_counter() - t) * 1000
        candidate = select_advisory(report, sessions)
        valid = [r for r in report["ranking"] if r.get("report", {}).get("valid")]
        if {r["uid"] for r in valid} != set(STRATEGIES) - absent or bool(valid) != bool(candidate):
            details = [
                (
                    r["uid"],
                    r.get("error"),
                    r.get("report", {}).get("violations"),
                    r.get("verified_latency_ms"),
                )
                for r in report["ranking"]
            ]
            raise RuntimeError(f"Unexpected solver selection during {name}: {details}")
        if any(r.get("error") != "ConnectError" for r in report["ranking"] if r["uid"] in absent):
            raise RuntimeError("Expected a refused loopback connection")
        if "submission" in report or any(k in absent for k in report["proposed_weights"]):
            raise RuntimeError("Unexpected submission or missing-miner weight")
        if not absent:
            # Each full pair has an isolated book, so a separate host can replay it from scratch.
            samples[name] = {"report": report, "transcripts": evidence}
            replay(report, evidence, duplicate_policy=EQUIVALENT_POLICY)
        steps.append(
            {
                "stage": name,
                "offline": sorted(absent),
                "verified": sorted(r["uid"] for r in valid),
                "selected": candidate["dispatch"]["strategy"] if candidate else None,
                "outcome": "pair" if not absent else "advisory-only" if candidate else "no-plan",
                "elapsed_ms": round(elapsed, 2),
            }
        )

    try:
        await launch(1)
        await launch(2)
        await step("ready", set())
        stop(children[1])
        await step("primary-offline", {1})
        stop(children[2])
        await step("both-offline", {1, 2})
        await launch(1)
        await step("secondary-offline", {2})
        await launch(2)
        await step("recovered", set())
    finally:
        for child in children.values():
            stop(child)
    return {
        "provenance": "local-signed-tcp-drill",
        "operator_count": 1,
        "hosts": 1,
        "chain_writes": False,
        "scenario_seed": 721,
        "policy": EQUIVALENT_POLICY,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "total_s_including_restarts": round(time.perf_counter() - started, 3),
        "steps": steps,
    }, samples


def verify_samples(folder):
    source = json.loads((folder / "pairs.json").read_text(encoding="utf-8"))
    if set(source) != {"ready", "recovered"}:
        raise ValueError("Expected the two full trial rounds")
    results = {}
    for stage, sample in source.items():
        report = sample["report"]
        if (
            report.get("mode") != TRIAL_MODE
            or report.get("network") != "offchain"
            or report["netuid"] != 0
            or "submission" in report
            or report["hotkey"] != identity(0).hotkey.ss58_address
            or report["settings"]["seed"] != 721
            or len(report["ranking"]) != 2
            or {r["uid"]: r["hotkey"] for r in report["ranking"]}
            != {uid: identity(uid).hotkey.ss58_address for uid in STRATEGIES}
            or any(r["dispatch"]["strategy"] != STRATEGIES[r["uid"]] for r in report["ranking"])
        ):
            raise ValueError("Unexpected trial identity or provenance")
        results[stage] = replay(report, sample["transcripts"], duplicate_policy=EQUIVALENT_POLICY)
    if results["ready"]["challenge_id"] == results["recovered"]["challenge_id"]:
        raise ValueError("A fresh signed challenge is required after recovery")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path(".runtime/continuity"))
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify_samples(args.folder), indent=2))
        return
    summary, pairs = asyncio.run(drill())
    validate_summary(summary)
    args.folder.mkdir(parents=True, exist_ok=True)
    for name, value in [("pairs", pairs), ("summary", summary)]:
        (args.folder / f"{name}.json").write_text(
            json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    verify_samples(args.folder)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
