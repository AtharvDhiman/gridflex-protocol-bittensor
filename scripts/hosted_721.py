"""Private, evaluation-only NetUID 721 services. No RPC override or transaction path."""

import argparse
import asyncio
import json
import shutil
import time
from pathlib import Path

import httpx

from gridflex.chain import client_for, save_json, snapshot, wallet_for
from gridflex.incentives import EQUIVALENT_POLICY
from gridflex.ledger import RoundLedger
from gridflex.transport import miner_service
from neurons.validator import restore_scores, round_scores

MODE = "public-testnet"
NETUID = 721
# Public SS58 identities pinned to the archived deployment and verified weight receipt.
IDENTITIES = {
    0: "5HQvmKP9eYSdGJWGbfdaXQVoWBmD9qc6dLnbdNYDVW2UzpHq",
    1: "5FvRuRB7PmZZm4wpqf9PtY4Edvjzw523w6GR9pTScvkcyDiP",
    2: "5ChtJrzvoGVZDYVfkL63rw6A7ggyMyM9wcoWcdgz4v3efzcy",
}
STRATEGIES = {1: "LinearDispatch", 2: "PowerX"}
SOCKETS = {uid: Path(f"/run/peer{uid}/miner.sock") for uid in STRATEGIES}
STATE_DIR = Path("/network")
INTERVAL = 180
HEALTH_LIMIT = 3 * INTERVAL


def pinned_state(state):
    if (state["mode"], state["network"], state["netuid"]) != (MODE, "test", NETUID):
        raise ValueError("Wrong network or subnet")
    rows = [row for row in state["participants"] if row["uid"] in IDENTITIES]
    if len(rows) != len(IDENTITIES) or {r["uid"]: r["hotkey"] for r in rows} != IDENTITIES:
        raise ValueError("Participant identity changed")
    if any(row["permit"] is not (row["uid"] == 0) for row in rows):
        raise ValueError("Unexpected validator permits")
    if not 0 <= time.time() - state["snapshot_at"] <= 90:
        raise ValueError("Expired observation")
    return {**state, "participants": rows}


async def observe():
    async with asyncio.timeout(60), client_for(MODE) as chain:
        state = await snapshot(chain, MODE, NETUID)
    return pinned_state(state)


def signer(uid):
    # Only one test hotkey file is mounted per container. Never prompt for a coldkey.
    wallet = wallet_for("gridflex", "signer", "/wallets")
    if wallet.hotkey.ss58_address != IDENTITIES[uid]:
        raise ValueError("Signing key does not match this role")
    return wallet


def serve(uid, wallet, validator, path):
    import uvicorn

    if path.is_socket() and not path.is_symlink():
        path.unlink()  # exclusively mounted by this miner, may survive a crash
    elif path.exists() or path.is_symlink():
        raise ValueError("Unexpected file at socket path")
    app = miner_service(wallet, STRATEGIES[uid], {validator})
    uvicorn.run(app, uds=str(path), log_level="warning", access_log=False, proxy_headers=False)


async def check_miner(uid, path, expected):
    async with httpx.AsyncClient(
        transport=httpx.AsyncHTTPTransport(uds=str(path)), timeout=4, trust_env=False
    ) as http:
        response = await http.get(f"http://miner{uid}/health/ready")
        response.raise_for_status()
        data = response.json()
    if (data["status"], data["hotkey"], data["strategy"]) != ("ready", expected, STRATEGIES[uid]):
        raise ValueError("Miner identity or readiness mismatch")


def signed_pair(report, identities):
    rows = report.get("ranking", [])
    return (
        report["status"] == "evaluated"
        and report.get("hotkey") == identities[0]
        and len(rows) == 2
        and {r["uid"] for r in rows} == set(STRATEGIES)
        and all(
            row.get("response_signature_verified") is True
            and row["hotkey"] == identities[row["uid"]]
            and row["dispatch"]["strategy"] == STRATEGIES[row["uid"]]
            for row in rows
        )
    )


def healthy(report):
    return (
        (report["mode"], report["network"], report["netuid"]) == (MODE, "test", NETUID)
        and report.get("transport") == "private-unix"
        and report.get("operator_count") == 1
        and report.get("submission") is None
        and 0 <= time.time() - report["observed_at"] < HEALTH_LIMIT
        and signed_pair(report, IDENTITIES)
    )


async def evaluate_pair(state, wallet, sockets, previous, *, settings=None):
    book = restore_scores(previous, state, history_policy={"duplicate_policy": EQUIVALENT_POLICY})
    report = await round_scores(
        None,
        state["mode"],
        state["netuid"],
        wallet,
        book,
        settings=settings,
        state=state,
        peer_sockets=sockets,
        concurrency=2,
    )
    report.update(
        netuid=state["netuid"],
        hotkey=wallet.hotkey.ss58_address,
        history=dict(book.history),
        transport="private-unix",
        operator_count=1,
    )
    return report


async def validate():
    wallet = signer(0)
    ledger = RoundLedger(STATE_DIR / "rounds.db")
    while True:
        try:
            if shutil.disk_usage(STATE_DIR).free < 1024**3:
                raise OSError("Less than 1 GiB free")
            state = await observe()
            previous = ledger.latest(MODE, NETUID, IDENTITIES[0])
            if not previous or previous["block"] < state["block"]:
                async with asyncio.timeout(45):
                    report = await evaluate_pair(state, wallet, SOCKETS, previous)
                pair = signed_pair(report, IDENTITIES)
                if report["status"] == "evaluated" and ledger.append(report) and pair:
                    save_json(STATE_DIR / "last-signed.json", report)
                print(
                    json.dumps(
                        {
                            "block": state["block"],
                            "status": report["status"],
                            "signed_pair": pair,
                            "chain_writes": False,
                        }
                    ),
                    flush=True,
                )
        except Exception as exc:
            # Back off on RPC, disk, or membership errors. Do not reuse an old metagraph.
            print(json.dumps({"status": "paused", "error_type": type(exc).__name__}), flush=True)
        await asyncio.sleep(INTERVAL)


def main():
    roles = {"validator": 0, "miner1": 1, "miner2": 2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=[*roles, *("check-" + k for k in roles), "preflight"])
    role = parser.parse_args().role
    if role == "preflight":
        state = asyncio.run(observe())
        print(
            json.dumps(
                {
                    "network": state["network"],
                    "netuid": NETUID,
                    "block": state["block"],
                    "participants_match": True,
                    "validator_permit": True,
                    "chain_writes": False,
                }
            )
        )
    elif role == "validator":
        asyncio.run(validate())
    elif role == "check-validator":
        report = json.loads((STATE_DIR / "last-signed.json").read_text(encoding="utf-8"))
        if not healthy(report):
            raise SystemExit("No fresh signed pair")
        print(json.dumps({"block": report["block"], "observed_at": report["observed_at"]}))
    elif role.startswith("check-"):
        uid = roles[role.removeprefix("check-")]
        asyncio.run(check_miner(uid, SOCKETS[uid], IDENTITIES[uid]))
    else:
        uid = roles[role]
        serve(uid, signer(uid), IDENTITIES[0], SOCKETS[uid])


if __name__ == "__main__":
    main()
