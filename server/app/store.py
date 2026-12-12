"""Storage. The server holds only:

* a PUBLIC copy of the places the peg published (what tourists may see), and
* booking requests from tourists, until the peg collects them.

It never reads Workpeg tables: the peg pushes places and pulls bookings.

Production uses Postgres (DATABASE_URL, a Render Postgres connection string),
so nothing is lost when the host restarts. Without DATABASE_URL it uses a
local SQLite file (VIBEKGL_DB), for development and the tests.
"""
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager

_lock = threading.RLock()
_conn = None
_kind = ""          # "postgres" or "sqlite", set when connecting
_depth = 0          # open _tx() blocks: never retry a statement inside one

SCHEMA = """
CREATE TABLE IF NOT EXISTS places (
    business TEXT NOT NULL,
    place_id TEXT NOT NULL,
    data TEXT NOT NULL,
    updated_at {float} NOT NULL,
    PRIMARY KEY (business, place_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id TEXT PRIMARY KEY,
    business TEXT NOT NULL,
    place_id TEXT NOT NULL,
    data TEXT NOT NULL,
    idempotency_key TEXT UNIQUE,
    created_at {float} NOT NULL,
    leased_until {float} NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS signins (
    binding_digest TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    code_verifier TEXT NOT NULL,
    nonce TEXT NOT NULL,
    expires_at {float} NOT NULL,
    used_at {float},
    business TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS members (
    business TEXT NOT NULL,
    subject TEXT NOT NULL,
    business_name TEXT NOT NULL DEFAULT '',
    created_at {float} NOT NULL,
    PRIMARY KEY (business, subject)
);
"""
TABLES = ("places", "bookings", "signins", "members")


def _database_url() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def _connect():
    global _kind
    url = _database_url()
    if url:
        import psycopg
        from psycopg.rows import dict_row
        # autocommit: each statement stands alone; multi-statement writes use _tx().
        conn = psycopg.connect(url, autocommit=True, row_factory=dict_row, connect_timeout=10)
        _kind = "postgres"
        # Epoch seconds need double precision: Postgres REAL is only 4 bytes.
        for statement in SCHEMA.format(float="DOUBLE PRECISION").split(";"):
            if statement.strip():
                conn.execute(statement)
        conn.execute("ALTER TABLE signins ADD COLUMN IF NOT EXISTS business TEXT NOT NULL DEFAULT ''")
        return conn
    conn = sqlite3.connect(os.environ.get("VIBEKGL_DB", "vibekgl.sqlite3"),
                           check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    _kind = "sqlite"
    conn.executescript(SCHEMA.format(float="REAL"))
    # Databases made before sign-ins were bound to a business.
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(signins)")}
    if "business" not in cols:
        conn.execute("ALTER TABLE signins ADD COLUMN business TEXT NOT NULL DEFAULT ''")
    return conn


def db():
    """The open connection; a dropped Postgres connection is opened again."""
    global _conn
    with _lock:
        if _conn is not None and _kind == "postgres" and (_conn.closed or _conn.broken):
            _conn = None
        if _conn is None:
            _conn = _connect()
        return _conn


def kind() -> str:
    """"postgres" or "sqlite" once connected, "" before."""
    return _kind


def _sql(sql: str) -> str:
    return sql.replace("?", "%s") if _kind == "postgres" else sql


def _run(sql: str, params=()):
    """Run one statement and return its cursor, opening a connection when needed."""
    with _lock:
        try:
            c = db()
            return c.execute(_sql(sql), params)
        except Exception as exc:
            # One retry when Postgres dropped the connection (restart, idle timeout).
            if _kind == "postgres" and _depth == 0 and _is_disconnect(exc):
                global _conn
                _conn = None
                return db().execute(_sql(sql), params)
            raise


def _is_disconnect(exc: Exception) -> bool:
    import psycopg
    return isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError))


@contextmanager
def _tx():
    """Several statements that must land together."""
    global _depth
    with _lock:
        c = db()
        _depth += 1
        try:
            if _kind == "postgres":
                with c.transaction():
                    yield
            else:
                c.execute("BEGIN")
                try:
                    yield
                except BaseException:
                    c.execute("ROLLBACK")
                    raise
                c.execute("COMMIT")
        finally:
            _depth -= 1


def reset_for_tests(path=":memory:"):
    """A clean store: a fresh SQLite file, or empty tables on a test Postgres."""
    global _conn
    with _lock:
        _conn = None
        os.environ["VIBEKGL_DB"] = path
        if _database_url():
            c = db()
            c.execute("TRUNCATE " + ", ".join(TABLES))


# ---------------------------------------------------------------- places
def replace_places(business: str, places: list[dict]) -> int:
    """The peg publishes its full active list; anything missing is removed."""
    now = time.time()
    with _tx():
        _run("DELETE FROM places WHERE business = ?", (business,))
        for p in places:
            _run("INSERT INTO places (business, place_id, data, updated_at) VALUES (?,?,?,?)",
                 (business, p["id"], json.dumps(p), now))
    return len(places)


def list_places() -> list[dict]:
    rows = _run("SELECT business, data FROM places ORDER BY updated_at DESC").fetchall()
    out = []
    for r in rows:
        p = json.loads(r["data"])
        p["business"] = r["business"]
        out.append(p)
    return out


def find_place(place_id: str):
    r = _run("SELECT business, data FROM places WHERE place_id = ?", (place_id,)).fetchone()
    if not r:
        return None
    p = json.loads(r["data"])
    p["business"] = r["business"]
    return p


# -------------------------------------------------------------- bookings
def add_booking(business: str, place_id: str, data: dict, idem: str) -> tuple[str, bool]:
    """Returns (booking id, created). A repeated idempotency key returns the first id."""
    with _lock:
        found = _run("SELECT id FROM bookings WHERE idempotency_key = ?", (idem,)).fetchone()
        if found:
            return found["id"], False
        bid = str(uuid.uuid4())
        _run("INSERT INTO bookings (id, business, place_id, data, idempotency_key, created_at)"
             " VALUES (?,?,?,?,?,?)",
             (bid, business, place_id, json.dumps(data), idem, time.time()))
        return bid, True


def lease_bookings(business: str, seconds: int = 120, limit: int = 50) -> list[dict]:
    """Hand pending bookings to one sync, leased so two syncs never both take them."""
    now = time.time()
    with _tx():
        rows = _run("SELECT id, place_id, data, created_at FROM bookings"
                    " WHERE business = ? AND leased_until < ? ORDER BY created_at LIMIT ?",
                    (business, now, limit)).fetchall()
        for r in rows:
            _run("UPDATE bookings SET leased_until = ? WHERE id = ?", (now + seconds, r["id"]))
    return [{"id": r["id"], "place_id": r["place_id"], "created_at": r["created_at"],
             **json.loads(r["data"])} for r in rows]


def ack_bookings(business: str, ids: list[str]) -> int:
    """The peg wrote these to its Bookings table; forget them here."""
    removed = 0
    with _tx():
        for i in ids:
            removed += _run("DELETE FROM bookings WHERE business = ? AND id = ?",
                            (business, i)).rowcount
    return removed


def purge_old(days: int = 14) -> None:
    """Outsiders' data is held only until collected; drop anything stale."""
    with _lock:
        _run("DELETE FROM bookings WHERE created_at < ?", (time.time() - days * 86400,))
        _run("DELETE FROM signins WHERE expires_at < ?", (time.time(),))


# --------------------------------------------------------------- sign-in
def park_signin(digest: str, state: str, verifier: str, nonce: str, business: str,
                ttl: int = 600):
    _run("INSERT INTO signins (binding_digest, state, code_verifier, nonce,"
         " expires_at, used_at, business) VALUES (?,?,?,?,?,NULL,?)",
         (digest, state, verifier, nonce, time.time() + ttl, business))


def claim_signin(digest: str):
    """Spend a parked sign-in once. Unknown, used or expired -> None."""
    with _lock:
        now = time.time()
        cur = _run("UPDATE signins SET used_at = ? WHERE binding_digest = ?"
                   " AND used_at IS NULL AND expires_at > ?", (now, digest, now))
        if cur.rowcount != 1:
            return None
        return _run("SELECT * FROM signins WHERE binding_digest = ?", (digest,)).fetchone()


def upsert_member(business: str, subject: str, business_name: str):
    _run("INSERT INTO members (business, subject, business_name, created_at) VALUES (?,?,?,?)"
         " ON CONFLICT (business, subject) DO UPDATE SET business_name = excluded.business_name",
         (business, subject, business_name, time.time()))


def is_member(business: str, subject: str) -> bool:
    return _run("SELECT 1 FROM members WHERE business = ? AND subject = ?",
                (business, subject)).fetchone() is not None
