"""Read-only health check for the public GridFlex worker.

Run with python -m scripts.check_live_energy. The validator reports signature
verification here. This monitor never obtains private transcripts or signs calls.
"""

import http.client
import json
import math
import sys
import time
from contextlib import closing
from pathlib import Path

HOST = "gridflex-energy.go.altare.global"
RECEIPTS = Path(__file__).resolve().parents[1] / "benchmarks" / "testnet"
STRATEGIES = {1: "LinearDispatch", 2: "PowerX"}
# Public addresses of the paired volume. Re-pin after a verified host rotation.
SESSIONS = {
    0: "5DiMUS6L4eG6sa6kfp3wP1R8huhxEw5WMPm4qFGLSdSRgPDo",
    1: "5F1y64WmvtTZn1mYYiPKC2SjgQH6pqvRDP8UWjPS4DeaSJYM",
    2: "5DCZ4KLtnoyyr2EiUXQ2J1iwYS3Egbn5iBqzDaQN92UPm9Gt",
}


class CheckFailed(Exception):
    """Only fixed messages and known routes are safe to print in a public job."""


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def registered():
    deploy = json.loads((RECEIPTS / "deployment-721.json").read_text(encoding="utf-8"))
    weights = json.loads((RECEIPTS / "weights-721.json").read_text(encoding="utf-8"))
    keys = {0: weights["signer"], **{m["uid"]: m["hotkey"] for m in deploy["miners"]}}
    require(
        deploy["netuid"] == weights["netuid"] == 721
        and deploy["network"] == weights["network"] == "test"
        and weights["validator_uid"] == 0
        and weights["verified"] is True
        and set(keys) == set(SESSIONS)
        and len(set(keys.values()) | set(SESSIONS.values())) == 6,
        "Unexpected testnet identity records",
    )
    return keys


def _request(path):
    # Fixed HTTPS origin, no credential sources, cookies or redirect following.
    with closing(http.client.HTTPSConnection(HOST, timeout=12)) as conn:
        conn.request("GET", path, headers={"Accept": "application/json", "Cache-Control": "no-cache"})
        response = conn.getresponse()
        require(response.status == 200, f"{path} returned HTTP {response.status}")
        require(response.headers.get_content_type() == "application/json", f"{path} expected JSON")
        raw = response.read(65_537)
        require(len(raw) <= 65_536, f"{path} response too large")
        data = json.loads(raw)
        require(type(data) is dict, f"{path} expected a JSON object")
        return data


def fetch(path):
    """One retry for an interrupted connection. HTTP and validation failures stand."""
    try:
        try:
            return _request(path)
        except (TimeoutError, ConnectionError, http.client.IncompleteRead) as exc:
            print(
                f"::warning::{path} interrupted ({type(exc).__name__}), retrying once", file=sys.stderr
            )
            time.sleep(2)
            return _request(path)
    except (OSError, http.client.HTTPException, ValueError, RecursionError) as exc:
        raise CheckFailed(f"{path} request or decoding failed ({type(exc).__name__})") from None


def check(get=fetch):
    keys = registered()
    ready = get("/health/ready")
    require(ready.get("status") == "ready", "Worker is not ready")
    for uid, strategy in STRATEGIES.items():
        miner = get(f"/miners/{uid}/health/ready")
        require(
            miner.get("status") == "ready"
            and miner.get("strategy") == strategy
            and miner.get("hotkey") == SESSIONS[uid],
            f"Miner {uid} readiness or session mismatch",
        )

    live = get("/v1/live")
    require(
        live.get("status") == "online"
        and type(live.get("schema")) is int
        and live["schema"] == 1
        and live.get("netuid") == 721
        and live.get("mode") == "offchain-delegated"
        and live.get("transport") == "public-https"
        and live.get("chain_writes") is False
        and type(live.get("operator_count")) is int
        and live["operator_count"] == 1
        and live.get("interval_s") == 180,
        "Unexpected worker status, transport or scope",
    )
    now = time.time()
    server = live.get("server_time")
    require(
        number(server) and abs(now - server) <= 60, "Worker clock or cached response outside tolerance"
    )
    validator = live["validator"]
    expiry = validator.get("expires_at")
    require(
        type(validator.get("uid")) is int
        and validator["uid"] == 0
        and validator.get("permit") is True
        and validator.get("hotkey") == keys[0]
        and validator.get("session") == SESSIONS[0],
        "Validator permit or identity mismatch",
    )
    require(
        type(expiry) is int and max(server, now) < expiry <= server + 90 * 86400,
        "Expired or invalid validator authorization",
    )
    latest = live.get("last_round")
    require(type(latest) is dict, "Missing signed round")
    evaluated = latest.get("evaluated_at")
    require(
        number(evaluated)
        and 0 <= server - evaluated < 3 * live["interval_s"]
        and max(now, server) - evaluated < 3 * live["interval_s"],
        "Stale or future signed round",
    )
    rows = latest.get("miners")
    require(
        type(latest.get("block")) is int
        and latest["block"] > 0
        and latest.get("verified_replies") == 2
        and type(rows) is list
        and len(rows) == 2
        and all(type(m.get("uid")) is int for m in rows)
        and {m["uid"] for m in rows} == set(STRATEGIES),
        "Expected a verified reply from each miner",
    )
    for row in rows:
        uid = row["uid"]
        require(
            row.get("strategy") == STRATEGIES[uid]
            and row.get("hotkey") == keys[uid]
            and row.get("session") == SESSIONS[uid],
            f"Miner {uid} identity mismatch",
        )
        require(
            all(number(row.get(k)) and 0 <= row[k] <= 1 for k in ("reward", "weight"))
            and number(row.get("latency_ms"))
            and 0 <= row["latency_ms"] <= 8000
            and type(row.get("valid")) is bool
            and (row["valid"] or row["reward"] == row["weight"] == 0),
            f"Miner {uid} score, latency or feasibility mismatch",
        )
    total = sum(row["weight"] for row in rows)
    expected = 1.0 if any(row["reward"] > 0 for row in rows) else 0.0
    require(math.isclose(total, expected, abs_tol=1e-8), "Proposed weights do not normalize")
    return latest["block"], int(server - evaluated), (expiry - server) / 86400


def main():
    try:
        block, age, days = check()
    except CheckFailed as exc:
        print(f"GridFlex health check failed: {exc}", file=sys.stderr)
        return 1
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError, OSError):
        print("GridFlex health check failed: malformed response or local record", file=sys.stderr)
        return 1
    print(
        f"NetUID 721 | public HTTPS | validator reports 2 verified replies | "
        f"observed block {block} | round age {age}s | authorization {days:.1f} days left | no chain writes"
    )
    if days <= 14:
        print("::warning::Renew the delegated GridFlex authorization within 14 days.")
    if days <= 7:
        print(
            "GridFlex authorization expires in 7 days or less. Renew from the owner PC.", file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
