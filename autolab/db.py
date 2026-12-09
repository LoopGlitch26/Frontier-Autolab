"""The daemon's one SQLite database, and its event bus.

Timelines are append-only. Every create and every message carries a key, so a retried request joins
the first one instead of starting a second lab or delivering a prompt twice.
"""

import contextlib
import hashlib
import json
import sqlite3
import threading
import time
import uuid

SCHEMA = """
CREATE TABLE IF NOT EXISTS labs (
  id TEXT PRIMARY KEY, goal TEXT NOT NULL, world TEXT NOT NULL, status TEXT NOT NULL, provider TEXT NOT NULL,
  model TEXT, independence TEXT NOT NULL, spend_cap REAL NOT NULL, spent REAL NOT NULL DEFAULT 0,
  cycles_total INTEGER NOT NULL, cycle INTEGER NOT NULL DEFAULT 0, playbook TEXT NOT NULL DEFAULT '',
  company_state TEXT NOT NULL DEFAULT '', target TEXT NOT NULL DEFAULT 'mvp', title TEXT, contract TEXT,
  build TEXT, review TEXT, compute TEXT NOT NULL DEFAULT 'local', created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS cycles (
  id TEXT PRIMARY KEY, lab_id TEXT NOT NULL, k INTEGER NOT NULL, label TEXT NOT NULL, mode TEXT NOT NULL,
  status TEXT NOT NULL, step TEXT, briefing TEXT, decision TEXT, critique TEXT, scores TEXT, reveal TEXT,
  created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS agents (
  id TEXT PRIMARY KEY, lab_id TEXT NOT NULL, role TEXT NOT NULL, name TEXT NOT NULL, title TEXT NOT NULL,
  department TEXT NOT NULL, job TEXT NOT NULL, state TEXT NOT NULL, task_id TEXT,
  turns INTEGER NOT NULL DEFAULT 0, model TEXT, skills TEXT, spent REAL NOT NULL DEFAULT 0,
  created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS timeline (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, lab_id TEXT NOT NULL, agent_id TEXT NOT NULL, cycle INTEGER,
  kind TEXT NOT NULL, body TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, lab_id TEXT NOT NULL, cycle INTEGER NOT NULL, proposer TEXT NOT NULL, title TEXT NOT NULL,
  objective TEXT NOT NULL, test_plan TEXT, status TEXT NOT NULL, metric_claim TEXT, summary TEXT, agent_id TEXT,
  kind TEXT NOT NULL DEFAULT 'proposal', label TEXT, parent TEXT, params TEXT, score REAL, check_note TEXT,
  judge TEXT,
  created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sources (
  id TEXT PRIMARY KEY, lab_id TEXT NOT NULL, url TEXT NOT NULL, title TEXT, path TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS claims (
  id TEXT PRIMARY KEY, lab_id TEXT NOT NULL, cycle INTEGER, task_id TEXT, agent_id TEXT, type TEXT NOT NULL,
  content TEXT NOT NULL, value REAL, basis TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'verified', note TEXT,
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, lab_id TEXT NOT NULL, agent_id TEXT NOT NULL, kind TEXT NOT NULL, question TEXT NOT NULL,
  options TEXT NOT NULL, status TEXT NOT NULL, answer TEXT, created REAL NOT NULL, resolved REAL);
CREATE TABLE IF NOT EXISTS inbox (
  id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, text TEXT NOT NULL, delivered INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS journal (key TEXT PRIMARY KEY, entity_id TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT, lab_id TEXT NOT NULL, agent_id TEXT NOT NULL, start REAL NOT NULL,
  end REAL NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS record (
  lab_id TEXT NOT NULL, seq INTEGER NOT NULL, run TEXT NOT NULL, key TEXT NOT NULL, kind TEXT NOT NULL,
  data TEXT NOT NULL, cost REAL NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL, created REAL NOT NULL,
  PRIMARY KEY (lab_id, seq));
CREATE INDEX IF NOT EXISTS record_by_key ON record (lab_id, run, key);
"""
# columns added after the first release; a database made before them gains them on open
ADDED = [("labs", "target", "TEXT NOT NULL DEFAULT 'mvp'"), ("labs", "title", "TEXT"), ("labs", "contract", "TEXT"),
         ("labs", "build", "TEXT"), ("labs", "review", "TEXT"), ("labs", "compute", "TEXT NOT NULL DEFAULT 'local'"), ("agents", "model", "TEXT"), ("agents", "skills", "TEXT"),
         ("agents", "spent", "REAL NOT NULL DEFAULT 0"), ("tasks", "kind", "TEXT NOT NULL DEFAULT 'proposal'"),
         ("tasks", "label", "TEXT"), ("tasks", "parent", "TEXT"), ("tasks", "params", "TEXT"), ("tasks", "score", "REAL"),
         ("tasks", "check_note", "TEXT"), ("tasks", "judge", "TEXT"), ("claims", "status", "TEXT NOT NULL DEFAULT 'verified'"),
         ("claims", "note", "TEXT"), ("tasks", "facts", "TEXT"), ("labs", "tests", "TEXT"),
         ("labs", "sim", "TEXT"), ("labs", "ops", "TEXT"), ("labs", "run", "TEXT"), ("labs", "resume", "TEXT"),
         ("tasks", "notes", "TEXT"), ("cycles", "fixed_briefing", "TEXT")]
JSON_FIELDS = {"body", "basis", "options", "decision", "critique", "scores", "contract", "build", "skills", "params",
               "judge", "review", "facts", "tests", "sim", "ops", "resume", "data"}
# JSON_FIELDS are decoded by column name in every table, so a name here must be a JSON column wherever it appears
# (12-06: a labs.job column made every agent's plain-text job fail to read in a database made before it)
UPDATED = ("labs", "agents", "tasks", "cycles")


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class DB:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        for table, column, decl in ADDED:
            if column not in {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")

    @staticmethod
    def _out(row):
        if row is None:
            return None
        d = dict(row)
        for k in JSON_FIELDS & d.keys():
            if d[k] is not None:
                d[k] = json.loads(d[k])
        return d

    def one(self, sql, *args):
        with self.lock:
            return self._out(self.conn.execute(sql, args).fetchone())

    def all(self, sql, *args):
        with self.lock:
            return [self._out(r) for r in self.conn.execute(sql, args).fetchall()]

    def insert(self, table, **row):
        now = time.time()
        row.setdefault("created", now)
        if table in UPDATED:
            row.setdefault("updated", now)
        row = {k: (json.dumps(v) if k in JSON_FIELDS and v is not None else v) for k, v in row.items()}
        cols = ", ".join(row)
        with self.lock:
            cur = self.conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(row))})",
                                    tuple(row.values()))
            return cur.lastrowid

    def update(self, table, row_id, **fields):
        if table in UPDATED:
            fields["updated"] = time.time()
        fields = {k: (json.dumps(v) if k in JSON_FIELDS and v is not None else v) for k, v in fields.items()}
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self.lock:
            self.conn.execute(f"UPDATE {table} SET {sets} WHERE id = ?", (*fields.values(), row_id))

    def execute(self, sql, *args):
        with self.lock:
            self.conn.execute(sql, args)

    @contextlib.contextmanager
    def transaction(self):
        """Everything written inside lands together or not at all."""
        with self.lock:
            self.conn.execute("BEGIN")
            try:
                yield
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            self.conn.execute("COMMIT")

    def journal(self, key, make):
        """Run make() once per key and return its entity id; a repeat of the key returns the first id."""
        with self.lock:
            hit = self.one("SELECT entity_id FROM journal WHERE key = ?", key)
            if hit:
                return hit["entity_id"], False
            entity_id = make()
            self.insert("journal", key=key, entity_id=entity_id)
            return entity_id, True

    # ---------- the record: a lab's append-only log, written only by the engine (docs/architecture/record.md) ----------
    @staticmethod
    def _entry_hash(prev, entry):
        body = json.dumps({k: entry[k] for k in ("seq", "run", "key", "kind", "data", "cost")}, sort_keys=True,
                          separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256((prev + body).encode("utf-8")).hexdigest()

    def append(self, lab_id, run, key, kind, data, cost=0.0):
        """Adds an entry after the lab's last one; each entry's hash covers the one before, so a changed or missing
        entry shows (check_record)."""
        data = json.loads(json.dumps(data))  # hashed as it will read back (keys become strings)
        with self.lock:
            last = self.one("SELECT seq, hash FROM record WHERE lab_id = ? ORDER BY seq DESC LIMIT 1", lab_id)
            entry = {"seq": last["seq"] + 1 if last else 0, "run": run, "key": key, "kind": kind, "data": data,
                     "cost": float(cost)}
            prev = last["hash"] if last else ""
            entry.update(prev=prev, hash=self._entry_hash(prev, entry))
            self.insert("record", lab_id=lab_id, **entry)
            return entry

    def recorded(self, lab_id, run, key):
        return self.one("SELECT * FROM record WHERE lab_id = ? AND run = ? AND key = ?", lab_id, run, key)

    def check_record(self, lab_id):
        """The first entry whose chain is broken, or None when every entry is as it was written."""
        prev = ""
        for i, entry in enumerate(self.all("SELECT * FROM record WHERE lab_id = ? ORDER BY seq", lab_id)):
            if entry["seq"] != i or entry["prev"] != prev or entry["hash"] != self._entry_hash(prev, entry):
                return i
            prev = entry["hash"]
        return None


class Bus:
    """In-memory event stream for clients; the database stays the source of truth."""

    def __init__(self, keep=2000):
        self.cond = threading.Condition()
        self.events = []
        self.seq = 0
        self.keep = keep

    def publish(self, kind, **data):
        with self.cond:
            self.seq += 1
            self.events.append({"seq": self.seq, "kind": kind, **data})
            del self.events[:-self.keep]
            self.cond.notify_all()

    def since(self, seq, timeout):
        with self.cond:
            if not self.events or self.events[-1]["seq"] <= seq:
                self.cond.wait(timeout)
            return [e for e in self.events if e["seq"] > seq]
