"""Authenticated validator-to-gateway transport, separate from Bittensor signing."""

import hmac
import time

from pydantic import Field, model_validator

from gridflex.protocol import Challenge, Digest, Dispatch, Key, Record
from gridflex.scenarios import ScenarioSettings


def publication_mac(token, stamp, payload):
    return hmac.digest(
        token.encode(), b"gridflex-round-v1:" + stamp.encode() + b":" + payload, "sha256"
    ).hex()


def authentic_publication(token, stamp, signature, body, *, now=None):
    if (
        len(token) < 32
        or len(stamp) != 10
        or not stamp.isascii()
        or not stamp.isdecimal()
        or len(signature) != 64
        or not signature.isascii()
    ):
        return False
    clock = time.time() if now is None else now
    return abs(clock - int(stamp)) <= 120 and hmac.compare_digest(
        signature,
        publication_mac(token, stamp, body),
    )


class RoundMetrics(Record):
    valid: bool
    violations: list[str] = Field(max_length=1000)
    cost: float
    peak: float
    emissions: float
    wear: float
    ev_kwh: float
    solar_use: float
    critical_fraction: float
    shed_kwh: float
    imports_kwh: float
    exports_kwh: float
    soc: list[float] = Field(max_length=73)


class RankedResponse(Record):
    uid: int = Field(ge=0, le=65535)
    hotkey: Key
    reward: float = Field(ge=0, le=1.000000001)
    dispatch: Dispatch | None = None
    report: RoundMetrics | None = None
    scores: dict[str, float] | None = Field(default=None, max_length=12)
    contributions: dict[str, float] | None = Field(default=None, max_length=12)
    latency_ms: float | None = Field(default=None, ge=0)
    verified_latency_ms: float | None = Field(default=None, ge=0)
    response_signature_verified: bool | None = None
    error: str | None = Field(default=None, max_length=100)


class PublishedRound(Record):
    mode: str = Field(pattern=r"^public-testnet$")
    netuid: int = Field(ge=1, le=65535)
    hotkey: Key
    block: int = Field(gt=0)
    observed_at: float = Field(gt=0)
    challenge: Challenge
    settings: ScenarioSettings | None = None
    commitment: Digest
    ranking: list[RankedResponse] = Field(min_length=1, max_length=200)
    proposed_weights: dict[int, float] = Field(max_length=200)
    reward_weights: dict[str, float] | None = Field(default=None, max_length=12)

    @model_validator(mode="after")
    def coherent(self):
        eligible = set()
        seen = set()
        if not self.challenge.integrity:
            raise ValueError("Published rounds require a signed challenge digest")
        for row in self.ranking:
            if row.uid in seen:
                raise ValueError("Duplicate UID in rankings")
            seen.add(row.uid)
            if row.dispatch and (
                row.dispatch.challenge_id != self.challenge.challenge_id
                or row.dispatch.challenge_hash != self.challenge.integrity
                or row.dispatch.miner != row.hotkey
                or len(row.dispatch.schedule) != self.challenge.n
                or row.report is None
                or row.scores is None
                or not row.response_signature_verified
            ):
                raise ValueError("Ranked dispatch does not identify the signed challenge")
            if row.dispatch and row.report.valid and row.reward > 0:
                eligible.add(row.uid)
            elif row.reward != 0:
                raise ValueError("Unverified ranking must have zero reward")
        if set(self.proposed_weights) - eligible or any(w <= 0 for w in self.proposed_weights.values()):
            raise ValueError("Proposed weights must be positive and eligible")
        if self.proposed_weights and abs(sum(self.proposed_weights.values()) - 1) > 1e-6:
            raise ValueError("Expected normalized proposed weights")
        return self
