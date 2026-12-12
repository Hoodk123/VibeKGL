"""Live bookings: Workpeg sends a key, a tourist books, the row lands in the
host's Workpeg table at once. Workpeg's API is faked; the signature is real."""
import hashlib
import hmac
import json
import time
import uuid

import pytest

from tests.test_api import PEG, PLACE, SITE, c, token  # noqa: F401  (shares the app)
from app import inbound, store

SECRET = "permission-secret-for-tests"
BOOKINGS_TABLE = "0b6f2a44-1c9e-4d7a-8f30-5e2b7c9d1a06"


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


@pytest.fixture
def workpeg(monkeypatch):
    """A fake api.workpeg.com: whoami for the key, and a rows endpoint."""
    monkeypatch.setenv("WORKPEG_PERMISSION_SECRET", SECRET)
    state = {"rows": [], "revoked": set(), "fail": False}

    def get(url, headers=None, **kw):
        key = headers["Authorization"][7:]
        assert url.endswith("/v1/inbound/whoami/")
        if key in state["revoked"]:
            return _Resp(401, {"code": "key_revoked"})
        return _Resp(200, {"key": key[:8], "business": "biz1", "table": None, "grant": "g1",
                           "sequence": 1, "scope": "*",
                           "tables": [{"id": BOOKINGS_TABLE, "alias": None, "name": "Bookings"},
                                      {"id": "t2", "alias": None, "name": "Tourists"}]})

    def post(url, headers=None, json=None, **kw):
        key = headers["Authorization"][7:]
        assert url.endswith("/v1/inbound/rows/")
        if key in state["revoked"]:
            return _Resp(401, {"code": "key_revoked"})
        if state["fail"]:
            return _Resp(503, {"code": "not_now"})
        assert json["table"] == BOOKINGS_TABLE
        assert headers["Idempotency-Key"].startswith("booking-")
        state["rows"].append(json["data"])
        return _Resp(201, {"id": 500 + len(state["rows"]), "business": "biz1",
                           "table": BOOKINGS_TABLE})

    monkeypatch.setattr(inbound.requests, "get", get)
    monkeypatch.setattr(inbound.requests, "post", post)
    return state


def send(event, body, secret=SECRET, ts=None, delivery=None):
    delivery = delivery or str(uuid.uuid4())
    body = {"event": event, "delivery": delivery, **body}
    raw = json.dumps(body).encode()
    ts = str(int(ts or time.time()))
    sig = "v1=" + hmac.new(secret.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return c.post("/api/v1/workpeg/permissions", content=raw, headers={
        "Content-Type": "application/json", "X-Workpeg-Signature": sig,
        "X-Workpeg-Timestamp": ts, "X-Workpeg-Event": event, "X-Workpeg-Delivery": delivery})


GRANT = {"business": "biz1", "grant": "g1", "table": None, "key": "wpin_live_key",
         "key_id": "k1", "kind": "inbound", "scope": {"kind": "inbound", "tables": "*",
                                                     "can": ["add_rows"]}}


def publish():
    h = token()
    assert c.put("/api/v1/peg/places", json={"places": [PLACE]}, headers=h).status_code == 200
    return h


def book(name="Ama"):
    return c.post("/api/v1/public/bookings", headers={**SITE, "Idempotency-Key": uuid.uuid4().hex},
                  json={"place_id": "vibez", "tourist_name": name, "email": "ama@x.io",
                        "visit_date": "2026-12-24", "guests": 3, "notes": "Vegetarian"})


def setup_function():
    for t in ("inbound_keys", "deliveries", "bookings"):
        store._run(f"DELETE FROM {t}")


def test_callback_refuses_bad_signature(workpeg):
    assert send("permission.granted", {**GRANT, "sequence": 1}, secret="wrong").status_code == 401
    assert store.inbound_key("g1") is None


def test_callback_refuses_stale_and_replayed(workpeg):
    assert send("permission.granted", {**GRANT, "sequence": 1},
                ts=time.time() - 900).status_code == 401
    d = str(uuid.uuid4())
    assert send("permission.granted", {**GRANT, "sequence": 1}, delivery=d).status_code == 200
    assert send("permission.granted", {**GRANT, "sequence": 2}, delivery=d).status_code == 409


def test_failed_callback_can_be_retried(workpeg):
    # whoami fails once (revoked-looking key): Workpeg's retry with the same
    # delivery id must be handled, not refused as "replayed".
    d = str(uuid.uuid4())
    workpeg["revoked"].add("wpin_live_key")
    assert send("permission.granted", {**GRANT, "sequence": 1}, delivery=d).status_code == 422
    workpeg["revoked"].clear()
    assert send("permission.granted", {**GRANT, "sequence": 1}, delivery=d).status_code == 200
    assert store.inbound_key("g1") is not None


def test_key_is_sealed_and_old_sequence_refused(workpeg):
    assert send("permission.granted", {**GRANT, "sequence": 2}).status_code == 200
    held = store.inbound_key("g1")
    assert held["table_id"] == BOOKINGS_TABLE
    assert "wpin_live_key" not in held["key_sealed"]
    assert send("permission.granted", {**GRANT, "sequence": 2}).status_code == 409


def test_booking_goes_live(workpeg):
    h = publish()
    assert send("permission.granted", {**GRANT, "sequence": 1}).status_code == 200
    assert c.get("/api/v1/peg/live", headers=h).json() == {"live": True, "waiting": 0}

    r = book()
    assert r.status_code == 202 and r.json()["delivered"] is True
    row = workpeg["rows"][0]
    assert row["tourist_name"] == "Ama" and row["experience"] == "VibeZ Restaurant"
    assert row["visit_date"] == "2026-12-24T09:00" and row["guests"] == 3
    assert row["status"] == "reserved" and "Vegetarian" in row["notes"]

    # Delivered bookings never reach "Collect bookings" a second time.
    assert c.get("/api/v1/peg/bookings", headers=h).json()["bookings"] == []
    # The tourist can see the host has it.
    s = c.get(f"/api/v1/public/bookings/{r.json()['reference']}", headers=SITE).json()
    assert s["with_host"] is True and s["delivered_via"] == "live"


def test_without_key_booking_waits_then_goes_in_when_allowed(workpeg):
    h = publish()
    r = book("Kofi")
    assert r.json()["delivered"] is False
    ref = r.json()["reference"]
    assert c.get(f"/api/v1/public/bookings/{ref}", headers=SITE).json()["with_host"] is False
    # The host allows it: the waiting booking goes in.
    assert send("permission.granted", {**GRANT, "sequence": 1}).status_code == 200
    assert [x["tourist_name"] for x in workpeg["rows"]] == ["Kofi"]
    assert c.get(f"/api/v1/public/bookings/{ref}", headers=SITE).json()["with_host"] is True
    assert c.get("/api/v1/peg/live", headers=h).json()["waiting"] == 0


def test_workpeg_down_falls_back_to_collect(workpeg):
    h = publish()
    send("permission.granted", {**GRANT, "sequence": 1})
    workpeg["fail"] = True
    r = book("Lina")
    assert r.json()["delivered"] is False
    got = c.get("/api/v1/peg/bookings", headers=h).json()["bookings"]
    assert [b["tourist_name"] for b in got] == ["Lina"]
    c.post("/api/v1/peg/bookings/ack", json={"ids": [got[0]["id"]]}, headers=h)
    s = c.get(f"/api/v1/public/bookings/{r.json()['reference']}", headers=SITE).json()
    assert s["with_host"] is True and s["delivered_via"] == "collect"


def test_revoked_key_is_dropped(workpeg):
    publish()
    send("permission.granted", {**GRANT, "sequence": 1})
    assert send("permission.revoked", {**GRANT, "key": None, "sequence": 2,
                                       "reason": "admin"}).status_code == 200
    assert store.inbound_key("g1") is None
    assert book().json()["delivered"] is False


def test_key_refused_by_workpeg_is_dropped(workpeg):
    publish()
    send("permission.granted", {**GRANT, "sequence": 1})
    workpeg["revoked"].add("wpin_live_key")
    assert book().json()["delivered"] is False
    assert store.inbound_key("g1") is None


def test_status_lookup_refuses_junk():
    assert c.get("/api/v1/public/bookings/not-a-ref", headers=SITE).status_code == 404
    assert c.get("/api/v1/public/bookings/ABCDEF12", headers=SITE).status_code == 404
