"""Receipts: issued by reference for the signed-in business only, numbered
once, emailed through (fake) Gmail."""
import uuid

import pytest

from tests.test_api import PLACE, SITE, c, token  # noqa: F401
from app import receipts, security, store


class FakeSMTP:
    sent = []
    fail = False

    def __init__(self, host, port, timeout=None):
        assert (host, port) == ("smtp.gmail.com", 465)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, user, password):
        assert user == "team@gmail.com" and password == "app-pass"

    def send_message(self, msg):
        if FakeSMTP.fail:
            raise receipts.smtplib.SMTPException("refused")
        FakeSMTP.sent.append(msg)


@pytest.fixture
def gmail(monkeypatch):
    monkeypatch.setenv("GMAIL_USER", "team@gmail.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "app-pass")
    monkeypatch.setattr(receipts.smtplib, "SMTP_SSL", FakeSMTP)
    FakeSMTP.sent, FakeSMTP.fail = [], False
    return FakeSMTP


def setup_function():
    security._hits.clear()        # many sign-ins here; the limiter is per minute
    for t in ("receipts", "bookings", "inbound_keys"):
        store._run(f"DELETE FROM {t}")


def booked(email="ama@example.com", name="Ama <b>"):
    h = token()
    c.put("/api/v1/peg/places", json={"places": [PLACE]}, headers=h)
    r = c.post("/api/v1/public/bookings", headers={**SITE, "Idempotency-Key": uuid.uuid4().hex},
               json={"place_id": "vibez", "tourist_name": name, "email": email,
                     "phone": "" if email else "0788000000",
                     "visit_date": "2026-12-24", "guests": 2})
    return h, r.json()["reference"]


def issue(h, ref, **extra):
    return c.post("/api/v1/peg/receipts", headers=h, json={
        "reference": ref, "service": "Lunch for two", "quantity": 2, "unit_price": 11800,
        "paid_via": "momo", "business_name": "VibeZ Restaurant", "tin": "123456789", **extra})


def test_receipt_is_emailed_with_vat(gmail):
    h, ref = booked()
    r = issue(h, ref)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["sent"] is True and body["sent_to"] == "am***@example.com"
    assert body["number"].startswith("VK-") and body["number"].endswith("-00001")
    assert body["total"] == 23600 and body["vat"] == 3600
    msg = gmail.sent[0]
    assert msg["To"] == "ama@example.com" and body["number"] in msg["Subject"]
    html = msg.get_body(("html",)).get_content()
    assert "Ama &lt;b&gt;" in html and "<b>" not in html.split("Billed to")[1][:80]
    assert "123456789" in html and "not an EBM tax invoice" in html


def test_one_receipt_per_booking_and_resend(gmail):
    h, ref = booked()
    first = issue(h, ref).json()
    again = issue(h, ref).json()
    assert again["already"] is True and again["number"] == first["number"]
    assert len(gmail.sent) == 1
    resent = issue(h, ref, resend=True).json()
    assert resent["number"] == first["number"] and len(gmail.sent) == 2
    _, ref2 = booked(email="kofi@example.com", name="Kofi")
    assert issue(h, ref2).json()["number"].endswith("-00002")


def test_other_business_cannot_issue(gmail):
    _, ref = booked()
    r = c.post("/api/v1/auth/dev-sign-in", json={"code": "letmein", "business": "biz-other"},
               headers={"Origin": "https://vibekgl.dev.workpeg.com"})
    other = {"Authorization": "Bearer " + r.json()["token"],
             "Origin": "https://vibekgl.dev.workpeg.com"}
    assert issue(other, ref).status_code == 404
    assert gmail.sent == []


def test_no_email_or_no_mail_setup_still_numbers(monkeypatch, gmail):
    h, ref = booked(email="")
    body = issue(h, ref).json()
    assert body["sent"] is False and "no email" in body["reason"]
    monkeypatch.delenv("GMAIL_APP_PASSWORD")
    h, ref = booked(email="z@example.com", name="Zed")
    body = issue(h, ref).json()
    assert body["sent"] is False and "not set up" in body["reason"]


def test_gmail_refusal_can_be_resent(gmail):
    h, ref = booked()
    gmail.fail = True
    assert issue(h, ref).json()["sent"] is False
    gmail.fail = False
    assert issue(h, ref).json()["sent"] is False          # not resent without asking
    assert issue(h, ref, resend=True).json()["sent"] is True


def test_receipt_validation(gmail):
    h, ref = booked()
    assert issue(h, ref, tin="12").status_code == 422
    assert issue(h, ref, paid_via="bitcoin").status_code == 422
    ok = {"reference": ref, "service": "Lunch", "unit_price": 1000, "paid_via": "cash"}
    assert c.post("/api/v1/peg/receipts", json=ok).status_code == 401


def test_header_injection_is_flattened(gmail):
    h, ref = booked()
    r = issue(h, ref, business_name="Evil\r\nBcc: x@y.z")
    assert r.status_code == 200 and r.json()["sent"] is True
    assert "Bcc" not in str(gmail.sent[0]["From"]).split("<")[0].replace("Evil Bcc", "")
    assert gmail.sent[0]["Bcc"] is None
