"""Offline comparison of simulated monthly energy, peak demand, wear and service costs."""

import argparse
import hashlib
import io
import json
import math
import sqlite3
import zipfile
from calendar import monthrange
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, ValidationError, model_validator

from gridflex.energy import TOL, balance
from gridflex.optimization import baseline, optimize
from gridflex.protocol import Battery, Challenge, Record
from scripts import meter_pilot, meter_replay

MONTHS = ("2007-05", "2008-04", "2008-09")
Money = Annotated[float, Field(ge=0, le=1_000_000, strict=True)]


class Assumptions(Record):
    """Illustrative EUR scenario. Site runs require an explicit local configuration."""

    interval_minutes: Literal[15, 30, 60] = 15
    tariff_eur_kwh: Annotated[
        list[Annotated[float, Field(ge=0, le=20, strict=True)]], Field(min_length=24, max_length=24)
    ] = meter_replay.RATES["time_of_use"]
    demand_eur_kw: Annotated[float, Field(ge=0, le=150, strict=True)] = 10
    import_kw: Annotated[float, Field(gt=0, le=100_000, strict=True)] = 12
    export_kw: Annotated[float, Field(ge=0, le=100_000, strict=True)] = 2
    battery: Battery = meter_replay.STORAGE
    subscription_eur: Money = 5
    per_plan_eur: Money = 0.20
    variable_cost_per_plan_eur: Money = 0.03
    miners_monthly_eur: Money = 12
    validator_monthly_eur: Money = 8
    hosting_monthly_eur: Money = 15
    support_monthly_eur: Money = 25
    modeled_sites: Annotated[int, Field(gt=0, le=1_000_000, strict=True)] = 20

    @model_validator(mode="after")
    def cyclic(self):
        if self.battery.terminal_kwh != self.battery.initial_kwh:
            raise ValueError("Daily schedules require identical initial and terminal battery energy")
        return self


def calendar(month):
    if len(month) != 7 or month[4] != "-":
        raise ValueError("Use a YYYY-MM calendar month")
    start = date.fromisoformat(month + "-01")
    return [start + timedelta(days=i) for i in range(monthrange(start.year, start.month)[1])]


def aggregate(samples, days, minutes, target):
    """Never estimate a peak across missing samples."""
    if target % minutes:
        raise ValueError("Meter resolution must divide the demand interval")
    values = iter(samples)
    result = []
    for day in days:
        bins = []
        for start in range(0, 1440, target):
            block = []
            for minute in range(start, start + target, minutes):
                stamp, kw = next(values, (None, None))
                if (
                    stamp != datetime.combine(day, datetime.min.time()) + timedelta(minutes=minute)
                    or kw is None
                    or not math.isfinite(kw)
                    or not 0 <= kw <= 100_000
                ):
                    raise ValueError("Required month has invalid, missing or unordered data")
                block.append(kw)
            bins.append(math.fsum(block) / len(block))
        result.append(bins)
    if next(values, None) is not None:
        raise ValueError("Unexpected extra interval")
    return result


def historical(path, interval):
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != meter_replay.SHA256:
            raise ValueError("UCI archive SHA-256 mismatch")
        windows = {month: calendar(month) for month in MONTHS}
        wanted = {f"{d.day}/{d.month}/{d.year}": month for month, days in windows.items() for d in days}
        samples = {month: [] for month in MONTHS}
        with zipfile.ZipFile(source) as archive:
            with archive.open("household_power_consumption.txt") as member:
                lines = io.TextIOWrapper(member, encoding="ascii")
                if next(lines).split(";")[:3] != ["Date", "Time", "Global_active_power"]:
                    raise ValueError("Unexpected UCI columns")
                for line in lines:
                    day, clock, power, _ = line.split(";", 3)
                    if day in wanted:
                        instant = datetime.strptime(f"{day} {clock}", "%d/%m/%Y %H:%M:%S")
                        samples[wanted[day]].append((instant, float(power)))
        return {m: aggregate(samples[m], days, 1, interval) for m, days in windows.items()}


def pilot_month(stream, month, interval):
    days = calendar(month)
    with closing(meter_pilot.connect(stream, write=False)) as db:
        db.execute("begin")
        source, minutes, offset = db.execute("select source,minutes,offset from stream").fetchone()
        if source not in ("fixture", "site") or minutes not in meter_pilot.INTERVALS:
            raise ValueError("Unexpected pilot metadata")
        rows = db.execute(
            "select stamp,kw from readings where stamp>=? and stamp<? order by stamp",
            (days[0].isoformat(), (days[-1] + timedelta(days=1)).isoformat()),
        )
        now = datetime.now(UTC)

        def samples():
            for stamp, load in rows:
                instant = datetime.fromisoformat(stamp)
                if not stamp.endswith(offset) or instant + timedelta(minutes=minutes) > now:
                    raise ValueError("Unexpected UTC offset or unfinished interval")
                yield instant.replace(tzinfo=None), load

        return source, aggregate(samples(), days, minutes, interval)


@dataclass(frozen=True)
class Day:
    energy: float
    wear: float
    peak: float


def settle(plan, profile, cfg):
    """Apply frozen hourly battery power to each smaller metering interval."""
    width = 60 // cfg.interval_minutes
    if len(profile) != 24 * width or len(plan.schedule) != 24:
        raise ValueError("Incomplete day")
    peak = energy = wear = 0.0
    for i, load in enumerate(profile):
        h = i // width
        step = plan.schedule[h]
        net = load + step.charge - step.discharge
        if not -cfg.export_kw - TOL <= net <= cfg.import_kw + TOL:
            raise ValueError("Meter interval would violate a grid limit. No cost comparison available")
        peak = max(peak, net)
        energy += max(net, 0) * cfg.tariff_eur_kwh[h] / width
        wear += (step.charge + step.discharge) * cfg.battery.cycling_cost / width
    return Day(energy, wear, peak)


def propose(yesterday, cfg, days):
    width = 60 // cfg.interval_minutes
    hourly = [math.fsum(yesterday[h : h + width]) / width for h in range(0, len(yesterday), width)]
    data = meter_replay.challenge("forecast", hourly, cfg.tariff_eur_kwh).model_dump()
    data.update(battery=cfg.battery, grid_kw=[cfg.import_kw] * 24, export_limit_kw=cfg.export_kw)
    energy = Challenge.model_validate(data)
    peak = Challenge.model_validate({**data, "demand_charge": cfg.demand_eur_kw})
    plans = {
        "idle": baseline(energy),
        "PowerX_energy": optimize(energy),
        "PowerX_peak": optimize(peak),
        "LinearDispatch_peak": optimize(peak, "LinearDispatch", "linear", discrete=False),
    }
    for plan in plans.values():
        # Both challenges have the same physical limits. The price affects only the objective.
        meter_replay.checked(energy, plan)
    # A flat load proxy spreads charging when many cheap hours have the same tariff.
    # Rebalance against the actual forecast and independently check before selection.
    level = [math.fsum(hourly) / 24] * 24
    flat = Challenge.model_validate(
        {**data, "load_kw": level, "critical_kw": level, "demand_charge": cfg.demand_eur_kw / days}
    )
    smooth = optimize(flat, "Spread")
    meter_replay.checked(flat, smooth)
    schedule = [
        balance(energy, h, charge=step.charge, discharge=step.discharge)
        for h, step in enumerate(smooth.schedule)
    ]
    plans["Spread"] = smooth.model_copy(update={"schedule": schedule})
    meter_replay.checked(energy, plans["Spread"])
    return plans


def pricing(cfg, days):
    fixed = sum(
        Decimal(str(x))
        for x in (
            cfg.miners_monthly_eur,
            cfg.validator_monthly_eur,
            cfg.hosting_monthly_eur,
            cfg.support_monthly_eur,
        )
    )
    variable = days * Decimal(str(cfg.variable_cost_per_plan_eur))
    fees = {
        "subscription": Decimal(str(cfg.subscription_eur)),
        "per_plan": days * Decimal(str(cfg.per_plan_eur)),
    }
    result = {}
    for name, fee in fees.items():
        margin = fee - variable
        result[name] = {
            "fee_per_site_eur": float(fee),
            "contribution_per_site_eur": float(margin),
            "break_even_sites": int((fixed / margin).to_integral_value(rounding=ROUND_CEILING))
            if margin > 0
            else None,
            "monthly_surplus_eur": float(cfg.modeled_sites * margin - fixed),
        }
    return result


def bill(days, rate):
    peak = max(day.peak for day in days)
    energy = math.fsum(day.energy for day in days)
    wear = math.fsum(day.wear for day in days)
    return {
        "energy_eur": round(energy, 6),
        "wear_eur": round(wear, 6),
        "peak_kw": round(peak, 6),
        "demand_eur": round(peak * rate, 6),
        "total_before_fee_eur": round(energy + wear + peak * rate, 6),
    }


def compare(profiles, cfg):
    # Cold start. Every arm idles for the first day, which still contributes to the monthly peak.
    if len(profiles) < 2 or max(profiles[0]) > cfg.import_kw + TOL:
        raise ValueError("Missing forecast day or first-day import exceeds grid limit")
    width = 60 // cfg.interval_minutes
    initial = Day(
        math.fsum(load * cfg.tariff_eur_kwh[i // width] / width for i, load in enumerate(profiles[0])),
        0,
        max(profiles[0]),
    )
    selections = {"day_ahead": Counter(), "portfolio": Counter()}
    history = {name: [initial] for name in selections}
    for i in range(1, len(profiles)):
        plans = propose(profiles[i - 1], cfg, len(profiles))
        chosen = {}
        for selector, counts in selections.items():
            peak = max(day.peak for day in history[selector])
            samples = profiles[:i] if selector == "portfolio" else [profiles[i - 1]]

            def forecast_cost(key):
                scores = []
                for sample in samples:
                    outcome = settle(plans[key], sample, cfg)
                    incremental = max(0, outcome.peak - peak) * cfg.demand_eur_kw
                    scores.append(outcome.energy + outcome.wear + incremental)
                return round(math.fsum(scores) / len(samples), 8)

            options = [key for key in plans if selector == "portfolio" or key != "Spread"]
            chosen[selector] = min(options, key=forecast_cost)
            counts[chosen[selector]] += 1
        # No access to realized demand until both choices are locked.
        for name, plan in plans.items():
            history.setdefault(name, [initial]).append(settle(plan, profiles[i], cfg))
        for selector, winner in chosen.items():
            history[selector].append(history[winner][-1])

    totals = {name: bill(series, cfg.demand_eur_kw) for name, series in history.items()}
    fees = pricing(cfg, len(profiles) - 1)
    selected = totals["portfolio"]
    for name, baseline_bill in totals.items():
        if name == "portfolio":
            continue
        delta = baseline_bill["total_before_fee_eur"] - selected["total_before_fee_eur"]
        baseline_bill["portfolio_saving_before_fee_eur"] = round(delta, 6)
        baseline_bill["portfolio_saving_after_fee_eur"] = {
            path: round(delta - terms["fee_per_site_eur"], 6) for path, terms in fees.items()
        }
    return {
        "days": len(profiles),
        "plan_days": len(profiles) - 1,
        "intervals": sum(map(len, profiles)),
        "selections": selections,
        "bills": totals,
        "zero_token_revenue": fees,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--archive", type=Path, help="Pinned UCI ZIP")
    mode.add_argument("--stream", help="Local meter_pilot alias")
    mode.add_argument("--example-config", action="store_true")
    parser.add_argument("--month", help="One complete local billing month, YYYY-MM")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--consent", action="store_true", help="Operator approved this local analysis")
    parser.add_argument("--output", type=Path, help="Create a new UCI report file")
    args = parser.parse_args(argv)
    if args.example_config:
        print(Assumptions().model_dump_json(indent=2))
        return
    try:
        cfg = Assumptions.model_validate_json(args.config.read_bytes()) if args.config else Assumptions()
        if args.stream is not None:
            if not args.month or not args.config or not args.consent or args.output:
                parser.error(
                    "Local analysis requires --month, --config and --consent. No --output allowed"
                )
            if cfg.model_fields_set != set(
                Assumptions.model_fields
            ) or cfg.battery.model_fields_set != set(Battery.model_fields):
                parser.error("Review and supply all example settings including the battery fields")
            source, profiles = pilot_month(args.stream, args.month, cfg.interval_minutes)
            origin = "Operator-declared local export" if source == "site" else "Synthetic fixture"
            periods = {"local_month": profiles}
        else:
            if args.month or args.consent:
                parser.error("--month and --consent apply only to a local stream")
            origin = {
                "dataset": "Hebrail & Berard (2006), Individual Household Electric Power Consumption, UCI",
                "doi": "https://doi.org/10.24432/C58K54",
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "archive_sha256": meter_replay.SHA256,
                "transformation": "Fixed-block mean of Global_active_power using source clock labels",
            }
            periods = historical(args.archive, cfg.interval_minutes)
        report = {
            "source": origin,
            "scope": "Simulated battery, tariff and fees. No live control, commercial pilot or revenue.",
            "forecast": "Day 1 idle, prior day thereafter, fixed hourly battery power, no export credit, one peak per month",
            "assumptions": cfg.model_dump(),
            "periods": {month: compare(values, cfg) for month, values in periods.items()},
        }
        payload = json.dumps(report, allow_nan=False, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as out:
                out.write(payload + "\n")
        else:
            print(payload)
    except ValidationError:
        parser.error("Invalid load or settings. Check the configuration, bounds and hourly rates")
    except (OSError, sqlite3.Error):
        parser.error("Check local inputs and choose an unused output path")
    except (ValueError, TypeError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
