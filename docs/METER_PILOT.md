# Local meter pilot

**A live site has yet to participate.** This workflow lets an authorized site operator check the timing and completeness of their own readings and compare hypothetical battery schedules. It reads standard input and stores intervals locally. It never connects to a meter, controls equipment, posts data to a service or updates a blockchain.

## Prepare the export

Use an existing, authorized export of **average electricity demand in kW** over each completed interval. A row represents the interval **starting** at the printed time. Cumulative meter counters, instantaneous samples, net import after solar, and daily energy totals would change the meaning of the test. Exclude any other columns, especially account numbers, addresses and device identifiers.

Use this exact header. The following three rows are **synthetic examples**.

```csv
timestamp,load_kw
2025-02-01T00:00:00+05:30,1.82
2025-02-01T00:15:00+05:30,1.71
2025-02-01T00:30:00+05:30,1.93
```

- Use UTF-8 CSV with a decimal point and a fixed interval of 1, 5, 10, 15, 30 or 60 minutes. A daily file may contain any of those interval series.
- Start intervals on the clock grid. Include seconds `00` and a fixed offset such as `+05:30` or `Z`. For daylight-saving sites normalize to a fixed offset before import. The model applies the tariff in that offset.
- Use increasing timestamps in each batch. The [collector](../scripts/meter_pilot.py) rejects duplicate timestamps within a batch, out-of-order rows, missing values, invalid or negative demand, unfinished intervals, and future readings.

## Start with a fixture

Run [the offline tests](../tests/test_meter_pilot.py) in the repository's Python 3.12 environment. These exercise capture, recovery, freshness, aggregation and dispatch checks with generated examples.

```sh
uv run --locked pytest -q tests/test_meter_pilot.py
```

For a manual rehearsal use `--source fixture` and a fresh alias such as `fixture-a`. Never import generated data into a site stream. Once the alias has data, its source, interval length and offset are fixed.

## Capture an authorized site

Keep the export in the Git-ignored `.runtime/` directory on the operator's machine. Restrict access to the local account. SQLite storage is local and unencrypted. Use a pseudonymous alias for one measurement point. Agree on data retention and permitted reporting with the operator before starting. Only supply `--consent` when authorized. This flag records an operator declaration and cannot establish the measurement's origin independently.

With the environment installed, run these commands from the repository root in PowerShell. Replace `15` with the actual interval length.

```powershell
Get-Content -LiteralPath .runtime/intervals.csv -Encoding UTF8 | .venv/Scripts/python.exe -m scripts.meter_pilot --stream trial-a capture --source site --consent --minutes 15
.venv/Scripts/python.exe -m scripts.meter_pilot --stream trial-a status
.venv/Scripts/python.exe -m scripts.meter_pilot --stream trial-a report
```

On Linux or macOS the equivalent commands are

```sh
.venv/bin/python -m scripts.meter_pilot --stream trial-a capture --source site --consent --minutes 15 < .runtime/intervals.csv
.venv/bin/python -m scripts.meter_pilot --stream trial-a status
.venv/bin/python -m scripts.meter_pilot --stream trial-a report
```

Repeat the capture for each new export. The database lives under `.runtime/meter-pilot/`. Identical intervals from a previous batch count as `already_stored`. A conflict rolls back the whole incoming batch and leaves the earlier readings intact. A separate, ordered batch can fill gaps. For corrected exports, use a new stream and retain the discrepancy for review.

For continuous capture, append `--follow` to the capture command and pipe an existing local CSV producer into it. Send the header once. Each completed input line commits independently and emits a JSON status. An invalid row stops that process and preserves earlier commits. Run `status` separately during a pause in the feed. No new lines means no new automatic status output.

## Evaluate the evidence

1. Check `stored_intervals`, `missing_between_first_and_last`, and `latest_interval_age_seconds` against the export. Age is measured from the end of the latest completed interval. A lag of at least two intervals sets `stale` to true. An old export is historical evidence only. Recent arrival alone cannot prove source authenticity.
2. A report counts incomplete or entirely absent days between the first and last samples. No gaps are filled. Only complete pairs of adjacent calendar days contribute to the model. Until at least two consecutive days are complete, `model_status` remains `awaiting_consecutive_days`.
3. The [replay method](METER_REPLAY.md) uses the prior day to plan a simulated 5 kWh battery. The next day's measured hourly means test those fixed actions against a 12 kW import limit and a 2 kW export limit. The two euro tariffs, wear and battery are illustrative. Site equipment, actual prices and physical performance remain unverified. A failed model check preserves the raw readings, reports `validation_failed`, omits savings and exits with status 1.
4. For a validated comparison, inspect energy, peak, cycling wear and unserved energy alongside `replay_minus_baseline_eur`. A lower modeled bill can coincide with a higher peak. Review any exported summary locally, including the site's consent, source, observation period, checks for gaps and a comparison against the operator's own totals. Share only approved aggregates. Keep raw readings, device details and contact information out of GitHub.
