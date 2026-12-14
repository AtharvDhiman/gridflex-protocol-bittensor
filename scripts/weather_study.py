"""Fetch an attributed weather forecast and optionally evaluate an aligned energy CSV."""

import argparse
import json
from pathlib import Path

from gridflex.chain import save_json
from gridflex.datasets import energy_csv, weather_challenge, weather_forecast
from gridflex.energy import check
from gridflex.optimization import optimize
from gridflex.scenarios import ScenarioSettings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--latitude", required=True, type=float)
    parser.add_argument("--longitude", required=True, type=float)
    parser.add_argument("--energy-csv", type=Path)
    parser.add_argument("--energy-source")
    parser.add_argument("--energy-kind", choices=["historical", "forecast", "synthetic"])
    parser.add_argument("--power-unit", choices=["kW", "MW"], default="kW")
    parser.add_argument("--pv-kw", type=float, default=50)
    parser.add_argument("--wind-kw", type=float, default=20)
    parser.add_argument("--output", default=".runtime/weather-study.json")
    args = parser.parse_args()
    if args.energy_csv and not (args.energy_source and args.energy_kind):
        parser.error("Specify --energy-source and --energy-kind for the supplied CSV")
    if not 0 <= args.pv_kw <= 100_000 or not 0 <= args.wind_kw <= 100_000:
        parser.error("Generation ratings must be between 0 and 100000 kW")
    forecast = weather_forecast(args.latitude, args.longitude, ".runtime/weather-cache")
    result = {"weather": forecast}
    if args.energy_csv:
        energy = energy_csv(args.energy_csv, power_unit=args.power_unit)
        challenge = weather_challenge(ScenarioSettings(), energy, forecast, args.pv_kw, args.wind_kw)
        dispatch = optimize(challenge)
        result.update(
            energy_source=args.energy_source,
            energy_kind=args.energy_kind,
            challenge=challenge.model_dump(),
            dispatch=dispatch.model_dump(),
            verification=check(challenge, dispatch).json(),
        )
    save_json(args.output, result)
    print(
        json.dumps(
            {
                "dataset_version": forecast["dataset_version"],
                "weather": forecast["provenance"],
                "hours": len(forecast["data"]),
                "verification": result.get("verification"),
            }
        )
    )


if __name__ == "__main__":
    main()
