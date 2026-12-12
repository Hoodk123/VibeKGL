"""SQLite storage. The server holds only:

* a PUBLIC copy of the places the peg published (what tourists may see), and
* booking requests from tourists, until the peg collects them.

It never reads Workpeg tables: the peg pushes places and pulls bookings.
"""
import json
import os
import sqlite3
import threading
import time
import uuid

_lock = threading.Lock()
_conn = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS places (
    business TEXT NOT NULL,
    place_id TEXT NOT NULL,
    data TEXT NOT NULL,
    updated_at REAL NOT NULL,
    PRIMARY KEY (business, place_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id TEXT PRIMARY KEY,
    business TEXT NOT NULL,
    place_id TEXT NOT NULL,
    data TEXT NOT NULL,
    idempotency_key TEXT UNIQUE,
    created_at REAL NOT NULL,
    leased_until REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS signins (
    binding_digest TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    code_verifier TEXT NOT NULL,
    nonce TEXT NOT NULL,
    expires_at REAL NOT NULL,
    used_at REAL,
    business TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS members (
    business TEXT NOT NULL,
    subject TEXT NOT NULL,
    business_name TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    PRIMARY KEY (business, subject)
);
"""


def db():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(os.environ.get("VIBEKGL_DB", "vibekgl.sqlite3"),
                                check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(SCHEMA)
        # Databases made before sign-ins were bound to a business.
        cols = {r["name"] for r in _conn.execute("PRAGMA table_info(signins)")}
        if "business" not in cols:
            _conn.execute("ALTER TABLE signins ADD COLUMN business TEXT NOT NULL DEFAULT ''")
            _conn.commit()
    return _conn


def reset_for_tests(path=":memory:"):
    global _conn
    _conn = None
    os.environ["VIBEKGL_DB"] = path


# ---------------------------------------------------------------- places
def replace_places(business: str, places: list[dict]) -> int:
    """The peg publishes its full active list; anything missing is removed."""
    now = time.time()
    with _lock:
        c = db()
        c.execute("DELETE FROM places WHERE business = ?", (business,))
        c.executemany(
            "INSERT INTO places (business, place_id, data, updated_at) VALUES (?,?,?,?)",
            [(business, p["id"], json.dumps(p), now) for p in places])
        c.commit()
    return len(places)


def list_places() -> list[dict]:
    rows = db().execute("SELECT business, data FROM places ORDER BY updated_at DESC").fetchall()
    out = []
    for r in rows:
        p = json.loads(r["data"])
        p["business"] = r["business"]
        out.append(p)
    return out


def find_place(place_id: str):
    r = db().execute("SELECT business, data FROM places WHERE place_id = ?", (place_id,)).fetchone()
    if not r:
        return None
    p = json.loads(r["data"])
    p["business"] = r["business"]
    return p


# -------------------------------------------------------------- bookings
def add_booking(business: str, place_id: str, data: dict, idem: str) -> tuple[str, bool]:
    """Returns (booking id, created). A repeated idempotency key returns the first id."""
    with _lock:
        c = db()
        found = c.execute("SELECT id FROM bookings WHERE idempotency_key = ?", (idem,)).fetchone()
        if found:
            return found["id"], False
        bid = str(uuid.uuid4())
        c.execute("INSERT INTO bookings (id, business, place_id, data, idempotency_key, created_at)"
                  " VALUES (?,?,?,?,?,?)",
                  (bid, business, place_id, json.dumps(data), idem, time.time()))
        c.commit()
        return bid, True


def lease_bookings(business: str, seconds: int = 120, limit: int = 50) -> list[dict]:
    """Hand pending bookings to one sync, leased so two syncs never both take them."""
    now = time.time()
    with _lock:
        c = db()
        rows = c.execute("SELECT id, place_id, data, created_at FROM bookings"
                         " WHERE business = ? AND leased_until < ? ORDER BY created_at LIMIT ?",
                         (business, now, limit)).fetchall()
        ids = [r["id"] for r in rows]
        if ids:
            c.executemany("UPDATE bookings SET leased_until = ? WHERE id = ?",
                          [(now + seconds, i) for i in ids])
            c.commit()
    return [{"id": r["id"], "place_id": r["place_id"], "created_at": r["created_at"],
             **json.loads(r["data"])} for r in rows]


def ack_bookings(business: str, ids: list[str]) -> int:
    """The peg wrote these to its Bookings table; forget them here."""
    with _lock:
        c = db()
        cur = c.executemany("DELETE FROM bookings WHERE business = ? AND id = ?",
                            [(business, i) for i in ids])
        c.commit()
        return cur.rowcount


def purge_old(days: int = 14) -> None:
    """Outsiders' data is held only until collected; drop anything stale."""
    with _lock:
        c = db()
        c.execute("DELETE FROM bookings WHERE created_at < ?", (time.time() - days * 86400,))
        c.execute("DELETE FROM signins WHERE expires_at < ?", (time.time(),))
        c.commit()


# --------------------------------------------------------------- sign-in
def park_signin(digest: str, state: str, verifier: str, nonce: str, business: str,
                ttl: int = 600):
    with _lock:
        c = db()
        c.execute("INSERT INTO signins (binding_digest, state, code_verifier, nonce,"
                  " expires_at, used_at, business) VALUES (?,?,?,?,?,NULL,?)",
                  (digest, state, verifier, nonce, time.time() + ttl, business))
        c.commit()


def claim_signin(digest: str):
    """Spend a parked sign-in once. Unknown, used or expired -> None."""
    with _lock:
        c = db()
        cur = c.execute("UPDATE signins SET used_at = ? WHERE binding_digest = ?"
                        " AND used_at IS NULL AND expires_at > ?",
                        (time.time(), digest, time.time()))
        c.commit()
        if cur.rowcount != 1:
            return None
        return c.execute("SELECT * FROM signins WHERE binding_digest = ?", (digest,)).fetchone()


def upsert_member(business: str, subject: str, business_name: str):
    with _lock:
        c = db()
        c.execute("INSERT INTO members VALUES (?,?,?,?) ON CONFLICT(business, subject)"
                  " DO UPDATE SET business_name = excluded.business_name",
                  (business, subject, business_name, time.time()))
        c.commit()


def is_member(business: str, subject: str) -> bool:
    return db().execute("SELECT 1 FROM members WHERE business = ? AND subject = ?",
                        (business, subject)).fetchone() is not None
