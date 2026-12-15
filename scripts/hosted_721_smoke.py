"""Exercise the private services on Linux with disposable development identities only."""

import argparse
import asyncio
import json
import multiprocessing
import os
import tempfile
from pathlib import Path

import httpx
import psutil

from gridflex.ledger import RoundLedger
from gridflex.scenarios import ScenarioSettings
from scripts.hosted_721 import SOCKETS, STRATEGIES, check_miner, evaluate_pair, serve, signed_pair
from scripts.signed_http_smoke import dev_wallet


def fixture(uid):
    return dev_wallet(f"//Alice//PrivateDemo{uid}")


def run_miner(uid, path):
    serve(uid, fixture(uid), fixture(0).hotkey.ss58_address, path)


def stop(process):
    if process.is_alive():
        process.terminate()
    process.join(4)
    if process.is_alive():
        process.kill()
        process.join(4)


def synthetic_state(peers):
    return {
        "mode": "simulation",
        "network": "offchain",
        "netuid": 0,
        "participants": [
            {"uid": uid, "hotkey": address, "permit": uid == 0} for uid, address in peers.items()
        ],
    }


async def container_round():
    peers = {uid: fixture(uid).hotkey.ss58_address for uid in (0, 1, 2)}
    state = {**synthetic_state(peers), "block": 1}
    for uid, path in SOCKETS.items():
        async with asyncio.timeout(45):
            while True:
                try:
                    await check_miner(uid, path, peers[uid])
                    break
                except httpx.TransportError:
                    await asyncio.sleep(0.25)
    result = await evaluate_pair(state, fixture(0), SOCKETS, None, settings=ScenarioSettings(seed=21))
    if not signed_pair(result, peers) or "submission" in result:
        raise RuntimeError("Private container simulation failed")
    if not RoundLedger("/network/smoke.db").append(result):
        raise RuntimeError("Use an empty disposable test volume")
    print(json.dumps({"mode": "simulation", "chain_writes": False, "signed_replies": 2}))


async def smoke(root):
    context = multiprocessing.get_context("spawn")
    peers = {uid: fixture(uid).hotkey.ss58_address for uid in (0, 1, 2)}
    sockets = {uid: root / f"peer{uid}.sock" for uid in STRATEGIES}
    children = {}
    ledger = RoundLedger(root / "test.db")
    state = synthetic_state(peers)

    async def start(uid):
        child = context.Process(target=run_miner, args=(uid, sockets[uid]))
        child.start()
        children[uid] = child
        async with asyncio.timeout(45):
            while child.is_alive():
                try:
                    await check_miner(uid, sockets[uid], peers[uid])
                    return
                except httpx.TransportError:
                    await asyncio.sleep(0.15)
            raise RuntimeError("Test miner failed to start")

    samples = []
    try:
        await asyncio.gather(start(1), start(2))
        for tick in range(1, 3):
            if tick == 2:
                children[1].kill()  # simulate an interrupted miner leaving its socket behind
                stop(children[1])
                await start(1)
            state["block"] = tick
            previous = ledger.latest("simulation", 0, peers[0])
            result = await evaluate_pair(
                state, fixture(0), sockets, previous, settings=ScenarioSettings(seed=21)
            )
            if not signed_pair(result, peers) or "submission" in result:
                raise RuntimeError("Expected two signed simulation results")
            if not ledger.append(result) or ledger.append(result):
                raise RuntimeError("Duplicate ledger insertion")
            if any(len(result["history"][uid]) != tick for uid in sockets):
                raise RuntimeError("Score history did not recover")
            samples.append(
                sum(
                    psutil.Process(pid).memory_info().rss
                    for pid in [os.getpid(), *(child.pid for child in children.values())]
                )
            )
        print(
            json.dumps(
                {
                    "mode": "simulation",
                    "signed_replies": 4,
                    "restart_recovered": True,
                    "chain_writes": False,
                    "sampled_combined_rss_mib": [round(value / 1024**2, 1) for value in samples],
                }
            )
        )
    finally:
        for child in children.values():
            stop(child)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", choices=("miner1", "miner2", "validator"))
    role = parser.parse_args().container
    if role == "validator":
        asyncio.run(container_round())
    elif role:
        slot = int(role[-1])
        run_miner(slot, SOCKETS[slot])
    else:
        with tempfile.TemporaryDirectory(prefix="gridflex-") as directory:
            asyncio.run(smoke(Path(directory)))
