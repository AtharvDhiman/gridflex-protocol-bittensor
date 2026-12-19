"""Summarize two separately executed software tests, never independent operator counts."""

import argparse
import json
from pathlib import Path


def validate_summary(summary):
    expected = [
        ("ready", [1, 2], "pair"),
        ("primary-offline", [2], "advisory-only"),
        ("both-offline", [], "no-plan"),
        ("secondary-offline", [1], "advisory-only"),
        ("recovered", [1, 2], "pair"),
    ]
    options = {1: "LinearDispatch", 2: "PowerX"}
    if (
        summary.get("provenance") != "local-signed-tcp-drill"
        or summary["chain_writes"] is not False
        or summary["operator_count"] != 1
        or summary["hosts"] != 1
        or summary["scenario_seed"] != 721
        or summary["policy"] != "equivalent-v1"
        or len(summary["steps"]) != len(expected)
    ):
        raise ValueError("Wrong demonstration or missing steps")
    for step, (name, valid, outcome) in zip(summary["steps"], expected, strict=True):
        if (
            (step["stage"], step["verified"], step["outcome"]) != (name, valid, outcome)
            or step["offline"] != sorted(set(options) - set(valid))
            or step["selected"] not in ([options[i] for i in valid] or [None])
            or not 0 < step["elapsed_ms"] < 120000
        ):
            raise ValueError(f"Unexpected continuity result during {name}")


def compare(folder):
    lines = [
        "## Signed process recovery and scale",
        "",
        "One project operator. Each job uses local synthetic workloads and test identities.",
        "The verifier replays signed pairs from both runners. Latencies exclude cross-host traffic.",
        "",
        "| Runner | Recovery stages | Signed peers | p95 at 100 | Soak replies |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name in ("ubuntu-22.04", "ubuntu-24.04"):
        source = folder / ("trial-" + name)
        validate_summary(json.loads((source / "summary.json").read_text(encoding="utf-8")))
        data = json.loads((source / "scale.json").read_text(encoding="utf-8"))
        samples = data["samples"]
        soak = data["soak"]
        if (
            data["provenance"] != "in-process-signed-asgi-simulation"
            or [row["peers"] for row in samples] != [3, 5, 10, 25, 50, 100]
            or any(row["peers"] != row["verified"] for row in samples)
            or data["recovery"]["next_round"]["verified"] != 5
            or soak["observed_seconds"] < 15
            or soak["peers"] != 10
            or not 0 < soak["verified_total"] <= soak["rounds"] * soak["peers"]
        ):
            raise ValueError("Incomplete scale or recovery test")
        lines.append(
            f"| {name} | 5/5 | 100/100 | {samples[-1]['p95_ms']:.1f} ms | "
            f"{soak['verified_total']}/{soak['rounds'] * soak['peers']} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(compare(parser.parse_args().folder))
