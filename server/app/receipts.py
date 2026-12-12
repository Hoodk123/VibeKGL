"""Receipts: when a host has served a tourist, the peg asks for a receipt by
the booking's reference and the server emails it to the tourist.

The tourist's email never passes through the peg: the server already holds
it from the booking request, and it finds it by reference, only for the
business the peg is signed in as.

This is the business's own receipt, not an EBM tax invoice. It carries the
fields an EBM invoice needs (TIN, items, VAT at 18% included) so connecting
to RRA's EBM system later is a matter of signing it, not changing it.

Mail goes through Gmail SMTP with an app password (GMAIL_USER and
GMAIL_APP_PASSWORD), set in the host's environment, never in code.
"""
import html
import os
import smtplib
import time
from email.message import EmailMessage
from email.utils import formataddr

VAT_RATE = 18
PAID_VIA = {"cash": "Cash", "momo": "MTN MoMo", "card": "Card"}


def mail_configured() -> bool:
    return bool(os.environ.get("GMAIL_USER", "") and os.environ.get("GMAIL_APP_PASSWORD", ""))


def mask(email: str) -> str:
    """ke***@gmail.com: enough for the host to recognise, no more."""
    name, _, domain = email.partition("@")
    if not domain:
        return "***"
    return (name[:2] if len(name) > 2 else name[:1]) + "***@" + domain


def totals(quantity: int, unit_price: int) -> dict:
    total = quantity * unit_price
    vat = round(total * VAT_RATE / (100 + VAT_RATE))
    return {"total": total, "vat": vat, "net": total - vat}


def money(n: int) -> str:
    return f"RWF {n:,}"


def compose(r: dict) -> EmailMessage:
    """The receipt as an email: plain text and a simple HTML table.
    Every value from people is escaped before it goes into the HTML."""
    e = {k: html.escape(str(v)) for k, v in r.items()}
    when = time.strftime("%d %b %Y, %H:%M", time.gmtime(r["issued_at"] + 2 * 3600))  # Kigali, UTC+2
    tin = f"TIN {r['tin']}" if r.get("tin") else "TIN not given"
    text = "\n".join([
        f"Receipt {r['number']}",
        f"{r['business_name']} ({tin})",
        f"Issued {when} (Kigali time)",
        "",
        f"Billed to: {r['tourist_name']}",
        f"Booking reference: {r['reference']}",
        f"Visit date: {r['visit_date']}",
        "",
        f"{r['service']}  x{r['quantity']}  @ {money(r['unit_price'])}",
        f"Net: {money(r['net'])}",
        f"VAT {VAT_RATE}% (included): {money(r['vat'])}",
        f"Total paid: {money(r['total'])}",
        f"Paid by: {PAID_VIA.get(r['paid_via'], r['paid_via'])}",
        "",
        "Thank you for visiting. This receipt was sent through VibeKGL.",
        "It is the business's receipt, not an EBM tax invoice.",
    ])
    rows = "".join(
        f"<tr><td style='padding:6px 0;color:#57534e'>{k}</td>"
        f"<td style='padding:6px 0;text-align:right'>{v}</td></tr>"
        for k, v in [
            ("Billed to", e["tourist_name"]),
            ("Booking reference", e["reference"]),
            ("Visit date", e["visit_date"]),
            ("Paid by", html.escape(PAID_VIA.get(r["paid_via"], r["paid_via"]))),
        ])
    body = f"""<!doctype html><html><body style="font-family:Arial,sans-serif;color:#1c1917;background:#f5f2ec;padding:24px">
<div style="max-width:520px;margin:auto;background:#fff;border-radius:12px;padding:24px">
<p style="margin:0;color:#15803d;font-weight:bold">Receipt {e['number']}</p>
<h2 style="margin:4px 0 0">{e['business_name']}</h2>
<p style="margin:4px 0 16px;color:#57534e">{html.escape(tin)} · {html.escape(when)} (Kigali time)</p>
<table style="width:100%;border-collapse:collapse">{rows}</table>
<hr style="border:none;border-top:1px solid #e7e5e4;margin:16px 0">
<table style="width:100%;border-collapse:collapse">
<tr><td>{e['service']} × {e['quantity']}</td><td style="text-align:right">{money(r['unit_price'])} each</td></tr>
<tr><td style="color:#57534e">Net</td><td style="text-align:right;color:#57534e">{money(r['net'])}</td></tr>
<tr><td style="color:#57534e">VAT {VAT_RATE}% (included)</td><td style="text-align:right;color:#57534e">{money(r['vat'])}</td></tr>
<tr><td style="font-weight:bold;padding-top:8px">Total paid</td><td style="text-align:right;font-weight:bold;padding-top:8px">{money(r['total'])}</td></tr>
</table>
<p style="margin:24px 0 0;color:#78716c;font-size:12px">Thank you for visiting. Sent through VibeKGL.
This is the business's receipt, not an EBM tax invoice.</p>
</div></body></html>"""
    msg = EmailMessage()
    msg["Subject"] = f"Your receipt {r['number']} from {r['business_name']}"
    msg["From"] = formataddr((f"{r['business_name']} via VibeKGL"[:100], os.environ["GMAIL_USER"]))
    msg["To"] = r["email"]
    msg.set_content(text)
    msg.add_alternative(body, subtype="html")
    return msg


def send(r: dict) -> bool:
    """Email the receipt. False when mail is not set up or Gmail refused."""
    if not mail_configured() or not r.get("email"):
        return False
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
            smtp.login(os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"])
            smtp.send_message(compose(r))
        return True
    except (smtplib.SMTPException, OSError):
        return False
