"""Sign a local public session request for private, off-chain GridFlex testnet rounds."""

import argparse
import json
import re
from pathlib import Path

from gridflex.chain import wallet_for
from gridflex.round_delegation import MAX_DAYS, issue, parse_request
from scripts.hosted_721 import IDENTITIES


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate public request field")
    return result


def _name(value):
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}", value):
        raise argparse.ArgumentTypeError("Use a wallet or hotkey name without path components")
    return value


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("request_file", nargs="?", type=Path)
    source.add_argument("--request", type=Path)
    cli.add_argument("--wallet", required=True, type=_name)
    cli.add_argument("--wallet-path", required=True, type=Path)
    roles = ("validator", "miner1", "miner2")
    for role in roles:
        cli.add_argument(f"--{role}", required=True, type=_name, metavar="HOTKEY")
        cli.add_argument(f"--{role}-wallet", type=_name, metavar="WALLET")
    cli.add_argument("--confirm", required=True, choices=["test:721:offchain"])
    cli.add_argument("--output", required=True, type=Path, help="New public certificate file")
    cli.add_argument("--days", type=int, default=MAX_DAYS)
    args = cli.parse_args(argv)
    if not 1 <= args.days <= MAX_DAYS:
        cli.error("Duration must be 1–90 days")
    try:
        root = args.wallet_path.expanduser().resolve()
        request = (args.request or args.request_file).expanduser().resolve()
        output = args.output.expanduser()
        if request.is_relative_to(root) or output.resolve().is_relative_to(root):
            cli.error("Keep public request and certificate files outside the wallet directory")
        if output.exists() or output.is_symlink() or not output.parent.is_dir():
            cli.error("Choose a new certificate file in an existing directory")
        if not request.is_file():
            cli.error("Expected a local public request file")
        with request.open("rb") as handle:
            raw = handle.read(4097)
        if len(raw) > 4096:
            cli.error("Public request must be at most 4096 bytes")
        deployment, sessions = parse_request(
            json.loads(raw.decode("utf-8"), object_pairs_hook=_unique), IDENTITIES
        )
    except (OSError, ValueError, RuntimeError):
        cli.error("Invalid public request or local path")

    try:
        wallets = {
            uid: wallet_for(
                getattr(args, role + "_wallet") or args.wallet, getattr(args, role), str(root)
            )
            for uid, role in enumerate(roles)
        }
        certificate = issue(wallets, IDENTITIES, sessions, deployment, days=args.days)
    except Exception:
        # SDK errors may contain local paths or sensitive input.
        cli.error("Signing failed. Check the three registered test hotkeys locally")
    try:
        with output.open("x", encoding="utf-8") as handle:
            json.dump(certificate, handle, sort_keys=True, indent=2)
            handle.write("\n")
    except OSError:
        cli.error("Could not create the public certificate file")
    print("Created a public certificate for private GridFlex dispatch rounds on testnet 721.")


if __name__ == "__main__":
    main()
