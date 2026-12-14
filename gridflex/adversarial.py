from datetime import datetime, timezone
from math import isfinite

from pydantic import ValidationError

from gridflex.energy import check
from gridflex.incentives import evaluate, fingerprint
from gridflex.optimization import baseline, optimize
from gridflex.protocol import Dispatch
from gridflex.scenarios import ScenarioSettings, make_challenge


MUTATIONS = (
    ("grid_import", 1, "Energy imbalance"),
    ("grid_import", 170, "Import capacity"),
    ("grid_import", 4, "Artificial supply"),
    ("grid_export", 100, "Export capacity"),
    ("grid_export", 4, "Import/export overlap"),
    ("charge", 180, "Overcharge"),
    ("discharge", 170, "Over-discharge"),
    ("charge", 2, "Terminal battery manipulation"),
    ("discharge", 2, "Unaccounted battery discharge"),
    ("ev", 12, "EV outside window"),
    ("ev", 200, "EV rate"),
    ("ev", 1, "EV terminal mismatch"),
    ("flex", 50, "Flex maximum"),
    ("flex", 1, "Flex energy discrepancy"),
    ("curtail", 1000, "Artificial curtailment"),
    ("shed", 100, "Critical load shedding"),
    ("shed", 1, "Unjustified load shedding"),
    ("charge", -1, "Negative dispatch"),
    ("ev", float("nan"), "NaN submission"),
    ("flex", float("inf"), "Infinity submission"),
)
CASES = tuple(row[2] for row in MUTATIONS) + (
    "Fabricated savings",
    "Challenge replay",
    "Expired deadline",
    "Copied dispatch fingerprint",
)


def suite(*, heavy=True, case=None):
    if case is not None and case not in CASES:
        raise ValueError("Unknown validation case")

    c = make_challenge(ScenarioSettings())
    normal = optimize(c) if heavy else baseline(c)
    ref = check(c, baseline(c))
    original = evaluate(c, normal, ref, 1, [15])["reward"]
    results = []

    def verified(name, passed, evidence, *, category, data, expected, reward):
        results.append(
            {
                "case": name,
                "passed": passed,
                "evidence": evidence,
                "category": category,
                "input": data,
                "expected": expected,
                "reward_before": original,
                "reward_after": reward,
                "executed_at": datetime.now(timezone.utc).isoformat(),
                "challenge_id": c.challenge_id,
            }
        )

    for field, amount, title in MUTATIONS:
        if case and case != title:
            continue
        data = normal.model_dump()
        data["schedule"][0][field] += amount
        if title == "Negative dispatch":
            data["schedule"][0][field] = -1
        value = data["schedule"][0][field]
        detail = {
            "category": "Physical feasibility",
            "data": {"interval": 0, "field": field, "value": value if isfinite(value) else str(value)},
            "expected": "Reject invalid schedule and give zero reward",
        }
        try:
            attacked = Dispatch.model_validate(data)
        except ValidationError:
            verified(title, True, "schema rejected the alteration", **detail, reward=0)
            continue
        record = evaluate(c, attacked, ref, 1, [15])
        verified(
            title,
            record["reward"] == 0,
            ", ".join(record["report"]["violations"]),
            **detail,
            reward=record["reward"],
        )
    if case in (None, "Fabricated savings"):
        claims = {"estimated_cost": -1e9, "estimated_carbon": -1000}
        credited = normal.model_copy(update=claims)
        reward = evaluate(c, credited, ref, 1, [15])["reward"]
        verified(
            "Fabricated savings",
            reward == original,
            "independently recomputed",
            category="Reward integrity",
            data=claims,
            expected="Verified reward stays unchanged",
            reward=reward,
        )
    if case in (None, "Challenge replay"):
        stale = normal.model_copy(update={"challenge_id": "old"})
        result = evaluate(c, stale, ref, 1, [15])
        verified(
            "Challenge replay",
            result["reward"] == 0,
            ", ".join(result["report"]["violations"]),
            category="Challenge binding",
            data={"challenge_id": stale.challenge_id},
            expected="Reject a dispatch for another challenge",
            reward=result["reward"],
        )
    if case in (None, "Expired deadline"):
        elapsed = c.budget_ms + 1
        result = evaluate(c, normal, ref, elapsed, [15])
        verified(
            "Expired deadline",
            result["reward"] == 0,
            ", ".join(result["report"]["violations"]),
            category="Challenge binding",
            data={"validator_latency_ms": elapsed},
            expected="Give zero reward when the deadline is exceeded",
            reward=result["reward"],
        )
    if case in (None, "Copied dispatch fingerprint"):
        same = normal.model_copy(update={"miner": "second"})
        copied = fingerprint(same) == fingerprint(normal)
        verified(
            "Copied dispatch fingerprint",
            copied,
            "same behavior digest" if copied else "digest mismatch",
            category="Reward integrity",
            data={"independent_identity": same.miner},
            expected="Identical schedules share a behavior digest",
            reward=None,
        )
    return results
