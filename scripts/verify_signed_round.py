"""Replay the signatures and dispatch scores from one archived synthetic round."""

import argparse
import json
from pathlib import Path

from gridflex.incentives import (
    DUPLICATE_POLICIES,
    EQUIVALENT_POLICY,
    WeightBook,
    audit_commitment,
    evaluate,
    fingerprint,
)
from gridflex.optimization import reference
from gridflex.protocol import WEIGHTS, Challenge, Dispatch
from gridflex.transport import PATH, RESPONSE_PATH


def require(condition, label):
    if not condition:
        raise ValueError(f"Round evidence mismatch ({label})")


def authenticate(transcript, validator, miner):
    """Validate the original bytes at challenge time, never as a fresh network request."""
    import bittensor as bt

    request = transcript["challenge"].encode()
    response = transcript["dispatch"].encode()
    challenge = Challenge.model_validate_json(request)
    require(challenge.integrity and challenge.created_at > 0, "challenge integrity")
    archive = bt.http_auth.InMemoryNonceStore()
    for headers, payload, path, sender, receiver in (
        (transcript["request_auth"], request, PATH, validator, miner),
        (transcript["response_auth"], response, RESPONSE_PATH, miner, validator),
    ):
        caller = bt.http_auth.verify(
            headers,
            payload,
            method="POST",
            path=path,
            self_hotkey_ss58=receiver,
            expected_crypto_type=bt.CRYPTO_SR25519,
            nonce_store=archive,
            now_ns=challenge.expires_at * 10**9,
            max_age=challenge.expires_at - challenge.created_at,
            allowed_skew=0,
        )
        require(caller.hotkey_ss58 == sender, "signer")
    dispatch = Dispatch.model_validate_json(response)
    require(
        dispatch.miner == miner
        and dispatch.challenge_hash == challenge.integrity
        and dispatch.challenge_id == challenge.challenge_id,
        "dispatch binding",
    )
    return challenge, dispatch


def replay(report, transcripts, *, duplicate_policy="observe"):
    """Single-round, default-metric, grid-connected evidence only. Pin the expected policy."""
    challenge = Challenge.model_validate(report["challenge"])
    require(report["status"] == "evaluated" and min(challenge.grid_kw) > 0, "round type")
    require(challenge.network_model is None and report["reward_weights"] == WEIGHTS, "policy")
    seed = int(report["revealed_seed"])
    require(audit_commitment(challenge.challenge_id, seed) == report["commitment"], "audit seed")
    book = WeightBook(duplicate_policy=duplicate_policy)
    require(book.policy() == report["history_policy"], "history policy")
    baseline, _, _ = reference(challenge, heavy=False)
    require(len(report["ranking"]) == len(transcripts) > 0, "transcript count")
    ranking = []
    for row in report["ranking"]:
        uid = row["uid"]
        signed, dispatch = authenticate(transcripts[str(uid)], report["hotkey"], row["hotkey"])
        require(signed == challenge and dispatch == Dispatch.model_validate(row["dispatch"]), "payload")
        result = evaluate(
            challenge, dispatch, baseline, row["verified_latency_ms"], [seed + i for i in range(4)]
        )
        require(row["response_signature_verified"] is True and result["report"]["valid"], "validity")
        require(all(row[k] == result[k] for k in result), "recomputed metrics")
        digest = fingerprint(dispatch)
        require(row.get("behavior_digest", digest) == digest, "behavior digest")
        ranking.append(
            {"uid": uid, "dispatch": dispatch.model_dump(), "behavior_digest": digest, **result}
        )
    groups = book.record_round(challenge, report["block"], ranking)
    if duplicate_policy == EQUIVALENT_POLICY:
        require(report.get("reward_groups") == groups, "reward groups")
    weights = book.weights(report["block"])
    require(weights == {int(k): v for k, v in report["proposed_weights"].items()}, "proposal")
    if "submission" in report:
        sub = report["submission"]
        require(
            all(
                report[k] == sub[k] for k in ("hotkey", "mode", "network", "netuid", "proposed_weights")
            ),
            "submission binding",
        )
    return {
        "challenge_id": challenge.challenge_id,
        "validator": report["hotkey"],
        "verified_signatures": 2 * len(transcripts),
        "verified_dispatches": len(weights),
        "recomputed_weights": weights,
        "latency_source": "operator-recorded",
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("transcripts", type=Path)
    cli.add_argument("--duplicate-policy", choices=DUPLICATE_POLICIES, default="observe")
    args = cli.parse_args()
    print(
        json.dumps(
            replay(
                json.loads(args.report.read_text(encoding="utf-8")),
                json.loads(args.transcripts.read_text(encoding="utf-8")),
                duplicate_policy=args.duplicate_policy,
            ),
            indent=2,
        )
    )
