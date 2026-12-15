import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from gridflex.scenarios import ScenarioSettings
from scripts import energy_worker as worker

SESSIONS = {0: "judge", 1: "first", 2: "second"}


def incomplete(error="ReadTimeout"):
    return {
        "status": "evaluated",
        "hotkey": SESSIONS[0],
        "settings": ScenarioSettings(seed=123).model_dump(),
        "ranking": [
            {"uid": 1, "hotkey": SESSIONS[1], "error": error},
            {
                "uid": 2,
                "hotkey": SESSIONS[2],
                "response_signature_verified": True,
                "dispatch": {"strategy": worker.STRATEGIES[2]},
            },
        ],
    }


@pytest.mark.parametrize(
    "error", ["HTTP401", "HTTP403", "HTTP409", "HTTP429", "AuthError", "ValueError"]
)
def test_rejected_replies_do_not_trigger_early_retry(error):
    failure = worker.IncompleteRound(incomplete(error), SESSIONS)
    assert failure.settings is None
    assert failure.reason == "unverified-pair"


def test_transport_error_never_overrides_identity_or_submission_failure():
    for key, wrong in [
        ("uid", 1),
        ("hotkey", "different"),
        ("dispatch", {"strategy": "other"}),
        ("response_signature_verified", False),
        ("error", "AuthError"),
    ]:
        report = incomplete()
        report["ranking"][1][key] = wrong
        assert worker.IncompleteRound(report, SESSIONS).settings is None
    report = dict(incomplete(), submission={})
    assert worker.IncompleteRound(report, SESSIONS).settings is None


@pytest.mark.parametrize("recover", [True, False])
def test_recovery_rechecks_authority_and_reloads_only_persisted_scores(
    recover, monkeypatch, tmp_path, capsys
):
    target = tmp_path / "last.json"
    target.write_text('{"block": 100}')
    monitor = Mock()
    calls = []
    delays = []
    cert = {"expires_at": time.time() + 3600}
    authority = Mock()
    observe = AsyncMock(side_effect=[{"block": 101}, {"block": 102}])
    monkeypatch.setattr(worker, "verify_authority", authority)
    monkeypatch.setattr(worker, "observe", observe)
    monkeypatch.setattr(worker, "pinned_state", lambda x: x)
    monkeypatch.setattr(worker, "summary", lambda r: {"status": "signed", "block": r["block"]})

    async def evaluate(state, req, cert, wallets, apps, prior, settings, **kwargs):
        calls.append((state["block"], prior["block"], settings))
        prior["block"] = 999  # Uncommitted in-memory scores cannot leak into the next attempt.
        if len(calls) == 1 or not recover:
            raise worker.IncompleteRound(incomplete("HTTP503"), SESSIONS)
        return state

    async def sleep(seconds):
        delays.append(seconds)
        if len(delays) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr(worker, "evaluate", evaluate)
    monkeypatch.setattr(
        worker,
        "asyncio",
        SimpleNamespace(sleep=sleep, timeout=asyncio.timeout, to_thread=asyncio.to_thread),
    )
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(worker.run_cycles(target, {}, cert, {}, {}, monitor, None))
    assert calls == [(101, 100, None), (102, 100, ScenarioSettings(seed=123))]
    assert authority.call_count == observe.await_count == monitor.observed.call_count == 2
    assert delays == [12, worker.INTERVAL]
    assert json.loads(target.read_text())["block"] == (102 if recover else 100)
    assert monitor.status.record.call_count == monitor.recorded.call_count == int(recover)
    assert monitor.pause.call_count == (1 if recover else 2)
    lines = capsys.readouterr().out.splitlines()
    assert json.loads(lines[0])["reason"] == "transport-1-HTTP503"
    assert "first" not in lines[0]
