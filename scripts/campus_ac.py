"""Evaluate normal, congested and islanded operation of a four-bus example."""

import argparse
import json

from gridflex.chain import save_json
from gridflex.network_physics import campus_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=".runtime/campus-ac.json")
    args = parser.parse_args()
    result = campus_demo()
    expected = {"normal": True, "congested": False, "islanded": True, "island-insufficient": False}
    if {key: row["valid"] for key, row in result.items()} != expected:
        raise RuntimeError("AC operating points did not match expected feasibility")
    save_json(args.output, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
