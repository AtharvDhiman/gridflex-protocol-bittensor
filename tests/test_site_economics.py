"""Local fixtures. No meter archive, network, equipment or paid service needed."""

import json
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts import meter_pilot, site_economics as site


def test_subhourly_demand_and_one_peak_per_month():
    cfg = site.Assumptions()
    profile = [1] * 96
    profile[0] = 5
    plan = site.propose(profile, cfg, 30)["idle"]
    day = site.settle(plan, profile, cfg)
    assert day.energy == pytest.approx(sum(cfg.tariff_eur_kwh) + 0.12)
    assert day.peak == 5  # The first hourly average was only 2 kW.
    cost = site.bill([day, site.Day(2, 1, 3)], cfg.demand_eur_kw)
    assert cost["demand_eur"] == 50
    assert cost["total_before_fee_eur"] == pytest.approx(day.energy + 3 + 50)
    profile[1] = 13
    with pytest.raises(ValueError, match="grid limit"):
        site.settle(plan, profile, cfg)


def test_hourly_wear_is_counted_once_and_choice_excludes_target():
    cfg = site.Assumptions()
    previous = [1.8] * 96
    plans = site.propose(previous, cfg, 30)
    power = plans["PowerX_energy"]
    forecast = site.settle(power, previous, cfg)
    assert forecast.wear > 0
    assert forecast.wear == pytest.approx(
        sum(step.charge + step.discharge for step in power.schedule) * cfg.battery.cycling_cost
    )
    empty = site.compare([previous, [0] * 96], cfg)
    loaded = site.compare([previous, previous], cfg)
    assert empty["selections"] == loaded["selections"]
    assert empty["bills"]["PowerX_energy"]["wear_eur"] == pytest.approx(forecast.wear, abs=1e-6)
    assert empty["bills"]["PowerX_energy"]["energy_eur"] > empty["bills"]["idle"]["energy_eur"]


def test_alternative_prices_and_break_even_without_emissions():
    prices = site.pricing(site.Assumptions(), 30)
    assert prices["subscription"] == {
        "fee_per_site_eur": 5,
        "contribution_per_site_eur": 4.1,
        "break_even_sites": 15,
        "monthly_surplus_eur": 22,
    }
    assert prices["per_plan"]["break_even_sites"] == 12
    assert prices["per_plan"]["monthly_surplus_eur"] == 42
    loss = site.pricing(site.Assumptions(variable_cost_per_plan_eur=0.20), 30)
    assert all(option["break_even_sites"] is None for option in loss.values())
    assert loss["per_plan"]["monthly_surplus_eur"] == -60


@pytest.mark.parametrize(
    "settings",
    [
        {"tariff_eur_kwh": [0.2] * 23},
        {"tariff_eur_kwh": [float("inf")] * 24},
        {"modeled_sites": True},
        {"subscription_eur": -1},
        {"variable_cost_per_plan_eur": float("nan")},
        {"battery": {"initial_kwh": 55, "terminal_kwh": 60}},
        {"demand_eur_kw": -1},
        {"unknown": 1},
    ],
)
def test_invalid_config_rejected(settings):
    with pytest.raises(ValidationError):
        site.Assumptions(**settings)


def test_calendar_aggregation_and_missing_data():
    days = site.calendar("2024-02")
    assert len(days) == 29
    start = datetime(2024, 2, 1)
    samples = [(start + timedelta(minutes=i * 5), i % 3) for i in range(288)]
    assert site.aggregate(samples, days[:1], 5, 15) == [[1.0] * 96]
    with pytest.raises(ValueError, match="missing"):
        site.aggregate(samples[1:], days[:1], 5, 15)
    with pytest.raises(ValueError, match="missing"):
        site.aggregate(samples, days, 5, 15)
    with pytest.raises(ValueError, match="resolution"):
        site.aggregate(samples, days, 10, 15)


def test_private_stream_has_no_raw_export_and_needs_consent(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(meter_pilot, "ROOT", tmp_path.resolve() / "meter-pilot")
    config = tmp_path / "config.json"
    config.write_text(site.Assumptions(interval_minutes=60).model_dump_json())
    args = ["--stream", "fixture-x", "--month", "2025-02", "--config", str(config)]
    with pytest.raises(SystemExit):
        site.main(args)
    with pytest.raises(SystemExit):
        site.main([*args, "--consent", "--output", str(tmp_path / "publish.json")])
    start = datetime(2025, 2, 1, tzinfo=UTC)
    samples = [((start + timedelta(hours=i)).isoformat(), 0.5) for i in range(28 * 24)]
    with closing(meter_pilot.connect("fixture-x", write=True)) as db:
        meter_pilot.store(db, samples[:-1], "fixture", 60)
        with pytest.raises(ValueError, match="missing"):
            site.pilot_month("fixture-x", "2025-02", 60)
        meter_pilot.store(db, samples[-1:], "fixture", 60)
    values = {}

    def cached(profile, cfg, days):
        if not values:
            values.update(propose(profile, cfg, days))
        return values

    propose = site.propose
    monkeypatch.setattr(site, "propose", cached)
    site.main([*args, "--consent"])
    text = capsys.readouterr().out
    assert "fixture-x" not in text and "2025-02" not in text
    report = json.loads(text)
    assert report["source"] == "Synthetic fixture"
    assert report["periods"]["local_month"]["plan_days"] == 27
    assert report["periods"]["local_month"]["intervals"] == 672


def test_reject_unverified_archive(tmp_path):
    fake = tmp_path / "household.zip"
    fake.write_bytes(b"changed source")
    with pytest.raises(ValueError, match="SHA-256"):
        site.historical(fake, 15)


def test_local_month_needs_explicit_battery_and_pricing_terms(tmp_path, capsys):
    data = site.Assumptions().model_dump()
    data["battery"].pop("rate_kw")
    config = tmp_path / "config.json"
    config.write_text(json.dumps(data))
    with pytest.raises(SystemExit):
        site.main(["--stream", "trial", "--config", str(config), "--month", "2025-02", "--consent"])
    assert "all example settings" in capsys.readouterr().err


def test_published_report_reconciles_one_peak_and_alternative_fees():
    path = Path(__file__).resolve().parents[1] / "benchmarks/commercial/months.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    cfg = site.Assumptions.model_validate(report["assumptions"])
    assert report["source"]["archive_sha256"] == site.meter_replay.SHA256
    assert list(report["periods"]) == list(site.MONTHS)
    for month, period in report["periods"].items():
        n = len(site.calendar(month))
        assert period["days"] == n
        assert period["intervals"] == n * 1440 // cfg.interval_minutes
        assert all(sum(counts.values()) == n - 1 for counts in period["selections"].values())
        prices = site.pricing(cfg, n - 1)
        assert period["zero_token_revenue"] == prices
        cost = period["bills"]["portfolio"]["total_before_fee_eur"]
        for name, row in period["bills"].items():
            assert row["demand_eur"] == pytest.approx(row["peak_kw"] * cfg.demand_eur_kw, abs=1e-5)
            assert row["total_before_fee_eur"] == pytest.approx(
                row["energy_eur"] + row["wear_eur"] + row["demand_eur"], abs=2e-6
            )
            if name != "portfolio":
                for model, price in prices.items():
                    assert row["portfolio_saving_after_fee_eur"][model] == pytest.approx(
                        row["total_before_fee_eur"] - cost - price["fee_per_site_eur"], abs=1e-6
                    )
