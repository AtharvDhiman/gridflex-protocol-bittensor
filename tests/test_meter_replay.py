"""Offline fixtures for the household replay. No meter archive in the test suite."""

import pytest

from scripts.meter_replay import DAY, RATES, START, hourly_loads, read_archive, replay_day, study

HEADER = "Date;Time;Global_active_power"


def minute_rows(day, missing=None):
    for i in range(1440):
        value = "?" if i == missing else (3 if i % 60 < 30 else 1)
        yield f"{day:%d/%m/%Y};{i // 60:02d}:{i % 60:02d}:00;{value}"


def test_hourly_mean_retains_energy_and_excludes_incomplete_days():
    loads = hourly_loads([HEADER, *minute_rows(START), *minute_rows(START + DAY, missing=5)])
    assert loads == {START: [2.0] * 24}
    assert sum(loads[START]) == 48
    with pytest.raises(ValueError, match="No consecutive complete days"):
        study({**loads, START + 2 * DAY: [1.0] * 24})


def test_duplicate_minutes_and_changed_source_fail_closed():
    row = next(minute_rows(START))
    with pytest.raises(ValueError, match="increasing timestamps"):
        hourly_loads([HEADER, row, row])
    with pytest.raises(ValueError, match="SHA-256"):
        read_archive(b"unverified archive")


def test_day_ahead_actions_do_not_reoptimize_on_realized_load():
    forecast = [2.0] * 24
    tariff = RATES["time_of_use"]
    _, expected = replay_day(START, forecast, forecast, tariff)
    baseline, empty = replay_day(START, forecast, [0.0] * 24, tariff)
    assert expected.soc == pytest.approx(empty.soc)
    assert expected.wear > 0
    assert empty.exports_kwh > 0
    assert empty.cost > baseline.cost == 0


def test_flat_rate_control_and_unserved_rejection():
    load = [1.5] * 24
    baseline, replay = replay_day(START, load, load, RATES["flat_control"])
    assert baseline.cost == pytest.approx(36 * 0.20)
    assert replay.cost == pytest.approx(baseline.cost)
    assert replay.wear == pytest.approx(0)
    with pytest.raises(ValueError, match="critical-load"):
        replay_day(START, load, [20.0] * 24, RATES["flat_control"])
