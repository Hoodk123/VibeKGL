"""The places directory: every host listing the operator offers, many rows
in ONE table, because Workpeg tables never cross businesses. Every state is
drawn: loading, error, not set up, empty and the table itself."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Container, Text, Button, Icon,
    Image, Switch, Table, TableHeader, TableRow, TableCell, biz_url,
    navigate, on_table_change, set_title, store, toast, workpeg,
)

from components import (
    CategoryTag, EmptyState, ErrorState, LoadingState, PageHeader,
)

TABLE_NAMESPACE = "places"
OLD_PROFILE = "business_profile"   # the single profile from before; kept
PAGE = 100


class PlacesPage(App):
    table = State("")          # per page: a table uuid belongs to ONE business
    rows = State([])
    items = State([])          # rows prepared for build(): cover link etc.
    limit = State(100)
    more = State(False)
    loading = State(True)
    ready = State(False)
    needs_setup = State(False)
    setting_up = State(False)
    error = State("")
    toggling = State(0)        # the row id whose switch is being written
    profile = State({})        # the old profile row, while it can be imported
    can_import = State(False)
    importing = State(False)
    upgraded = State(False)    # columns and permission checked this mount
    sampling = State(False)    # adding the sample markets

    async def on_mount(self):
        store.page_title = "Places"
        set_title("Places")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        if self.toggling == 0 and not self.importing:
            await self.load()

    async def find_table(self):
        tables = await workpeg.get_tables(TABLE_NAMESPACE)
        if len(tables) > 0:
            self.table = tables[0]["uuid"]
        else:
            self.table = ""
        self.ready = self.table != ""
        self.needs_setup = not self.ready
        if self.ready and not self.upgraded:
            self.upgraded = True
            await self.upgrade_table()

    async def upgrade_table(self):
        """Tables made before the public photo links or the public phone
        get those columns,
        tables made before the business types get the Supermarket and
        Market choices (appended; existing choices and rows are untouched),
        and the permission moves to 760 (staff read and write, guests
        nothing). Only the owner may change a permission; others skip it."""
        try:
            t = await workpeg.get_table(self.table)
            cols = t.get("columns", []) or []
            if self.missing_choices(cols):
                cols = self.with_business_choices(cols)
                await workpeg.update_table(self.table, {"columns": cols})
            if not any(c for c in cols if c.get("id", "") == "photo_link_1"):
                new_cols = [c for c in cols]
                new_cols.append({"id": "photo_link_1",
                                 "name": "Public photo link 1",
                                 "type": "text", "position": 15000})
                new_cols.append({"id": "photo_link_2",
                                 "name": "Public photo link 2",
                                 "type": "text", "position": 16000})
                new_cols.append({"id": "photo_link_3",
                                 "name": "Public photo link 3",
                                 "type": "text", "position": 17000})
                await workpeg.update_table(self.table, {"columns": new_cols})
                cols = new_cols
            if not any(c for c in cols if c.get("id", "") == "phone"):
                # Appended only: existing columns and rows are untouched.
                with_phone = [c for c in cols]
                with_phone.append({"id": "phone", "name": "Public phone",
                                   "type": "text", "position": 9500})
                await workpeg.update_table(self.table,
                                           {"columns": with_phone})
            if f"{t.get('permission', '')}" != "760":
                try:
                    await workpeg.update_table(self.table,
                                               {"permission": "760"})
                except Exception as e:
                    self.upgraded = True   # not the owner: leave it as is
        except Exception as e:
            toast(e.message, kind="warning")

    def category_refs(self, cols):
        cat = next((c for c in cols if c.get("id", "") == "category"), None)
        if cat is None:
            return []
        opts = cat.get("options", {}) or {}
        return [ch.get("ref", "") for ch in (opts.get("choices", []) or [])]

    def missing_choices(self, cols):
        refs = self.category_refs(cols)
        if len(refs) == 0:
            return False                   # no category column to extend
        return not ("supermarket" in refs and "market" in refs)

    def with_business_choices(self, cols):
        """The same columns, with Supermarket and Market appended to the
        category choices. Every other key is copied as the server sent it."""
        refs = self.category_refs(cols)
        out = []
        for c in cols:
            if c.get("id", "") == "category":
                col = {}
                for key in c:
                    col[key] = c[key]
                old = c.get("options", {}) or {}
                opts = {}
                for key in old:
                    opts[key] = old[key]
                choices = [ch for ch in (old.get("choices", []) or [])]
                if not ("supermarket" in refs):
                    choices.append({"ref": "supermarket",
                                    "tag": "Supermarket"})
                if not ("market" in refs):
                    choices.append({"ref": "market", "tag": "Market"})
                opts["choices"] = choices
                col["options"] = opts
                out.append(col)
            else:
                out.append(c)
        return out

    async def load(self):
        try:
            if self.table == "":
                await self.find_table()
            if self.table != "":
                rows = await workpeg.get_rows(self.table, limit=self.limit)
                self.rows = rows
                self.more = len(rows) == self.limit
                items = []
                for r in rows:
                    d = r["data"]
                    photo = d.get("photo_1", "") or ""
                    items.append({
                        "id": r["id"],
                        "name": d.get("business_name", "") or "Unnamed place",
                        "category": d.get("category", "") or "",
                        "neighborhood": d.get("neighborhood", ""),
                        "active": d.get("active", True) != False,
                        "cover": (workpeg.files.link(photo) if photo != ""
                                  else ""),
                    })
                self.items = items
                await self.check_import()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def check_import(self):
        """Offer the old single profile once: while it exists and no place
        carries its name yet."""
        found = {}
        try:
            old = await workpeg.get_tables(OLD_PROFILE)
            if len(old) > 0:
                got = await workpeg.get_rows(old[0]["uuid"], limit=1)
                if len(got) > 0:
                    found = got[0]
        except Exception as e:
            found = {}                     # no access to it: nothing to offer
        self.profile = found
        if len(found) > 0:
            name = found["data"].get("business_name", "")
            self.can_import = not any(
                r for r in self.rows
                if r["data"].get("business_name", "") == name)
        else:
            self.can_import = False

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
                "name": "Places",
                "namespace": TABLE_NAMESPACE,
                # 7 owner: read, write, share. 6 staff: read and write.
                # 0 guests: nothing.
                "permission": "760",
                "columns": [
                    {"id": "business_name", "name": "Name", "type": "text",
                     "position": 1000, "required": True},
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
                         {"ref": "supermarket", "tag": "Supermarket"},
                         {"ref": "market", "tag": "Market"},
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
                    {"id": "phone", "name": "Public phone", "type": "text",
                     "position": 9500},
                    {"id": "languages", "name": "Languages", "type": "text",
                     "position": 10000},
                    {"id": "photo_1", "name": "Photo 1", "type": "file",
                     "position": 11000},
                    {"id": "photo_2", "name": "Photo 2", "type": "file",
                     "position": 12000},
                    {"id": "photo_3", "name": "Photo 3", "type": "file",
                     "position": 13000},
                    {"id": "active", "name": "Active", "type": "boolean",
                     "position": 14000},
                    {"id": "photo_link_1", "name": "Public photo link 1",
                     "type": "text", "position": 15000},
                    {"id": "photo_link_2", "name": "Public photo link 2",
                     "type": "text", "position": 16000},
                    {"id": "photo_link_3", "name": "Public photo link 3",
                     "type": "text", "position": 17000},
                ],
            })
            self.table = made["uuid"]
            self.ready = True
            self.needs_setup = False
            await self.load()
        except Exception as e:
            await self.find_table()        # someone else may have made it
            if self.table == "":
                toast(e.message, kind="danger")
        self.setting_up = False

    async def import_profile(self):
        if self.importing or not self.ready or not self.can_import:
            return
        self.importing = True
        try:
            await self.check_import()      # look again: it may be done now
            if self.can_import:
                old = self.profile["data"]
                data = {}
                for key in old:            # the columns share their ids
                    data[key] = old[key]
                if (data.get("business_name", "") or "") == "":
                    data["business_name"] = "My business"
                data["active"] = True
                top = self.rows[0]["position"] if len(self.rows) > 0 else 0
                await workpeg.add_row(self.table, {"data": data,
                                                   "position": top + 1000})
                toast("Your saved profile is now a place", kind="success")
            self.can_import = False
        except Exception as e:
            toast(e.message, kind="danger")
        self.importing = False
        await self.load()

    async def toggle_active(self, row_id, value):
        if self.toggling != 0:
            return
        row = next((r for r in self.rows if r["id"] == row_id), None)
        if row is None:
            return
        self.toggling = row_id
        data = {}
        for key in row["data"]:            # update_row replaces data whole
            data[key] = row["data"][key]
        data["active"] = value
        try:
            await workpeg.update_row(self.table, row_id, {"data": data})
            toast("Shown to tourists" if value else "Hidden from tourists",
                  kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.toggling = 0
        await self.load()                  # show what the server holds

    async def add_samples(self):
        """Four Kigali markets for a demo, on request only. Each says it is
        a sample in its tagline and description, has no MoMo code or phone,
        and is skipped when a place of that name already exists."""
        if self.sampling or not self.ready:
            return
        self.sampling = True
        try:
            have = [(r["data"].get("business_name", "") or "").strip()
                    for r in self.rows]
            top = 0
            for r in self.rows:
                if r["position"] > top:
                    top = r["position"]
            new_rows = []
            for m in self.sample_markets():
                if m["business_name"] in have:
                    continue
                top += 1000
                new_rows.append({"data": m, "position": top})
            if len(new_rows) == 0:
                toast("The sample markets are already here.", kind="info")
            else:
                await workpeg.add_rows(self.table, new_rows)
                toast(f"{len(new_rows)} sample markets added. Publish "
                      "places on the VibeKGL site page to show them.",
                      kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.sampling = False
        await self.load()

    def sample_markets(self):
        note = ("Sample listing for the VibeKGL demo; not a partner "
                "business. ")
        return [
            {"business_name": "Kimironko Market", "category": "market",
             "tagline": "Sample: fresh produce, fabric and crafts",
             "description": note + "Kigali's busiest market: fruit, "
                            "vegetables, kitenge fabric and baskets.",
             "neighborhood": "Kimironko", "latitude": -1.9497,
             "longitude": 30.1260, "meeting_point": "Main gate",
             "languages": "Kinyarwanda, English, French",
             "photo_link_1": "https://vibekgl.netlify.app/img/"
                             "kimironko-market.webp",
             "active": True},
            {"business_name": "Nyabugogo Market", "category": "market",
             "tagline": "Sample: wholesale food beside the bus park",
             "description": note + "Grains, beans and produce sold by the "
                            "sack, next to Kigali's main bus park.",
             "neighborhood": "Nyabugogo", "latitude": -1.9390,
             "longitude": 30.0450, "meeting_point": "Bus park entrance",
             "languages": "Kinyarwanda, Swahili, English",
             "active": True},
            {"business_name": "Kimisagara Market", "category": "market",
             "tagline": "Sample: a neighbourhood market",
             "description": note + "Everyday food, clothes and household "
                            "goods for the Kimisagara hillside.",
             "neighborhood": "Kimisagara", "latitude": -1.9530,
             "longitude": 30.0480, "meeting_point": "Main entrance",
             "languages": "Kinyarwanda, English",
             "active": True},
            {"business_name": "Nyarugenge Market", "category": "market",
             "tagline": "Sample: the city-centre market",
             "description": note + "Produce, spices and tailors in the "
                            "heart of downtown Kigali.",
             "neighborhood": "Nyarugenge", "latitude": -1.9440,
             "longitude": 30.0580, "meeting_point": "Front steps",
             "languages": "Kinyarwanda, English, French",
             "active": True},
        ]

    def sample_button(self):
        if self.sampling:
            return Button("Adding...", variant="outline-gray", size="sm",
                          disabled=True)
        return Button("Add sample markets", variant="outline-gray",
                      size="sm", icon="building-store",
                      on_click=self.add_samples)

    def add_place(self):
        navigate(biz_url("/places/new"))

    def open_place(self, row_id):
        navigate(biz_url(f"/places/{row_id}"))

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Places", "Every host experience tourists can find.",
                    Button("Add place", icon="plus", on_click=self.add_place,
                           visible=self.ready and len(self.rows) > 0),
                ),
                self.import_banner(),
                Row(
                    Text("For a demo: four Kigali markets, marked as "
                         "samples.", variant="muted"),
                    self.sample_button(),
                    gap=16, align="center",
                    visible=self.ready,
                ),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def import_banner(self):
        if not self.can_import or self.loading:
            return Spacer()
        else:
            return Container(
                Row(
                    Icon("building-store", size=20),
                    Column(
                        Text("You saved a business profile before",
                             weight="medium"),
                        Text("Copy it into Places once. The old profile "
                             "stays as it is.", variant="muted"),
                        gap=4,
                    ),
                    Spacer(),
                    self.import_button(),
                    gap=16, align="center",
                ),
                variant="card", padding=16,
            )

    def import_button(self):
        if self.importing:
            return Button("Importing...", disabled=True)
        else:
            return Button("Import my saved profile", variant="outline-gray",
                          icon="download", on_click=self.import_profile)

    def body(self):
        if self.loading:
            return LoadingState("Loading places...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.needs_setup and self.setting_up:
            return EmptyState(
                "map-pin", "Setting up places",
                "Creating the directory for this business.",
                Button("Setting up...", disabled=True),
            )
        elif self.needs_setup:
            return EmptyState(
                "map-pin", "No places directory here yet",
                "It is not set up in this business, or you cannot see it.",
                Button("Set up places", on_click=self.set_up),
            )
        elif len(self.rows) == 0:
            return EmptyState(
                "map-pin", "No places yet",
                "Add the first host experience tourists can visit.",
                Button("Add place", icon="plus", on_click=self.add_place),
            )
        else:
            return Table(
                TableHeader(
                    TableCell(title=""),
                    TableCell(title="Name"),
                    TableCell(title="Category"),
                    TableCell(title="Neighborhood"),
                    TableCell(title="Active"),
                    TableCell(title=""),
                ),
                *[TableRow(
                    TableCell(Row(
                        Image(it["cover"], width=64, height=48, radius=4,
                              fit="cover", alt="Cover photo",
                              visible=it["cover"] != ""),
                        Container(Icon("photo", size=20), width=64,
                                  height=48, padding=14,
                                  style={"background":
                                         "var(--color-surface-sunken)",
                                         "borderRadius": "var(--radius-sm)"},
                                  visible=it["cover"] == ""),
                    )),
                    TableCell(Text(it["name"], weight="medium")),
                    TableCell(CategoryTag(it["category"])),
                    TableCell(Text(it["neighborhood"], variant="muted")),
                    TableCell(Switch(
                        checked=it["active"],
                        on_change=lambda v: self.toggle_active(it["id"], v),
                        size="sm")),
                    TableCell(
                        Button("", icon="chevron-right", variant="ghost-gray",
                               aria_label="Edit place",
                               on_click=lambda: self.open_place(it["id"])),
                        align="end",
                    ),
                ) for it in self.items],
                search="Search places",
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
            return Text(f"{len(self.rows)} places", variant="caption")
