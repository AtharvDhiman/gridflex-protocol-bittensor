"""Replay January 2007 household demand with day-ahead GridFlex battery schedules."""

import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

from gridflex.energy import balance, check
from gridflex.optimization import baseline, optimize
from gridflex.protocol import EV, Battery, Challenge, Dispatch

URL = "https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip"
SHA256 = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
START = date(2007, 1, 1)
END = date(2007, 2, 1)
DAY = timedelta(days=1)
RATES = {
    "time_of_use": [0.34 if 17 <= h < 21 else 0.12 for h in range(24)],
    "flat_control": [0.20] * 24,
}
STORAGE = Battery(
    capacity_kwh=5,
    initial_kwh=2.5,
    terminal_kwh=2.5,
    minimum_kwh=0.5,
    rate_kw=2,
    charge_efficiency=0.95,
    discharge_efficiency=0.95,
    cycling_cost=0.025,
)


def hourly_loads(lines):
    """Keep only complete days, using the source's calendar labels without a timezone shift."""
    rows = csv.reader(lines, delimiter=";")
    if next(rows, [])[:3] != ["Date", "Time", "Global_active_power"]:
        raise ValueError("Unexpected UCI meter columns")
    minutes = {START + DAY * i: [] for i in range(-1, (END - START).days)}
    previous = None
    for row in rows:
        stamp = datetime.strptime(f"{row[0]} {row[1]}", "%d/%m/%Y %H:%M:%S")
        if stamp.second or (previous is not None and stamp <= previous):
            raise ValueError("Expected increasing timestamps on minute boundaries")
        previous = stamp
        day = stamp.date()
        if day >= END:
            break
        if day not in minutes or row[2] in ("", "?"):
            continue
        kw = float(row[2])
        if not math.isfinite(kw) or kw < 0:
            raise ValueError("Invalid meter reading")
        minutes[day].append(kw)
    # With unique, ordered minute labels, 1,440 samples imply a full day.
    return {
        day: [math.fsum(values[i : i + 60]) / 60 for i in range(0, 1440, 60)]
        for day, values in minutes.items()
        if len(values) == 1440
    }


def read_archive(raw):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("UCI archive SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        with archive.open("household_power_consumption.txt") as member:
            with io.TextIOWrapper(member, encoding="ascii", newline="") as lines:
                return hourly_loads(lines)


def challenge(key, load, tariff):
    return Challenge(
        challenge_id=key,
        scenario_id=key,
        interval_h=1,
        load_kw=load,
        critical_kw=load,
        flex_kw=[0] * 24,
        solar_kw=[0] * 24,
        grid_kw=[12] * 24,
        export_limit_kw=2,
        export_tariff=0,
        demand_charge=0,
        tariff=tariff,
        carbon=[0] * 24,
        battery=STORAGE,
        ev=EV(arrival=0, departure=24, energy_kwh=0, rate_kw=0),
    )


def checked(c, dispatch):
    report = check(c, dispatch)
    if not report.valid:
        raise ValueError(f"{c.challenge_id} {dispatch.miner} failed validation: {report.violations}")
    return report


def replay_day(day, yesterday, observed, tariff):
    forecast = challenge(f"forecast-{day}", yesterday, tariff)
    plan = optimize(forecast)
    checked(forecast, plan)
    # Lock both battery actions before exposing the realized load. Only grid exchange adjusts.
    actual = challenge(f"replay-{day}", observed, tariff)
    replay = Dispatch(
        challenge_id=actual.challenge_id,
        miner="PowerX-replay",
        solver_status="feasible",
        schedule=[
            balance(actual, h, charge=step.charge, discharge=step.discharge)
            for h, step in enumerate(plan.schedule)
        ],
    )
    return checked(actual, baseline(actual)), checked(actual, replay)


def compare(days, loads, tariff):
    pairs = [replay_day(day, loads[day - DAY], loads[day], tariff) for day in days]
    ref, planned = zip(*pairs)
    baseline_total = math.fsum(x.cost for x in ref)
    planned_total = math.fsum(x.cost for x in planned)
    return {
        "valid_forecast_plans": len(pairs),
        "valid_observed_pairs": len(pairs),
        "days_with_lower_modeled_cost": sum(a.cost - b.cost > 1e-6 for a, b in pairs),
        "baseline_eur": round(baseline_total, 6),
        "replay_eur_including_wear": round(planned_total, 6),
        "replay_minus_baseline_eur": round(planned_total - baseline_total, 6),
        "replay_wear_eur": round(math.fsum(x.wear for x in planned), 6),
        "baseline_mean_daily_peak_kw": round(mean(x.peak for x in ref), 6),
        "replay_mean_daily_peak_kw": round(mean(x.peak for x in planned), 6),
        "replay_import_kwh": round(math.fsum(x.imports_kwh for x in planned), 6),
        "replay_export_kwh": round(math.fsum(x.exports_kwh for x in planned), 6),
        "replay_unserved_kwh": round(math.fsum(x.shed_kwh for x in planned), 6),
    }


def study(loads):
    targets = [START + i * DAY for i in range((END - START).days)]
    days = [day for day in targets if day in loads and day - DAY in loads]
    if not days:
        raise ValueError("No consecutive complete days")
    errors = [abs(a - b) for day in days for a, b in zip(loads[day - DAY], loads[day], strict=True)]
    return {
        "provenance": "Historical household load replay with simulated battery and tariffs",
        "source": {
            "citation": "Hebrail, G. & Berard, A. (2006). Individual Household Electric Power Consumption. UCI.",
            "doi": "https://doi.org/10.24432/C58K54",
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "url": URL,
            "archive_sha256": SHA256,
            "transformation": "Mean Global_active_power (kW) over 60 consecutive minutes per hour",
        },
        "coverage": {
            "first_target": START.isoformat(),
            "last_target": targets[-1].isoformat(),
            "complete_target_days": sum(day in loads for day in targets),
            "excluded_targets_missing_current_or_previous_day": [
                day.isoformat() for day in targets if day not in days
            ],
            "paired_days": len(days),
            "target_minutes_used": 1440 * len(days),
            "observed_kwh": round(math.fsum(math.fsum(loads[day]) for day in days), 6),
            "previous_day_forecast_mae_kw": round(mean(errors), 6),
        },
        "assumptions": {
            "forecast": "Previous calendar day at matching hour, battery actions fixed day ahead",
            "battery": STORAGE.model_dump(),
            "tariffs_eur_per_kwh": RATES,
            "import_limit_kw": 12,
            "export_limit_kw": 2,
            "export_eur_per_kwh": 0,
            "demand_charge": 0,
        },
        "simulated": {name: compare(days, loads, tariff) for name, tariff in RATES.items()},
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, help="Local copy of the pinned UCI ZIP for offline replay")
    cli.add_argument("--output", type=Path, help="Create a new JSON file. Default prints the report.")
    args = cli.parse_args()
    source = args.archive.open("rb") if args.archive else urlopen(URL, timeout=60)
    with source:
        loads = read_archive(source.read(21_000_000))
    result = json.dumps(study(loads), indent=2, allow_nan=False)
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(result + "\n")
    else:
        print(result)


if __name__ == "__main__":
    main()
