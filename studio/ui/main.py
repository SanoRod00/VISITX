"""VisitX Studio: the Router, the app-wide Store and the brand.

API SWITCH (the one place to change):
- store.use_mocks: True reads ui/public/mock/*.json and simulates writes.
  Set it to False to call Sano's cloud.
- store.api_base: Sano's cloud origin (no trailing slash).
- store.paths / store.mocks: every endpoint, as [prefix, suffix] around an
  id ("" when the path has none). Pages build URLs with their own two-line
  url(name, id) helper (Peg files cannot share functions), so a path changes
  here and nowhere else.

No keys live here: the page is public JavaScript. The guide token is per
session, handed out by POST /api/sessions, and kept only in memory.
Read AGENTS.md (one folder up) before changing anything.
"""
from workpeg.ui import (
    App, Router, Route, Shell, State, Store, Theme, Padding, Button,
    Authenticated, cookie, navigate, reload, workpeg,
)

from app_shell import AppShell
from components import EmptyState, ErrorState, LoadingState
from pages.home import HomePage
from pages.live import LivePage
from pages.stops import StopsPage
from pages.create import CreatePage
from pages.preview import PreviewPage
from pages.impact import ImpactPage
from pages.not_found import NotFoundPage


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
    # docs/design v2, light Studio palette. Theme values apply to light and
    # dark alike, so the shell pins the light scheme (app_shell.py) and the
    # live page swaps in the dark forest palette (pages/live.py). Pages that
    # come after it call set_theme with this same Theme to restore it.
    theme = Theme(primary="#F2A541", primary_fg="#0B2A20", fg="#16211C",
                  muted="#3E4943", page="#F4F7F3", surface="#FFFFFF",
                  border="#E3E8E2", radius="12px", font="Inter, sans-serif")
    fonts = [
        "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap",
    ]
    store = Store(
        business="",
        page_title="",
        # ---- API switch ------------------------------------------------
        use_mocks=True,
        api_base="http://localhost:3000",
        venue_id="v1",
        paths={
            "tours": ["/api/studio/tours", ""],
            "create_tour": ["/api/studio/tours", ""],
            "tour_stops": ["/api/studio/tours/", "/stops"],
            "split": ["/api/tours/", "/split"],
            "stop": ["/api/studio/stops/", ""],
            "approve": ["/api/studio/stops/", "/approve"],
            "sign_upload": ["/api/studio/stops/", "/sign-upload"],
            "sessions": ["/api/sessions", ""],
            "cue": ["/api/sessions/", "/cue"],
            "captions": ["/api/sessions/", "/captions"],
            "alert": ["/api/sessions/", "/alert"],
            "end": ["/api/sessions/", "/end"],
            "guide_stream": ["/api/sessions/", "/guide-stream?token="],
            "impact": ["/api/venues/", "/impact"],
            "marker": ["/api/markers/", ".png"],
        },
        mocks={
            "tours": ["/mock/tours.json", ""],
            "create_tour": ["/mock/tour-new.json", ""],
            "tour_stops": ["/mock/stops-", ".json"],
            "split": ["/mock/split.json", ""],
            "stop": ["/mock/ok.json", ""],
            "approve": ["/mock/ok.json", ""],
            "sign_upload": ["/mock/ok.json", ""],
            "sessions": ["/mock/session.json", ""],
            "cue": ["/mock/ok.json", ""],
            "captions": ["/mock/ok.json", ""],
            "alert": ["/mock/ok.json", ""],
            "end": ["/mock/ok.json", ""],
            "guide_stream": ["/mock/guide-events.json", ""],
            "impact": ["/mock/impact.json", ""],
            "marker": ["", ""],
        },
        # ---- The live session this guide is running -----------------------
        session_id="",
        session_tour_id="",
        join_code="",
        guide_token="",
        qr_url="",
    )
    routes = [
        Route("/", Landing),
        Shell(AppShell, "/b/[business_id]", [
            Route("/", HomePage),
            Route("/new", CreatePage),
            Route("/impact", ImpactPage),
            Route("/tours/[tour_id]", StopsPage),
            Route("/tours/[tour_id]/stops/[stop_id]", PreviewPage),
            Route("/live/[tour_id]", LivePage),
        ]),
    ]
    not_found = NotFoundPage
