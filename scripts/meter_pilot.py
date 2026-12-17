"""Collect local interval demand and validate a simulated battery against it."""

import argparse
import csv
import json
import math
import re
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".runtime" / "meter-pilot"
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00(?:Z|[+-]\d{2}:[0-5]\d)", re.ASCII)
INTERVALS = (1, 5, 10, 15, 30, 60)
DAY = timedelta(days=1)


def connect(stream, *, write):
    if not re.fullmatch("[a-z][a-z0-9-]{0,31}", stream):
        raise ValueError("Use a short lowercase stream alias with letters, digits or hyphens")
    path = ROOT / f"stream-{stream}.db"
    if path.resolve() != path:
        raise ValueError("Use a local pilot directory without linked paths")
    if write:
        ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not path.exists():
            path.touch(mode=0o600, exist_ok=True)
    elif not path.is_file():
        raise ValueError("Capture readings before requesting a report")
    mode = "rw" if write else "ro"
    return sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True)


def readings(lines, minutes, now):
    rows = csv.reader(lines, strict=True)
    if next(rows, None) != ["timestamp", "load_kw"]:
        raise ValueError("CSV header must be timestamp,load_kw")
    previous = None
    for row in rows:
        if len(row) != 2 or not STAMP.fullmatch(row[0]) or row[0].endswith("-00:00"):
            raise ValueError(
                f"Expected interval start with explicit UTC offset and load on line {rows.line_num}"
            )
        try:
            stamp, kw = datetime.fromisoformat(row[0]), float(row[1])
            end = stamp + timedelta(minutes=minutes)
        except (ValueError, OverflowError):
            raise ValueError(f"Invalid date or load on line {rows.line_num}") from None
        if stamp.minute % minutes:
            raise ValueError(f"Misaligned interval on line {rows.line_num}")
        if end > now():
            raise ValueError(f"Future or unfinished interval on line {rows.line_num}")
        if previous and stamp <= previous:
            raise ValueError(f"Duplicate or unordered timestamp on line {rows.line_num}")
        if not math.isfinite(kw) or not 0 <= kw <= 100_000:
            raise ValueError(f"Expected finite demand from 0 to 100000 kW on line {rows.line_num}")
        previous = stamp
        yield stamp.isoformat(), kw
    if previous is None:
        raise ValueError("No interval readings in this batch")


def store(db, samples, source, minutes):
    # One atomic batch. Concurrent importers cannot overwrite a sample or change its provenance.
    with db:
        db.execute("begin immediate")
        db.execute("create table if not exists stream(source text, minutes integer, offset text)")
        db.execute("create table if not exists readings(stamp text primary key, kw real not null)")
        identity = db.execute("select source,minutes,offset from stream").fetchone()
        inserted = repeats = 0
        for stamp, kw in samples:
            current = (source, minutes, stamp[-6:])
            if identity is None:
                db.execute("insert into stream values (?,?,?)", current)
                identity = current
            elif identity != current:
                raise ValueError("Source, interval and UTC offset must stay fixed for each stream")
            if db.execute("insert or ignore into readings values (?,?)", (stamp, kw)).rowcount:
                inserted += 1
            elif db.execute("select kw from readings where stamp=?", (stamp,)).fetchone()[0] == kw:
                repeats += 1
            else:
                raise ValueError("Conflicting reading for an existing interval. No values overwritten")
    return {"inserted": inserted, "already_stored": repeats}


def summary(db, now, *, model=False):
    # One snapshot even when another process continues receiving samples.
    with db:
        db.execute("begin")
        source, minutes, offset = db.execute("select source,minutes,offset from stream").fetchone()
        first, last, count = db.execute("select min(stamp),max(stamp),count(*) from readings").fetchone()
        first, last = datetime.fromisoformat(first), datetime.fromisoformat(last)
        step = timedelta(minutes=minutes)
        age = (now - (last + step)).total_seconds()
        if age < 0:
            raise ValueError("Clock precedes the last completed interval. Check time settings")
        result = {
            "source": source,
            "provenance": "Synthetic fixture"
            if source == "fixture"
            else "Operator-declared meter export",
            "utc_offset": offset,
            "interval_minutes": minutes,
            "stored_intervals": count,
            "missing_between_first_and_last": (last - first) // step + 1 - count,
            "latest_interval_age_seconds": int(age),
            "stale": age >= 2 * step.total_seconds(),
        }
        if not model:
            return result
        hours = db.execute(
            "select substr(stamp,1,10), avg(kw) from readings group by substr(stamp,1,13) "
            "having count(*)=? order by substr(stamp,1,13)",
            (60 // minutes,),
        )
        by_day = {}
        for day, kw in hours:
            by_day.setdefault(date.fromisoformat(day), []).append(kw)

    complete = {day: values for day, values in by_day.items() if len(values) == 24}
    paired = [day for day in complete if day > date.min and day - DAY in complete]
    result.update(
        complete_days=len(complete),
        incomplete_or_absent_days=(last.date() - first.date()).days + 1 - len(complete),
        paired_target_days=len(paired),
        target_load_kwh=round(math.fsum(sum(complete[day]) for day in paired), 6),
        model_status="awaiting_consecutive_days",
    )
    if paired:
        # Capture and freshness checks need only the standard library.
        from scripts.meter_replay import RATES, STORAGE, compare

        result["assumptions"] = {
            "provenance": "Simulation only. No control or billing.",
            "forecast": "Previous complete calendar day at matching hour",
            "tariffs_eur_per_kwh": RATES,
            "battery": STORAGE.model_dump(),
            "grid_import_limit_kw": 12,
            "grid_export_limit_kw": 2,
            "export_eur_per_kwh": 0,
            "demand_charge": 0,
        }
        try:
            result["simulated"] = {
                name: compare(paired, complete, tariff) for name, tariff in RATES.items()
            }
        except ValueError:
            # Preserve the export but never report a partial or infeasible savings estimate.
            result["model_status"] = "validation_failed"
        else:
            result["model_status"] = "validated_simulation"
    return result


def emit(payload):
    print(json.dumps(payload, allow_nan=False), flush=True)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stream", required=True, help="Pseudonymous local alias, e.g. trial-a")
    actions = cli.add_subparsers(dest="action", required=True)
    capture = actions.add_parser("capture", help="Read timestamp,load_kw CSV from standard input")
    capture.add_argument("--minutes", required=True, type=int, choices=INTERVALS)
    capture.add_argument("--source", required=True, choices=["site", "fixture"])
    capture.add_argument("--consent", action="store_true", help="Confirm permission for site readings")
    capture.add_argument(
        "--follow", action="store_true", help="Commit and report each line as it arrives"
    )
    actions.add_parser("status", help="Check data coverage and freshness")
    actions.add_parser("report", help="Validate hypothetical dispatch on complete consecutive days")
    args = cli.parse_args(argv)
    write = args.action == "capture"
    if write and args.source == "site" and not args.consent:
        cli.error("Site readings require operator consent. Confirm with --consent")
    try:
        with closing(connect(args.stream, write=write)) as db:
            if write:
                rows = readings(sys.stdin, args.minutes, lambda: datetime.now(UTC))
                batches = ([row] for row in rows) if args.follow else (rows,)
                for batch in batches:
                    totals = store(db, batch, args.source, args.minutes)
                    emit({**totals, **summary(db, datetime.now(UTC))})
            else:
                report = summary(db, datetime.now(UTC), model=args.action == "report")
                emit(report)
                if report.get("model_status") == "validation_failed":
                    cli.exit(1, "Dispatch validation failed. Review the model limits and input units.\n")
    except (ValueError, csv.Error) as exc:
        cli.error(str(exc))
    except (sqlite3.Error, OSError):
        cli.error("Local capture unavailable. Check for a valid batch, file access and disk space")


if __name__ == "__main__":
    main()
