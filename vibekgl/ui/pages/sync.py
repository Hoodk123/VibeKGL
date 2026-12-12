"""Public site: push active places to the VibeKGL API and pull the booking
requests tourists sent there into this business's tables. The server never
reads Workpeg tables; this page is the only bridge.

Workpeg is the guard: a business connects with Sign in with Workpeg, bound to
the business this page is open in, and the API gives back a short-lived token
for that business only. The token is kept in memory only (State, and the
Store with the business it belongs to, so Home can email receipts with it);
it is never written to a cookie or storage, and a page uses it only while its
business is open. A development code is offered only while the API still
accepts one."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Spacer, Text, Button,
    Icon, Input, TextInput, Spinner, SignInWithWorkpeg, http, route,
    set_title, sso, store, toast, workpeg,
)

from components import PageHeader

# The production API, through the Netlify proxy (it forwards /api/* to the
# Render API). Works from https://vibekgl.workpeg.com and from the dev install
# at https://vibekgl.dev.workpeg.com; both are allowed origins on the API.
API = "https://vibekgl.netlify.app/api/v1"   # not a secret
PLACES = "places"
BOOKINGS = "bookings"
TOURISTS = "tourists"
REVIEWS = "reviews"
WINDOW = 500
WAKE_TRIES = 4      # the free Render host sleeps; its first answer can take ~a minute


class SyncPage(App):
    business = State("")
    code = State("")
    token = State("")          # never persisted: State only
    expired = State(False)     # the API said 401: sign in again
    busy = State("")           # "wake", "connect", "publish", "collect" or ""
    error = State("")
    awake = State(False)       # the API answered /auth/methods
    can_workpeg = State(False)
    can_dev = State(False)
    last = State("")           # "publish" or "collect": which result to show
    published = State(0)
    skipped = State(0)
    collected = State(0)
    written = State(0)
    already = State(0)
    tourists_added = State(0)
    acknowledged = State(0)
    reviews_added = State(0)

    async def on_mount(self):
        self.business = route.business_id
        store.page_title = "VibeKGL site"
        set_title("VibeKGL site")
        if store.api_token != "" and store.api_business == self.business:
            self.token = store.api_token
            self.awake = True
        else:
            await self.wake()

    def keep(self, token):
        """Mirror the session into the Store, tied to this business."""
        self.token = token
        store.api_token = token
        store.api_business = self.business if token != "" else ""

    async def wake(self):
        """Ask the API which sign-ins it accepts. The first call after a quiet
        spell wakes the Render host, so a timeout or 50x is tried again."""
        if self.busy != "":
            return
        self.busy = "wake"
        self.error = ""
        self.awake = False
        failure = ""
        stop = False
        for attempt in range(WAKE_TRIES):
            if not self.awake and not stop:
                try:
                    got = await http.get(API + "/auth/methods")
                    self.can_workpeg = got.get("workpeg", False) == True
                    self.can_dev = got.get("dev", False) == True
                    self.awake = True
                except Exception as e:
                    if (e.status == 0 or e.status == 502 or e.status == 503
                            or e.status == 504):
                        failure = "The VibeKGL site is not answering yet."
                    else:
                        failure = e.message
                        stop = True       # an answer, just not a good one
        if not self.awake:
            self.error = failure
        self.busy = ""

    def set_code(self, value):
        self.code = value

    def lost_token(self, e):
        """True when the API refused the token; the page then asks again."""
        if e.status == 401:
            self.keep("")
            self.expired = True
            self.error = "Your session with the VibeKGL site ended."
            return True
        return False

    def connected(self, got):
        self.keep(got.get("token", "") or "")
        self.expired = False
        self.code = ""
        if self.token == "":
            self.error = "The VibeKGL site gave no session. Try again."
        else:
            toast("Connected to the VibeKGL site", kind="success")

    async def sign_in(self):
        """Sign in with Workpeg. The API parks the sign-in (it alone holds the
        PKCE verifier), Workpeg's own consent screen asks the person, and the
        code goes straight back to the API, which checks it was approved for
        THIS business before it gives a token."""
        business = route.business_id   # capture before the first await
        if self.busy != "":
            return
        self.busy = "connect"
        self.error = ""
        try:
            parked = await http.post(API + "/auth/start",
                                     {"business": business})
            approved = await sso.approve(parked.get("requestId", ""))
            if approved is None:
                self.error = "Sign-in was cancelled."
            else:
                got = await http.post(API + "/auth/finish",
                                      {"code": approved.get("code", ""),
                                       "state": approved.get("state", ""),
                                       "binding": parked.get("binding", "")})
                self.connected(got)
        except Exception as e:
            if e.status == 401:
                self.error = ("Workpeg did not confirm you for this "
                              "business. Sign in as a member of it.")
            elif e.status == 429:
                self.error = "Too many attempts. Wait a minute, then try again."
            elif e.status == 0 or e.status == 504:
                self.error = "The VibeKGL site did not answer. Try again."
            else:
                self.error = e.message
        self.busy = ""

    async def connect(self):
        """Development only: a shared code, while the API still accepts one."""
        business = route.business_id   # capture before the first await
        if self.busy != "" or self.code.strip() == "":
            return
        self.busy = "connect"
        self.error = ""
        try:
            got = await http.post(API + "/auth/dev-sign-in",
                                  {"code": self.code.strip(),
                                   "business": business})
            self.connected(got)
        except Exception as e:
            if e.status == 401:
                self.error = "That code was not accepted."
            elif e.status == 429:
                self.error = "Too many attempts. Wait a minute, then try again."
            elif e.status == 0 or e.status == 504:
                self.error = "The VibeKGL site did not answer. Try again."
            else:
                self.error = e.message
        self.busy = ""

    def disconnect(self):
        self.keep("")
        self.expired = False
        self.error = ""

    async def find(self, namespace):
        tables = await workpeg.get_tables(namespace)
        return tables[0]["uuid"] if len(tables) > 0 else ""

    async def publish(self):
        if self.busy != "" or self.token == "":
            return
        self.busy = "publish"
        self.error = ""
        try:
            table = await self.find(PLACES)
            if table == "":
                self.error = ("Places is not set up here, or you do not have "
                              "access.")
            else:
                rows = await workpeg.get_rows(table, limit=WINDOW)
                cats = {"food": "Food", "artisan": "Artisan",
                        "culture": "Culture", "nature": "Nature",
                        "guide": "Guide", "supermarket": "Supermarket",
                        "market": "Market"}
                out = []
                skipped = 0
                for r in rows:
                    d = r["data"]
                    if d.get("active", True) == False:
                        continue
                    name = (d.get("business_name", "") or "").strip()
                    cat = cats.get(d.get("category", "") or "", "")
                    lat = d.get("latitude", None)
                    lng = d.get("longitude", None)
                    if (name == "" or cat == "" or lat is None
                            or lng is None or lat < -3 or lat > -1
                            or lng < 28.8 or lng > 31):
                        skipped += 1       # the server would refuse it
                        continue
                    photos = []
                    for key in ["photo_link_1", "photo_link_2",
                                "photo_link_3"]:
                        link = (d.get(key, "") or "").strip()
                        if link != "" and link[:8].lower() == "https://":
                            photos.append(link)
                    out.append({
                        "id": f"{r['id']}",
                        "name": name[:120],
                        "tagline": (d.get("tagline", "") or "")[:200],
                        "description": (d.get("description", "")
                                        or "")[:2000],
                        "category": cat,
                        "neighborhood": (d.get("neighborhood", "")
                                         or "")[:80],
                        "latitude": lat,
                        "longitude": lng,
                        "meeting_point": (d.get("meeting_point", "")
                                          or "")[:160],
                        "languages": (d.get("languages", "") or "")[:120],
                        "momo_pay_code": (d.get("momo_pay_code", "")
                                          or "")[:20],
                        "phone": (d.get("phone", "") or "")[:20],
                        "photos": photos,
                    })
                got = await http.put(API + "/peg/places", {"places": out},
                                     auth=self.token)
                self.published = got.get("published", len(out))
                self.skipped = skipped
                self.last = "publish"
                toast(f"Published {self.published} places", kind="success")
        except Exception as e:
            if not self.lost_token(e):
                self.error = e.message
        self.busy = ""

    async def collect(self):
        if self.busy != "" or self.token == "":
            return
        self.busy = "collect"
        self.error = ""
        try:
            bookings_table = await self.find(BOOKINGS)
            tourists_table = await self.find(TOURISTS)
            if bookings_table == "":
                self.error = ("Bookings is not set up here, or you do not "
                              "have access.")
            else:
                got = await http.get(API + "/peg/bookings", auth=self.token)
                incoming = got.get("bookings", []) or []
                done_ids = []
                written = 0
                already = 0
                added = 0
                for b in incoming:
                    bid = f"{b.get('id', '')}"
                    if bid == "":
                        continue
                    mark = f"web:{bid}"
                    # Re-read before each write: another sync may have
                    # written this booking a moment ago.
                    rows = await workpeg.get_rows(bookings_table,
                                                  limit=WINDOW)
                    if any(r for r in rows
                           if mark in (r["data"].get("notes", "") or "")):
                        already += 1
                        done_ids.append(bid)
                        continue
                    email = (b.get("email", "") or "").strip()
                    phone = (b.get("phone", "") or "").strip()
                    contact = " ".join([x for x in [email, phone] if x != ""])
                    extra = (b.get("notes", "") or "").strip()
                    notes = f"{mark} From the public site. {contact}"
                    if extra != "":
                        notes = f"{notes}. {extra}"
                    top = rows[0]["position"] if len(rows) > 0 else 0
                    await workpeg.add_row(bookings_table, {
                        "data": {
                            "tourist_name": b.get("tourist_name", "")
                            or "Tourist",
                            "experience": b.get("experience", "") or "",
                            "visit_date": f"{b.get('visit_date', '')}T09:00",
                            "guests": b.get("guests", 1) or 1,
                            "amount": 0,
                            "currency": "RWF",
                            "status": "reserved",
                            "paid": False,
                            "refund_due": False,
                            "notes": notes,
                        },
                        "position": top + 1000,
                    })
                    written += 1
                    done_ids.append(bid)
                    if tourists_table != "":
                        added += await self.add_tourist(tourists_table, b,
                                                        email, phone, mark)
                acked = 0
                if len(done_ids) > 0:
                    ack = await http.post(API + "/peg/bookings/ack",
                                          {"ids": done_ids},
                                          auth=self.token)
                    acked = ack.get("acknowledged", len(done_ids))
                self.reviews_added = await self.collect_reviews()
                self.collected = len(incoming)
                self.written = written
                self.already = already
                self.tourists_added = added
                self.acknowledged = acked
                self.last = "collect"
                toast(f"{written} new bookings", kind="success")
        except Exception as e:
            if not self.lost_token(e):
                self.error = e.message
        self.busy = ""

    async def collect_reviews(self):
        """Verified reviews (tourists the host checked in) go into Reviews,
        where the Map page shows them. Left on the VibeKGL site when Reviews
        is not set up yet, so none is lost. Returns how many were added."""
        table = await self.find(REVIEWS)
        if table == "":
            return 0
        got = await http.get(API + "/peg/reviews", auth=self.token)
        incoming = got.get("reviews", []) or []
        rows = await workpeg.get_rows(table, limit=WINDOW)
        top = rows[0]["position"] if len(rows) > 0 else 0
        done = []
        added = 0
        for rv in incoming:
            rid = f"{rv.get('id', '')}"
            ref = rv.get("reference", "") or ""
            place = f"{rv.get('place_id', '')}"
            if rid == "" or place == "":
                continue
            mark = f"Verified visit {ref}"
            if any(r for r in rows
                   if mark in (r["data"].get("reviewer", "") or "")):
                done.append(rid)
                continue
            top += 1000
            await workpeg.add_row(table, {
                "data": {"place_id": int(place),
                         "rating": rv.get("rating", 5) or 5,
                         "reviewer": f"{rv.get('reviewer', '') or 'A guest'}"
                                     f" ({mark})",
                         "comment": rv.get("comment", "") or "",
                         "recommend": rv.get("recommend", True) == True},
                "position": top,
            })
            added += 1
            done.append(rid)
        if len(done) > 0:
            await http.post(API + "/peg/reviews/ack", {"ids": done},
                            auth=self.token)
        return added

    async def add_tourist(self, table, b, email, phone, mark):
        """Adds the tourist unless a row has the same email or phone.
        Returns 1 when added, 0 otherwise; a failure here does not stop
        the booking, which is already written."""
        try:
            rows = await workpeg.get_rows(table, limit=WINDOW)
            low = email.lower()
            same = any(r for r in rows
                       if (low != "" and (r["data"].get("email", "")
                                          or "").strip().lower() == low)
                       or (phone != "" and (r["data"].get("phone", "")
                                            or "").strip() == phone))
            if same:
                return 0
            country = (b.get("country", "") or "").strip()
            note = f"From the public site, {mark}"
            code = ""
            if len(country) == 2:
                code = country.upper()
            elif country != "":
                note = f"{note}. Country: {country}"
            top = rows[0]["position"] if len(rows) > 0 else 0
            await workpeg.add_row(table, {
                "data": {"name": b.get("tourist_name", "") or "Tourist",
                         "email": email, "phone": phone, "country": code,
                         "language": "", "notes": note},
                "position": top + 1000,
            })
            return 1
        except Exception as e:
            toast(e.message, kind="warning")
            return 0

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "VibeKGL site",
                    "Publish your places to tourists and collect the "
                    "bookings they send.",
                    Spacer(),
                ),
                Text(self.error, tone="danger", visible=self.error != ""),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.token == "":
            return self.connect_card()
        else:
            return Column(self.actions_card(), self.result_card(), gap=24)

    def connect_card(self):
        if self.busy == "wake":
            return Container(
                Row(Spinner(), Text("Reaching the VibeKGL site...",
                                    variant="muted"), gap=8, align="center"),
                variant="card", padding=24,
            )
        elif not self.awake:
            return Container(
                Column(
                    Text("The VibeKGL site is not answering",
                         variant="heading"),
                    Text("It may still be waking up. Try again in a "
                         "moment.", variant="muted"),
                    Row(Button("Try again", variant="outline-gray",
                               icon="refresh", on_click=self.wake)),
                    gap=16,
                ),
                variant="card", padding=24,
            )
        else:
            return Container(
                Column(
                    Text("Sign in again" if self.expired else "Connect",
                         variant="heading"),
                    Text("Sign in with Workpeg to publish this business's "
                         "places. The session lasts until you leave this "
                         "page.", variant="muted"),
                    self.workpeg_part(),
                    self.dev_part(),
                    gap=16,
                ),
                variant="card", padding=24,
            )

    def workpeg_part(self):
        if not self.can_workpeg:
            return Text("Sign in with Workpeg is not switched on for the "
                        "VibeKGL site yet.", variant="muted")
        elif self.busy == "connect":
            return Row(Button("Signing in...", disabled=True))
        else:
            return Row(SignInWithWorkpeg(on_click=self.sign_in))

    def dev_part(self):
        if not self.can_dev:
            return Text("", visible=False)
        else:
            return Column(
                Text("Development code", variant="label"),
                Input(TextInput(value=self.code, on_change=self.set_code,
                                on_submit=self.connect, type="password"),
                      label="Dev code",
                      hint="Only while the VibeKGL site is in development."),
                Row(self.connect_button()),
                gap=8,
            )

    def connect_button(self):
        if self.busy == "connect":
            return Button("Connecting...", disabled=True,
                          variant="outline-gray")
        else:
            return Button("Use dev code", icon="plug-connected",
                          variant="outline-gray", on_click=self.connect)

    def actions_card(self):
        return Container(
            Column(
                Row(
                    Icon("circle-check", size=16),
                    Text("Connected to the VibeKGL site", weight="medium"),
                    Spacer(),
                    Button("Disconnect", variant="link-gray", size="sm",
                           on_click=self.disconnect),
                    gap=8, align="center",
                ),
                Text("Publishing replaces the public copy with your active "
                     "places. Collecting writes new requests into Bookings "
                     "and Tourists, and verified reviews into Reviews.",
                     variant="muted"),
                Wrap(self.publish_button(), self.collect_button(),
                     spacing=12),
                gap=16,
            ),
            variant="card", padding=24,
        )

    def publish_button(self):
        if self.busy == "publish":
            return Button("Publishing...", disabled=True)
        else:
            return Button("Publish places", icon="world-upload",
                          disabled=self.busy != "",
                          on_click=self.publish)

    def collect_button(self):
        if self.busy == "collect":
            return Button("Collecting...", disabled=True,
                          variant="outline-gray")
        else:
            return Button("Collect bookings", icon="download",
                          variant="outline-gray",
                          disabled=self.busy != "",
                          on_click=self.collect)

    def result_card(self):
        if self.last == "publish":
            return Container(
                Column(
                    Text("Last publish", variant="label"),
                    Text(f"{self.published} places published"),
                    Text(f"{self.skipped} skipped: missing a name, a "
                         "category, or a pin inside Rwanda",
                         variant="muted", visible=self.skipped > 0),
                    gap=8,
                ),
                variant="card", padding=24,
            )
        elif self.last == "collect":
            return Container(
                Column(
                    Text("Last collection", variant="label"),
                    Text(f"{self.collected} requests received"),
                    Text(f"{self.written} new bookings written, "
                         f"{self.already} already here"),
                    Text(f"{self.tourists_added} new tourists added"),
                    Text(f"{self.reviews_added} verified reviews added to "
                         "Reviews"),
                    Text(f"{self.acknowledged} confirmed to the VibeKGL site",
                         variant="muted"),
                    gap=8,
                ),
                variant="card", padding=24,
            )
        else:
            return Text("Nothing sent yet in this session.", variant="muted")
