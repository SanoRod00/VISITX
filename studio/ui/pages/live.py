"""Live tour (/live): the guide's screen for the demo tour, join code DEMO1.

"Start tour" adds a sessions row. Next and Back move current_position on
that row; every visitor phone follows it through the cloud. Replies sent
from visitor phones land in the replies table and show here, newest first.

The guide token. A page cannot make a secret: the compiled peg has no
secure random source and no hashing, and anything it made would be public
code. So this page never makes, sees or stores a raw token. The sessions
row's guide_token column starts as "pending"; whatever mints the real
token (the cloud, through the VisitX Function) writes only its sha256
hash there, as "sha256:<hex>". This page does not need the token: it moves
the tour by saving the row with the signed-in person's own session.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Container, Expanded, Text,
    Button, Modal, StatusBanner, biz_url, clock, dates, navigate,
    on_table_change, set_title, store, toast, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader

# Table labels, as in pages/setup.py.
TOURS = "visitx-tours"
STOPS = "visitx-stops"
SESSIONS = "visitx-sessions"
REPLIES = "visitx-replies"
JOIN_CODE = "DEMO1"
ROW_WINDOW = 500
REPLY_WINDOW = 50


class LivePage(App):
    t_tours = State("")
    t_stops = State("")
    t_sessions = State("")
    t_replies = State("")
    tour_ref = State("")
    tour_title = State("")
    titles = State([])         # stop titles in stop order
    session_id = State(0)      # Workpeg row id of the live session, 0 when none
    session = State({})        # that row's data
    position = State(1)
    current_title = State("")
    replies = State([])        # [{label, at}], newest first
    loading = State(True)
    needs_setup = State(False)
    no_tour = State(False)
    error = State("")
    starting = State(False)
    moving = State(False)
    confirming_end = State(False)
    ending = State(False)

    async def on_mount(self):
        store.page_title = "Live tour"
        set_title("Live tour")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        # Sessions and replies change during a tour; tours and stops may be
        # edited meanwhile. "resync" and the table list come with table "".
        if (event["table"] == "" or event["table"] == self.t_sessions
                or event["table"] == self.t_replies
                or event["table"] == self.t_stops
                or event["table"] == self.t_tours):
            await self.load()

    async def find_tables(self):
        found = await workpeg.get_tables(TOURS)
        self.t_tours = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(STOPS)
        self.t_stops = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(SESSIONS)
        self.t_sessions = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(REPLIES)
        self.t_replies = found[0]["uuid"] if len(found) > 0 else ""
        self.needs_setup = (self.t_tours == "" or self.t_stops == ""
                            or self.t_sessions == "" or self.t_replies == "")

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                await self.load_tour()
                if not self.no_tour:
                    await self.load_session()
                    await self.load_replies()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def load_tour(self):
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = next((t for t in tours
                     if t["data"]["join_code"] == JOIN_CODE), None)
        self.no_tour = tour is None
        self.tour_ref = tour["data"]["ref"] if tour is not None else ""
        self.tour_title = tour["data"]["title"] if tour is not None else ""
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        mine = [s for s in stops if s["data"]["tour_id"] == self.tour_ref]
        order = sorted([s["data"]["position"] for s in mine])
        self.titles = [next((s["data"]["title"] for s in mine
                             if s["data"]["position"] == p), "")
                       for p in order]

    async def load_session(self):
        # Rows come newest first, so the first live one is the current one.
        sessions = await workpeg.get_rows(self.t_sessions, limit=ROW_WINDOW)
        live = next((s for s in sessions
                     if s["data"]["tour_id"] == self.tour_ref
                     and s["data"]["status"] == "live"), None)
        self.session_id = live["id"] if live is not None else 0
        self.session = live["data"] if live is not None else {}
        self.position = (live["data"].get("current_position", 1)
                         if live is not None else 1)
        # A stop removed mid-tour must not break the page.
        self.current_title = (self.titles[self.position - 1]
                              if self.position >= 1
                              and self.position <= len(self.titles)
                              else "")

    async def load_replies(self):
        if self.session_id == 0:
            self.replies = []
            return
        rows = await workpeg.get_rows(self.t_replies, limit=REPLY_WINDOW)
        mine = [r for r in rows
                if r["data"]["session_id"] == self.session["ref"]]
        # Newest on top: Workpeg row ids grow with each new row.
        ids = sorted([r["id"] for r in mine])[::-1]
        labels = {
            "yes": "Yes", "no": "No", "repeat": "Please repeat",
            "write": "Please write it down", "need-break": "I need a break",
            "toilet": "Where is the toilet?",
            "question": "I have a question", "help": "I need help",
        }
        self.replies = [next(({
            "label": labels.get(r["data"].get("card_id", ""),
                                r["data"].get("text", "")),
            "at": dates.format(dates.to_epoch(r["created_at"][:19], "UTC"),
                               "time"),
        } for r in mine if r["id"] == i), None) for i in ids]

    async def retry(self):
        self.loading = True
        await self.load()

    # ---- actions ------------------------------------------------------------

    async def start(self):
        if self.starting or self.session_id != 0 or self.no_tour:
            return
        self.starting = True
        try:
            sessions = await workpeg.get_rows(self.t_sessions, limit=1)
            top = sessions[0]["position"] if len(sessions) > 0 else 0
            await workpeg.add_row(self.t_sessions, {
                "data": {
                    "ref": f"session-{clock.now()}",
                    "tour_id": self.tour_ref,
                    "guide_token": "pending",
                    "current_position": 1,
                    "status": "live",
                    "started_at": dates.now("UTC", True),
                },
                "position": top + 1000,
            })
            toast("The tour is live. Visitors can join with DEMO1.",
                  kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        await self.load()
        self.starting = False

    def session_data(self, position, status):
        """Every column of the session row: update_row replaces data whole."""
        return {
            "ref": self.session["ref"],
            "tour_id": self.session["tour_id"],
            "guide_token": self.session["guide_token"],
            "current_position": position,
            "status": status,
            "started_at": self.session.get("started_at", None),
        }

    async def move(self, step):
        if self.moving or self.session_id == 0:
            return
        target = self.position + step
        if target < 1 or target > len(self.titles):
            return
        self.moving = True
        try:
            await workpeg.update_row(self.t_sessions, self.session_id, {
                "data": self.session_data(target, "live"),
            })
        except Exception as e:
            toast(e.message, kind="danger")
        await self.load()                  # show what the server holds
        self.moving = False

    async def next_stop(self):
        await self.move(1)

    async def previous_stop(self):
        await self.move(-1)

    def ask_end(self):
        self.confirming_end = True

    def keep_going(self):
        self.confirming_end = False

    async def end(self):
        if self.ending or self.session_id == 0:
            return
        self.ending = True
        try:
            await workpeg.update_row(self.t_sessions, self.session_id, {
                "data": self.session_data(self.position, "ended"),
            })
            self.confirming_end = False
            toast("The tour has ended.", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        await self.load()
        self.ending = False

    def open_setup(self):
        navigate(biz_url("/setup"))

    # ---- view -------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader("Live tour",
                           "Start the demo tour, move it on, and read "
                           "visitors' replies.",
                           Spacer()),
                self.body(),
                Modal(self.end_dialog(), open=self.confirming_end,
                      on_close=self.keep_going, title="End the tour?"),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading the tour...")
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
        elif self.no_tour or len(self.titles) == 0:
            return EmptyState(
                "map-2", "The demo tour is not loaded",
                "Load tour DEMO1 and its stops on the Setup page.",
                Button("Go to Setup", on_click=self.open_setup),
            )
        elif self.session_id == 0:
            return EmptyState(
                "broadcast", f"{self.tour_title} is not live",
                f"Start it, then visitors join with the code {JOIN_CODE}.",
                self.start_button(),
            )
        else:
            return Column(
                Container(
                    Column(
                        Text("Join code", variant="label"),
                        Text(JOIN_CODE, variant="display"),
                        Text("Visitors open VisitX and type this code.",
                             variant="muted"),
                        gap=8, align="center",
                    ),
                    variant="card", padding=24,
                ),
                Container(
                    Column(
                        # role="status": a screen reader hears each new stop.
                        StatusBanner(
                            Text(f"Stop {self.position} of "
                                 f"{len(self.titles)}"),
                            tone="brand", role="status",
                        ),
                        Text(self.current_title, variant="display"),
                        Row(
                            self.back_button(),
                            Expanded(self.next_button()),
                            gap=16, align="center",
                        ),
                        gap=16,
                    ),
                    variant="card", padding=24,
                ),
                Container(
                    Column(
                        Text("Replies", variant="heading"),
                        Text("No replies yet. Visitors' reply cards appear "
                             "here, newest first.", variant="muted",
                             visible=len(self.replies) == 0),
                        *[Row(
                            Expanded(Text(r["label"], variant="title")),
                            Text(r["at"], variant="caption"),
                            gap=16, align="center",
                        ) for r in self.replies],
                        gap=16,
                    ),
                    variant="card", padding=24,
                ),
                Row(
                    Spacer(),
                    Button("End tour", variant="ghost-gray",
                           icon="player-stop", on_click=self.ask_end),
                ),
                gap=24,
            )

    def start_button(self):
        if self.starting:
            return Button("Starting...", disabled=True)
        else:
            return Button("Start tour", icon="player-play",
                          on_click=self.start)

    def next_button(self):
        if self.moving:
            return Button("Moving...", size="lg", disabled=True)
        elif self.position >= len(self.titles):
            return Button("Last stop", size="lg", icon="arrow-right",
                          icon_position="right", disabled=True)
        else:
            return Button("Next", size="lg", icon="arrow-right",
                          icon_position="right", on_click=self.next_stop)

    def back_button(self):
        if self.moving or self.position <= 1:
            return Button("Back", variant="outline-gray", icon="arrow-left",
                          disabled=True)
        else:
            return Button("Back", variant="outline-gray", icon="arrow-left",
                          on_click=self.previous_stop)

    def end_dialog(self):
        return Column(
            Text("Visitors' phones stop following this tour. You can start "
                 "a new one afterwards."),
            Row(
                Spacer(),
                Button("Keep going", variant="outline-gray",
                       on_click=self.keep_going),
                self.end_button(),
                gap=8,
            ),
            gap=16,
        )

    def end_button(self):
        if self.ending:
            return Button("Ending...", error=True, disabled=True)
        else:
            return Button("End tour", error=True, on_click=self.end)
