"""Home: the host's dashboard. Headline numbers and two charts over the
bookings table, all computed in handlers into State; build() only draws.
"Add demo data" fills empty tables on request, never on load."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Text, Button,
    Canvas, Rect, Line, CanvasText, biz_url, dates, navigate,
    on_table_change, set_title, store, toast, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, StatCard

TOURISTS = "tourists"
BOOKINGS = "bookings"
LIMIT = 1000                   # the window of bookings the numbers cover
CHART_W = 480
CHART_H = 240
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
    revenue_month = State("0")
    upcoming = State("0")
    no_show_rate = State("0%")
    no_show_detail = State("")
    refunds = State("0")
    refund_count = State(0)
    revenue_bars = State([])       # [{x, y, w, h, fill, label, value}]
    status_bars = State([])
    demo_busy = State(False)

    async def on_mount(self):
        store.page_title = "Home"
        set_title("Home")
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
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    def money(self, n):
        return f"RWF {n:,.0f}"

    def short(self, n):
        if n >= 1000000:
            return f"{n / 1000000:.1f}M"
        elif n >= 1000:
            return f"{n / 1000:.0f}k"
        else:
            return f"{n:.0f}"

    def compute(self, rows):
        now = dates.now()
        this_month = now[:7]
        revenue = 0
        upcoming = 0
        visited = 0
        no_show = 0
        refunds = 0
        refund_count = 0
        counts = {"reserved": 0, "confirmed": 0, "visited": 0,
                  "no_show": 0, "cancelled": 0}
        by_month = {}
        for r in rows:
            d = r["data"]
            status = d.get("status", "reserved")
            amount = d.get("amount", 0) or 0
            when = d["visit_date"]
            if status in counts:
                counts[status] += 1
            if status == "visited":
                visited += 1
            if status == "no_show":
                no_show += 1
            if status in ["reserved", "confirmed"] and when >= now:
                upcoming += 1
            if d.get("paid", False) and status != "cancelled":
                month = when[:7]
                by_month[month] = by_month.get(month, 0) + amount
                if month == this_month:
                    revenue += amount
            if d.get("refund_due", False):
                refunds += amount
                refund_count += 1
        self.revenue_month = self.money(revenue)
        self.upcoming = f"{upcoming}"
        self.refunds = self.money(refunds)
        self.refund_count = refund_count
        finished = visited + no_show
        if finished > 0:
            self.no_show_rate = f"{no_show * 100 / finished:.0f}%"
            self.no_show_detail = f"{no_show} of {finished} finished visits"
        else:
            self.no_show_rate = "0%"
            self.no_show_detail = "No finished visits yet"

        # Revenue for this month and the five before it, oldest first.
        names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug",
                 "Sep", "Oct", "Nov", "Dec"]
        year = int(now[:4])
        month = int(now[5:7])
        months = []
        for i in range(6):
            mm = month - 5 + i
            yy = year
            if mm <= 0:
                mm += 12
                yy -= 1
            key = f"{yy}-{mm:02d}"
            months.append({"label": names[mm - 1],
                           "value": by_month.get(key, 0)})
        self.revenue_bars = self.bars(months, ["#2563eb", "#2563eb",
                                               "#2563eb", "#2563eb",
                                               "#2563eb", "#2563eb"],
                                      True)
        self.status_bars = self.bars([
            {"label": "Reserved", "value": counts["reserved"]},
            {"label": "Confirmed", "value": counts["confirmed"]},
            {"label": "Visited", "value": counts["visited"]},
            {"label": "No-show", "value": counts["no_show"]},
            {"label": "Cancelled", "value": counts["cancelled"]},
        ], ["#3b82f6", "#8b5cf6", "#16a34a", "#d97706", "#dc2626"], False)

    def bars(self, items, colors, is_money):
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
                "value": self.short(value) if is_money else f"{value}",
            })
        return out

    async def retry(self):
        self.loading = True
        await self.load()

    def open_tourists(self):
        navigate(biz_url("/tourists"))

    def open_bookings(self):
        navigate(biz_url("/bookings"))

    async def add_demo(self):
        if self.demo_busy or self.missing:
            return
        self.demo_busy = True
        try:
            # Look again: only ever fill tables that are still empty.
            t = await workpeg.get_rows(self.tourists_table, limit=1)
            b = await workpeg.get_rows(self.bookings_table, limit=1)
            if len(t) > 0 or len(b) > 0:
                toast("Your tables already hold data; demo data is only "
                      "added to empty ones.", kind="warning")
            else:
                await workpeg.add_rows(self.tourists_table,
                                       self.demo_tourists())
                await workpeg.add_rows(self.bookings_table,
                                       self.demo_bookings())
                toast("Demo data added", kind="success")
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
                "data": {"name": people[i][0], "country": people[i][1],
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
            ["Emma Schulz", "Kigali coffee cupping", 1, 4, 2, 24000,
             "confirmed", True, False],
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
                    "tourist_name": p[0], "experience": p[1],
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
                        Text("Your Kigali experiences at a glance.",
                             variant="muted"),
                        gap=4,
                    ),
                    gap=16, align="center",
                ),
                self.body(),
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
                Wrap(
                    StatCard("cash", "Revenue this month",
                             self.revenue_month,
                             "Paid bookings, cancellations left out"),
                    StatCard("calendar-event", "Upcoming bookings",
                             self.upcoming, "Reserved or confirmed, ahead"),
                    StatCard("user-x", "No-show rate", self.no_show_rate,
                             self.no_show_detail),
                    StatCard("receipt-refund", "Refunds owed", self.refunds,
                             f"{self.refund_count} cancelled paid bookings"),
                    spacing=16,
                ),
                Text(f"Numbers cover the latest {self.booking_count} "
                     "bookings.", variant="caption", visible=self.windowed),
                Wrap(
                    Container(
                        Column(
                            Text("Revenue per month", variant="heading"),
                            Text("Paid, not cancelled, by visit month (RWF)",
                                 variant="caption"),
                            Canvas(
                                Line(x1=0, y1=CHART_H - 28, x2=CHART_W,
                                     y2=CHART_H - 28, stroke=AXIS),
                                *[Rect(x=b["x"], y=b["y"], w=b["w"],
                                       h=b["h"], fill=b["fill"], radius=4)
                                  for b in self.revenue_bars],
                                *[CanvasText(b["value"], x=b["cx"],
                                             y=b["y"] - 8, fill=AXIS,
                                             font="12px sans-serif",
                                             align="center")
                                  for b in self.revenue_bars],
                                *[CanvasText(b["label"], x=b["cx"],
                                             y=CHART_H - 8, fill=AXIS,
                                             font="12px sans-serif",
                                             align="center")
                                  for b in self.revenue_bars],
                                width=CHART_W, height=CHART_H,
                            ),
                            gap=8,
                        ),
                        variant="card", padding=24,
                    ),
                    Container(
                        Column(
                            Text("Bookings by status", variant="heading"),
                            Text(f"All {self.booking_count} bookings",
                                 variant="caption"),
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
                        variant="card", padding=24,
                    ),
                    spacing=16,
                ),
                gap=24,
            )

    def demo_button(self):
        if self.demo_busy:
            return Button("Adding demo data...", disabled=True)
        else:
            return Button("Add demo data", icon="database-plus",
                          on_click=self.add_demo)
