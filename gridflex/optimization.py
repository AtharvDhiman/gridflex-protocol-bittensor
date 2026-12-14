from dataclasses import dataclass
from time import perf_counter
from typing import Protocol

from gridflex.energy import balance, check
from gridflex.protocol import Challenge, Dispatch, Interval


class Strategy(Protocol):
    def __call__(self, c: Challenge) -> Dispatch: ...


@dataclass(frozen=True)
class Miner:
    name: str
    method: str
    solve: Strategy


def submission(c, name, plan, started, solver="heuristic", reserve=0):
    return Dispatch(
        challenge_id=c.challenge_id,
        miner=name,
        strategy=name,
        schedule=plan,
        solver_status=solver,
        adaptive_reserve=reserve,
        runtime_ms=min(60_000, (perf_counter() - started) * 1000),
    )


def baseline(c: Challenge):
    start = perf_counter()
    e = c.ev
    remaining = e.energy_kwh / c.interval_h
    plan = []
    for h in range(c.n):
        ev = min(e.rate_kw, remaining) if e.arrival <= h < e.departure else 0
        remaining -= ev
        plan.append(balance(c, h, ev=ev))
    return submission(c, "BusinessAsUsual", plan, start)


def paired_dispatch(c: Challenge, name: str, rank, ev_rank):
    start = perf_counter()
    b, e, dt = c.battery, c.ev, c.interval_h
    ev = [0.0] * c.n
    remaining = e.energy_kwh / dt
    for h in sorted(range(e.arrival, e.departure), key=ev_rank):
        ev[h] = min(remaining, e.rate_kw)
        remaining -= ev[h]
    charge = [0.0] * c.n
    discharge = [0.0] * c.n
    if any(limit == 0 for limit in c.grid_kw):
        return submission(c, name, [balance(c, h, ev=ev[h]) for h in range(c.n)], start)
    pairs = sorted(
        ((rank(j) - rank(i), i, j) for i in range(c.n) for j in range(i + 1, c.n)), reverse=True
    )
    for benefit, i, j in pairs:
        if benefit <= 0.035 or discharge[i] or charge[j]:
            continue
        previous = b.initial_kwh
        ceiling = b.capacity_kwh
        for h in range(c.n):
            previous += dt * (charge[h] * b.charge_efficiency - discharge[h] / b.discharge_efficiency)
            if i <= h < j:
                ceiling = min(ceiling, b.capacity_kwh - previous)
        room = c.grid_kw[i] + c.renewable_at(i) - c.load_kw[i] - ev[i] - charge[i]
        sink = c.load_kw[j] + ev[j] - c.renewable_at(j) - discharge[j]
        efficiency = b.charge_efficiency * b.discharge_efficiency
        power = max(
            0.0,
            min(
                ceiling / (dt * b.charge_efficiency),
                b.rate_kw - charge[i],
                (b.rate_kw - discharge[j]) / efficiency,
                room,
                sink / efficiency,
            ),
        )
        charge[i] += power
        discharge[j] += power * efficiency
    plan = [balance(c, h, charge[h], discharge[h], ev[h]) for h in range(c.n)]
    return submission(c, name, plan, start, reserve=0.20)


def rule(c: Challenge):
    # Pair low-tariff charging and high-tariff discharge while preserving final SOC.
    return paired_dispatch(c, "GridAlpha", c.tariff.__getitem__, lambda h: h)


def eco(c: Challenge):
    from gridflex.carbon import carbon_descent

    return carbon_descent(c)


def optimize(c: Challenge, name="PowerX", mode="cost", *, discrete=True):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import lil_matrix

    start = perf_counter()
    n, dt, b, e = c.n, c.interval_h, c.battery, c.ev
    kinds = (
        "grid_import",
        "grid_export",
        "charge",
        "discharge",
        "ev",
        "flex",
        "curtail",
        "shed",
        "soc",
        "battery_on",
        "grid_on",
        "deficit",
    )
    pos = {key: i * n for i, key in enumerate(kinds)}
    peak = len(kinds) * n
    size = peak + 1
    upper = np.zeros(size)
    lower = np.zeros(size)
    cost = np.zeros(size)
    integer = np.zeros(size)
    rows, lows, highs = [], [], []

    def row(entries, lo, hi):
        rows.append(entries)
        lows.append(lo)
        highs.append(hi)

    def at(key, h):
        return pos[key] + h

    forecast = None
    if mode == "predict":
        from gridflex.forecasting import infer_window

        forecast = infer_window("demand", c.load_kw, c.solar_kw, c.tariff)
    for h in range(n):
        i, o, a, d, v, f, p, s, q, y, z, r = (at(key, h) for key in kinds)
        export_cap = c.export_limit_kw if c.grid_kw[h] else 0
        upper[[i, o, a, d, v, f, p, s, q, y, z, r]] = [
            c.grid_kw[h],
            export_cap,
            b.rate_kw,
            b.rate_kw,
            e.rate_kw if e.arrival <= h < e.departure else 0,
            2 * c.flex_kw[h],
            c.renewable_at(h),
            c.load_kw[h] - c.flex_kw[h] - c.critical_kw[h],
            b.capacity_kwh,
            1,
            1,
            b.capacity_kwh if mode == "robust" else 0,
        ]
        lower[q] = b.minimum_kwh
        carbon_premium = 0.0
        if forecast is not None:
            # Use next-interval predicted net pressure as a soft objective, with physical balance fixed.
            carbon_premium = 0.003 * max(-18, min(18, forecast[h] - c.load_kw[h]))
        elif mode == "linear":
            carbon_premium = 0.045 * c.carbon[h]
        cost[[i, o, a, d, p, s, r]] = [
            (c.tariff[h] + carbon_premium) * dt,
            -c.export_price_at(h) * dt,
            b.cycling_cost * dt,
            b.cycling_cost * dt,
            0.00001,
            10_000 * dt,
            0.11 if mode == "robust" else 0,
        ]
        integer[[y, z]] = int(discrete)
        net_load = c.load_kw[h] - c.flex_kw[h] - c.renewable_at(h)
        row({i: 1, o: -1, a: -1, d: 1, v: -1, f: -1, p: -1, s: 1}, net_load, net_load)
        transition = {q: 1, a: -dt * b.charge_efficiency, d: dt / b.discharge_efficiency}
        if h:
            transition[at("soc", h - 1)] = -1
        rhs = 0 if h else b.initial_kwh
        row(transition, rhs, rhs)
        row({a: 1, y: -b.rate_kw}, -np.inf, 0)
        row({d: 1, y: b.rate_kw}, -np.inf, b.rate_kw)
        row({i: 1, z: -c.grid_kw[h]}, -np.inf, 0)
        row({o: 1, z: export_cap}, -np.inf, export_cap)
        row({i: 1, peak: -1}, -np.inf, 0)
        if mode == "robust":
            stop = min(h + 4, n)
            error_reserve = sum(c.load_kw[t] + c.renewable_at(t) for t in range(h + 1, stop))
            reserve = min(b.capacity_kwh * 0.72, b.minimum_kwh + c.uncertainty * dt * error_reserve)
            row({q: 1, r: 1}, reserve, np.inf)
    lower[at("soc", n - 1)] = upper[at("soc", n - 1)] = b.terminal_kwh
    for key, target in (("ev", e.energy_kwh / dt), ("flex", sum(c.flex_kw))):
        row({at(key, h): 1 for h in range(n)}, target, target)
    cost[peak], upper[peak] = c.demand_charge, max(c.grid_kw)
    matrix = lil_matrix((len(rows), size))
    for i, coefficients in enumerate(rows):
        for j, coefficient in coefficients.items():
            matrix[i, j] = coefficient
    result = milp(
        cost,
        integrality=integer,
        bounds=Bounds(lower, upper),
        constraints=LinearConstraint(matrix.tocsc(), lows, highs),
        options={"time_limit": min(2.0, c.budget_ms * 0.0008), "mip_rel_gap": 0.001},
    )
    if result.x is None:
        return submission(c, name, baseline(c).schedule, start, "infeasible")
    schedule = [
        Interval(**{key: max(0, float(result.x[at(key, h)])) for key in kinds[:8]}) for h in range(n)
    ]
    candidate = submission(
        c,
        name,
        schedule,
        start,
        "optimal" if result.status == 0 else "feasible",
        0.85 if mode == "robust" else 0.35,
    )
    if not discrete and not check(c, candidate, allowed_unserved=1e10).valid:
        # Negative prices can make cycling in the LP relaxation attractive.
        # Repair with the integral model before offering a dispatch.
        remaining = c.budget_ms - int((perf_counter() - start) * 1000)
        if remaining >= 100:
            return optimize(c.model_copy(update={"budget_ms": remaining}), name, mode)
    return candidate


def fallback(c: Challenge):
    # Deterministic greedy plan for the API when the optimizer profile is absent.
    return [
        Miner("GridAlpha", "Tariff heuristic", rule),
        Miner("EcoMind", "Carbon-aware coordinate descent", eco),
    ]


def miners(c: Challenge, heavy=True):
    methods = fallback(c)
    if heavy:
        from gridflex.forecasting import trained

        methods += [
            Miner("PowerX", "HiGHS mixed-integer optimization", optimize),
            Miner(
                "ResilienceAI",
                "Robust reserve optimization",
                lambda c: optimize(c, "ResilienceAI", "robust"),
            ),
        ]
        if trained("demand"):
            methods.append(
                Miner(
                    "PredictGrid",
                    "ONNX forecast-guided optimization",
                    lambda c: optimize(c, "PredictGrid", "predict"),
                )
            )
    return methods


def network_strategy(c: Challenge, name: str):
    if name == "LinearDispatch":
        return lambda challenge: optimize(challenge, name, "linear", discrete=False)
    if name == "RollingReserve":
        return rolling_dispatch
    return next((miner.solve for miner in miners(c) if miner.name == name), None)


def rolling_dispatch(challenge: Challenge):
    """Replan from committed storage and service state on each six-step boundary."""
    started = perf_counter()
    plan, pending = [], []
    battery, ev, step_hours = challenge.battery, challenge.ev, challenge.interval_h
    soc, remaining_ev = battery.initial_kwh, ev.energy_kwh
    fields = (
        "load_kw",
        "solar_kw",
        "wind_kw",
        "tariff",
        "export_prices",
        "carbon",
        "grid_kw",
        "critical_kw",
    )
    for offset in range(0, challenge.n, 6):
        horizon = challenge.n - offset
        budget = challenge.budget_ms - int((perf_counter() - started) * 1000)
        if horizon >= 4 and budget >= 100:
            # Flexible loads stay at original demand in this policy. Storage and EVs are reoptimized.
            window = challenge.model_dump()
            for key in fields:
                if window[key] is not None:
                    window[key] = window[key][offset:]
            arrival = max(0, ev.arrival - offset)
            departure = max(arrival + 1, ev.departure - offset)
            limit = ev.rate_kw * (departure - arrival) * step_hours
            window.update(
                buildings={},
                created_at=0,
                expires_at=0,
                integrity=None,
                network_model=None,
                flex_kw=[0] * horizon,
                budget_ms=budget,
                battery={**window["battery"], "initial_kwh": soc},
                ev={
                    **window["ev"],
                    "arrival": arrival,
                    "departure": departure,
                    "energy_kwh": min(remaining_ev, limit),
                },
            )
            problem = Challenge.model_validate(window)
            candidate = optimize(problem, "RollingReserve", "robust")
            if check(problem, candidate, allowed_unserved=1e10).valid:
                pending = candidate.schedule
        if not pending:
            return submission(
                challenge, "RollingReserve", baseline(challenge).schedule, started, "infeasible"
            )
        segment, pending = pending[:6], pending[6:]
        for interval, item in enumerate(segment, offset):
            soc += step_hours * (
                item.charge * battery.charge_efficiency - item.discharge / battery.discharge_efficiency
            )
            soc = min(battery.capacity_kwh, max(battery.minimum_kwh, soc))
            remaining_ev = max(0.0, remaining_ev - item.ev * step_hours)
            plan.append(item.model_copy(update={"flex": challenge.flex_kw[interval]}))
    return submission(challenge, "RollingReserve", plan, started, "feasible", 0.85)


def reference(c: Challenge, heavy=True):
    baseline_report = check(c, baseline(c))
    if heavy:
        optimal = optimize(c)
        return baseline_report, check(c, optimal, allowed_unserved=1e10), optimal
    return baseline_report, None, None
