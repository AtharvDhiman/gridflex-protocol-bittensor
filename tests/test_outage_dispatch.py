import pytest

from gridflex.energy import check
from gridflex.incentives import evaluate
from gridflex.optimization import baseline, eco, optimize, rolling_dispatch, rule
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge


@pytest.mark.parametrize("seed", range(10009, 10100, 15))
def test_outage_proposals_meet_the_independent_shedding_cap(seed):
    c = make_challenge(ScenarioSettings(kind=Kind.outage, seed=seed, uncertainty=0.05))
    original = c.digest()
    tariff, carbon, rolling = rule(c), eco(c), rolling_dispatch(c)
    assert c.digest() == original
    reference = optimize(c)
    assert reference.solver_status == "optimal"
    cap = sum(step.shed for step in reference.schedule) * c.interval_h
    assert check(c, reference, cap).valid
    base = check(c, baseline(c))
    for dispatch in (tariff, carbon, rolling):
        # Score the dispatch itself independently of the test runner's cold start.
        result = evaluate(c, dispatch, base, latency_ms=10, seeds=[7, 8], allowed_unserved=cap)
        assert result["report"]["valid"], result["report"]["violations"]
        assert result["report"]["critical_fraction"] == 1
        assert result["report"]["shed_kwh"] == pytest.approx(cap)
        assert result["reward"] > 0
        assert not check(c, dispatch).valid  # Unserved energy still needs a certified allowance.
    assert check(c, carbon, cap).emissions < check(c, tariff, cap).emissions


@pytest.mark.parametrize("start", [0, 23])
def test_one_sided_recharging_keeps_terminal_energy(start):
    c = make_challenge(ScenarioSettings(kind=Kind.outage, outage_start=start, outage_hours=1))
    for solver in (rule, eco, rolling_dispatch):
        dispatch = solver(c)
        report = check(c, dispatch)
        assert report.valid, report.violations
        assert dispatch.schedule[start].discharge > 0
        assert report.soc[-1] == pytest.approx(c.battery.terminal_kwh)


def test_inadequate_storage_still_fails_critical_load_validation():
    c = make_challenge(
        ScenarioSettings(kind=Kind.outage, battery_kwh=1, outage_start=0, outage_hours=8, solar_scale=0)
    )
    for solver in (rule, eco):
        dispatch = solver(c)
        report = check(c, dispatch, allowed_unserved=sum(c.load_kw))
        assert not report.valid
        assert any(reason.endswith(":critical-load") for reason in report.violations)
