import os
import uuid

os.environ.update({
    "VIBEKGL_SECRET": "x" * 40,
    "VIBEKGL_PEG_ORIGINS": "https://vibekgl.dev.workpeg.com",
    "VIBEKGL_SITE_ORIGINS": "http://localhost:5173",
    "VIBEKGL_DEV_SIGNIN_CODE": "letmein",
    "WORKPEG_REDIRECT_URI": "https://example.test/api/v1/auth/callback",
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
