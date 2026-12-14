import json
import time

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apps.api.main import app
from gridflex.incentives import WeightBook, reward_weights
from gridflex.ledger import RoundLedger
from gridflex.protocol import Challenge, WEIGHTS
from gridflex.energy import check
from gridflex.optimization import rolling_dispatch
from gridflex.scenarios import ScenarioSettings, make_challenge
from neurons.validator import restore_scores


def test_issued_challenge_binds_clock_and_forecast():
    issued = make_challenge(ScenarioSettings()).issued(int(time.time()))
    assert Challenge.model_validate_json(issued.model_dump_json()).integrity == issued.digest()
    tampered = issued.model_dump()
    tampered["load_kw"][0] += 2
    tampered["buildings"] = {}
    with pytest.raises(ValidationError, match="integrity"):
        Challenge.model_validate(tampered)


def test_rolling_dispatch_preserves_terminal_obligations():
    challenge = make_challenge(ScenarioSettings())
    dispatch = rolling_dispatch(challenge)
    report = check(challenge, dispatch)
    assert report.valid, report.violations
    assert report.soc[-1] == pytest.approx(challenge.battery.terminal_kwh)
    assert report.ev_kwh == pytest.approx(challenge.ev.energy_kwh)


def test_round_ledger_preserves_evidence_and_scope(tmp_path, monkeypatch):
    target = tmp_path / "rounds.db"
    ledger = RoundLedger(target)
    report = {
        "mode": "localnet",
        "netuid": 2,
        "hotkey": "validator",
        "observed_at": time.time(),
        "block": 70,
        "challenge": {"challenge_id": "first"},
        "commitment": "recorded",
        "ranking": [{"uid": 4, "hotkey": "miner", "reward": 0, "error": "TimeoutError"}],
        "proposed_weights": {},
        "score_hotkeys": {4: "miner"},
        "history": {4: [(70, 0.8, None)]},
        "revealed_seed": "internal",
    }
    assert ledger.append(report)
    assert not ledger.append({**report, "challenge": {"challenge_id": "same-block"}})
    assert ledger.append({**report, "block": 71, "challenge": {"challenge_id": "next"}})
    ledger.record_submission(
        "next", {"status": "submitted", "extrinsic_id": "fixture", "internal": "private"}
    )
    previous = ledger.latest("localnet", 2, "validator")
    assert previous["block"] == 71
    state = {"participants": [{"uid": 4, "hotkey": "miner"}]}
    assert restore_scores(previous, state).weights(71) == {4: 1}
    state["participants"][0]["hotkey"] = "replacement"
    assert restore_scores(previous, state).weights(71) == {}
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(
            {
                "mode": "localnet",
                "netuid": 2,
                "block": 71,
                "snapshot_at": time.time(),
                "participants": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "jobs.db"))
    monkeypatch.setenv("GRIDFLEX_ROUND_LEDGER", str(target))
    monkeypatch.setenv("GRIDFLEX_CHAIN_SNAPSHOT", str(snapshot))
    with TestClient(app) as api:
        result = api.get("/api/v1/network/rounds?limit=1").json()
        assert result["status"] == "observed"
        assert result["next_offset"] == 1
        [row] = result["rounds"]
        assert row["challenge_id"] == "next"
        assert row["ranking"][0]["error"] == "TimeoutError"
        assert row["submission"] == {"status": "submitted", "extrinsic_id": "fixture"}
        assert "revealed_seed" not in row
        assert api.get("/api/v1/network/rounds?offset=2").json()["rounds"] == []
        assert api.get("/api/v1/network/rounds?limit=21").status_code == 422
        snapshot.write_text("{", encoding="utf-8")
        assert api.get("/api/v1/network/status").json()["status"] == "disconnected"
        assert api.get("/api/v1/network/rounds").json()["rounds"] == []


def test_reward_configuration_and_eligible_weights():
    assert reward_weights({key: value * 100 for key, value in WEIGHTS.items()}) == WEIGHTS
    with pytest.raises(ValueError, match="latency"):
        reward_weights({**WEIGHTS, "latency": 99})
    book = WeightBook()
    book.add(2, 1, 0.9)
    book.add(3, 1, 0.25)
    assert book.weights(1, eligible={3}) == {3: 1}
    assert book.weights(1, eligible=set()) == {}


def test_individual_physics_check(tmp_path, monkeypatch):
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "jobs.db"))
    with TestClient(app) as api:
        response = api.post("/api/v1/adversarial-tests", json={"case": "Energy imbalance"})
        assert response.status_code == 202
        report = api.get(f"/api/v1/adversarial-tests/{response.json()['id']}").json()
        [check] = report["result"]
        assert check["passed"]
        assert check["reward_after"] == 0
        assert check["input"]["field"] == "grid_import"
        assert check["executed_at"]
