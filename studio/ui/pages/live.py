"""Live tour (/live): the guide's screen for the demo tour, join code DEMO1.

"Start tour" adds a sessions row. Next and Back move current_position on
that row. Every change is saved in Workpeg first (the record), then sent to
the VisitX cloud (the broadcast), which pushes it to visitors' phones over
SSE (docs/SPEC.md, /studio/sessions). If the cloud call fails, the row is
already right: the page says so and offers to send it again.

Replies from visitors' phones wait on the cloud. Every 2 seconds this page
collects them (GET /studio/replies, each leased for 120 s), writes each one
to the replies table unless a row already holds its id in `ref`, then
acknowledges exactly those ids so the cloud deletes them. A lost
acknowledgement or an expired lease never writes a row twice. They show
here, newest first.

The guide's authority is their Workpeg sign-in, carried to the cloud as a
short-lived access token kept only in this page's State. The sessions
row's guide_token column is unused and stays "pending".
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Container, Expanded, Text,
    Button, Modal, StatusBanner, biz_url, clock, dates, http, navigate,
    on_table_change, set_interval, set_title, store, toast, workpeg,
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
COLLECT_EVERY = 2000       # ms between reply collections
COLLECT_LIMIT = 100

# A ref goes into the cloud's URL, and people can edit rows, so only these
# characters are sent.
REF_SAFE = "abcdefghijklmnopqrstuvwxyz0123456789-_"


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
    token = State("")          # VisitX cloud access token: page memory only
    cloud_note = State("")     # the last cloud problem, shown until it clears
    resending = State(False)
    collecting = State(False)
    collect_note = State("")   # why replies are not arriving, "" when they are

    async def on_mount(self):
        store.page_title = "Live tour"
        set_title("Live tour")
        on_table_change(self.changed)      # register BEFORE the first await
        set_interval(self.collect, COLLECT_EVERY)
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
        ref = f"session-{clock.now()}"
        saved = False
        try:
            sessions = await workpeg.get_rows(self.t_sessions, limit=1)
            top = sessions[0]["position"] if len(sessions) > 0 else 0
            await workpeg.add_row(self.t_sessions, {
                "data": {
                    "ref": ref,
                    "tour_id": self.tour_ref,
                    "guide_token": "pending",
                    "current_position": 1,
                    "status": "live",
                    "started_at": dates.now("UTC", True),
                },
                "position": top + 1000,
            })
            saved = True
        except Exception as e:
            toast(e.message, kind="danger")
        if saved:
            if await self.cloud_start(ref):
                toast("The tour is live. Visitors can join with DEMO1.",
                      kind="success")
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
        ref = self.session["ref"]
        saved = False
        try:
            await workpeg.update_row(self.t_sessions, self.session_id, {
                "data": self.session_data(target, "live"),
            })
            saved = True
        except Exception as e:
            toast(e.message, kind="danger")
        if saved:
            await self.cloud_cue(ref, target)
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
        ref = self.session["ref"]
        saved = False
        try:
            await workpeg.update_row(self.t_sessions, self.session_id, {
                "data": self.session_data(self.position, "ended"),
            })
            self.confirming_end = False
            saved = True
        except Exception as e:
            toast(e.message, kind="danger")
        if saved:
            if await self.cloud_end(ref):
                toast("The tour has ended.", kind="success")
        await self.load()
        self.ending = False

    def open_setup(self):
        navigate(biz_url("/setup"))

    # ---- the cloud: sent after Workpeg has saved --------------------------

    def safe_ref(self, value):
        """value when it is 1 to 64 of a-z, 0-9, - and _, else ""."""
        text = value if value is not None else ""
        if len(text) == 0 or len(text) > 64:
            return ""
        for ch in text:
            if ch not in REF_SAFE:
                return ""
        return text

    def cloud_problem(self, e, what):
        """One plain sentence for a failed cloud call. *what* names what
        was saved in Workpeg but not sent."""
        if e.status == 0:
            return (f"{what} is saved, but the VisitX cloud is unreachable "
                    f"at {store.cloud_api}. It may not be running yet, so "
                    "visitors' phones did not follow.")
        elif e.status == 401:
            return (f"{what} is saved, but this page is not signed in to "
                    "the VisitX cloud yet, so visitors' phones did not "
                    "follow.")
        elif e.status == 404:
            return (f"{what} is saved, but the cloud does not know this tour "
                    "or session. Publish the tour on its Stops page, then "
                    "send again.")
        elif e.problem == "session-ended":
            return f"{what} is saved, but the cloud has already ended it."
        else:
            return (f"{what} is saved, but the VisitX cloud refused it "
                    f"({e.status}): {e.message}")

    async def cloud_start(self, ref):
        """POST /studio/sessions. True when the cloud took it."""
        if self.safe_ref(ref) == "" or self.safe_ref(self.tour_ref) == "":
            self.cloud_note = "This session's id cannot be sent to the cloud."
            return False
        try:
            await http.post(f"{store.cloud_api}/studio/sessions",
                            {"ref": ref, "tourRef": self.tour_ref},
                            auth=self.token)
            self.cloud_note = ""
            return True
        except Exception as e:
            self.cloud_note = self.cloud_problem(e, "The new session")
            return False

    async def cloud_cue(self, ref, position):
        """POST /studio/sessions/:ref/cue. True when the cloud took it."""
        if self.safe_ref(ref) == "":
            self.cloud_note = "This session's id cannot be sent to the cloud."
            return False
        try:
            await http.post(f"{store.cloud_api}/studio/sessions/{ref}/cue",
                            {"position": position}, auth=self.token)
            self.cloud_note = ""
            return True
        except Exception as e:
            self.cloud_note = self.cloud_problem(e, f"Stop {position}")
            return False

    async def cloud_end(self, ref):
        """POST /studio/sessions/:ref/end. True when the cloud took it."""
        if self.safe_ref(ref) == "":
            self.cloud_note = "This session's id cannot be sent to the cloud."
            return False
        try:
            await http.post(f"{store.cloud_api}/studio/sessions/{ref}/end",
                            {}, auth=self.token)
            self.cloud_note = ""
            return True
        except Exception as e:
            self.cloud_note = self.cloud_problem(e, "The end of the tour")
            return False

    # ---- replies: collect from the cloud, write, then acknowledge ----------

    async def collect(self):
        """One collection round. Quiet: a problem is a note in the Replies
        card, never a toast every 2 seconds."""
        if self.collecting or self.t_replies == "":
            return
        if self.token == "":
            self.collect_note = ("Replies arrive once this page is signed in "
                                 "to the VisitX cloud.")
            return
        self.collecting = True
        written = []
        note = ""
        try:
            got = await http.get(
                f"{store.cloud_api}/studio/replies?limit={COLLECT_LIMIT}",
                auth=self.token)
            items = got.get("replies", [])
            if items is None:
                items = []
            if len(items) > 0:
                rows = await workpeg.get_rows(self.t_replies,
                                              limit=ROW_WINDOW)
                known = [r["data"].get("ref", "") for r in rows]
                top = rows[0]["position"] if len(rows) > 0 else 0
                for item in items:
                    rid = item.get("id", "")
                    if rid != "" and rid in known:
                        written.append(rid)    # written before: ack only
                    elif rid != "":
                        top = top + 1000
                        await workpeg.add_row(self.t_replies, {
                            "data": self.reply_data(item),
                            "position": top,
                        })
                        written.append(rid)
                        known.append(rid)
        except Exception as e:
            note = self.collect_problem(e)
        # Acknowledge what is in the table, even when a later write failed.
        if len(written) > 0:
            try:
                await http.post(f"{store.cloud_api}/studio/replies/ack",
                                {"ids": written}, auth=self.token)
            except Exception as e:
                if note == "":
                    note = self.collect_problem(e)
        self.collect_note = note
        self.collecting = False

    def reply_data(self, item):
        """A visitx-replies row from one collected reply."""
        visitor = item.get("visitorId", "")
        created = item.get("createdAt", "")
        return {
            "ref": item["id"],
            "session_id": item.get("sessionRef", ""),
            "visitor_id": visitor if visitor else "unknown",
            "card_id": item.get("cardId", None),
            "text": item.get("text", None),
            # Stored as UTC without a zone, as dates.now("UTC", True) does.
            "created_at": created[:19] if created else None,
        }

    def collect_problem(self, e):
        if e.status == 0:
            return (f"Replies are not arriving: the VisitX cloud is "
                    f"unreachable at {store.cloud_api}.")
        elif e.status == 401:
            return ("Replies are not arriving: this page is not signed in to "
                    "the VisitX cloud.")
        else:
            return f"Replies are not arriving: {e.message}"

    async def resend(self):
        """Send the live session's current stop again. When the cloud does
        not know the session yet (its start never arrived), start it there
        first, then cue."""
        if self.resending or self.moving or self.session_id == 0:
            return
        self.resending = True
        ref = self.session["ref"]
        position = self.position
        if not await self.cloud_cue(ref, position):
            if await self.cloud_start(ref):
                await self.cloud_cue(ref, position)
        if self.cloud_note == "":
            toast(f"Sent. Visitors' phones are on stop {position}.",
                  kind="success")
        self.resending = False

    # ---- view -------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader("Live tour",
                           "Start the demo tour, move it on, and read "
                           "visitors' replies.",
                           Spacer()),
                # While a tour is live the note sits under Next and Back,
                # with Send again; after an end it still needs saying.
                Text(self.cloud_note, tone="danger",
                     visible=self.cloud_note != "" and self.session_id == 0
                     and not self.loading),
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
                        Row(
                            Expanded(Text(self.cloud_note, tone="danger")),
                            self.resend_button(),
                            gap=16, align="center",
                            visible=self.cloud_note != "",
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
                        Text(self.collect_note, tone="warning",
                             visible=self.collect_note != ""),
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

    def resend_button(self):
        if self.resending:
            return Button("Sending...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Send again", variant="outline-gray",
                          icon="refresh", on_click=self.resend)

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
