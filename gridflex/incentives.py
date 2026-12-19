from collections import defaultdict
from hashlib import sha256
from math import ceil, fsum, isfinite
from statistics import mean

from gridflex.energy import TOL, balance, check
from gridflex.protocol import WEIGHTS, Challenge, Dispatch
from gridflex.scenarios import realized_step

EQUIVALENT_POLICY = "equivalent-v1"
DUPLICATE_POLICIES = ("observe", "share", EQUIVALENT_POLICY)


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


def _outcomes(c: Challenge, row: dict):
    """Compare validator-computed outcomes and the actions, never solver labels or claimed costs."""
    dispatch = row["dispatch"]
    if dispatch["challenge_id"] != c.challenge_id or len(dispatch["schedule"]) != c.n:
        raise ValueError("Reward groups require a common challenge")
    report = row["report"]
    # Use per-interval limits to avoid a high site peak masking a large change to a small device.
    actions = []
    for h, x in enumerate(dispatch["schedule"]):
        renewable = c.renewable_at(h)
        imported = min(c.grid_kw[h], c.load_kw[h] + c.flex_kw[h] + c.ev.rate_kw + c.battery.rate_kw)
        exported = min(c.export_limit_kw, renewable + c.battery.rate_kw)
        actions.extend(
            (
                x["grid_import"] / max(1, imported),
                x["grid_export"] / max(1, exported),
                x["charge"] / max(1, c.battery.rate_kw),
                x["discharge"] / max(1, c.battery.rate_kw),
                x["ev"] / max(1, c.ev.rate_kw),
                x["flex"] / max(1, 2 * c.flex_kw[h]),
                x["curtail"] / max(1, renewable),
                x["shed"] * c.interval_h,
            )
        )
    return (
        report["cost"],
        report["peak"],
        report["emissions"],
        report["wear"],
        report["shed_kwh"],
        row["scores"]["robustness"],
        *actions,
    )


def _equivalent(left, right):
    # Relative economic tolerances with absolute floors near zero. All other limits are absolute
    # in the units above (one percentage point or 0.01 kWh for unserved demand).
    for a, b, floor in zip(left[:4], right[:4], (5, 3, 3, 1), strict=True):
        if abs(a - b) > 0.01 * max(floor, abs(a), abs(b)):
            return False
    return all(abs(a - b) <= 0.01 + 1e-12 for a, b in zip(left[4:], right[4:], strict=True))


def equivalent_groups(challenge: Challenge, ranking: list[dict]) -> list[list[int]]:
    """Group only current, positively scored dispatches. Require *all* pairs in a group to agree."""
    candidates = sorted(
        (_outcomes(challenge, row), row["uid"])
        for row in ranking
        if row.get("report", {}).get("valid") and row["reward"] > 0
    )
    groups = []
    for outcome, uid in candidates:
        for group in groups:
            if all(_equivalent(outcome, member) for member in group):
                group.setdefault(outcome, []).append(uid)
                break
        else:
            groups.append({outcome: [uid]})
    return sorted(sorted(uid for peers in group.values() for uid in peers) for group in groups)


class WeightBook:
    def __init__(self, decay=0.84, minimum=2, freshness=64, window=64, duplicate_policy="observe"):
        if not 0 <= decay < 1 or not 1 <= minimum <= window <= 256 or not 1 <= freshness <= 65536:
            raise ValueError("Invalid score history bounds")
        if duplicate_policy not in DUPLICATE_POLICIES:
            raise ValueError(f"Duplicate policy must be one of {DUPLICATE_POLICIES}")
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
        if self.duplicate_policy == EQUIVALENT_POLICY and score > 0 and not digest:
            raise ValueError("A positive equivalent-v1 score needs a round group")
        history = self.history[uid]
        if history and block <= history[-1][0]:
            raise ValueError("duplicate or stale score block")
        history.append((block, bounded(score) if isfinite(score) else 0, digest))
        del history[: -self.window]

    def record_round(self, challenge, block, ranking):
        """Record one fully evaluated set. Group membership is local to this challenge."""
        groups = []
        if self.duplicate_policy == EQUIVALENT_POLICY:
            groups = equivalent_groups(challenge, ranking)
        labels = {uid: f"{challenge.challenge_id}:{members[0]}" for members in groups for uid in members}
        for row in ranking:
            if row.get("error") == "round-capacity":
                continue  # A peer the validator did not query should incur no missed-response penalty.
            uid = row["uid"]
            label = (
                labels.get(uid)
                if self.duplicate_policy == EQUIVALENT_POLICY
                else row.get("behavior_digest")
            )
            self.add(uid, block, row["reward"], label)
        return groups

    def weights(self, block, *, eligible=None):
        scores = {}
        duplicates = defaultdict(list)
        for uid, history in self.history.items():
            if eligible is not None and uid not in eligible:
                continue
            samples = [item for item in history if 0 <= block - item[0] <= self.freshness]
            if not samples or samples[-1][1] == 0:
                continue
            if self.duplicate_policy == EQUIVALENT_POLICY and samples[-1][0] != block:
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
        if self.duplicate_policy == EQUIVALENT_POLICY:
            # A family of equivalent plans gets the strongest member's quality budget. A low-quality
            # extra response cannot drive down that budget. Members share according to track record.
            for group in duplicates.values():
                if len(group) > 1:
                    values = [scores[uid] for uid in group]
                    factor = max(values) / fsum(values)
                    for uid in group:
                        scores[uid] *= factor
            total = fsum(scores.values())
        else:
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
