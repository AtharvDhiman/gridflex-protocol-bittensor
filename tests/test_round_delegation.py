"""Use only fresh in-memory development keypairs. No wallet files or RPC calls."""

import json
import secrets
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from gridflex.round_delegation import issue, parse_request, verify
from scripts import issue_delegation as cli

bt = pytest.importorskip("bittensor")
NOW = 1_800_000_000
DAY = 86_400


def key():
    return bt.sp_core.Keypair.create_from_seed(secrets.token_bytes(32), crypto_type=bt.CRYPTO_SR25519)


@pytest.fixture
def roles():
    wallets = {uid: SimpleNamespace(hotkey=key()) for uid in range(3)}
    identities = {uid: wallet.hotkey.ss58_address for uid, wallet in wallets.items()}
    sessions = {uid: key().ss58_address for uid in wallets}
    return wallets, identities, sessions, secrets.token_hex(16)


def request_json(sessions, deployment):
    return json.dumps({"deployment": deployment, "sessions": sessions})


def test_json_round_trip_boundaries_and_exact_domain(roles):
    wallets, identities, sessions, deployment = roles
    cert = json.loads(json.dumps(issue(*roles, now=NOW), sort_keys=True))
    expected = {
        "version": 1,
        "network": "test",
        "netuid": 721,
        "scope": "gridflex.offchain.dispatch.v1",
        "deployment": deployment,
        "issued_at": NOW,
        "expires_at": NOW + 90 * DAY,
        "identities": {str(uid): address for uid, address in identities.items()},
        "sessions": {str(uid): address for uid, address in sessions.items()},
    }
    assert cert == {**expected, "signatures": cert["signatures"]}
    for now in (NOW, NOW + 90 * DAY - 1):
        assert verify(cert, identities, sessions, deployment, now=now) is None
    for now in (NOW - 1, NOW + 90 * DAY):
        with pytest.raises(ValueError):
            verify(cert, identities, sessions, deployment, now=now)
    domain = b"GridFlex Protocol\x00test:721\x00offchain-dispatch-only\x00no-chain-authority\x00v1\x00"
    message = domain + json.dumps(expected, sort_keys=True, separators=(",", ":")).encode()
    for uid in wallets:
        signature = bytes.fromhex(cert["signatures"][str(uid)])
        assert bt.sp_core.verify_strict(message, signature, identities[uid], bt.CRYPTO_SR25519)
    cert["signatures"]["0"] = wallets[0].hotkey.sign(b"<Bytes>" + message + b"</Bytes>").hex()
    with pytest.raises(ValueError):
        verify(cert, *roles[1:], now=NOW)


@pytest.mark.parametrize("days", [0, -1, True, 1.0, 91])
def test_invalid_duration_rejected_before_signing(roles, days):
    with pytest.raises(ValueError):
        issue(*roles, days=days)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", True),
        ("network", "mainnet"),
        ("netuid", 721.0),
        ("scope", "submit-weights"),
        ("chain_writes", True),
        ("issued_at", NOW - 1),
        ("expires_at", NOW + 2 * DAY),
        ("expires_at", NOW + 91 * DAY),
        ("expires_at", float(NOW + DAY)),
        ("signatures", None),
    ],
)
def test_reject_changed_or_extra_fields(roles, field, value):
    cert = issue(*roles, now=NOW, days=1)
    with pytest.raises(ValueError):
        verify({**cert, field: value}, *roles[1:], now=NOW)


@pytest.mark.parametrize("uid", [0, 1, 2])
def test_all_three_signatures_bind_entire_mapping_and_deployment(roles, uid):
    wallets, identities, sessions, deployment = roles
    cert = issue(*roles, now=NOW)
    changed = {**sessions, (uid + 1) % 3: key().ss58_address}
    other_host = secrets.token_hex(16)
    for new_sessions, host in [(changed, deployment), (sessions, other_host)]:
        with pytest.raises(ValueError):
            verify(cert, identities, new_sessions, host, now=NOW)
        other = issue(wallets, identities, new_sessions, host, now=NOW)
        other["signatures"][str(uid)] = cert["signatures"][str(uid)]
        with pytest.raises(ValueError):
            verify(other, identities, new_sessions, host, now=NOW)
    for wrong in ("0" * 128, "bad", cert["signatures"][str((uid + 1) % 3)]):
        cert["signatures"][str(uid)] = wrong
        with pytest.raises(ValueError):
            verify(cert, *roles[1:], now=NOW)
    del cert["signatures"][str(uid)]
    with pytest.raises(ValueError):
        verify(cert, *roles[1:], now=NOW)


def test_reject_wrong_wallet_and_invalid_session_keys(roles):
    wallets, identities, sessions, deployment = roles
    with pytest.raises(ValueError):
        issue({**wallets, 1: wallets[2]}, *roles[1:])
    for wrong in (
        identities[0],
        sessions[1],
        "a" * 48,
        bt.sp_core.ss58_encode(bytes(32), 42),
        bt.sp_core.ss58_encode(b"\xff" * 32, 42),
        bt.sp_core.ss58_encode(key().public_key, 2),
    ):
        with pytest.raises(ValueError):
            issue(wallets, identities, {**sessions, 0: wrong}, deployment)
    for mapping in (
        {0: sessions[0]},
        {**sessions, 3: sessions[1]},
        {False: sessions[0], 1: sessions[1], 2: sessions[2]},
    ):
        with pytest.raises(ValueError):
            issue(wallets, identities, mapping, deployment)


def test_public_request_requires_exact_schema(roles):
    _, identities, sessions, deployment = roles
    request = json.loads(request_json(sessions, deployment))
    assert parse_request(request, identities) == (deployment, sessions)
    for malformed in (
        [],
        {**request, "authority": "all"},
        {**request, "deployment": "not-a-host-id"},
        {**request, "sessions": {**request["sessions"], "01": sessions[1]}},
    ):
        with pytest.raises(ValueError):
            parse_request(malformed, identities)


def test_cli_accepts_only_confirmed_public_request_and_never_overwrites(roles, tmp_path, monkeypatch):
    wallets, identities, sessions, deployment = roles
    monkeypatch.setattr(cli, "IDENTITIES", identities)
    load = Mock(side_effect=lambda name, hotkey, path: wallets[int(hotkey[1:])])
    monkeypatch.setattr(cli, "wallet_for", load)
    request = tmp_path / "public.json"
    output = tmp_path / "signed.json"
    args = [
        "--wallet",
        "owner",
        "--wallet-path",
        str(tmp_path / "wallets"),
        "--validator",
        "k0",
        "--miner1",
        "k1",
        "--miner2",
        "k2",
        "--miner2-wallet",
        "separate",
        "--output",
        str(output),
        "--days",
        "1",
    ]
    public = request_json(sessions, deployment)
    request.write_text(public, encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main([str(request), *args, "--confirm", "test:721"])
    args += ["--confirm", "test:721:offchain"]
    request.write_text('{"deployment":"duplicate",' + public[1:], encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main(["--request", str(request), *args])
    load.assert_not_called()
    assert not output.exists()
    request.write_text(public, encoding="utf-8")
    cli.main([str(request), *args])
    assert [call.args[0] for call in load.call_args_list] == ["owner", "owner", "separate"]
    cert = json.loads(output.read_text(encoding="utf-8"))
    assert cert["expires_at"] == cert["issued_at"] + DAY
    verify(cert, identities, sessions, deployment)
    with pytest.raises(SystemExit):
        cli.main(["--request", str(request), *args])
    assert load.call_count == 3
    assert json.loads(output.read_text(encoding="utf-8")) == cert
