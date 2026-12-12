"""The bookings list: find this business's table, show a window of its rows,
filter them by status and add one. Every state is drawn: loading, error,
not set up, empty, nothing matching the filter, and the table itself.

Live bookings: once an owner or admin allows the "live_bookings" permission,
the VibeKGL API adds each tourist's request to this table the moment it is
sent. on_table_change redraws the list, and a new row from the VibeKGL site
is announced with a toast."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Spacer, Expanded, Text, Button,
    Pill, Tag, Container, Icon,
    Table, TableHeader, TableRow, TableCell, Modal, Form, Field, Input,
    TextInput, TextArea, MoneyInput, DateTimeInput, Switch, biz_url, dates,
    navigate, on_table_change, set_title, store, toast, workpeg, required,
    numeric,
)

from components import (
    EmptyState, ErrorState, LoadingState, PageHeader, StatusSelect,
    StatusTag,
)

TABLE_NAMESPACE = "bookings"
PAGE = 100
LIVE = "live_bookings"      # the inbound permission in workpeg.json
WEB_MARK = "web:"           # notes of a booking that came from the VibeKGL site


class BookingsPage(App):
    table = State("")          # per page: a table uuid belongs to ONE business
    rows = State([])
    shown = State([])          # rows after the filter, derived in handlers
    view = State("all")        # all, upcoming, visited, no_show, cancelled
    limit = State(100)
    more = State(False)
    loading = State(True)
    ready = State(False)
    needs_setup = State(False)
    setting_up = State(False)
    error = State("")
    adding = State(False)
    saving = State(False)
    tourist_name = State("")
    experience = State("")
    visit_date = State(None)
    guests = State("1")
    amount = State("")
    status = State("reserved")
    paid = State(False)
    notes = State("")
    live = State("")           # allowed, denied, not_set, unavailable, or ""
    asking = State(False)
    seen = State([])           # row ids already on screen, to spot new ones

    async def on_mount(self):
        store.page_title = "Bookings"
        set_title("Bookings")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()
        self.live = await workpeg.permission_status(LIVE)

    async def changed(self, event):
        await self.load()

    def announce(self, rows):
        """A toast for each row from the VibeKGL site that was not on screen."""
        if len(self.seen) > 0:
            fresh = [r for r in rows if r["id"] not in self.seen
                     and WEB_MARK in (r["data"].get("notes", "") or "")]
            for r in fresh:
                toast(f"New booking: {r['data']['tourist_name']}, "
                      f"{r['data']['experience']}", kind="success")
        self.seen = [r["id"] for r in rows]

    async def turn_on_live(self):
        if self.asking:
            return
        self.asking = True
        word = await workpeg.request_permission(LIVE)
        if word == "allowed":
            self.live = "allowed"
            toast("Live bookings are on", kind="success")
        elif word == "needs_admin":
            toast("Ask an owner or admin to turn on live bookings.",
                  kind="warning")
        elif word == "denied":
            self.live = "denied"
        elif word == "unavailable":
            self.live = "unavailable"
        self.asking = False

    async def find_table(self):
        tables = await workpeg.get_tables(TABLE_NAMESPACE)
        if len(tables) > 0:
            self.table = tables[0]["uuid"]
        else:
            self.table = ""
        self.ready = self.table != ""
        self.needs_setup = not self.ready

    async def load(self):
        try:
            if self.table == "":
                await self.find_table()
            if self.table != "":
                rows = await workpeg.get_rows(self.table, limit=self.limit)
                self.announce(rows)
                self.rows = rows
                self.more = len(rows) == self.limit
                self.apply_filter()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    def apply_filter(self):
        today = dates.now()
        if self.view == "upcoming":
            self.shown = [
                r for r in self.rows
                if r["data"].get("status", "reserved") in
                ["reserved", "confirmed"]
                and r["data"]["visit_date"] >= today
            ]
        elif self.view == "all":
            self.shown = self.rows
        else:
            self.shown = [r for r in self.rows
                          if r["data"].get("status", "reserved") == self.view]

    def show_all(self):
        self.view = "all"
        self.apply_filter()

    def show_upcoming(self):
        self.view = "upcoming"
        self.apply_filter()

    def show_visited(self):
        self.view = "visited"
        self.apply_filter()

    def show_no_show(self):
        self.view = "no_show"
        self.apply_filter()

    def show_cancelled(self):
        self.view = "cancelled"
        self.apply_filter()

    async def retry(self):
        self.loading = True
        await self.load()

    async def show_more(self):
        self.limit += PAGE
        await self.load()

    async def set_up(self):
        if self.setting_up or not self.needs_setup:
            return
        self.setting_up = True
        try:
            made = await workpeg.create_table({
                "name": "Bookings",
                "namespace": TABLE_NAMESPACE,
                "alias": TABLE_NAMESPACE,
                "permission": "760",
                "columns": [
                    {"id": "tourist_name", "name": "Tourist",
                     "type": "text", "position": 1000, "required": True},
                    {"id": "experience", "name": "Experience",
                     "type": "text", "position": 2000, "required": True},
                    {"id": "visit_date", "name": "Visit date",
                     "type": "datetime", "position": 3000,
                     "required": True},
                    {"id": "guests", "name": "Guests", "type": "number",
                     "position": 4000, "options": {"min": 1}},
                    {"id": "amount", "name": "Amount", "type": "number",
                     "position": 5000, "options": {"min": 0}},
                    {"id": "currency", "name": "Currency",
                     "type": "currency", "position": 6000},
                    {"id": "status", "name": "Status",
                     "type": "mutable_select", "position": 7000,
                     "options": {"choices": [
                         {"ref": "reserved", "tag": "Reserved"},
                         {"ref": "confirmed", "tag": "Confirmed"},
                         {"ref": "visited", "tag": "Visited"},
                         {"ref": "no_show", "tag": "No-show"},
                         {"ref": "cancelled", "tag": "Cancelled"},
                     ]}},
                    {"id": "paid", "name": "Paid", "type": "boolean",
                     "position": 8000},
                    {"id": "refund_due", "name": "Refund due",
                     "type": "boolean", "position": 9000},
                    {"id": "notes", "name": "Notes", "type": "text",
                     "position": 10000},
                ],
            })
            self.table = made["uuid"]
            self.ready = True
            self.needs_setup = False
        except Exception as e:
            await self.find_table()        # someone else may have made it
            if self.table == "":
                toast(e.message, kind="danger")
        self.setting_up = False

    def open_add(self):
        self.tourist_name = ""
        self.experience = ""
        self.visit_date = None
        self.guests = "1"
        self.amount = ""
        self.status = "reserved"
        self.paid = False
        self.notes = ""
        self.adding = True

    def close_add(self):
        self.adding = False

    def set_tourist_name(self, value):
        self.tourist_name = value

    def set_experience(self, value):
        self.experience = value

    def set_visit_date(self, value):
        self.visit_date = value

    def set_guests(self, value):
        self.guests = value

    def set_amount(self, value):
        self.amount = value

    def set_status(self, value):
        self.status = value

    def set_paid(self, value):
        self.paid = value

    def set_notes(self, value):
        self.notes = value

    async def save(self, values):
        if self.saving or not self.ready:
            return
        self.saving = True
        top = self.rows[0]["position"] if len(self.rows) > 0 else 0
        guests = int(self.guests) if self.guests != "" else 1
        amount = float(self.amount) if self.amount != "" else 0
        try:
            await workpeg.add_row(self.table, {
                "data": {
                    "tourist_name": values["tourist_name"],
                    "experience": values["experience"],
                    "visit_date": values["visit_date"],
                    "guests": guests,
                    "amount": amount,
                    "currency": "RWF",
                    "status": self.status,
                    "paid": self.paid,
                    "refund_due": False,
                    "notes": self.notes,
                },
                "position": top + 1000,
            })
            self.adding = False
            toast("Booking added", kind="success")
            await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.saving = False

    def reference(self, notes):
        """The reference the tourist was given: the first 8 characters of
        the request id after "web:". Bookings added here have none."""
        if notes[:4] == WEB_MARK:
            return notes[4:12].upper()
        return ""

    def open_booking(self, row_id):
        navigate(biz_url(f"/bookings/{row_id}"))

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Bookings", "Who is coming, when, and what they paid.",
                    Button("New booking", icon="plus", on_click=self.open_add,
                           visible=self.ready and len(self.rows) > 0),
                ),
                self.live_card(),
                self.body(),
                Modal(self.add_form(), open=self.adding,
                      on_close=self.close_add, title="New booking"),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading bookings...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.needs_setup and self.setting_up:
            return EmptyState(
                "calendar-event", "Setting up bookings",
                "Creating the list for this business.",
                Button("Setting up...", disabled=True),
            )
        elif self.needs_setup:
            return EmptyState(
                "calendar-event", "No booking list here yet",
                "It is not set up in this business, or you cannot see it.",
                Button("Set up bookings", on_click=self.set_up),
            )
        elif len(self.rows) == 0:
            return EmptyState(
                "calendar-event", "No bookings yet",
                "Add the first visit a tourist has reserved with you.",
                Button("New booking", icon="plus", on_click=self.open_add),
            )
        else:
            return Column(
                Wrap(
                    Pill("All", selected=self.view == "all",
                         on_click=self.show_all),
                    Pill("Upcoming", selected=self.view == "upcoming",
                         on_click=self.show_upcoming),
                    Pill("Visited", selected=self.view == "visited",
                         on_click=self.show_visited),
                    Pill("No-show", selected=self.view == "no_show",
                         on_click=self.show_no_show),
                    Pill("Cancelled", selected=self.view == "cancelled",
                         on_click=self.show_cancelled),
                    spacing=8,
                ),
                self.list_or_none(),
                gap=16,
            )

    def live_card(self):
        if not self.ready or self.live == "":
            return Text("", visible=False)
        elif self.live == "allowed":
            return Row(
                Icon("broadcast", size=16),
                Text("Live: bookings from the VibeKGL site appear here the "
                     "moment tourists send them.", variant="muted"),
                gap=8, align="center",
            )
        elif self.live == "denied":
            return Text("Live bookings are off. An owner or admin can turn "
                        "them on in Settings, Permissions. Until then, use "
                        "Collect bookings on the VibeKGL site page.",
                        variant="muted")
        elif self.live == "unavailable":
            return Text("Live bookings are not available here yet. Use "
                        "Collect bookings on the VibeKGL site page.",
                        variant="muted")
        else:
            return Container(
                Row(
                    Icon("broadcast", size=20),
                    Expanded(
                        Column(
                            Text("Get bookings live", weight="semibold"),
                            Text("Let the VibeKGL site add each tourist's "
                                 "booking here as soon as it is sent. No "
                                 "more collecting by hand.", variant="muted"),
                            gap=4,
                        ),
                    ),
                    self.live_button(),
                    gap=16, align="center",
                ),
                variant="card", padding=16,
            )

    def live_button(self):
        if self.asking:
            return Button("Asking...", variant="outline-gray", disabled=True)
        else:
            return Button("Turn on live bookings", variant="outline-gray",
                          icon="broadcast", on_click=self.turn_on_live)

    def list_or_none(self):
        if len(self.shown) == 0:
            return EmptyState(
                "filter", "No bookings match this filter",
                "Pick another filter to see the rest.",
                Button("Show all", variant="outline-gray",
                       on_click=self.show_all),
            )
        else:
            return Table(
                TableHeader(
                    TableCell(title="Reference"),
                    TableCell(title="Tourist"),
                    TableCell(title="Experience"),
                    TableCell(title="Visit"),
                    TableCell(title="Guests"),
                    TableCell(title="Amount (RWF)"),
                    TableCell(title="Status"),
                    TableCell(title="Source"),
                    TableCell(title=""),
                ),
                *[TableRow(
                    TableCell(Text(self.reference(r["data"].get("notes", "")
                                                  or ""),
                                   variant="code")),
                    TableCell(Text(r["data"]["tourist_name"],
                                   weight="medium")),
                    TableCell(Text(r["data"]["experience"])),
                    TableCell(Text(dates.format(r["data"]["visit_date"],
                                                "medium"),
                                   variant="muted")),
                    TableCell(Text(f"{r['data'].get('guests', 1)}",
                                   variant="muted")),
                    TableCell(Text(f"{r['data'].get('amount', 0):,.0f}")),
                    TableCell(StatusTag(r["data"].get("status",
                                                      "reserved"))),
                    TableCell(Tag("VibeKGL site", tone="info",
                                  visible=WEB_MARK in (r["data"].get(
                                      "notes", "") or ""))),
                    TableCell(
                        Button("", icon="chevron-right", variant="ghost-gray",
                               aria_label="Open booking",
                               on_click=lambda: self.open_booking(r["id"])),
                        align="end",
                    ),
                ) for r in self.shown],
                search="Search bookings",
                sortable=True,
                page_size=25,
                footer=self.footer(),
            )

    def footer(self):
        if self.more:
            return Row(
                Text(f"Showing the first {len(self.rows)}",
                     variant="caption"),
                Spacer(),
                Button("Show more", variant="outline-gray", size="sm",
                       on_click=self.show_more),
                align="center",
            )
        else:
            return Text(f"{len(self.shown)} of {len(self.rows)} bookings",
                        variant="caption")

    def submit_button(self):
        if self.saving:
            return Button("Adding...", disabled=True)
        else:
            return Button("Add booking", kind="submit")

    def add_form(self):
        return Form(
            Field("tourist_name",
                  TextInput(value=self.tourist_name,
                            on_change=self.set_tourist_name, autofocus=True),
                  label="Tourist", validators=[required]),
            Field("experience",
                  TextInput(value=self.experience,
                            on_change=self.set_experience),
                  label="Experience", validators=[required]),
            Field("visit_date",
                  DateTimeInput(value=self.visit_date,
                                on_change=self.set_visit_date),
                  label="Visit date", validators=[required]),
            Field("guests",
                  TextInput(value=self.guests, on_change=self.set_guests,
                            type="number"),
                  label="Guests", validators=[numeric]),
            Input(MoneyInput(value=self.amount, on_change=self.set_amount,
                             currency="RWF"),
                  label="Amount"),
            StatusSelect(self.status, self.set_status),
            Switch(checked=self.paid, on_change=self.set_paid,
                   label="Paid"),
            Input(TextArea(value=self.notes, on_change=self.set_notes,
                           rows=3),
                  label="Notes"),
            Row(
                Spacer(),
                Button("Cancel", variant="outline-gray",
                       on_click=self.close_add),
                self.submit_button(),
                gap=8,
            ),
            on_submit=self.save,
        )
