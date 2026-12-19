"""Dispatch equivalence and archived score playback. No wallet, RPC or signature operations."""

import asyncio
import itertools
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from gridflex.energy import balance, check
from gridflex.incentives import EQUIVALENT_POLICY, WeightBook, equivalent_groups, evaluate, fingerprint
from gridflex.optimization import baseline, reference
from gridflex.protocol import Challenge, Dispatch
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge
from neurons import validator
from scripts import energy_worker, hosted_721, verify_signed_round
from scripts.live_status import LiveStatus

SETTINGS = ScenarioSettings(kind=Kind.normal, seed=32000)


def plan(c, shift):
    d = baseline(c)
    for hour, change in ((c.ev.arrival, -shift), (c.ev.departure - 1, shift)):
        d.schedule[hour] = balance(c, hour, ev=d.schedule[hour].ev + change)
    return d


def entry(c, uid, shift, delay=100):
    d = plan(c, shift)
    result = evaluate(c, d, check(c, baseline(c)), delay, [11, 12, 13, 14])
    return {"uid": uid, "dispatch": d.model_dump(), "behavior_digest": fingerprint(d), **result}


@pytest.mark.parametrize("shift", [0.0, 0.05, 0.1])
def test_matching_dispatches_share_one_budget_even_with_different_labels(shift):
    c = make_challenge(SETTINGS)
    ranking = [entry(c, 1, 0), entry(c, 2, 3), entry(c, 3, shift, delay=500)]
    ranking[2]["dispatch"].update(miner="other", strategy="alternative", estimated_cost=-100000)
    assert all(r["report"]["valid"] for r in ranking)
    book = WeightBook(duplicate_policy=EQUIVALENT_POLICY)
    control = WeightBook()
    for block in range(1, 5):
        assert book.record_round(c, block, ranking) == [[1, 3], [2]]
        control.record_round(c, block, ranking[:2])
    weights = book.weights(4)
    assert weights[1] > weights[3] > 0
    assert weights[1] + weights[3] == pytest.approx(control.weights(4)[1])
    assert weights[2] == pytest.approx(control.weights(4)[2])
    assert book.weights(4, eligible={1, 2}) == pytest.approx(control.weights(4))
    assert book.weights(5) == {}


def test_only_eligible_plans_are_grouped_and_capacity_limit_does_not_punish_unqueried_peers():
    c = make_challenge(SETTINGS)
    bad = entry(c, 4, 0)
    invalid = plan(c, 0)
    invalid.schedule[0].grid_import += 1
    bad.update(evaluate(c, invalid, check(c, baseline(c)), 100, [11]), dispatch=invalid.model_dump())
    book = WeightBook(duplicate_policy=EQUIVALENT_POLICY)
    book.record_round(c, 1, [entry(c, uid, 0) for uid in range(1, 6)])
    ranking = [
        entry(c, 1, 0),
        entry(c, 2, 0, delay=c.budget_ms + 1),
        {"uid": 3, "reward": 0, "error": "TimeoutError"},
        bad,
        {"uid": 5, "reward": 0, "error": "round-capacity"},
    ]
    assert book.record_round(c, 2, ranking) == [[1]]
    assert book.weights(2) == {1: 1}
    assert len(book.history[5]) == 1
    assert all(book.history[uid][-1][1] == 0 for uid in (2, 3, 4))


def test_groups_do_not_bridge_distinct_schedules_or_depend_on_response_order():
    c = make_challenge(SETTINGS)
    rows = [entry(c, 1, 0), entry(c, 2, 0.11), entry(c, 3, 0.22)]
    assert equivalent_groups(c, rows[:2]) == [[1, 2]]
    assert equivalent_groups(c, rows[1:]) == [[2, 3]]
    groups = equivalent_groups(c, rows)
    assert len(groups) == 2
    assert all({1, 3} - set(group) for group in groups)
    for ordering in itertools.permutations(rows):
        assert equivalent_groups(c, list(ordering)) == groups


@pytest.mark.parametrize("metric", ["cost", "peak", "emissions", "wear", "shed_kwh", "robustness"])
def test_materially_different_measured_outcomes_get_separate_credit(metric):
    c = make_challenge(SETTINGS)
    rows = [entry(c, 1, 0), entry(c, 2, 0)]
    if metric == "robustness":
        rows[1]["scores"]["robustness"] -= 0.02
    else:
        rows[1]["report"][metric] += 10
    assert equivalent_groups(c, rows) == [[1], [2]]


def test_history_is_bound_to_hotkey_and_policy_after_restart():
    c = make_challenge(SETTINGS)
    book = WeightBook(duplicate_policy=EQUIVALENT_POLICY)
    book.record_round(c, 12, [entry(c, 1, 0), entry(c, 2, 3), entry(c, 3, 0)])
    previous = json.loads(
        json.dumps(
            {
                "history_policy": book.policy(),
                "history": book.history,
                "score_hotkeys": {1: "a", 2: "b", 3: "c"},
            }
        )
    )
    state = {"participants": [{"uid": uid, "hotkey": name} for uid, name in enumerate("bac", 1)]}
    recovered = validator.restore_scores(previous, state, history_policy=book.policy())
    assert recovered.weights(12)[2] == book.weights(12)[1]
    assert recovered.weights(12)[1] == book.weights(12)[2]
    assert validator.restore_scores(previous, state).weights(12) == {}
    previous["history_policy"] = WeightBook().policy()
    assert not validator.restore_scores(previous, state, history_policy=book.policy()).history


def test_archived_metrics_still_replay_with_pinned_historical_policy(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "benchmarks" / "testnet"
    report = json.loads((folder / "round-721.json").read_text(encoding="utf8"))
    transcripts = json.loads((folder / "signatures-721.json").read_text(encoding="utf8"))

    def decoded_for_scoring_only(transcript, validator, miner):
        return (
            Challenge.model_validate_json(transcript["challenge"]),
            Dispatch.model_validate_json(transcript["dispatch"]),
        )

    monkeypatch.setattr(verify_signed_round, "authenticate", decoded_for_scoring_only)
    result = verify_signed_round.replay(report, transcripts)
    assert result["recomputed_weights"] == {
        int(uid): value for uid, value in report["proposed_weights"].items()
    }
    with pytest.raises(ValueError, match="history policy"):
        verify_signed_round.replay(report, transcripts, duplicate_policy=EQUIVALENT_POLICY)


def test_validator_and_replay_recompute_the_same_groups(monkeypatch):
    peers = {uid: f"https://peer{uid}.invalid" for uid in (1, 2, 3)}
    state = {
        "network": "offchain",
        "block": 100,
        "participants": [{"uid": uid, "hotkey": str(uid), "permit": uid == 0} for uid in range(4)],
    }
    responses = {}

    async def fake_reply(http, wallet, address, hotkey, challenge, *, transcript):
        dispatch = plan(challenge, {"1": 0, "2": 3, "3": 0.05}[hotkey])
        dispatch.miner = hotkey
        dispatch.challenge_hash = challenge.integrity
        responses[hotkey] = (challenge, dispatch)
        return dispatch, 100.0, None

    monkeypatch.setattr(validator, "query", fake_reply)
    monkeypatch.setattr(validator, "reference", lambda c: reference(c, heavy=False))
    book = WeightBook(duplicate_policy=EQUIVALENT_POLICY)
    report = asyncio.run(
        validator.round_scores(
            None,
            validator.TRIAL_MODE,
            0,
            SimpleNamespace(hotkey=SimpleNamespace(ss58_address="0")),
            book,
            peers,
            SETTINGS,
            state=state,
        )
    )
    assert report["reward_groups"] == [[1, 3], [2]]
    monkeypatch.setattr(verify_signed_round, "authenticate", lambda pair, *args: pair)
    replayed = verify_signed_round.replay(report, responses, duplicate_policy=EQUIVALENT_POLICY)
    assert replayed["recomputed_weights"] == report["proposed_weights"]
    report["reward_groups"] = [[1], [2], [3]]
    with pytest.raises(ValueError, match="reward groups"):
        verify_signed_round.replay(report, responses, duplicate_policy=EQUIVALENT_POLICY)


@pytest.mark.parametrize("delegated", [False, True])
def test_hosted_policy_migration_then_restart(delegated, tmp_path, monkeypatch):
    """Exercise both real evaluation entry points with mocked transport and fixture identities."""
    identities = {uid: f"fixture-{uid}" for uid in range(3)}
    for module in (energy_worker, hosted_721):
        monkeypatch.setattr(module, "IDENTITIES", identities)
    sessions = {uid: f"fixture-session-{uid}" for uid in identities} if delegated else identities
    signers = {
        uid: SimpleNamespace(hotkey=SimpleNamespace(ss58_address=key)) for uid, key in sessions.items()
    }
    observation = {
        "mode": "public-testnet" if delegated else "simulation",
        "network": "test" if delegated else "offchain",
        "netuid": 721 if delegated else 0,
        "snapshot_at": time.time(),
        "participants": [
            {"uid": uid, "hotkey": key, "permit": uid == 0} for uid, key in identities.items()
        ],
    }
    request = energy_worker.public_request("fixture", signers)
    cert = {
        "deployment": "fixture",
        "expires_at": int(time.time()) + 300,
        "identities": {str(uid): key for uid, key in identities.items()},
        "sessions": {str(uid): key for uid, key in sessions.items()},
    }
    monitor = LiveStatus(tmp_path, cert)
    missing = set()

    async def fake_reply(http, wallet, address, hotkey, challenge, *, transcript):
        if hotkey in missing:
            return None, 20.0, "ConnectError"
        uid = next(uid for uid, key in sessions.items() if key == hotkey)
        dispatch = plan(challenge, 0.05 * uid)
        dispatch.miner = hotkey
        dispatch.strategy = hosted_721.STRATEGIES[uid]
        dispatch.challenge_hash = challenge.integrity
        return dispatch, 100.0, None

    monkeypatch.setattr(validator, "query", fake_reply)
    monkeypatch.setattr(validator, "reference", lambda c: reference(c, heavy=False))
    monkeypatch.setattr(energy_worker, "verify_authority", lambda *args: None)

    async def cycle(block, previous):
        state = {**observation, "block": block}
        if delegated:
            return await energy_worker.evaluate(
                state, request, cert, signers, {}, previous, SETTINGS, origin="https://fixture.invalid"
            )
        sockets = {uid: tmp_path / f"fixture-{uid}.sock" for uid in hosted_721.STRATEGIES}
        return await hosted_721.evaluate_pair(state, signers[0], sockets, previous, settings=SETTINGS)

    previous = {
        "mode": energy_worker.PROFILE if delegated else "simulation",
        "deployment": "fixture",
        "block": 1,
        "history_policy": WeightBook().policy(),
        "score_hotkeys": {"1": sessions[1]},
        "history": {"1": [[1, 0.01, "legacy"]]},
    }
    for block in (2, 3):
        if block == 3 and delegated:
            missing.add(sessions[1])
            with pytest.raises(energy_worker.IncompleteRound):
                asyncio.run(cycle(block, previous))
            missing.clear()
        result = asyncio.run(cycle(block, previous))
        assert result["history_policy"]["duplicate_policy"] == EQUIVALENT_POLICY
        assert result["reward_groups"] == [[1, 2]]
        assert "submission" not in result
        for uid in (1, 2):
            assert [s[0] for s in result["history"][uid]] == list(range(2, block + 1))
        previous = json.loads(json.dumps(result))
        if delegated:
            assert result["chain_writes"] is False
            monitor.record(result)
            assert monitor.snapshot()["last_round"]["block"] == block
            monitor = LiveStatus(tmp_path, cert)
            assert len(monitor.snapshot()["history"]) == block - 1
