import json
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from gridflex.scenarios import ScenarioSettings
from scripts.compare_trials import validate_summary
from scripts.energy_worker import IncompleteRound, select_advisory
from scripts.public_energy import PublicMonitor

SESSIONS = {0: "validator", 1: "solver1", 2: "solver2"}


def partial():
    return {
        "status": "evaluated",
        "mode": "offchain-delegated",
        "network": "offchain",
        "block": 145,
        "observed_at": time.time(),
        "hotkey": "validator",
        "settings": ScenarioSettings(seed=721).model_dump(),
        "ranking": [
            {"uid": 1, "hotkey": "solver1", "error": "ConnectError", "reward": 0.0},
            {
                "uid": 2,
                "hotkey": "solver2",
                "response_signature_verified": True,
                "dispatch": {"strategy": "PowerX"},
                "reward": 0.75,
                "report": {"valid": True},
            },
        ],
    }


def test_continuity_is_separate_and_expires(monkeypatch):
    report = partial()
    status = Mock()
    status.snapshot.return_value = {"status": "paused"}
    now = time.time()
    monitor = PublicMonitor(status, {"expires_at": now + 60}, "public-https")
    monitor.observed({"snapshot_at": now})
    error = IncompleteRound(report, SESSIONS)
    assert error.settings.seed == 721
    monitor.fallback(error.advisory)
    event = monitor.continuity()
    assert event["status"] == "advisory-only" and event["uid"] == 2
    assert event["scored"] is event["chain_writes"] is False
    assert {"dispatch", "hotkey", "history", "reward"}.isdisjoint(event)
    assert not monitor.permitted()
    status.record.assert_not_called()
    monkeypatch.setattr(time, "time", lambda: now + 61)
    assert "uid" not in monitor.continuity()


def test_full_pair_clears_advisory_on_recovery():
    report = partial()
    status = Mock()
    status.snapshot.return_value = {"status": "online", "validator": {"permit": True}}
    monitor = PublicMonitor(status, {"expires_at": time.time() + 3600}, "public-https")
    monitor.observed({"snapshot_at": time.time()})
    monitor.fallback(IncompleteRound(report, SESSIONS).advisory)
    monitor.observed({"snapshot_at": time.time()})
    monitor.recorded()
    assert monitor.continuity()["status"] == "online" and "uid" not in monitor.continuity()


@pytest.mark.parametrize(
    "change",
    [
        {"reward": float("nan")},
        {"reward": 0},
        {"reward": True},
        {"report": {"valid": False}},
        {"response_signature_verified": False},
        {"hotkey": "other"},
        {"dispatch": {"strategy": "other"}},
    ],
)
def test_no_advisory_on_unverified_or_bad_remaining_solver(change):
    report = partial()
    report["ranking"][1].update(change)
    assert select_advisory(report, SESSIONS) is None


def test_no_plan_for_missing_validator_or_two_missing_peers():
    report = partial()
    report["ranking"][1] = {"uid": 2, "hotkey": "solver2", "error": "HTTP503"}
    assert select_advisory(report, SESSIONS) is None
    assert select_advisory(dict(partial(), submission={}), SESSIONS) is None
    assert select_advisory(dict(partial(), hotkey="wrong"), SESSIONS) is None
    report = partial()
    report["ranking"][0]["error"] = "HTTP403"
    assert select_advisory(report, SESSIONS) is None


def test_published_drill():
    root = Path(__file__).resolve().parents[1] / "benchmarks" / "continuity"
    data = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    validate_summary(data)
    data["steps"][2]["selected"] = "PowerX"
    with pytest.raises(ValueError, match="both-offline"):
        validate_summary(data)
