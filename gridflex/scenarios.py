import hashlib
import math
import random
from enum import StrEnum

from pydantic import Field

from gridflex.protocol import Battery, Challenge, EV, Record


class Kind(StrEnum):
    normal = "normal"
    peak = "peak"
    heatwave = "heatwave"
    solar_drop = "solar-drop"
    cloudy = "cloudy"
    industrial = "industrial"
    ev_surge = "ev-surge"
    aging = "aging"
    constrained = "constrained"
    outage = "outage"
    carbon = "carbon-spike"
    uncertain = "uncertain"
    negative = "negative-prices"
    campus = "campus"
    displaced_ev = "displaced-ev"


class ScenarioSettings(Record):
    name: str = Field(default="North Campus", min_length=2, max_length=72)
    kind: Kind = Kind.campus
    seed: int = Field(default=21, ge=0, le=2**32 - 1)
    battery_kwh: float = Field(default=120, ge=1, le=2000)
    ev_kwh: float = Field(default=82, ge=0, le=250)
    solar_scale: float = Field(default=1, ge=0, le=4)
    peak_price: float = Field(default=0.39, ge=0, le=4)
    uncertainty: float = Field(default=0.12, ge=0, le=0.5)
    outage_start: int = Field(default=17, ge=0, le=23)
    outage_hours: int = Field(default=2, ge=0, le=8)
    building: str = Field(default="campus", pattern="^(campus|commercial|industrial|residential)$")


def stable_seed(*parts):
    return int.from_bytes(hashlib.sha256(repr(parts).encode()).digest()[:8], "big")


def make_challenge(settings: ScenarioSettings, split="public", expires=0, nonce="") -> Challenge:
    kind = settings.kind
    rng = random.Random(stable_seed("gridflex-1", split, settings.seed))
    scale = {"campus": 1, "commercial": 0.74, "industrial": 1.23, "residential": 0.55}[settings.building]
    demand, solar, tariff, carbon, grid = [], [], [], [], []
    for h in range(24):
        office = 23 * math.exp(-(((h - 13) / 5.2) ** 2))
        evening = 19 * math.exp(-(((h - 19) / 3.7) ** 2))
        base = (35 + office + evening + rng.uniform(-3, 3)) * scale
        pv = 71 * max(0, math.sin(math.pi * (h - 6) / 13)) ** 1.75 * settings.solar_scale
        if kind == Kind.heatwave and 12 <= h <= 20:
            base *= 1.28
        if kind == Kind.industrial and h in (8, 15, 16):
            base += 27
        if kind == Kind.cloudy or (kind == Kind.solar_drop and 12 <= h <= 16):
            pv *= 0.38 + 0.16 * rng.random()
        price = settings.peak_price if 16 <= h <= 21 else 0.16 if 7 <= h <= 15 else 0.085
        if kind == Kind.peak and 16 <= h <= 21:
            price *= 1.55
        if kind == Kind.negative and 10 <= h <= 14:
            price = -0.045
        intensity = (
            0.32 + 0.28 * math.exp(-(((h - 19) / 4) ** 2)) - 0.16 * math.exp(-(((h - 12) / 4) ** 2))
        )
        if kind == Kind.carbon and 15 <= h <= 20:
            intensity += 0.4
        limit = 67 if kind == Kind.constrained else 125
        if (
            kind == Kind.outage
            and settings.outage_start <= h < settings.outage_start + settings.outage_hours
        ):
            limit = 0
        demand.append(round(base, 5))
        solar.append(round(pv, 5))
        tariff.append(round(price, 5))
        carbon.append(round(intensity, 5))
        grid.append(limit)
    cap = settings.battery_kwh * (0.72 if kind == Kind.aging else 1)
    ev = min(250, settings.ev_kwh * (1.45 if kind == Kind.ev_surge else 1))
    arrival, departure = (12, 22) if kind == Kind.displaced_ev else (8, 18)
    scenario_id = f"{split}-{kind}-{settings.seed}"
    return Challenge(
        challenge_id=f"{scenario_id}-{nonce}" if nonce else scenario_id,
        scenario_id=scenario_id,
        expires_at=expires,
        load_kw=demand,
        solar_kw=solar,
        tariff=tariff,
        carbon=carbon,
        grid_kw=grid,
        critical_kw=[round(x * 0.28, 5) for x in demand],
        flex_kw=[round(x * 0.08, 5) for x in demand],
        uncertainty=min(0.5, settings.uncertainty * (1.85 if kind == Kind.uncertain else 1)),
        battery=Battery(
            capacity_kwh=cap,
            rate_kw=min(120, cap * 0.36),
            initial_kwh=cap * 0.5,
            terminal_kwh=cap * 0.5,
            minimum_kwh=cap * 0.1,
        ),
        ev=EV(
            arrival=arrival,
            departure=departure,
            energy_kwh=ev,
            rate_kw=max(18, ev / (departure - arrival)),
        ),
        buildings={
            "Commercial": [x * 0.50 for x in demand],
            "Residential": [x * 0.30 for x in demand],
            "Industrial": [x * 0.20 for x in demand],
        }
        if settings.building == "campus"
        else {},
    )


def realized_step(challenge: Challenge, secret: int, h: int):
    rng = random.Random(stable_seed("realized-v1", challenge.challenge_id, secret, h))
    sigma = challenge.uncertainty
    return (
        challenge.load_kw[h] * (1 + rng.uniform(-sigma, sigma)),
        challenge.renewable_at(h) * (1 + rng.uniform(-sigma, sigma)),
    )
