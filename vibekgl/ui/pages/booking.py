"""One booking: read it, mark it visited or a no-show, cancel it after
asking (a paid booking then owes a refund), edit it, or delete it.

A booking from the VibeKGL site keeps its origin at the head of Notes:
"web:<request id> From the public site. <email> <phone>", then anything
the tourist or host added. Collect bookings, check-in and receipts find the
booking by that head, so this page shows it as a reference and contact
details, lets the host edit only the rest, and writes the head back
unchanged."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, ConstrainedBox,
    Expanded, Spacer, Text, Button, Input, TextInput, TextArea, MoneyInput,
    Switch, Divider, Link, Modal, Tag, Icon, SizedBox, biz_url, dates, navigate, route,
    set_title, store, toast, workpeg,
)

from components import ErrorState, LoadingState, StatusSelect, StatusTag

TABLE_NAMESPACE = "bookings"


class BookingPage(App):
    table = State("")
    booking_id = State(0)
    row = State({})
    loading = State(True)
    error = State("")
    guests = State("1")
    amount = State("")
    status = State("reserved")
    paid = State(False)
    refund_due = State(False)
    was_paid = State(False)    # what the server holds, for the cancel note
    notes = State("")          # the editable part of Notes
    web_head = State("")       # "web:..." origin, kept as it is on save
    web_ref = State("")        # the reference the tourist was given
    web_email = State("")
    web_phone = State("")
    web_whatsapp = State("")   # https://wa.me/<digits>, or ""
    saving = State(False)
    cancelling = State(False)
    confirming = State(False)
    deleting = State(False)

    async def on_mount(self):
        store.page_title = "Booking"
        # route.* is a live read of the URL: capture it before any await.
        self.booking_id = int(route.booking_id)
        try:
            tables = await workpeg.get_tables(TABLE_NAMESPACE)
            if len(tables) == 0:
                self.error = ("This business has no booking list, or you "
                              "cannot see it.")
            else:
                self.table = tables[0]["uuid"]
                self.show(await workpeg.get_row(self.table, self.booking_id))
        except Exception as e:
            self.error = e.message
        self.loading = False

    def show(self, row):
        self.row = row
        self.guests = f"{row['data'].get('guests', 1)}"
        self.amount = f"{row['data'].get('amount', 0)}"
        self.status = row["data"].get("status", "reserved")
        self.paid = row["data"].get("paid", False)
        self.refund_due = row["data"].get("refund_due", False)
        self.was_paid = row["data"].get("paid", False)
        self.split_notes(row["data"].get("notes", "") or "")
        set_title(row["data"]["tourist_name"] + " - " +
                  row["data"]["experience"])

    def split_notes(self, notes):
        """Part a public-site head from the rest of Notes. Written without
        .split() or .find(), which the compiler does not offer."""
        self.web_head = ""
        self.web_ref = ""
        self.web_email = ""
        self.web_phone = ""
        self.web_whatsapp = ""
        self.notes = notes
        if notes[:4] != "web:":
            return
        start = -1
        for i in range(4, len(notes) - 12):
            if start < 0 and notes[i:i + 13] == " public site.":
                start = i + 13
        if start < 0:
            return
        rest = notes[start:].strip()
        cut = -1
        for i in range(len(rest) - 1):
            if cut < 0 and rest[i:i + 2] == ". ":
                cut = i
        contact = rest
        extra = ""
        if cut >= 0:
            contact = rest[:cut].strip()
            extra = rest[cut + 2:].strip()
        elif rest[-1:] == ".":
            contact = rest[:-1].strip()
        self.web_head = notes[:start] + (f" {contact}" if contact != ""
                                         else "")
        self.web_ref = notes[4:12].upper()
        self.notes = extra
        space = -1
        for i in range(len(contact)):
            if space < 0 and contact[i] == " ":
                space = i
        first = contact if space < 0 else contact[:space]
        second = "" if space < 0 else contact[space + 1:].strip()
        if "@" in first:
            self.web_email = first
            self.web_phone = second
        else:
            self.web_phone = contact
        digits = ""
        for i in range(len(self.web_phone)):
            if self.web_phone[i] in "0123456789":
                digits = digits + self.web_phone[i]
        if len(digits) >= 9:
            self.web_whatsapp = f"https://wa.me/{digits}"

    def joined_notes(self):
        """Notes as stored: the public-site head, then the host's text."""
        extra = self.notes.strip()
        if self.web_head == "":
            return self.notes
        elif extra == "":
            return self.web_head
        else:
            return f"{self.web_head}. {extra}"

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

    async def write(self, changes, message):
        """Send every column back with *changes* applied; restore the
        server's row when the write fails."""
        if self.saving:
            return
        self.saving = True
        before = self.row
        data = {}
        for key in self.row["data"]:
            data[key] = self.row["data"][key]
        for key in changes:
            data[key] = changes[key]
        try:
            self.show(await workpeg.update_row(
                self.table, self.booking_id, {"data": data}))
            toast(message, kind="success")
        except Exception as e:
            self.show(before)
            toast(e.message, kind="danger")
        self.saving = False

    async def save(self):
        guests = int(self.guests) if self.guests != "" else 1
        amount = float(self.amount) if self.amount != "" else 0
        await self.write({
            "guests": guests, "amount": amount, "status": self.status,
            "paid": self.paid, "notes": self.joined_notes(),
        }, "Saved")

    async def mark_visited(self):
        await self.write({"status": "visited"}, "Marked visited")

    async def mark_no_show(self):
        await self.write({"status": "no_show"}, "Marked as a no-show")

    def ask_cancel(self):
        self.cancelling = True

    def keep_booking(self):
        self.cancelling = False

    async def cancel_booking(self):
        # A booking already paid for now owes the tourist a refund.
        await self.write({
            "status": "cancelled",
            "refund_due": self.row["data"].get("paid", False),
        }, "Booking cancelled")
        self.cancelling = False

    async def settle_refund(self):
        await self.write({"refund_due": False}, "Refund marked as paid")

    def ask_delete(self):
        self.confirming = True

    def cancel_delete(self):
        self.confirming = False

    async def remove(self):
        if self.deleting:
            return
        self.deleting = True
        try:
            await workpeg.delete_row(self.table, self.booking_id)
            self.confirming = False
            toast("Booking deleted", kind="success")
            navigate(biz_url("/bookings"))
        except Exception as e:
            toast(e.message, kind="danger")
        self.deleting = False

    def back(self):
        navigate(biz_url("/bookings"))

    def build(self):
        if self.loading:
            return LoadingState("Loading booking...")
        elif self.error != "":
            return Padding(
                ErrorState(
                    self.error,
                    Button("Back to bookings", variant="outline-gray",
                           icon="arrow-left", on_click=self.back),
                ),
                all=24,
            )
        else:
            return Padding(
                ConstrainedBox(
                    Column(
                        Link("Bookings", href=biz_url("/bookings"),
                             icon="arrow-left"),
                        Row(
                            Expanded(
                                Column(
                                    Row(
                                        Text(self.row["data"]["tourist_name"],
                                             variant="heading"),
                                        StatusTag(
                                            self.row["data"].get(
                                                "status", "reserved")),
                                        Tag("Refund due", tone="critical",
                                            visible=self.refund_due),
                                        align="center", gap=8,
                                    ),
                                    Text(self.row["data"]["experience"] +
                                         ", " + dates.format(
                                             self.row["data"]["visit_date"],
                                             "medium"),
                                         variant="muted"),
                                    gap=4,
                                ),
                            ),
                            Button("Delete", variant="ghost-gray",
                                   error=True, icon="trash",
                                   on_click=self.ask_delete),
                            align="center", gap=16,
                        ),
                        Wrap(
                            Button("Mark visited", variant="outline-gray",
                                   icon="circle-check",
                                   on_click=self.mark_visited),
                            Button("Mark no-show", variant="outline-gray",
                                   icon="user-x",
                                   on_click=self.mark_no_show),
                            Button("Cancel booking", variant="outline-gray",
                                   error=True, icon="calendar-x",
                                   on_click=self.ask_cancel),
                            Button("Refund paid", variant="outline-gray",
                                   icon="cash", on_click=self.settle_refund,
                                   visible=self.refund_due),
                            spacing=8,
                        ),
                        self.origin_card(),
                        Container(
                            Column(
                                Text("Details", weight="semibold"),
                                Divider(),
                                Input(
                                    TextInput(value=self.guests,
                                              on_change=self.set_guests,
                                              type="number"),
                                    label="Guests",
                                ),
                                Input(
                                    MoneyInput(value=self.amount,
                                               on_change=self.set_amount,
                                               currency="RWF"),
                                    label="Amount",
                                ),
                                StatusSelect(self.status, self.set_status),
                                Switch(checked=self.paid,
                                       on_change=self.set_paid,
                                       label="Paid"),
                                Input(
                                    TextArea(value=self.notes,
                                             on_change=self.set_notes,
                                             rows=4),
                                    label="Notes",
                                ),
                                Row(Spacer(), self.save_button()),
                                gap=16,
                            ),
                            variant="card", padding=24,
                        ),
                        Modal(
                            Column(
                                Text("This booking is paid, so it will be "
                                     "marked as owing the tourist a refund.",
                                     visible=self.was_paid),
                                Text("The visit will be marked cancelled.",
                                     visible=not self.was_paid),
                                Row(
                                    Spacer(),
                                    Button("Keep booking",
                                           variant="outline-gray",
                                           on_click=self.keep_booking),
                                    self.cancel_button(),
                                    gap=8,
                                ),
                                gap=24,
                            ),
                            open=self.cancelling,
                            on_close=self.keep_booking,
                            title="Cancel this booking?",
                        ),
                        Modal(
                            Column(
                                Text("This deletes the booking for everyone "
                                     "in this business. It cannot be undone."),
                                Row(
                                    Spacer(),
                                    Button("Cancel", variant="outline-gray",
                                           on_click=self.cancel_delete),
                                    self.delete_button(),
                                    gap=8,
                                ),
                                gap=24,
                            ),
                            open=self.confirming, on_close=self.cancel_delete,
                            title="Delete this booking?",
                        ),
                        gap=24,
                    ),
                    max_width=720,
                ),
                all=24,
            )

    def origin_card(self):
        if self.web_head == "":
            return SizedBox(height=0)
        else:
            return Container(
                Column(
                    Row(
                        Icon("world", size=16),
                        Expanded(Text("From the VibeKGL site",
                                      weight="semibold")),
                        Tag(self.web_ref, tone="neutral"),
                        gap=8, align="center",
                    ),
                    Divider(),
                    Text("The tourist gave this reference when booking; "
                         "check-in and receipts use it.", variant="caption"),
                    Row(
                        Icon("mail", size=16),
                        Expanded(Text(self.web_email)),
                        Link("Email", href=f"mailto:{self.web_email}",
                             icon="send"),
                        gap=8, align="center",
                        visible=self.web_email != "",
                    ),
                    Row(
                        Icon("phone", size=16),
                        Expanded(Text(self.web_phone)),
                        Link("WhatsApp", href=self.web_whatsapp,
                             target="_blank", icon="brand-whatsapp",
                             visible=self.web_whatsapp != ""),
                        gap=8, align="center",
                        visible=self.web_phone != "",
                    ),
                    Text("No email or phone was left with this booking.",
                         variant="muted",
                         visible=self.web_email == "" and
                         self.web_phone == ""),
                    gap=16,
                ),
                variant="card", padding=24,
            )

    def save_button(self):
        if self.saving:
            return Button("Saving...", disabled=True)
        else:
            return Button("Save", on_click=self.save)

    def cancel_button(self):
        if self.saving:
            return Button("Cancelling...", error=True, disabled=True)
        else:
            return Button("Cancel booking", error=True,
                          on_click=self.cancel_booking)

    def delete_button(self):
        if self.deleting:
            return Button("Deleting...", error=True, disabled=True)
        else:
            return Button("Delete booking", error=True,
                          on_click=self.remove)
