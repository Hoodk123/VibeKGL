import math


from workpeg.ui import (
    App, State, Column, Row, Padding, Text, Button, Canvas, CanvasImage,
    Circle, set_title, store, http,
)

# Prototype: a pannable raster-tile map on a Canvas (no JavaScript needed).
# Web Mercator maths runs in handlers; build() only draws State.
TILE = 256
W = 720
H = 440


class MapPage(App):
    token = State("")
    zoom = State(13)
    cx = State(0.0)
    cy = State(0.0)
    last = State([0, 0])
    tiles = State([])
    markers = State([])
    pins = State([
        {"name": "Nyamirambo", "lat": -1.9638, "lng": 30.0599},
        {"name": "Kimironko Market", "lat": -1.9497, "lng": 30.1260},
        {"name": "Kigali Genocide Memorial", "lat": -1.9310, "lng": 30.0607},
    ])

    async def on_mount(self):
        store.page_title = "Map"
        set_title("Map")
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
        self.layout()

    def tile_url(self, x, y):
        if self.token != "":
            return f"https://api.mapbox.com/styles/v1/mapbox/streets-v12/tiles/256/{self.zoom}/{x}/{y}?access_token={self.token}"
        return f"https://tile.openstreetmap.org/{self.zoom}/{x}/{y}.png"

    def lng_x(self, lng):
        return (lng + 180) / 360 * TILE * math.pow(2, self.zoom)

    def lat_y(self, lat):
        s = math.sin(lat * math.pi / 180)
        return ((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi))
                * TILE * math.pow(2, self.zoom))

    def layout(self):
        left = self.cx - W / 2
        top = self.cy - H / 2
        tx0 = math.floor(left / TILE)
        ty0 = math.floor(top / TILE)
        out = []
        for i in range(5):
            for j in range(4):
                out.append({
                     "src": self.tile_url(tx0 + i, ty0 + j),
                    "x": (tx0 + i) * TILE - left,
                    "y": (ty0 + j) * TILE - top,
                })
        self.tiles = out
        self.markers = [
            {"x": self.lng_x(p["lng"]) - left, "y": self.lat_y(p["lat"]) - top}
            for p in self.pins
        ]

    def press(self, p):
        self.last = p

    def drag(self, p):
        self.cx = self.cx - (p[0] - self.last[0])
        self.cy = self.cy - (p[1] - self.last[1])
        self.last = p
        self.layout()

    def zoom_in(self):
        self.zoom = self.zoom + 1
        self.cx = self.cx * 2
        self.cy = self.cy * 2
        self.layout()

    def zoom_out(self):
        self.zoom = self.zoom - 1
        self.cx = self.cx / 2
        self.cy = self.cy / 2
        self.layout()

    def build(self):
        return Padding(
            Column(
                Row(
                    Text("Explore Kigali", variant="heading"),
                    Button("", icon="plus", aria_label="Zoom in",
                           variant="outline-gray", on_click=self.zoom_in),
                    Button("", icon="minus", aria_label="Zoom out",
                           variant="outline-gray", on_click=self.zoom_out),
                    gap=8, align="center",
                ),
                Canvas(
                    *[CanvasImage(t["src"], x=t["x"], y=t["y"], w=TILE, h=TILE)
                      for t in self.tiles],
                    *[Circle(x=m["x"], y=m["y"], r=8, fill="#c2410c",
                             stroke="#ffffff", width=2)
                      for m in self.markers],
                    width=W, height=H, background="#e5e7eb",
                    on_press=self.press, on_drag=self.drag,
                ),
                Text("\u00a9 Mapbox \u00a9 OpenStreetMap contributors",
                     variant="caption"),
                gap=16,
            ),
            all=24,
        )
