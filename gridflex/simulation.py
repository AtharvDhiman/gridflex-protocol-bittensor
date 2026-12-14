import secrets
from time import perf_counter

from gridflex.incentives import audit_commitment, evaluate
from gridflex.optimization import Miner, baseline, miners, network_strategy, reference
from gridflex.scenarios import ScenarioSettings, make_challenge


def explain(c, dispatch, metrics, before):
    if not metrics["valid"]:
        return ["Validator rejected this dispatch: " + ", ".join(metrics["violations"][:4])]
    notes = []
    charges = [h for h, x in enumerate(dispatch.schedule) if x.charge > 0.01]
    discharges = [h for h, x in enumerate(dispatch.schedule) if x.discharge > 0.01]
    if charges:
        notes.append(
            "Battery charging concentrated at " + ", ".join(f"{h:02d}:00" for h in charges[:6]) + "."
        )
    if discharges:
        notes.append(f"Storage discharged during {len(discharges)} intervals.")
    notes += [
        f"EVs received {metrics['ev_kwh']:.1f} kWh before the departure deadline.",
        f"Terminal storage was verified at {metrics['soc'][-1]:.1f} kWh.",
    ]
    reduction = before["peak"] - metrics["peak"]
    if reduction > 0.01:
        notes.append(f"Peak import fell by {reduction:.1f} kW compared with the scheduled baseline.")
    if any(not value for value in c.grid_kw):
        notes.append(
            f"Critical service was maintained with {metrics['shed_kwh']:.1f} kWh of non-critical load unserved."
        )
    return notes


def run(settings: ScenarioSettings, *, heavy=True, seed=None, extended=False):
    c = make_challenge(settings)
    secret = secrets.randbits(64) if seed is None else seed
    commitment = audit_commitment(c.challenge_id, secret)
    ref, feasible, optimal = reference(c, heavy)
    outage = any(not v for v in c.grid_kw)
    if outage and (feasible is None or not feasible.valid or optimal.solver_status != "optimal"):
        return {
            "status": "reference-unavailable",
            "provenance": "simulation",
            "challenge": c.model_dump(),
            "scenario": settings.model_dump(),
            "baseline": ref.json(),
            "winner": None,
            "miners": [],
        }
    cap = feasible.shed_kwh if outage else 0
    submissions = []
    strategies = miners(c, heavy)
    if heavy and extended:
        strategies += [
            Miner(
                "LinearDispatch",
                "HiGHS continuous carbon-aware dispatch",
                network_strategy(c, "LinearDispatch"),
            ),
            Miner(
                "RollingReserve",
                "Rolling-horizon reserve dispatch",
                network_strategy(c, "RollingReserve"),
            ),
        ]
    for strategy in strategies:
        started = perf_counter()
        dispatch = optimal if strategy.name == "PowerX" else strategy.solve(c)
        elapsed = dispatch.runtime_ms if strategy.name == "PowerX" else (perf_counter() - started) * 1000
        verify_started = perf_counter()
        result = evaluate(c, dispatch, ref, elapsed, [secret + i for i in range(4)], cap)
        result["validator_ms"] = (perf_counter() - verify_started) * 1000
        submissions.append(
            {
                "name": strategy.name,
                "method": strategy.method,
                "dispatch": dispatch.model_dump(),
                **result,
                "explanation": explain(c, dispatch, result["report"], ref.json()),
            }
        )
    submissions.sort(key=lambda x: (-x["reward"], x["name"]))
    winner = next((x for x in submissions if x["report"]["valid"]), None)
    return {
        "provenance": "simulation",
        "status": "complete" if winner else "no-feasible-dispatch",
        "scenario": settings.model_dump(),
        "challenge": c.model_dump(),
        "commitment": commitment,
        "revealed_seed": str(secret),
        "baseline": ref.json(),
        "baseline_dispatch": baseline(c).model_dump(),
        "allowed_unserved_kwh": cap,
        "winner": winner["name"] if winner else None,
        "miners": submissions,
    }
