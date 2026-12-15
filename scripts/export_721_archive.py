"""Generate a one-time, insert-only SQL import for the public 721 archive.

Run in the subnet environment. This replays signed synthetic data offline.
It never contacts a database, loads a wallet or publishes live rounds.
"""

import argparse
import hashlib
import json
import uuid
from pathlib import Path

from gridflex.forecasting import KINDS, MODELS, metadata
from scripts.verify_signed_round import replay, require

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"


def inputs():
    def load(kind):
        return json.loads((BENCH / "testnet" / f"{kind}-721.json").read_text(encoding="utf8"))

    report, proof = load("round"), load("weights")
    replayed = replay(report, load("signatures"))
    submission = report["submission"]
    require(
        report["network"] == proof["network"] == "test"
        and report["mode"] == proof["mode"] == "public-testnet"
        and report["netuid"] == proof["netuid"] == 721
        and proof["verified"] is True
        and proof["receipt_matches"] is True
        and proof["status"] == "verified-reveal"
        and proof["signer"] == report["hotkey"]
        and proof["round_block"] == report["block"]
        and proof["extrinsic_hash"] == submission["extrinsic_hash"]
        and proof["extrinsic_id"] == submission["extrinsic_id"] == "8661150-0006"
        and proof["signed_round"] == json.loads(json.dumps(replayed)),
        "testnet archive",
    )
    models = metadata()
    require({item["id"] for item in models} == set(KINDS), "model registry")
    for item in models:
        raw = (MODELS / (item["id"] + ".onnx")).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == item["sha256"], "model digest")
    raw = (BENCH / "measured.json").read_bytes()
    measured = json.loads(raw)
    require(
        measured["provenance"] == "recorded-synthetic-benchmark"
        and len(measured["cases"]) == measured["scenario_count"],
        "benchmark provenance",
    )
    digest = hashlib.sha256(raw).hexdigest()
    return {
        "round": report,
        "receipt": proof,
        "models": models,
        "benchmark": {
            "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"urn:sha256:{digest}")),
            "sha256": digest,
            "source": "benchmarks/measured.json",
            "provenance": measured["provenance"],
            "scenario_count": measured["scenario_count"],
        },
    }


def sql():
    payload = json.dumps(inputs(), allow_nan=False, separators=(",", ":"))
    # Use a distinct dollar quote for the literal inside the anonymous block.
    require("$archive$" not in payload and "$import$" not in payload, "SQL delimiter")
    template = Path(__file__).with_suffix(".sql").read_text(encoding="utf8")
    return template.replace("__ARCHIVE_JSON__", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    content = sql()
    with output.open("x", encoding="utf8") as stream:
        stream.write(content)
