"""Compare optimizers on the published CityLearn 2022 phase-all input files."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

from gridflex.energy import check
from gridflex.optimization import baseline, optimize
from gridflex.protocol import Battery, Challenge, EV

CITYLEARN_REF = "8b438c36faf55784d0d90c70d07d741e5d7238fe"


def series(path, key):
    with path.open(newline="", encoding="utf8") as source:
        return [float(row[key]) for row in csv.DictReader(source)]


def load(root, building, offset, steps):
    schema = json.loads((root / "schema.json").read_text(encoding="utf8"))
    block = schema["buildings"][building]
    interval = schema.get("seconds_per_time_step", 3600) / 3600
    if interval not in (0.25, 0.5, 1, 2):
        raise ValueError("Unsupported CityLearn step resolution")
    files = {key: root / block[key] for key in ("energy_simulation", "pricing", "carbon_intensity")}
    end = offset + steps
    load_kw = [
        value / interval
        for value in series(files["energy_simulation"], "non_shiftable_load")[offset:end]
    ]
    pv = block["pv"]["attributes"]
    solar = series(files["energy_simulation"], "solar_generation")[offset:end]
    if pv.get("generation_mode", "per_kw") in ("per_kw", "normalized"):
        solar_kw = [value * pv["nominal_power"] / 1000 for value in solar]
    elif pv["generation_mode"] in ("absolute", "kwh"):
        solar_kw = [value / interval for value in solar]
    else:
        raise ValueError("Unsupported CityLearn PV generation mode")
    tariff = series(files["pricing"], "electricity_pricing")[offset:end]
    carbon = series(files["carbon_intensity"], "carbon_intensity")[offset:end]
    spec = block["electrical_storage"]["attributes"]
    capacity = spec["capacity"]
    key = f"citylearn-{building}-{offset}"
    challenge = Challenge(
        challenge_id=key,
        scenario_id=key,
        interval_h=interval,
        load_kw=load_kw,
        solar_kw=solar_kw,
        tariff=tariff,
        carbon=carbon,
        grid_kw=[max(15, 2 * max(load_kw))] * steps,
        export_limit_kw=max(15, max(solar_kw)),
        critical_kw=[0.5 * kw for kw in load_kw],
        flex_kw=[0] * steps,
        export_tariff=0,
        demand_charge=0,
        battery=Battery(
            capacity_kwh=capacity,
            initial_kwh=capacity * 0.5,
            terminal_kwh=capacity * 0.5,
            minimum_kwh=0,
            rate_kw=spec["nominal_power"],
            charge_efficiency=spec["efficiency"] ** 0.5,
            discharge_efficiency=spec["efficiency"] ** 0.5,
        ),
        ev=EV(arrival=0, departure=steps, energy_kwh=0, rate_kw=0),
    )
    return challenge, {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files.values()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data_path", type=Path)
    cli.add_argument("--building", default="Building_1")
    cli.add_argument("--output", type=Path, default=Path("benchmarks/citylearn-measured.json"))
    args = cli.parse_args()
    rows = []
    for index in [1, 25, 49, 73, 97, 121, 145]:
        c, hashes = load(args.data_path, args.building, index, 24)
        ref = check(c, baseline(c))
        candidate = check(c, optimize(c))
        rows.append(
            {
                "offset": index,
                "valid": candidate.valid,
                "baseline_cost": ref.cost,
                "optimized_cost": candidate.cost,
                "baseline_peak": ref.peak,
                "optimized_peak": candidate.peak,
            }
        )
    evidence = {
        "provenance": "CityLearn profiles with GridFlex energy model",
        "dataset": "citylearn_challenge_2022_phase_all",
        "upstream_ref": CITYLEARN_REF,
        "building": args.building,
        "files_sha256": hashes,
        "rows": rows,
        "mean_baseline_cost": mean(row["baseline_cost"] for row in rows),
        "mean_optimized_cost": mean(row["optimized_cost"] for row in rows),
    }
    args.output.write_text(json.dumps(evidence, indent=2), encoding="utf8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
