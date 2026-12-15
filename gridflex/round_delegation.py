"""Offline authorization for one private GridFlex dispatch competition.

The three registered hotkeys approve the same document. Session keys may sign
off-chain challenges and replies only. This is not a Bittensor proxy or extrinsic.
"""

import json
import re
import time

_UIDS = (0, 1, 2)
_KEYS = {"0", "1", "2"}
_DOMAIN = b"GridFlex Protocol\x00test:721\x00offchain-dispatch-only\x00no-chain-authority\x00v1\x00"
_FIXED = {"version": 1, "network": "test", "netuid": 721, "scope": "gridflex.offchain.dispatch.v1"}
_DAY = 86_400
MAX_DAYS = 90


def _clock(now):
    if now is None:
        return int(time.time())
    if type(now) is not int or now < 0:
        raise ValueError("Expected UTC epoch seconds")
    return now


def _roles(values):
    if type(values) is not dict or set(values) != set(_UIDS) or any(type(k) is not int for k in values):
        raise ValueError("Expected exactly UIDs 0, 1 and 2")


def _addresses(values):
    import bittensor as bt

    _roles(values)
    for address in values.values():
        if type(address) is not str or len(address) != 48 or not address.isascii():
            raise ValueError("Invalid SS58 address")
        try:
            key = bt.sp_core.Keypair(ss58_address=address, crypto_type=bt.CRYPTO_SR25519)
        except (ValueError, TypeError, OverflowError):
            raise ValueError("Invalid SS58 address") from None
        # SDK 11.3.11 accepts arbitrary account IDs as SS58. Require a canonical
        # format-42 address for a non-identity Ristretto point before any signing.
        if (
            bt.sp_core.ss58_encode(key.public_key, 42) != address
            or not any(key.public_key)
            or not bt.sp_core._decompresses_ristretto(key.public_key)
        ):
            raise ValueError("Invalid sr25519 public key")
    return {str(uid): values[uid] for uid in _UIDS}


def _bindings(identities, sessions, deployment):
    if type(deployment) is not str or not re.fullmatch("[0-9a-f]{32}", deployment):
        raise ValueError("Expected a 128-bit deployment ID in lowercase hex")
    identities = _addresses(identities)
    sessions = _addresses(sessions)
    if len(set(identities.values()) | set(sessions.values())) != 6:
        raise ValueError("Every registered and session key must be distinct")
    return {**_FIXED, "deployment": deployment, "identities": identities, "sessions": sessions}


def parse_request(request: dict, identities: dict[int, str]) -> tuple[str, dict[int, str]]:
    """Validate the public host request before opening local wallet handles."""
    if type(request) is not dict or set(request) != {"deployment", "sessions"}:
        raise ValueError("Expected only the deployment ID and public session keys")
    addresses = request["sessions"]
    if type(addresses) is not dict or set(addresses) != _KEYS:
        raise ValueError("Expected session keys for UIDs 0, 1 and 2")
    sessions = {uid: addresses[str(uid)] for uid in _UIDS}
    _bindings(identities, sessions, request["deployment"])
    return request["deployment"], sessions


def _message(body):
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return _DOMAIN + encoded.encode("ascii")


def issue(
    wallets: dict,
    identities: dict[int, str],
    sessions: dict[int, str],
    deployment: str,
    *,
    now=None,
    days=MAX_DAYS,
) -> dict:
    """Sign only a freshly constructed, fixed-purpose certificate."""
    import bittensor as bt

    if type(days) is not int or not 1 <= days <= MAX_DAYS:
        raise ValueError("Duration must be 1–90 days")
    issued = _clock(now)
    body = _bindings(identities, sessions, deployment)
    body.update(issued_at=issued, expires_at=issued + days * _DAY)
    _roles(wallets)
    try:
        keys = {uid: wallets[uid].hotkey for uid in _UIDS}
        matches = all(
            bt.CRYPTO_SR25519 == key.crypto_type and identities[uid] == key.ss58_address
            for uid, key in keys.items()
        )
    except Exception:
        raise ValueError("Unable to load the three local hotkeys") from None
    if not matches:
        raise ValueError("Local hotkeys do not match the registered roles")
    message = _message(body)
    try:
        signatures = {str(uid): key.sign(message).hex() for uid, key in keys.items()}
    except Exception:
        raise ValueError("Local signing failed") from None
    certificate = {**body, "signatures": signatures}
    verify(certificate, identities, sessions, deployment, now=issued)
    return certificate


def verify(
    certificate: dict, identities: dict[int, str], sessions: dict[int, str], deployment: str, *, now=None
) -> None:
    """Require the pinned identities, locally expected sessions and all three signatures."""
    import bittensor as bt

    expected = _bindings(identities, sessions, deployment)
    if type(certificate) is not dict or set(certificate) != set(expected) | {
        "issued_at",
        "expires_at",
        "signatures",
    }:
        raise ValueError("Invalid delegation certificate fields")
    for name, value in expected.items():
        actual = certificate[name]
        if type(actual) is not type(value) or actual != value:
            raise ValueError("Delegation scope or participant mismatch")
    start, end = certificate["issued_at"], certificate["expires_at"]
    if (
        type(start) is not int
        or type(end) is not int
        or not 0 <= start <= _clock(now) < end
        or end - start > MAX_DAYS * _DAY
    ):
        raise ValueError("Delegation outside its allowed lifetime")
    signatures = certificate["signatures"]
    if type(signatures) is not dict or set(signatures) != _KEYS:
        raise ValueError("Expected three delegation signatures")
    message = _message({**expected, "issued_at": start, "expires_at": end})
    for uid in _UIDS:
        signature = signatures[str(uid)]
        if type(signature) is not str or not re.fullmatch("[0-9a-f]{128}", signature):
            raise ValueError("Invalid sr25519 signature encoding")
        if not bt.sp_core.verify_strict(
            message, bytes.fromhex(signature), identities[uid], bt.CRYPTO_SR25519
        ):
            raise ValueError("Invalid delegation signature")
