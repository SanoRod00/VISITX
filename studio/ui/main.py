"""The peg's Router: every route, the app-wide Store and the brand.

The bare "/" sends the person into a business; every real page sits under
the /b/[business_id] shell, so it renders inside the Scaffold. Read AGENTS.md
(beside this file, or one folder up in a peg with a function) before changing
anything.
"""
from workpeg.ui import (
    App, Router, Route, Shell, State, Store, Padding, Button, Authenticated,
    Theme, cookie, navigate, reload, workpeg,
)

from app_shell import AppShell
from components import EmptyState, ErrorState, LoadingState
from pages.home import HomePage
from pages.tours import ToursPage
from pages.stops import StopsPage
from pages.preview import PreviewPage
from pages.live import LivePage
from pages.visit import VisitPage
from pages.not_found import NotFoundPage
from pages.setup import SetupPage
from pages.create import CreatePage
from pages.impact import ImpactPage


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
    # cloud_api is the VisitX cloud's base URL: the ONE place it is set
    # (docs/SPEC.md, "Cloud API"). Right in every business, so it may live
    # in the Store. Dev: the local FastAPI over https (a mkcert certificate,
    # cloud/dev.ps1 cert), because the dev page is https. It stays
    # localhost: only phones go through the tunnel.
    # Where visitors open VisitX (the base of every share link and the QR
    # code) is not here: staff paste the public tunnel address on the Live
    # page, because phones cannot open localhost.
    # The brand: amber primary on dark-forest text, as in docs/design. The
    # Live page swaps in the full GuideLive forest palette while it is open.
    theme = Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px")
    store = Store(business="", page_title="",
                  cloud_api="https://localhost:8787/api/v1")
    routes = [
        Route("/", Landing),
        Shell(AppShell, "/b/[business_id]", [
            Route("/", HomePage),
            Route("/tours", ToursPage),
            Route("/tours/[ref]/stops", StopsPage),
            Route("/tours/[ref]/stops/[stop]", PreviewPage),
            Route("/new", CreatePage),
            Route("/impact", ImpactPage),
            Route("/live", LivePage),
            Route("/visit/[code]", VisitPage),
            Route("/setup", SetupPage),
        ]),
    ]
    not_found = NotFoundPage
