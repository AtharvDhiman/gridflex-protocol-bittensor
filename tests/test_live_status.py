import asyncio
import json
import time

import pytest

from scripts import hosted_721
from scripts.live_status import HISTORY_LIMIT, LiveStatus


@pytest.fixture
def certificate():
    return {
        "deployment": "a" * 32,
        "expires_at": int(time.time()) + 3600,
        "identities": {str(uid): key for uid, key in hosted_721.IDENTITIES.items()},
        "sessions": {str(uid): f"session-{uid}" for uid in hosted_721.IDENTITIES},
        "signatures": {"0": "private-sentinel"},
    }


def report(cert, block=123):
    return {
        "network": "offchain",
        "mode": "offchain-delegated",
        "status": "evaluated",
        "netuid": 721,
        "block": block,
        "observed_at": time.time(),
        "hotkey": cert["sessions"]["0"],
        "operator_count": 1,
        "chain_writes": False,
        "observation": {
            "network": "test",
            "netuid": 721,
            "block": block,
            "registered": hosted_721.IDENTITIES,
        },
        "deployment": cert["deployment"],
        "authorization": cert,
        "challenge": "private-sentinel",
        "proposed_weights": {2: 1.0},
        "ranking": [
            {
                "uid": uid,
                "hotkey": cert["sessions"][str(uid)],
                "dispatch": {"strategy": name, "schedule": ["private-sentinel"]},
                "response_signature_verified": True,
                "report": {"valid": uid == 2, "debug": "private-sentinel"},
                "reward": 0.73 if uid == 2 else 0,
                "verified_latency_ms": uid * 12.5,
            }
            for uid, name in hosted_721.STRATEGIES.items()
        ],
    }


def test_public_projection_and_health(tmp_path, certificate, monkeypatch):
    live = LiveStatus(tmp_path, certificate)
    assert live.snapshot()["status"] == "starting"
    assert live.snapshot()["last_round"] is None
    sample = report(certificate)
    live.record(sample)
    current = live.snapshot()
    assert current["status"] == "online" and current["validator"]["permit"] is True
    assert current["last_round"]["verified_replies"] == 2
    first, second = current["last_round"]["miners"]
    assert first["uid"] == 2 and first["latency_ms"] == 25 and first["weight"] == 1
    assert second["uid"] == 1 and second["weight"] == 0 and not second["valid"]
    assert {m["uid"]: m["weight"] for m in current["history"][0]["miners"]} == {1: 0, 2: 1}
    for text in (json.dumps(current), (tmp_path / "live-history.json").read_text()):
        assert "private-sentinel" not in text
        assert certificate["deployment"] not in text
        for key in ("authorization", "ranking", "dispatch", "signature", "challenge"):
            assert key not in text
    first["reward"] = -1
    assert live.snapshot()["last_round"]["miners"][0]["reward"] == 0.73
    live.pause()
    assert live.snapshot()["status"] == "paused"
    assert live.snapshot()["validator"]["permit"] is None
    live.record(sample)
    assert live.snapshot()["status"] == "paused"  # A duplicate cannot restore health.
    live.record(report(certificate, 124))
    assert live.snapshot()["status"] == "online"
    monkeypatch.setattr(time, "time", lambda: sample["observed_at"] + hosted_721.HEALTH_LIMIT + 10)
    assert live.snapshot()["status"] == "stale"
    assert live.snapshot()["validator"]["permit"] is None
    monkeypatch.setattr(time, "time", lambda: certificate["expires_at"])
    assert live.snapshot()["status"] == "expired"
    with pytest.raises(ValueError):
        live.record(report(certificate, 125))


def detailed_report(cert, block=123):
    sample = report(cert, block)
    sample["challenge"] = {
        "integrity": "ab" * 32,
        "scenario_id": "private-sentinel",
        "challenge_id": "private-sentinel",
    }
    sample["settings"] = {"seed": "private-sentinel"}
    sample["revealed_seed"] = "private-sentinel"
    parts = dict(cost=0.28, peak=0.17, robustness=0.1, carbon=0.09, battery=0.05, latency=0.04)
    for row in sample["ranking"]:
        if row["uid"] == 2:
            row["contributions"] = {**parts, "debug": "private-sentinel"}
            row["report"]["violations"] = []
        else:
            row["contributions"] = dict.fromkeys(parts, 0.0)
            row["report"]["violations"] = [
                "0:battery-soc",
                "21:battery-soc",
                "deadline",
                "private-sentinel",
                "1:private-sentinel:energy-balance",
                {"debug": "private-sentinel"},
            ]
    return sample


def test_diagnostics_only_in_latest_verified_round(tmp_path, certificate):
    live = LiveStatus(tmp_path, certificate)
    sample = detailed_report(certificate)
    live.record(sample)
    current = live.snapshot()
    latest = current["last_round"]
    assert latest["challenge_digest"] == "ab" * 32
    first, second = latest["miners"]
    assert first["valid"] and first["violations"] == []
    assert first["contributions"] == dict(
        cost=0.28, peak=0.17, robustness=0.1, carbon=0.09, battery=0.05, latency=0.04
    )
    assert second["violations"] == ["battery-soc", "deadline"]
    assert not any(second["contributions"].values())
    text = json.dumps(current, allow_nan=False)
    for key in ("private-sentinel", "scenario_id", "challenge_id", "settings", "seed", "dispatch"):
        assert key not in text
    # A consumer cannot mutate the next response. A restored process only has aggregates.
    first["contributions"]["cost"] = -1
    second["violations"].clear()
    assert json.dumps(live.snapshot()["last_round"]) == json.dumps(json.loads(text)["last_round"])
    saved = (tmp_path / "live-history.json").read_text()
    restored = LiveStatus(tmp_path, certificate).snapshot()
    for source in (saved, json.dumps(current["history"]), json.dumps(restored)):
        for forbidden in ("private-sentinel", "challenge_digest", "contributions", "violations"):
            assert forbidden not in source
    assert restored["history"] == current["history"]
    live.record(report(certificate, 124))
    assert "challenge_digest" not in live.snapshot()["last_round"]
    assert all("contributions" not in m for m in live.snapshot()["last_round"]["miners"])


@pytest.mark.parametrize("bad", [True, -0.1, 1.1, float("nan"), float("inf"), "private-sentinel", 0.03])
def test_malformed_diagnostics_do_not_hide_round(tmp_path, certificate, bad):
    live = LiveStatus(tmp_path, certificate)
    sample = detailed_report(certificate)
    sample["challenge"]["integrity"] = "A" * 64
    for row in sample["ranking"]:
        row["contributions"]["cost"] = bad
        row["report"]["violations"] = ["private-sentinel"]
    live.record(sample)
    current = live.snapshot()
    assert current["status"] == "online"
    latest = current["last_round"]
    assert "challenge_digest" not in latest
    assert all("contributions" not in m and "violations" not in m for m in latest["miners"])
    assert "private-sentinel" not in json.dumps(current, allow_nan=False)


def test_history_survives_restart_and_rejects_malformed_storage(tmp_path, certificate):
    live = LiveStatus(tmp_path, certificate)
    for block in range(1, HISTORY_LIMIT + 4):
        sample = detailed_report(certificate, block)
        sample["ranking"][0]["report"] = {"valid": True, "violations": []}
        sample["ranking"][0]["reward"] = 0.73
        sample["ranking"][0]["contributions"] = sample["ranking"][1]["contributions"]
        weight = block / 100
        sample["proposed_weights"] = {1: weight, 2: 1 - weight}
        live.record(json.loads(json.dumps(sample)))
    live.record(report(certificate, 1))
    assert len(json.dumps(live.snapshot(), allow_nan=False).encode()) < 65_536
    restored = LiveStatus(tmp_path, certificate).snapshot()
    assert restored["status"] == "starting"
    assert restored["validator"]["permit"] is None
    for row in restored["history"]:
        weight = row["block"] / 100
        assert {m["uid"]: m["weight"] for m in row["miners"]} == {1: weight, 2: 1 - weight}
    assert restored["last_round"]["miners"][0]["weight"] == (HISTORY_LIMIT + 3) / 100
    assert [r["block"] for r in restored["history"]] == list(range(4, HISTORY_LIMIT + 4))
    different = {**certificate, "deployment": "b" * 32}
    assert LiveStatus(tmp_path, different).snapshot()["history"] == []
    path = tmp_path / "live-history.json"
    data = json.loads(path.read_text())
    data["history"][-1]["miners"][0]["reward"] = "private-sentinel"
    for damaged in (json.dumps(data), "{}", "not json", "x" * 100_000):
        path.write_text(damaged)
        assert LiveStatus(tmp_path, certificate).snapshot()["history"] == []


@pytest.mark.parametrize(
    "changes",
    [
        {"mode": "public-testnet"},
        {"submission": {}},
        {"deployment": "b" * 32},
        {"chain_writes": True},
        {"hotkey": "someone-else"},
    ],
)
def test_mixed_provenance_rejected(tmp_path, certificate, changes):
    live = LiveStatus(tmp_path, certificate)
    with pytest.raises(ValueError):
        live.record({**report(certificate), **changes})
    assert live.snapshot()["history"] == []


def test_invalid_metrics_and_unverified_replies_rejected(tmp_path, certificate):
    live = LiveStatus(tmp_path, certificate)
    for key, value in [("reward", float("nan")), ("response_signature_verified", False)]:
        sample = report(certificate)
        sample["ranking"][1][key] = value
        with pytest.raises(ValueError):
            live.record(sample)
    assert live.snapshot()["history"] == []


@pytest.mark.parametrize(
    ("reward", "weights"),
    [(0.99, {2: 1}), (0, {1: 0.6, 2: 0.4}), (0, {2: 0.7}), (0, {})],
)
def test_rejected_rewards_and_inconsistent_weights_cannot_enter_history(
    tmp_path, certificate, reward, weights
):
    live = LiveStatus(tmp_path, certificate)
    sample = report(certificate)
    sample["ranking"][0]["reward"] = reward
    sample["proposed_weights"] = weights
    with pytest.raises(ValueError):
        live.record(sample)
    assert live.snapshot()["history"] == []


def test_weight_roundoff_and_no_eligible_miners(tmp_path, certificate):
    live = LiveStatus(tmp_path, certificate)
    sample = report(certificate)
    sample["proposed_weights"] = {2: 1 - 1e-10}
    live.record(sample)
    rejected = report(certificate, block=124)
    rejected["ranking"][1]["report"]["valid"] = False
    rejected["ranking"][1]["reward"] = 0
    with pytest.raises(ValueError):
        live.record(rejected)
    rejected["proposed_weights"] = {}
    live.record(rejected)
    assert len(LiveStatus(tmp_path, certificate).snapshot()["history"]) == 2


def test_signed_round_with_disposable_keys(tmp_path, monkeypatch):
    pytest.importorskip("bittensor")
    from gridflex.round_delegation import issue
    from gridflex.scenarios import ScenarioSettings
    from scripts import energy_worker as worker
    from scripts.signed_http_smoke import dev_wallet

    owners = {uid: dev_wallet(f"//Alice//Status{uid}") for uid in range(3)}
    wallets = {uid: dev_wallet(f"//Bob//Status{uid}") for uid in range(3)}
    registered = {uid: w.hotkey.ss58_address for uid, w in owners.items()}
    monkeypatch.setattr(hosted_721, "IDENTITIES", registered)
    monkeypatch.setattr(worker, "IDENTITIES", registered)
    request = worker.public_request("a" * 32, wallets)
    cert = issue(owners, registered, request["sessions"], request["deployment"])
    state = {
        "mode": "public-testnet",
        "network": "test",
        "netuid": 721,
        "block": 1234,
        "snapshot_at": time.time(),
        "participants": [
            {"uid": uid, "permit": uid == 0, "hotkey": addr} for uid, addr in registered.items()
        ],
    }
    actual = asyncio.run(
        worker.evaluate(
            state, request, cert, wallets, worker.make_solvers(wallets), None, ScenarioSettings(seed=21)
        )
    )
    live = LiveStatus(tmp_path, cert)
    live.record(actual)
    latest = live.snapshot()["last_round"]
    assert latest["verified_replies"] == 2
    assert sum(m["weight"] for m in latest["miners"]) == pytest.approx(1)
    assert all(m["valid"] and m["latency_ms"] > 0 for m in latest["miners"])
    assert latest["challenge_digest"] == actual["challenge"]["integrity"]
    assert actual["challenge"]["challenge_id"] not in json.dumps(latest)
    for miner in latest["miners"]:
        assert sum(miner["contributions"].values()) == pytest.approx(miner["reward"])
        assert miner["violations"] == []
