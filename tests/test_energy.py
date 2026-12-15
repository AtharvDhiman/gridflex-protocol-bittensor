import math

import pytest
from hypothesis import given, settings, strategies as st

from gridflex.adversarial import suite
from gridflex.energy import check
from gridflex.forecasting import features, predict, trained
from gridflex.incentives import WeightBook, audit_commitment, evaluate, normalized, quantize
from gridflex.optimization import baseline, optimize
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge
from gridflex.simulation import run


@settings(max_examples=26, deadline=None)
@given(st.integers(min_value=0, max_value=100_000))
def test_grid_baseline_balance(seed):
    c = make_challenge(ScenarioSettings(seed=seed))
    d = baseline(c)
    report = check(c, d)
    assert report.valid, report.violations
    assert report.ev_kwh == pytest.approx(c.ev.energy_kwh)
    assert report.soc[-1] == pytest.approx(c.battery.terminal_kwh)
    expected = sum(c.interval_h * x.grid_import * c.carbon[h] for h, x in enumerate(d.schedule))
    assert report.emissions == pytest.approx(expected)


@pytest.mark.parametrize("kind", [Kind.negative, Kind.outage, Kind.peak, Kind.constrained])
def test_optimizer_verifier(kind):
    c = make_challenge(ScenarioSettings(kind=kind))
    output = optimize(c)
    ref = check(c, output, 10_000)
    assert ref.valid, ref.violations
    assert ref.soc[-1] == pytest.approx(c.battery.terminal_kwh)
    assert ref.critical_fraction == 1
    assert all(not (x.grid_import > 1e-7 and x.grid_export > 1e-7) for x in output.schedule)
    assert all(not (x.charge > 1e-7 and x.discharge > 1e-7) for x in output.schedule)
    expected = sum(
        c.interval_h * (x.grid_import * c.tariff[h] - x.grid_export * c.export_tariff)
        for h, x in enumerate(output.schedule)
    )
    assert ref.cost == pytest.approx(expected + c.demand_charge * ref.peak + ref.wear)


def test_no_winner_for_physically_impossible_outage():
    result = run(
        ScenarioSettings(kind=Kind.outage, battery_kwh=1, outage_start=0, outage_hours=8, solar_scale=0)
    )
    assert result["winner"] is None
    assert result["status"] == "reference-unavailable"


@pytest.mark.parametrize("kind,kwh", [(Kind.ev_surge, 127), (Kind.normal, 180.1)])
def test_ev_window_roundoff_does_not_reject_feasible_energy(kind, kwh):
    c = make_challenge(ScenarioSettings(kind=kind, ev_kwh=kwh))
    assert check(c, baseline(c)).valid
    window = c.model_dump()
    window["ev"]["energy_kwh"] += 0.001
    with pytest.raises(ValueError, match="EV requirement cannot fit"):
        type(c).model_validate(window)


def test_reward_is_repeatable_given_measured_latency_and_seeds():
    c = make_challenge(ScenarioSettings())
    s = optimize(c)
    base = check(c, baseline(c))
    saved = evaluate(c, s, base, 13, [1, 2, 3])
    assert saved == evaluate(c, s, base, 13, [1, 2, 3])
    assert 0 < saved["reward"] < 1
    assert evaluate(c, s, base, c.budget_ms + 1, [1, 2, 3])["reward"] == 0
    assert normalized(-20, -30, 5) < normalized(-40, -30, 5)
    assert normalized(0, 0, 5) == 0.5
    assert audit_commitment(c.challenge_id, 5) != audit_commitment(c.challenge_id, 6)


def test_adversarial_suite():
    checks = suite()
    assert len(checks) >= 20
    assert all(row["passed"] for row in checks)


def test_duplicate_weights_and_expiry():
    book = WeightBook(duplicate_policy="share")
    for block in (2, 3):
        book.add(4, block, 0.8, "duplicate")
        book.add(5, block, 0.8, "duplicate")
        book.add(6, block, 0.8, "independent")
    assert book.weights(3) == pytest.approx({4: 0.25, 5: 0.25, 6: 0.5})
    assert sum(quantize(book.weights(3)).values()) == 65535
    assert book.weights(100) == {}
    with pytest.raises(ValueError):
        book.add(6, 3, 0.5)
    control = WeightBook()
    control.add(4, 3, 0.8, "duplicate")
    control.add(5, 3, 0.8, "duplicate")
    control.add(6, 3, 0.8, "independent")
    assert control.weights(3) == pytest.approx({4: 1 / 3, 5: 1 / 3, 6: 1 / 3})


def test_forecast_preprocessing_and_runtime():
    x = features(6, 15, 3, 0.1)
    assert x[:2] == pytest.approx([1, 0])
    assert all(trained(key) for key in ("demand", "solar", "ev", "degradation", "anomaly"))
    assert math.isfinite(predict("demand", [x])[0])
