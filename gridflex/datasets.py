"""Normalize measured energy input and Open-Meteo forecasts for dispatch studies."""

import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from pydantic import Field

from gridflex.chain import save_json
from gridflex.protocol import Price, Record
from gridflex.scenarios import ScenarioSettings, make_challenge

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FIELDS = ("shortwave_radiation", "wind_speed_80m")


class EnergySample(Record):
    timestamp: datetime
    load_kw: float = Field(ge=0, le=100_000)
    import_price: Price
    export_price: Price
    carbon_kg_per_kwh: float = Field(ge=0, le=10)


def utc(value: str):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Energy CSV timestamps require explicit UTC offsets")
    return stamp.astimezone(timezone.utc)


def energy_csv(path, *, power_unit="kW"):
    path = Path(path)
    if power_unit not in ("kW", "MW"):
        raise ValueError("Supported power units are kW and MW")
    multiplier = 1000 if power_unit == "MW" else 1
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = [
            EnergySample(
                timestamp=utc(row["timestamp"]),
                load_kw=float(row["load"]) * multiplier,
                import_price=row["import_price"],
                export_price=row["export_price"],
                carbon_kg_per_kwh=row["carbon_kg_per_kwh"],
            )
            for row in csv.DictReader(file)
        ]
    if len(rows) != 24 or any(
        current.timestamp - prior.timestamp != timedelta(hours=1)
        for prior, current in zip(rows, rows[1:])
    ):
        raise ValueError("Use 24 consecutive hourly observations")
    return rows


def parse_forecast(raw):
    hourly = raw["hourly"]
    if raw["utc_offset_seconds"] != 0:
        raise ValueError("Forecast must be in UTC")
    units = raw["hourly_units"]
    if units[FIELDS[0]] != "W/m²" or units[FIELDS[1]] != "m/s":
        raise ValueError("Unexpected forecast units")
    stamps = [datetime.fromisoformat(value).replace(tzinfo=timezone.utc) for value in hourly["time"]]
    if len(stamps) != 24 or any(b - a != timedelta(hours=1) for a, b in zip(stamps, stamps[1:])):
        raise ValueError("Expected a complete 24-hour forecast")
    result = []
    for stamp, radiation, wind in zip(stamps, *(hourly[field] for field in FIELDS), strict=True):
        if radiation is None or wind is None or not 0 <= radiation <= 1500 or not 0 <= wind <= 100:
            raise ValueError("Forecast is incomplete or invalid")
        result.append({"utc": stamp.isoformat(), "irradiance_w_m2": radiation, "wind_m_s": wind})
    return result


def weather_forecast(latitude, longitude, cache, *, now=None):
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Coordinates outside latitude/longitude bounds")
    now = now or datetime.now(timezone.utc)
    path = Path(cache) / f"open-meteo-{latitude:.4f}-{longitude:.4f}.json"
    try:
        with httpx.Client(timeout=8, follow_redirects=False) as client:
            response = client.get(
                FORECAST_URL,
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "timezone": "GMT",
                    "forecast_hours": 24,
                    "hourly": ",".join(FIELDS),
                    "wind_speed_unit": "ms",
                },
            )
            response.raise_for_status()
        data = parse_forecast(response.json())
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        if not path.exists():
            raise RuntimeError("Open-Meteo forecast unavailable and no cache exists") from error
        cached = json.loads(path.read_text(encoding="utf-8"))
        age = (now - datetime.fromisoformat(cached["retrieved_at"])).total_seconds()
        if not 0 <= age <= 21600:
            raise RuntimeError("Open-Meteo forecast cache is stale") from error
        return {**cached, "provenance": "cached-forecast", "age_seconds": age}
    content_hash = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    record = {
        "dataset_version": content_hash,
        "source": "Open-Meteo Forecast API",
        "provenance": "forecast",
        "source_url": str(response.request.url),
        "terms_url": "https://open-meteo.com/en/terms",
        "coverage": {"latitude": latitude, "longitude": longitude, "hours": len(data)},
        "timezone": "UTC",
        "units": {"irradiance_w_m2": "W/m²", "wind_m_s": "m/s at 80 m"},
        "missing_values": "Reject incomplete provider response; only fresh attributed cache can substitute",
        "retrieved_at": now.isoformat(),
        "data": data,
    }
    save_json(path, record)
    return record


def weather_challenge(settings: ScenarioSettings, energy, forecast, pv_kw, wind_kw):
    hours = {row["utc"]: row for row in forecast["data"]}
    weather = [hours.get(row.timestamp.isoformat()) for row in energy]
    if any(row is None for row in weather):
        raise ValueError("All energy timestamps must match the weather forecast in UTC")
    base = make_challenge(settings, "weather-study")
    solar = [min(pv_kw, pv_kw * 0.84 * row["irradiance_w_m2"] / 1000) for row in weather]
    wind = []
    for row in weather:
        speed = row["wind_m_s"]
        fraction = min(1, (speed**3 - 3**3) / (12**3 - 3**3)) if 3 <= speed < 25 else 0
        wind.append(wind_kw * fraction)
    loads = [row.load_kw for row in energy]
    return type(base).model_validate(
        {
            **base.model_dump(),
            "load_kw": loads,
            "solar_kw": solar,
            "wind_kw": wind,
            "tariff": [row.import_price for row in energy],
            "export_prices": [row.export_price for row in energy],
            "carbon": [row.carbon_kg_per_kwh for row in energy],
            "critical_kw": [load * 0.28 for load in loads],
            "flex_kw": [load * 0.08 for load in loads],
            "buildings": {},
        }
    )
