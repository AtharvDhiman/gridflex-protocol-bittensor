import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apps.api.main import app
from gridflex.incentives import WeightBook, reward_weights
from gridflex.ledger import RoundLedger
from gridflex.protocol import Challenge, WEIGHTS
from gridflex.publication import authentic_publication, publication_mac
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


def test_publisher_auth_binds_bytes_and_time():
    stamp = "1797264000"
    token = "local-publication-test-key" * 2
    body = b'{"status":"fixture"}'
    signature = publication_mac(token, stamp, body)
    assert authentic_publication(token, stamp, signature, body, now=int(stamp))
    assert not authentic_publication(token, stamp, signature, body + b" ", now=int(stamp))
    assert not authentic_publication(token, stamp, signature, body, now=int(stamp) + 121)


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
        "history_policy": WeightBook().policy(),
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
    state["participants"][0]["uid"] = 9
    assert restore_scores(previous, state).weights(71) == {9: 1}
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
        detail = api.get("/api/v1/network/rounds/next")
        assert detail.json()["challenge"] == {"challenge_id": "next"}
        assert api.get("/api/v1/network/rounds/absent").status_code == 404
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
        history = api.get("/api/v1/adversarial-tests/history").json()
        assert history["jobs"][0]["id"] == response.json()["id"]


@pytest.fixture
def preview_archive(tmp_path, monkeypatch):
    import apps.api.main as api_main

    monkeypatch.delenv("GRIDFLEX_CHAIN_SNAPSHOT", raising=False)
    monkeypatch.delenv("GRIDFLEX_ROUND_LEDGER", raising=False)
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "preview.db"))
    monkeypatch.setattr(api_main, "SUPA_URL", "")
    monkeypatch.setattr(api_main, "RENDER_PREVIEW", True)
    monkeypatch.setattr(api_main, "INLINE", False)
    testnet = tmp_path / "testnet.json"
    monkeypatch.setattr(api_main, "RECORDED_TESTNET_ROUND", testnet)
    return testnet


def test_public_demo_round_remains_historical(preview_archive):
    with TestClient(app) as api:
        assert api.get("/api/v1/network/status").json()["mode"] == "public-demo"
        [round_record] = api.get("/api/v1/network/rounds").json()["rounds"]
        assert (round_record["mode"], round_record["provenance"]) == ("localnet", "recorded")
        detail = api.get(f"/api/v1/network/rounds/{round_record['challenge_id']}").json()
        assert detail["ranking"][0]["dispatch"]["schedule"]
        assert "history" not in detail
        assert api.get("/api/v1/adversarial-tests/history").status_code == 401


def test_render_replays_the_verified_testnet_record(preview_archive):
    directory = Path(__file__).resolve().parents[1] / "benchmarks" / "testnet"
    preview_archive.write_bytes((directory / "round-721.json").read_bytes())
    proof = json.loads((directory / "weights-721.json").read_text(encoding="utf-8"))
    with TestClient(app) as api:
        public, local = api.get("/api/v1/network/rounds").json()["rounds"]
        assert public["mode"] == "public-testnet" and local["mode"] == "localnet"
        assert public["provenance"] == "recorded"
        assert public["submission"]["extrinsic_id"] == proof["extrinsic_id"]
        assert public["submission"]["verification"] == proof["status"] == "verified-reveal"
        assert public["submission"]["verification_block"] == proof["verification_block"]
        assert public["challenge_id"] == proof["signed_round"]["challenge_id"]
        detail = api.get(f"/api/v1/network/rounds/{public['challenge_id']}").json()
        assert len(detail["ranking"]) == 2
        for row in detail["ranking"]:
            assert row["verified"] and row["response_signature_verified"]
            assert len(row["dispatch"]["schedule"]) == 24


@pytest.fixture
def mixed_archive(tmp_path, monkeypatch, preview_archive):
    import apps.api.main as api_main

    # Keep the issued challenge intact for schema checks. All fixture changes stay in tmp_path.
    data = json.loads(Path(api_main.RECORDED_ROUND).read_text(encoding="utf-8"))
    local = tmp_path / "local.json"
    local.write_text(
        json.dumps({**data, "challenge": {**data["challenge"], "challenge_id": "fixture-local"}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(api_main, "RECORDED_ROUND", local)
    testnet = {
        **data,
        "mode": "public-testnet",
        "network": "test",
        "netuid": 721,
        "observed_at": data["observed_at"] + 100,
        "ranking": [{**row, "response_signature_verified": True} for row in data["ranking"]],
        "submission": {"status": "submitted", "extrinsic_id": "fixture", "internal": "private"},
    }
    preview_archive.write_text(json.dumps(testnet), encoding="utf-8")
    return testnet


def test_render_preview_distinguishes_archived_rounds(mixed_archive):
    with TestClient(app) as api:
        result = api.get("/api/v1/network/rounds").json()
        assert (result["status"], result["mode"]) == ("recorded", "public-demo")
        testnet, local = result["rounds"]
        assert (testnet["mode"], testnet["netuid"]) == ("public-testnet", 721)
        assert testnet["provenance"] == local["provenance"] == "recorded"
        assert local["mode"] == "localnet" and "archive_context" not in local
        assert testnet["submission"] == {"status": "submitted", "extrinsic_id": "fixture"}
        assert "synthetic" in testnet["archive_context"]
        assert "offline" in testnet["archive_context"]
        assert "dispatch" not in testnet["ranking"][0]
        page = api.get("/api/v1/network/rounds?limit=1").json()
        assert page["rounds"] == [testnet] and page["next_offset"] == 1
        page = api.get("/api/v1/network/rounds?limit=1&offset=1").json()
        assert page["rounds"] == [local] and page["next_offset"] is None
        challenge_id = mixed_archive["challenge"]["challenge_id"]
        detail = api.get(f"/api/v1/network/rounds/{challenge_id}").json()
        assert detail["archive_context"] == testnet["archive_context"]
        assert detail["ranking"][0]["dispatch"]["schedule"]
        assert detail["ranking"][0]["response_signature_verified"] is True
        assert detail["submission"] == testnet["submission"]
        assert {"history", "revealed_seed", "score_hotkeys"}.isdisjoint(detail)
        assert api.get("/api/v1/network/rounds/fixture-local").json()["mode"] == "localnet"


def test_optional_archive_rejects_invalid_evidence(preview_archive, mixed_archive):
    with TestClient(app) as api:
        for change in (
            {"network": "local"},
            {"netuid": 722},
            {"status": "planned"},
            {"submission": {"status": "submitted", "netuid": 1}},
            {"submission": {"status": "submitted", "proposed_weights": {"65535": 1}}},
            {"submission": {"status": "submitted", "verification": {}}},
            {"ranking": [{**mixed_archive["ranking"][0], "response_signature_verified": False}]},
        ):
            preview_archive.write_text(json.dumps({**mixed_archive, **change}), encoding="utf-8")
            [local] = api.get("/api/v1/network/rounds").json()["rounds"]
            assert local["mode"] == "localnet"
            challenge_id = mixed_archive["challenge"]["challenge_id"]
            assert api.get(f"/api/v1/network/rounds/{challenge_id}").status_code == 404
        preview_archive.write_text("{", encoding="utf-8")
        assert api.get("/api/v1/network/rounds/fixture-local").status_code == 200


def test_configured_snapshot_excludes_archive(mixed_archive, tmp_path, monkeypatch):
    snapshot = tmp_path / "snapshot.json"
    state = {"mode": "public-testnet", "netuid": 721, "snapshot_at": time.time()}
    snapshot.write_text(json.dumps(state), encoding="utf-8")
    monkeypatch.setenv("GRIDFLEX_CHAIN_SNAPSHOT", str(snapshot))
    with TestClient(app) as api:
        result = api.get("/api/v1/network/rounds").json()
        assert result["status"] == "observed"
        assert result["rounds"] == []
        challenge_id = mixed_archive["challenge"]["challenge_id"]
        assert api.get(f"/api/v1/network/rounds/{challenge_id}").status_code == 404
        assert api.get("/api/v1/network/rounds/fixture-local").status_code == 404


def test_publication_route_checks_configured_publisher(tmp_path, monkeypatch):
    import apps.api.main as api_main

    data = json.loads(Path(api_main.RECORDED_ROUND).read_text(encoding="utf-8"))
    token = "fixture-publication-key-for-tests-only"
    current = time.time()
    stamp = str(int(current))
    snapshot = tmp_path / "snapshot.json"
    fixture_state = {
        "mode": "public-testnet",
        "netuid": 6,
        "block": data["block"],
        "snapshot_at": current,
        "participants": [{"hotkey": data["hotkey"], "permit": True}],
    }
    snapshot.write_text(json.dumps(fixture_state), encoding="utf-8")
    monkeypatch.setenv("GRIDFLEX_CHAIN_SNAPSHOT", str(snapshot))
    monkeypatch.setenv("GRIDFLEX_DB", str(tmp_path / "jobs.db"))
    monkeypatch.setenv("GRIDFLEX_ROUND_PUBLISH_TOKEN", token)
    monkeypatch.setenv("GRIDFLEX_ROUND_PUBLISH_HOTKEY", data["hotkey"])
    valid_fields = (
        "uid",
        "hotkey",
        "reward",
        "dispatch",
        "report",
        "scores",
        "contributions",
        "verified_latency_ms",
    )
    round_data = {
        **{
            key: data[key]
            for key in (
                "hotkey",
                "block",
                "observed_at",
                "challenge",
                "settings",
                "commitment",
                "proposed_weights",
            )
        },
        "mode": "public-testnet",
        "netuid": 6,
        "ranking": [
            {**{key: row[key] for key in valid_fields}, "response_signature_verified": True}
            for row in data["ranking"]
        ],
    }
    calls = []
    with TestClient(app) as api:
        monkeypatch.setattr(api_main, "SUPA_URL", "https://supabase.test")
        monkeypatch.setattr(
            app.state,
            "store",
            SimpleNamespace(
                publish_round=lambda report: calls.append(report) or "created",
            ),
        )
        route = "/api/v1/network/round-publications"
        body = json.dumps(round_data).encode()
        assert api.post(route, content=body).status_code == 401
        headers = {
            "X-Gridflex-Timestamp": stamp,
            "X-Gridflex-Signature": publication_mac(token, stamp, body),
        }
        assert api.post(route, content=body, headers=headers).json() == {
            "status": "created",
            "provenance": "recorded",
        }
        assert calls[0]["netuid"] == 6
        snapshot.write_text(json.dumps({**fixture_state, "participants": []}), encoding="utf-8")
        assert api.post(route, content=body, headers=headers).status_code == 403
        assert len(calls) == 1
