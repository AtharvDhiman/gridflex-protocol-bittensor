"""Publish a completed public-testnet round through an operator-approved HTTPS gateway."""

import argparse
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from gridflex.publication import PublishedRound, publication_mac


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proof", type=Path)
    parser.add_argument("--api", required=True)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--confirm")
    args = parser.parse_args()
    url = urlsplit(args.api)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.path not in ("", "/")
        or (url.username or url.password or url.query or url.fragment)
    ):
        parser.error("--api requires a credential-free HTTPS origin")
    proof = json.loads(args.proof.read_text(encoding="utf-8"))
    ranking = [
        {
            key: value
            for key, value in row.items()
            if key
            in (
                "uid",
                "hotkey",
                "reward",
                "dispatch",
                "report",
                "scores",
                "contributions",
                "latency_ms",
                "verified_latency_ms",
                "response_signature_verified",
                "error",
            )
        }
        for row in proof["ranking"]
    ]
    data = PublishedRound.model_validate(
        {
            **{key: proof[key] for key in PublishedRound.model_fields if key in proof},
            "ranking": ranking,
        }
    )
    if not args.send:
        print(
            json.dumps(
                {"status": "validated", "challenge": data.challenge.challenge_id, "netuid": data.netuid}
            )
        )
        return
    token = os.environ.get("GRIDFLEX_ROUND_PUBLISH_TOKEN", "")
    if len(token) < 32 or args.confirm != f"public-testnet:{data.netuid}":
        parser.error("--send requires the publication key and exact --confirm public-testnet:NETUID")
    stamp = str(int(time.time()))
    payload = data.model_dump_json(exclude_none=True).encode()
    response = httpx.post(
        args.api.rstrip("/") + "/api/v1/network/round-publications",
        content=payload,
        timeout=15,
        headers={
            "Content-Type": "application/json",
            "X-Gridflex-Timestamp": stamp,
            "X-Gridflex-Signature": publication_mac(token, stamp, payload),
        },
    )
    response.raise_for_status()
    print(json.dumps(response.json()))


if __name__ == "__main__":
    main()
