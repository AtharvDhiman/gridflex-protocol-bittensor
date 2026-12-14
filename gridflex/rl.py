"""CPU PPO research policy with explicit storage, EV and flexible-load projection."""

from time import perf_counter

import gymnasium as gym
import numpy as np

from gridflex.energy import balance
from gridflex.optimization import submission
from gridflex.scenarios import Kind, ScenarioSettings, make_challenge


class GridEnv(gym.Env):
    def __init__(self, challenge=None):
        self.challenge = challenge
        self.observation_space = gym.spaces.Box(-20, 20, shape=(12,), dtype=np.float32)
        self.action_space = gym.spaces.Box(-1, 1, shape=(3,), dtype=np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        kinds = [Kind.campus, Kind.normal, Kind.peak, Kind.cloudy, Kind.carbon, Kind.ev_surge]
        self.c = self.challenge or make_challenge(
            ScenarioSettings(
                kind=kinds[int(self.np_random.integers(len(kinds)))],
                seed=int(self.np_random.integers(0, 10000)),
            ),
            "ppo-training",
        )
        self.h = 0
        self.soc = self.c.battery.initial_kwh
        self.ev = self.c.ev.energy_kwh
        self.flex = sum(self.c.flex_kw) * self.c.interval_h
        self.peak = 0.0
        self.schedule = []
        return self.observe(), {}

    def observe(self):
        c, h = self.c, min(self.h, self.c.n - 1)
        following = min(c.n - 1, h + 1)
        return np.clip(
            np.array(
                [
                    c.load_kw[h] / 100,
                    c.solar_kw[h] / 100,
                    c.load_kw[following] / 100,
                    c.solar_kw[following] / 100,
                    c.tariff[h],
                    c.carbon[h],
                    self.soc / c.battery.capacity_kwh,
                    self.ev / 250,
                    self.flex / 300,
                    c.grid_kw[h] / 125,
                    h / c.n,
                    self.peak / 125,
                ],
                dtype=np.float32,
            ),
            -20,
            20,
        )

    def step(self, action):
        c, h = self.c, self.h
        b, e, dt = c.battery, c.ev, c.interval_h
        ev = 0.0
        if e.arrival <= h < e.departure:
            target = (float(action[1]) + 1) * 0.5 * e.rate_kw
            low = max(0.0, self.ev / dt - (e.departure - h - 1) * e.rate_kw)
            ev = min(self.ev / dt, e.rate_kw, max(low, target))
        target = (float(action[2]) + 1) * c.flex_kw[h]
        low = max(0, self.flex / dt - 2 * sum(c.flex_kw[h + 1 :]))
        flex = min(self.flex / dt, 2 * c.flex_kw[h], max(low, target))
        raw = float(action[0]) * b.rate_kw
        proposed = raw * dt * (b.charge_efficiency if raw >= 0 else 1 / b.discharge_efficiency)
        left = c.n - h - 1
        lower = max(b.minimum_kwh, b.terminal_kwh - left * b.rate_kw * dt * b.charge_efficiency)
        upper = min(b.capacity_kwh, b.terminal_kwh + left * b.rate_kw * dt / b.discharge_efficiency)
        next_soc = min(upper, max(lower, self.soc + proposed))
        delta = next_soc - self.soc
        charge = max(0, delta / (dt * b.charge_efficiency))
        discharge = max(0, -delta * b.discharge_efficiency / dt)
        x = balance(c, h, charge, discharge, ev, flex)
        self.schedule.append(x)
        self.soc, self.ev, self.flex = next_soc, max(0, self.ev - ev * dt), max(0, self.flex - flex * dt)
        next_peak = max(self.peak, x.grid_import)
        reward = (
            -(
                (
                    x.grid_import * c.tariff[h]
                    - x.grid_export * c.export_price_at(h)
                    + x.grid_import * c.carbon[h] * 0.06
                    + (charge + discharge) * b.cycling_cost
                    + x.shed * 15
                )
                * dt
                + (next_peak - self.peak) * c.demand_charge
            )
            / 20
        )
        self.peak = next_peak
        self.h += 1
        return self.observe(), reward, self.h >= c.n, False, {}


def dispatch(c, predict):
    start = perf_counter()
    env = GridEnv(c)
    obs, _ = env.reset(seed=0)
    for _ in range(c.n):
        obs, _, _, _, _ = env.step(predict(obs))
    return submission(c, "NeuralGrid", env.schedule, start, "heuristic", 0.35)
