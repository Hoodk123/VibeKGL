"""My business: the one-row profile that says how this host appears to
tourists, with photos and a live preview card. Every state is drawn:
loading, error, not set up, not saved yet, and the form itself."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, ConstrainedBox,
    Expanded, Spacer, Text, Button, Icon, Image, Tag, Divider, Input,
    TextInput, TextArea, Select, FileUpload, Spinner, set_title, store,
    toast, viewport, on_table_change, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader

TABLE_NAMESPACE = "business_profile"


class ProfilePage(App):
    table = State("")          # per page: a table uuid belongs to ONE business
    row = State({})            # the profile row as the server holds it
    has_row = State(False)
    loading = State(True)
    ready = State(False)
    needs_setup = State(False)
    setting_up = State(False)
    error = State("")
    saving = State(False)
    uploading = State(0)       # the photo slot being uploaded, 0 for none
    business_name = State("")
    tagline = State("")
    description = State("")
    category = State("")
    neighborhood = State("")
    latitude = State("")
    longitude = State("")
    meeting_point = State("")
    momo_pay_code = State("")
    languages = State("")
    photo_1 = State("")
    photo_2 = State("")
    photo_3 = State("")

    async def on_mount(self):
        store.page_title = "My business"
        set_title("My business")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        # Never overwrite what the person is typing with a reload.
        if not self.saving and self.uploading == 0:
            await self.load()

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
                # One profile per business: read a window of one row.
                rows = await workpeg.get_rows(self.table, limit=1)
                if len(rows) > 0:
                    self.show(rows[0])
                else:
                    self.has_row = False
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    def show(self, row):
        self.row = row
        self.has_row = True
        d = row["data"]
        self.business_name = d.get("business_name", "")
        self.tagline = d.get("tagline", "")
        self.description = d.get("description", "")
        self.category = d.get("category", "")
        self.neighborhood = d.get("neighborhood", "")
        lat = d.get("latitude", None)
        lng = d.get("longitude", None)
        self.latitude = f"{lat}" if lat is not None else ""
        self.longitude = f"{lng}" if lng is not None else ""
        self.meeting_point = d.get("meeting_point", "")
        self.momo_pay_code = d.get("momo_pay_code", "")
        self.languages = d.get("languages", "")
        self.photo_1 = d.get("photo_1", "") or ""
        self.photo_2 = d.get("photo_2", "") or ""
        self.photo_3 = d.get("photo_3", "") or ""

    async def retry(self):
        self.loading = True
        await self.load()

    async def set_up(self):
        if self.setting_up or not self.needs_setup:
            return
        self.setting_up = True
        try:
            made = await workpeg.create_table({
                "name": "Business profile",
                "namespace": TABLE_NAMESPACE,
                "permission": "760",
                "columns": [
                    {"id": "business_name", "name": "Business name",
                     "type": "text", "position": 1000},
                    {"id": "tagline", "name": "Tagline", "type": "text",
                     "position": 2000},
                    {"id": "description", "name": "Description",
                     "type": "text", "position": 3000},
                    {"id": "category", "name": "Category",
                     "type": "mutable_select", "position": 4000,
                     "options": {"choices": [
                         {"ref": "food", "tag": "Food"},
                         {"ref": "artisan", "tag": "Artisan"},
                         {"ref": "culture", "tag": "Culture"},
                         {"ref": "nature", "tag": "Nature"},
                         {"ref": "guide", "tag": "Guide"},
                     ]}},
                    {"id": "neighborhood", "name": "Neighborhood",
                     "type": "text", "position": 5000},
                    {"id": "latitude", "name": "Latitude", "type": "number",
                     "position": 6000, "options": {"min": -90, "max": 90}},
                    {"id": "longitude", "name": "Longitude",
                     "type": "number", "position": 7000,
                     "options": {"min": -180, "max": 180}},
                    {"id": "meeting_point", "name": "Meeting point",
                     "type": "text", "position": 8000},
                    {"id": "momo_pay_code", "name": "MoMo Pay code",
                     "type": "text", "position": 9000},
                    {"id": "languages", "name": "Languages", "type": "text",
                     "position": 10000},
                    {"id": "photo_1", "name": "Photo 1", "type": "file",
                     "position": 11000},
                    {"id": "photo_2", "name": "Photo 2", "type": "file",
                     "position": 12000},
                    {"id": "photo_3", "name": "Photo 3", "type": "file",
                     "position": 13000},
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

    def set_business_name(self, value):
        self.business_name = value

    def set_tagline(self, value):
        self.tagline = value

    def set_description(self, value):
        self.description = value

    def set_category(self, value):
        self.category = value

    def set_neighborhood(self, value):
        self.neighborhood = value

    def set_latitude(self, value):
        self.latitude = value

    def set_longitude(self, value):
        self.longitude = value

    def set_meeting_point(self, value):
        self.meeting_point = value

    def set_momo_pay_code(self, value):
        self.momo_pay_code = value

    def set_languages(self, value):
        self.languages = value

    async def upload(self, files, slot):
        """Put the chosen picture in the business's Drive and keep its id in
        the slot. It is saved to the profile with the rest of the form."""
        if self.uploading != 0 or len(files) == 0:
            return
        self.uploading = slot
        try:
            made = await workpeg.files.upload(files[0])
            if slot == 1:
                self.photo_1 = made["id"]
            elif slot == 2:
                self.photo_2 = made["id"]
            else:
                self.photo_3 = made["id"]
            toast("Photo uploaded. Save to publish it.", kind="info")
        except Exception as e:
            toast(e.message, kind="danger")
        self.uploading = 0

    async def pick_photo_1(self, files):
        await self.upload(files, 1)

    async def pick_photo_2(self, files):
        await self.upload(files, 2)

    async def pick_photo_3(self, files):
        await self.upload(files, 3)

    def remove_photo_1(self):
        self.photo_1 = ""

    def remove_photo_2(self):
        self.photo_2 = ""

    def remove_photo_3(self):
        self.photo_3 = ""

    def photo_refused(self, message):
        toast(message, kind="warning")

    async def save(self):
        if self.saving or not self.ready or self.uploading != 0:
            return
        if self.business_name.strip() == "":
            toast("Give your business a name first", kind="warning")
            return
        self.saving = True
        data = {}
        if self.has_row:
            # update_row replaces `data` whole: copy every column first.
            for key in self.row["data"]:
                data[key] = self.row["data"][key]
        data["business_name"] = self.business_name.strip()
        data["tagline"] = self.tagline
        data["description"] = self.description
        data["neighborhood"] = self.neighborhood
        data["meeting_point"] = self.meeting_point
        data["momo_pay_code"] = self.momo_pay_code
        data["languages"] = self.languages
        data["category"] = self.category if self.category != "" else None
        data["latitude"] = (float(self.latitude) if self.latitude != ""
                            else None)
        data["longitude"] = (float(self.longitude) if self.longitude != ""
                             else None)
        data["photo_1"] = self.photo_1 if self.photo_1 != "" else None
        data["photo_2"] = self.photo_2 if self.photo_2 != "" else None
        data["photo_3"] = self.photo_3 if self.photo_3 != "" else None
        try:
            if self.has_row:
                self.show(await workpeg.update_row(
                    self.table, self.row["id"], {"data": data}))
            else:
                self.show(await workpeg.add_row(
                    self.table, {"data": data, "position": 1000}))
            toast("Profile saved", kind="success")
        except Exception as e:
            if self.has_row:
                self.show(self.row)    # a failed write restores server state
            toast(e.message, kind="danger")
        self.saving = False

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "My business", "How tourists see you in VibeKGL.",
                    self.save_button(),
                ),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def save_button(self):
        if not self.ready:
            return Spacer()
        elif self.saving:
            return Button("Saving...", disabled=True)
        else:
            return Button("Save profile", icon="device-floppy",
                          on_click=self.save)

    def body(self):
        if self.loading:
            return LoadingState("Loading your profile...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.needs_setup and self.setting_up:
            return EmptyState(
                "building-store", "Setting up your profile",
                "Creating the profile for this business.",
                Button("Setting up...", disabled=True),
            )
        elif self.needs_setup:
            return EmptyState(
                "building-store", "No business profile here yet",
                "It is not set up in this business, or you cannot see it.",
                Button("Set up my profile", on_click=self.set_up),
            )
        elif viewport.compact:
            return Column(self.preview(), self.form(), gap=24)
        else:
            return Row(
                Expanded(self.form()),
                ConstrainedBox(self.preview(), max_width=360),
                gap=24, align="start",
            )

    def form(self):
        return Column(
            Text("You have not saved a profile yet. Fill it in and press "
                 "Save profile.", variant="muted", visible=not self.has_row),
            Container(
                Column(
                    Text("About", variant="heading"),
                    Input(TextInput(value=self.business_name,
                                    on_change=self.set_business_name),
                          label="Business name"),
                    Input(TextInput(value=self.tagline,
                                    on_change=self.set_tagline),
                          label="Tagline",
                          hint="One line, such as Home-cooked Rwandan lunch."),
                    Input(TextArea(value=self.description,
                                   on_change=self.set_description, rows=4),
                          label="Description"),
                    Select(
                        options=[
                            {"value": "food", "label": "Food"},
                            {"value": "artisan", "label": "Artisan"},
                            {"value": "culture", "label": "Culture"},
                            {"value": "nature", "label": "Nature"},
                            {"value": "guide", "label": "Guide"},
                        ],
                        value=self.category, on_change=self.set_category,
                        label="Category", placeholder="Choose a category",
                    ),
                    Input(TextInput(value=self.languages,
                                    on_change=self.set_languages),
                          label="Languages",
                          hint="For example Kinyarwanda, English, French."),
                    gap=16,
                ),
                variant="card", padding=24,
            ),
            Container(
                Column(
                    Text("Where to meet", variant="heading"),
                    Row(
                        Icon("alert-triangle", size=16),
                        Text("Pin a public meeting point, not your home "
                             "address.", tone="warning", weight="medium"),
                        gap=8, align="center",
                    ),
                    Input(TextInput(value=self.neighborhood,
                                    on_change=self.set_neighborhood),
                          label="Neighborhood",
                          hint="For example Nyamirambo or Kimironko."),
                    Input(TextInput(value=self.meeting_point,
                                    on_change=self.set_meeting_point),
                          label="Meeting point",
                          hint="A landmark tourists can find, such as a "
                               "market gate or a cafe."),
                    Row(
                        Expanded(Input(
                            TextInput(value=self.latitude,
                                      on_change=self.set_latitude,
                                      type="number"),
                            label="Latitude", hint="Kigali is about -1.95.")),
                        Expanded(Input(
                            TextInput(value=self.longitude,
                                      on_change=self.set_longitude,
                                      type="number"),
                            label="Longitude",
                            hint="Kigali is about 30.06.")),
                        gap=16,
                    ),
                    gap=16,
                ),
                variant="card", padding=24,
            ),
            Container(
                Column(
                    Text("Payments", variant="heading"),
                    Input(TextInput(value=self.momo_pay_code,
                                    on_change=self.set_momo_pay_code),
                          label="MoMo Pay code",
                          hint="Tourists pay you with this merchant code."),
                    gap=16,
                ),
                variant="card", padding=24,
            ),
            Container(
                Column(
                    Text("Photos", variant="heading"),
                    Text("Up to three pictures, 5 MB each. The first is "
                         "your cover.", variant="muted"),
                    Wrap(
                        self.photo_slot_1(),
                        self.photo_slot_2(),
                        self.photo_slot_3(),
                        spacing=16,
                    ),
                    gap=16,
                ),
                variant="card", padding=24,
            ),
            gap=24,
        )

    def photo_slot_1(self):
        if self.uploading == 1:
            return Container(Spinner(), width=200, height=150)
        elif self.photo_1 != "":
            return Column(
                Image(workpeg.files.link(self.photo_1), width=200,
                      height=150, radius=8, alt="Cover photo"),
                Button("Remove", variant="link-gray", size="sm",
                       icon="trash", on_click=self.remove_photo_1),
                gap=8,
            )
        else:
            return Container(
                FileUpload(on_select=self.pick_photo_1,
                           on_error=self.photo_refused, accept="image/*",
                           max_size=5, preview=False, label="Cover photo",
                           height=150),
                width=200,
            )

    def photo_slot_2(self):
        if self.uploading == 2:
            return Container(Spinner(), width=200, height=150)
        elif self.photo_2 != "":
            return Column(
                Image(workpeg.files.link(self.photo_2), width=200,
                      height=150, radius=8, alt="Second photo"),
                Button("Remove", variant="link-gray", size="sm",
                       icon="trash", on_click=self.remove_photo_2),
                gap=8,
            )
        else:
            return Container(
                FileUpload(on_select=self.pick_photo_2,
                           on_error=self.photo_refused, accept="image/*",
                           max_size=5, preview=False, label="Second photo",
                           height=150),
                width=200,
            )

    def photo_slot_3(self):
        if self.uploading == 3:
            return Container(Spinner(), width=200, height=150)
        elif self.photo_3 != "":
            return Column(
                Image(workpeg.files.link(self.photo_3), width=200,
                      height=150, radius=8, alt="Third photo"),
                Button("Remove", variant="link-gray", size="sm",
                       icon="trash", on_click=self.remove_photo_3),
                gap=8,
            )
        else:
            return Container(
                FileUpload(on_select=self.pick_photo_3,
                           on_error=self.photo_refused, accept="image/*",
                           max_size=5, preview=False, label="Third photo",
                           height=150),
                width=200,
            )

    def preview(self):
        return Column(
            Text("How tourists see you", variant="label"),
            Container(
                Column(
                    self.preview_cover(),
                    Column(
                        Row(
                            Expanded(Column(
                                Text(self.business_name, variant="heading",
                                     visible=self.business_name != ""),
                                Text("Your business name", variant="heading",
                                     tone="muted",
                                     visible=self.business_name == ""),
                            )),
                            self.category_tag(),
                            gap=8, align="center",
                        ),
                        Text(self.tagline, variant="muted",
                             visible=self.tagline != ""),
                        Text(self.description,
                             visible=self.description != ""),
                        Divider(),
                        Row(Icon("map-pin", size=16),
                            Text(self.neighborhood, variant="caption"),
                            gap=8, align="center",
                            visible=self.neighborhood != ""),
                        Row(Icon("flag", size=16),
                            Text("Meet at " + self.meeting_point,
                                 variant="caption"),
                            gap=8, align="center",
                            visible=self.meeting_point != ""),
                        Row(Icon("language", size=16),
                            Text(self.languages, variant="caption"),
                            gap=8, align="center",
                            visible=self.languages != ""),
                        Row(Icon("cash", size=16),
                            Text("Pay with MoMo: " + self.momo_pay_code,
                                 variant="caption"),
                            gap=8, align="center",
                            visible=self.momo_pay_code != ""),
                        gap=8,
                    ),
                    gap=16,
                ),
                variant="card", padding=16,
            ),
            gap=8,
        )

    def preview_cover(self):
        if self.photo_1 != "":
            return Image(workpeg.files.link(self.photo_1), height=180,
                         radius=8, alt="Cover photo")
        else:
            return Container(
                Column(Icon("photo", size=32),
                       Text("Add a cover photo", variant="caption"),
                       gap=8, align="center"),
                padding=40,
                style={"background": "var(--color-surface-sunken)",
                       "borderRadius": "var(--radius)"},
            )

    def category_tag(self):
        if self.category == "food":
            return Tag("Food", tone="orange")
        elif self.category == "artisan":
            return Tag("Artisan", tone="purple")
        elif self.category == "culture":
            return Tag("Culture", tone="accent")
        elif self.category == "nature":
            return Tag("Nature", tone="success")
        elif self.category == "guide":
            return Tag("Guide", tone="info")
        else:
            return Spacer()
