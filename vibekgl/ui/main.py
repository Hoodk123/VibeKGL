"""The peg's Router: every route, the app-wide Store and the brand.

The bare "/" sends the person into a business; every real page sits under
the /b/[business_id] shell, so it renders inside the Scaffold. Read AGENTS.md
(beside this file, or one folder up in a peg with a function) before changing
anything.
"""
from workpeg.ui import (
    App, Router, Route, Shell, State, Store, Padding, Button, Authenticated,
    cookie, navigate, reload, workpeg,
)

from app_shell import AppShell
from components import EmptyState, ErrorState, LoadingState
from pages.home import HomePage
from pages.tourists import TouristsPage
from pages.tourist import TouristPage
from pages.bookings import BookingsPage
from pages.booking import BookingPage
from pages.places import PlacesPage
from pages.place import PlacePage
from pages.not_found import NotFoundPage
from pages.map import MapPage
from pages.sync import SyncPage


class Landing(App):
    """The bare "/": open the person's last business, or their first."""

    no_business = State(False)
    error = State("")

    async def on_mount(self):
        cached = cookie.get("cachedBusiness")
        if cached:
            navigate("/b/" + cached)
        else:
            try:
                biz = await workpeg.first_business()
                if biz:
                    navigate("/b/" + biz)
                else:
                    self.no_business = True
            except Exception as e:
                self.error = e.message

    def again(self):
        reload()

    def build(self):
        return Authenticated(self.body())

    def body(self):
        if self.error != "":
            return Padding(
                ErrorState(self.error,
                           Button("Try again", variant="outline-gray",
                                  icon="refresh", on_click=self.again)),
                all=24,
            )
        elif self.no_business:
            return Padding(
                EmptyState("building", "You are not in a business yet",
                           "Ask an owner to add you, then check again.",
                           Button("Check again", variant="outline-gray",
                                  icon="refresh", on_click=self.again)),
                all=24,
            )
        else:
            return LoadingState("Opening your workspace...")


class Main(Router):
    # page_title is written by each page and shown in the Scaffold's top bar.
    # api_token is the public site's short-lived session (an hour), kept in
    # memory only and only with the business it was given for (api_business):
    # a page uses it only while that business is the one open.
    store = Store(business="", page_title="", api_token="", api_business="")
    routes = [
        Route("/", Landing),
        Shell(AppShell, "/b/[business_id]", [
            Route("/", HomePage),
            Route("/map", MapPage),
            Route("/tourists", TouristsPage),
            Route("/tourists/[tourist_id]", TouristPage),
            Route("/bookings", BookingsPage),
            Route("/bookings/[booking_id]", BookingPage),
            Route("/places", PlacesPage),
            Route("/places/[place_id]", PlacePage),
            Route("/sync", SyncPage),
        ]),
    ]
    not_found = NotFoundPage
