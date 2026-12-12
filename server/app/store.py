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
    leased_until {float} NOT NULL DEFAULT 0,
    delivered_at {float},
    delivered_via TEXT NOT NULL DEFAULT '',
    workpeg_row INTEGER NOT NULL DEFAULT 0,
    checked_in_at {float}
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
CREATE TABLE IF NOT EXISTS inbound_keys (
    grant_id TEXT PRIMARY KEY,
    business TEXT NOT NULL,
    key_sealed TEXT NOT NULL,
    key_id TEXT NOT NULL DEFAULT '',
    table_id TEXT NOT NULL DEFAULT '',
    sequence INTEGER NOT NULL,
    updated_at {float} NOT NULL
);
CREATE TABLE IF NOT EXISTS receipts (
    business TEXT NOT NULL,
    number TEXT NOT NULL,
    reference TEXT NOT NULL,
    data TEXT NOT NULL,
    issued_at {float} NOT NULL,
    sent_at {float},
    PRIMARY KEY (business, number),
    UNIQUE (business, reference)
);
CREATE TABLE IF NOT EXISTS reviews (
    booking_id TEXT PRIMARY KEY,
    business TEXT NOT NULL,
    place_id TEXT NOT NULL,
    data TEXT NOT NULL,
    rating INTEGER NOT NULL,
    created_at {float} NOT NULL,
    collected_at {float}
);
CREATE TABLE IF NOT EXISTS deliveries (
    delivery TEXT PRIMARY KEY,
    expires_at {float} NOT NULL
);
"""
TABLES = ("places", "bookings", "signins", "members", "inbound_keys", "deliveries", "receipts", "reviews")
# Columns added after a database was first made: (table, column, sql type).
ADDED = (("signins", "business", "TEXT NOT NULL DEFAULT ''"),
         ("bookings", "delivered_at", "{float}"),
         ("bookings", "delivered_via", "TEXT NOT NULL DEFAULT ''"),
         ("bookings", "workpeg_row", "INTEGER NOT NULL DEFAULT 0"),
         ("bookings", "checked_in_at", "{float}"))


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
        for table, col, typ in ADDED:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} "
                         + typ.format(float="DOUBLE PRECISION"))
        return conn
    conn = sqlite3.connect(os.environ.get("VIBEKGL_DB", "vibekgl.sqlite3"),
                           check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    _kind = "sqlite"
    conn.executescript(SCHEMA.format(float="REAL"))
    # Databases made before these columns existed.
    for table, col, typ in ADDED:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} " + typ.format(float="REAL"))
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
                    " WHERE business = ? AND leased_until < ? AND delivered_at IS NULL"
                    " ORDER BY created_at LIMIT ?",
                    (business, now, limit)).fetchall()
        for r in rows:
            _run("UPDATE bookings SET leased_until = ? WHERE id = ?", (now + seconds, r["id"]))
    return [{"id": r["id"], "place_id": r["place_id"], "created_at": r["created_at"],
             **json.loads(r["data"])} for r in rows]


def ack_bookings(business: str, ids: list[str]) -> int:
    """The peg wrote these to its Bookings table. Kept (until purge_old) only
    so the tourist can still look up that the host has it."""
    done = 0
    now = time.time()
    with _tx():
        for i in ids:
            done += _run("UPDATE bookings SET delivered_at = ?, delivered_via = 'collect'"
                         " WHERE business = ? AND id = ? AND delivered_at IS NULL",
                         (now, business, i)).rowcount
    return done


def mark_delivered(bid: str, workpeg_row: int) -> None:
    _run("UPDATE bookings SET delivered_at = ?, delivered_via = 'live', workpeg_row = ?"
         " WHERE id = ? AND delivered_at IS NULL", (time.time(), workpeg_row, bid))


def undelivered_for(business: str, limit: int = 50) -> list[dict]:
    rows = _run("SELECT id, data FROM bookings WHERE business = ? AND delivered_at IS NULL"
                " AND leased_until < ? ORDER BY created_at LIMIT ?",
                (business, time.time(), limit)).fetchall()
    return [{"id": r["id"], "data": json.loads(r["data"])} for r in rows]


def booking_by_reference(reference: str):
    """A tourist's own booking, by the 8-character reference they were given."""
    ref = reference.lower()
    rows = _run("SELECT id, place_id, data, created_at, delivered_at, delivered_via,"
                " checked_in_at FROM bookings WHERE id LIKE ?", (ref + "%",)).fetchall()
    if len(rows) != 1:
        return None
    r = rows[0]
    return {"id": r["id"], "place_id": r["place_id"], "data": json.loads(r["data"]),
            "created_at": r["created_at"], "delivered_at": r["delivered_at"],
            "delivered_via": r["delivered_via"], "checked_in_at": r["checked_in_at"]}


def business_booking(business: str, reference: str):
    """booking_by_reference, but only for this business's own bookings."""
    b = booking_by_reference(reference)
    if not b:
        return None
    r = _run("SELECT business FROM bookings WHERE id = ?", (b["id"],)).fetchone()
    return b if r and r["business"] == business else None


def restore_booking(business: str, bid: str, place_id: str, data: dict) -> bool:
    """Put back a booking the host's Workpeg table still holds but this store
    no longer does (bookings collected before 12 Dec 2026 were deleted on
    collect). True when the booking is this business's afterwards; False
    when the id belongs to another business."""
    with _lock:
        found = _run("SELECT business FROM bookings WHERE id = ?", (bid,)).fetchone()
        if found:
            return found["business"] == business
        now = time.time()
        _run("INSERT INTO bookings (id, business, place_id, data, idempotency_key,"
             " created_at, delivered_at, delivered_via) VALUES (?,?,?,?,?,?,?,?)",
             (bid, business, place_id, json.dumps(data), f"restore:{bid}", now, now,
              "restore"))
        return True


def check_in(business: str, reference: str):
    """The host says the tourist came. Returns when, or None if not theirs."""
    b = business_booking(business, reference)
    if not b:
        return None
    if b["checked_in_at"]:
        return b["checked_in_at"]
    now = time.time()
    _run("UPDATE bookings SET checked_in_at = ? WHERE id = ? AND checked_in_at IS NULL",
         (now, b["id"]))
    return now


# ---------------------------------------------------------------- reviews
def add_review(booking: dict, business: str, data: dict, rating: int) -> bool:
    """One review per checked-in booking. False when it already has one."""
    with _lock:
        if _run("SELECT 1 FROM reviews WHERE booking_id = ?", (booking["id"],)).fetchone():
            return False
        _run("INSERT INTO reviews (booking_id, business, place_id, data, rating, created_at)"
             " VALUES (?,?,?,?,?,?)",
             (booking["id"], business, booking["place_id"], json.dumps(data), rating,
              time.time()))
        return True


def has_review(booking_id: str) -> bool:
    return _run("SELECT 1 FROM reviews WHERE booking_id = ?", (booking_id,)).fetchone() is not None


def place_ratings() -> dict:
    """place_id -> (average, count), over verified reviews only."""
    rows = _run("SELECT place_id, AVG(rating) AS avg, COUNT(*) AS n FROM reviews"
                " GROUP BY place_id").fetchall()
    return {r["place_id"]: (round(float(r["avg"]), 1), int(r["n"])) for r in rows}


def reviews_to_collect(business: str, limit: int = 100) -> list[dict]:
    rows = _run("SELECT booking_id, place_id, data, rating, created_at FROM reviews"
                " WHERE business = ? AND collected_at IS NULL ORDER BY created_at LIMIT ?",
                (business, limit)).fetchall()
    return [{"id": r["booking_id"], "place_id": r["place_id"], "rating": r["rating"],
             "created_at": r["created_at"], **json.loads(r["data"])} for r in rows]


def ack_reviews(business: str, ids: list[str]) -> int:
    done = 0
    now = time.time()
    with _tx():
        for i in ids:
            done += _run("UPDATE reviews SET collected_at = ? WHERE business = ?"
                         " AND booking_id = ? AND collected_at IS NULL",
                         (now, business, i)).rowcount
    return done


# --------------------------------------------------------------- receipts
def receipt_for(business: str, reference: str):
    r = _run("SELECT number, data, issued_at, sent_at FROM receipts"
             " WHERE business = ? AND reference = ?", (business, reference.upper())).fetchone()
    if not r:
        return None
    return {**json.loads(r["data"]), "number": r["number"], "issued_at": r["issued_at"],
            "sent_at": r["sent_at"]}


def add_receipt(business: str, reference: str, data: dict) -> dict:
    """Numbers the receipt VK-<year>-<00001>, counting per business and year.
    One receipt per booking: asking again returns the first one."""
    with _tx():
        held = receipt_for(business, reference)
        if held:
            return held
        now = time.time()
        prefix = f"VK-{time.strftime('%Y', time.gmtime(now))}-"
        n = _run("SELECT COUNT(*) AS n FROM receipts WHERE business = ? AND number LIKE ?",
                 (business, prefix + "%")).fetchone()["n"]
        number = f"{prefix}{n + 1:05d}"
        _run("INSERT INTO receipts (business, number, reference, data, issued_at, sent_at)"
             " VALUES (?,?,?,?,?,NULL)",
             (business, number, reference.upper(), json.dumps(data), now))
    return {**data, "number": number, "issued_at": now, "sent_at": None}


def mark_receipt_sent(business: str, number: str) -> None:
    _run("UPDATE receipts SET sent_at = ? WHERE business = ? AND number = ?",
         (time.time(), business, number))


# ---------------------------------------------------------- inbound keys
def remember_delivery(delivery: str, ttl: int = 600) -> bool:
    """False when this Workpeg delivery id was seen in the last ttl seconds."""
    now = time.time()
    with _lock:
        _run("DELETE FROM deliveries WHERE expires_at < ?", (now,))
        if _run("SELECT 1 FROM deliveries WHERE delivery = ?", (delivery,)).fetchone():
            return False
        _run("INSERT INTO deliveries (delivery, expires_at) VALUES (?,?)", (delivery, now + ttl))
        return True


def forget_delivery(delivery: str) -> None:
    """Let Workpeg retry a delivery we could not finish handling."""
    with _lock:
        _run("DELETE FROM deliveries WHERE delivery = ?", (delivery,))


def inbound_key(grant: str):
    return _run("SELECT * FROM inbound_keys WHERE grant_id = ?", (grant,)).fetchone()


def inbound_keys_for(business: str) -> list:
    return _run("SELECT * FROM inbound_keys WHERE business = ? ORDER BY updated_at DESC",
                (business,)).fetchall()


def save_inbound_key(grant: str, business: str, sealed: str, key_id: str, table_id: str,
                     sequence: int) -> None:
    _run("INSERT INTO inbound_keys (grant_id, business, key_sealed, key_id, table_id, sequence,"
         " updated_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT (grant_id) DO UPDATE SET"
         " business = excluded.business, key_sealed = excluded.key_sealed,"
         " key_id = excluded.key_id, table_id = excluded.table_id,"
         " sequence = excluded.sequence, updated_at = excluded.updated_at",
         (grant, business, sealed, key_id, table_id, sequence, time.time()))


def set_inbound_table(grant: str, table_id: str) -> None:
    _run("UPDATE inbound_keys SET table_id = ? WHERE grant_id = ?", (table_id, grant))


def drop_inbound_key(grant: str, key_id: str) -> None:
    """Drop the key for this grant (only the named key, when one is named)."""
    if key_id:
        _run("DELETE FROM inbound_keys WHERE grant_id = ? AND key_id = ?", (grant, key_id))
    else:
        _run("DELETE FROM inbound_keys WHERE grant_id = ?", (grant,))


def live_for(business: str) -> bool:
    return _run("SELECT 1 FROM inbound_keys WHERE business = ? AND table_id <> ''",
                (business,)).fetchone() is not None


def purge_old(days: int = 14, kept_days: int = 90) -> None:
    """Outsiders' data is held only as long as needed: a request nobody
    collected for 14 days goes, and one the host has goes after 90 days,
    the window in which a receipt can still be issued for it."""
    now = time.time()
    with _lock:
        _run("DELETE FROM bookings WHERE delivered_at IS NULL AND created_at < ?",
             (now - days * 86400,))
        _run("DELETE FROM bookings WHERE created_at < ?", (now - kept_days * 86400,))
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
