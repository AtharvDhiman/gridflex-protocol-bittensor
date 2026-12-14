from collections import defaultdict
from hashlib import sha256
from math import ceil, isfinite
from statistics import mean

from gridflex.energy import TOL, balance, check
from gridflex.protocol import WEIGHTS, Challenge, Dispatch
from gridflex.scenarios import realized_step


def audit_commitment(challenge_id: str, secret: int):
    return sha256(f"gridflex-1:{challenge_id}:{secret}".encode()).hexdigest()


def bounded(value, low=0.0, high=1.0):
    return min(high, max(low, value))


def normalized(value, reference, minimum_band):
    band = max(abs(reference), minimum_band)
    return bounded(0.5 + 0.5 * (reference - value) / band)


def reward_weights(values):
    if not isinstance(values, dict) or set(values) != set(WEIGHTS):
        raise ValueError("Configure each of the six reward metrics")
    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
        or not 0 <= value <= 100
        for value in values.values()
    ):
        raise ValueError("Reward weights must be finite numbers from 0 to 100")
    total = sum(values.values())
    if total <= 0 or values["latency"] / total > 0.15:
        raise ValueError("Reward weights must have a positive total and at most 15% latency")
    return {key: values[key] / total for key in WEIGHTS}


def replay(c: Challenge, d: Dispatch, secret: int):
    # The recourse policy sees only the current interval's demand and generation.
    soc = c.battery.initial_kwh
    b, dt = c.battery, c.interval_h
    ratios = []
    for h, planned in enumerate(d.schedule):
        load, pv = realized_step(c, secret, h)
        charge = min(planned.charge, max(0, (b.capacity_kwh - soc) / (dt * b.charge_efficiency)))
        discharge = min(planned.discharge, max(0, (soc - b.minimum_kwh) * b.discharge_efficiency / dt))
        net = load - c.flex_kw[h] + planned.flex + planned.ev + charge - discharge - pv
        deficit = max(0, net - c.grid_kw[h])
        charge = max(0, charge - deficit)
        deficit = max(0, deficit - planned.charge)
        reserve = b.minimum_kwh + (1 - d.adaptive_reserve) * max(0, b.terminal_kwh - b.minimum_kwh)
        deliverable = max(0, (soc - reserve) * b.discharge_efficiency / dt)
        if charge < TOL:
            discharge += min(deficit, max(0, b.rate_kw - discharge), max(0, deliverable - discharge))
        x = balance(c, h, charge, discharge, planned.ev, planned.flex, load, pv)
        critical_gap = max(0, x.shed - max(0, load - c.critical_kw[h] - c.flex_kw[h] + x.flex))
        ratios.append(bounded((x.shed + critical_gap * 4) / max(1, load)))
        soc += dt * (charge * b.charge_efficiency - discharge / b.discharge_efficiency)
    terminal = 1 - bounded(abs(soc - b.terminal_kwh) / max(1, b.capacity_kwh))
    return bounded(1 - mean(ratios) * 0.65 - max(ratios) * 0.25 - (1 - terminal) * 0.10)


def evaluate(
    c: Challenge,
    d: Dispatch,
    reference,
    latency_ms: float,
    seeds: list[int],
    allowed_unserved=0.0,
    *,
    weights=None,
    network_verify=None,
):
    report = check(c, d, allowed_unserved)
    finite_latency = isfinite(latency_ms)
    if not finite_latency or not 0 <= latency_ms <= c.budget_ms:
        report.valid = False
        report.violations.append("deadline")
    network = None
    if report.valid and network_verify is not None:
        network = network_verify(c, d)
        report.violations.extend(network["violations"])
        report.valid = not report.violations
    stress = sorted(replay(c, d, secret) for secret in seeds) if report.valid else []
    tail = mean(stress[: ceil(len(stress) * 0.25)]) if stress else 0
    scores = {
        "cost": normalized(report.cost, reference.cost, 5),
        "peak": normalized(report.peak, reference.peak, 3),
        "robustness": 0.55 * mean(stress) + 0.45 * tail if stress else 0,
        "carbon": normalized(report.emissions, reference.emissions, 3),
        "battery": 1 / (1 + report.wear / max(1, c.battery.capacity_kwh * 0.035)),
        "latency": bounded(1 - latency_ms / c.budget_ms) if isfinite(latency_ms) else 0,
    }
    contributions = {
        key: scores[key] * value if report.valid else 0
        for key, value in (weights if weights is not None else WEIGHTS).items()
    }
    return {
        "report": report.json(),
        "scores": scores,
        "contributions": contributions,
        "reward": sum(contributions.values()),
        "verified_latency_ms": latency_ms if finite_latency else None,
        "stress": stress,
        **({"network_verification": network} if network is not None else {}),
    }


def fingerprint(d: Dispatch):
    return sha256(
        str([tuple(round(value, 4) for value in x.model_dump().values()) for x in d.schedule]).encode()
    ).hexdigest()


class WeightBook:
    def __init__(self, decay=0.84, minimum=2, freshness=64, window=64, duplicate_policy="observe"):
        if not 0 <= decay < 1 or not 1 <= minimum <= window <= 256 or not 1 <= freshness <= 65536:
            raise ValueError("Invalid score history bounds")
        if duplicate_policy not in ("observe", "share"):
            raise ValueError("Duplicate policy must be observe or share")
        self.decay, self.minimum, self.freshness = decay, minimum, freshness
        self.window, self.duplicate_policy = window, duplicate_policy
        self.history = defaultdict(list)

    def policy(self):
        return {
            "decay": self.decay,
            "minimum": self.minimum,
            "freshness": self.freshness,
            "window": self.window,
            "duplicate_policy": self.duplicate_policy,
        }

    def add(self, uid, block, score, digest=None):
        history = self.history[uid]
        if history and block <= history[-1][0]:
            raise ValueError("duplicate or stale score block")
        history.append((block, bounded(score) if isfinite(score) else 0, digest))
        del history[: -self.window]

    def weights(self, block, *, eligible=None):
        scores = {}
        duplicates = defaultdict(list)
        for uid, history in self.history.items():
            if eligible is not None and uid not in eligible:
                continue
            samples = [item for item in history if 0 <= block - item[0] <= self.freshness]
            if not samples or samples[-1][1] == 0:
                continue
            quality = 0.0
            for _, score, _ in samples:
                quality = quality * self.decay + score * (1 - self.decay)
            confidence = min(1.0, len(samples) / self.minimum)
            scores[uid] = quality * confidence
            if samples[-1][2]:
                duplicates[samples[-1][2]].append(uid)
        if self.duplicate_policy == "share":
            for group in duplicates.values():
                for uid in group:
                    scores[uid] /= len(group)
        total = sum(scores.values())
        return {uid: value / total for uid, value in sorted(scores.items())} if total else {}


def quantize(weights):
    if any(not isfinite(weight) or weight < 0 for weight in weights.values()):
        raise ValueError("Expected nonnegative finite weights")
    if weights:
        peak = max(weights.values())
        if peak > 0:
            weights = {uid: value / peak for uid, value in weights.items()}
    total = sum(weights.values())
    if not weights or total <= 0:
        return {}
    raw = {uid: value / total * 65535 for uid, value in weights.items()}
    result = {uid: int(value) for uid, value in raw.items()}
    remain = 65535 - sum(result.values())
    for uid in sorted(raw, key=lambda key: (-(raw[key] - result[key]), key))[:remain]:
        result[uid] += 1
    return result
