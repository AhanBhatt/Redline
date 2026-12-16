"""SQLite journal. All state transitions which depend on a read hold a write lock."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4


def uid():
    return str(uuid4())


def now():
    return datetime.now(UTC).isoformat()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Conflict(Exception):
    pass


def one(db, sql, *params):
    row = db.execute(sql, params).fetchone()
    if row is None:
        raise LookupError("Record not found")
    return dict(row)


class Store:
    CASE_COLUMNS = "id, project, revision, source_hash, original, revised, note, created_utc, state"

    def __init__(self, root):
        self.root = Path(root)
        self.blobs = self.root / "blobs"
        self.blobs.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS cases(
              id TEXT PRIMARY KEY, project TEXT, revision TEXT, source_hash TEXT,
              original TEXT, revised TEXT, note TEXT, created_utc TEXT, state TEXT,
              UNIQUE(project,revision));
            CREATE TABLE IF NOT EXISTS runs(
              id TEXT PRIMARY KEY, case_id TEXT REFERENCES cases, config_hash TEXT,
              config TEXT, state TEXT, created_utc TEXT, elapsed_ms INTEGER, result TEXT);
            CREATE TABLE IF NOT EXISTS reviews(
              id TEXT PRIMARY KEY, run_id TEXT REFERENCES runs, actor TEXT, action TEXT,
              reason TEXT, draft TEXT, created_utc TEXT);
            CREATE TABLE IF NOT EXISTS outbox(
              idempotency_key TEXT PRIMARY KEY, review_id TEXT UNIQUE REFERENCES reviews,
              payload TEXT, attempts INTEGER DEFAULT 0, status TEXT, due REAL);
            CREATE TABLE IF NOT EXISTS inbox(
              idempotency_key TEXT PRIMARY KEY, receipt TEXT, payload TEXT, created_utc TEXT);
            CREATE TABLE IF NOT EXISTS audit(
              run_id TEXT REFERENCES runs, event TEXT, created_utc TEXT);
            CREATE INDEX IF NOT EXISTS history ON runs(case_id);
            """)
        self._allow_identical_reissues()

    def _allow_identical_reissues(self):
        # Existing journals had a UNIQUE(project, source_hash) constraint.
        # Retain rowids (history order), content hashes and all dependent records.
        with self.db() as db:
            db.execute("PRAGMA foreign_keys=OFF")
            db.execute("BEGIN IMMEDIATE")
            unique_keys = {
                tuple(
                    column["name"]
                    for column in db.execute("SELECT * FROM pragma_index_info(?)", (index["name"],))
                )
                for index in db.execute("PRAGMA index_list(cases)").fetchall()
                if index["unique"]
            }
            if ("project", "source_hash") not in unique_keys:
                return
            db.execute("""
                CREATE TABLE cases_reissue (
                    id TEXT PRIMARY KEY, project TEXT, revision TEXT, source_hash TEXT,
                    original TEXT, revised TEXT, note TEXT, created_utc TEXT, state TEXT,
                    UNIQUE(project,revision))
                """)
            columns = self.CASE_COLUMNS
            db.execute(
                f"INSERT INTO cases_reissue(rowid, {columns}) SELECT rowid, {columns} FROM cases"
            )
            db.execute("DROP TABLE cases")
            db.execute("ALTER TABLE cases_reissue RENAME TO cases")
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise sqlite3.IntegrityError("Journal migration failed its foreign key check")

    @contextmanager
    def db(self, write=False):
        db = sqlite3.connect(self.root / "journal.sqlite", timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def ingest(self, project, revision, note, original, revised):
        a, b = sha(original), sha(revised)
        key = sha((a + b + note).encode())
        with self.db(True) as db:
            found = db.execute(
                "SELECT * FROM cases WHERE project=? AND revision=?", (project, revision)
            ).fetchone()
            if found:
                if found["source_hash"] == key:
                    return dict(found)
                raise Conflict("Revision already exists. Choose a new revision identifier.")
            for digest, data in ((a, original), (b, revised)):
                dst = self.blobs / digest
                if not dst.exists() or sha(dst.read_bytes()) != digest:
                    with NamedTemporaryFile(dir=self.blobs, delete=False) as f:
                        f.write(data)
                    Path(f.name).replace(dst)
            db.execute("UPDATE cases SET state='superseded' WHERE project=?", (project,))
            cid = uid()
            db.execute(
                "INSERT INTO cases VALUES(?,?,?,?,?,?,?,?, 'current')",
                (cid, project, revision, key, a, b, note, now()),
            )
            return one(db, "SELECT * FROM cases WHERE id=?", cid)

    def history(self):
        with self.db() as db:
            return [
                dict(row)
                for row in db.execute("""
                SELECT c.*, r.id run_id, r.state run_state, json_extract(r.result,'$.decision') decision,
                (SELECT action FROM reviews WHERE run_id=r.id ORDER BY rowid DESC LIMIT 1) action
                FROM cases c LEFT JOIN runs r ON r.rowid=(
                    SELECT max(rowid) FROM runs WHERE case_id=c.id)
                ORDER BY c.rowid DESC""")
            ]

    def recover(self):
        with self.db(True) as db:
            for r in db.execute(
                "SELECT id FROM runs WHERE state IN ('queued','running')"
            ).fetchall():
                self.event(db, r["id"], "Interrupted by restart")
            db.execute("UPDATE runs SET state='interrupted' WHERE state IN ('queued','running')")

    @staticmethod
    def event(db, rid, event):
        db.execute("INSERT INTO audit VALUES(?,?,?)", (rid, event, now()))

    def schedule(self, cid, config, retry=False):
        s = json.dumps(config, sort_keys=True)
        with self.db(True) as db:
            case = one(db, "SELECT * FROM cases WHERE id=?", cid)
            key = sha((case["source_hash"] + s).encode())
            last = db.execute(
                "SELECT id,state,config_hash FROM runs WHERE case_id=? ORDER BY rowid DESC LIMIT 1",
                (cid,),
            ).fetchone()
            if (
                last
                and last["config_hash"] == key
                and (
                    last["state"] in ("running", "queued")
                    # Live model tags are mutable. Reopen a saved run explicitly for replay.
                    or (not retry and not config.get("server_hash") and last["state"] == "done")
                )
            ):
                return last["id"]
            if db.execute("SELECT count(*) FROM runs WHERE state='queued'").fetchone()[0] >= 5:
                raise OverflowError("Queue is full. Retry after another analysis finishes.")
            rid = uid()
            db.execute(
                "INSERT INTO runs VALUES(?,?,?,?,'queued',?,NULL,NULL)", (rid, cid, key, s, now())
            )
            self.event(db, rid, "Queued")
            return rid

    def transition(self, rid, src, dest, result=None, ms=0):
        with self.db(True) as db:
            changed = db.execute(
                "UPDATE runs SET state=?, result=?, elapsed_ms=? WHERE id=? AND state=?",
                (dest, json.dumps(result, allow_nan=False), ms, rid, src),
            ).rowcount
            if changed:
                self.event(db, rid, dest.capitalize())
            return bool(changed)

    def run(self, rid):
        with self.db() as db:
            row = one(db, "SELECT * FROM runs WHERE id=?", rid)
            row["case"] = one(db, "SELECT * FROM cases WHERE id=?", row["case_id"])
            row["latest"] = (
                one(
                    db,
                    "SELECT id FROM runs WHERE case_id=? ORDER BY rowid DESC LIMIT 1",
                    row["case_id"],
                )["id"]
                == rid
            )
            row["config"] = json.loads(row["config"])
            row["result"] = json.loads(row["result"] or "null")
            row["reviews"] = [
                dict(r)
                for r in db.execute(
                    """SELECT reviews.*,status,attempts,idempotency_key
                FROM reviews JOIN outbox ON reviews.id=outbox.review_id WHERE run_id=? ORDER BY reviews.rowid""",
                    (rid,),
                )
            ]
            row["audit"] = [
                dict(r)
                for r in db.execute("SELECT * FROM audit WHERE run_id=? ORDER BY rowid", (rid,))
            ]
            return row

    def review(self, rid, revision, actor, action, reason, draft, previous):
        with self.db(True) as db:
            run = one(db, "SELECT * FROM runs WHERE id=?", rid)
            case = one(db, "SELECT * FROM cases WHERE id=?", run["case_id"])
            last = one(
                db, "SELECT id FROM runs WHERE case_id=? ORDER BY rowid DESC LIMIT 1", case["id"]
            )
            token = db.execute(
                "SELECT id FROM reviews WHERE run_id=? ORDER BY rowid DESC LIMIT 1", (rid,)
            ).fetchone()
            if (
                case["state"] != "current"
                or case["revision"] != revision
                or last["id"] != rid
                or (token and token["id"]) != previous
            ):
                raise Conflict("Stale review. Open the latest run and check its evidence.")
            if run["state"] != "done" or (
                action == "approve" and json.loads(run["result"])["decision"] != "PASS"
            ):
                raise Conflict("Only a completed PASS recommendation can be approved.")
            review_id, key = uid(), uid()
            db.execute(
                "INSERT INTO reviews VALUES(?,?,?,?,?,?,?)",
                (review_id, rid, actor, action, reason, draft, now()),
            )
            payload = {
                "project": case["project"],
                "revision": revision,
                "run_id": rid,
                "actor": actor,
                "action": action,
                "reason": reason,
                "draft": draft,
            }
            db.execute(
                "INSERT INTO outbox VALUES(?,?,?,0,'pending',0)",
                (key, review_id, json.dumps(payload)),
            )
            self.event(db, rid, f"{actor} · {action}")
            return key
