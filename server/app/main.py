"""VibeKGL API: the bridge between the Workpeg peg (hosts) and the public site (tourists).

Private routes  /api/v1/auth/*, /api/v1/peg/*   - called by the peg, Bearer token, peg origins only.
Public routes   /api/v1/public/*                - called by the tourist site, site origins only.
Workpeg route   /api/v1/workpeg/permissions     - Workpeg's signed, server-to-server callback.

The server never reads Workpeg tables. The peg PUSHES a public copy of places.
Bookings go LIVE into the host's Workpeg Bookings table with the inbound key
the host allowed (see inbound.py); when no key works, they wait here and the
peg PULLS them with "Collect bookings", then acknowledges them.
"""
import json
import os
import re
from typing import Optional
from urllib.parse import urlparse

from fastapi import BackgroundTasks, FastAPI, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import inbound, receipts, security, store

app = FastAPI(title="VibeKGL API", docs_url=None, redoc_url=None)

# Stored inside each place's JSON, so there is no DB enum or CHECK to migrate:
# adding a name here keeps every existing place valid. "Food" covers
# restaurants and cafés too; it keeps its name so published places still match.
CATEGORIES = {"Food", "Artisan", "Culture", "Nature", "Guide", "Supermarket", "Market"}
MAX_BODY = 256 * 1024


def _origins(name: str) -> set[str]:
    out = set()
    for o in os.environ.get(name, "").split(","):
        o = o.strip().rstrip("/")
        if not o:
            continue
        u = urlparse(o)
        loopback = u.hostname in ("localhost", "127.0.0.1")
        if "*" in o or u.path or (u.scheme != "https" and not loopback):
            raise RuntimeError(f"{name}: exact https origins only, got {o!r}")
        out.add(o)
    return out


PEG_ORIGINS = _origins("VIBEKGL_PEG_ORIGINS")
SITE_ORIGINS = _origins("VIBEKGL_SITE_ORIGINS")


def problem(status: int, code: str, title: str) -> JSONResponse:
    """Every error is an RFC 9457 problem document."""
    return JSONResponse({"type": f"about:blank#{code}", "title": title, "status": status, "code": code},
                        status_code=status, media_type="application/problem+json")


@app.middleware("http")
async def cors_and_limits(request: Request, call_next):
    path = request.url.path
    origin = request.headers.get("origin", "")
    private = path.startswith("/api/v1/auth/") or path.startswith("/api/v1/peg/")
    public = path.startswith("/api/v1/public/")
    allowed = (private and origin in PEG_ORIGINS) or (public and origin in SITE_ORIGINS)

    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return problem(413, "too-large", "Request body is too large.")

    if request.method == "OPTIONS" and (private or public):
        if not allowed:
            return Response(status_code=403)
        resp = Response(status_code=204)
    else:
        resp = await call_next(request)

    if allowed:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Vary"] = "Origin"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "authorization, content-type, idempotency-key"
        if private:
            # The SDK's http.* sends credentials with auth=; safe because we set and read no cookies.
            resp.headers["Access-Control-Allow-Credentials"] = "true"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def _peg(authorization: Optional[str]):
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return security.read_token(authorization[7:])


# ================================================================ sign-in
class FinishBody(BaseModel):
    code: str = Field(max_length=2048)
    state: str = Field(max_length=2048)
    binding: str = Field(max_length=256)


class DevBody(BaseModel):
    code: str = Field(max_length=256)
    business: str = Field(max_length=64)


class StartBody(BaseModel):
    business: str = Field(min_length=1, max_length=64)


@app.get("/api/v1/auth/methods")
def auth_methods():
    """Which sign-ins this server accepts, so the peg offers only those.
    Also a cheap call the peg makes first, to wake a sleeping host."""
    return {"workpeg": security.workpeg_configured(), "dev": security.dev_enabled()}


@app.post("/api/v1/auth/start")
def auth_start(body: StartBody, request: Request):
    if not security.allow(f"start:{_client_ip(request)}", 120):
        return problem(429, "slow-down", "Too many sign-in attempts.")
    if not SAFE_ID.match(body.business):
        return problem(422, "bad-business", "That business id is not valid.")
    try:
        return security.signin_start(body.business)
    except security.NotConfigured:
        return problem(503, "sign-in-not-configured",
                       "Sign in with Workpeg is not set up on the public site yet.")
    except security.WorkpegRefused:
        return problem(502, "workpeg-refused",
                       "Workpeg did not accept the sign-in. Is the VibeKGL client registered?")
    except Exception:
        return problem(401, "sign-in-invalid", "Sign-in could not start.")


@app.post("/api/v1/auth/finish")
def auth_finish(body: FinishBody, request: Request):
    if not security.allow(f"finish:{_client_ip(request)}", 120):
        return problem(429, "slow-down", "Too many sign-in attempts.")
    try:
        return security.signin_finish(body.code, body.state, body.binding)
    except Exception:
        return problem(401, "sign-in-invalid", "Sign-in failed.")


@app.post("/api/v1/auth/dev-sign-in")
def auth_dev(body: DevBody, request: Request):
    # X-Forwarded-For can be forged, so the per-IP limit alone does not stop
    # guessing the dev code from many fake IPs: cap attempts across all IPs too.
    if not security.allow(f"dev:{_client_ip(request)}", 10) or not security.allow("dev:all", 30):
        return problem(429, "slow-down", "Too many sign-in attempts.")
    try:
        if not SAFE_ID.match(body.business):
            raise PermissionError("bad business id")
        return security.dev_signin(body.code, body.business)
    except Exception:
        return problem(401, "sign-in-invalid", "Sign-in failed.")


@app.get("/api/v1/auth/callback", response_class=HTMLResponse)
def auth_callback():
    # Must exist to match the registered redirect URI; reads nothing from the request.
    return "<!doctype html><title>VibeKGL</title><p>You can close this window.</p>"


# ============================================================ peg routes
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MOMO = re.compile(r"^\d{4,10}$")
PHONE = re.compile(r"^\+?\d{7,15}$")


class PlaceIn(BaseModel):
    id: str = Field(max_length=64)
    name: str = Field(min_length=1, max_length=120)
    tagline: str = Field("", max_length=200)
    description: str = Field("", max_length=2000)
    category: str = Field(max_length=20)
    neighborhood: str = Field("", max_length=80)
    latitude: float = Field(ge=-3.0, le=-1.0)     # Rwanda's band, roughly
    longitude: float = Field(ge=28.8, le=31.0)
    meeting_point: str = Field("", max_length=160)
    languages: str = Field("", max_length=120)
    momo_pay_code: str = Field("", max_length=20)
    phone: str = Field("", max_length=20)
    photos: list[str] = Field(default_factory=list, max_length=3)
    rating: Optional[float] = Field(None, ge=0, le=5)


class PlacesBody(BaseModel):
    places: list[PlaceIn] = Field(max_length=500)


@app.put("/api/v1/peg/places")
def publish_places(body: PlacesBody, authorization: Optional[str] = Header(None)):
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    clean = []
    for p in body.places:
        if not SAFE_ID.match(p.id) or p.category not in CATEGORIES:
            return problem(422, "bad-place", f"Place {p.id!r} has a bad id or category.")
        photos = [u for u in p.photos if urlparse(u).scheme == "https"]
        # A MoMo Pay merchant code is digits only; anything else is dropped,
        # never shown to tourists as a code to dial.
        momo = p.momo_pay_code.strip()
        momo = momo if MOMO.match(momo) else ""
        # A public phone is + and 7 to 15 digits (spaces dropped), or nothing.
        phone = "".join(p.phone.split())
        phone = phone if PHONE.match(phone) else ""
        clean.append({**p.model_dump(), "photos": photos, "momo_pay_code": momo,
                      "phone": phone})
    n = store.replace_places(who[0], clean)
    return {"published": n}


@app.get("/api/v1/peg/bookings")
def collect_bookings(authorization: Optional[str] = Header(None)):
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    store.purge_old()
    return {"bookings": store.lease_bookings(who[0])}


class AckBody(BaseModel):
    ids: list[str] = Field(max_length=200)


@app.post("/api/v1/peg/bookings/ack")
def ack_bookings(body: AckBody, authorization: Optional[str] = Header(None)):
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    return {"acknowledged": store.ack_bookings(who[0], body.ids)}


@app.get("/api/v1/peg/live")
def live_status(authorization: Optional[str] = Header(None)):
    """Whether this business's bookings arrive live, and how many still wait."""
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    return {"live": store.live_for(who[0]), "waiting": len(store.undelivered_for(who[0]))}


class ReceiptIn(BaseModel):
    reference: str = Field(pattern=r"^[A-Fa-f0-9]{8}$")
    service: str = Field(min_length=1, max_length=120)
    quantity: int = Field(1, ge=1, le=100)
    unit_price: int = Field(ge=0, le=100_000_000)      # whole RWF
    paid_via: str = Field(pattern=r"^(cash|momo|card)$")
    business_name: str = Field("", max_length=80)
    tin: str = Field("", pattern=r"^(\d{9})?$")       # Rwanda TINs are 9 digits
    resend: bool = False


@app.post("/api/v1/peg/receipts")
def issue_receipt(body: ReceiptIn, request: Request, authorization: Optional[str] = Header(None)):
    """Issue the receipt for a served booking and email it to the tourist."""
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    if not security.allow(f"receipt:{who[0]}", 30):
        return problem(429, "slow-down", "Too many receipts at once. Try again in a minute.")
    booking = store.business_booking(who[0], body.reference)
    if not booking:
        return problem(404, "no-such-booking",
                       "No booking from the public site has that reference here, "
                       "or it is older than 90 days.")
    store.check_in(who[0], body.reference)     # a receipt means they came
    email = (booking["data"].get("email") or "").strip()
    held = store.receipt_for(who[0], body.reference)
    if held and not body.resend:
        return {"number": held["number"], "sent": held["sent_at"] is not None,
                "sent_to": receipts.mask(email) if email else "", "already": True}
    data = held or store.add_receipt(who[0], body.reference, {
        "reference": body.reference.upper(),
        # One line: it goes into the email's From header.
        "business_name": " ".join(body.business_name.split()) or "Your host",
        "tin": body.tin,
        "tourist_name": booking["data"].get("tourist_name", ""),
        "email": email,
        "visit_date": booking["data"].get("visit_date", ""),
        "service": " ".join(body.service.split()),
        "quantity": body.quantity,
        "unit_price": body.unit_price,
        "paid_via": body.paid_via,
        **receipts.totals(body.quantity, body.unit_price),
    })
    sent = receipts.send(data)
    if sent:
        store.mark_receipt_sent(who[0], data["number"])
    reason = ""
    if not sent:
        reason = ("The tourist gave no email; give them the receipt number." if not email
                  else "Email is not set up on the public site yet." if not receipts.mail_configured()
                  else "Gmail did not accept the email. Try Resend in a moment.")
    return {"number": data["number"], "sent": sent, "sent_to": receipts.mask(email) if email else "",
            "total": data["total"], "vat": data["vat"], "reason": reason, "already": False}


class RefIn(BaseModel):
    reference: str = Field(pattern=r"^[A-Fa-f0-9]{8}$")


class RestoreIn(BaseModel):
    booking_id: str = Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    tourist_name: str = Field(min_length=1, max_length=120)
    experience: str = Field("", max_length=120)
    visit_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    guests: int = Field(1, ge=1, le=30)
    notes: str = Field("", max_length=2000)


EMAIL_IN_TEXT = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


@app.post("/api/v1/peg/bookings/restore")
def restore_booking(body: RestoreIn, authorization: Optional[str] = Header(None)):
    """The peg sends back a public-site booking from its own Workpeg table, so
    check-in and receipts work for bookings this store no longer holds. The
    tourist's email is read from the row's notes, where Collect wrote it."""
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    business = who[0]
    place = next((p for p in store.list_places()
                  if p["business"] == business and p.get("name") == body.experience), None)
    found = EMAIL_IN_TEXT.search(body.notes)
    data = {"tourist_name": body.tourist_name, "experience": body.experience,
            "visit_date": body.visit_date, "guests": body.guests,
            "email": found.group(0) if found else "", "phone": "", "country": "",
            "notes": ""}
    if not store.restore_booking(business, body.booking_id,
                                 place["id"] if place else "", data):
        return problem(409, "not-yours", "That booking belongs to another business.")
    return {"restored": True, "reference": body.booking_id[:8].upper()}


@app.post("/api/v1/peg/checkins")
def check_in(body: RefIn, authorization: Optional[str] = Header(None)):
    """The host checks the tourist in; only then can the tourist review."""
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    at = store.check_in(who[0], body.reference)
    if at is None:
        return problem(404, "no-such-booking",
                       "No booking from the public site has that reference here.")
    return {"checked_in": True, "reference": body.reference.upper()}


@app.get("/api/v1/peg/reviews")
def collect_reviews(authorization: Optional[str] = Header(None)):
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    return {"reviews": store.reviews_to_collect(who[0])}


@app.post("/api/v1/peg/reviews/ack")
def ack_reviews(body: AckBody, authorization: Optional[str] = Header(None)):
    who = _peg(authorization)
    if not who:
        return problem(401, "token-invalid", "Sign in again.")
    return {"acknowledged": store.ack_reviews(who[0], body.ids)}


# ========================================================= workpeg callback
@app.post("/api/v1/workpeg/permissions")
async def workpeg_permissions(request: Request, background: BackgroundTasks):
    """Workpeg sends the inbound key here when a host presses Allow."""
    raw = await request.body()
    try:
        out = inbound.handle(request.headers, raw)
    except inbound.Refused as r:
        return problem(r.status, r.code, "Not accepted.")
    except Exception:
        return problem(500, "callback-failed", "Not accepted.")
    try:
        body = json.loads(raw)
        if body.get("event") == "permission.granted":
            # Anything that waited for a key goes in now, after we answered.
            background.add_task(inbound.retry_pending, str(body.get("business") or ""))
    except Exception:
        pass
    return out


# ========================================================= public routes
@app.get("/api/v1/public/places")
def public_places():
    ratings = store.place_ratings()
    out = []
    for p in store.list_places():
        p = dict(p)
        p.pop("business", None)  # tourists never see business ids
        avg, n = ratings.get(p["id"], (None, 0))
        if n:
            p["rating"] = avg    # verified reviews only: tourists the host checked in
        p["review_count"] = n
        out.append(p)
    return {"places": out}


class BookingIn(BaseModel):
    place_id: str = Field(max_length=64)
    tourist_name: str = Field(min_length=1, max_length=120)
    # One plain address or none (a phone is enough): no newlines or lists, which
    # broke receipt emails or sent them to several people.
    email: str = Field("", max_length=200,
                       pattern=r"^([^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z]{2,})?$")
    phone: str = Field("", max_length=40)
    country: str = Field("", max_length=60)
    visit_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    guests: int = Field(1, ge=1, le=30)
    notes: str = Field("", max_length=1000)
    website: str = Field("", max_length=200)  # honeypot: humans leave it empty


@app.post("/api/v1/public/bookings", status_code=202)
def request_booking(body: BookingIn, request: Request,
                    idempotency_key: Optional[str] = Header(None)):
    ip = _client_ip(request)
    if not security.allow(f"book:{ip}", 10) or not security.allow(f"book:{body.place_id}", 60):
        return problem(429, "slow-down", "Too many requests. Try again in a minute.")
    if body.website:
        return {"status": "received"}  # quietly drop bots
    if not body.email and not body.phone:
        return problem(422, "contact-needed", "Give an email or a phone number.")
    if not idempotency_key or not SAFE_ID.match(idempotency_key):
        return problem(400, "idempotency-key", "Send an Idempotency-Key header.")
    place = store.find_place(body.place_id)
    if not place:
        return problem(404, "no-such-place", "That place is not available.")
    data = body.model_dump(exclude={"website"})
    data["experience"] = place["name"]
    bid, created = store.add_booking(place["business"], body.place_id, data, idempotency_key)
    live = False
    if created:
        try:
            live = inbound.deliver(place["business"], bid, data)
        except Exception:
            live = False          # it waits here; "Collect bookings" still gets it
    else:
        found = store.booking_by_reference(bid[:8])
        live = bool(found and found["delivered_at"])
    return {"status": "received", "reference": bid[:8].upper(),
            "delivered": live,
            "pay_with_momo": place.get("momo_pay_code", "")}


REFERENCE = re.compile(r"^[A-Fa-f0-9]{8}$")


@app.get("/api/v1/public/bookings/{reference}")
def booking_status(reference: str, request: Request):
    """What a tourist may know about their own request: has the host got it?"""
    if not security.allow(f"status:{_client_ip(request)}", 30):
        return problem(429, "slow-down", "Too many requests. Try again in a minute.")
    if not REFERENCE.match(reference):
        return problem(404, "no-such-booking", "No booking has that reference.")
    b = store.booking_by_reference(reference)
    if not b:
        return problem(404, "no-such-booking", "No booking has that reference.")
    return {"reference": reference.upper(),
            "experience": b["data"].get("experience", ""),
            "visit_date": b["data"].get("visit_date", ""),
            "guests": b["data"].get("guests", 1),
            "with_host": b["delivered_at"] is not None,
            "delivered_via": b["delivered_via"] or None,
            "checked_in": b["checked_in_at"] is not None,
            "reviewed": store.has_review(b["id"])}


@app.get("/api/v1/public/review-qr/{reference}.png")
def review_qr(reference: str):
    """A QR code the host shows at check-in: it opens the review page for
    this booking. It encodes only the site's own review link, and looks
    nothing up, so it tells nobody anything about the booking."""
    if not REFERENCE.match(reference):
        return problem(404, "no-such-booking", "No booking has that reference.")
    import io
    import segno
    site = os.environ.get("VIBEKGL_SITE_URL", "https://vibekgl.netlify.app").rstrip("/")
    out = io.BytesIO()
    segno.make(f"{site}/review/{reference.upper()}", error="m").save(
        out, kind="png", scale=8, border=2)
    return Response(out.getvalue(), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=86400"})


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field("", max_length=500)
    recommend: bool = True


@app.post("/api/v1/public/bookings/{reference}/review", status_code=201)
def review_booking(reference: str, body: ReviewIn, request: Request):
    """Only a tourist the host checked in can review, once, by their reference."""
    if not security.allow(f"review:{_client_ip(request)}", 10):
        return problem(429, "slow-down", "Too many requests. Try again in a minute.")
    b = store.booking_by_reference(reference) if REFERENCE.match(reference) else None
    if not b:
        return problem(404, "no-such-booking", "No booking has that reference.")
    if not b["checked_in_at"]:
        return problem(403, "not-checked-in",
                       "You can review once the host has checked you in.")
    place = store.find_place(b["place_id"])
    if not place:
        return problem(404, "no-such-place", "That place is no longer listed.")
    first = (b["data"].get("tourist_name") or "A guest").split()[0][:40]
    added = store.add_review(b, place["business"], {
        "reviewer": first, "comment": " ".join(body.comment.split()),
        "recommend": body.recommend, "reference": reference.upper()}, body.rating)
    if not added:
        return problem(409, "already-reviewed", "You already reviewed this visit. Thank you!")
    return {"status": "published"}


@app.get("/healthz")
@app.get("/api/v1/health")   # the same, reachable through the Netlify /api proxy
def health():
    # Which store answers ("postgres" in production, "sqlite" locally); never fails the check.
    try:
        store.db()
        storage = store.kind()
    except Exception:
        storage = "unavailable"
    return {"ok": True, "storage": storage, "live_bookings": inbound.configured(),
            "receipt_mail": receipts.mail_configured()}
