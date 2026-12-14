"""Owner-gated subnet operations through the installed Bittensor v11 CLI."""

import argparse
import ipaddress
import shutil
import subprocess

from gridflex.chain import validate_netuid

OPERATIONS = {
    "cost": ("subnet", "create-cost"),
    "inspect": ("subnet", "show"),
    "activation-status": ("hparams", "check-start"),
    "register-subnet": ("subnet", "create"),
    "activate": ("hparams", "start"),
    "register-hotkey": ("subnet", "register"),
    "announce-endpoint": ("axon", "set"),
}
READ_ONLY = {"cost", "inspect", "activation-status"}
WITH_NETUID = set(OPERATIONS) - {"cost", "register-subnet"}


def command(args):
    argv = [
        "btcli",
        *OPERATIONS[args.operation],
        "--network",
        "test" if args.mode == "public-testnet" else "local",
        "--fallback-endpoints",
        "none",
    ]
    if args.operation in WITH_NETUID:
        # In btcli 11.3.11 only `subnet show` takes a positional NetUID here.
        netuid = str(validate_netuid(args.netuid))
        argv += [netuid] if args.operation == "inspect" else ["--netuid", netuid]
    if args.operation in READ_ONLY:
        if args.apply:
            raise ValueError("This operation is already read-only")
        return argv + ["--json"]
    if not args.wallet or not args.hotkey:
        raise ValueError("Select an owner-controlled wallet and hotkey")
    argv += ["--wallet", args.wallet, "--wallet-hotkey", args.hotkey]
    if args.wallet_path:
        argv += ["--wallet-path", args.wallet_path]
    if args.operation == "announce-endpoint":
        ip = ipaddress.ip_address(args.ip or "")
        acceptable = (
            (ip.is_global and not ip.is_multicast) if args.mode == "public-testnet" else ip.is_loopback
        )
        if not acceptable or args.port is None or not 1 <= args.port <= 65535:
            raise ValueError("Choose a valid IP and port for the selected network")
        argv += ["--ip", str(ip), "--port", str(args.port)]
    target = args.netuid if args.operation in WITH_NETUID else "new"
    required = f"{args.mode}:{args.operation}:{target}"
    if args.apply and args.confirm != required:
        raise ValueError(f"--apply requires --confirm {required} and owner approval")
    return argv if args.apply else argv + ["--dry-run"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=OPERATIONS)
    parser.add_argument("--mode", choices=["localnet", "public-testnet"], required=True)
    parser.add_argument("--netuid", type=int)
    parser.add_argument("--wallet")
    parser.add_argument("--hotkey")
    parser.add_argument("--wallet-path")
    parser.add_argument("--ip")
    parser.add_argument("--port", type=int)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        argv = command(args)
    except ValueError as error:
        parser.error(str(error))
    path = shutil.which(argv[0])
    if not path:
        parser.error("Install the pinned subnet dependency group to get btcli")
    raise SystemExit(subprocess.run([path, *argv[1:]], check=False).returncode)


if __name__ == "__main__":
    main()
