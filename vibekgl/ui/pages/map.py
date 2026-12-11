"""The map: every active place as a pin, with guest reviews, so a host sees
how their place and the others are doing. Tiles, pins, hit-testing and the
ranking are worked out in handlers; build() only draws State.

Zoom is smooth: the tile level is a whole number and `scale` (0.71 to 1.41)
stretches it between levels, anchored on the pointer. The level below is
drawn underneath, so new tiles never leave a hole while they load.
Keep this file ASCII-only: the compiler reads it as cp1252, so write
symbols as escapes ("\u00a9")."""
import math

from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, Spacer,
    Text, Button, Icon, Image, Divider, Drawer, Modal, Pill, Select, Form,
    Field, Input, TextInput, TextArea, Switch, Canvas, CanvasImage,
    CanvasText, Circle, Rect, Path, Ellipse, Group, Stack, Positioned,
    ToggleGroup, ToggleButton, biz_url, dates, navigate, on_table_change,
    set_title, store, http, toast, viewport, workpeg, required,
)

from components import (
    CategoryTag, EmptyState, ErrorState, LoadingState, PageHeader, Stars,
)

PLACES = "places"
REVIEWS = "reviews"
LIMIT = 500
REVIEW_LIMIT = 2000
TILE = 256
W = 1280            # the wide canvas, logical px; CSS scales it to fit
H = 720
PW = 600            # the phone canvas: the middle of the wide one
OFF = 340           # (W - PW) / 2
HIT = 16            # px: a tap this close to a pin's head selects it
HEAD = 24           # px from a pin's tip up to the middle of its head
PICKED = "#e11d48"  # the selected pin
MIN_ZOOM = 3
MAX_ZOOM = 18
UP = 1.4142         # scale past this moves up a tile level
DOWN = 0.7071       # and below this, down one
BOARD = 20          # places listed in the ranking
# The wide map keeps W:H = 16:9, so in its query box 1cqw of width is
# 0.5625cqw of height: 31cqw is about 55% of the map's height.
PANEL_MAX = "31cqw"
CARD_MAX = "calc(56.25cqw - 104px)"   # the map's height minus the top bar


class MapPage(App):
    table = State("")
    rtable = State("")
    loading = State(True)
    needs_setup = State(False)
    error = State("")
    setting_up = State(False)
    token = State("")
    style = State("map")       # "map" or "satellite"
    zoom = State(13)           # the tile level
    scale = State(1.0)         # screen px per world px at that level
    cx = State(0.0)            # map centre in world px at the tile level
    cy = State(0.0)
    last = State([0, 0])
    start = State([0, 0])
    moved = State(False)
    hover = State([640, 360])  # the pointer, where the wheel zooms
    tiles = State([])
    under = State([])          # the level below, drawn first as a backdrop
    markers = State([])
    labels = State([])
    rows = State([])           # place rows as read
    reviews = State([])        # review rows as read
    places = State([])         # active places with coordinates, with stats
    hidden = State(0)
    board = State([])          # the ranking for the chosen category
    ranked = State(0)          # how many in the ranking have reviews
    options = State([])        # "Find a place"
    category = State("all")
    found = State("")
    selected = State(0)
    panel_open = State(True)   # the comparison panel; closed on phones
    shown_count = State(0)     # places in the chosen category
    sel = State({})
    sel_reviews = State([])
    reviewing = State(False)
    r_rating = State("5")
    r_name = State("")
    r_comment = State("")
    r_recommend = State(True)
    r_saving = State(False)
    legend = State([
        {"label": "Food", "color": "#ea580c"},
        {"label": "Artisan", "color": "#7c3aed"},
        {"label": "Culture", "color": "#0891b2"},
        {"label": "Nature", "color": "#16a34a"},
        {"label": "Guide", "color": "#2563eb"},
        {"label": "Supermarket", "color": "#0f766e"},
        {"label": "Market", "color": "#be185d"},
    ])

    async def on_mount(self):
        store.page_title = "Map"
        set_title("Map")
        on_table_change(self.changed)      # register BEFORE the first await
        self.panel_open = not viewport.compact
        self.cx = self.lng_x(30.0750, self.zoom)
        self.cy = self.lat_y(-1.9500, self.zoom)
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
        if not self.r_saving:
            await self.load()

    # --- data -------------------------------------------------------------

    async def load(self):
        try:
            if self.table == "":
                found = await workpeg.get_tables(PLACES)
                self.table = found[0]["uuid"] if len(found) > 0 else ""
            if self.rtable == "":
                found = await workpeg.get_tables(REVIEWS)
                self.rtable = found[0]["uuid"] if len(found) > 0 else ""
            self.needs_setup = self.table == ""
            if self.table != "":
                self.rows = await workpeg.get_rows(self.table, limit=LIMIT)
            if self.rtable != "":
                self.reviews = await workpeg.get_rows(self.rtable,
                                                      limit=REVIEW_LIMIT)
            self.compute()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False
        self.layout()

    async def retry(self):
        self.loading = True
        await self.load()

    def star_icons(self, avg):
        out = []
        for k in range(5):
            if avg >= k + 0.75:
                out.append("star-filled")
            elif avg >= k + 0.25:
                out.append("star-half-filled")
            else:
                out.append("star")
        return out

    def category_label(self, category):
        if category == "food":
            return "Food"
        elif category == "artisan":
            return "Artisan"
        elif category == "culture":
            return "Culture"
        elif category == "nature":
            return "Nature"
        elif category == "guide":
            return "Guide"
        elif category == "supermarket":
            return "Supermarket"
        elif category == "market":
            return "Market"
        return "Other"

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
        elif category == "supermarket":
            return "#0f766e"
        elif category == "market":
            return "#be185d"
        return "#6b7280"

    def compute(self):
        """Stats per place from the reviews, then each place's rank overall
        and in its category, then the ranking for the chosen category."""
        stats = {}
        cat_sum = {}
        cat_n = {}
        for rv in self.reviews:
            d = rv["data"]
            key = f"{d.get('place_id', 0)}"
            rating = d.get("rating", 0) or 0
            if key not in stats:
                stats[key] = {"n": 0, "sum": 0, "rec": 0}
            stats[key]["n"] += 1
            stats[key]["sum"] += rating
            if d.get("recommend", False):
                stats[key]["rec"] += 1
        out = []
        hidden = 0
        for r in self.rows:
            d = r["data"]
            lat = d.get("latitude", None)
            lng = d.get("longitude", None)
            active = d.get("active", True) != False
            if active and (lat is None or lng is None):
                hidden += 1
            elif active:
                photo = d.get("photo_1", "") or ""
                cat = d.get("category", "") or ""
                key = f"{r['id']}"
                st = stats[key] if key in stats else {"n": 0, "sum": 0,
                                                      "rec": 0}
                n = st["n"]
                avg = st["sum"] / n if n > 0 else 0
                if n > 0:
                    cat_sum[cat] = (cat_sum[cat] if cat in cat_sum
                                    else 0) + st["sum"]
                    cat_n[cat] = (cat_n[cat] if cat in cat_n else 0) + n
                out.append({
                    "id": r["id"],
                    "name": d.get("business_name", "") or "Unnamed place",
                    "tagline": d.get("tagline", ""),
                    "category": cat,
                    "cat_label": self.category_label(cat),
                    "neighborhood": d.get("neighborhood", ""),
                    "meeting_point": d.get("meeting_point", ""),
                    "languages": d.get("languages", ""),
                    "momo": d.get("momo_pay_code", ""),
                    "cover": (workpeg.files.link(photo) if photo != ""
                              else ""),
                    "lat": lat,
                    "lng": lng,
                    "color": self.color_for(cat),
                    "n": n,
                    "avg": avg,
                    "icons": self.star_icons(avg),
                    "avg_text": f"{avg:.1f}" if n > 0 else "",
                    "score_text": (f"{avg:.1f} from {n} reviews" if n > 1
                                   else (f"{avg:.1f} from 1 review" if n == 1
                                         else "No reviews yet")),
                    "rec_text": (f"{math.floor(st['rec'] * 100 / n + 0.5)}% "
                                 "would recommend it" if n > 0 else ""),
                    # Best first: rating, then how many people said so.
                    "score": avg * 10000 + n if n > 0 else -1,
                    "rank": 0,
                    "cat_rank": 0,
                    "cat_total": 0,
                    "rank_text": "",
                    "cat_avg_text": "",
                })
        # Order by score, best first (sorted(key=) is not in the subset).
        order = []
        taken = {}
        for i in range(len(out)):
            best = -1
            for j in range(len(out)):
                if (f"{j}" not in taken
                        and (best == -1 or out[j]["score"] > out[best]["score"])):
                    best = j
            taken[f"{best}"] = True
            order.append(out[best])
        counts = {}
        totals = {}
        for p in order:
            totals[p["category"]] = (totals[p["category"]]
                                     if p["category"] in totals else 0) + 1
        for i in range(len(order)):
            p = order[i]
            c = p["category"]
            counts[c] = (counts[c] if c in counts else 0) + 1
            p["rank"] = i + 1
            p["cat_rank"] = counts[c]
            p["cat_total"] = totals[c]
            if p["n"] > 0:
                p["rank_text"] = (f"#{i + 1} of {len(order)} places, "
                                  f"#{counts[c]} of {totals[c]} in "
                                  f"{p['cat_label']}")
            if c in cat_n:
                p["cat_avg_text"] = (f"{p['cat_label']} places average "
                                     f"{cat_sum[c] / cat_n[c]:.1f}")
        self.places = order
        self.hidden = hidden
        self.options = [{"value": f"{p['id']}", "label": p["name"]}
                        for p in order]
        self.make_board()
        self.refresh_selected()

    def make_board(self):
        shown = [p for p in self.places
                 if self.category == "all" or p["category"] == self.category]
        self.board = shown[:BOARD]
        self.shown_count = len(shown)
        self.ranked = len([p for p in shown if p["n"] > 0])

    def refresh_selected(self):
        still = next((p for p in self.places if p["id"] == self.selected),
                     None)
        if still is None:
            self.selected = 0
            self.sel = {}
            self.sel_reviews = []
        else:
            self.sel = still
            mine = []
            for rv in self.reviews:
                d = rv["data"]
                if d.get("place_id", 0) == self.selected and len(mine) < 5:
                    rating = d.get("rating", 0) or 0
                    mine.append({
                        "id": rv["id"],
                        "icons": self.star_icons(rating),
                        "who": d.get("reviewer", "") or "A guest",
                        "comment": d.get("comment", ""),
                        "date": dates.format(dates.to_epoch(
                            rv["created_at"][:19], "UTC"), "medium"),
                    })
            self.sel_reviews = mine

    async def set_up_reviews(self):
        if self.setting_up or self.rtable != "":
            return
        self.setting_up = True
        try:
            made = await workpeg.create_table({
                "name": "Reviews",
                "namespace": REVIEWS,
                # Owner and staff read and write; everyone on the business,
                # guests included, reads and writes too, so tourists can
                # leave a review.
                "permission": "766",
                "columns": [
                    {"id": "place_id", "name": "Place", "type": "number",
                     "position": 1000, "required": True},
                    {"id": "rating", "name": "Rating", "type": "number",
                     "position": 2000, "required": True,
                     "options": {"min": 1, "max": 5}},
                    {"id": "reviewer", "name": "Reviewer", "type": "text",
                     "position": 3000},
                    {"id": "comment", "name": "Comment", "type": "text",
                     "position": 4000},
                    {"id": "recommend", "name": "Would recommend",
                     "type": "boolean", "position": 5000},
                ],
            })
            self.rtable = made["uuid"]
            await self.load()
        except Exception as e:
            found = await workpeg.get_tables(REVIEWS)
            self.rtable = found[0]["uuid"] if len(found) > 0 else ""
            if self.rtable == "":
                toast(e.message, kind="danger")
        self.setting_up = False

    # --- reviews form ----------------------------------------------------

    def open_review(self):
        self.r_rating = "5"
        self.r_name = ""
        self.r_comment = ""
        self.r_recommend = True
        self.reviewing = True

    def close_review(self):
        self.reviewing = False

    def set_r_rating(self, value):
        self.r_rating = value

    def set_r_name(self, value):
        self.r_name = value

    def set_r_comment(self, value):
        self.r_comment = value

    def set_r_recommend(self, value):
        self.r_recommend = value

    async def save_review(self, values):
        if self.r_saving or self.rtable == "" or self.selected == 0:
            return
        self.r_saving = True
        top = self.reviews[0]["position"] if len(self.reviews) > 0 else 0
        try:
            await workpeg.add_row(self.rtable, {
                "data": {"place_id": self.selected,
                         "rating": int(self.r_rating),
                         "reviewer": self.r_name.strip(),
                         "comment": self.r_comment.strip(),
                         "recommend": self.r_recommend},
                "position": top + 1000,
            })
            self.reviewing = False
            toast("Thanks, your review is in", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.r_saving = False
        await self.load()

    # --- map maths ---------------------------------------------------------

    def lng_x(self, lng, z):
        return (lng + 180) / 360 * TILE * math.pow(2, z)

    def lat_y(self, lat, z):
        s = math.sin(lat * math.pi / 180)
        return ((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi))
                * TILE * math.pow(2, z))

    def tile_url(self, z, x, y):
        n = int(math.pow(2, z))
        wx = ((x % n) + n) % n             # wrap around the antimeridian
        if self.token != "":
            if self.style == "satellite":
                return f"https://api.mapbox.com/styles/v1/mapbox/satellite-streets-v12/tiles/256/{z}/{wx}/{y}@2x?access_token={self.token}"
            return f"https://api.mapbox.com/styles/v1/mapbox/streets-v12/tiles/256/{z}/{wx}/{y}@2x?access_token={self.token}"
        return f"https://tile.openstreetmap.org/{z}/{wx}/{y}.png"

    def tile_layer(self, z, cx, cy, scale):
        size = TILE * scale
        left = cx - (W / 2) / scale
        top = cy - (H / 2) / scale
        tx0 = math.floor(left / TILE)
        ty0 = math.floor(top / TILE)
        cols = math.ceil(W / size) + 1
        rows = math.ceil(H / size) + 1
        n = math.pow(2, z)
        out = []
        for i in range(cols):
            for j in range(rows):
                if ty0 + j >= 0 and ty0 + j < n:
                    out.append({
                        "src": self.tile_url(z, tx0 + i, ty0 + j),
                        "x": ((tx0 + i) * TILE - cx) * scale + W / 2,
                        "y": ((ty0 + j) * TILE - cy) * scale + H / 2,
                        "s": size + 0.5,     # a hair over, so no seams
                    })
        return out

    def layout(self):
        self.tiles = self.tile_layer(self.zoom, self.cx, self.cy, self.scale)
        if self.zoom > MIN_ZOOM:
            self.under = self.tile_layer(self.zoom - 1, self.cx / 2,
                                         self.cy / 2, self.scale * 2)
        else:
            self.under = []
        show_labels = self.zoom + math.log(self.scale) / math.log(2) >= 13.5
        marks = []
        labels = []
        for p in self.places:
            if self.category == "all" or p["category"] == self.category:
                x = ((self.lng_x(p["lng"], self.zoom) - self.cx) * self.scale
                     + W / 2)
                y = ((self.lat_y(p["lat"], self.zoom) - self.cy) * self.scale
                     + H / 2)
                if x > -40 and x < W + 40 and y > -40 and y < H + 40:
                    on = p["id"] == self.selected
                    size = 1.3 if on else 1.0
                    marks.append({"id": p["id"], "x": x, "y": y,
                                  "hy": y - HEAD * size, "size": size,
                                  "color": PICKED if on else p["color"],
                                  "on": on})
                    if (show_labels or on) and p["n"] > 0:
                        labels.append({"x": x + 14 * size + 4,
                                       "y": y - HEAD * size,
                                       "text": "\u2605 " + p["avg_text"]})
        self.markers = marks
        self.labels = labels

    def zoom_at(self, factor, ax, ay):
        """Zoom by `factor`, keeping the world point under (ax, ay) still."""
        wx = self.cx + (ax - W / 2) / self.scale
        wy = self.cy + (ay - H / 2) / self.scale
        s = self.scale * factor
        z = self.zoom
        for k in range(6):
            if s >= UP and z < MAX_ZOOM:
                z += 1
                s = s / 2
                wx = wx * 2
                wy = wy * 2
            elif s < DOWN and z > MIN_ZOOM:
                z -= 1
                s = s * 2
                wx = wx / 2
                wy = wy / 2
        if z == MAX_ZOOM and s > 1.4:
            s = 1.4
        if z == MIN_ZOOM and s < 1:
            s = 1
        self.zoom = z
        self.scale = s
        self.cx = wx - (ax - W / 2) / s
        self.cy = wy - (ay - H / 2) / s
        self.layout()

    # --- pointer: the wide canvas's own coordinates ------------------------

    def press(self, p):
        self.last = p
        self.start = p
        self.moved = False

    def drag(self, p):
        if abs(p[0] - self.start[0]) > 4 or abs(p[1] - self.start[1]) > 4:
            self.moved = True
        self.cx = self.cx - (p[0] - self.last[0]) / self.scale
        self.cy = self.cy - (p[1] - self.last[1]) / self.scale
        self.last = p
        self.layout()

    def move(self, p):
        # Only a real move is kept: each write draws the page again.
        if abs(p[0] - self.hover[0]) >= 12 or abs(p[1] - self.hover[1]) >= 12:
            self.hover = p

    def scrolled(self, delta):
        dy = delta[1]
        if dy > 240:
            dy = 240
        elif dy < -240:
            dy = -240
        self.zoom_at(math.exp(-dy * 0.002), self.hover[0], self.hover[1])

    def double(self, p):
        self.zoom_at(2, p[0], p[1])

    def tap(self, p):
        """Nearest pin within HIT px, in State-held screen coords. A click
        that ends a drag is not a tap; a tap on empty map closes the panel."""
        if self.moved:
            self.moved = False
            return
        best = 0
        best_d = HIT * HIT + 1
        for m in self.markers:
            dx = m["x"] - p[0]
            dy = m["hy"] - p[1]
            d = dx * dx + dy * dy
            if d < best_d:
                best_d = d
                best = m["id"]
        if best != 0:
            self.select(best)
        else:
            self.close_panel()

    # The phone canvas is the middle PW px of the wide one.

    def press_p(self, p):
        self.press([p[0] + OFF, p[1]])

    def drag_p(self, p):
        self.drag([p[0] + OFF, p[1]])

    def move_p(self, p):
        self.move([p[0] + OFF, p[1]])

    def double_p(self, p):
        self.double([p[0] + OFF, p[1]])

    def tap_p(self, p):
        self.tap([p[0] + OFF, p[1]])

    # --- actions -----------------------------------------------------------

    def select(self, place_id):
        self.selected = place_id
        self.refresh_selected()
        self.layout()

    def close_panel(self):
        self.selected = 0
        self.refresh_selected()
        self.layout()

    def toggle_panel(self):
        self.panel_open = not self.panel_open

    def pick(self, place_id):
        self.select(place_id)
        self.center_on()

    def find(self, value):
        self.found = value
        if value != "" and value is not None:
            self.pick(int(value))

    def zoom_in(self):
        self.zoom_at(2, W / 2, H / 2)

    def zoom_out(self):
        self.zoom_at(0.5, W / 2, H / 2)

    def center_on(self):
        if len(self.sel) == 0:
            return
        if self.zoom < 15:
            self.zoom = 15
            self.scale = 1.0
        self.cx = self.lng_x(self.sel["lng"], self.zoom)
        self.cy = self.lat_y(self.sel["lat"], self.zoom)
        self.layout()

    def set_category(self, category):
        self.category = category
        self.make_board()
        if (len(self.sel) > 0 and category != "all"
                and self.sel["category"] != category):
            self.selected = 0
            self.refresh_selected()
        self.layout()

    def show_all(self):
        self.set_category("all")

    def show_food(self):
        self.set_category("food")

    def show_artisan(self):
        self.set_category("artisan")

    def show_culture(self):
        self.set_category("culture")

    def show_nature(self):
        self.set_category("nature")

    def show_guide(self):
        self.set_category("guide")

    def show_supermarket(self):
        self.set_category("supermarket")

    def show_market(self):
        self.set_category("market")

    def set_style(self, value):
        if value == "map" or value == "satellite":
            self.style = value
            self.layout()

    def edit(self):
        if len(self.sel) > 0:
            navigate(biz_url(f"/places/{self.sel['id']}"))

    def go_places(self):
        navigate(biz_url("/places"))

    # --- drawing -----------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Explore Kigali",
                    "Every active place, and how guests rate it.",
                    Row(
                        Button("", icon="zoom-in", aria_label="Zoom in",
                               variant="outline-gray", on_click=self.zoom_in),
                        Button("", icon="zoom-out", aria_label="Zoom out",
                               variant="outline-gray",
                               on_click=self.zoom_out),
                        gap=8,
                    ),
                ),
                self.notice(),
                self.body(),
                Drawer(self.details(), open=viewport.compact and
                       self.selected != 0,
                       on_close=self.close_panel, title="Place"),
                Modal(self.review_form(), open=self.reviewing,
                      on_close=self.close_review, title="Rate this place"),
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
            return Column(
                Row(Expanded(self.filters()), self.style_switch(), gap=8,
                    align="center"),
                self.phone_map(), self.compare(), gap=16)
        else:
            return self.wide_map()

    def compare(self):
        """The comparison, or the pill that brings it back."""
        if self.panel_open:
            return Container(self.ranking(), variant="card", padding=16,
                             style={"maxHeight": PANEL_MAX,
                                    "overflowY": "auto",
                                    "boxSizing": "border-box",
                                    "@compact": {"maxHeight": "none"}})
        else:
            return Container(
                Button(f"Compare places ({self.shown_count})",
                       icon="chevron-down", variant="ghost-gray", size="sm",
                       aria_label="Show how places compare",
                       on_click=self.toggle_panel),
                variant="card", padding=4,
                style={"borderRadius": "var(--radius-lg)"},
            )

    def pin_card(self):
        """The selected pin, bottom-left over the map. Its height stops
        below the filters and the style switch, so it never covers them."""
        if len(self.sel) == 0:
            return Spacer()
        else:
            return Container(self.pin_body(), variant="card", padding=16,
                             style={"maxHeight": CARD_MAX,
                                    "overflowY": "auto",
                                    "boxSizing": "border-box"})

    def filters(self):
        return Wrap(
            Pill("All", selected=self.category == "all",
                 on_click=self.show_all),
            Pill("Food", selected=self.category == "food",
                 on_click=self.show_food),
            Pill("Artisan", selected=self.category == "artisan",
                 on_click=self.show_artisan),
            Pill("Culture", selected=self.category == "culture",
                 on_click=self.show_culture),
            Pill("Nature", selected=self.category == "nature",
                 on_click=self.show_nature),
            Pill("Guide", selected=self.category == "guide",
                 on_click=self.show_guide),
            Pill("Supermarket", selected=self.category == "supermarket",
                 on_click=self.show_supermarket),
            Pill("Market", selected=self.category == "market",
                 on_click=self.show_market),
            spacing=8,
        )

    def style_switch(self):
        return ToggleGroup(
            ToggleButton(Row(Icon("map", size=16), Text("Map"), gap=4,
                             align="center"), value="map"),
            ToggleButton(Row(Icon("stack-2", size=16), Text("Satellite"),
                             gap=4, align="center"), value="satellite"),
            value=self.style, on_change=self.set_style, size="sm",
            label="Map style",
        )

    def wide_map(self):
        # The map fills the width; the filters, the style switch and the
        # ranking sit over it, inside the page's own layer (below the bar).
        return Column(
            Container(Stack(
                Canvas(
                *[CanvasImage(t["src"], x=t["x"], y=t["y"], w=t["s"],
                              h=t["s"]) for t in self.under],
                *[CanvasImage(t["src"], x=t["x"], y=t["y"], w=t["s"],
                              h=t["s"]) for t in self.tiles],
                *[Group(
                    Circle(x=0, y=0, r=46, fill="rgba(225,29,72,0.14)"),
                    Circle(x=0, y=0, r=30, fill="rgba(225,29,72,0.22)"),
                    Circle(x=0, y=0, r=16, fill="rgba(225,29,72,0.30)"),
                    x=m["x"], y=m["y"]) for m in self.markers if m["on"]],
                *[Group(
                    Ellipse(x=0, y=0, rx=7, ry=2.5, fill="rgba(0,0,0,0.35)"),
                    Path(points=[[0, 0], [-6, -9], [-11, -16], [-13, -24],
                                 [-11, -32], [-6, -37], [0, -38], [6, -37],
                                 [11, -32], [13, -24], [11, -16], [6, -9]],
                         closed=True, smooth=True, fill=m["color"],
                         stroke="#ffffff", width=1.5),
                    Rect(x=-7, y=-31, w=14, h=4, radius=1, fill="#ffffff"),
                    Rect(x=-6, y=-27, w=12, h=9, fill="#ffffff"),
                    Rect(x=-2, y=-24, w=4, h=6, fill=m["color"]),
                    x=m["x"], y=m["y"], scale=m["size"])
                  for m in self.markers],
                *[Rect(x=lb["x"], y=lb["y"] - 10, w=44, h=20, radius=10,
                       fill="#ffffff") for lb in self.labels],
                *[CanvasText(lb["text"], x=lb["x"] + 6, y=lb["y"] + 4,
                             fill="#92400e", font="600 12px sans-serif")
                  for lb in self.labels],
                    width=W, height=H, background="#1f2937",
                    on_press=self.press, on_drag=self.drag,
                    on_click=self.tap, on_move=self.move,
                    on_wheel=self.scrolled, on_double_tap=self.double,
                ),
                Positioned(
                    Container(self.filters(), variant="card", padding=8),
                    top=16, left=16,
                ),
                Positioned(
                    Container(self.style_switch(), variant="card", padding=4),
                    top=16, right=16,
                ),
                Positioned(self.compare(), top=72, right=16),
                Positioned(self.pin_card(), bottom=16, left=16, width=340),
            ), query=True),
            self.map_footer(),
            gap=8,
        )

    def phone_map(self):
        return Column(
            Canvas(
                *[CanvasImage(t["src"], x=t["x"] - OFF, y=t["y"], w=t["s"],
                              h=t["s"]) for t in self.under],
                *[CanvasImage(t["src"], x=t["x"] - OFF, y=t["y"], w=t["s"],
                              h=t["s"]) for t in self.tiles],
                *[Group(
                    Circle(x=0, y=0, r=46, fill="rgba(225,29,72,0.14)"),
                    Circle(x=0, y=0, r=30, fill="rgba(225,29,72,0.22)"),
                    Circle(x=0, y=0, r=16, fill="rgba(225,29,72,0.30)"),
                    x=m["x"] - OFF, y=m["y"]) for m in self.markers if m["on"]],
                *[Group(
                    Ellipse(x=0, y=0, rx=7, ry=2.5, fill="rgba(0,0,0,0.35)"),
                    Path(points=[[0, 0], [-6, -9], [-11, -16], [-13, -24],
                                 [-11, -32], [-6, -37], [0, -38], [6, -37],
                                 [11, -32], [13, -24], [11, -16], [6, -9]],
                         closed=True, smooth=True, fill=m["color"],
                         stroke="#ffffff", width=1.5),
                    Rect(x=-7, y=-31, w=14, h=4, radius=1, fill="#ffffff"),
                    Rect(x=-6, y=-27, w=12, h=9, fill="#ffffff"),
                    Rect(x=-2, y=-24, w=4, h=6, fill=m["color"]),
                    x=m["x"] - OFF, y=m["y"], scale=m["size"])
                  for m in self.markers],
                *[Rect(x=lb["x"] - OFF, y=lb["y"] - 10, w=44, h=20, radius=10,
                       fill="#ffffff") for lb in self.labels],
                *[CanvasText(lb["text"], x=lb["x"] - OFF + 6, y=lb["y"] + 4,
                             fill="#92400e", font="600 12px sans-serif")
                  for lb in self.labels],
                width=PW, height=H, background="#1f2937",
                on_press=self.press_p, on_drag=self.drag_p,
                on_click=self.tap_p, on_move=self.move_p,
                on_wheel=self.scrolled, on_double_tap=self.double_p,
            ),
            self.map_footer(),
            gap=8,
        )

    def map_footer(self):
        return Row(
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
            Text("\u00a9 Mapbox \u00a9 OpenStreetMap contributors",
                 variant="caption"),
            gap=16, align="center",
        )

    def ranking(self):
        return Column(
            Row(
                Icon("trophy", size=20),
                Expanded(Text("How places compare", variant="heading")),
                Button("", icon="chevron-up", variant="ghost-gray", size="sm",
                       aria_label="Hide how places compare",
                       on_click=self.toggle_panel),
                gap=8, align="center",
            ),
            Select(options=self.options, value=self.found,
                   on_change=self.find, placeholder="Find a place"),
            self.reviews_setup(),
            self.board_body(),
            gap=12,
        )

    def board_body(self):
        if len(self.board) == 0:
            return Text("No places in this category yet.", variant="muted")
        elif len(self.board) == 1:
            # One place: nothing to rank, so show it on its own.
            return Column(*[Container(
                Column(
                    Row(
                        Expanded(Button(b["name"], variant="link-gray",
                                        on_click=lambda: self.pick(b["id"]))),
                        CategoryTag(b["category"]),
                        gap=8, align="center",
                    ),
                    Row(Stars(b["icons"]),
                        Text(b["avg_text"], variant="caption"),
                        gap=8, align="center", visible=b["n"] > 0),
                    Text("No reviews yet", variant="caption",
                         visible=b["n"] == 0),
                    gap=8,
                ),
                variant="card", padding=12,
            ) for b in self.board])
        else:
            return Column(
                Text("No guest has rated a place here yet.", variant="muted",
                     visible=self.rtable != "" and self.ranked == 0,
                     style={"whiteSpace": "nowrap", "overflow": "hidden",
                            "textOverflow": "ellipsis"}),
                *[Row(
                    Text(f"{b['rank']}", variant="caption",
                         weight="semibold"),
                    Expanded(Column(
                        Button(b["name"], variant="link-gray",
                               on_click=lambda: self.pick(b["id"])),
                        Row(Stars(b["icons"]),
                            Text(b["score_text"], variant="caption"),
                            gap=8, align="center"),
                        gap=4,
                    )),
                    CategoryTag(b["category"]),
                    gap=8, align="center",
                ) for b in self.board],
                Text(f"Showing the top {len(self.board)}.", variant="caption",
                     visible=len(self.board) == BOARD),
                gap=12,
            )

    def reviews_setup(self):
        if self.rtable != "" or self.needs_setup or self.loading:
            return Spacer()
        elif self.setting_up:
            return Button("Setting up...", disabled=True)
        else:
            return Column(
                Text("Turn on reviews so guests can rate each place and "
                     "hosts can see how they compare.", variant="muted"),
                Button("Set up reviews", icon="message-star",
                       variant="outline-gray", on_click=self.set_up_reviews),
                gap=8,
            )

    def details(self):
        if len(self.sel) == 0:
            return Spacer()
        else:
            return Column(
                Row(
                    Button("Ranking", icon="arrow-left", variant="link-gray",
                           on_click=self.close_panel),
                    Spacer(),
                    Button("", icon="x", aria_label="Close",
                           variant="ghost-gray", on_click=self.close_panel),
                    align="center",
                ),
                Image(self.sel["cover"], height=180, radius=8, fit="cover",
                      alt="Cover photo", visible=self.sel["cover"] != ""),
                Row(
                    Expanded(Text(self.sel["name"], variant="heading")),
                    CategoryTag(self.sel["category"]),
                    gap=8, align="center",
                ),
                Text(self.sel["tagline"], variant="muted",
                     visible=self.sel["tagline"] != ""),
                Row(Stars(self.sel["icons"]),
                    Text(self.sel["score_text"], variant="caption"),
                    gap=8, align="center"),
                Text(self.sel["rank_text"], weight="medium",
                     visible=self.sel["rank_text"] != ""),
                Text(self.sel["rec_text"], variant="caption",
                     visible=self.sel["rec_text"] != ""),
                Text(self.sel["cat_avg_text"], variant="caption",
                     visible=self.sel["cat_avg_text"] != ""),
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
                Wrap(
                    Button("Rate this place", icon="star",
                           on_click=self.open_review,
                           visible=self.rtable != ""),
                    Button("Edit", icon="pencil", variant="outline-gray",
                           on_click=self.edit),
                    Button("Center on map", icon="current-location",
                           variant="outline-gray", on_click=self.center_on),
                    spacing=8,
                ),
                Divider(visible=self.rtable != ""),
                Text("Latest reviews", variant="label",
                     visible=self.rtable != ""),
                Text("No reviews yet. Ask guests to rate their visit.",
                     variant="muted",
                     visible=self.rtable != "" and len(self.sel_reviews) == 0),
                *[Column(
                    Row(Stars(rv["icons"]),
                        Expanded(Text(rv["who"], weight="medium")),
                        Text(rv["date"], variant="caption"),
                        gap=8, align="center"),
                    Text(rv["comment"], visible=rv["comment"] != ""),
                    gap=4,
                ) for rv in self.sel_reviews],
                gap=16,
            )

    def pin_body(self):
        return Column(
            Row(
                Expanded(Text(self.sel["name"], weight="semibold")),
                CategoryTag(self.sel["category"]),
                Button("", icon="x", aria_label="Close", variant="ghost-gray",
                       size="sm", on_click=self.close_panel),
                gap=8, align="center",
            ),
            Row(Stars(self.sel["icons"]),
                Text(self.sel["score_text"], variant="caption"),
                gap=8, align="center"),
            Text(self.sel["rank_text"], variant="caption", weight="medium",
                 visible=self.sel["rank_text"] != ""),
            Row(Icon("flag", size=16),
                Expanded(Text("Meet at " + self.sel["meeting_point"],
                              variant="caption")),
                gap=8, align="center",
                visible=self.sel["meeting_point"] != ""),
            Wrap(
                Button("Rate", icon="star", size="sm",
                       on_click=self.open_review,
                       visible=self.rtable != ""),
                Button("Edit", icon="pencil", variant="outline-gray",
                       size="sm", on_click=self.edit),
                Button("Center", icon="current-location",
                       variant="outline-gray", size="sm",
                       on_click=self.center_on),
                spacing=8,
            ),
            *[Column(
                Row(Stars(rv["icons"]),
                    Expanded(Text(rv["who"], variant="caption",
                                  weight="medium")),
                    gap=8, align="center"),
                Text(rv["comment"], variant="caption",
                     visible=rv["comment"] != ""),
                gap=4,
            ) for rv in self.sel_reviews],
            gap=10,
        )

    def review_button(self):
        if self.r_saving:
            return Button("Sending...", disabled=True)
        else:
            return Button("Send review", kind="submit")

    def review_form(self):
        return Form(
            Field("rating",
                  Select(options=[
                      {"value": "5", "label": "5 - Loved it"},
                      {"value": "4", "label": "4 - Liked it"},
                      {"value": "3", "label": "3 - It was fine"},
                      {"value": "2", "label": "2 - Not great"},
                      {"value": "1", "label": "1 - Did not like it"},
                  ], value=self.r_rating, on_change=self.set_r_rating),
                  label="Rating", validators=[required]),
            Input(TextInput(value=self.r_name, on_change=self.set_r_name),
                  label="Your name", hint="Optional."),
            Input(TextArea(value=self.r_comment, on_change=self.set_r_comment,
                           rows=3),
                  label="What did you like?"),
            Switch(checked=self.r_recommend, on_change=self.set_r_recommend,
                   label="I would recommend it"),
            Row(
                Spacer(),
                Button("Cancel", variant="outline-gray",
                       on_click=self.close_review),
                self.review_button(),
                gap=8,
            ),
            on_submit=self.save_review,
        )
