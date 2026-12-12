"""One place in the directory: add it (/places/new) or edit it, with
photos, an active switch and a live preview card. Every state is drawn:
loading, error, not set up, and the form itself."""
import math

from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, ConstrainedBox,
    Expanded, Spacer, Text, Button, Icon, Image, Tag, Divider, Input,
    TextInput, TextArea, PhoneInput, Select, Switch, FileUpload, Spinner, Modal,
    Canvas, CanvasImage, Circle, biz_url, http, navigate, route,
    set_title, store, toast, viewport, workpeg,
)

from components import (
    CategoryTag, EmptyState, ErrorState, LoadingState, PageHeader,
)

TABLE_NAMESPACE = "places"
TILE = 256
MW = 640            # the pin map's logical size; CSS scales it to fit
MH = 360
KIGALI_LAT = -1.9500
KIGALI_LNG = 30.0750


class PlacePage(App):
    table = State("")          # per page: a table uuid belongs to ONE business
    place_id = State("")       # "new" while adding
    is_new = State(False)
    row = State({})            # the row as the server holds it
    has_row = State(False)
    loading = State(True)
    ready = State(False)
    needs_setup = State(False)
    error = State("")
    saving = State(False)
    confirming = State(False)
    deleting = State(False)
    active = State(True)
    token = State("")
    mzoom = State(14)          # the pin map: zoom, centre in world px, tiles
    mcx = State(0.0)
    mcy = State(0.0)
    mtiles = State([])
    mpin = State({"x": 0, "y": 0, "show": False})
    mlast = State([0, 0])
    mstart = State([0, 0])
    mmoved = State(False)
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
    phone = State("")
    languages = State("")
    photo_1 = State("")
    photo_2 = State("")
    photo_3 = State("")
    photo_link_1 = State("")   # optional public https links, per photo slot
    photo_link_2 = State("")
    photo_link_3 = State("")
    link_bad_1 = State(False)
    link_bad_2 = State(False)
    link_bad_3 = State(False)

    async def on_mount(self):
        # route.* is a live read of the URL: capture it before any await.
        self.place_id = route.place_id
        self.is_new = self.place_id == "new"
        store.page_title = "New place" if self.is_new else "Place"
        set_title(store.page_title)
        self.mini_center()
        await self.load()
        try:
            cfg = await http.get("/mapbox.json")   # public token, git-ignored
            self.token = cfg.get("token", "")
        except Exception as e:
            self.token = ""
        self.mini_layout()

    async def load(self):
        try:
            tables = await workpeg.get_tables(TABLE_NAMESPACE)
            if len(tables) > 0:
                self.table = tables[0]["uuid"]
            self.ready = self.table != ""
            self.needs_setup = not self.ready
            if self.ready and not self.is_new:
                self.show(await workpeg.get_row(self.table,
                                                int(self.place_id)))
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
        self.category = d.get("category", "") or ""
        self.neighborhood = d.get("neighborhood", "")
        lat = d.get("latitude", None)
        lng = d.get("longitude", None)
        self.latitude = f"{lat}" if lat is not None else ""
        self.longitude = f"{lng}" if lng is not None else ""
        self.meeting_point = d.get("meeting_point", "")
        self.momo_pay_code = d.get("momo_pay_code", "")
        self.phone = d.get("phone", "") or ""
        self.languages = d.get("languages", "")
        self.photo_1 = d.get("photo_1", "") or ""
        self.photo_2 = d.get("photo_2", "") or ""
        self.photo_3 = d.get("photo_3", "") or ""
        self.photo_link_1 = d.get("photo_link_1", "") or ""
        self.photo_link_2 = d.get("photo_link_2", "") or ""
        self.photo_link_3 = d.get("photo_link_3", "") or ""
        self.link_bad_1 = self.bad_link(self.photo_link_1)
        self.link_bad_2 = self.bad_link(self.photo_link_2)
        self.link_bad_3 = self.bad_link(self.photo_link_3)
        self.active = d.get("active", True) != False
        self.mini_center()
        if self.business_name != "":
            store.page_title = self.business_name
            set_title(self.business_name)

    async def retry(self):
        self.loading = True
        await self.load()

    def back(self):
        navigate(biz_url("/places"))

    def set_active(self, value):
        self.active = value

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
        self.mini_layout()

    def set_longitude(self, value):
        self.longitude = value
        self.mini_layout()

    # --- the pin map: Web Mercator in world pixels at zoom mzoom ---------

    def lng_x(self, lng):
        return (lng + 180) / 360 * TILE * math.pow(2, self.mzoom)

    def lat_y(self, lat):
        s = math.sin(lat * math.pi / 180)
        return ((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi))
                * TILE * math.pow(2, self.mzoom))

    def x_lng(self, x):
        return x / (TILE * math.pow(2, self.mzoom)) * 360 - 180

    def y_lat(self, y):
        n = math.pi * (1 - 2 * y / (TILE * math.pow(2, self.mzoom)))
        sinh = (math.exp(n) - math.exp(-n)) / 2
        return math.atan(sinh) * 180 / math.pi

    def has_point(self):
        return self.latitude != "" and self.longitude != ""

    def mini_center(self):
        if self.has_point():
            self.mcx = self.lng_x(float(self.longitude))
            self.mcy = self.lat_y(float(self.latitude))
        else:
            self.mcx = self.lng_x(KIGALI_LNG)
            self.mcy = self.lat_y(KIGALI_LAT)
        self.mini_layout()

    def tile_url(self, x, y):
        if self.token != "":
            return f"https://api.mapbox.com/styles/v1/mapbox/streets-v12/tiles/256/{self.mzoom}/{x}/{y}?access_token={self.token}"
        return f"https://tile.openstreetmap.org/{self.mzoom}/{x}/{y}.png"

    def mini_layout(self):
        left = self.mcx - MW / 2
        top = self.mcy - MH / 2
        tx0 = math.floor(left / TILE)
        ty0 = math.floor(top / TILE)
        out = []
        for i in range(4):
            for j in range(3):
                out.append({
                    "src": self.tile_url(tx0 + i, ty0 + j),
                    "x": (tx0 + i) * TILE - left,
                    "y": (ty0 + j) * TILE - top,
                })
        self.mtiles = out
        if self.has_point():
            self.mpin = {
                "x": self.lng_x(float(self.longitude)) - left,
                "y": self.lat_y(float(self.latitude)) - top,
                "show": True,
            }
        else:
            self.mpin = {"x": 0, "y": 0, "show": False}

    def mini_press(self, p):
        self.mlast = p
        self.mstart = p
        self.mmoved = False

    def mini_drag(self, p):
        if (abs(p[0] - self.mstart[0]) > 4
                or abs(p[1] - self.mstart[1]) > 4):
            self.mmoved = True
        self.mcx = self.mcx - (p[0] - self.mlast[0])
        self.mcy = self.mcy - (p[1] - self.mlast[1])
        self.mlast = p
        self.mini_layout()

    def mini_tap(self, p):
        """A tap (not the end of a drag) puts the pin there: the inverse
        Web Mercator of the tapped world pixel."""
        if self.mmoved:
            self.mmoved = False
            return
        wx = self.mcx - MW / 2 + p[0]
        wy = self.mcy - MH / 2 + p[1]
        self.latitude = f"{self.y_lat(wy):.6f}"
        self.longitude = f"{self.x_lng(wx):.6f}"
        self.mini_layout()

    def mini_zoom(self, z):
        if z < 3 or z > 18:
            return
        f = math.pow(2, z - self.mzoom)
        self.mzoom = z
        self.mcx = self.mcx * f
        self.mcy = self.mcy * f
        self.mini_layout()

    def mini_zoom_in(self):
        self.mini_zoom(self.mzoom + 1)

    def mini_zoom_out(self):
        self.mini_zoom(self.mzoom - 1)

    def mini_recenter(self):
        self.mini_center()

    def set_meeting_point(self, value):
        self.meeting_point = value

    def set_momo_pay_code(self, value):
        self.momo_pay_code = value

    def set_phone(self, value):
        self.phone = value

    def bad_link(self, value):
        """A public photo link is optional; when given it must be https."""
        v = value.strip()
        if v == "":
            return False
        return v[:8].lower() != "https://" or len(v) < 12 or " " in v

    def set_photo_link_1(self, value):
        self.photo_link_1 = value
        self.link_bad_1 = self.bad_link(value)

    def set_photo_link_2(self, value):
        self.photo_link_2 = value
        self.link_bad_2 = self.bad_link(value)

    def set_photo_link_3(self, value):
        self.photo_link_3 = value
        self.link_bad_3 = self.bad_link(value)

    def set_languages(self, value):
        self.languages = value

    async def upload(self, files, slot):
        """Put the chosen picture in the business's Drive and keep its id in
        the slot. It is saved with the rest of the form."""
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
            toast("Give the place a name first", kind="warning")
            return
        if self.link_bad_1 or self.link_bad_2 or self.link_bad_3:
            toast("A public photo link must start with https://",
                  kind="warning")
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
        data["phone"] = self.phone
        data["languages"] = self.languages
        data["category"] = self.category if self.category != "" else None
        data["latitude"] = (float(self.latitude) if self.latitude != ""
                            else None)
        data["longitude"] = (float(self.longitude) if self.longitude != ""
                             else None)
        data["photo_1"] = self.photo_1 if self.photo_1 != "" else None
        data["photo_2"] = self.photo_2 if self.photo_2 != "" else None
        data["photo_3"] = self.photo_3 if self.photo_3 != "" else None
        data["photo_link_1"] = self.photo_link_1.strip()
        data["photo_link_2"] = self.photo_link_2.strip()
        data["photo_link_3"] = self.photo_link_3.strip()
        data["active"] = self.active
        try:
            if self.is_new:
                # Rows arrive highest position first; put the new one on top.
                top_rows = await workpeg.get_rows(self.table, limit=1)
                top = top_rows[0]["position"] if len(top_rows) > 0 else 0
                await workpeg.add_row(
                    self.table, {"data": data, "position": top + 1000})
                toast("Place added", kind="success")
                navigate(biz_url("/places"))
            else:
                self.show(await workpeg.update_row(
                    self.table, self.row["id"], {"data": data}))
                toast("Place saved", kind="success")
        except Exception as e:
            if self.has_row:
                self.show(self.row)    # a failed write restores server state
            toast(e.message, kind="danger")
        self.saving = False

    def ask_delete(self):
        self.confirming = True

    def cancel_delete(self):
        self.confirming = False

    async def delete(self):
        if self.deleting or not self.has_row:
            return
        self.deleting = True
        try:
            await workpeg.delete_row(self.table, self.row["id"])
            self.confirming = False
            toast("Place deleted", kind="success")
            navigate(biz_url("/places"))
        except Exception as e:
            toast(e.message, kind="danger")
        self.deleting = False

    def build(self):
        return Padding(
            Column(
                Row(Button("Places", icon="arrow-left", variant="link-gray",
                           on_click=self.back)),
                PageHeader(
                    "New place" if self.is_new else "Edit place",
                    "How tourists see this place in VibeKGL.",
                    self.save_button(),
                ),
                self.body(),
                Modal(self.confirm_body(), open=self.confirming,
                      on_close=self.cancel_delete, title="Delete this place?"),
                gap=24,
            ),
            all=24,
        )

    def save_button(self):
        if not self.ready or self.loading or self.error != "":
            return Spacer()
        elif self.saving:
            return Button("Saving...", disabled=True)
        else:
            return Button("Save place", icon="device-floppy",
                          on_click=self.save)

    def body(self):
        if self.loading:
            return LoadingState("Loading the place...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.needs_setup:
            return EmptyState(
                "map-pin", "No places directory here yet",
                "It is not set up in this business, or you cannot see it.",
                Button("Go to Places", on_click=self.back),
            )
        elif viewport.compact:
            return Column(self.preview(), self.form(), gap=24)
        else:
            return Row(
                Expanded(self.form()),
                ConstrainedBox(self.preview(), max_width=360),
                gap=24, align="start",
            )

    def confirm_body(self):
        return Column(
            Text("Tourists will no longer see it. Bookings keep their own "
                 "copy of the experience name. This cannot be undone."),
            Row(
                Spacer(),
                Button("Cancel", variant="outline-gray",
                       on_click=self.cancel_delete),
                self.delete_button(),
                gap=8,
            ),
            gap=16,
        )

    def delete_button(self):
        if self.deleting:
            return Button("Deleting...", disabled=True, error=True)
        else:
            return Button("Delete place", error=True, on_click=self.delete)

    def form(self):
        return Column(
            Container(
                Column(
                    Text("About", variant="heading"),
                    Switch(checked=self.active, on_change=self.set_active,
                           label="Active",
                           description="Shown to tourists and on the map."),
                    Input(TextInput(value=self.business_name,
                                    on_change=self.set_business_name),
                          label="Name"),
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
                            {"value": "supermarket",
                             "label": "Supermarket"},
                            {"value": "market", "label": "Market"},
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
                    self.mini_map(),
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
                    PhoneInput(value=self.phone, on_change=self.set_phone,
                               country="RW", label="Public phone",
                               hint="Shown on the VibeKGL site as Call the "
                                    "host. Leave empty to hide it."),
                    gap=16,
                ),
                variant="card", padding=24,
            ),
            Container(
                Column(
                    Text("Photos", variant="heading"),
                    Text("Up to three pictures, 5 MB each. The first is "
                         "the cover.", variant="muted"),
                    Wrap(
                        Container(Column(self.photo_slot_1(),
                                         self.link_field_1(), gap=8),
                                  width=200),
                        Container(Column(self.photo_slot_2(),
                                         self.link_field_2(), gap=8),
                                  width=200),
                        Container(Column(self.photo_slot_3(),
                                         self.link_field_3(), gap=8),
                                  width=200),
                        spacing=16,
                    ),
                    gap=16,
                ),
                variant="card", padding=24,
            ),
            Row(Button("Delete place", icon="trash", variant="outline-gray",
                       error=True, on_click=self.ask_delete),
                visible=self.has_row),
            gap=24,
        )

    def mini_map(self):
        return Column(
            Row(
                Expanded(Text("Tap the map to place the pin. Drag to move.",
                              variant="caption")),
                Button("", icon="plus", aria_label="Zoom in",
                       variant="outline-gray", size="sm",
                       on_click=self.mini_zoom_in),
                Button("", icon="minus", aria_label="Zoom out",
                       variant="outline-gray", size="sm",
                       on_click=self.mini_zoom_out),
                Button("", icon="focus-2", aria_label="Center on the pin",
                       variant="outline-gray", size="sm",
                       on_click=self.mini_recenter),
                gap=8, align="center",
            ),
            Canvas(
                *[CanvasImage(t["src"], x=t["x"], y=t["y"], w=TILE, h=TILE)
                  for t in self.mtiles],
                *[Circle(x=m["x"], y=m["y"], r=10, fill="#c2410c",
                         stroke="#ffffff", width=3)
                  for m in [self.mpin] if m["show"]],
                width=MW, height=MH, background="#e5e7eb",
                on_press=self.mini_press, on_drag=self.mini_drag,
                on_click=self.mini_tap,
            ),
            Text("\u00a9 Mapbox \u00a9 OpenStreetMap contributors",
                 variant="caption"),
            gap=8,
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

    def link_field_1(self):
        if self.link_bad_1:
            return Input(TextInput(value=self.photo_link_1,
                                   on_change=self.set_photo_link_1,
                                   type="url", placeholder="https://..."),
                         label="Public photo link",
                         message="Use a full https:// link.",
                         status="error")
        else:
            return Input(TextInput(value=self.photo_link_1,
                                   on_change=self.set_photo_link_1,
                                   type="url", placeholder="https://..."),
                         label="Public photo link",
                         hint="Shown on the public tourist site")

    def link_field_2(self):
        if self.link_bad_2:
            return Input(TextInput(value=self.photo_link_2,
                                   on_change=self.set_photo_link_2,
                                   type="url", placeholder="https://..."),
                         label="Public photo link",
                         message="Use a full https:// link.",
                         status="error")
        else:
            return Input(TextInput(value=self.photo_link_2,
                                   on_change=self.set_photo_link_2,
                                   type="url", placeholder="https://..."),
                         label="Public photo link",
                         hint="Shown on the public tourist site")

    def link_field_3(self):
        if self.link_bad_3:
            return Input(TextInput(value=self.photo_link_3,
                                   on_change=self.set_photo_link_3,
                                   type="url", placeholder="https://..."),
                         label="Public photo link",
                         message="Use a full https:// link.",
                         status="error")
        else:
            return Input(TextInput(value=self.photo_link_3,
                                   on_change=self.set_photo_link_3,
                                   type="url", placeholder="https://..."),
                         label="Public photo link",
                         hint="Shown on the public tourist site")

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
                                Text("Place name", variant="heading",
                                     tone="muted",
                                     visible=self.business_name == ""),
                            )),
                            CategoryTag(self.category),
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
