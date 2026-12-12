"""Impact (/impact): what this venue made accessible, from real data.

Ported from Teta's Impact page (origin/teta/studio, artboard
docs/design/StudioImpact.dc.html), wired to our tables and cloud instead of
her mock:

- Stops ready: visitx-stops rows whose status is ready.
- Visitors now, by format: for every visitx-sessions row that is live, the
  cloud's GET /studio/sessions/:ref/state (joined.count and
  joined.formats), the same count the Live page shows.
- Replies: the visitx-replies rows the Live page has collected.

The bars are Progress widgets, one per format, with the words and the
number beside each, so a screen reader hears every figure. The cloud
sign-in is the Live page's (dev sign-in, token in page memory only).
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, SizedBox,
    Text, Button, Progress, biz_url, clock, http, navigate, on_table_change,
    route, set_interval, set_title,
    Theme, set_color_scheme, set_theme, store, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader, StatCard

# Table labels, as in pages/setup.py.
STOPS = "visitx-stops"
SESSIONS = "visitx-sessions"
REPLIES = "visitx-replies"
ROW_WINDOW = 500
REPLY_WINDOW = 1000
COUNT_EVERY = 10000        # ms between counts of connected phones
REF_SAFE = "abcdefghijklmnopqrstuvwxyz0123456789-_"
HEX = "0123456789abcdef"
SIGN_IN_EVERY = 60000      # ms between checks that the token is fresh
RENEW_BEFORE = 300000      # renew this many ms before it runs out


class ImpactPage(App):
    t_stops = State("")
    t_sessions = State("")
    t_replies = State("")
    stops_ready = State(0)
    stops_total = State(0)
    live_refs = State([])      # refs of the live sessions
    replies = State(0)
    replies_full = State(False)
    rows_full = State(False)
    visitors = State(0)
    choosing = State(0)        # joined, no format picked yet
    bars = State([])           # [{label, n, share}] in format order
    visitors_note = State("")  # why phones could not be counted
    loading = State(True)
    needs_setup = State(False)
    error = State("")
    counting = State(False)
    token = State("")          # VisitX cloud access token: page memory only
    business_id = State("")
    token_expires = State(0)
    signing_in = State(False)
    sign_in_failed = State(False)
    sign_in_note = State("")

    async def on_mount(self):
        self.business_id = route.business_id  # capture BEFORE the first await
        store.page_title = "Impact"
        set_title("Impact")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
        on_table_change(self.changed)      # register BEFORE the first await
        set_interval(self.count_visitors, COUNT_EVERY)
        set_interval(self.keep_signed_in, SIGN_IN_EVERY)
        await self.load()
        await self.sign_in()
        await self.count_visitors()

    async def changed(self, event):
        if (event["table"] == "" or event["table"] == self.t_stops
                or event["table"] == self.t_sessions
                or event["table"] == self.t_replies):
            await self.load()

    async def find_tables(self):
        found = await workpeg.get_tables(STOPS)
        self.t_stops = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(SESSIONS)
        self.t_sessions = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(REPLIES)
        self.t_replies = found[0]["uuid"] if len(found) > 0 else ""
        self.needs_setup = (self.t_stops == "" or self.t_sessions == ""
                            or self.t_replies == "")

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
                self.stops_total = len(stops)
                self.stops_ready = len([s for s in stops
                                        if s["data"]["status"] == "ready"])
                sessions = await workpeg.get_rows(self.t_sessions,
                                                  limit=ROW_WINDOW)
                self.live_refs = [s["data"]["ref"] for s in sessions
                                  if s["data"]["status"] == "live"]
                self.rows_full = (len(stops) == ROW_WINDOW
                                  or len(sessions) == ROW_WINDOW)
                replies = await workpeg.get_rows(self.t_replies,
                                                 limit=REPLY_WINDOW)
                self.replies = len(replies)
                self.replies_full = len(replies) == REPLY_WINDOW
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def retry(self):
        self.loading = True
        await self.load()
        await self.count_visitors()

    def open_setup(self):
        navigate(biz_url("/setup"))

    def open_live(self):
        navigate(biz_url("/live"))

    def safe_ref(self, value):
        text = value if value is not None else ""
        if text == "":
            return ""
        for ch in text:
            if ch not in REF_SAFE:
                return ""
        return text

    # ---- visitors: phones connected to every live session, by format ------

    async def count_visitors(self):
        if self.counting or self.signing_in:
            return
        if len(self.live_refs) == 0:
            self.visitors = 0
            self.choosing = 0
            self.bars = self.make_bars({})
            self.visitors_note = ""
            return
        if self.token == "":
            return
        self.counting = True
        totals = {"sign": 0, "audio": 0, "picture": 0, "captions": 0,
                  "text": 0}
        count = 0
        note = ""
        for ref in self.live_refs:
            safe = self.safe_ref(ref)
            if safe != "":
                try:
                    got = await http.get(
                        f"{store.cloud_api}/studio/sessions/{safe}/state",
                        auth=self.token)
                    joined = got.get("joined", {})
                    if joined is None:
                        joined = {}
                    count = count + joined.get("count", 0)
                    formats = joined.get("formats", {})
                    if formats is None:
                        formats = {}
                    for key in ["sign", "audio", "picture", "captions",
                                "text"]:
                        totals[key] = totals[key] + formats.get(key, 0)
                except Exception as e:
                    if e.status == 401:
                        self.signed_out()
                    if e.status == 0:
                        note = ("Phones cannot be counted: the VisitX cloud "
                                f"is unreachable at {store.cloud_api}.")
                    elif e.status != 404:
                        note = f"Phones cannot be counted: {e.message}"
        named = (totals["sign"] + totals["audio"] + totals["picture"]
                 + totals["captions"] + totals["text"])
        self.visitors = count
        self.choosing = count - named if count - named > 0 else 0
        self.bars = self.make_bars(totals)
        self.visitors_note = note
        self.counting = False

    def make_bars(self, totals):
        # Widths are worked out here: build() cannot compute.
        names = {"sign": "Sign video", "audio": "Audio",
                 "picture": "Picture guide", "captions": "Large captions",
                 "text": "Text"}
        top = 1
        for key in ["sign", "audio", "picture", "captions", "text"]:
            if totals.get(key, 0) > top:
                top = totals.get(key, 0)
        return [{"label": names[key], "n": totals.get(key, 0),
                 "share": totals.get(key, 0) / top}
                for key in ["sign", "audio", "picture", "captions", "text"]]

    # ---- cloud sign-in, as on the Live page ------------------------------

    def is_uuid(self, value):
        text = value if value is not None else ""
        if len(text) != 36:
            return False
        for i in range(36):
            if i == 8 or i == 13 or i == 18 or i == 23:
                if text[i] != "-":
                    return False
            elif text[i] not in HEX:
                return False
        return True

    def sign_in_problem(self, e):
        if e.status == 0:
            return (f"The VisitX cloud is unreachable at {store.cloud_api}. "
                    "It may not be running yet.")
        elif e.status == 404:
            return ("The VisitX cloud has dev sign-in turned off. Set "
                    "VISITX_DEBUG=1 and VISITX_DEV_SIGN_IN=1 in cloud/.env.")
        elif e.status == 403:
            return "Guests cannot sign in to the VisitX cloud."
        elif e.status == 429:
            return "Too many sign-ins. Try again in a minute."
        else:
            return (f"The VisitX cloud refused the sign-in ({e.status}): "
                    f"{e.message}")

    async def sign_in(self):
        """One attempt. On failure the page says why and waits for Try
        again; it never asks again by itself."""
        if self.signing_in:
            return
        if not self.is_uuid(self.business_id.lower()):
            self.sign_in_failed = True
            self.sign_in_note = ("This page's business id is not a uuid, so "
                                 "it cannot sign in to the VisitX cloud.")
            return
        self.signing_in = True
        try:
            me = await workpeg.me()
            if me.get("id", "") == "" or me.get("role", "") == "":
                self.token = ""
                self.sign_in_failed = True
                self.sign_in_note = ("Workpeg did not say who you are in "
                                     "this business, so the VisitX cloud "
                                     "cannot be used.")
            else:
                got = await http.post(f"{store.cloud_api}/auth/dev-sign-in", {
                    "businessId": self.business_id.lower(),
                    "businessName": (store.business if store.business != ""
                                     else "Workpeg business"),
                    "subject": f"{me['id']}",
                    "name": me.get("name", "") if me.get("name", "") != ""
                    else "Studio member",
                    "role": me["role"],
                })
                self.token = got["token"]
                self.token_expires = clock.now() + got["expiresIn"] * 1000
                self.sign_in_failed = False
                self.sign_in_note = ""
        except Exception as e:
            self.token = ""
            self.sign_in_failed = True
            self.sign_in_note = self.sign_in_problem(e)
        self.signing_in = False

    async def keep_signed_in(self):
        if (self.token != "" and not self.signing_in
                and clock.now() > self.token_expires - RENEW_BEFORE):
            await self.sign_in()

    def signed_out(self):
        self.token = ""
        self.sign_in_failed = True
        self.sign_in_note = ("The sign-in to the VisitX cloud has expired "
                             "or was refused.")

    async def try_sign_in(self):
        self.sign_in_failed = False
        await self.sign_in()
        await self.count_visitors()

    # ---- view ------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader("Impact", "What your venue made accessible, "
                           "from today's tours.",
                           Button("Refresh", variant="outline-gray",
                                  icon="refresh", on_click=self.retry)),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading impact...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.needs_setup:
            return EmptyState(
                "database-cog", "VisitX is not set up here yet",
                "The tables are missing in this business, or you cannot "
                "see them.",
                Button("Go to Setup", on_click=self.open_setup),
            )
        else:
            return Column(
                Wrap(
                    StatCard("Stops ready", f"{self.stops_ready}",
                             f"of {self.stops_total} stops, ready for every "
                             "visitor", key="stops"),
                    StatCard("Visitors now", f"{self.visitors}",
                             f"on {len(self.live_refs)} live tours",
                             key="visitors"),
                    StatCard("Replies",
                             f"{self.replies}+" if self.replies_full
                             else f"{self.replies}",
                             "sent to guides", key="replies"),
                    spacing=16,
                ),
                Text("Counts read the first 500 stops and sessions.",
                     variant="caption", visible=self.rows_full),
                Container(
                    Column(
                        Text("Visitors by format", variant="heading"),
                        Text("Phones following a live tour now, by the "
                             "format each visitor chose.", variant="muted"),
                        *[Row(
                            SizedBox(Text(b["label"], weight="medium"),
                                     width=140),
                            Expanded(Progress(
                                value=b["share"],
                                aria_label=f"{b['label']}: {b['n']} "
                                           "visitors")),
                            SizedBox(Text(f"{b['n']}", weight="semibold"),
                                     width=40),
                            gap=16, align="center",
                        ) for b in self.bars],
                        Text(f"{self.choosing} still choosing a format",
                             variant="muted", visible=self.choosing > 0),
                        self.visitors_footer(),
                        gap=16,
                    ),
                    variant="card", padding=24,
                    style={"@compact": {"padding": "var(--space-md)"}},
                ),
                gap=24,
            )

    def visitors_footer(self):
        if self.sign_in_failed:
            return Row(
                Expanded(Text(self.sign_in_note, tone="danger")),
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.try_sign_in),
                gap=16, align="center",
            )
        elif self.visitors_note != "":
            return Text(self.visitors_note, tone="warning")
        elif len(self.live_refs) == 0:
            return Row(
                Expanded(Text("No tour is live right now. Start one on the "
                              "Live tour page to see visitors here.",
                              variant="muted")),
                Button("Open Live tour", variant="outline-gray",
                       icon="broadcast", on_click=self.open_live),
                gap=16, align="center",
            )
        else:
            return Text("Updates every 10 seconds.", variant="caption")
