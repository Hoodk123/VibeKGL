"""Check-in and verified reviews: only a tourist the host checked in can
review, once; the place's public rating counts only those reviews."""
import uuid

from tests.test_api import PEG, PLACE, SITE, c, token  # noqa: F401
from app import security, store


def setup_function():
    security._hits.clear()
    for t in ("reviews", "receipts", "bookings"):
        store._run(f"DELETE FROM {t}")


def booked(name="Ama Mensah"):
    h = token()
    c.put("/api/v1/peg/places", json={"places": [PLACE]}, headers=h)
    r = c.post("/api/v1/public/bookings", headers={**SITE, "Idempotency-Key": uuid.uuid4().hex},
               json={"place_id": "vibez", "tourist_name": name, "email": "a@example.com",
                     "visit_date": "2026-12-24", "guests": 2})
    return h, r.json()["reference"]


def review(ref, rating=5, comment="Lovely  brochettes"):
    return c.post(f"/api/v1/public/bookings/{ref}/review", headers=SITE,
                  json={"rating": rating, "comment": comment})


def place():
    return c.get("/api/v1/public/places", headers=SITE).json()["places"][0]


def test_no_review_before_check_in():
    h, ref = booked()
    assert review(ref).status_code == 403
    s = c.get(f"/api/v1/public/bookings/{ref}", headers=SITE).json()
    assert s["checked_in"] is False and s["reviewed"] is False
    assert place()["review_count"] == 0


def test_check_in_then_one_review_sets_rating():
    h, ref = booked()
    assert c.post("/api/v1/peg/checkins", json={"reference": ref}, headers=h).json()["checked_in"]
    assert review(ref, 4).status_code == 201
    assert review(ref, 1).status_code == 409
    s = c.get(f"/api/v1/public/bookings/{ref}", headers=SITE).json()
    assert s["checked_in"] and s["reviewed"]
    _, ref2 = booked("Kofi")
    c.post("/api/v1/peg/checkins", json={"reference": ref2}, headers=h)
    review(ref2, 5)
    p = place()
    assert p["rating"] == 4.5 and p["review_count"] == 2


def test_peg_collects_reviews_with_first_name_only():
    h, ref = booked()
    c.post("/api/v1/peg/checkins", json={"reference": ref}, headers=h)
    review(ref)
    got = c.get("/api/v1/peg/reviews", headers=h).json()["reviews"]
    assert len(got) == 1 and got[0]["reviewer"] == "Ama" and got[0]["place_id"] == "vibez"
    assert got[0]["comment"] == "Lovely brochettes" and got[0]["reference"] == ref
    c.post("/api/v1/peg/reviews/ack", json={"ids": [got[0]["id"]]}, headers=h)
    assert c.get("/api/v1/peg/reviews", headers=h).json()["reviews"] == []


def test_receipt_checks_in_too(monkeypatch):
    h, ref = booked()
    c.post("/api/v1/peg/receipts", headers=h, json={
        "reference": ref, "service": "Lunch", "unit_price": 5000, "paid_via": "cash"})
    assert review(ref).status_code == 201


def test_other_business_cannot_check_in():
    _, ref = booked()
    r = c.post("/api/v1/auth/dev-sign-in", json={"code": "letmein", "business": "biz-x"}, headers=PEG)
    other = {"Authorization": "Bearer " + r.json()["token"], **PEG}
    assert c.post("/api/v1/peg/checkins", json={"reference": ref}, headers=other).status_code == 404
    assert review(ref).status_code == 403


def test_review_validation():
    h, ref = booked()
    c.post("/api/v1/peg/checkins", json={"reference": ref}, headers=h)
    assert review(ref, 6).status_code == 422
    assert review("zzzzzzzz").status_code == 404


def test_review_qr_is_a_png_of_the_review_link():
    r = c.get("/api/v1/public/review-qr/95ed86f6.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert c.get("/api/v1/public/review-qr/bad.png").status_code == 404


def test_bad_momo_code_is_dropped():
    h = token()
    c.put("/api/v1/peg/places", headers=h, json={"places": [
        {**PLACE, "momo_pay_code": "12a45"}]})
    assert place()["momo_pay_code"] == ""
    c.put("/api/v1/peg/places", headers=h, json={"places": [
        {**PLACE, "momo_pay_code": " 021422 "}]})
    assert place()["momo_pay_code"] == "021422"


def test_public_phone_is_cleaned():
    h = token()
    c.put("/api/v1/peg/places", headers=h, json={"places": [
        {**PLACE, "phone": "+250 788 123 456"}]})
    assert place()["phone"] == "+250788123456"
    c.put("/api/v1/peg/places", headers=h, json={"places": [
        {**PLACE, "phone": "call me"}]})
    assert place()["phone"] == ""


def test_peg_restores_a_booking_the_store_lost():
    h = token()
    c.put("/api/v1/peg/places", headers=h, json={"places": [PLACE]})
    bid = "95ed86f6-1111-4222-8333-444455556666"
    body = {"booking_id": bid, "tourist_name": "hendrick",
            "experience": PLACE["name"], "visit_date": "2027-01-01", "guests": 1,
            "notes": f"web:{bid} From the public site. hen@example.com +250788"}
    assert c.post("/api/v1/peg/checkins", headers=h,
                  json={"reference": "95ED86F6"}).status_code == 404
    r = c.post("/api/v1/peg/bookings/restore", headers=h, json=body)
    assert r.status_code == 200 and r.json()["reference"] == "95ED86F6"
    assert c.post("/api/v1/peg/bookings/restore", headers=h, json=body).status_code == 200
    assert c.post("/api/v1/peg/checkins", headers=h,
                  json={"reference": "95ED86F6"}).status_code == 200
    from app import store
    b = store.booking_by_reference("95ED86F6")
    assert b["data"]["email"] == "hen@example.com" and b["place_id"] == PLACE["id"]
    assert c.post("/api/v1/peg/bookings/restore", json=body).status_code == 401
