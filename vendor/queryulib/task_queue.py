"""Local, durable JSON task handoff; no executor, transport or diagnosis.

Standalone stdlib source. SQLite transactions coordinate local threads/processes.
Use a dedicated database on a local filesystem. Live workers/Futures are not
serialized. Expiry records uncertainty, never automatically retries side effects.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import math
from pathlib import Path
import re
import sqlite3
import time
import uuid


APPLICATION_ID = 0x51554555
SCHEMA_VERSION = 2
MAX_JSON_BYTES = 1 << 20
MAX_BATCH = 64
STATES = ("pending", "leased", "succeeded", "failed", "interrupted", "cancelled")


class LeaseError(RuntimeError):
    """The lease is no longer authoritative."""


def _identity(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,160}", value):
        raise ValueError("invalid task or worker identity")
    return value


def _encoded(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)
    if len(text.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("queue JSON exceeds 1 MiB; store bytes separately")
    return text


def _seconds(value):
    if type(value) not in (float, int) or not math.isfinite(value) or not 0 < value <= 86400:
        raise ValueError("lease_seconds must be in (0, 86400]")
    return value


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside allowed range")
    return value


class TaskQueue:
    """A local queue of JSON descriptors with priority/FIFO and fenced attempts.

    Every operation uses its own short SQLite transaction; it is safe to
    create separate instances for local workers. Larger integer priority wins.
    Same task ID + original payload + priority + prerequisite set is idempotent.
    Prerequisites must already exist and be immutable; only successful ones
    release subsequent tasks. This orders claims, not worker execution.
    One database is one queue. No automatic cleanup, network or task execution.
    """

    def __init__(self, path, *, clock=time.time):
        if str(path) == ":memory:":
            raise ValueError("a durable queue requires a file")
        self.path = Path(path).resolve()
        self.clock = clock
        with self._transaction() as db:
            app = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if app == 0 and version == 0:
                if db.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone():
                    raise ValueError("not an empty queue database")
                db.execute("""CREATE TABLE task (
                    seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL,
                    priority INTEGER NOT NULL, state TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
                    created REAL NOT NULL, updated REAL NOT NULL)""")
                db.execute("""CREATE TABLE attempt (
                    task_id TEXT NOT NULL REFERENCES task(id), number INTEGER NOT NULL,
                    worker TEXT NOT NULL, token TEXT NOT NULL UNIQUE, expires REAL NOT NULL,
                    started REAL NOT NULL, ended REAL, state TEXT NOT NULL, result TEXT,
                    PRIMARY KEY(task_id, number))""")
                db.execute("CREATE INDEX ready ON task(state, priority DESC, seq)")
                db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                self._create_dependencies(db)
                db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            elif (app, version) == (APPLICATION_ID, 1):
                self._migrate_v1(db)
            elif (app, version) != (APPLICATION_ID, SCHEMA_VERSION):
                raise ValueError("not a supported queue database")

    @staticmethod
    def _create_dependencies(db):
        db.execute("""CREATE TABLE task_dependency (
            task_id TEXT NOT NULL REFERENCES task(id),
            prerequisite_id TEXT NOT NULL REFERENCES task(id),
            CHECK(task_id <> prerequisite_id),
            PRIMARY KEY(task_id, prerequisite_id))""")
        # A worker initialized with v1 before the migration can still issue its
        # legacy UPDATE directly. The database must reject that stale claim
        # rather than rely on every caller to have upgraded its SQL filter.
        db.execute("""CREATE TRIGGER enforce_task_prerequisites BEFORE UPDATE OF state ON task
            WHEN OLD.state='pending' AND NEW.state='leased' AND EXISTS (
                SELECT 1 FROM task_dependency d LEFT JOIN task p ON p.id=d.prerequisite_id
                WHERE d.task_id=NEW.id AND p.state IS NOT 'succeeded')
            BEGIN SELECT RAISE(ABORT, 'unsatisfied task prerequisites'); END""")

    @classmethod
    def _migrate_v1(cls, db):
        # Validate the recognized v1 tables before mutating the database.
        expected = {
            "task": ("seq", "id", "payload", "priority", "state", "attempt", "created", "updated"),
            "attempt": ("task_id", "number", "worker", "token", "expires", "started",
                        "ended", "state", "result"),
        }
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if tables != expected.keys() or any(
                tuple(row["name"] for row in db.execute(f"PRAGMA table_info({name})")) != columns
                for name, columns in expected.items()):
            raise ValueError("not a supported version-1 queue database")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("invalid version-1 queue foreign keys")
        cls._create_dependencies(db)
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def _now(self):
        now = self.clock()
        if type(now) not in (float, int) or not math.isfinite(now) or now < 0:
            raise ValueError("invalid queue clock")
        return now

    def enqueue(self, task_id, payload, *, priority=0, depends_on=()):
        task_id = _identity(task_id)
        priority = _integer(priority, -(2**31), 2**31 - 1)
        if not isinstance(payload, dict):
            raise ValueError("task payload must be a JSON object")
        if not isinstance(depends_on, (tuple, list)) or len(depends_on) > MAX_BATCH:
            raise ValueError("depends_on must be a list or tuple of up to 64 existing task IDs")
        dependencies = sorted(_identity(item) for item in depends_on)
        if task_id in dependencies or len(set(dependencies)) != len(dependencies):
            raise ValueError("duplicate or self prerequisite")
        data = _encoded(payload)
        with self._transaction() as db:
            row = db.execute("SELECT payload,priority FROM task WHERE id=?", (task_id,)).fetchone()
            if row is not None:
                if (row["payload"], row["priority"],
                        [r["prerequisite_id"] for r in self._dependency_rows(db, task_id)]) != (data, priority, dependencies):
                    raise ValueError("task ID conflicts with original input")
                return False
            for prerequisite in dependencies:
                if db.execute("SELECT 1 FROM task WHERE id=?", (prerequisite,)).fetchone() is None:
                    raise ValueError("unknown prerequisite task ID")
            now = self._now()
            db.execute("INSERT INTO task(id,payload,priority,state,created,updated) VALUES(?,?,?,'pending',?,?)",
                       (task_id, data, priority, now, now))
            db.executemany("INSERT INTO task_dependency(task_id,prerequisite_id) VALUES(?,?)",
                           [(task_id, prerequisite) for prerequisite in dependencies])
            return True

    def claim(self, worker, *, lease_seconds=300, limit=1):
        """Claim up to limit pending tasks atomically; never claim expired attempts."""
        worker = _identity(worker)
        lease_seconds = _seconds(lease_seconds)
        limit = _integer(limit, 1, MAX_BATCH)
        with self._transaction() as db:
            now = self._now()
            rows = db.execute("""SELECT t.* FROM task t WHERE t.state='pending'
                AND NOT EXISTS (
                    SELECT 1 FROM task_dependency d LEFT JOIN task p ON p.id=d.prerequisite_id
                    WHERE d.task_id=t.id AND p.state IS NOT 'succeeded')
                ORDER BY t.priority DESC,t.seq LIMIT ?""",
                              (limit,)).fetchall()
            claims = []
            for row in rows:
                number = row["attempt"] + 1
                token = uuid.uuid4().hex
                expires = now + lease_seconds
                db.execute("UPDATE task SET state='leased',attempt=?,updated=? WHERE id=?",
                           (number, now, row["id"]))
                db.execute("""INSERT INTO attempt(task_id,number,worker,token,expires,started,state)
                              VALUES(?,?,?,?,?,?,'leased')""",
                           (row["id"], number, worker, token, expires, now))
                claims.append(dict(task_id=row["id"], payload=json.loads(row["payload"]),
                                   priority=row["priority"], attempt=number, token=token,
                                   worker=worker, expires_at=expires))
            return claims

    def _active(self, db, task_id, token, now):
        row = db.execute("""SELECT a.number,a.expires FROM attempt a JOIN task t
                            ON t.id=a.task_id AND t.attempt=a.number
                            WHERE t.id=? AND a.token=? AND t.state='leased'
                            AND a.state='leased'""", (task_id, token)).fetchone()
        if row is None or row["expires"] <= now:
            raise LeaseError("stale, expired or unknown lease")
        return row

    def renew(self, task_id, token, *, lease_seconds=300):
        lease_seconds = _seconds(lease_seconds)
        with self._transaction() as db:
            now = self._now()
            row = self._active(db, task_id, token, now)
            expiry = max(row["expires"], now + lease_seconds)
            db.execute("UPDATE attempt SET expires=? WHERE task_id=? AND number=?",
                       (expiry, task_id, row["number"]))
            return expiry

    def finish(self, task_id, token, *, state, result):
        """Commit a success/failure receipt only under the current live lease."""
        if state not in ("succeeded", "failed"):
            raise ValueError("finish requires succeeded or failed")
        data = _encoded(result)
        with self._transaction() as db:
            now = self._now()
            row = self._active(db, task_id, token, now)
            db.execute("UPDATE attempt SET state=?,result=?,ended=? WHERE task_id=? AND number=?",
                       (state, data, now, task_id, row["number"]))
            db.execute("UPDATE task SET state=?,updated=? WHERE id=?", (state, now, task_id))

    def recover_expired(self, *, limit=MAX_BATCH):
        """Fence expired attempts, marking interrupted, not pending or failed."""
        limit = _integer(limit, 1, MAX_BATCH)
        with self._transaction() as db:
            now = self._now()
            rows = db.execute("""SELECT a.task_id,a.number FROM attempt a JOIN task t
                ON t.id=a.task_id AND t.attempt=a.number
                WHERE t.state='leased' AND a.state='leased' AND a.expires<=?
                ORDER BY a.expires,t.seq LIMIT ?""", (now, limit)).fetchall()
            for row in rows:
                db.execute("UPDATE attempt SET state='interrupted',ended=? WHERE task_id=? AND number=?",
                           (now, row["task_id"], row["number"]))
                db.execute("UPDATE task SET state='interrupted',updated=? WHERE id=?", (now, row["task_id"]))
            return [dict(task_id=r["task_id"], attempt=r["number"]) for r in rows]

    def retry(self, task_id, *, expected_attempt):
        """Explicit caller-authorized replay after inspection; never automatic."""
        _integer(expected_attempt, 1, 2**63 - 1)
        with self._transaction() as db:
            cur = db.execute("""UPDATE task SET state='pending',updated=? WHERE id=?
                              AND attempt=? AND state IN ('failed','interrupted')""",
                             (self._now(), task_id, expected_attempt))
            if cur.rowcount != 1:
                raise LeaseError("task is not retryable at the expected attempt")

    def cancel(self, task_id):
        """Cancel waiting work only; an active worker needs its own stop contract."""
        with self._transaction() as db:
            cur = db.execute("UPDATE task SET state='cancelled',updated=? WHERE id=? AND state='pending'",
                             (self._now(), task_id))
            return cur.rowcount == 1

    @staticmethod
    def _dependency_rows(db, task_id):
        return db.execute("""SELECT d.prerequisite_id,p.state FROM task_dependency d
            LEFT JOIN task p ON p.id=d.prerequisite_id WHERE d.task_id=?
            ORDER BY d.prerequisite_id""", (task_id,)).fetchall()

    def dependencies(self, task_id):
        """Current prerequisite states in ID order; None for an unknown task.

        A prerequisite whose state is not succeeded blocks the pending task.
        This observation neither alters queue state nor exposes lease tokens.
        """
        task_id = _identity(task_id)
        with self._transaction() as db:
            if db.execute("SELECT 1 FROM task WHERE id=?", (task_id,)).fetchone() is None:
                return None
            return [dict(row) for row in self._dependency_rows(db, task_id)]

    def status(self, task_id):
        with self._transaction() as db:
            row = db.execute("SELECT * FROM task WHERE id=?", (task_id,)).fetchone()
            if row is None:
                return None
            item = dict(row)
            item["payload"] = json.loads(item["payload"])
            return item

    def history(self, task_id, *, limit=100):
        """Newest attempt first, without exposing the live lease token."""
        limit = _integer(limit, 1, 1000)
        with self._transaction() as db:
            rows = db.execute("""SELECT number,worker,expires,started,ended,state,result
                              FROM attempt WHERE task_id=? ORDER BY number DESC LIMIT ?""",
                              (task_id, limit)).fetchall()
            return [dict(r) | {"result": json.loads(r["result"]) if r["result"] is not None else None}
                    for r in rows]

    def counts(self):
        with self._transaction() as db:
            return dict.fromkeys(STATES, 0) | dict(db.execute("SELECT state,count(*) FROM task GROUP BY state"))
