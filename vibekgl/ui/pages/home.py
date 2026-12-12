"""Home: the host's dashboard. Headline numbers and two charts over the
bookings table, all computed in handlers into State; build() only draws.
Each number is something the table really records (see compute()).
"Add demo data" fills empty tables on request, never on load.

Visits & receipts: every booking from the VibeKGL site, by the reference the
tourist was given. Once the host has served them, "Issue receipt" asks the
VibeKGL API to email the receipt (the API holds the tourist's email from the
booking, so it never passes through here), records it in the Receipts table
and marks the booking visited and paid. It needs the public-site session
from the VibeKGL site page, which the Store keeps for this business only."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Text, Button,
    Canvas, Rect, Line, CanvasText, Table, TableHeader, TableRow, TableCell,
    Tag, Icon, Spacer, Expanded, Modal, Form, Field, Input, TextInput,
    MoneyInput, Select, Image, Center, Switch, biz_url, dates, http, navigate, on_table_change,
    route, set_title, store, toast, workpeg, required, numeric,
)

from components import (
    EmptyState, ErrorState, LoadingState, StatCard, StatusTag,
)

TOURISTS = "tourists"
BOOKINGS = "bookings"
RECEIPTS = "receipts"
API = "https://vibekgl.netlify.app/api/v1"   # not a secret; as in sync.py
WEB_MARK = "web:"              # notes of a booking from the VibeKGL site
LIMIT = 1000                   # the window of bookings the numbers cover
CHART_W = 480
CHART_H = 240
# The canvas plus the card's padding, so its caption wraps instead of
# widening the card: both chart cards then fit on one row.
CHART_CARD_W = 528             # CHART_W plus 48 of card padding
AXIS = "#8a8f98"               # Canvas has no tokens: a grey that reads in
                               # light and dark alike


class HomePage(App):
    tourists_table = State("")     # per page: uuids belong to ONE business
    bookings_table = State("")
    loading = State(True)
    error = State("")
    missing = State(False)         # a table is not set up, or not visible
    booking_count = State(0)
    tourist_count = State(0)
    windowed = State(False)        # the read was full: numbers are partial
    counted = State(0)             # bookings the numbers are drawn from
    demo_only = State(False)       # only DEMO rows so far: numbers are demo
    demo_left_out = State(0)       # DEMO rows ignored beside real ones
    demo_count = State(0)          # DEMO rows in the window
    show_demo = State(False)       # the host asked to count DEMO rows too
    can_show_demo = State(False)   # real and DEMO rows both exist
    demo_in_view = State(False)    # the numbers on screen include DEMO rows
    demo_note = State("")
    rows_seen = State([])          # the last window, to recount on a toggle
    earned_total = State("RWF 0")
    earned_detail = State("")
    expected = State("RWF 0")
    expected_detail = State("")
    revenue_bars = State([])       # [{label, value, w, ty, by, vx, vy}]
    requests_month = State("0")
    requests_detail = State("")
    upcoming = State("0")
    upcoming_detail = State("")
    to_update = State("0")
    paid_month = State("RWF 0")
    receipt_count = State(0)
    refunds = State("0")
    refund_count = State(0)
    month_bars = State([])         # [{x, y, w, h, fill, label, value}]
    status_bars = State([])
    demo_busy = State(False)
    business_id = State("")
    receipts_table = State("")
    visits = State([])             # bookings from the VibeKGL site, by ref
    issuing = State(False)
    sending = State(False)
    visit_id = State(0)
    visit_ref = State("")
    visit_tourist = State("")
    service = State("")
    quantity = State("1")
    unit_price = State("")
    paid_via = State("cash")
    tin = State("")
    qr_ref = State("")             # the review QR on show, or ""
    qr_tourist = State("")

    async def on_mount(self):
        store.page_title = "Home"
        set_title("Home")
        self.business_id = route.business_id   # capture before any await
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        if not self.demo_busy:
            await self.load()

    async def load(self):
        try:
            if self.tourists_table == "" or self.bookings_table == "":
                t = await workpeg.get_tables(TOURISTS)
                b = await workpeg.get_tables(BOOKINGS)
                self.tourists_table = t[0]["uuid"] if len(t) > 0 else ""
                self.bookings_table = b[0]["uuid"] if len(b) > 0 else ""
            self.missing = (self.tourists_table == "" or
                            self.bookings_table == "")
            if not self.missing:
                tourists = await workpeg.get_rows(self.tourists_table,
                                                  limit=1)
                rows = await workpeg.get_rows(self.bookings_table,
                                              limit=LIMIT)
                self.tourist_count = len(tourists)
                self.booking_count = len(rows)
                self.windowed = len(rows) == LIMIT
                self.compute(rows)
                if self.receipts_table == "":
                    r = await workpeg.get_tables(RECEIPTS)
                    self.receipts_table = r[0]["uuid"] if len(r) > 0 else ""
                issued = []
                if self.receipts_table != "":
                    issued = await workpeg.get_rows(self.receipts_table,
                                                    limit=LIMIT)
                self.compute_visits(rows, issued)
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    def money(self, n):
        return f"RWF {n:,.0f}"

    def is_demo(self, d):
        return (d.get("notes", "") or "") == "DEMO" or \
            (d.get("tourist_name", "") or "")[:5] == "DEMO "

    def compute(self, rows):
        """Only what the table really records. The VibeKGL site takes no
        payment and sends every booking as "reserved" with amount 0, so the
        numbers lead with requests and visits, and money is shown as what
        the host marked paid, never as sales. Demo rows are left out once
        real bookings exist, and shown alone (and said so) until then."""
        now = dates.now()
        today = now[:10]
        this_month = now[:7]
        real = [r for r in rows if not self.is_demo(r["data"])]
        demo_count = len(rows) - len(real)
        self.rows_seen = rows
        self.demo_count = demo_count
        self.demo_only = len(real) == 0 and demo_count > 0
        self.can_show_demo = len(real) > 0 and demo_count > 0
        if self.show_demo and self.can_show_demo:
            use = rows
            self.demo_left_out = 0
            self.demo_in_view = True
            self.demo_note = (f"Showing {demo_count} DEMO bookings beside "
                              f"your {len(real)} real ones. Turn the switch "
                              "off for your real numbers.")
        else:
            self.demo_left_out = demo_count if len(real) > 0 else 0
            use = real if len(real) > 0 else rows
            self.demo_in_view = self.demo_only
            self.demo_note = ("These numbers come from the DEMO rows. "
                              "Your first real booking replaces them.")
        self.counted = len(use)
        requests_month = 0
        requests_all = 0
        upcoming = 0
        to_update = 0
        paid_month = 0
        refunds = 0
        refund_count = 0
        earned_total = 0
        earned_count = 0
        expected = 0
        expected_count = 0
        by_experience = {}
        ahead = []
        counts = {"upcoming": 0, "to_update": 0, "visited": 0,
                  "no_show": 0, "cancelled": 0}
        by_month = {}
        for r in use:
            d = r["data"]
            status = d.get("status", "reserved")
            amount = d.get("amount", 0) or 0
            when = d["visit_date"]
            if (d.get("notes", "") or "")[:4] == WEB_MARK:
                requests_all += 1
                if (r.get("created_at", "") or "")[:7] == this_month:
                    requests_month += 1
            if status in ["reserved", "confirmed"]:
                if when[:10] >= today:
                    upcoming += 1
                    counts["upcoming"] += 1
                    ahead.append(when)
                    if not d.get("paid", False):
                        expected += amount
                        expected_count += 1
                else:
                    to_update += 1
                    counts["to_update"] += 1
            elif status in counts:
                counts[status] += 1
            if status != "cancelled":
                by_month[when[:7]] = by_month.get(when[:7], 0) + 1
                if (d.get("paid", False) and when[:7] == this_month and
                        not d.get("refund_due", False)):
                    paid_month += amount
            # Earned: marked paid and not owed back. A cancelled booking
            # that was paid and not refunded is still money kept.
            if d.get("paid", False) and not d.get("refund_due", False):
                earned_total += amount
                earned_count += 1
                name = d.get("experience", "") or "Other"
                by_experience[name] = by_experience.get(name, 0) + amount
            if d.get("refund_due", False):
                refunds += amount
                refund_count += 1
        self.requests_month = f"{requests_month}"
        self.requests_detail = (f"{requests_all} since you started"
                                if requests_all > 0
                                else "None collected yet")
        self.upcoming = f"{upcoming}"
        nxt = sorted(ahead)
        self.upcoming_detail = (f"Next: {dates.format(nxt[0], 'medium')}"
                                if len(nxt) > 0 else "Nothing booked ahead")
        self.to_update = f"{to_update}"
        self.paid_month = self.money(paid_month)
        self.earned_total = self.money(earned_total)
        self.earned_detail = (f"{earned_count} bookings marked paid, "
                              "refunds left out")
        self.expected = self.money(expected)
        self.expected_detail = (f"{expected_count} upcoming visits not "
                                "marked paid yet")
        self.revenue_bars = self.hbars(self.top_five(by_experience))
        self.refunds = self.money(refunds)
        self.refund_count = refund_count

        # Booked visits by month: four months back, this one and the next,
        # which is still filling up.
        names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug",
                 "Sep", "Oct", "Nov", "Dec"]
        year = int(now[:4])
        month = int(now[5:7])
        months = []
        for i in range(6):
            mm = month - 4 + i
            yy = year
            if mm <= 0:
                mm += 12
                yy -= 1
            if mm > 12:
                mm -= 12
                yy += 1
            key = f"{yy}-{mm:02d}"
            months.append({"label": names[mm - 1],
                           "value": by_month.get(key, 0)})
        self.month_bars = self.bars(months, ["#2563eb", "#2563eb",
                                             "#2563eb", "#2563eb",
                                             "#2563eb", "#93c5fd"])
        self.status_bars = self.bars([
            {"label": "Upcoming", "value": counts["upcoming"]},
            {"label": "To update", "value": counts["to_update"]},
            {"label": "Visited", "value": counts["visited"]},
            {"label": "No-show", "value": counts["no_show"]},
            {"label": "Cancelled", "value": counts["cancelled"]},
        ], ["#3b82f6", "#d97706", "#16a34a", "#dc2626", "#8a8f98"])

    def compute_visits(self, rows, issued):
        self.receipt_count = len(issued)
        numbers = {}
        for x in issued:
            numbers[x["data"].get("reference", "")] = \
                x["data"].get("number", "")
        out = []
        for r in rows:
            notes = r["data"].get("notes", "") or ""
            if notes[:4] == WEB_MARK:
                ref = notes[4:12].upper()
                out.append({
                    "id": r["id"], "ref": ref,
                    "tourist": r["data"]["tourist_name"],
                    "experience": r["data"]["experience"],
                    "visit": r["data"]["visit_date"],
                    "status": r["data"].get("status", "reserved"),
                    "amount": r["data"].get("amount", 0) or 0,
                    "number": numbers.get(ref, ""),
                })
        self.visits = out

    def connected(self):
        return (store.api_token != "" and
                store.api_business == self.business_id)

    def open_sync(self):
        navigate(biz_url("/sync"))

    def open_issue(self, row_id):
        v = next((x for x in self.visits if x["id"] == row_id), None)
        if v is None:
            return
        self.visit_id = v["id"]
        self.visit_ref = v["ref"]
        self.visit_tourist = v["tourist"]
        self.service = v["experience"]
        self.quantity = "1"
        self.unit_price = f"{v['amount']:.0f}" if v["amount"] > 0 else ""
        self.paid_via = "cash"
        self.issuing = True

    async def check_in(self, row_id):
        """The tourist arrived: tell the VibeKGL site (so they can review
        the visit) and mark the booking visited here."""
        v = next((x for x in self.visits if x["id"] == row_id), None)
        if v is None or self.sending:
            return
        if not self.connected():
            toast("Connect on the VibeKGL site page first, then check in.",
                  kind="warning")
            return
        self.sending = True
        try:
            await self.ensure_on_site(row_id)
            await http.post(API + "/peg/checkins", {"reference": v["ref"]},
                            auth=store.api_token)
            row = await workpeg.get_row(self.bookings_table, row_id)
            data = {}
            for key in row["data"]:
                data[key] = row["data"][key]
            data["status"] = "visited"
            await workpeg.update_row(self.bookings_table, row_id,
                                     {"data": data})
            self.show_qr(v["id"])
        except Exception as e:
            if e.status == 401:
                store.api_token = ""
                store.api_business = ""
                toast("Your session with the VibeKGL site ended. Connect "
                      "again on the VibeKGL site page.", kind="warning")
            elif e.status == 404:
                toast("The VibeKGL site could not find this booking, even "
                      "after sending it again. Collect bookings, then try "
                      "again.", kind="warning")
            else:
                toast(e.message, kind="danger")
        self.sending = False
        await self.load()

    async def ensure_on_site(self, row_id):
        """Send this booking, as the Workpeg table holds it, back to the
        VibeKGL site. The site keeps it if it already has it, and puts it
        back if it lost it (bookings collected before check-in existed were
        deleted there), so check-in and receipts work for every booking."""
        row = await workpeg.get_row(self.bookings_table, row_id)
        d = row["data"]
        notes = d.get("notes", "") or ""
        if notes[:4] != WEB_MARK:
            return
        guests = d.get("guests", 1) or 1
        await http.post(API + "/peg/bookings/restore", {
            "booking_id": notes[4:40],
            "tourist_name": d.get("tourist_name", "") or "Tourist",
            "experience": d.get("experience", "") or "",
            "visit_date": (d.get("visit_date", "") or "")[:10],
            "guests": guests if guests <= 30 else 30,
            "notes": notes[:2000],
        }, auth=store.api_token)

    def show_qr(self, row_id):
        v = next((x for x in self.visits if x["id"] == row_id), None)
        if v is not None:
            self.qr_ref = v["ref"]
            self.qr_tourist = v["tourist"]

    def close_qr(self):
        self.qr_ref = ""

    def close_issue(self):
        if not self.sending:
            self.issuing = False

    def set_service(self, value):
        self.service = value

    def set_quantity(self, value):
        self.quantity = value

    def set_unit_price(self, value):
        self.unit_price = value

    def set_paid_via(self, value):
        self.paid_via = value

    def set_tin(self, value):
        self.tin = value

    async def send_receipt(self, values):
        if self.sending:
            return
        if not self.connected():
            toast("Connect on the VibeKGL site page first, then issue the "
                  "receipt.", kind="warning")
            return
        self.sending = True
        try:
            qty = int(self.quantity) if self.quantity != "" else 1
            price = int(float(self.unit_price)) if self.unit_price != "" \
                else 0
            await self.ensure_on_site(self.visit_id)
            got = await http.post(API + "/peg/receipts", {
                "reference": self.visit_ref,
                "service": values["service"],
                "quantity": qty,
                "unit_price": price,
                "paid_via": self.paid_via,
                "business_name": store.business,
                "tin": self.tin.strip(),
            }, auth=store.api_token)
            number = got.get("number", "")
            total = got.get("total", qty * price)
            await self.record(number, values["service"], qty, total,
                              got.get("vat", 0), got.get("sent_to", ""))
            await self.mark_served(self.visit_id, total)
            if got.get("already", False):
                toast(f"Receipt {number} was already issued for this "
                      "booking.", kind="info")
            elif got.get("sent", False):
                toast(f"Receipt {number} emailed to "
                      f"{got.get('sent_to', '')}", kind="success")
            else:
                toast(f"Receipt {number} issued. {got.get('reason', '')}",
                      kind="warning")
            self.issuing = False
        except Exception as e:
            if e.status == 401:
                store.api_token = ""
                store.api_business = ""
                toast("Your session with the VibeKGL site ended. Connect "
                      "again on the VibeKGL site page.", kind="warning")
            elif e.status == 404:
                toast("The VibeKGL site could not find this booking, even "
                      "after sending it again. Collect bookings, then try "
                      "again.", kind="warning")
            else:
                toast(e.message, kind="danger")
        self.sending = False
        await self.load()

    async def record(self, number, service, qty, total, vat, sent_to):
        """Keep the receipt in this business's Receipts table, once."""
        if self.receipts_table == "":
            found = await workpeg.get_tables(RECEIPTS)
            self.receipts_table = found[0]["uuid"] if len(found) > 0 else ""
        if self.receipts_table == "":
            try:
                made = await workpeg.create_table({
                    "name": "Receipts",
                    "namespace": RECEIPTS,
                    "alias": RECEIPTS,
                    "permission": "760",
                    "columns": [
                        {"id": "number", "name": "Receipt", "type": "text",
                         "position": 1000, "required": True},
                        {"id": "reference", "name": "Reference",
                         "type": "text", "position": 2000,
                         "required": True},
                        {"id": "tourist_name", "name": "Tourist",
                         "type": "text", "position": 3000},
                        {"id": "service", "name": "Service", "type": "text",
                         "position": 4000},
                        {"id": "quantity", "name": "Quantity",
                         "type": "number", "position": 5000},
                        {"id": "total", "name": "Total (RWF)",
                         "type": "number", "position": 6000},
                        {"id": "vat", "name": "VAT included (RWF)",
                         "type": "number", "position": 7000},
                        {"id": "paid_via", "name": "Paid by",
                         "type": "text", "position": 8000},
                        {"id": "emailed_to", "name": "Emailed to",
                         "type": "text", "position": 9000},
                    ],
                })
                self.receipts_table = made["uuid"]
            except Exception as e:
                found = await workpeg.get_tables(RECEIPTS)  # made meanwhile?
                if len(found) == 0:
                    toast(e.message, kind="danger")
                    return
                self.receipts_table = found[0]["uuid"]
        rows = await workpeg.get_rows(self.receipts_table, limit=LIMIT)
        if any(r for r in rows if r["data"].get("number", "") == number):
            return
        top = rows[0]["position"] if len(rows) > 0 else 0
        await workpeg.add_row(self.receipts_table, {
            "data": {"number": number, "reference": self.visit_ref,
                     "tourist_name": self.visit_tourist, "service": service,
                     "quantity": qty, "total": total, "vat": vat,
                     "paid_via": self.paid_via, "emailed_to": sent_to},
            "position": top + 1000,
        })

    async def mark_served(self, row_id, total):
        """The tourist was served and paid: the booking says so."""
        row = await workpeg.get_row(self.bookings_table, row_id)
        data = {}
        for key in row["data"]:
            data[key] = row["data"][key]
        data["status"] = "visited"
        data["paid"] = True
        data["amount"] = total
        await workpeg.update_row(self.bookings_table, row_id, {"data": data})

    def bars(self, items, colors):
        """Bar geometry for a CHART_W x CHART_H canvas: 24 px above for the
        value, 28 px below for the label."""
        top = 24
        bottom = CHART_H - 28
        biggest = 0
        for item in items:
            if item["value"] > biggest:
                biggest = item["value"]
        slot = CHART_W / len(items)
        width = slot * 0.6
        out = []
        for i in range(len(items)):
            value = items[i]["value"]
            h = (value / biggest) * (bottom - top) if biggest > 0 else 0
            out.append({
                "x": i * slot + (slot - width) / 2,
                "y": bottom - h,
                "w": width,
                "h": h,
                "cx": i * slot + slot / 2,
                "fill": colors[i],
                "label": items[i]["label"],
                "value": f"{value}",
            })
        return out

    def top_five(self, totals):
        """The five largest totals, largest first, without sort keys (the
        compiler has none): pick the biggest left, five times."""
        left = [{"label": k, "value": totals[k]} for k in totals]
        out = []
        for n in range(5):
            best = -1
            for i in range(len(left)):
                if best < 0 or left[i]["value"] > left[best]["value"]:
                    best = i
            if best >= 0:
                out.append(left[best])
                left = [left[i] for i in range(len(left)) if i != best]
        return out

    def hbars(self, items):
        """Horizontal bars for a CHART_W x CHART_H canvas: 44 px a row, the
        name above its bar and the amount after it."""
        biggest = 0
        for item in items:
            if item["value"] > biggest:
                biggest = item["value"]
        span = CHART_W - 130
        out = []
        for i in range(len(items)):
            value = items[i]["value"]
            w = (value / biggest) * span if biggest > 0 else 0
            top = i * 46
            out.append({
                "label": items[i]["label"],
                "value": self.money(value),
                "w": w if w > 2 else 2,
                "ty": top + 14,
                "by": top + 20,
                "vx": (w if w > 2 else 2) + 8,
                "vy": top + 33,
            })
        return out

    def set_show_demo(self, value):
        self.show_demo = value
        self.compute(self.rows_seen)

    def open_ai(self):
        navigate(biz_url("/chats"))

    async def retry(self):
        self.loading = True
        await self.load()

    def open_tourists(self):
        navigate(biz_url("/tourists"))

    def open_bookings(self):
        navigate(biz_url("/bookings"))

    async def add_demo(self):
        """Adds the DEMO tourists and bookings this business does not have
        yet. Only rows marked DEMO are written; nothing is changed or
        removed, so running it twice adds nothing the second time."""
        if self.demo_busy or self.missing:
            return
        self.demo_busy = True
        try:
            trows = await workpeg.get_rows(self.tourists_table, limit=LIMIT)
            brows = await workpeg.get_rows(self.bookings_table, limit=LIMIT)
            have_t = [r["data"].get("name", "") for r in trows]
            have_b = [(r["data"].get("tourist_name", "") or "") + "|" +
                      (r["data"].get("visit_date", "") or "")[:10]
                      for r in brows]
            new_t = [r for r in self.demo_tourists()
                     if r["data"]["name"] not in have_t]
            new_b = [r for r in self.demo_bookings()
                     if r["data"]["tourist_name"] + "|" +
                     r["data"]["visit_date"][:10] not in have_b]
            top_t = trows[0]["position"] if len(trows) > 0 else 0
            top_b = brows[0]["position"] if len(brows) > 0 else 0
            for i in range(len(new_t)):
                new_t[i]["position"] = top_t + (i + 1) * 1000
            for i in range(len(new_b)):
                new_b[i]["position"] = top_b + (i + 1) * 1000
            if len(new_t) > 0:
                await workpeg.add_rows(self.tourists_table, new_t)
            if len(new_b) > 0:
                await workpeg.add_rows(self.bookings_table, new_b)
            if len(new_b) == 0 and len(new_t) == 0:
                toast("All the demo data is already here.", kind="info")
            else:
                toast(f"Added {len(new_b)} DEMO bookings", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.demo_busy = False
        await self.load()

    def demo_tourists(self):
        people = [
            ["Emma Schulz", "DE", "German"],
            ["Liam O'Brien", "GB", "English"],
            ["Chloe Martin", "FR", "French"],
            ["Noah Johnson", "US", "English"],
            ["Aisha Njeri", "KE", "Swahili"],
            ["Wei Zhang", "CN", "Mandarin"],
            ["Sofie de Vries", "NL", "Dutch"],
            ["Priya Nair", "IN", "English"],
        ]
        rows = []
        for i in range(len(people)):
            rows.append({
                "data": {"name": f"DEMO {people[i][0]}", "country": people[i][1],
                         "language": people[i][2], "email": "",
                         "phone": "", "notes": "DEMO"},
                "position": (i + 1) * 1000,
            })
        return rows

    def demo_bookings(self):
        now = dates.now()
        year = int(now[:4])
        month = int(now[5:7])
        # [tourist, experience, months from now, day, guests, amount,
        #  status, paid, refund_due]; month +1 is next month, so upcoming.
        plan = [
            ["Emma Schulz", "Nyamirambo food walk", -5, 6, 2, 30000,
             "visited", True, False],
            ["Liam O'Brien", "Imigongo art workshop", -5, 19, 1, 25000,
             "visited", True, False],
            ["Chloe Martin", "Kigali coffee cupping", -4, 3, 2, 24000,
             "visited", True, False],
            ["Noah Johnson", "Nyamirambo food walk", -4, 22, 3, 45000,
             "no_show", False, False],
            ["Aisha Njeri", "Basket weaving class", -3, 8, 2, 20000,
             "visited", True, False],
            ["Wei Zhang", "Mount Kigali sunrise hike", -3, 15, 4, 60000,
             "visited", True, False],
            ["Sofie de Vries", "Imigongo art workshop", -3, 27, 2, 50000,
             "cancelled", True, True],
            ["Priya Nair", "Kigali coffee cupping", -2, 4, 1, 12000,
             "visited", True, False],
            ["Emma Schulz", "Basket weaving class", -2, 12, 2, 20000,
             "visited", True, False],
            ["Liam O'Brien", "Mount Kigali sunrise hike", -2, 21, 2, 30000,
             "no_show", True, False],
            ["Chloe Martin", "Nyamirambo food walk", -1, 2, 2, 30000,
             "visited", True, False],
            ["Noah Johnson", "Kigali coffee cupping", -1, 14, 2, 24000,
             "visited", True, False],
            ["Aisha Njeri", "Imigongo art workshop", -1, 25, 1, 25000,
             "cancelled", False, False],
            ["Wei Zhang", "Nyamirambo food walk", 0, 1, 2, 30000,
             "visited", True, False],
            ["Sofie de Vries", "Basket weaving class", 0, 3, 3, 30000,
             "visited", True, False],
            ["Priya Nair", "Mount Kigali sunrise hike", 0, 5, 2, 30000,
             "no_show", False, False],
            ["Chloe Martin", "Imigongo art workshop", -1, 8, 2, 50000,
             "visited", True, False],
            ["Aisha Njeri", "Kigali coffee cupping", 0, 8, 2, 24000,
             "visited", True, False],
            ["Noah Johnson", "Imigongo art workshop", 0, 10, 1, 25000,
             "visited", False, False],
            ["Wei Zhang", "Basket weaving class", 0, 20, 2, 20000,
             "confirmed", False, False],
            ["Priya Nair", "Nyamirambo food walk", 0, 26, 3, 45000,
             "reserved", False, False],
            ["Emma Schulz", "Kigali coffee cupping", 1, 4, 2, 24000,
             "confirmed", True, False],
            ["Sofie de Vries", "Mount Kigali sunrise hike", 1, 12, 2, 30000,
             "confirmed", False, False],
            ["Liam O'Brien", "Nyamirambo food walk", 1, 9, 4, 60000,
             "reserved", False, False],
            ["Chloe Martin", "Basket weaving class", 1, 16, 1, 10000,
             "confirmed", True, False],
            ["Noah Johnson", "Imigongo art workshop", 1, 23, 2, 50000,
             "reserved", False, False],
        ]
        rows = []
        for i in range(len(plan)):
            p = plan[i]
            mm = month + p[2]
            yy = year
            if mm <= 0:
                mm += 12
                yy -= 1
            if mm > 12:
                mm -= 12
                yy += 1
            rows.append({
                "data": {
                    "tourist_name": f"DEMO {p[0]}", "experience": p[1],
                    "visit_date": f"{yy}-{mm:02d}-{p[3]:02d}T10:00:00",
                    "guests": p[4], "amount": p[5], "currency": "RWF",
                    "status": p[6], "paid": p[7], "refund_due": p[8],
                    "notes": "DEMO",
                },
                "position": (i + 1) * 1000,
            })
        return rows

    def build(self):
        return Padding(
            Column(
                Row(
                    Column(
                        Text(f"Welcome, {store.business}", variant="heading"),
                        Text("Your VibeKGL experiences in Kigali, at a glance.",
                             variant="muted"),
                        gap=4,
                    ),
                    gap=16, align="center",
                ),
                self.body(),
                Modal(self.issue_form(), open=self.issuing,
                      on_close=self.close_issue, title="Issue a receipt"),
                Modal(self.qr_body(), open=self.qr_ref != "",
                      on_close=self.close_qr, title="Checked in"),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading your dashboard...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.missing:
            return EmptyState(
                "layout-dashboard", "Set up bookings and tourists first",
                "The dashboard reads both lists. They are not set up in "
                "this business yet, or you cannot see them.",
                Button("Open bookings", on_click=self.open_bookings),
            )
        elif self.booking_count == 0 and self.tourist_count == 0:
            return EmptyState(
                "calendar-event", "No bookings yet",
                "Add your first booking, or fill both lists with demo "
                "data marked DEMO to try the dashboard.",
                self.demo_button(),
            )
        else:
            return Column(
                Row(
                    Tag("Demo data", tone="warning"),
                    Expanded(Text(self.demo_note, variant="muted")),
                    gap=8, align="center", visible=self.demo_in_view,
                ),
                Row(
                    Switch(checked=self.show_demo,
                           on_change=self.set_show_demo,
                           label="Show demo data"),
                    Spacer(),
                    self.topup_button(),
                    gap=16, align="center", visible=self.can_show_demo,
                ),
                Wrap(
                    StatCard("world", "Requests this month",
                             self.requests_month, self.requests_detail),
                    StatCard("calendar-event", "Upcoming visits",
                             self.upcoming, self.upcoming_detail),
                    StatCard("calendar-question", "Past visits to update",
                             self.to_update,
                             "Still reserved after the visit date"),
                    StatCard("cash", "Earned this month",
                             self.paid_month,
                             f"{self.receipt_count} receipts issued; "
                             "the VibeKGL site takes no payment"),
                    spacing=16,
                ),
                Wrap(
                    StatCard("coin", "Earned in total", self.earned_total,
                             self.earned_detail),
                    StatCard("calendar-dollar", "Expected from upcoming",
                             self.expected, self.expected_detail),
                    StatCard("receipt-refund", "Owed back", self.refunds,
                             f"{self.refund_count} paid bookings cancelled"),
                    spacing=16,
                ),
                Container(
                    Row(
                        Icon("sparkles", size=24),
                        Expanded(Column(
                            Text("Ask Workpeg AI about your earnings",
                                 variant="heading"),
                            Text("Turn on the Earnings report skill, then "
                                 "ask: How much did I earn this month? "
                                 "Which bookings are still unpaid? Workpeg "
                                 "AI reads your bookings and shows its "
                                 "working.", variant="caption"),
                            gap=4,
                        )),
                        Button("Ask Workpeg AI", icon="sparkles",
                               variant="outline-gray", on_click=self.open_ai),
                        gap=16, align="center",
                    ),
                    variant="card", padding=24,
                ),
                Text(f"{self.refunds} owed back on {self.refund_count} "
                     "cancelled bookings that were paid.", tone="warning",
                     visible=self.refund_count > 0),
                Text(f"Numbers cover the latest {self.booking_count} "
                     "bookings.", variant="caption", visible=self.windowed),
                Text(f"{self.demo_left_out} DEMO bookings are left out of "
                     "these numbers.", variant="caption",
                     visible=self.demo_left_out > 0),
                Wrap(
                    Container(
                        Column(
                            Text("Visits per month", variant="heading"),
                            Text("Booked visits by visit date, cancellations "
                                 "left out. The last bar is next month, "
                                 "still filling up.", variant="caption"),
                            Canvas(
                                Line(x1=0, y1=CHART_H - 28, x2=CHART_W,
                                     y2=CHART_H - 28, stroke=AXIS),
                                *[Rect(x=b["x"], y=b["y"], w=b["w"],
                                       h=b["h"], fill=b["fill"], radius=4)
                                  for b in self.month_bars],
                                *[CanvasText(b["value"], x=b["cx"],
                                             y=b["y"] - 8, fill=AXIS,
                                             font="12px sans-serif",
                                             align="center")
                                  for b in self.month_bars],
                                *[CanvasText(b["label"], x=b["cx"],
                                             y=CHART_H - 8, fill=AXIS,
                                             font="12px sans-serif",
                                             align="center")
                                  for b in self.month_bars],
                                width=CHART_W, height=CHART_H,
                            ),
                            gap=8,
                        ),
                        variant="card", padding=24, width=CHART_CARD_W,
                    ),
                    Container(
                        Column(
                            Text("Where bookings stand", variant="heading"),
                            Text(f"{self.counted} bookings. \"To update\" "
                                 "are past visits nobody marked visited, "
                                 "no-show or cancelled.", variant="caption"),
                            Canvas(
                                Line(x1=0, y1=CHART_H - 28, x2=CHART_W,
                                     y2=CHART_H - 28, stroke=AXIS),
                                *[Rect(x=b["x"], y=b["y"], w=b["w"],
                                       h=b["h"], fill=b["fill"], radius=4)
                                  for b in self.status_bars],
                                *[CanvasText(b["value"], x=b["cx"],
                                             y=b["y"] - 8, fill=AXIS,
                                             font="12px sans-serif",
                                             align="center")
                                  for b in self.status_bars],
                                *[CanvasText(b["label"], x=b["cx"],
                                             y=CHART_H - 8, fill=AXIS,
                                             font="12px sans-serif",
                                             align="center")
                                  for b in self.status_bars],
                                width=CHART_W, height=CHART_H,
                            ),
                            gap=8,
                        ),
                        variant="card", padding=24, width=CHART_CARD_W,
                    ),
                    Container(
                        Column(
                            Text("Revenue by experience", variant="heading"),
                            Text("What each experience brought in: bookings "
                                 "marked paid, refunds left out. The five "
                                 "largest.", variant="caption"),
                            Text("Nothing marked paid yet.", variant="muted",
                                 visible=len(self.revenue_bars) == 0),
                            Canvas(
                                *[CanvasText(b["label"], x=0, y=b["ty"],
                                             fill=AXIS,
                                             font="12px sans-serif",
                                             align="left")
                                  for b in self.revenue_bars],
                                *[Rect(x=0, y=b["by"], w=b["w"], h=16,
                                       fill="#16a34a", radius=4)
                                  for b in self.revenue_bars],
                                *[CanvasText(b["value"], x=b["vx"],
                                             y=b["vy"], fill=AXIS,
                                             font="12px sans-serif",
                                             align="left")
                                  for b in self.revenue_bars],
                                width=CHART_W, height=CHART_H,
                            ),
                            gap=8,
                        ),
                        variant="card", padding=24, width=CHART_CARD_W,
                    ),
                    spacing=16,
                ),
                Container(
                    Column(
                        Text("Visits & receipts", variant="heading"),
                        Text("Bookings from the VibeKGL site, by the "
                             "reference the tourist was given. Check them "
                             "in when they arrive, so they can review the "
                             "visit; issue the receipt once served, and the "
                             "VibeKGL site emails it when email is set up.",
                             variant="caption"),
                        self.connect_hint(),
                        self.visits_table(),
                        gap=16,
                    ),
                    variant="card", padding=24,
                ),
                gap=24,
            )

    def connect_hint(self):
        if self.connected():
            return Row(
                Icon("circle-check", size=16),
                Text("Connected: receipts can be issued here.",
                     variant="muted"),
                gap=8, align="center",
            )
        else:
            return Row(
                Icon("plug-connected", size=16),
                Expanded(Text("Connect on the VibeKGL site page to email "
                              "receipts.", variant="muted")),
                Button("Open VibeKGL site", variant="outline-gray", size="sm",
                       on_click=self.open_sync),
                gap=8, align="center",
            )

    def visits_table(self):
        if len(self.visits) == 0:
            return Text("No bookings from the VibeKGL site yet. When tourists "
                        "book there, they appear here with their reference.",
                        variant="muted")
        else:
            return Table(
                TableHeader(
                    TableCell(title="Reference"),
                    TableCell(title="Tourist"),
                    TableCell(title="Experience"),
                    TableCell(title="Visit"),
                    TableCell(title="Status"),
                    TableCell(title="Check-in and receipt"),
                ),
                *[TableRow(
                    TableCell(Text(v["ref"], variant="code")),
                    TableCell(Text(v["tourist"], weight="medium")),
                    TableCell(Text(v["experience"])),
                    TableCell(Text(dates.format(v["visit"], "medium"),
                                   variant="muted")),
                    TableCell(StatusTag(v["status"])),
                    TableCell(
                        Row(
                            Button("Check in", variant="outline-gray",
                                   size="sm", icon="user-check",
                                   visible=v["status"] != "visited"
                                   and v["number"] == "",
                                   on_click=lambda: self.check_in(v["id"])),
                            Button("", variant="ghost-gray", size="sm",
                                   icon="qrcode",
                                   aria_label="Show the review QR code",
                                   visible=v["status"] == "visited",
                                   on_click=lambda: self.show_qr(v["id"])),
                            Tag(v["number"], tone="success",
                                visible=v["number"] != ""),
                            Button("Issue receipt", variant="outline-gray",
                                   size="sm", icon="receipt",
                                   visible=v["number"] == "",
                                   on_click=lambda: self.open_issue(v["id"])),
                            gap=8,
                        ),
                    ),
                ) for v in self.visits],
                search="Search references",
                sortable=True,
                page_size=10,
            )

    def qr_body(self):
        return Column(
            Text(f"{self.qr_tourist} is checked in. Let them scan this code "
                 "to rate the visit; it is optional for them.",
                 variant="muted"),
            Center(
                Image(f"{API}/public/review-qr/{self.qr_ref}.png",
                      alt=f"QR code to review visit {self.qr_ref}",
                      width=240, height=240),
            ),
            Text(f"Reference {self.qr_ref}", variant="caption"),
            Row(Spacer(), Button("Done", on_click=self.close_qr)),
            gap=16,
        )

    def send_button(self):
        if self.sending:
            return Button("Sending...", disabled=True)
        else:
            return Button("Issue and email", icon="send", kind="submit")

    def issue_form(self):
        return Form(
            Text(f"{self.visit_tourist}, reference {self.visit_ref}",
                 variant="muted"),
            Field("service",
                  TextInput(value=self.service, on_change=self.set_service),
                  label="Service", validators=[required]),
            Field("quantity",
                  TextInput(value=self.quantity, on_change=self.set_quantity,
                            type="number"),
                  label="Quantity", validators=[required, numeric]),
            Field("unit_price",
                  MoneyInput(value=self.unit_price,
                             on_change=self.set_unit_price, currency="RWF"),
                  label="Price each, VAT included", validators=[required]),
            Select(options=[
                {"value": "cash", "label": "Cash"},
                {"value": "momo", "label": "MTN MoMo"},
                {"value": "card", "label": "Card"},
            ], value=self.paid_via, on_change=self.set_paid_via,
                label="Paid by"),
            Input(TextInput(value=self.tin, on_change=self.set_tin),
                  label="Your TIN (optional)",
                  hint="9 digits; printed on the receipt."),
            Text("This is your business's receipt, not an EBM tax invoice.",
                 variant="caption"),
            Row(
                Spacer(),
                Button("Cancel", variant="outline-gray",
                       on_click=self.close_issue),
                self.send_button(),
                gap=8,
            ),
            on_submit=self.send_receipt,
        )

    def topup_button(self):
        if self.demo_busy:
            return Button("Adding demo data...", variant="outline-gray",
                          size="sm", disabled=True)
        else:
            return Button("Add missing demo bookings", variant="outline-gray",
                          size="sm", icon="database-plus",
                          on_click=self.add_demo)

    def demo_button(self):
        if self.demo_busy:
            return Button("Adding demo data...", disabled=True)
        else:
            return Button("Add demo data", icon="database-plus",
                          on_click=self.add_demo)
