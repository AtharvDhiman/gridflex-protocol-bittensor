"""Audit the recorded GitHub sample independently of the current worker."""

import csv
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

import pytest

RECORDS = Path(__file__).resolve().parents[1] / "benchmarks/continuity"


def test_two_days_of_monitor_slots_and_outcomes():
    with (RECORDS / "health-20261217-19.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    start = datetime(2026, 12, 17, 8, 20, tzinfo=timezone.utc)
    assert len({r["run_id"] for r in rows}) == len(rows)
    assert Counter((r["event"], r["conclusion"]) for r in rows) == {
        ("workflow_dispatch", "success"): 285,
        ("workflow_dispatch", "cancelled"): 1,
        ("workflow_dispatch", "failure"): 2,
        ("schedule", "success"): 10,
    }
    slots = []
    for row in rows:
        created = datetime.fromisoformat(row["created_utc"])
        assert start <= created < start + timedelta(hours=48)
        assert created <= datetime.fromisoformat(row["updated_utc"])
        assert row["attempt"] == "1"
        if row["event"] == "schedule":
            assert not row["slot_utc"]
            continue
        slot = datetime.fromisoformat(row["slot_utc"])
        assert 0 <= (created - slot).total_seconds() <= 3
        slots.append(slot)
    assert slots == [start + timedelta(minutes=4 + 10 * i) for i in range(288)]


def test_public_worker_window_is_one_operator_telemetry():
    feed = json.loads((RECORDS / "public-worker-20261219.json").read_text(encoding="utf-8"))
    assert feed["mode"] == "offchain-delegated" and feed["chain_writes"] is False
    assert feed["netuid"] == 721 and feed["operator_count"] == 1
    assert feed["transport"] == "public-https" and feed["interval_s"] == 180
    rounds = feed["history"]
    assert len(rounds) == 60
    assert (rounds[0]["block"], rounds[-1]["block"]) == (8692803, 8693708)
    gaps = []
    for prev, curr in zip(rounds, rounds[1:], strict=False):
        assert prev["block"] < curr["block"]
        gaps.append(curr["evaluated_at"] - prev["evaluated_at"])
    assert min(gaps) > 0 and rounds[-1]["evaluated_at"] <= feed["server_time"]
    assert (round(median(gaps), 2), round(max(gaps), 2)) == (184.18, 184.80)
    latency = {1: [], 2: []}
    for row in rounds:
        assert row["verified_replies"] == len(row["miners"]) == 2
        assert {m["uid"] for m in row["miners"]} == {1, 2}
        assert sum(m["weight"] for m in row["miners"]) == pytest.approx(1)
        for miner in row["miners"]:
            assert miner["valid"] is True and 0 <= miner["latency_ms"] <= 8000
            latency[miner["uid"]].append(miner["latency_ms"])
    assert [round(sorted(latency[uid])[56], 2) for uid in (1, 2)] == [415.36, 509.77]
