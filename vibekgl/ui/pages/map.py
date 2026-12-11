"""The map: every active place as a pin on a pannable raster-tile Canvas.
Web Mercator maths, hit-testing and tile layout run in handlers; build()
only draws State. Tap a pin for its details beside the map (a Drawer on
phones). Drag to pan, scroll or use the buttons to zoom."""
import math

from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, Spacer,
    Text, Button, Icon, Image, Divider, Drawer, Canvas, CanvasImage, Circle,
    biz_url, navigate, on_table_change, set_title, store, http, viewport,
    workpeg,
)

from components import (
    CategoryTag, EmptyState, ErrorState, LoadingState, PageHeader,
)

TABLE_NAMESPACE = "places"
LIMIT = 500
TILE = 256
HIT = 14            # px: a tap this close to a pin selects it
MIN_ZOOM = 3
MAX_ZOOM = 18
WHEEL_STEP = 100    # scroll delta per zoom step, so a trackpad does not race


class MapPage(App):
    table = State("")
    loading = State(True)
    needs_setup = State(False)
    error = State("")
    token = State("")
    width = State(1280)        # the canvas's logical size; CSS scales it down
    height = State(720)
    zoom = State(13)
    cx = State(0.0)            # map centre in world pixels at this zoom
    cy = State(0.0)
    last = State([0, 0])
    start = State([0, 0])
    moved = State(False)
    wheel = State(0)
    tiles = State([])
    places = State([])         # active places that have coordinates
    markers = State([])        # screen coords of each place, for draw + hits
    hidden = State(0)          # active places without coordinates
    selected = State(0)        # row id of the open place, 0 for none
    sel = State({})
    legend = State([
        {"label": "Food", "color": "#ea580c"},
        {"label": "Artisan", "color": "#7c3aed"},
        {"label": "Culture", "color": "#0891b2"},
        {"label": "Nature", "color": "#16a34a"},
        {"label": "Guide", "color": "#2563eb"},
    ])

    async def on_mount(self):
        store.page_title = "Map"
        set_title("Map")
        on_table_change(self.changed)      # register BEFORE the first await
        if viewport.compact:
            self.width = 600
            self.height = 720
        self.cx = self.lng_x(30.0750)
        self.cy = self.lat_y(-1.9500)
        self.layout()
        # The public Mapbox token lives in public/mapbox.json (git-ignored).
        # Without it the map falls back to OpenStreetMap tiles.
        try:
            cfg = await http.get("/mapbox.json")
            self.token = cfg.get("token", "")
        except Exception as e:
            self.token = ""
        await self.load()

    async def changed(self, event):
        await self.load()

    async def load(self):
        try:
            if self.table == "":
                tables = await workpeg.get_tables(TABLE_NAMESPACE)
                self.table = tables[0]["uuid"] if len(tables) > 0 else ""
            self.needs_setup = self.table == ""
            if self.table != "":
                rows = await workpeg.get_rows(self.table, limit=LIMIT)
                out = []
                hidden = 0
                for r in rows:
                    d = r["data"]
                    lat = d.get("latitude", None)
                    lng = d.get("longitude", None)
                    active = d.get("active", True) != False
                    if active and (lat is None or lng is None):
                        hidden += 1
                    elif active:
                        photo = d.get("photo_1", "") or ""
                        cat = d.get("category", "") or ""
                        out.append({
                            "id": r["id"],
                            "name": (d.get("business_name", "")
                                     or "Unnamed place"),
                            "tagline": d.get("tagline", ""),
                            "category": cat,
                            "neighborhood": d.get("neighborhood", ""),
                            "meeting_point": d.get("meeting_point", ""),
                            "languages": d.get("languages", ""),
                            "momo": d.get("momo_pay_code", ""),
                            "cover": (workpeg.files.link(photo)
                                      if photo != "" else ""),
                            "lat": lat,
                            "lng": lng,
                            "color": self.color_for(cat),
                        })
                self.places = out
                self.hidden = hidden
                still = next((p for p in out if p["id"] == self.selected),
                             None)
                if still is None:
                    self.selected = 0
                    self.sel = {}
                else:
                    self.sel = still
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False
        self.layout()

    async def retry(self):
        self.loading = True
        await self.load()

    def color_for(self, category):
        if category == "food":
            return "#ea580c"
        elif category == "artisan":
            return "#7c3aed"
        elif category == "culture":
            return "#0891b2"
        elif category == "nature":
            return "#16a34a"
        elif category == "guide":
            return "#2563eb"
        return "#6b7280"

    def tile_url(self, x, y):
        n = int(math.pow(2, self.zoom))
        wx = ((x % n) + n) % n          # wrap around the antimeridian
        if self.token != "":
            return f"https://api.mapbox.com/styles/v1/mapbox/streets-v12/tiles/256/{self.zoom}/{wx}/{y}?access_token={self.token}"
        return f"https://tile.openstreetmap.org/{self.zoom}/{wx}/{y}.png"

    def lng_x(self, lng):
        return (lng + 180) / 360 * TILE * math.pow(2, self.zoom)

    def lat_y(self, lat):
        s = math.sin(lat * math.pi / 180)
        return ((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi))
                * TILE * math.pow(2, self.zoom))

    def layout(self):
        left = self.cx - self.width / 2
        top = self.cy - self.height / 2
        tx0 = math.floor(left / TILE)
        ty0 = math.floor(top / TILE)
        cols = math.ceil(self.width / TILE) + 1
        rows = math.ceil(self.height / TILE) + 1
        n = math.pow(2, self.zoom)
        out = []
        for i in range(cols):
            for j in range(rows):
                if ty0 + j >= 0 and ty0 + j < n:
                    out.append({
                        "src": self.tile_url(tx0 + i, ty0 + j),
                        "x": (tx0 + i) * TILE - left,
                        "y": (ty0 + j) * TILE - top,
                    })
        self.tiles = out
        marks = []
        for p in self.places:
            marks.append({
                "id": p["id"],
                "x": self.lng_x(p["lng"]) - left,
                "y": self.lat_y(p["lat"]) - top,
                "color": p["color"],
                "on": p["id"] == self.selected,
            })
        self.markers = marks

    def press(self, p):
        self.last = p
        self.start = p
        self.moved = False

    def drag(self, p):
        if (abs(p[0] - self.start[0]) > 4 or abs(p[1] - self.start[1]) > 4):
            self.moved = True
        self.cx = self.cx - (p[0] - self.last[0])
        self.cy = self.cy - (p[1] - self.last[1])
        self.last = p
        self.layout()

    def tap(self, p):
        """Nearest pin within HIT px of the tap, in State-held screen
        coords. A click that ends a drag is not a tap."""
        if self.moved:
            self.moved = False
            return
        best = 0
        best_d = HIT * HIT + 1
        for m in self.markers:
            dx = m["x"] - p[0]
            dy = m["y"] - p[1]
            d = dx * dx + dy * dy
            if d < best_d:
                best_d = d
                best = m["id"]
        if best != 0:
            self.select(best)

    def select(self, place_id):
        self.selected = place_id
        found = next((x for x in self.places if x["id"] == place_id), None)
        self.sel = found if found is not None else {}
        self.layout()

    def close_panel(self):
        self.selected = 0
        self.sel = {}
        self.layout()

    def set_zoom(self, z):
        if z < MIN_ZOOM or z > MAX_ZOOM:
            return
        f = math.pow(2, z - self.zoom)
        self.zoom = z
        self.cx = self.cx * f
        self.cy = self.cy * f
        self.layout()

    def zoom_in(self):
        self.set_zoom(self.zoom + 1)

    def zoom_out(self):
        self.set_zoom(self.zoom - 1)

    def scrolled(self, delta):
        self.wheel = self.wheel + delta[1]
        if self.wheel <= -WHEEL_STEP:
            self.wheel = 0
            self.set_zoom(self.zoom + 1)
        elif self.wheel >= WHEEL_STEP:
            self.wheel = 0
            self.set_zoom(self.zoom - 1)

    def center_on(self):
        if len(self.sel) == 0:
            return
        if self.zoom < 15:
            self.set_zoom(15)
        self.cx = self.lng_x(self.sel["lng"])
        self.cy = self.lat_y(self.sel["lat"])
        self.layout()

    def edit(self):
        if len(self.sel) > 0:
            navigate(biz_url(f"/places/{self.sel['id']}"))

    def go_places(self):
        navigate(biz_url("/places"))

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Explore Kigali", "Every active place, by category.",
                    Row(
                        Button("", icon="plus", aria_label="Zoom in",
                               variant="outline-gray", on_click=self.zoom_in),
                        Button("", icon="minus", aria_label="Zoom out",
                               variant="outline-gray",
                               on_click=self.zoom_out),
                        gap=8,
                    ),
                ),
                self.notice(),
                self.body(),
                Drawer(self.panel(), open=viewport.compact and
                       self.selected != 0,
                       on_close=self.close_panel, title="Place"),
                gap=24,
            ),
            all=24,
        )

    def notice(self):
        if self.loading:
            return LoadingState("Loading places...")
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
                Button("Go to Places", on_click=self.go_places),
            )
        elif len(self.places) == 0:
            return EmptyState(
                "map-pin", "No places on the map yet",
                "Mark a place active and give it a latitude and longitude.",
                Button("Go to Places", on_click=self.go_places),
            )
        else:
            return Text(
                f"{self.hidden} active places have no location yet.",
                variant="caption", visible=self.hidden > 0)

    def body(self):
        if viewport.compact:
            return Column(self.map_view(), gap=8)
        else:
            return Row(
                Expanded(self.map_view()),
                Container(self.panel(), variant="card", padding=16,
                          width=360),
                gap=24, align="start",
            )

    def map_view(self):
        return Column(
            Canvas(
                *[CanvasImage(t["src"], x=t["x"], y=t["y"], w=TILE, h=TILE)
                  for t in self.tiles],
                # The selected pin: a ring, then a larger dot.
                *[Circle(x=m["x"], y=m["y"], r=18, stroke=m["color"],
                         width=3, fill="#ffffff", opacity=0.9)
                  for m in self.markers if m["on"]],
                *[Circle(x=m["x"], y=m["y"], r=12 if m["on"] else 8,
                         fill=m["color"], stroke="#ffffff", width=2)
                  for m in self.markers],
                width=self.width, height=self.height, background="#e5e7eb",
                on_press=self.press, on_drag=self.drag, on_click=self.tap,
                on_wheel=self.scrolled,
            ),
            Row(
                Wrap(
                    *[Row(
                        Canvas(Circle(x=6, y=6, r=5, fill=c["color"]),
                               width=12, height=12),
                        Text(c["label"], variant="caption"),
                        gap=4, align="center",
                    ) for c in self.legend],
                    spacing=16,
                ),
                Spacer(),
                Text("© Mapbox © OpenStreetMap contributors",
                     variant="caption"),
                gap=16, align="center",
            ),
            gap=8,
        )

    def panel(self):
        if len(self.sel) == 0:
            return Column(
                Icon("map-pin", size=24),
                Text("Tap a pin", variant="heading"),
                Text(f"{len(self.places)} places on the map. Drag to move, "
                     "scroll to zoom.", variant="muted"),
                gap=8,
            )
        else:
            return Column(
                Image(self.sel["cover"], height=180, radius=8, fit="cover",
                      alt="Cover photo", visible=self.sel["cover"] != ""),
                Row(
                    Expanded(Text(self.sel["name"], variant="heading")),
                    CategoryTag(self.sel["category"]),
                    gap=8, align="center",
                ),
                Text(self.sel["tagline"], variant="muted",
                     visible=self.sel["tagline"] != ""),
                Divider(),
                Row(Icon("map-pin", size=16),
                    Text(self.sel["neighborhood"], variant="caption"),
                    gap=8, align="center",
                    visible=self.sel["neighborhood"] != ""),
                Row(Icon("flag", size=16),
                    Text("Meet at " + self.sel["meeting_point"],
                         variant="caption"),
                    gap=8, align="center",
                    visible=self.sel["meeting_point"] != ""),
                Row(Icon("language", size=16),
                    Text(self.sel["languages"], variant="caption"),
                    gap=8, align="center",
                    visible=self.sel["languages"] != ""),
                Row(Icon("cash", size=16),
                    Text("MoMo Pay " + self.sel["momo"], variant="caption"),
                    gap=8, align="center",
                    visible=self.sel["momo"] != ""),
                Row(
                    Button("Edit", icon="pencil", on_click=self.edit),
                    Button("Center on map", icon="focus-2",
                           variant="outline-gray", on_click=self.center_on),
                    gap=8,
                ),
                gap=16,
            )
