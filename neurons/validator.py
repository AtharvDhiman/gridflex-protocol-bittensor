import argparse
import asyncio
import json
import logging
import os
import random
import secrets
import time
import uuid
from pathlib import Path

import httpx

from gridflex.chain import client_for, peer_url, save_json, settle, snapshot, validate_netuid, wallet_for
from gridflex.incentives import (
    DUPLICATE_POLICIES,
    EQUIVALENT_POLICY,
    WeightBook,
    audit_commitment,
    evaluate,
    fingerprint,
    reward_weights,
)
from gridflex.ledger import RoundLedger
from gridflex.protocol import WEIGHTS
from gridflex.optimization import reference
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge
from gridflex.transport import query


log = logging.getLogger("gridflex.validator")
TRIAL_MODE = "offchain-trial"


async def round_scores(
    client,
    mode,
    netuid,
    wallet,
    book,
    peers=None,
    settings=None,
    *,
    state=None,
    concurrency=8,
    scoring=None,
    campus_ac=False,
    transcripts=None,
    peer_sockets=None,
    peer_apps=None,
):
    if peer_sockets is not None and peer_apps is not None:
        raise ValueError("Choose one private transport")
    state = state if state is not None else await snapshot(client, mode, netuid)
    validator = next(
        (p for p in state["participants"] if p["hotkey"] == wallet.hotkey.ss58_address and p["permit"]),
        None,
    )
    if validator is None:
        raise ValueError("Validator is not permitted at the current metagraph")
    run_seed = secrets.randbits(32)
    if settings is None:
        rng = random.Random(run_seed)
        settings = ScenarioSettings(
            kind=rng.choice(list(Kind)),
            seed=run_seed,
            building=rng.choice(("campus", "commercial", "industrial", "residential")),
            battery_kwh=rng.uniform(90, 230),
            ev_kwh=rng.uniform(45, 120),
            solar_scale=rng.uniform(0.65, 1.4),
            uncertainty=rng.uniform(0.05, 0.24),
        )
    challenge = make_challenge(settings, "network", nonce=uuid.uuid4().hex)
    network_verify = None
    if campus_ac and settings.building == "campus" and min(challenge.grid_kw) > 0:
        from gridflex.network_physics import verify_campus_dispatch

        challenge = type(challenge).model_validate(
            {**challenge.model_dump(), "network_model": "campus-ac-v1"}
        )
        network_verify = verify_campus_dispatch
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
        if mode == TRIAL_MODE:
            address = peers.get(peer["uid"])
        elif peer_sockets is not None or peer_apps is not None:
            # Private deployments must never fall back to an advertised IP.
            private = peer_sockets if peer_sockets is not None else peer_apps
            address = f"http://miner{peer['uid']}" if peer["uid"] in private else None
        else:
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
    hotkeys = {peer["uid"]: peer["hotkey"] for peer in state["participants"]}
    challenge = challenge.issued(int(time.time()))
    stop_at = time.monotonic() + 38
    semaphore = asyncio.Semaphore(concurrency)
    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    mounts = None
    if peer_sockets is not None:
        mounts = {
            origin: httpx.AsyncHTTPTransport(uds=str(peer_sockets[peer["uid"]]))
            for peer, origin in candidates
        }
    elif peer_apps is not None:
        mounts = {origin: httpx.ASGITransport(app=peer_apps[peer["uid"]]) for peer, origin in candidates}
    async with httpx.AsyncClient(
        timeout=2,
        limits=limits,
        mounts=mounts,
        follow_redirects=False,
        trust_env=False,
    ) as http:

        async def ask(peer, address):
            uid, hotkey = peer["uid"], peer["hotkey"]
            async with semaphore:
                if time.monotonic() + challenge.budget_ms / 1000 >= stop_at:
                    return {"uid": uid, "hotkey": hotkey, "reward": 0, "error": "round-capacity"}
                record = {} if transcripts is not None else None
                dispatch, delay, error = await query(
                    http, wallet, address, hotkey, challenge, transcript=record
                )
            if dispatch is None:
                return {"uid": uid, "hotkey": hotkey, "reward": 0, "error": error, "latency_ms": delay}
            digest = fingerprint(dispatch)
            if transcripts is not None:
                transcripts[str(uid)] = record
            return {
                "uid": uid,
                "hotkey": hotkey,
                "dispatch": dispatch,
                "response_signature_verified": True,
                "behavior_digest": digest,
                "latency_ms": delay,
            }

        ranking = await asyncio.gather(*(ask(peer, address) for peer, address in candidates))
    for row in ranking:
        if dispatch := row.get("dispatch"):
            result = await asyncio.to_thread(
                evaluate,
                challenge,
                dispatch,
                ref,
                row.pop("latency_ms"),
                [secret + i for i in range(4)],
                unserved,
                weights=scoring,
                network_verify=network_verify,
            )
            row.update(result, dispatch=dispatch.model_dump())
    groups = book.record_round(challenge, state["block"], ranking)
    eligible = {row["uid"] for row in ranking if row.get("report", {}).get("valid")}
    return {
        "mode": mode,
        "status": "evaluated",
        "network": state["network"],
        "netuid": netuid,
        "block": state["block"],
        "observed_at": time.time(),
        "hotkey": validator["hotkey"],
        "challenge": challenge.model_dump(),
        "settings": settings.model_dump(),
        "commitment": commitment,
        "revealed_seed": str(secret),
        "ranking": ranking,
        "score_hotkeys": {uid: hotkeys[uid] for uid in book.history if uid in hotkeys},
        "history_policy": book.policy(),
        **({"reward_groups": groups} if book.duplicate_policy == EQUIVALENT_POLICY else {}),
        "reward_weights": scoring if scoring is not None else WEIGHTS,
        "proposed_weights": book.weights(state["block"], eligible=eligible),
    }


def read_peers(mode, values, *, only_peers=False):
    from urllib.parse import urlsplit

    peers = {}
    for value in values:
        key, address = value.split("=", 1)
        uid = int(key)
        url = urlsplit(address)
        if only_peers:
            if uid < 0 or uid in peers:
                raise ValueError("Each trial peer requires a unique nonnegative UID")
            if (
                url.port == 0
                or "@" in address
                or "?" in address
                or "#" in address
                or any(ch.isspace() for ch in address)
            ):
                raise ValueError("Invalid trial peer origin")
        if url.username or url.password or url.path or url.fragment or url.query:
            raise ValueError("Peer address must be an HTTP origin")
        if mode == "localnet":
            if url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost") or not url.port:
                raise ValueError("Local peer must use a loopback endpoint")
        elif url.scheme != "https" or not url.hostname:
            raise ValueError("Explicit public peer requires HTTPS")
        peers[uid] = address
    if only_peers and not peers:
        raise ValueError("--only-peers requires at least one --peer")
    return peers


async def run_trial(args, wallet, scoring, history_policy):
    """Score one explicit group with no ledger, historical scores or settlement path."""
    peers = args.peers
    identity = wallet.hotkey.ss58_address
    async with asyncio.timeout(90):
        async with client_for(args.mode, args.rpc) as chain:
            source = await snapshot(chain, args.mode, args.netuid)
        selected = [p for p in source["participants"] if p["uid"] in peers]
        if (
            len(selected) != len(peers)
            or {p["uid"] for p in selected} != set(peers)
            or any(
                p["permit"] is not False or not p["hotkey"] or p["hotkey"] == identity for p in selected
            )
        ):
            raise ValueError("Every trial UID must identify a registered non-validator miner")
        # Preserve the source network as an observation only. No advertised endpoint is used.
        state = {
            "network": "offchain",
            "block": source["block"],
            "participants": [
                p for p in source["participants"] if p["uid"] in peers or p["hotkey"] == identity
            ],
        }
        report = await round_scores(
            None,
            TRIAL_MODE,
            args.netuid,
            wallet,
            WeightBook(**history_policy),
            peers,
            state=state,
            concurrency=args.concurrency,
            scoring=scoring,
            campus_ac=args.campus_ac,
        )
    report.pop("score_hotkeys", None)
    report.update(
        network="offchain",
        netuid=args.netuid,
        hotkey=identity,
        chain_writes=False,
        trial_weights=report.pop("proposed_weights", {}),
        observation={k: source[k] for k in ("mode", "network", "block", "snapshot_at")},
        trial_uids=sorted(peers),
    )
    target = Path(".runtime/trials") / f"{uuid.uuid4().hex}.json"
    save_json(target, report)
    print(json.dumps({"mode": TRIAL_MODE, "status": report["status"], "evidence": str(target)}))


async def main_async(args):
    wallet = wallet_for(args.wallet, args.hotkey, args.wallet_path)
    identity = wallet.hotkey.ss58_address
    scoring = (
        reward_weights(json.loads(Path(args.scoring).read_text(encoding="utf-8")))
        if args.scoring
        else None
    )
    history_policy = {
        "decay": args.decay,
        "freshness": args.freshness,
        "window": args.history_window,
        "minimum": args.cold_start,
        "duplicate_policy": args.duplicate_policy,
    }
    if args.only_peers:
        return await run_trial(args, wallet, scoring, history_policy)
    import bittensor as bt

    peers = args.peers
    ledger = RoundLedger(args.ledger)
    target = Path(args.evidence)
    delay = args.interval
    while True:
        try:
            async with asyncio.timeout(90), client_for(args.mode, args.rpc) as chain:
                state = await snapshot(chain, args.mode, args.netuid)
                previous = ledger.latest(args.mode, args.netuid, identity)
                if previous and previous["block"] >= state["block"]:
                    if not args.interval:
                        print(json.dumps({"status": "already-evaluated", "block": previous["block"]}))
                        return
                else:
                    book = restore_scores(previous, state, scoring, history_policy)
                    report = await round_scores(
                        chain,
                        args.mode,
                        args.netuid,
                        wallet,
                        book,
                        peers,
                        state=state,
                        concurrency=args.concurrency,
                        scoring=scoring,
                        campus_ac=args.campus_ac,
                    )
                    report.update(netuid=args.netuid, hotkey=identity, history=dict(book.history))
                    if report["status"] != "evaluated" or ledger.append(report):
                        save_json(target, report)
                        if args.submit and report.get("proposed_weights"):
                            report["submission"] = await settle(
                                chain,
                                args.mode,
                                args.netuid,
                                wallet,
                                report["proposed_weights"],
                                True,
                                expected_hotkeys=report["score_hotkeys"],
                                reserve=lambda: ledger.reserve_submission(report),
                            )
                            if report["submission"]["status"] in {"submitted", "failed"}:
                                ledger.update_submission(
                                    report["challenge"]["challenge_id"], report["submission"]
                                )
                            save_json(target, report)
                        log.info("round status=%s block=%s", report["status"], report["block"])
                        print(
                            json.dumps(
                                {
                                    key: report.get(key)
                                    for key in (
                                        "mode",
                                        "status",
                                        "block",
                                        "proposed_weights",
                                        "submission",
                                    )
                                },
                                default=str,
                            ),
                            flush=True,
                        )
            delay = args.interval
        except (bt.BittensorError, OSError, TimeoutError) as error:
            if not args.interval:
                raise
            delay = min(300, delay * 2)
            log.warning("network operation failed type=%s retry_s=%s", type(error).__name__, delay)
        if not args.interval:
            return
        await asyncio.sleep(delay)


def restore_scores(previous, state, scoring=None, history_policy=None):
    book = WeightBook(**(history_policy or {}))
    if (
        previous
        and previous.get("reward_weights", WEIGHTS) == (scoring if scoring is not None else WEIGHTS)
        and previous.get("history_policy", {**book.policy(), "duplicate_policy": "share"})
        == book.policy()
    ):
        uids = {p["hotkey"]: p["uid"] for p in state["participants"]}
        historical_hotkeys = previous.get("score_hotkeys", {})
        for uid, rows in previous["history"].items():
            hotkey = historical_hotkeys.get(uid)
            if hotkey in uids:
                book.history[uids[hotkey]] = [tuple(row) for row in rows[-book.window :]]
    return book


def main():
    cli = argparse.ArgumentParser(description="Run GridFlex validator rounds")
    cli.add_argument(
        "--mode",
        choices=["localnet", "public-testnet"],
        default=os.getenv("BITTENSOR_NETWORK") or "localnet",
    )
    cli.add_argument("--rpc", default=os.getenv("BITTENSOR_CHAIN_ENDPOINT") or None)
    cli.add_argument("--netuid", type=int, default=os.getenv("BITTENSOR_NETUID") or None)
    cli.add_argument("--wallet", default=os.getenv("BITTENSOR_WALLET_NAME"))
    cli.add_argument("--hotkey", default=os.getenv("BITTENSOR_WALLET_HOTKEY"))
    cli.add_argument("--wallet-path", default=os.getenv("BITTENSOR_WALLET_PATH") or None)
    cli.add_argument("--peer", action="append", default=[], help="UID=HTTP_ORIGIN")
    cli.add_argument(
        "--only-peers",
        action="store_true",
        help="One off-chain trial using only explicit --peer origins. Saves under .runtime/trials/",
    )
    cli.add_argument("--evidence")
    cli.add_argument("--ledger")
    cli.add_argument("--interval", type=int, default=os.getenv("BITTENSOR_VALIDATOR_INTERVAL") or 0)
    cli.add_argument("--concurrency", type=int, default=8)
    cli.add_argument("--scoring", help="JSON file with the six reward weights")
    cli.add_argument("--decay", type=float, default=0.84)
    cli.add_argument("--freshness", type=int, default=64)
    cli.add_argument("--history-window", type=int, default=64)
    cli.add_argument("--cold-start", type=int, default=2)
    cli.add_argument(
        "--duplicate-policy",
        choices=DUPLICATE_POLICIES,
        default=EQUIVALENT_POLICY,
        help="Cap equivalent plans by group (default), or replay the legacy observe/share policies",
    )
    cli.add_argument(
        "--campus-ac",
        action="store_true",
        help="Use optional pandapower checks for compatible campus rounds",
    )
    cli.add_argument("--submit", action="store_true", help="Owner-approved on-chain weight mutation")
    cli.add_argument("--confirm")
    args = cli.parse_args()
    try:
        validate_netuid(args.netuid)
        args.peers = read_peers(args.mode, args.peer, only_peers=args.only_peers)
    except ValueError as error:
        cli.error(str(error))
    if args.only_peers:
        if args.submit or args.confirm is not None or args.interval:
            cli.error("--only-peers runs once and forbids submission or confirmation")
        if args.ledger is not None or args.evidence is not None:
            cli.error("--only-peers uses isolated evidence and no ledger")
    else:
        if args.ledger is None:
            args.ledger = os.getenv("GRIDFLEX_ROUND_LEDGER") or ".runtime/rounds.db"
        if args.evidence is None:
            args.evidence = ".runtime/validator.json"
    if not args.wallet or not args.hotkey:
        cli.error("Set the wallet name and hotkey")
    if args.interval != 0 and not 15 <= args.interval <= 3600:
        cli.error("--interval must be 0 for a single round or 15–3600 seconds")
    if not 1 <= args.concurrency <= 32:
        cli.error("--concurrency must be between 1 and 32")
    if args.submit and args.confirm != f"{args.mode}:{args.netuid}":
        cli.error("--submit requires exact --confirm MODE:NETUID")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
