from types import SimpleNamespace

import pytest

from scripts.subnet_lifecycle import command


@pytest.mark.parametrize(
    ("operation", "subcommand", "target"),
    [
        ("cost", ["subnet", "create-cost"], []),
        ("inspect", ["subnet", "show"], ["17"]),
        ("activation-status", ["hparams", "check-start"], ["--netuid", "17"]),
    ],
)
def test_read_only_testnet_cli_arguments(operation, subcommand, target):
    args = SimpleNamespace(operation=operation, mode="public-testnet", netuid=17, apply=False)
    assert command(args) == [
        "btcli",
        *subcommand,
        "--network",
        "test",
        "--fallback-endpoints",
        "none",
        *target,
        "--json",
    ]
    args.apply = True
    with pytest.raises(ValueError, match="read-only"):
        command(args)


@pytest.mark.parametrize(
    ("operation", "target"),
    [
        ("register-subnet", []),
        ("register-hotkey", ["--netuid", "17"]),
        ("activate", ["--netuid", "17"]),
        ("announce-endpoint", ["--netuid", "17"]),
    ],
)
def test_mutation_previews_use_named_netuid_only_for_existing_subnets(operation, target):
    args = SimpleNamespace(
        operation=operation,
        mode="localnet",
        netuid=17,
        apply=False,
        wallet="owner",
        hotkey="test",
        wallet_path=None,
        ip="127.0.0.1",
        port=9000,
    )
    argv = command(args)
    assert argv[argv.index("none") + 1 : argv.index("--wallet")] == target
    assert argv[-1] == "--dry-run"
    assert "--yes" not in argv
