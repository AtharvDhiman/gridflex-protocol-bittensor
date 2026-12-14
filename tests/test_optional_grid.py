import pytest

from gridflex.energy import check
from gridflex.incentives import evaluate
from gridflex.network_physics import verify_campus_dispatch
from gridflex.optimization import baseline
from gridflex.protocol import Challenge
from gridflex.scenarios import ScenarioSettings, make_challenge


def test_ac_gate_on_physics_valid_but_congested_schedule():
    pytest.importorskip("pandapower")
    seed = make_challenge(ScenarioSettings())
    n = 4
    scenario = seed.model_dump()
    scenario.update(
        network_model="campus-ac-v1",
        load_kw=[135] * n,
        solar_kw=[0] * n,
        tariff=[0.2] * n,
        carbon=[0.3] * n,
        grid_kw=[200] * n,
        critical_kw=[40] * n,
        flex_kw=[0] * n,
        buildings={"Commercial": [20] * n, "Residential": [105] * n, "Industrial": [10] * n},
        ev={"arrival": 0, "departure": n, "energy_kwh": 0, "rate_kw": 0},
    )
    challenge = Challenge.model_validate(scenario)
    candidate = baseline(challenge)
    reference = check(challenge, candidate)
    assert reference.valid
    result = evaluate(challenge, candidate, reference, 1, [3], network_verify=verify_campus_dispatch)
    assert result["reward"] == 0
    assert any("ac:line" in violation for violation in result["report"]["violations"])
    assert len(result["network_verification"]["loss_kw"]) == n
