from pydantic import ValidationError

from gridflex.energy import check
from gridflex.incentives import evaluate, fingerprint
from gridflex.optimization import baseline, optimize
from gridflex.protocol import Dispatch
from gridflex.scenarios import ScenarioSettings, make_challenge


def suite(*, heavy=True):
    c = make_challenge(ScenarioSettings())
    normal = optimize(c) if heavy else baseline(c)
    ref = check(c, baseline(c))
    original = evaluate(c, normal, ref, 1, [15])["reward"]
    results = []

    def verified(name, passed, evidence):
        results.append({"case": name, "passed": passed, "evidence": evidence})

    for field, amount, title in [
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
    ]:
        data = normal.model_dump()
        data["schedule"][0][field] += amount
        if title == "Negative dispatch":
            data["schedule"][0][field] = -1
        try:
            attacked = Dispatch.model_validate(data)
        except ValidationError:
            verified(title, True, "schema rejected the alteration")
            continue
        record = evaluate(c, attacked, ref, 1, [15])
        verified(title, record["reward"] == 0, ", ".join(record["report"]["violations"]))
    credited = normal.model_copy(update={"estimated_cost": -1e9, "estimated_carbon": -1000})
    verified(
        "Fabricated savings",
        evaluate(c, credited, ref, 1, [15])["reward"] == original,
        "independently recomputed",
    )
    stale = normal.model_copy(update={"challenge_id": "old"})
    verified("Challenge replay", not check(c, stale).valid, "challenge identity mismatch")
    verified(
        "Expired deadline",
        evaluate(c, normal, ref, c.budget_ms + 1, [15])["reward"] == 0,
        "validator-measured latency exceeds budget",
    )
    same = normal.model_copy(update={"miner": "second"})
    verified(
        "Copied dispatch fingerprint", fingerprint(same) == fingerprint(normal), "same behavior digest"
    )
    return results
