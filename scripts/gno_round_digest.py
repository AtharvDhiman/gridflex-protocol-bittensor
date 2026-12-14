"""Print Gno.land Publish arguments from a measured Bittensor round JSON."""

import argparse
import hashlib
import json
from pathlib import Path

MODES = {"localnet": "bittensor-localnet", "public-testnet": "bittensor-testnet"}


def commitment(path):
    payload = path.read_bytes()
    row = json.loads(payload)
    if row.get("status") != "evaluated" or row.get("mode") not in MODES or not row.get("ranking"):
        raise ValueError("Supply an evaluated Bittensor localnet or public-testnet round record")
    if type(row.get("netuid")) is not int or not 1 <= row["netuid"] <= 65535:
        raise ValueError("Evidence NetUID outside supported bounds")
    if type(row.get("block")) is not int or row["block"] < 1:
        raise ValueError("Evidence block must be positive")
    return [
        MODES[row["mode"]],
        str(row["netuid"]),
        str(row["block"]),
        hashlib.sha256(payload).hexdigest(),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    for value in commitment(args.evidence):
        print(f"-args {value}")


if __name__ == "__main__":
    main()
