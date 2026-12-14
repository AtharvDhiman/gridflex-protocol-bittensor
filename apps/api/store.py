import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


class Store:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS scenarios (
              id TEXT PRIMARY KEY, owner TEXT NOT NULL, data TEXT NOT NULL, created REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS jobs (
              id TEXT PRIMARY KEY, owner TEXT NOT NULL, kind TEXT NOT NULL, key TEXT,
              data TEXT NOT NULL, status TEXT NOT NULL, result TEXT, lease REAL,
              token TEXT, attempts INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL,
              UNIQUE(owner, kind, key)
            );
            CREATE INDEX IF NOT EXISTS job_queue ON jobs(status, lease, created);
            CREATE INDEX IF NOT EXISTS job_owner_history ON jobs(owner, kind, created DESC, id DESC);
            CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, job TEXT, event TEXT, at REAL);
            """)

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def scenarios(self, owner):
        with self.db() as db:
            rows = db.execute(
                "SELECT * FROM scenarios WHERE owner=? ORDER BY created DESC LIMIT 100", (owner,)
            )
            return [{"id": row["id"], **json.loads(row["data"])} for row in rows]

    def save(self, owner, data):
        key = uuid.uuid4().hex
        with self.db() as db:
            db.execute(
                "INSERT INTO scenarios VALUES (?, ?, ?, ?)", (key, owner, json.dumps(data), time.time())
            )
        return key

    def enqueue(self, owner, kind, data, key):
        payload = json.dumps(data, sort_keys=True)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = (
                db.execute(
                    "SELECT id, data FROM jobs WHERE owner=? AND kind=? AND key=?", (owner, kind, key)
                ).fetchone()
                if key
                else None
            )
            if row:
                if row["data"] != payload:
                    raise ValueError("Idempotency key already used for another payload")
                return row["id"]
            job = uuid.uuid4().hex
            db.execute(
                """INSERT INTO jobs(id,owner,kind,key,data,status,created)
                          VALUES(?,?,?,?,?,'queued',?)""",
                (job, owner, kind, key, payload, time.time()),
            )
            db.execute("INSERT INTO audit(job,event,at) VALUES(?,?,?)", (job, "queued", time.time()))
        return job

    def get(self, owner, job):
        with self.db() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=? AND owner=?", (job, owner)).fetchone()
            if row:
                return self.job_record(row)
        return None

    @staticmethod
    def job_record(row):
        return {
            "id": row["id"],
            "status": row["status"],
            "kind": row["kind"],
            "result": json.loads(row["result"]) if row["result"] else None,
            "attempts": row["attempts"],
            "created_at": row["created"],
        }

    def history(self, owner, kind, limit):
        with self.db() as db:
            rows = db.execute(
                "SELECT * FROM jobs WHERE owner=? AND kind=? ORDER BY created DESC, id DESC LIMIT ?",
                (owner, kind, limit),
            ).fetchall()
        return [self.job_record(row) for row in rows]

    def prune_jobs(self, before):
        with self.db() as db:
            db.execute(
                "DELETE FROM jobs WHERE created<? AND (lease IS NULL OR lease<?)", (before, before)
            )
            db.execute("DELETE FROM audit WHERE at<?", (before,))

    def claim(self, lease=240, job=None):
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "UPDATE jobs SET status='failed', token=NULL WHERE status='running' AND lease<? AND attempts>=3",
                (now,),
            )
            row = db.execute(
                """SELECT * FROM jobs WHERE (? IS NULL OR id=?)
                   AND (status='queued' OR (status='running' AND lease<?))
                   AND attempts<3 ORDER BY created LIMIT 1""",
                (job, job, now),
            ).fetchone()
            if row is None:
                return None
            token = uuid.uuid4().hex
            db.execute(
                "UPDATE jobs SET status='running',lease=?,token=?,attempts=attempts+1 WHERE id=?",
                (now + lease, token, row["id"]),
            )
            db.execute("INSERT INTO audit(job,event,at) VALUES(?,?,?)", (row["id"], "claimed", now))
            return {
                "id": row["id"],
                "token": token,
                "kind": row["kind"],
                "data": json.loads(row["data"]),
            }

    def complete(self, job, token, result, success=True):
        with self.db() as db:
            status = "complete" if success else "failed"
            cursor = db.execute(
                """UPDATE jobs SET status=?,result=?,lease=NULL,token=NULL
                     WHERE id=? AND token=? AND status='running' AND lease>?""",
                (status, json.dumps(result, allow_nan=False), job, token, time.time()),
            )
            if cursor.rowcount:
                db.execute("INSERT INTO audit(job,event,at) VALUES(?,?,?)", (job, status, time.time()))
            return bool(cursor.rowcount)
