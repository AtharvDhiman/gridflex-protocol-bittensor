"""Independent verification against a finalized Bittensor block."""

import re
import time
from math import isfinite

from gridflex.chain import require_network, validate_netuid

DIRECT = {"set_weights", "set_mechanism_weights"}
COMMIT = {"commit_timelocked_weights", "commit_timelocked_mechanism_weights"}
EXTRINSIC = re.compile(r"([1-9][0-9]{0,11})-([0-9]{1,6})")
HASH = re.compile(r"0x[0-9a-fA-F]{64}")
TOLERANCE = 0.0001


def signer_of(extrinsic):
    address = extrinsic.get("address") or extrinsic.get("account_id")
    if isinstance(address, dict):
        address = address.get("Id")
    return address


def receipt_checks(block, events, number, index, proof):
    if not block or block.number != number or block.hash != proof["block_hash"]:
        return None, "block-mismatch"
    if index >= len(block.extrinsics) or not isinstance(block.extrinsics[index], dict):
        return None, "extrinsic-unavailable"
    extrinsic = block.extrinsics[index]
    if signer_of(extrinsic) != proof["hotkey"]:
        return None, "signer-mismatch"
    if proof.get("extrinsic_hash") and extrinsic.get("extrinsic_hash") != proof["extrinsic_hash"]:
        return None, "extrinsic-hash-mismatch"
    call = extrinsic.get("call", {})
    action = call.get("call_function")
    args = {item["name"]: item["value"] for item in call.get("call_args", [])}
    expected = COMMIT if proof["commit_reveal"] else DIRECT
    if (
        call.get("call_module") != "SubtensorModule"
        or action not in expected
        or args.get("netuid") != proof["netuid"]
        or args.get("mecid", 0) != 0
    ):
        return None, "call-mismatch"
    system = {
        event.get("event_id")
        for event in events
        if event.get("phase") == "ApplyExtrinsic"
        and event.get("extrinsic_idx") == index
        and event.get("module_id") == "System"
    }
    if system != {"ExtrinsicSuccess"}:
        return None, "execution-unverified"
    return {
        "extrinsic_hash": extrinsic.get("extrinsic_hash"),
        "signer": signer_of(extrinsic),
        "call": action,
        "args": args,
    }, None


def normalize(weights):
    if not weights or any(not isfinite(weight) or weight <= 0 for weight in weights.values()):
        raise ValueError("Expected positive finite weights")
    peak = max(weights.values())
    scaled = {uid: weight / peak for uid, weight in weights.items()}
    total = sum(scaled.values())
    return {uid: weight / total for uid, weight in scaled.items()}


def weight_delta(expected, observed):
    observed = {uid: weight for uid, weight in observed.items() if weight > 0}
    if expected.keys() != observed.keys() or any(not isfinite(w) for w in observed.values()):
        return None
    return max(abs(expected[uid] - observed[uid]) for uid in expected)


async def verify_weight_evidence(chain, submission):
    mode = submission["mode"]
    require_network(chain, mode)
    netuid = validate_netuid(submission["netuid"])
    match = EXTRINSIC.fullmatch(submission["extrinsic_id"])
    if not match or not HASH.fullmatch(submission["block_hash"]):
        raise ValueError("Invalid extrinsic ID or block hash")
    if not isinstance(submission["commit_reveal"], bool) or submission.get("network") != chain.network:
        raise ValueError("Receipt network or commit-reveal flag does not match the verification target")
    block_number, index = (int(value) for value in match.groups())
    expected = normalize({int(uid): float(w) for uid, w in submission["proposed_weights"].items()})
    finalized = await chain.finalized_block()
    report = {
        "mode": mode,
        "network": chain.network,
        "netuid": netuid,
        "receipt_block": block_number,
        "finalized_block": finalized,
        "extrinsic_id": submission["extrinsic_id"],
        "verified_at": time.time(),
        "verified": False,
        "receipt_matches": False,
    }
    if finalized < block_number:
        return {**report, "status": "pending-finality"}
    pinned = await chain.block_info(block_number)
    events = await chain.query(("System", "Events"), block=block_number)
    receipt, error = receipt_checks(pinned, events, block_number, index, submission)
    if not receipt:
        return {**report, "status": error}
    report.update(
        receipt_matches=True,
        receipt_block_hash=pinned.hash,
        signer=receipt["signer"],
        extrinsic_hash=receipt["extrinsic_hash"],
        call=receipt["call"],
    )
    graph = await chain.subnets.metagraph(netuid, commitments=False, block=block_number)
    validator = (
        next(
            (
                row
                for row in graph.neurons
                if row.hotkey == submission["hotkey"] and row.validator_permit
            ),
            None,
        )
        if graph
        else None
    )
    if validator is None or validator.uid != submission["uid"]:
        return {**report, "status": "validator-identity-unverified"}
    report["validator_uid"] = validator.uid
    if submission["commit_reveal"]:
        # Identical current weights can predate an encrypted commit. Keep receipt and reveal distinct.
        return {
            **report,
            "status": "commit-finalized-reveal-unverified",
            "reveal_round": receipt["args"].get("reveal_round"),
        }
    args = receipt["args"]
    dests, weights = args.get("dests", []), args.get("weights", [])
    if len(dests) != len(weights) or len(set(dests)) != len(dests):
        return {**report, "status": "signed-weights-invalid"}
    signed = normalize(dict(zip(dests, weights)))
    signed_delta = weight_delta(expected, signed)
    observed = (await chain.weights.weights(netuid, block=block_number)).get(validator.uid, {})
    chain_delta = weight_delta(signed, observed)
    verified = (
        signed_delta is not None
        and chain_delta is not None
        and max(
            signed_delta,
            chain_delta,
        )
        <= TOLERANCE
    )
    return {
        **report,
        "verified": verified,
        "status": "verified" if verified else "weight-mismatch",
        "observed_normalized_weights": observed,
        "verification_block": block_number,
        "proposal_max_absolute_delta": signed_delta,
        "chain_max_absolute_delta": chain_delta,
    }
