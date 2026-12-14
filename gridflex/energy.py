from dataclasses import asdict, dataclass, field

from gridflex.protocol import Challenge, Dispatch, Interval

TOL = 2e-5


@dataclass
class Report:
    valid: bool
    violations: list[str] = field(default_factory=list)
    cost: float = 0
    peak: float = 0
    emissions: float = 0
    wear: float = 0
    ev_kwh: float = 0
    solar_use: float = 0
    critical_fraction: float = 1
    shed_kwh: float = 0
    imports_kwh: float = 0
    exports_kwh: float = 0
    soc: list[float] = field(default_factory=list)

    def json(self):
        return asdict(self)


def check(c: Challenge, d: Dispatch, allowed_unserved=0.0) -> Report:
    if d.challenge_id != c.challenge_id or len(d.schedule) != c.n or d.solver_status == "infeasible":
        return Report(False, ["protocol/horizon/status"])
    b, ev, dt = c.battery, c.ev, c.interval_h
    result = Report(True, soc=[b.initial_kwh])
    energy_cost = flex = renewable = available_pv = 0.0
    for h, x in enumerate(d.schedule):
        soc = result.soc[-1] + dt * (
            x.charge * b.charge_efficiency - x.discharge / b.discharge_efficiency
        )
        result.soc.append(soc)
        demand = c.load_kw[h] - c.flex_kw[h] + x.flex
        generation = c.renewable_at(h)
        limits = {
            "energy-balance": abs(
                x.grid_import
                + generation
                + x.discharge
                + x.shed
                - demand
                - x.ev
                - x.charge
                - x.grid_export
                - x.curtail
            )
            > TOL,
            "battery-soc": soc < b.minimum_kwh - TOL or soc > b.capacity_kwh + TOL,
            "battery-power": max(x.charge, x.discharge) > b.rate_kw + TOL,
            "battery-overlap": min(x.charge, x.discharge) > TOL,
            "grid-overlap": min(x.grid_import, x.grid_export) > TOL,
            "grid-limit": x.grid_import > c.grid_kw[h] + TOL
            or x.grid_export > (c.export_limit_kw if c.grid_kw[h] else 0) + TOL,
            "ev-window": x.ev > (ev.rate_kw if ev.arrival <= h < ev.departure else 0) + TOL,
            "flex-power": x.flex > 2 * c.flex_kw[h] + TOL,
            "pv-curtailment": x.curtail > generation + TOL,
            "critical-load": x.shed > max(0, demand - c.critical_kw[h]) + TOL,
        }
        result.violations.extend(f"{h}:{name}" for name, failed in limits.items() if failed)
        energy_cost += dt * (x.grid_import * c.tariff[h] - x.grid_export * c.export_price_at(h))
        result.peak = max(result.peak, x.grid_import)
        result.emissions += dt * x.grid_import * c.carbon[h]
        result.wear += dt * (x.charge + x.discharge) * b.cycling_cost
        result.ev_kwh += dt * x.ev
        result.imports_kwh += dt * x.grid_import
        result.exports_kwh += dt * x.grid_export
        result.shed_kwh += dt * x.shed
        flex += dt * x.flex
        renewable += dt * max(0, generation - x.curtail)
        available_pv += dt * generation
    if abs(result.soc[-1] - b.terminal_kwh) > TOL:
        result.violations.append("terminal-soc")
    if abs(result.ev_kwh - ev.energy_kwh) > TOL:
        result.violations.append("ev-departure")
    if abs(flex - dt * sum(c.flex_kw)) > TOL:
        result.violations.append("terminal-flex")
    if result.shed_kwh > allowed_unserved + TOL:
        result.violations.append("unjustified-load-shedding")
    result.critical_fraction = 0 if any("critical-load" in v for v in result.violations) else 1
    result.solar_use = renewable / available_pv if available_pv else 0.0
    result.valid = not result.violations
    result.cost = energy_cost + result.peak * c.demand_charge + result.wear
    return result


def balance(c: Challenge, h: int, charge=0.0, discharge=0.0, ev=0.0, flex=None, load=None, pv=None):
    flex = c.flex_kw[h] if flex is None else flex
    load = c.load_kw[h] if load is None else load
    pv = c.renewable_at(h) if pv is None else pv
    net = load - c.flex_kw[h] + flex + ev + charge - discharge - pv
    if net >= 0:
        grid = min(net, c.grid_kw[h])
        return Interval(
            grid_import=grid,
            grid_export=0,
            charge=charge,
            discharge=discharge,
            ev=ev,
            flex=flex,
            curtail=0,
            shed=net - grid,
        )
    export = min(-net, c.export_limit_kw) if c.grid_kw[h] else 0
    return Interval(
        grid_import=0,
        grid_export=export,
        charge=charge,
        discharge=discharge,
        ev=ev,
        flex=flex,
        curtail=-net - export,
        shed=0,
    )
