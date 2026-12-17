"""Offline pilot fixtures. All readings and operator declarations are synthetic."""

import io
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from scripts import meter_pilot as pilot

BASE = datetime.fromisoformat("2025-02-01T00:00:00+05:30")
NOW = BASE + timedelta(days=2)
HEADER = "timestamp,load_kw"


def row(index, value=2, *, minutes=60):
    return f"{(BASE + timedelta(minutes=index * minutes)).isoformat()},{value}"


def load(db, rows, *, minutes=60, source="fixture"):
    samples = pilot.readings([HEADER, *rows], minutes, lambda: NOW)
    return pilot.store(db, samples, source, minutes)


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(pilot, "ROOT", tmp_path.resolve() / ".runtime" / "meter-pilot")


def test_quarter_hour_capture_is_incremental_and_private():
    # Four samples average 2 kW for each hour. The local calendar differs from UTC.
    rows = [row(i, [1, 3, 3, 1][i % 4], minutes=15) for i in range(192)]
    with closing(pilot.connect("quarter", write=True)) as db:
        load(db, rows[:96], minutes=15)
        report = pilot.summary(db, NOW, model=True)
        assert report["model_status"] == "awaiting_consecutive_days"
        assert report["stale"] and "simulated" not in report
        assert load(db, rows, minutes=15) == {"inserted": 96, "already_stored": 96}
    with closing(pilot.connect("quarter", write=False)) as db:
        report = pilot.summary(db, NOW.astimezone(UTC), model=True)
        assert not report["stale"]
        assert report["stored_intervals"] == 192 and report["utc_offset"] == "+05:30"
        assert report["source"] == "fixture" and "Synthetic" in report["provenance"]
        assert report["complete_days"] == 2 and report["paired_target_days"] == 1
        assert report["model_status"] == "validated_simulation"
        assert report["target_load_kwh"] == 48
        assert report["simulated"]["flat_control"]["baseline_eur"] == pytest.approx(9.60)
        assert report["simulated"]["time_of_use"]["replay_unserved_kwh"] == 0
        assert "2025-02" not in json.dumps(report)
        assert pilot.summary(db, NOW + timedelta(minutes=30))["stale"]
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            db.execute("insert into readings values ('invalid', 1)")


def test_gaps_need_exact_backfill_and_conflicts_rollback():
    with closing(pilot.connect("gapped", write=True)) as db:
        load(db, [row(i) for i in range(48) if i != 33])
        report = pilot.summary(db, NOW, model=True)
        assert report["missing_between_first_and_last"] == report["incomplete_or_absent_days"] == 1
        assert "simulated" not in report
        with pytest.raises(ValueError, match="Conflicting"):
            load(db, [row(33), row(34, 3)])
        assert pilot.summary(db, NOW)["stored_intervals"] == 47
        assert load(db, [row(33)])["inserted"] == 1
        assert pilot.summary(db, NOW, model=True)["paired_target_days"] == 1


def test_incomplete_minute_hour_excludes_the_entire_day():
    with closing(pilot.connect("minute", write=True)) as db:
        load(db, [row(i, minutes=1) for i in range(1440) if i != 59], minutes=1)
        summary = pilot.summary(db, NOW, model=True)
        assert summary["complete_days"] == 0 and summary["missing_between_first_and_last"] == 1
        load(db, [row(59, minutes=1)], minutes=1)
        assert pilot.summary(db, NOW, model=True)["complete_days"] == 1


def test_interval_source_and_offset_cannot_drift():
    with closing(pilot.connect("fixed", write=True)) as db:
        load(db, [row(0)])
        with pytest.raises(ValueError, match="fixed"):
            load(db, [row(1)], source="site")
        with pytest.raises(ValueError, match="fixed"):
            load(db, [row(1)], minutes=1)
        with pytest.raises(ValueError, match="fixed"):
            load(db, [row(1).replace("+05:30", "+03:00")])
        assert pilot.summary(db, NOW)["stored_intervals"] == 1


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [row(1), row(1)],
        [row(1), row(0)],
        [row(48)],
        [row(1, minutes=15)],
        [row(1, -1)],
        [row(1, "NaN")],
        [row(1, "inf")],
        [row(1, "")],
        [row(1).replace("+05:30", "")],
        [row(1).replace("+05:30", "+00:60")],
        [row(1).replace("02-01", "02-30")],
        [row(1) + ",unexpected"],
        [",1.5"],
    ],
)
def test_reject_missing_duplicate_unfinished_or_invalid_samples(rows):
    with pytest.raises(ValueError):
        list(pilot.readings([HEADER, *rows], 60, lambda: NOW))


def test_full_day_gap_cannot_use_old_forecast():
    with closing(pilot.connect("skip", write=True)) as db:
        load(db, [row(i) for i in (*range(-24, 0), *range(24, 48))])
        report = pilot.summary(db, NOW, model=True)
        assert report["missing_between_first_and_last"] == 24
        assert report["complete_days"] == 2 and report["paired_target_days"] == 0
        assert report["incomplete_or_absent_days"] == 1
        assert "simulated" not in report


def test_impossible_dispatch_does_not_produce_savings():
    with closing(pilot.connect("limit", write=True)) as db:
        load(db, [row(i, 20 if i == 40 else 2) for i in range(48)])
        result = pilot.summary(db, NOW, model=True)
        assert result["model_status"] == "validation_failed" and "simulated" not in result
        assert result["stored_intervals"] == 48


def test_cli_requires_permission_and_captures_only_inside_runtime(monkeypatch, capsys):
    args = ["--stream", "trial-a"]
    capture = [*args, "capture", "--minutes", "60", "--source"]
    with pytest.raises(SystemExit, match="2"):
        pilot.main([*capture, "site"])
    with pytest.raises(SystemExit, match="2"):
        pilot.main(["--stream", "../unsafe", "status"])
    assert not pilot.ROOT.exists()
    monkeypatch.setattr("sys.stdin", io.StringIO("\n".join([HEADER, row(0), row(1), row(2, -1)])))
    with pytest.raises(SystemExit, match="2"):
        pilot.main([*capture, "fixture", "--follow"])
    updates = [json.loads(s) for s in capsys.readouterr().out.splitlines()]
    assert [u["stored_intervals"] for u in updates] == [1, 2]
    pilot.main([*args, "status"])
    assert json.loads(capsys.readouterr().out)["stored_intervals"] == 2
    assert (pilot.ROOT / "stream-trial-a.db").is_file()
