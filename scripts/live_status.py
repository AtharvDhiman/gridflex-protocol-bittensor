"""Public telemetry derived from verified off-chain rounds on a single worker."""

import hashlib
import json
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gridflex.chain import save_json
from scripts.hosted_721 import HEALTH_LIMIT, INTERVAL, NETUID, STRATEGIES, signed_pair

HISTORY_LIMIT = 60
PROFILE = "offchain-delegated"


class _Sample(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    uid: int
    reward: float = Field(ge=0, le=1)
    latency_ms: float = Field(ge=0)
    valid: bool
    weight: float = Field(ge=0, le=1)


class _Round(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    block: int = Field(gt=0)
    evaluated_at: float = Field(gt=0)
    miners: list[_Sample] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def check_uids(self):
        if {m.uid for m in self.miners} != set(STRATEGIES):
            raise ValueError("Unexpected miner roster")
        return self

    def summary(self):
        return {
            "block": self.block,
            "evaluated_at": self.evaluated_at,
            "verified_replies": len(self.miners),
            "miners": [m.model_dump(exclude={"weight"}) for m in self.miners],
        }


class LiveStatus:
    """One writer publishes bounded aggregates. HTTP readers never access the volume."""

    def __init__(self, folder: Path, certificate: dict):
        self._path = folder / "live-history.json"
        self._deployment = certificate["deployment"]
        self._expires = certificate["expires_at"]
        self._hotkeys = {uid: certificate["identities"][str(uid)] for uid in (0, 1, 2)}
        self._sessions = {uid: certificate["sessions"][str(uid)] for uid in (0, 1, 2)}
        binding = json.dumps([self._deployment, self._hotkeys, self._sessions], sort_keys=True)
        self._binding = hashlib.sha256(binding.encode()).hexdigest()
        self._history = self._restore()
        self._state = "starting"

    def _restore(self):
        # A checkpoint can supply chart history, never proof that this process is healthy.
        try:
            if self._path.is_symlink() or self._path.stat().st_size > 96 * 1024:
                return []
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("binding") != self._binding:
                return []
            rows = data.get("history")
            if not isinstance(rows, list) or not 0 < len(rows) <= HISTORY_LIMIT:
                return []
            history = [_Round.model_validate(row) for row in rows]
            if history[-1].evaluated_at > time.time() or any(
                b.block <= a.block or b.evaluated_at < a.evaluated_at
                for a, b in zip(history, history[1:])
            ):
                return []
            return history
        except (OSError, ValueError, RecursionError):
            return []

    def record(self, report: dict) -> None:
        """Accept only the worker's successfully evaluated pair, never a chain receipt."""
        source = report["observation"]
        if (
            report["mode"] != PROFILE
            or report["network"] != "offchain"
            or report["netuid"] != NETUID
            or report["deployment"] != self._deployment
            or report["chain_writes"] is not False
            or report["operator_count"] != 1
            or "submission" in report
            or source["network"] != "test"
            or source["netuid"] != NETUID
            or source["block"] != report["block"]
            or {str(k): v for k, v in source["registered"].items()}
            != {str(k): v for k, v in self._hotkeys.items()}
            or not signed_pair(report, self._sessions)
        ):
            raise ValueError("Expected a verified delegated GridFlex round")
        weights = report["proposed_weights"]
        current = _Round(
            block=report["block"],
            evaluated_at=report["observed_at"],
            miners=[
                _Sample(
                    uid=row["uid"],
                    reward=row["reward"],
                    weight=weights.get(row["uid"], weights.get(str(row["uid"]), 0)),
                    latency_ms=row["verified_latency_ms"],
                    valid=row["report"]["valid"],
                )
                for row in report["ranking"]
            ],
        )
        now = time.time()
        if current.evaluated_at > now or now >= self._expires:
            raise ValueError("Round outside authorization window")
        if self._history and (
            current.block <= self._history[-1].block
            or current.evaluated_at < self._history[-1].evaluated_at
        ):
            return
        history = [*self._history, current][-HISTORY_LIMIT:]
        save_json(self._path, {"binding": self._binding, "history": [r.model_dump() for r in history]})
        self._history = history
        self._state = "online"

    def pause(self) -> None:
        self._state = "paused"

    def snapshot(self) -> dict:
        now = time.time()
        history = self._history
        latest = history[-1] if history else None
        state = self._state
        if now >= self._expires:
            state = "expired"
        elif latest and not 0 <= now - latest.evaluated_at < HEALTH_LIMIT:
            state = "stale"
        last_round = None
        if latest:
            last_round = latest.summary()
            last_round["miners"] = [
                {
                    **m.model_dump(),
                    "hotkey": self._hotkeys[m.uid],
                    "session": self._sessions[m.uid],
                    "strategy": STRATEGIES[m.uid],
                }
                for m in sorted(latest.miners, key=lambda m: (-m.reward, m.uid))
            ]
        return {
            "schema": 1,
            "netuid": NETUID,
            "mode": PROFILE,
            "chain_writes": False,
            "operator_count": 1,
            "interval_s": INTERVAL,
            "server_time": now,
            "status": state,
            "validator": {
                "uid": 0,
                "hotkey": self._hotkeys[0],
                "session": self._sessions[0],
                "permit": True if state == "online" else None,
                "expires_at": self._expires,
            },
            "last_round": last_round,
            "history": [r.summary() for r in history],
        }
