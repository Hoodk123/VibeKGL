"""Tokens, sign-in with Workpeg, and small abuse controls."""
import hashlib
import hmac
import os
import secrets
import threading
import time
from urllib.parse import parse_qs, urlparse

import jwt
import requests

from . import store

TOKEN_TTL = 3600


def _secret() -> bytes:
    raw = os.environ.get("VIBEKGL_SECRET", "")
    if len(raw) < 32:
        raise RuntimeError("Set VIBEKGL_SECRET to at least 32 random characters.")
    return raw.encode()


def _derived(purpose: str) -> bytes:
    """A key per purpose, never the raw secret."""
    return hmac.new(_secret(), purpose.encode(), hashlib.sha256).digest()


def digest(value: str) -> str:
    return hmac.new(_derived("binding"), value.encode(), hashlib.sha256).hexdigest()


# ----------------------------------------------------------------- tokens
def mint_token(business: str, subject: str) -> str:
    now = int(time.time())
    return jwt.encode({"typ": "vibekgl-peg", "business": business, "member": subject,
                       "iat": now, "exp": now + TOKEN_TTL}, _derived("token"), algorithm="HS256")


def read_token(token: str):
    """Returns (business, subject) or None. Checked against members on every call."""
    try:
        claims = jwt.decode(token, _derived("token"), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    if claims.get("typ") != "vibekgl-peg":
        return None
    if not store.is_member(claims["business"], claims["member"]):
        return None
    return claims["business"], claims["member"]


# --------------------------------------------------------------- sign-in
class NotConfigured(Exception):
    """Sign in with Workpeg is not set up on this server yet."""


class WorkpegRefused(Exception):
    """Workpeg would not park the sign-in (usually: client not registered)."""


def workpeg_configured() -> bool:
    """Offer Sign in with Workpeg only once Workpeg has issued our client secret.

    The redirect URI is always set in render.yaml, so it alone would show the
    button before Workpeg registers the client, and every click would fail."""
    return bool(os.environ.get("WORKPEG_REDIRECT_URI", "").strip()
                and os.environ.get("WORKPEG_CLIENT_SECRET", "").strip())


def dev_enabled() -> bool:
    return bool(os.environ.get("VIBEKGL_DEV_SIGNIN_CODE", ""))


def _auth():
    from workpeg.auth import WorkpegAuth
    if not workpeg_configured():
        raise NotConfigured()
    return WorkpegAuth(
        client_id=os.environ.get("WORKPEG_CLIENT_ID", "vibekgl"),
        client_secret=os.environ.get("WORKPEG_CLIENT_SECRET", ""),
        redirect_uri=os.environ["WORKPEG_REDIRECT_URI"].strip(),
        issuer=os.environ.get("WORKPEG_ISSUER", "https://api.workpeg.com"),
        timeout=8)


def signin_start(business: str) -> dict:
    """Make the authorize hop server-side (redirects off) and park the secrets.

    The sign-in is bound to the business the peg is open in: finishing it as
    any other business is refused, so a token always matches the workspace
    the person was working in.
    """
    begun = _auth().begin()
    try:
        hop = requests.get(begun.url, allow_redirects=False, timeout=8)
    except requests.RequestException as exc:
        raise WorkpegRefused("Workpeg did not answer") from exc
    location = urlparse(hop.headers.get("Location", ""))
    request_id = parse_qs(location.query).get("request", [""])[0]
    if not request_id:
        raise WorkpegRefused("authorize hop gave no request id (is the client registered?)")
    binding = secrets.token_urlsafe(32)
    store.park_signin(digest(binding), begun.state, begun.code_verifier, begun.nonce, business)
    return {"requestId": request_id, "binding": binding}


def signin_finish(code: str, state: str, binding: str) -> dict:
    from workpeg.auth import SignInStart
    parked = store.claim_signin(digest(binding))
    if parked is None:
        raise PermissionError("unknown, used or expired sign-in")
    start = SignInStart(url="", state=parked["state"],
                        code_verifier=parked["code_verifier"], nonce=parked["nonce"])
    identity = _auth().complete(code=code, state=state, start=start,
                                expected_business_id=parked["business"] or "")
    if identity.role in ("", "guest") or not identity.business_id or not identity.subject:
        raise PermissionError("only staff of the business manage its places")
    store.upsert_member(identity.business_id, identity.subject, identity.business_name)
    return {"token": mint_token(identity.business_id, identity.subject), "expiresIn": TOKEN_TTL,
            "business": identity.business_name}


def dev_signin(code: str, business: str) -> dict:
    """Development only, until the Workpeg client is registered.
    Leave VIBEKGL_DEV_SIGNIN_CODE empty in production: it trusts the business id sent."""
    expected = os.environ.get("VIBEKGL_DEV_SIGNIN_CODE", "")
    if not expected or not hmac.compare_digest(code, expected) or not business:
        raise PermissionError("dev sign-in disabled or wrong code")
    store.upsert_member(business, "dev", "dev")
    return {"token": mint_token(business, "dev"), "expiresIn": TOKEN_TTL}


# ------------------------------------------------------------ rate limit
_hits: dict = {}
_hits_lock = threading.Lock()


def allow(key: str, limit: int, per_seconds: int = 60) -> bool:
    """In-memory sliding window. Fine for one process; use Redis for several."""
    now = time.time()
    with _hits_lock:
        recent = [t for t in _hits.get(key, []) if now - t < per_seconds]
        if len(recent) >= limit:
            _hits[key] = recent
            return False
        recent.append(now)
        _hits[key] = recent
        return True
