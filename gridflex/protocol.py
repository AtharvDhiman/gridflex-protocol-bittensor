import json
from hashlib import sha256
from math import isclose, isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PROTOCOL = "1.0"
WEIGHTS = {
    "cost": 0.35,
    "peak": 0.20,
    "robustness": 0.15,
    "carbon": 0.15,
    "battery": 0.10,
    "latency": 0.05,
}
Power = Annotated[float, Field(ge=0, le=100_000)]
Signal = Annotated[list[Power], Field(min_length=4, max_length=72)]
Price = Annotated[float, Field(ge=-10, le=20)]
Key = Annotated[str, Field(min_length=1, max_length=96, pattern=r"^[a-zA-Z0-9_:.-]+$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Battery(Record):
    capacity_kwh: Annotated[float, Field(gt=0, le=100_000)] = 120
    initial_kwh: Power = 60
    minimum_kwh: Power = 12
    terminal_kwh: Power = 60
    rate_kw: Power = 35
    charge_efficiency: Annotated[float, Field(gt=0.5, le=1)] = 0.94
    discharge_efficiency: Annotated[float, Field(gt=0.5, le=1)] = 0.94
    cycling_cost: Annotated[float, Field(ge=0, le=10)] = 0.025

    @model_validator(mode="after")
    def order(self):
        if not (
            self.minimum_kwh <= self.initial_kwh <= self.capacity_kwh
            and self.minimum_kwh <= self.terminal_kwh <= self.capacity_kwh
        ):
            raise ValueError("battery SOC targets outside capacity")
        return self


class EV(Record):
    arrival: Annotated[int, Field(ge=0, lt=72)] = 8
    departure: Annotated[int, Field(gt=0, le=72)] = 18
    energy_kwh: Power = 82
    rate_kw: Power = 18


class Challenge(Record):
    version: Literal["1.0"] = PROTOCOL
    challenge_id: Key
    scenario_id: Key
    created_at: Annotated[int, Field(ge=0)] = 0
    expires_at: Annotated[int, Field(ge=0)] = 0
    integrity: Digest | None = None
    interval_h: Literal[0.25, 0.5, 1.0, 2.0] = 1.0
    load_kw: Signal
    solar_kw: Signal
    wind_kw: Signal | None = None
    tariff: Annotated[list[Price], Field(min_length=4, max_length=72)]
    export_tariff: Annotated[Price, Field(le=2)] = 0.035
    export_prices: Annotated[list[Price], Field(min_length=4, max_length=72)] | None = None
    carbon: Signal
    grid_kw: Signal
    export_limit_kw: Power = 60
    critical_kw: Signal
    flex_kw: Signal
    uncertainty: Annotated[float, Field(ge=0, le=0.5)] = 0.12
    demand_charge: Annotated[float, Field(ge=0, le=150)] = 1.2
    budget_ms: Annotated[int, Field(ge=100, le=8000)] = 2200
    battery: Battery
    ev: EV
    buildings: Annotated[dict[Key, Signal], Field(max_length=12)] = Field(default_factory=dict)
    network_model: Literal["campus-ac-v1"] | None = None

    @property
    def n(self):
        return len(self.load_kw)

    def renewable_at(self, interval):
        return self.solar_kw[interval] + (self.wind_kw[interval] if self.wind_kw else 0)

    def export_price_at(self, interval):
        return self.export_prices[interval] if self.export_prices else self.export_tariff

    def digest(self):
        excluded = {"integrity"}
        if self.network_model is None:
            excluded.add("network_model")  # Preserve previously signed single-bus challenge hashes.
        encoded = json.dumps(
            self.model_dump(mode="json", exclude=excluded),
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return sha256(encoded.encode()).hexdigest()

    def issued(self, now: int, lifetime: int = 40):
        timed = self.model_copy(update={"created_at": now, "expires_at": now + lifetime})
        return timed.model_copy(update={"integrity": timed.digest()})

    @model_validator(mode="after")
    def clocks(self):
        if self.created_at and not self.created_at < self.expires_at <= self.created_at + 60:
            raise ValueError("challenge lifetime must be between one and sixty seconds")
        if self.integrity and (not self.created_at or self.integrity != self.digest()):
            raise ValueError("challenge integrity check failed")
        zonal = list(self.buildings.values())
        series = [
            self.solar_kw,
            self.tariff,
            self.carbon,
            self.grid_kw,
            self.critical_kw,
            self.flex_kw,
            *zonal,
            *(values for values in (self.wind_kw, self.export_prices) if values is not None),
        ]
        if any(len(values) != self.n for values in series):
            raise ValueError("forecast horizons differ")
        if any(self.renewable_at(h) > 100_000 for h in range(self.n)):
            raise ValueError("aggregate renewable generation exceeds the protocol power limit")
        if any(c + f > load + 1e-6 for c, f, load in zip(self.critical_kw, self.flex_kw, self.load_kw)):
            raise ValueError("critical and flexible load exceed total")
        if zonal and any(
            abs(sum(values) - load) > 1e-5 for values, load in zip(zip(*zonal), self.load_kw)
        ):
            raise ValueError("building loads must sum to aggregate load")
        if self.network_model and (
            set(self.buildings) != {"Commercial", "Residential", "Industrial"} or min(self.grid_kw) <= 0
        ):
            raise ValueError("Campus AC mode requires the three campus zones and a grid connection")
        e = self.ev
        deliverable = e.rate_kw * (e.departure - e.arrival) * self.interval_h
        if not e.arrival < e.departure <= self.n or (
            deliverable < e.energy_kwh and not isclose(deliverable, e.energy_kwh, rel_tol=1e-14)
        ):
            raise ValueError("EV requirement cannot fit its window")
        return self


class Interval(Record):
    grid_import: Power
    grid_export: Power
    charge: Power
    discharge: Power
    ev: Power
    flex: Power
    curtail: Power
    shed: Power


class Dispatch(Record):
    version: Literal["1.0"] = PROTOCOL
    challenge_id: Key
    challenge_hash: Digest | None = None
    miner: Key
    schedule: Annotated[list[Interval], Field(min_length=4, max_length=72)]
    adaptive_reserve: Annotated[float, Field(ge=0, le=1)] = 0
    estimated_cost: float | None = None
    estimated_carbon: float | None = None
    solver_status: Literal["optimal", "feasible", "heuristic", "infeasible"] = "heuristic"
    runtime_ms: Annotated[float, Field(ge=0, le=60_000)] = 0
    strategy: Key = "external"

    @model_validator(mode="after")
    def claims_are_finite(self):
        values = [self.estimated_cost, self.estimated_carbon]
        if any(value is not None and not isfinite(value) for value in values):
            raise ValueError("numeric claim is not finite")
        return self
