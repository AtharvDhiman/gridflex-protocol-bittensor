"""Build the public, recorded replay dataset offline from checked-in evidence."""

import argparse
import json
from pathlib import Path

from apps.api.main import (
    RECORDED_ROUND,
    RECORDED_TESTNET_ROUND,
    TESTNET_ARCHIVE_CONTEXT,
    ArchivedSubmission,
)
from gridflex.adversarial import CASES
from gridflex.ledger import summarize_round
from gridflex.protocol import Challenge
from gridflex.publication import PublishedRound, RankedResponse
from gridflex.scenarios import ScenarioSettings

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "apps/web/public/browser-archive.json"


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _fields(model, data):
    return {key: data[key] for key in model.model_fields if key in data}


def _record(source, mode, network, netuid):
    if (source["mode"], source["network"], source["netuid"], source["status"]) != (
        mode,
        network,
        netuid,
        "evaluated",
    ):
        raise ValueError("Unexpected archived round scope")
    fields = _fields(PublishedRound, source)
    fields["ranking"] = [_fields(RankedResponse, row) for row in source["ranking"]]
    if mode == "public-testnet":
        return PublishedRound.model_validate(fields).model_dump(mode="json", exclude_none=True)
    # The older local capture predates the publication schema. Keep the same
    # optional fields as the local API and reject unexpected nested payloads.
    Challenge.model_validate(fields["challenge"])
    ScenarioSettings.model_validate(fields["settings"])
    for row in fields["ranking"]:
        RankedResponse.model_validate(row)
    if source.get("submission") is not None:
        raise ValueError("The recorded local evaluation has no settlement")
    return fields


def _public_record(report, deployment, proof):
    scope = ("public-testnet", "test", 721)
    record = _record(report, *scope)
    submission = report["submission"]
    signed = proof["signed_round"]
    if any(
        (item["mode"], item["network"], item["netuid"]) != scope
        for item in (deployment, proof, submission)
    ):
        raise ValueError("Mismatched public evidence scope")
    miners = {peer["uid"]: peer["hotkey"] for peer in deployment["miners"]}
    if not (
        proof["verified"] is True
        and proof["receipt_matches"] is True
        and proof["status"] == submission["verification"] == "verified-reveal"
        and submission["status"] == "submitted"
        and submission["success"] is True
        and proof["extrinsic_id"] == submission["extrinsic_id"]
        and proof["extrinsic_hash"] == submission["extrinsic_hash"]
        and proof["receipt_block_hash"] == submission["block_hash"]
        and proof["verification_block"] == submission["verification_block"]
    ):
        raise ValueError("Recorded submission does not match the verified receipt")
    if not (
        deployment["first_emission_block"] <= proof["round_block"] == record["block"]
        and record["block"]
        <= proof["receipt_block"]
        < proof["verification_block"]
        <= proof["finalized_block"]
    ):
        raise ValueError("Inconsistent deployment, round and receipt heights")
    if not (
        deployment["owner_uid"] == submission["uid"] == proof["validator_uid"]
        and proof["signer"] == signed["validator"] == submission["hotkey"] == record["hotkey"]
        and signed["challenge_id"] == record["challenge"]["challenge_id"]
        and signed["recomputed_weights"] == submission["proposed_weights"] == record["proposed_weights"]
        and miners == {row["uid"]: row["hotkey"] for row in record["ranking"]}
    ):
        raise ValueError("Recorded dispatch does not match deployment and weight evidence")
    receipt = _fields(ArchivedSubmission, submission)
    record["submission"] = ArchivedSubmission.model_validate(receipt).model_dump(exclude_none=True)
    return record


def build_archive(root=ROOT):
    local = _record(_load(root / RECORDED_ROUND), "localnet", "local", 2)
    public = _public_record(
        _load(root / RECORDED_TESTNET_ROUND),
        _load(root / "benchmarks/testnet/deployment-721.json"),
        _load(root / "benchmarks/testnet/weights-721.json"),
    )
    cases = [row["case"] for row in _load(root / "apps/web/public/benchmarks.json")["adversarial"]]
    if cases != list(CASES):
        raise ValueError("Recorded check catalogue differs from API")
    index = {"status": "recorded", "mode": "public-demo", "rounds": [], "next_offset": None}
    details = {}
    for record in sorted((local, public), key=lambda row: row["observed_at"], reverse=True):
        summary = summarize_round(record, "recorded")
        detail = summarize_round(record, "recorded", detail=True)
        if record["mode"] == "public-testnet":
            summary["archive_context"] = detail["archive_context"] = TESTNET_ARCHIVE_CONTEXT
        challenge_id = summary["challenge_id"]
        if challenge_id in details:
            raise ValueError("Ambiguous archived challenge")
        index["rounds"].append(summary)
        details[challenge_id] = detail
    return {"index": index, "details": details, "cases": cases}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=OUTPUT)
    output = cli.parse_args().output
    payload = json.dumps(build_archive(), allow_nan=False, separators=(",", ":"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(payload + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote recorded rounds and check catalogue to {output}")


if __name__ == "__main__":
    main()
