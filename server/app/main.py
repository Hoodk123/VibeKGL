"""VibeKGL API: the bridge between the Workpeg peg (hosts) and the public site (tourists).

Private routes  /api/v1/auth/*, /api/v1/peg/*   - called by the peg, Bearer token, peg origins only.
Public routes   /api/v1/public/*                - called by the tourist site, site origins only.

The server never reads Workpeg tables. The peg PUSHES a public copy of places
and PULLS booking requests, then acknowledges them once written to Workpeg.
"""
import os
import re
from typing import Optional
from urllib.parse import urlparse

from fastapi import FastAPI, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import security, store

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
    if not security.allow(f"dev:{_client_ip(request)}", 10):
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
        clean.append({**p.model_dump(), "photos": photos})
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


# ========================================================= public routes
@app.get("/api/v1/public/places")
def public_places():
    out = []
    for p in store.list_places():
        p = dict(p)
        p.pop("business", None)  # tourists never see business ids
        out.append(p)
    return {"places": out}


class BookingIn(BaseModel):
    place_id: str = Field(max_length=64)
    tourist_name: str = Field(min_length=1, max_length=120)
    email: str = Field("", max_length=200)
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
    bid, _ = store.add_booking(place["business"], body.place_id, data, idempotency_key)
    return {"status": "received", "reference": bid[:8].upper(),
            "pay_with_momo": place.get("momo_pay_code", "")}


@app.get("/healthz")
@app.get("/api/v1/health")   # the same, reachable through the Netlify /api proxy
def health():
    # Which store answers ("postgres" in production, "sqlite" locally); never fails the check.
    try:
        store.db()
        storage = store.kind()
    except Exception:
        storage = "unavailable"
    return {"ok": True, "storage": storage}
