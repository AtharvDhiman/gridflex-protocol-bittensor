"""Two session-signed dispatch solvers and an off-chain evaluator.

Private by default. Public HTTP is opt-in and grants no chain signing rights.
"""

import argparse
import asyncio
import json
import math
import os
import secrets
import time
from pathlib import Path
from types import SimpleNamespace

import psutil

from gridflex.chain import save_json
from gridflex.incentives import EQUIVALENT_POLICY
from gridflex.scenarios import ScenarioSettings
from gridflex.transport import miner_service
from neurons.validator import restore_scores, round_scores
from scripts.hosted_721 import IDENTITIES, INTERVAL, STRATEGIES, observe, pinned_state, signed_pair

PROFILE = "offchain-delegated"
RETRY_SECONDS = 12
TRANSIENT_ERRORS = frozenset(
    {
        "ConnectError",
        "ConnectTimeout",
        "ReadTimeout",
        "ReadError",
        "WriteTimeout",
        "WriteError",
        "RemoteProtocolError",
        "TimeoutError",
        "HTTP408",
        "HTTP502",
        "HTTP503",
        "HTTP504",
    }
)


def transient_peers(report, sessions):
    """Only retry when every missing reply is a known transport failure."""
    rows = report.get("ranking", [])
    if (
        report.get("status") != "evaluated"
        or report.get("hotkey") != sessions[0]
        or len(rows) != len(STRATEGIES)
        or {r["uid"] for r in rows} != set(STRATEGIES)
    ):
        return []
    failed = []
    for row in rows:
        uid = row["uid"]
        if row.get("hotkey") != sessions[uid]:
            return []
        if row.get("error") in TRANSIENT_ERRORS and "dispatch" not in row:
            failed.append(f"{uid}-{row['error']}")
        elif (
            row.get("error")
            or row.get("response_signature_verified") is not True
            or row.get("dispatch", {}).get("strategy") != STRATEGIES[uid]
        ):
            return []
    return failed


def select_advisory(report, sessions):
    """Pick a fresh, verified plan, independently of eligibility for reward history.

    Accept a missing sibling only for a transport outage. Never treat failed
    authentication, unexpected peers or malformed reports as a failover.
    """
    if "submission" in report or report.get("status") != "evaluated":
        return None
    pair = signed_pair(report, sessions)
    if not pair and not transient_peers(report, sessions):
        return None
    accepted = []
    for row in report["ranking"]:
        if "error" in row:
            if pair:
                return None
            continue
        if row.get("report", {}).get("valid") is not True:
            continue
        reward = row.get("reward")
        if type(reward) not in (int, float) or not math.isfinite(reward) or not 0 < reward <= 1:
            return None
        accepted.append(row)
    if not accepted:
        return None
    return max(accepted, key=lambda r: (r["reward"], -r["uid"]))


class IncompleteRound(RuntimeError):
    """Bounded diagnostics only. Never log raw peer payloads or exceptions."""

    def __init__(self, report, sessions):
        self.reason = "unverified-pair"
        self.settings = None
        self.advisory = None
        if "submission" in report:
            self.reason = "unexpected-submission"
        elif report.get("status") in ("infeasible-reference", "no-reachable-miner-endpoints"):
            self.reason = report["status"]
        elif failed := transient_peers(report, sessions):
            self.reason = "transport-" + "-".join(failed)
            self.settings = ScenarioSettings.model_validate(report["settings"])
            candidate = select_advisory(report, sessions)
            if candidate and report.get("mode") == PROFILE and report.get("network") == "offchain":
                self.advisory = {
                    "uid": candidate["uid"],
                    "block": report["block"],
                    "evaluated_at": report["observed_at"],
                }
        super().__init__(self.reason)


def session_wallets(folder):
    import bittensor as bt

    folder.mkdir(exist_ok=True, mode=0o700)
    path = folder / "sessions.json"
    if not path.exists():
        if (folder / "last.json").exists() or os.environ.get("GRIDFLEX_AUTHORIZATION"):
            raise RuntimeError("Missing session volume")
        save_json(
            path,
            {"deployment": secrets.token_hex(16), "seeds": [secrets.token_hex(32) for _ in IDENTITIES]},
        )
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise RuntimeError("Insecure session storage")
    record = json.loads(path.read_text(encoding="utf-8"))
    wallets = {
        uid: SimpleNamespace(
            hotkey=bt.sp_core.Keypair.create_from_seed(bytes.fromhex(record["seeds"][uid])),
            coldkey=None,
            coldkeypub=None,
        )
        for uid in IDENTITIES
    }
    return record["deployment"], wallets


def public_request(deployment, wallets):
    return {
        "deployment": deployment,
        "sessions": {uid: wallet.hotkey.ss58_address for uid, wallet in wallets.items()},
    }


def verify_authority(certificate, request):
    from gridflex.round_delegation import verify

    verify(certificate, IDENTITIES, request["sessions"], request["deployment"])


def make_solvers(wallets):
    return {
        uid: miner_service(wallets[uid], strategy, {wallets[0].hotkey.ss58_address})
        for uid, strategy in STRATEGIES.items()
    }


async def evaluate(
    observation, request, certificate, wallets, solvers, previous, settings=None, *, origin=None
):
    source = pinned_state(observation)
    if request != public_request(request["deployment"], wallets):
        raise ValueError("Session mapping changed")
    verify_authority(certificate, request)
    if previous and (
        previous.get("mode") != PROFILE or previous.get("deployment") != request["deployment"]
    ):
        raise ValueError("Unexpected checkpoint")
    if previous and source["block"] <= previous["block"]:
        return None
    sessions = request["sessions"]
    # The local scoring algorithms use a private roster. Keep session addresses
    # separate from the actual registered hotkeys in every persisted report.
    roster = {
        "mode": PROFILE,
        "network": "offchain",
        "netuid": 721,
        "block": source["block"],
        "participants": [
            {"uid": uid, "permit": uid == 0, "hotkey": sessions[uid]} for uid in IDENTITIES
        ],
    }
    book = restore_scores(previous, roster, history_policy={"duplicate_policy": EQUIVALENT_POLICY})
    result = await round_scores(
        None,
        PROFILE,
        721,
        wallets[0],
        book,
        settings=settings,
        state=roster,
        concurrency=2,
        peer_apps=solvers if origin is None else None,
        peers={uid: f"{origin}/miners/{uid}" for uid in STRATEGIES} if origin else None,
    )
    verify_authority(certificate, request)
    if not signed_pair(result, sessions) or "submission" in result:
        raise IncompleteRound(result, sessions)
    result.update(
        deployment=request["deployment"],
        history=dict(book.history),
        authorization=certificate,
        operator_count=1,
        transport="public-https" if origin else "private-asgi",
        chain_writes=False,
        observation={
            "network": "test",
            "netuid": 721,
            "block": source["block"],
            "registered": IDENTITIES,
            "observed_at": source["snapshot_at"],
        },
    )
    return result


def summary(result):
    return {
        "status": "signed",
        "mode": PROFILE,
        "chain_writes": False,
        "observed_testnet_block": result["block"],
        "evaluated_at": result["observed_at"],
        "verified_replies": len(result["ranking"]),
        "strategies": [r["dispatch"]["strategy"] for r in result["ranking"]],
        "feasible": [bool(r["report"]["valid"]) for r in result["ranking"]],
        "rss_mib": round(psutil.Process().memory_info().rss / 1024**2, 1),
    }


async def run(folder, *, public=False, origin=None):
    deployment, wallets = session_wallets(folder)
    request = public_request(deployment, wallets)
    blob = os.environ.get("GRIDFLEX_AUTHORIZATION")
    if not blob:
        # Pairing uses public data only. No private key is imported from an operator.
        print("GRIDFLEX_PAIR " + json.dumps(request, separators=(",", ":")), flush=True)
        while True:
            await asyncio.sleep(3600)
    cert = json.loads(blob)
    verify_authority(cert, request)
    apps = make_solvers(wallets)
    monitor = None
    if public:
        from scripts.live_status import LiveStatus
        from scripts.public_energy import PublicMonitor, serve

        monitor = PublicMonitor(
            LiveStatus(folder, cert), cert, "public-https" if origin else "private-asgi"
        )

    async def cycles():
        await run_cycles(folder / "last.json", request, cert, wallets, apps, monitor, origin)

    if public:
        await serve(apps, monitor, cycles)
    else:
        await cycles()


async def run_cycles(target, request, cert, wallets, apps, monitor, origin):
    # Store a single recoverable checkpoint. Settlements and public archives
    # remain entirely separate from this private worker.
    retrying = False
    retry_settings = None
    while True:
        delay = INTERVAL
        settings, retry_settings = retry_settings, None
        stage = "authorization"
        try:
            verify_authority(cert, request)
            stage = "observation"
            observed = await observe()
            if monitor:
                monitor.observed(pinned_state(observed))
            stage = "checkpoint"
            prior = json.loads(target.read_text(encoding="utf-8")) if target.exists() else None
            stage = "evaluation"
            async with asyncio.timeout(50):
                report = await evaluate(
                    observed, request, cert, wallets, apps, prior, settings, origin=origin
                )
            if report is not None:
                stage = "recording"
                save_json(target, report)
                if monitor:
                    await asyncio.to_thread(monitor.status.record, report)
                    monitor.recorded()
                print(json.dumps(summary(report)), flush=True)
            else:
                print(json.dumps({"status": "waiting-for-next-block"}), flush=True)
        except Exception as exc:
            expired = time.time() >= cert["expires_at"]
            transient = stage == "observation" and isinstance(exc, OSError)
            if stage == "evaluation" and isinstance(exc, IncompleteRound):
                transient = exc.settings is not None
            if monitor:
                if transient and not expired and isinstance(exc, IncompleteRound) and exc.advisory:
                    monitor.fallback(exc.advisory)
                else:
                    monitor.pause()
            # Discard the failed attempt. Re-read the permit and the last
            # committed scores, then issue a new synthetic challenge exactly once.
            if transient and not retrying and not expired:
                delay = RETRY_SECONDS
                if isinstance(exc, IncompleteRound):
                    retry_settings = exc.settings
            print(
                json.dumps(
                    {
                        "status": "paused",
                        "stage": stage,
                        "cause": type(exc).__name__,
                        "reason": exc.reason if isinstance(exc, IncompleteRound) else None,
                        "authorization_expired": expired,
                        "next_attempt_s": delay,
                    }
                ),
                flush=True,
            )
        retrying = delay == RETRY_SECONDS
        await asyncio.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="Expose the two signed services on 8080")
    parser.add_argument(
        "--origin",
        choices=["https://gridflex-energy.go.altare.global"],
        help="Use this worker's verified HTTPS origin for the validator's synthetic challenges",
    )
    args = parser.parse_args()
    if args.origin and not args.public:
        parser.error("--origin requires --public")
    os.umask(0o077)
    root = Path("/data/gridflex")
    if os.getuid() == 0:
        import pwd

        user = pwd.getpwnam("gridflex")
        root.mkdir(mode=0o700, exist_ok=True)
        if root.is_symlink():
            raise RuntimeError("Invalid data volume")
        os.chown(root, user.pw_uid, user.pw_gid)
        os.setgroups([])
        os.setgid(user.pw_gid)
        os.setuid(user.pw_uid)
    asyncio.run(run(root, public=args.public, origin=args.origin))


if __name__ == "__main__":
    main()
