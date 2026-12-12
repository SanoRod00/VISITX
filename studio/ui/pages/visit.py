"""Visitor view inside the peg (/visit/[code]).

The Workpeg-native way to follow a tour: a person in this business opens
/b/<business>/visit/DEMO1 (optionally ?format=sign|audio|picture|captions|
text) and the page follows the tour's live row in visitx-sessions with
on_table_change, so it moves when the guide presses Next on the Live page.
No VisitX cloud call is made: everything is read from the business's own
tables.

- Sign video plays the stop's sign clip from visitx-media with the Video
  widget; a stop without one shows its captions instead.
- Every stop shows its sensory note and touch note when it has them.
- Reply cards add a row to visitx-replies for the live session, which the
  Live page lists with the replies that came through the cloud.

Who can use it: the tables' permission is "760", so business staff can
read and write them and guests see nothing. A guest gets the "no access"
state.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, Text,
    Button, Icon, Select, StatusBanner, Video, Audio, dates, on_table_change,
    query, route, set_title,
    Theme, set_color_scheme, set_theme, store, toast, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader

# Table labels, as in pages/setup.py.
TOURS = "visitx-tours"
STOPS = "visitx-stops"
MEDIA = "visitx-media"
SESSIONS = "visitx-sessions"
REPLIES = "visitx-replies"
ROW_WINDOW = 500


class VisitPage(App):
    code = State("")
    t_tours = State("")
    t_stops = State("")
    t_media = State("")
    t_sessions = State("")
    t_replies = State("")
    tour_ref = State("")
    tour_title = State("")
    stops = State([])          # the tour's stop data, in stop order
    signs = State({})          # stop ref -> sign video URL
    audios = State({})         # stop ref -> audio URL (never a mock one)
    session_ref = State("")    # the live session, "" when none
    was_live = State(False)    # this page saw the tour live
    position = State(1)
    stop = State({})           # the current stop's data
    steps = State([])          # its picture steps, numbered
    format = State("text", persist=True)   # a preference: follows the person
    visitor_id = State("")
    sending = State("")        # the card being sent, "" when none
    loading = State(True)
    needs_setup = State(False)
    no_tour = State(False)
    error = State("")

    async def on_mount(self):
        self.code = route.code.upper()     # capture BEFORE the first await
        wanted = query.format
        if wanted in ["sign", "audio", "picture", "captions", "text"]:
            self.format = wanted
        store.page_title = "Visit"
        set_title("Visit")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()
        try:
            me = await workpeg.me()
            self.visitor_id = (f"peg-{me['id']}" if me.get("id", "") != ""
                               else "")
        except Exception as e:
            self.visitor_id = ""

    async def changed(self, event):
        if (event["table"] == "" or event["table"] == self.t_sessions
                or event["table"] == self.t_stops
                or event["table"] == self.t_media
                or event["table"] == self.t_tours):
            await self.load()

    async def find_tables(self):
        found = await workpeg.get_tables(TOURS)
        self.t_tours = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(STOPS)
        self.t_stops = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(MEDIA)
        self.t_media = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(SESSIONS)
        self.t_sessions = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(REPLIES)
        self.t_replies = found[0]["uuid"] if len(found) > 0 else ""
        self.needs_setup = (self.t_tours == "" or self.t_stops == ""
                            or self.t_sessions == "")

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                await self.load_tour()
                if not self.no_tour:
                    await self.load_media()
                    await self.load_session()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def load_tour(self):
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = next((t for t in tours
                     if t["data"].get("join_code", "").upper() == self.code),
                    None)
        self.no_tour = tour is None
        self.tour_ref = tour["data"]["ref"] if tour is not None else ""
        self.tour_title = tour["data"]["title"] if tour is not None else ""
        if tour is not None:
            store.page_title = self.tour_title
            set_title(f"{self.tour_title}: visit")
        rows = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        mine = [s for s in rows if s["data"]["tour_id"] == self.tour_ref]
        # The same stop order as the Live page: the position column.
        order = sorted([s["data"]["position"] for s in mine])
        self.stops = [next((s["data"] for s in mine
                            if s["data"]["position"] == p), {})
                      for p in order]

    async def load_media(self):
        signs = {}
        audios = {}
        if self.t_media != "":
            media = await workpeg.get_rows(self.t_media, limit=ROW_WINDOW)
            for m in media:
                md = m["data"]
                url = md.get("url", "")
                if url is None:
                    url = ""
                if url[:1] == "/":
                    # A path on the cloud (/media/...): reach it at
                    # store.cloud_api's origin.
                    url = self.cloud_origin() + url
                if md.get("format", "") == "sign" and url != "":
                    signs[md.get("stop_id", "")] = url
                elif (md.get("format", "") == "audio" and url != ""
                      and not ("/mock/" in url)):
                    # The mock provider writes no file: no empty player.
                    audios[md.get("stop_id", "")] = url
        self.signs = signs
        self.audios = audios

    def cloud_origin(self):
        api = store.cloud_api
        if len(api) > 7 and api[len(api) - 7:] == "/api/v1":
            return api[:len(api) - 7]
        return api

    async def load_session(self):
        sessions = await workpeg.get_rows(self.t_sessions, limit=ROW_WINDOW)
        live = next((s for s in sessions
                     if s["data"]["tour_id"] == self.tour_ref
                     and s["data"]["status"] == "live"), None)
        self.session_ref = live["data"]["ref"] if live is not None else ""
        if live is not None:
            self.was_live = True
            self.position = live["data"].get("current_position", 1) or 1
        picked = {}
        if self.position >= 1 and self.position <= len(self.stops):
            picked = self.stops[self.position - 1]
        # A copy whose visitor text has no CHECK notes or [PLACEHOLDER]s.
        stop = {}
        for key in picked:
            stop[key] = picked[key]
        stop["text"] = self.for_visitors(picked.get("text", ""))
        stop["simple_text"] = self.for_visitors(picked.get("simple_text", ""))
        stop["audio_description"] = self.for_visitors(
            picked.get("audio_description", ""))
        stop["audio_more"] = self.for_visitors(picked.get("audio_more", ""))
        stop["sensory_note"] = self.for_visitors(picked.get("sensory_note", ""))
        stop["touch_note"] = self.for_visitors(picked.get("touch_note", ""))
        self.stop = stop
        raw = picked.get("picture_steps", [])
        if raw is None:
            raw = []
        numbered = []
        for i in range(len(raw)):
            step = self.for_visitors(raw[i])
            if step != "":
                numbered.append(f"{len(numbered) + 1}. {step}")
        self.steps = numbered

    def for_visitors(self, text):
        """Drops each sentence that is a writer's note ("CHECK: ...") or still
        holds a placeholder ("[EXIT LOCATION]"); visitors never see either."""
        if text is None:
            return ""
        kept = []
        current = ""
        for i in range(len(text)):
            current = current + text[i]
            ends = text[i] == "." or text[i] == "!" or text[i] == "?"
            if ends and (i + 1 == len(text) or text[i + 1] == " "):
                sentence = current.strip()
                note = sentence[:6] == "CHECK:" or "[" in sentence
                if sentence != "" and not note:
                    kept.append(sentence)
                current = ""
        sentence = current.strip()
        if sentence != "" and sentence[:6] != "CHECK:" and "[" not in sentence:
            kept.append(sentence)
        return " ".join(kept)

    async def retry(self):
        self.loading = True
        await self.load()

    def set_format(self, value):
        self.format = value

    def text_of(self, key):
        value = self.stop.get(key, "")
        return value if value is not None else ""

    # ---- replies ------------------------------------------------------------

    async def reply(self, card_id, label):
        if self.sending != "" or self.session_ref == "":
            return
        if self.t_replies == "":
            toast("Replies are not set up in this business.", kind="warning")
            return
        if self.visitor_id == "":
            toast("Workpeg did not say who you are, so the reply cannot be "
                  "sent.", kind="danger")
            return
        self.sending = card_id
        try:
            top_rows = await workpeg.get_rows(self.t_replies, limit=1)
            top = top_rows[0]["position"] if len(top_rows) > 0 else 0
            await workpeg.add_row(self.t_replies, {
                "data": {
                    "session_id": self.session_ref,
                    "visitor_id": self.visitor_id,
                    "card_id": card_id,
                    "text": "",
                    "created_at": dates.now("UTC", True),
                },
                "position": top + 1000,
            })
            toast(f"Sent to your guide: {label}", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.sending = ""

    # ---- view -------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader(self.header_title(),
                           f"Join code {self.code}. This page follows the "
                           "guide by itself.",
                           Select(options=[
                               {"value": "sign", "label": "Sign video"},
                               {"value": "audio", "label": "Audio"},
                               {"value": "picture", "label": "Picture guide"},
                               {"value": "captions", "label": "Captions"},
                               {"value": "text", "label": "Text"},
                           ], value=self.format, on_change=self.set_format,
                               label="Show stops as")),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def header_title(self):
        if self.tour_title != "":
            return self.tour_title
        else:
            return "Visit"

    def body(self):
        if self.loading:
            return LoadingState("Joining the tour...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.needs_setup:
            return EmptyState(
                "lock", "This tour is not available here",
                "VisitX is not set up in this business, or you do not have "
                "access to it.",
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.no_tour:
            return EmptyState(
                "map-2", f"No tour has the code {self.code}",
                "Check the code with your guide.",
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        elif self.session_ref == "" and self.was_live:
            return EmptyState(
                "flag", "The tour has ended",
                "Thank you for visiting.",
                Text("You can close this page.", variant="caption"),
            )
        elif self.session_ref == "":
            return EmptyState(
                "clock", "The tour has not started yet",
                "Keep this page open. It moves to the first stop when your "
                "guide starts.",
                Text("Choose how to see each stop at the top of the page.",
                     variant="caption"),
            )
        else:
            return Column(
                # role="status": a screen reader hears each new stop once.
                StatusBanner(
                    Text(f"Stop {self.position} of {len(self.stops)}: "
                         f"{self.text_of('title')}"),
                    tone="brand", role="status",
                ),
                Container(
                    Column(
                        Text(self.text_of("title"), variant="title",
                             heading=2),
                        self.stop_content(),
                        self.notes(),
                        gap=16,
                    ),
                    variant="card", padding=24,
                    style={"@compact": {"padding": "var(--space-md)"}},
                ),
                self.reply_cards(),
                gap=24,
            )

    def stop_content(self):
        if self.format == "sign" and self.signs.get(
                self.text_of("ref"), "") != "":
            return Column(
                Video(self.signs.get(self.text_of("ref"), ""),
                      controls=True, width=640, radius=8),
                Text(self.text_of("text"), variant="muted"),
                gap=8,
            )
        elif self.format == "sign":
            return Column(
                Text("No sign video for this stop yet. Captions instead.",
                     variant="caption"),
                Text(self.text_of("text"), variant="heading"),
                gap=8,
            )
        elif self.format == "audio":
            return Column(
                Audio(self.audios.get(self.text_of("ref"), ""),
                      controls=True,
                      visible=self.audios.get(self.text_of("ref"), "") != ""),
                Text(self.text_of("audio_description")),
                Text(self.text_of("audio_more"),
                     visible=self.text_of("audio_more") != ""),
                Text(self.text_of("text"),
                     visible=self.text_of("audio_description") == ""),
                gap=8,
            )
        elif self.format == "picture":
            return Column(
                *[Text(step, variant="heading") for step in self.steps],
                Text(self.text_of("simple_text"), variant="muted"),
                gap=8,
            )
        elif self.format == "captions":
            return Text(self.text_of("text"), variant="heading")
        else:
            return Column(
                Text(self.text_of("simple_text"),
                     visible=self.text_of("simple_text") != ""),
                Text(self.text_of("text"),
                     visible=self.text_of("simple_text") == ""),
                gap=8,
            )

    def notes(self):
        return Column(
            Row(
                Icon("ear"),
                Expanded(Column(
                    Text("Sensory note", variant="label"),
                    Text(self.text_of("sensory_note")),
                    gap=4,
                )),
                gap=8, align="start",
                visible=self.text_of("sensory_note") != "",
            ),
            Row(
                Icon("hand-finger"),
                Expanded(Column(
                    Text("Touch note", variant="label"),
                    Text(self.text_of("touch_note")),
                    gap=4,
                )),
                gap=8, align="start",
                visible=self.text_of("touch_note") != "",
            ),
            gap=16,
        )

    def reply_cards(self):
        return Container(
            Column(
                Text("Reply to your guide", variant="heading"),
                Text("Your guide sees your reply on their screen.",
                     variant="muted"),
                Wrap(
                    self.card_button("yes", "Yes"),
                    self.card_button("no", "No"),
                    self.card_button("repeat", "Please repeat"),
                    self.card_button("write-down", "Please write it down"),
                    self.card_button("need-break", "I need a break"),
                    self.card_button("toilet", "Where is the toilet?"),
                    self.card_button("question", "I have a question"),
                    self.card_button("help", "I need help"),
                    self.card_button("help-moving", "I need help moving"),
                    spacing=8,
                ),
                gap=16,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
        )

    def card_button(self, card_id, label):
        if self.sending == card_id:
            return Button("Sending...", variant="outline-gray", size="lg",
                          disabled=True)
        else:
            return Button(label, variant="outline-gray", size="lg",
                          on_click=lambda: self.reply(card_id, label))
