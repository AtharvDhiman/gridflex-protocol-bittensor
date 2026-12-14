"""Independent verification against a finalized Bittensor block."""

import re
import time
from hashlib import blake2b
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
    # The first transaction from a hotkey may also emit System.NewAccount.
    outcomes = [
        event.get("event_id")
        for event in events
        if event.get("phase") == "ApplyExtrinsic"
        and event.get("extrinsic_idx") == index
        and event.get("module_id") == "System"
        and event.get("event_id") in {"ExtrinsicSuccess", "ExtrinsicFailed"}
    ]
    if outcomes != ["ExtrinsicSuccess"]:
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
    if any(not isfinite(w) or w < 0 for w in observed.values()):
        return None
    observed = {uid: weight for uid, weight in observed.items() if weight > 0}
    if expected.keys() != observed.keys():
        return None
    return max(abs(expected[uid] - observed[uid]) for uid in expected)


def commit_hash(ciphertext):
    if not isinstance(ciphertext, str) or not re.fullmatch(r"0x(?:[a-fA-F0-9]{2})+", ciphertext):
        return None
    return "0x" + blake2b(bytes.fromhex(ciphertext[2:]), digest_size=32).hexdigest()


def reveal_events(events, netuid, uid, signer):
    """The automatic reveal has no extrinsic and carries no ciphertext digest."""

    def positions(name, attributes):
        return [
            i
            for i, event in enumerate(events)
            if event.get("module_id") == "SubtensorModule"
            and event.get("event_id") == name
            and tuple(event.get("attributes", ())) == attributes
        ]

    updates = positions("WeightsSet", (netuid, uid))
    reveals = positions("TimelockedWeightsRevealed", (netuid, signer))
    if len(updates) != 1 or reveals != [updates[0] + 1]:
        return None
    if any(
        events[i].get("phase") != "Initialization" or events[i].get("extrinsic_idx") is not None
        for i in updates + reveals
    ):
        return None
    return {"weights_set": updates[0], "timelocked_weights_revealed": reveals[0]}


async def verify_reveal(chain, report, receipt, index, events, expected):
    # Subtensor v502 binds a commit to a digest in the indexed inclusion event.
    # Link the hashless reveal via the last finalized state containing that exact
    # queue entry. Never accept a matching row by itself, even if the queue is empty.
    signer, uid = report["signer"], report["validator_uid"]
    netuid, start, end = report["netuid"], report["receipt_block"], report["finalized_block"]
    args = receipt["args"]
    digest, drand = commit_hash(args.get("commit")), args.get("reveal_round")
    report.update(status="commit-finalized-reveal-unverified", reveal_round=drand)
    if not digest or type(drand) is not int or drand <= 0:
        return report
    commits = [
        tuple(e.get("attributes", ()))
        for e in events
        if e.get("phase") == "ApplyExtrinsic"
        and e.get("extrinsic_idx") == index
        and e.get("module_id") == "SubtensorModule"
        and e.get("event_id") == "TimelockedWeightsCommitted"
    ]
    if commits != [(signer, netuid, digest, drand)]:
        return {**report, "status": "commit-event-mismatch"}
    report.update(commit_hash=digest)

    def matches(row):
        return (
            row.get("hotkey") == signer
            and row.get("commit_block") == start
            and row.get("reveal_round") == drand
            and commit_hash(row.get("ciphertext")) == digest
        )

    async def queued(block):
        return await chain.weights.timelocked_weight_commits(netuid, block=block)

    original = await queued(start)
    epochs = [epoch for epoch, rows in original.items() for row in rows if matches(row)]
    if len(epochs) != 1:
        return {**report, "status": "commit-queue-mismatch"}
    epoch = epochs[0]
    report.update(commit_epoch=epoch)

    async def pending(block):
        return any(matches(row) for row in (await queued(block)).get(epoch, []))

    if end == start or await pending(end):
        return {**report, "status": "commit-finalized-pending-reveal"}
    # Epoch processing and Drand pulses can be deferred. The removal height is
    # determined by historical membership, not a wall-clock or tempo estimate.
    lo, hi = start, end
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if await pending(mid):
            lo = mid
        else:
            hi = mid
    candidates = [r for r in (await queued(lo)).get(epoch, []) if r.get("hotkey") == signer]
    if len(candidates) != 1 or not matches(candidates[0]):
        return {**report, "status": "ambiguous-reveal"}
    reveal = await chain.block_info(hi)
    if not reveal or reveal.number != hi or not HASH.fullmatch(reveal.hash):
        return {**report, "status": "reveal-block-unavailable"}
    report.update(verification_block=hi, verification_block_hash=reveal.hash)
    current = await chain.query(("SubtensorModule", "SubnetEpochIndex"), [netuid], block=hi)
    period = await chain.query(("SubtensorModule", "RevealPeriodEpochs"), [netuid], block=hi)
    if epoch + period != current:
        return {**report, "status": "reveal-epoch-mismatch"}
    positions = reveal_events(await chain.query(("System", "Events"), block=hi), netuid, uid, signer)
    if not positions:
        return {**report, "status": "reveal-events-unverified"}
    registered = await chain.query(("SubtensorModule", "Uids"), [netuid, signer], block=hi)
    if registered != uid:
        return {**report, "status": "reveal-identity-mismatch"}
    observed = (await chain.weights.weights(netuid, block=hi)).get(uid, {})
    delta = weight_delta(expected, observed)
    verified = delta is not None and delta <= TOLERANCE
    return {
        **report,
        "status": "verified-reveal" if verified else "weight-mismatch",
        "verified": verified,
        "reveal_epoch": current,
        "reveal_event_positions": positions,
        "observed_normalized_weights": observed,
        "proposal_max_absolute_delta": delta,
    }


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
        return await verify_reveal(chain, report, receipt, index, events, expected)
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
