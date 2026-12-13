import argparse
import asyncio
import json
import secrets
import time
import uuid
from pathlib import Path

import httpx

from gridflex.chain import client_for, peer_url, save_json, settle, snapshot, wallet_for
from gridflex.incentives import WeightBook, audit_commitment, evaluate, fingerprint
from gridflex.optimization import reference
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge
from gridflex.transport import query


async def round_scores(client, mode, netuid, wallet, book, peers=None, settings=None):
    state = await snapshot(client, mode, netuid)
    validator = next(
        (p for p in state["participants"] if p["hotkey"] == wallet.hotkey.ss58_address and p["permit"]),
        None,
    )
    if validator is None:
        raise ValueError("Validator is not permitted at the current metagraph")
    run_seed = secrets.randbits(32)
    settings = settings or ScenarioSettings(kind=list(Kind)[run_seed % len(Kind)], seed=run_seed)
    challenge = make_challenge(
        settings, "network", nonce=uuid.uuid4().hex[:14], expires=int(time.time()) + 40
    )
    secret = secrets.randbits(64)
    commitment = audit_commitment(challenge.challenge_id, secret)
    ref, feasible, optimal = await asyncio.to_thread(reference, challenge)
    outage = any(c == 0 for c in challenge.grid_kw)
    if outage and (not feasible or not feasible.valid or optimal.solver_status != "optimal"):
        return {
            "mode": mode,
            "block": state["block"],
            "status": "infeasible-reference",
            "challenge": challenge.challenge_id,
        }
    unserved = feasible.shed_kwh if outage else 0
    candidates = []
    for peer in state["participants"]:
        if peer["uid"] == validator["uid"] or peer["permit"]:
            continue
        address = (peers or {}).get(peer["uid"]) or peer_url(mode, peer)
        if address:
            candidates.append((peer, address))
    if not candidates:
        return {
            "mode": mode,
            "block": state["block"],
            "status": "no-reachable-miner-endpoints",
            "challenge": challenge.challenge_id,
        }
    semaphore = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=2, follow_redirects=False, trust_env=False) as http:

        async def ask(peer, address):
            async with semaphore:
                dispatch, delay, error = await query(http, wallet, address, peer["hotkey"], challenge)
            if dispatch is None:
                book.add(peer["uid"], state["block"], 0)
                return {"uid": peer["uid"], "reward": 0, "error": error, "latency_ms": delay}
            result = evaluate(challenge, dispatch, ref, delay, [secret + i for i in range(4)], unserved)
            book.add(peer["uid"], state["block"], result["reward"], fingerprint(dispatch))
            return {"uid": peer["uid"], "dispatch": dispatch.model_dump(), **result}

        ranking = await asyncio.gather(*(ask(peer, address) for peer, address in candidates))
    return {
        "mode": mode,
        "status": "evaluated",
        "network": state["network"],
        "netuid": netuid,
        "block": state["block"],
        "challenge": challenge.model_dump(),
        "commitment": commitment,
        "revealed_seed": str(secret),
        "ranking": ranking,
        "proposed_weights": book.weights(state["block"]),
    }


def read_peers(mode, values):
    from urllib.parse import urlsplit

    peers = {}
    for value in values:
        key, address = value.split("=", 1)
        url = urlsplit(address)
        if url.username or url.password or url.path or url.fragment or url.query:
            raise ValueError("Peer address must be an HTTP origin")
        if mode == "localnet":
            if url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost") or not url.port:
                raise ValueError("Local peer must use a loopback endpoint")
        elif url.scheme != "https" or not url.hostname:
            raise ValueError("Explicit public peer requires HTTPS")
        peers[int(key)] = address
    return peers


async def main_async(args):
    wallet = wallet_for(args.wallet, args.hotkey, args.wallet_path)
    book = WeightBook()
    target = Path(args.evidence)
    if target.exists():
        data = json.loads(target.read_text(encoding="utf8"))
        if (
            data.get("mode") != args.mode
            or data.get("hotkey") != wallet.hotkey.ss58_address
            or data.get("netuid") != args.netuid
        ):
            raise ValueError("Score history belongs to a different validator or subnet")
        book.history.update(
            {int(uid): [tuple(row) for row in rows] for uid, rows in data.get("history", {}).items()}
        )
    peers = read_peers(args.mode, args.peer)
    async with client_for(args.mode, args.rpc) as chain:
        report = await round_scores(chain, args.mode, args.netuid, wallet, book, peers)
        if args.submit and report.get("proposed_weights"):
            report["submission"] = await settle(
                chain, args.mode, args.netuid, wallet, report["proposed_weights"], True
            )
        report.update(netuid=args.netuid, hotkey=wallet.hotkey.ss58_address, history=dict(book.history))
        save_json(args.evidence, report)
        print(
            json.dumps(
                {
                    key: report.get(key)
                    for key in ("mode", "status", "block", "proposed_weights", "submission")
                },
                default=str,
            )
        )


def main():
    cli = argparse.ArgumentParser(description="Run one GridFlex validator round")
    cli.add_argument("--mode", choices=["localnet", "public-testnet"], default="localnet")
    cli.add_argument("--rpc")
    cli.add_argument("--netuid", type=int, required=True)
    cli.add_argument("--wallet", required=True)
    cli.add_argument("--hotkey", required=True)
    cli.add_argument("--wallet-path")
    cli.add_argument("--peer", action="append", default=[], help="UID=HTTP_ORIGIN")
    cli.add_argument("--evidence", default=".runtime/validator.json")
    cli.add_argument("--submit", action="store_true", help="Owner-approved on-chain weight mutation")
    cli.add_argument("--confirm")
    args = cli.parse_args()
    if args.submit and args.confirm != f"{args.mode}:{args.netuid}":
        cli.error("--submit requires exact --confirm MODE:NETUID")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
