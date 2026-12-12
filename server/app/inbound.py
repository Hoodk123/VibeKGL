"""Live bookings: write each tourist's request straight into the host's
Workpeg Bookings table, the moment it is sent.

How the key gets here (docs/permissions.md in the Workpeg SDK):

1. The peg declares one ``inbound`` permission for all of its own tables.
2. An owner or admin presses Allow, in Workpeg's own words.
3. Workpeg POSTs a key to our callback (``/api/v1/workpeg/permissions``),
   signed with the secret Workpeg gave us. We check the signature, confirm
   the key with ``whoami`` and keep it sealed, one per grant.
4. When a tourist books, ``deliver`` adds the row with that key. The peg's
   Bookings page listens with ``on_table_change``, so the host sees it at once.

The key can only ADD rows to the peg's own tables, as the person who allowed
it. If no key works, the booking waits here and the peg's "Collect bookings"
still picks it up, so nothing is lost.
"""
import base64
import hashlib
import hmac
import json
import os
import time

import requests
from cryptography.fernet import Fernet, InvalidToken

from . import security, store

MAX_CALLBACK_BODY = 16 * 1024
SKEW = 300
TIMEOUT = 8


class Refused(Exception):
    """The callback must answer this status; nothing was stored."""

    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status, self.code = status, code


def api_base() -> str:
    return os.environ.get("WORKPEG_API", "https://api.workpeg.com").rstrip("/")


def configured() -> bool:
    return bool(os.environ.get("WORKPEG_PERMISSION_SECRET", ""))


def _fernet() -> Fernet:
    raw = hmac.new(security._secret(), b"inbound-key-seal", hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(raw))


def seal(key: str) -> str:
    return _fernet().encrypt(key.encode()).decode()


def unseal(sealed: str) -> str:
    return _fernet().decrypt(sealed.encode()).decode()


# --------------------------------------------------------------- callback
def check_signature(headers, raw: bytes) -> dict:
    """Steps 1 to 5 of "Receive the key". Returns the parsed body."""
    secret = os.environ.get("WORKPEG_PERMISSION_SECRET", "")
    if not secret:
        raise Refused(503, "not-configured")
    if len(raw) > MAX_CALLBACK_BODY:
        raise Refused(413, "too-large")
    sig = headers.get("x-workpeg-signature", "")
    ts = headers.get("x-workpeg-timestamp", "")
    event = headers.get("x-workpeg-event", "")
    delivery = headers.get("x-workpeg-delivery", "")
    if not (sig and ts.isdigit() and event and delivery):
        raise Refused(401, "headers")
    if abs(time.time() - int(ts)) > SKEW:
        raise Refused(401, "stale")
    want = "v1=" + hmac.new(secret.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, sig):
        raise Refused(401, "signature")
    try:
        body = json.loads(raw)
    except ValueError:
        raise Refused(400, "not-json")
    if not isinstance(body, dict) or body.get("event") != event or body.get("delivery") != delivery:
        raise Refused(401, "mismatch")
    if not store.remember_delivery(delivery, ttl=600):
        raise Refused(409, "replayed")
    return body


def whoami(key: str) -> dict:
    r = requests.get(api_base() + "/v1/inbound/whoami/",
                     headers={"Authorization": "Bearer " + key},
                     allow_redirects=False, timeout=TIMEOUT)
    if r.status_code != 200:
        raise Refused(422, "whoami")
    return r.json()


def bookings_table(tables) -> str:
    """The id of the peg's Bookings table among the tables a key can write."""
    for t in tables or []:
        if (t.get("alias") or "") == "bookings":
            return t.get("id") or ""
    for t in tables or []:
        if (t.get("name") or "").strip().lower() == "bookings":
            return t.get("id") or ""
    return ""


def handle(headers, raw: bytes) -> dict:
    body = check_signature(headers, raw)
    try:
        return _handle(body)
    except Exception:
        # check_signature recorded the delivery id; a failure here (whoami,
        # the database) must not turn Workpeg's retry into "replayed" and lose
        # the key. The sequence check still stops a real duplicate.
        store.forget_delivery(str(body.get("delivery") or ""))
        raise


def _handle(body: dict) -> dict:
    event = body["event"]
    grant = str(body.get("grant") or "")
    if event == "permission.granted":
        key = body.get("key") or ""
        business = str(body.get("business") or "")
        seq = int(body.get("sequence") or 0)
        if not (key and grant and business):
            raise Refused(422, "incomplete")
        # Decide to keep it BEFORE whoami, which tells Workpeg it arrived.
        held = store.inbound_key(grant)
        if held and held["sequence"] >= seq:
            raise Refused(409, "old-sequence")
        who = whoami(key)
        for k in ("business", "table", "grant"):
            if who.get(k) != body.get(k):
                raise Refused(422, "whoami-mismatch")
        tables = who.get("tables") if who.get("scope") == "*" else body.get("tables")
        store.save_inbound_key(grant, business, seal(key), str(body.get("key_id") or ""),
                               bookings_table(tables), seq)
    elif event == "permission.revoked":
        store.drop_inbound_key(grant, str(body.get("key_id") or ""))
    elif event == "permission.changed":
        held = store.inbound_key(grant)
        if held:
            try:
                who = whoami(unseal(held["key_sealed"]))
                store.set_inbound_table(grant, bookings_table(who.get("tables")))
            except (Refused, InvalidToken, requests.RequestException):
                pass   # a hint only; the next booking finds out for itself
    return {"ok": True}


# ---------------------------------------------------------------- deliver
def row_for(bid: str, data: dict) -> dict:
    """The same row the peg's "Collect bookings" writes, so both look alike."""
    contact = " ".join(x for x in [data.get("email", ""), data.get("phone", "")] if x)
    notes = f"web:{bid} Live from the public site. {contact}".strip()
    if data.get("notes"):
        notes = f"{notes}. {data['notes']}"
    if data.get("country"):
        notes = f"{notes}. Country: {data['country']}"
    return {
        "tourist_name": data.get("tourist_name") or "Tourist",
        "experience": data.get("experience") or "",
        "visit_date": f"{data.get('visit_date', '')}T09:00",
        "guests": data.get("guests") or 1,
        "amount": 0,
        "currency": "RWF",
        "status": "reserved",
        "paid": False,
        "refund_due": False,
        "notes": notes[:2000],
    }


def deliver(business: str, bid: str, data: dict) -> bool:
    """Add the booking to the host's Workpeg table. True when it landed."""
    for held in store.inbound_keys_for(business):
        if not held["table_id"]:
            continue
        try:
            key = unseal(held["key_sealed"])
        except InvalidToken:
            store.drop_inbound_key(held["grant_id"], "")
            continue
        try:
            r = requests.post(api_base() + "/v1/inbound/rows/",
                              headers={"Authorization": "Bearer " + key,
                                       "Idempotency-Key": "booking-" + bid.replace("-", ""),
                                       "Content-Type": "application/json"},
                              json={"table": held["table_id"], "data": row_for(bid, data)},
                              allow_redirects=False, timeout=TIMEOUT)
        except requests.RequestException:
            continue
        if r.status_code in (200, 201):
            row = r.json().get("id")
            store.mark_delivered(bid, row if isinstance(row, int) else 0)
            return True
        if r.status_code == 401:
            store.drop_inbound_key(held["grant_id"], "")   # revoked or invalid
    return False


def retry_pending(business: str) -> int:
    """Deliver bookings that waited (no key yet, or Workpeg did not answer)."""
    n = 0
    for b in store.undelivered_for(business):
        if deliver(business, b["id"], b["data"]):
            n += 1
    return n
