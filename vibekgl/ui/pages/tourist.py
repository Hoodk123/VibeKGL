"""The tourist detail page: read one row, edit it, delete it after asking."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Container, ConstrainedBox, Expanded,
    Spacer, Text, Button, Input, TextInput, TextArea, PhoneInput, Divider,
    Link, Modal, biz_url, dates, navigate, route, set_title, store, toast,
    workpeg,
)

from components import CountrySelect, ErrorState, LoadingState

TABLE_NAMESPACE = "tourists"


class TouristPage(App):
    table = State("")
    tourist_id = State(0)
    row = State({})
    loading = State(True)
    error = State("")
    name = State("")
    email_address = State("")
    phone = State("")
    country = State("")
    language = State("")
    notes = State("")
    saving = State(False)
    confirming = State(False)
    deleting = State(False)

    async def on_mount(self):
        store.page_title = "Tourist"
        # route.* is a live read of the URL: capture it before any await.
        self.tourist_id = int(route.tourist_id)
        try:
            tables = await workpeg.get_tables(TABLE_NAMESPACE)
            if len(tables) == 0:
                self.error = ("This business has no tourist list, or you "
                              "cannot see it.")
            else:
                self.table = tables[0]["uuid"]
                self.show(await workpeg.get_row(self.table, self.tourist_id))
        except Exception as e:
            self.error = e.message
        self.loading = False

    def show(self, row):
        self.row = row
        self.name = row["data"]["name"]
        self.email_address = row["data"].get("email", "")
        self.phone = row["data"].get("phone", "")
        self.country = row["data"].get("country", "")
        self.language = row["data"].get("language", "")
        self.notes = row["data"].get("notes", "")
        set_title(row["data"]["name"])

    def set_name(self, value):
        self.name = value

    def set_email(self, value):
        self.email_address = value

    def set_phone(self, value):
        self.phone = value

    def set_country(self, value):
        self.country = value

    def set_language(self, value):
        self.language = value

    def set_notes(self, value):
        self.notes = value

    async def save(self):
        if self.saving:
            return
        if self.name.strip() == "":
            toast("A tourist needs a name", kind="warning")
            return
        self.saving = True
        before = self.row
        # update_row replaces `data` whole, so copy every column the row
        # has (including ones this page does not know) and change yours.
        data = {}
        for key in self.row["data"]:
            data[key] = self.row["data"][key]
        data["name"] = self.name.strip()
        data["email"] = self.email_address
        data["phone"] = self.phone
        data["country"] = self.country
        data["language"] = self.language
        data["notes"] = self.notes
        try:
            self.show(await workpeg.update_row(
                self.table, self.tourist_id, {"data": data}))
            toast("Saved", kind="success")
        except Exception as e:
            self.show(before)          # a failed write restores server state
            toast(e.message, kind="danger")
        self.saving = False

    def ask_delete(self):
        self.confirming = True

    def cancel_delete(self):
        self.confirming = False

    async def remove(self):
        if self.deleting:
            return
        self.deleting = True
        try:
            await workpeg.delete_row(self.table, self.tourist_id)
            self.confirming = False
            toast("Tourist deleted", kind="success")
            navigate(biz_url("/tourists"))
        except Exception as e:
            toast(e.message, kind="danger")
        self.deleting = False

    def back(self):
        navigate(biz_url("/tourists"))

    def build(self):
        if self.loading:
            return LoadingState("Loading tourist...")
        elif self.error != "":
            return Padding(
                ErrorState(
                    self.error,
                    Button("Back to tourists", variant="outline-gray",
                           icon="arrow-left", on_click=self.back),
                ),
                all=24,
            )
        else:
            return Padding(
                ConstrainedBox(
                    Column(
                        Link("Tourists", href=biz_url("/tourists"),
                             icon="arrow-left"),
                        Row(
                            Expanded(
                                Column(
                                    Text(self.row["data"]["name"],
                                         variant="heading"),
                                    Text("Added " + dates.format(
                                        dates.to_epoch(
                                            self.row["created_at"][:19],
                                            "UTC"),
                                        "medium"), variant="caption"),
                                    gap=4,
                                ),
                            ),
                            Button("Delete", variant="outline-gray",
                                   error=True, icon="trash",
                                   on_click=self.ask_delete),
                            align="center", gap=16,
                        ),
                        Container(
                            Column(
                                Text("Details", weight="semibold"),
                                Divider(),
                                Input(
                                    TextInput(value=self.name,
                                              on_change=self.set_name),
                                    label="Name",
                                ),
                                Input(
                                    TextInput(value=self.email_address,
                                              on_change=self.set_email,
                                              type="email"),
                                    label="Email",
                                ),
                                Input(
                                    PhoneInput(value=self.phone,
                                               on_change=self.set_phone,
                                               country="RW"),
                                    label="Phone",
                                ),
                                CountrySelect(self.country, self.set_country),
                                Input(
                                    TextInput(value=self.language,
                                              on_change=self.set_language),
                                    label="Language",
                                ),
                                Input(
                                    TextArea(value=self.notes,
                                             on_change=self.set_notes,
                                             rows=4),
                                    label="Notes",
                                    hint="Dietary needs, pickup details.",
                                ),
                                Row(Spacer(), self.save_button()),
                                gap=16,
                            ),
                            variant="card", padding=24,
                        ),
                        Modal(
                            Column(
                                Text("This deletes the tourist for everyone "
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
                            title="Delete this tourist?",
                        ),
                        gap=24,
                    ),
                    max_width=720,
                ),
                all=24,
            )

    def save_button(self):
        if self.saving:
            return Button("Saving...", disabled=True)
        else:
            return Button("Save", on_click=self.save)

    def delete_button(self):
        if self.deleting:
            return Button("Deleting...", error=True, disabled=True)
        else:
            return Button("Delete tourist", error=True,
                          on_click=self.remove)
