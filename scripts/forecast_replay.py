"""Causal rolling-horizon dispatch experiment with deterministic synthetic observations."""

import argparse
import json
from math import sqrt
from statistics import mean
from time import perf_counter

from gridflex.chain import save_json
from gridflex.energy import balance, check
from gridflex.optimization import optimize, submission
from gridflex.protocol import Challenge
from gridflex.scenarios import ScenarioSettings, make_challenge, realized_step


def window(challenge, h, soc, remaining_ev, forecast_load, forecast_generation):
    data = challenge.model_dump()
    hours = challenge.n - h
    ev = challenge.ev
    arrival = max(0, ev.arrival - h)
    departure = max(arrival + 1, ev.departure - h)
    if remaining_ev <= 1e-5:
        remaining_ev = 0
    data.update(
        load_kw=forecast_load,
        solar_kw=forecast_generation,
        wind_kw=None,
        buildings={},
        critical_kw=[0.20 * x for x in forecast_load],
        flex_kw=[0] * hours,
        battery={**data["battery"], "initial_kwh": soc},
        ev={**data["ev"], "arrival": arrival, "departure": departure, "energy_kwh": remaining_ev},
    )
    for key in ("tariff", "carbon", "grid_kw", "export_prices"):
        if data[key] is not None:
            data[key] = data[key][h:]
    return Challenge.model_validate(data)


def study(seed):
    c = make_challenge(ScenarioSettings(seed=seed), "replay-study")
    b = c.battery
    soc, remaining_ev = b.initial_kwh, c.ev.energy_kwh
    last_load_error = last_solar_error = 0.0
    actual_load, actual_generation, planned = [], [], []
    errors, original_errors, dispatch_rows = [], [], []
    started = perf_counter()
    for h in range(c.n):
        # Predictions are recorded before revealing this interval.
        load_prediction = max(0, c.load_kw[h] + last_load_error)
        pv_prediction = max(0, c.solar_kw[h] + last_solar_error)
        load, generation = realized_step(c, seed + 20004, h)
        actual_load.append(load)
        actual_generation.append(generation)
        errors.append((load_prediction - load, pv_prediction - generation))
        last_load_error, last_solar_error = load - c.load_kw[h], generation - c.solar_kw[h]
        original_errors.append((-last_load_error, -last_solar_error))
        if c.n - h >= 4:
            horizon_load = [load] + [max(0, x + 0.5 * last_load_error) for x in c.load_kw[h + 1 :]]
            horizon_pv = [generation] + [max(0, x + 0.5 * last_solar_error) for x in c.solar_kw[h + 1 :]]
            forecast = window(c, h, soc, remaining_ev, horizon_load, horizon_pv)
            candidate = optimize(forecast, mode="robust")
            if check(forecast, candidate, 1e10).valid:
                planned = list(candidate.schedule)
        if not planned:
            raise RuntimeError(f"No feasible forecast plan at interval {h}")
        step = planned.pop(0)
        # Keep flexible demand on its original interval in this forecast policy.
        result = balance(c, h, step.charge, step.discharge, step.ev, c.flex_kw[h], load, generation)
        dispatch_rows.append(result.model_copy(update={"flex": 0}))
        soc += c.interval_h * (
            step.charge * b.charge_efficiency - step.discharge / b.discharge_efficiency
        )
        soc = min(b.capacity_kwh, max(b.minimum_kwh, soc))
        remaining_ev = max(0, remaining_ev - step.ev * c.interval_h)
    actual = window(c, 0, b.initial_kwh, c.ev.energy_kwh, actual_load, actual_generation)
    dispatch = submission(actual, "CausalRollingStudy", dispatch_rows, started, "feasible")
    report = check(actual, dispatch)
    return {
        "seed": seed,
        "provenance": "synthetic-closed-loop-study",
        "steps": c.n,
        "updated_rmse_kw": [sqrt(mean(x[i] ** 2 for x in errors)) for i in range(2)],
        "initial_rmse_kw": [sqrt(mean(x[i] ** 2 for x in original_errors)) for i in range(2)],
        "report": report.json(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=".runtime/forecast-replay.json")
    args = parser.parse_args()
    result = study(201)
    save_json(args.output, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
