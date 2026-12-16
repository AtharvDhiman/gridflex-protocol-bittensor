import json
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from gridflex.optimization import baseline, reference
from neurons import validator


BASE = [
    "validator",
    "--mode",
    "public-testnet",
    "--netuid",
    "721",
    "--wallet",
    "fixture",
    "--hotkey",
    "fixture",
]
PEER = ["--peer", "1=https://first.invalid"]


@pytest.fixture
def trial(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("BITTENSOR_VALIDATOR_INTERVAL", raising=False)
    monkeypatch.setenv("GRIDFLEX_ROUND_LEDGER", "normal.db")
    state = {
        "mode": "public-testnet",
        "network": "test",
        "netuid": 721,
        "block": 123,
        "snapshot_at": 1000,
        "participants": [
            {
                "uid": uid,
                "hotkey": f"fixture{uid}",
                "permit": uid in (0, 4),
                "ip": "advertised.invalid",
                "port": 9000,
            }
            for uid in range(5)
        ],
    }
    wallet = SimpleNamespace(hotkey=SimpleNamespace(ss58_address="fixture0"))
    monkeypatch.setattr(validator, "wallet_for", Mock(return_value=wallet))
    monkeypatch.setattr(validator, "client_for", MagicMock())
    monkeypatch.setattr(validator, "snapshot", AsyncMock(return_value=state))
    monkeypatch.setattr(validator.httpx, "AsyncClient", MagicMock())
    monkeypatch.setattr(validator, "secrets", SimpleNamespace(randbits=lambda bits: 1))
    monkeypatch.setattr(validator, "reference", lambda challenge: reference(challenge, heavy=False))
    for name in ("RoundLedger", "settle", "peer_url", "restore_scores"):
        monkeypatch.setattr(validator, name, Mock(side_effect=AssertionError(name)))

    async def reply(client, signer, origin, hotkey, challenge, *, transcript):
        dispatch = baseline(challenge).model_copy(
            update={"miner": hotkey, "challenge_hash": challenge.integrity}
        )
        return dispatch, 10, None

    monkeypatch.setattr(validator, "query", AsyncMock(side_effect=reply))

    def run(*flags):
        monkeypatch.setattr(sys, "argv", [*BASE, "--only-peers", *flags])
        validator.main()

    return run


def test_trial_targets_only_explicit_uids_and_isolates_results(trial, tmp_path, capsys):
    trial(*PEER, "--peer", "3=https://third.invalid")
    assert [(c.args[2], c.args[3]) for c in validator.query.await_args_list] == [
        ("https://first.invalid", "fixture1"),
        ("https://third.invalid", "fixture3"),
    ]
    validator.httpx.AsyncClient.assert_called_once()
    assert validator.httpx.AsyncClient.call_args.kwargs["follow_redirects"] is False
    assert validator.httpx.AsyncClient.call_args.kwargs["trust_env"] is False
    paths = [tmp_path / json.loads(capsys.readouterr().out)["evidence"]]
    trial(*PEER)
    paths.append(tmp_path / json.loads(capsys.readouterr().out)["evidence"])
    assert paths[0] != paths[1]
    assert set(tmp_path.rglob("*.json")) == set(paths)
    for path, uids in zip(paths, ([1, 3], [1])):
        assert path.parent == tmp_path / ".runtime" / "trials"
        report = json.loads(path.read_text())
        assert report["mode"] == "offchain-trial" and report["network"] == "offchain"
        assert report["chain_writes"] is False and report["observation"]["network"] == "test"
        assert report["trial_uids"] == [r["uid"] for r in report["ranking"]] == uids
        assert set(report["trial_weights"]) == set(map(str, uids))
        assert {"proposed_weights", "score_hotkeys", "history", "submission"}.isdisjoint(report)
        assert ".invalid" not in path.read_text()


@pytest.mark.parametrize(
    "flags",
    [
        [],
        [*PEER, "--submit", "--confirm", "public-testnet:721"],
        [*PEER, "--interval", "30"],
        [*PEER, "--evidence", "normal.json"],
        [*PEER, "--ledger", "normal.db"],
        [*PEER, *PEER],
        ["--peer", "1=http://first.invalid"],
        ["--peer", "1=https://first.invalid/v1"],
    ],
)
def test_invalid_trial_rejected_before_wallet_or_rpc(trial, flags):
    with pytest.raises(SystemExit) as error:
        trial(*flags)
    assert error.value.code == 2
    validator.wallet_for.assert_not_called()
    validator.client_for.assert_not_called()


@pytest.mark.parametrize("uid", [0, 4, 99])
def test_self_other_validator_or_missing_miner_stops_entire_group(trial, uid):
    with pytest.raises(ValueError, match="registered non-validator"):
        trial(*PEER, "--peer", f"{uid}=https://another.invalid")
    validator.query.assert_not_awaited()


def test_validator_permit_required_even_for_trials(trial):
    validator.snapshot.return_value["participants"][0]["permit"] = False
    with pytest.raises(ValueError, match="not permitted"):
        trial(*PEER)
    validator.query.assert_not_awaited()


def test_unavailable_miner_never_triggers_fallback(trial, tmp_path):
    validator.query.side_effect = None
    validator.query.return_value = (None, 2200, "TimeoutError")
    trial(*PEER)
    validator.query.assert_awaited_once()
    report = json.loads(next(tmp_path.rglob("*.json")).read_text())
    assert not report["trial_weights"]
    assert report["ranking"][0]["error"] == "TimeoutError"


def test_normal_validator_defaults_unchanged(trial, monkeypatch):
    monkeypatch.setattr(sys, "argv", [*BASE, *PEER])
    start = AsyncMock()
    monkeypatch.setattr(validator, "main_async", start)
    validator.main()
    args = start.await_args.args[0]
    assert args.only_peers is False and args.ledger == "normal.db"
    assert args.evidence == ".runtime/validator.json" and args.interval == 0
    assert args.peers == {1: "https://first.invalid"}
