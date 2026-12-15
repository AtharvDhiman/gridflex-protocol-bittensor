"""Append-only round evidence shared by validators and the read-only API."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class RoundLedger:
    def __init__(self, path, *, read_only=False):
        self.path = Path(path).resolve()
        self.read_only = read_only
        if not read_only:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.connect() as db:
                db.executescript("""
                    PRAGMA journal_mode=WAL;
                    CREATE TABLE IF NOT EXISTS rounds (
                        challenge_id TEXT PRIMARY KEY,
                        mode TEXT NOT NULL,
                        netuid INTEGER NOT NULL,
                        hotkey TEXT NOT NULL,
                        block INTEGER NOT NULL,
                        observed_at REAL NOT NULL,
                        payload TEXT NOT NULL,
                        UNIQUE(mode, netuid, hotkey, block)
                    );
                    CREATE INDEX IF NOT EXISTS round_recency ON rounds(mode, netuid, observed_at DESC);
                    CREATE TABLE IF NOT EXISTS settlements (
                        challenge_id TEXT PRIMARY KEY REFERENCES rounds(challenge_id),
                        payload TEXT NOT NULL
                    );
                """)

    @contextmanager
    def connect(self):
        location = self.path.as_uri() + "?mode=ro" if self.read_only else str(self.path)
        db = sqlite3.connect(location, uri=self.read_only, timeout=5)
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def append(self, report):
        with self.connect() as db:
            return (
                db.execute(
                    "INSERT OR IGNORE INTO rounds VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        report["challenge"]["challenge_id"],
                        report["mode"],
                        report["netuid"],
                        report["hotkey"],
                        report["block"],
                        report["observed_at"],
                        json.dumps(report, allow_nan=False, sort_keys=True),
                    ),
                ).rowcount
                == 1
            )

    def latest(self, mode, netuid, hotkey):
        with self.connect() as db:
            row = db.execute(
                """SELECT payload FROM rounds WHERE mode=? AND netuid=? AND hotkey=?
                   ORDER BY block DESC LIMIT 1""",
                (mode, netuid, hotkey),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def record_submission(self, challenge_id, submission):
        with self.connect() as db:
            db.execute(
                "INSERT INTO settlements VALUES (?, ?)",
                (challenge_id, json.dumps(submission, allow_nan=False, default=str)),
            )

    def update_submission(self, challenge_id, submission):
        with self.connect() as db:
            if (
                db.execute(
                    "UPDATE settlements SET payload=? WHERE challenge_id=?",
                    (json.dumps(submission, allow_nan=False, default=str), challenge_id),
                ).rowcount
                != 1
            ):
                raise LookupError("Submission intent is missing")

    def reserve_submission(self, report):
        """Block overlapping attempts and leave uncertain attempts visible after restart."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            pending = db.execute(
                """SELECT 1 FROM rounds r JOIN settlements s ON s.challenge_id=r.challenge_id
                   WHERE r.mode=? AND r.netuid=? AND r.hotkey=?
                   AND json_extract(s.payload, '$.status')='awaiting-reconciliation' LIMIT 1""",
                (report["mode"], report["netuid"], report["hotkey"]),
            ).fetchone()
            if pending:
                return False
            return (
                db.execute(
                    """INSERT INTO settlements VALUES (?, ?)
                   ON CONFLICT(challenge_id) DO NOTHING""",
                    (
                        report["challenge"]["challenge_id"],
                        json.dumps(
                            {
                                "status": "awaiting-reconciliation",
                                "proposed_weights": report["proposed_weights"],
                            },
                            allow_nan=False,
                        ),
                    ),
                ).rowcount
                == 1
            )

    def get(self, mode, netuid, challenge_id):
        with self.connect() as db:
            row = db.execute(
                """SELECT r.payload, s.payload FROM rounds r
                   LEFT JOIN settlements s ON s.challenge_id=r.challenge_id
                   WHERE mode=? AND netuid=? AND r.challenge_id=?""",
                (mode, netuid, challenge_id),
            ).fetchone()
        return self._result(*row) if row else None

    def page(self, mode, netuid, limit, offset):
        with self.connect() as db:
            rows = db.execute(
                """SELECT r.payload, s.payload FROM rounds r
                   LEFT JOIN settlements s ON s.challenge_id=r.challenge_id WHERE mode=? AND netuid=?
                   ORDER BY observed_at DESC, block DESC, r.challenge_id LIMIT ? OFFSET ?""",
                (mode, netuid, limit, offset),
            ).fetchall()
        return [self._result(*row) for row in rows]

    @staticmethod
    def _result(payload, submission):
        return {**json.loads(payload), "submission": json.loads(submission) if submission else None}


def summarize_round(report, provenance="recorded", *, detail=False):
    submission = report.get("submission") or {}
    return {
        "challenge_id": report["challenge"]["challenge_id"],
        "provenance": provenance,
        "mode": report["mode"],
        "netuid": report["netuid"],
        "block": report["block"],
        "validator": report["hotkey"],
        "observed_at": report["observed_at"],
        "commitment": report["commitment"],
        "proposed_weights": report["proposed_weights"],
        "submission": {
            key: submission[key]
            for key in (
                "status",
                "extrinsic_id",
                "block_hash",
                "verification",
                "verification_block",
            )
            if key in submission
        }
        or None,
        "ranking": [
            {
                "uid": row["uid"],
                "hotkey": row["hotkey"],
                "strategy": row.get("dispatch", {}).get("strategy"),
                "reward": row["reward"],
                "verified": row.get("report", {}).get("valid", False),
                "violations": row.get("report", {}).get("violations", []),
                "latency_ms": row.get("verified_latency_ms", row.get("latency_ms")),
                "error": row.get("error"),
                "contributions": row.get("contributions"),
                # Legacy captures include a schedule but no signature verdict.
                **(
                    {"response_signature_verified": row["response_signature_verified"]}
                    if detail and isinstance(row.get("response_signature_verified"), bool)
                    else {}
                ),
                **(
                    {
                        "dispatch": row["dispatch"],
                        "report": row["report"],
                        "scores": row["scores"],
                    }
                    if detail and "dispatch" in row
                    else {}
                ),
            }
            for row in sorted(report["ranking"], key=lambda row: (-row["reward"], row["uid"]))
        ],
        **(
            {
                "challenge": report["challenge"],
                "settings": report.get("settings"),
                "reward_weights": report.get("reward_weights"),
            }
            if detail
            else {}
        ),
    }
