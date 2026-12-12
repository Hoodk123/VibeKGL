import os
import uuid

os.environ.update({
    "VIBEKGL_SECRET": "x" * 40,
    "VIBEKGL_PEG_ORIGINS": "https://vibekgl.dev.workpeg.com",
    "VIBEKGL_SITE_ORIGINS": "http://localhost:5173",
    "VIBEKGL_DEV_SIGNIN_CODE": "letmein",
    "WORKPEG_REDIRECT_URI": "https://example.test/api/v1/auth/callback",
    "WORKPEG_CLIENT_SECRET": "test-client-secret",
})

from fastapi.testclient import TestClient  # noqa: E402

from app import store  # noqa: E402

store.reset_for_tests(":memory:")
from app.main import app  # noqa: E402

c = TestClient(app)
PEG = {"Origin": "https://vibekgl.dev.workpeg.com"}
SITE = {"Origin": "http://localhost:5173"}

PLACE = {"id": "vibez", "name": "VibeZ Restaurant", "category": "Food",
         "latitude": -1.9507, "longitude": 30.0827, "momo_pay_code": "021422",
         "photos": ["https://images.example/a.jpg", "http://insecure/b.jpg"]}


def token():
    r = c.post("/api/v1/auth/dev-sign-in", json={"code": "letmein", "business": "biz1"}, headers=PEG)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"], **PEG}


def test_dev_signin_wrong_code():
    r = c.post("/api/v1/auth/dev-sign-in", json={"code": "nope", "business": "biz1"}, headers=PEG)
    assert r.status_code == 401


def test_full_flow():
    h = token()
    r = c.put("/api/v1/peg/places", json={"places": [PLACE]}, headers=h)
    assert r.json() == {"published": 1}
    pub = c.get("/api/v1/public/places", headers=SITE)
    assert pub.headers["access-control-allow-origin"] == "http://localhost:5173"
    p = pub.json()["places"][0]
    assert "business" not in p and p["photos"] == ["https://images.example/a.jpg"]

    key = uuid.uuid4().hex
    body = {"place_id": "vibez", "tourist_name": "Anna", "email": "a@x.io",
            "visit_date": "2026-12-20", "guests": 2}
    r1 = c.post("/api/v1/public/bookings", json=body, headers={**SITE, "Idempotency-Key": key})
    r2 = c.post("/api/v1/public/bookings", json=body, headers={**SITE, "Idempotency-Key": key})
    assert r1.status_code == 202 and r1.json()["reference"] == r2.json()["reference"]
    assert r1.json()["pay_with_momo"] == "021422"

    got = c.get("/api/v1/peg/bookings", headers=h).json()["bookings"]
    assert len(got) == 1 and got[0]["experience"] == "VibeZ Restaurant"
    assert c.get("/api/v1/peg/bookings", headers=h).json()["bookings"] == []  # leased
    assert c.post("/api/v1/peg/bookings/ack", json={"ids": [got[0]["id"]]}, headers=h).json() == {"acknowledged": 1}


def test_honeypot_and_auth():
    assert c.get("/api/v1/peg/bookings", headers=PEG).status_code == 401
    r = c.post("/api/v1/public/bookings", headers={**SITE, "Idempotency-Key": "k1"},
               json={"place_id": "vibez", "tourist_name": "bot", "email": "b@x.io",
                     "visit_date": "2026-12-20", "website": "spam"})
    assert r.json() == {"status": "received"}


def test_cors_refuses_other_origins():
    r = c.options("/api/v1/peg/places", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_business_categories():
    r = c.post("/api/v1/auth/dev-sign-in", json={"code": "letmein", "business": "biz2"}, headers=PEG)
    h = {"Authorization": "Bearer " + r.json()["token"], **PEG}
    shop = {**PLACE, "id": "shop", "name": "Corner Supermarket", "category": "Supermarket"}
    market = {**PLACE, "id": "market", "name": "Kimironko Stall", "category": "Market"}
    food = {**PLACE, "id": "cafe", "name": "Old Food Place", "category": "Food"}
    r = c.put("/api/v1/peg/places", json={"places": [shop, market, food]}, headers=h)
    assert r.json() == {"published": 3}
    cats = {p["id"]: p["category"] for p in c.get("/api/v1/public/places", headers=SITE).json()["places"]}
    assert cats["shop"] == "Supermarket" and cats["market"] == "Market" and cats["cafe"] == "Food"
    bad = {**PLACE, "id": "nope", "category": "Restaurant"}
    assert c.put("/api/v1/peg/places", json={"places": [bad]}, headers=h).status_code == 422


def test_auth_methods():
    r = c.get("/api/v1/auth/methods", headers=PEG)
    assert r.status_code == 200
    assert r.json() == {"workpeg": True, "dev": True}
    assert r.headers["access-control-allow-origin"] == PEG["Origin"]


def test_start_not_configured(monkeypatch):
    monkeypatch.delenv("WORKPEG_REDIRECT_URI")
    r = c.post("/api/v1/auth/start", json={"business": "biz1"}, headers=PEG)
    assert r.status_code == 503
    assert r.json()["code"] == "sign-in-not-configured"
    assert c.get("/api/v1/auth/methods", headers=PEG).json()["workpeg"] is False


def test_workpeg_hidden_without_client_secret(monkeypatch):
    # The redirect URI alone (always in render.yaml) must not offer a button that fails.
    monkeypatch.delenv("WORKPEG_CLIENT_SECRET")
    assert c.get("/api/v1/auth/methods", headers=PEG).json() == {"workpeg": False, "dev": True}


def test_start_needs_business():
    r = c.post("/api/v1/auth/start", json={}, headers=PEG)
    assert r.status_code == 422


class _Begun:
    url = "https://api.workpeg.test/v1/sso/authorize?x=1"
    state = "st"
    code_verifier = "cv"
    nonce = "nn"


class _Identity:
    def __init__(self, business, role="owner"):
        self.business_id, self.subject, self.business_name, self.role = business, "sub1", "Biz", role


def _fake_workpeg(monkeypatch, signed_in_as, role="owner"):
    from app import security

    class Auth:
        def begin(self):
            return _Begun()

        def complete(self, code, state, start, expected_business_id=""):
            assert start.code_verifier == "cv" and state == "st"
            if expected_business_id and expected_business_id != signed_in_as:
                raise PermissionError("another business")
            return _Identity(signed_in_as, role)

    class Hop:
        headers = {"Location": "https://accounts.workpeg.test/sso?request=req-1"}

    monkeypatch.setattr(security, "_auth", lambda: Auth())
    monkeypatch.setattr(security.requests, "get", lambda *a, **k: Hop())


def test_workpeg_signin_bound_to_business(monkeypatch):
    _fake_workpeg(monkeypatch, "biz9")
    r = c.post("/api/v1/auth/start", json={"business": "biz9"}, headers=PEG)
    assert r.status_code == 200, r.text
    start = r.json()
    assert start["requestId"] == "req-1"
    r = c.post("/api/v1/auth/finish", json={"code": "c", "state": "st", "binding": start["binding"]},
               headers=PEG)
    assert r.status_code == 200, r.text
    h = {"Authorization": "Bearer " + r.json()["token"], **PEG}
    assert c.get("/api/v1/peg/bookings", headers=h).status_code == 200
    # A binding is spent once.
    r = c.post("/api/v1/auth/finish", json={"code": "c", "state": "st", "binding": start["binding"]},
               headers=PEG)
    assert r.status_code == 401


def test_workpeg_signin_other_business_refused(monkeypatch):
    _fake_workpeg(monkeypatch, "biz-other")
    start = c.post("/api/v1/auth/start", json={"business": "biz9"}, headers=PEG).json()
    r = c.post("/api/v1/auth/finish", json={"code": "c", "state": "st", "binding": start["binding"]},
               headers=PEG)
    assert r.status_code == 401


def test_workpeg_guest_refused(monkeypatch):
    _fake_workpeg(monkeypatch, "biz9", role="guest")
    start = c.post("/api/v1/auth/start", json={"business": "biz9"}, headers=PEG).json()
    r = c.post("/api/v1/auth/finish", json={"code": "c", "state": "st", "binding": start["binding"]},
               headers=PEG)
    assert r.status_code == 401


def test_health_names_the_store():
    for path in ("/healthz", "/api/v1/health"):
        body = c.get(path).json()
        assert body["ok"] is True and body["storage"] in ("sqlite", "postgres")


def test_dev_signin_capped_across_forged_ips():
    from app import security
    security._hits.clear()
    codes = [c.post("/api/v1/auth/dev-sign-in", json={"code": "wrong", "business": "biz1"},
                    headers={**PEG, "X-Forwarded-For": f"10.0.0.{i}"}).status_code
             for i in range(40)]
    assert codes.count(429) >= 10
    security._hits.clear()


def test_booking_email_must_be_one_address():
    from app import security
    security._hits.clear()
    base = {"place_id": "nowhere", "tourist_name": "Ama", "visit_date": "2026-12-24", "guests": 1}
    site = {"Origin": "http://localhost:5173"}
    for bad in ["x", "a@b.com, c@d.com", "a@b.com\nBcc: c@d.com"]:
        r = c.post("/api/v1/public/bookings", json={**base, "email": bad},
                   headers={**site, "Idempotency-Key": uuid.uuid4().hex})
        assert r.status_code == 422, bad
    security._hits.clear()
