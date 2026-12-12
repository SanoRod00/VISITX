"""S5 / GuideLive: the guide's live tour control, on their phone.

Artboard: docs/design/GuideLive.dc.html (390 px wide). One column:
join QR and code, visitors by format, replies, the current stop, a big
Next, then Back, Speak to captions, Alert and End tour.

API (Sano's contract, paths in main.py's Store):
  GET  tour_stops     the tour and its stops
  POST sessions       { tourId } -> { sessionId, joinCode, guideToken, qrUrl? }
  POST cue            { position }            Bearer guideToken
  POST captions       { text, final }         Bearer guideToken
  POST alert          { type, message }       Bearer guideToken
  POST end            {}                      Bearer guideToken (to confirm with Sano)
  SSE  guide_stream   events: reply, joined
In mock mode the writes are skipped and guide-events.json is replayed, one
event every few seconds, so the screen behaves like a real tour.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Center, ConstrainedBox, Container,
    Expanded, Text, Tag, Icon, Image, Button, Modal, Input, TextArea, toast,
    Theme, biz_url, events, http, json, navigate, route, set_color_scheme,
    set_interval, set_theme, set_title, store, viewport,
)

from components import EmptyState, ErrorState, FormatTag, LoadingState

ALERT_MESSAGE = "Fire alarm. Please follow staff to the exit."


class LivePage(App):
    tour_id = State("")
    tour_title = State("")
    stops = State([])
    position = State(1)
    stop_title = State("")
    next_title = State("")
    loading = State(True)
    error = State("")

    starting = State(False)
    moving = State(False)

    count = State(0)
    format_chips = State([])
    replies = State([])
    latest_reply = State("")
    alert_sent = State(False)

    captions_open = State(False)
    caption_text = State("")
    sending_caption = State(False)
    last_caption = State("")
    alert_open = State(False)
    sending_alert = State(False)
    end_open = State(False)
    ending = State(False)

    mock_events = State([])
    mock_index = State(0)

    # ---- URLs: the one helper, reading every path from the Store ----------
    def url(self, name, id):
        # Real paths wrap the id: prefix + id + suffix. A mock with an empty
        # suffix is one fixed file, so the id is left out of it.
        if store.use_mocks:
            p = store.mocks[name]
            return p[0] if p[1] == "" else f"{p[0]}{id}{p[1]}"
        p = store.paths[name]
        return f"{store.api_base}{p[0]}{id}{p[1]}"

    # ---- Load ---------------------------------------------------------------
    async def on_mount(self):
        self.tour_id = route.tour_id
        set_interval(self.tick, 3000)
        store.page_title = "Live tour"
        set_title("Live tour")
        # GuideLive artboard: dark forest bento, amber Next.
        set_color_scheme("dark")
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20",
                        fg="#FBF7EF", muted="#B9CEC3", page="#0B2A20",
                        surface="#12342A", border="#2E5A4B", radius="12px",
                        font="Inter, sans-serif"))
        await self.load()

    async def load(self):
        self.loading = True
        self.error = ""
        try:
            data = await http.get(self.url("tour_stops", self.tour_id))
            self.tour_title = data["tour"]["title"]
            self.stops = [s for s in data["stops"]
                          if s.get("status", "ready") == "ready"]
            self.show_stop()
            if self.live():
                await self.connect()
        except Exception as e:
            self.error = e.message
        self.loading = False

    def live(self):
        return store.session_id != "" and store.session_tour_id == self.tour_id

    def show_stop(self):
        here = next((s for s in self.stops
                     if s["position"] == self.position), None)
        after = next((s for s in self.stops
                      if s["position"] == self.position + 1), None)
        self.stop_title = here["title"] if here is not None else ""
        self.next_title = after["title"] if after is not None else ""

    # ---- Start the session ----------------------------------------------
    async def start(self):
        if self.starting:
            return
        self.starting = True
        try:
            if store.use_mocks:
                s = await http.get(self.url("sessions", ""))
            else:
                s = await http.post(self.url("sessions", ""),
                                    {"tourId": self.tour_id})
            store.session_id = s["sessionId"]
            store.join_code = s["joinCode"]
            store.guide_token = s["guideToken"]
            store.qr_url = s.get("qrUrl", "")
            store.session_tour_id = self.tour_id
            self.position = 1
            self.show_stop()
            self.count = 0
            self.format_chips = []
            self.replies = []
            self.latest_reply = ""
            self.alert_sent = False
            await self.connect()
        except Exception as e:
            toast(e.message, kind="danger")
        self.starting = False

    async def connect(self):
        if store.use_mocks:
            data = await http.get(self.url("guide_stream", store.session_id))
            self.mock_events = data["events"]
            self.mock_index = 0
        else:
            events.connect(
                self.url("guide_stream", store.session_id) + store.guide_token,
                on={"reply": self.on_reply, "joined": self.on_joined},
                on_error=self.stream_lost,
            )

    # ---- Guide stream ---------------------------------------------------
    def tick(self):
        if not store.use_mocks or not self.live():
            return
        if self.mock_index >= len(self.mock_events):
            return
        e = self.mock_events[self.mock_index]
        self.mock_index += 1
        if e["event"] == "joined":
            self.apply_joined(e["data"])
        else:
            self.apply_reply(e["data"])

    def on_joined(self, raw):
        self.apply_joined(json.loads(raw))

    def on_reply(self, raw):
        self.apply_reply(json.loads(raw))

    def stream_lost(self):
        toast("Reconnecting to visitors...", kind="warning")

    def apply_joined(self, j):
        f = j.get("formats", {})
        self.count = j.get("count", 0)
        self.format_chips = [
            {"format": k, "label": f"{f.get(k, 0)} {k}"}
            for k in ["sign", "audio", "picture", "captions", "text"]
            if f.get(k, 0) > 0
        ]

    def apply_reply(self, r):
        cards = {
            "yes": "Yes", "no": "No", "repeat": "Please repeat",
            "write-down": "Please write it down",
            "need-break": "I need a break",
            "toilet": "Where is the toilet?",
            "question": "I have a question", "help": "Help",
        }
        said = r.get("text", None)
        if said is None or said == "":
            said = cards.get(r.get("cardId", ""), "Sent a reply")
        who = r.get("name", None)
        if who is None or who == "":
            who = "A visitor"
        line = f"{who}: {said}"
        self.replies = [line] + self.replies[:4]
        self.latest_reply = line
        # No toast: on a phone it would cover Alert and End tour, and replies
        # keep coming. The newest one shows under Next instead (live_view).

    # ---- Next / Back: moves every visitor -------------------------------
    async def next_stop(self):
        await self.cue(self.position + 1)

    async def back_stop(self):
        await self.cue(self.position - 1)

    async def cue(self, target):
        if self.moving or target < 1 or target > len(self.stops):
            return
        self.moving = True
        try:
            if not store.use_mocks:
                await http.post(self.url("cue", store.session_id),
                                {"position": target}, auth=store.guide_token)
            self.position = target
            self.show_stop()
        except Exception as e:
            toast(e.message, kind="danger")
        self.moving = False

    # ---- Captions -------------------------------------------------------
    def open_captions(self):
        self.last_caption = ""
        self.captions_open = True

    def close_captions(self):
        self.captions_open = False

    def set_caption_text(self, value):
        self.caption_text = value

    async def send_caption(self):
        text = self.caption_text.strip()
        if self.sending_caption or text == "":
            return
        self.sending_caption = True
        try:
            if not store.use_mocks:
                await http.post(self.url("captions", store.session_id),
                                {"text": text, "final": True},
                                auth=store.guide_token)
            self.caption_text = ""
            # Said in the dialog, not a toast: a toast would linger over
            # Alert and End tour once the dialog closes.
            self.last_caption = text
        except Exception as e:
            toast(e.message, kind="danger")
        self.sending_caption = False

    # ---- Alert ----------------------------------------------------------
    def ask_alert(self):
        self.alert_open = True

    def close_alert(self):
        self.alert_open = False

    async def send_alert(self):
        if self.sending_alert:
            return
        self.sending_alert = True
        try:
            if not store.use_mocks:
                await http.post(self.url("alert", store.session_id),
                                {"type": "fire", "message": ALERT_MESSAGE},
                                auth=store.guide_token)
            self.alert_open = False
            # A tag beside Live, not a toast: a toast would cover End tour.
            self.alert_sent = True
        except Exception as e:
            toast(e.message, kind="danger")
        self.sending_alert = False

    # ---- End ------------------------------------------------------------
    def ask_end(self):
        self.end_open = True

    def close_end(self):
        self.end_open = False

    async def end_tour(self):
        if self.ending:
            return
        self.ending = True
        try:
            if not store.use_mocks:
                await http.post(self.url("end", store.session_id), {},
                                auth=store.guide_token)
                events.close()
            store.session_id = ""
            store.session_tour_id = ""
            store.guide_token = ""
            store.join_code = ""
            store.qr_url = ""
            self.end_open = False
            toast("Tour ended", kind="success")
            navigate(biz_url("/"))
        except Exception as e:
            toast(e.message, kind="danger")
        self.ending = False

    def again(self):
        self.load()

    # ---- View -----------------------------------------------------------
    def build(self):
        return Padding(
            Center(ConstrainedBox(self.body(), max_width=480)),
            all=16,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading the tour...")
        elif self.error != "":
            return ErrorState(self.error,
                              Button("Try again", variant="outline-gray",
                                     icon="refresh", on_click=self.again))
        elif len(self.stops) == 0:
            return EmptyState("route", "No ready stops yet",
                              "Approve the stops of this tour first.",
                              Button("Back to tours", variant="outline-gray",
                                     icon="arrow-left",
                                     on_click=self.go_tours))
        elif not self.live():
            return self.start_view()
        else:
            return self.live_view()

    def go_tours(self):
        navigate(biz_url("/"))

    def start_view(self):
        return Container(
            Column(
                Text(self.tour_title, variant="title", heading=1),
                Text(f"{len(self.stops)} stops ready", variant="muted"),
                Text("Starting shows a QR code and a join code. Every "
                     "visitor's phone then follows your Next and Back."),
                self.start_button(),
                gap=16,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
        )

    def start_button(self):
        if self.starting:
            return Button("Starting...", disabled=True, size="lg",
                          rounded=True, full_width=True)
        else:
            return Button("Start tour", icon="player-play", size="lg",
                          rounded=True, full_width=True,
                          on_click=self.start)

    def live_view(self):
        return Column(
            Row(
                Expanded(Text(self.tour_title, variant="title", heading=1)),
                Tag("Alert sent", tone="critical", dot=True,
                    visible=self.alert_sent),
                Tag("Live", tone="success", dot=True),
                align="center", gap=8,
            ),
            Container(
                Column(
                    Text(f"Stop {self.position} of {len(self.stops)}",
                         variant="label"),
                    Text(self.stop_title, variant="title"),
                    Text(f"Next: {self.next_title}", variant="muted",
                         visible=self.next_title != ""),
                    Text("This is the last stop.", variant="muted",
                         visible=self.next_title == ""),
                    gap=4,
                ),
                variant="card", padding=16,
            ),
            self.next_button(),
            Row(
                Expanded(Button("Back", variant="outline-gray",
                                icon="arrow-left", size="lg", rounded=True,
                                full_width=True, on_click=self.back_stop)),
                Expanded(self.captions_open_button()),
                gap=8,
            ),
            # The newest reply sits right under Next, where the guide looks
            # all tour; the full list is further down.
            Container(
                Row(
                    Icon("message-circle", size=24),
                    Expanded(Column(
                        Text("Latest reply", variant="label"),
                        Text(self.latest_reply, variant="heading"),
                        gap=4,
                    )),
                    align="center", gap=16,
                ),
                variant="card", padding=16, visible=self.latest_reply != "",
            ),
            Container(self.join_card(), variant="card", padding=16),
            Container(
                Column(
                    Text(f"{self.count} visitors", variant="heading"),
                    Text("Waiting for visitors to join.", variant="muted",
                         visible=self.count == 0),
                    Wrap(*[FormatTag(c["format"], c["label"],
                                     key=c["format"])
                           for c in self.format_chips], spacing=8),
                    gap=8,
                ),
                variant="card", padding=16,
            ),
            Container(
                Column(
                    Text("All replies", variant="label"),
                    Text("Replies from visitors appear here.",
                         variant="muted", visible=len(self.replies) == 0),
                    *[Text(r, variant="heading") for r in self.replies],
                    gap=8,
                ),
                variant="card", padding=16,
            ),
            Row(
                Expanded(Button("Alert", variant="secondary-gray",
                                icon="alert-triangle", error=True, size="lg",
                                rounded=True, full_width=True,
                                on_click=self.ask_alert)),
                Expanded(Button("End tour", variant="ghost-gray", size="lg",
                                rounded=True, full_width=True,
                                on_click=self.ask_end)),
                gap=8,
            ),
            Modal(
                Column(
                    Input(TextArea(value=self.caption_text,
                                   on_change=self.set_caption_text, rows=4),
                          label="What you say",
                          hint="Tap the microphone on your phone keyboard "
                               "to dictate, then send."),
                    Text(f"Sent: {self.last_caption}", tone="success",
                         visible=self.last_caption != ""),
                    Row(
                        Expanded(Button("Close", variant="outline-gray",
                                        full_width=True,
                                        on_click=self.close_captions)),
                        Expanded(self.caption_button()),
                        gap=8,
                    ),
                    gap=16,
                ),
                open=self.captions_open, on_close=self.close_captions,
                title="Speak to captions",
            ),
            Modal(
                Column(
                    Text("Every visitor's phone will show a full screen "
                         "alert:"),
                    Text(ALERT_MESSAGE, weight="semibold"),
                    Row(
                        Expanded(Button("Cancel", variant="outline-gray",
                                        full_width=True,
                                        on_click=self.close_alert)),
                        Expanded(self.alert_button()),
                        gap=8,
                    ),
                    gap=16,
                ),
                open=self.alert_open, on_close=self.close_alert,
                title="Send a fire alert?",
            ),
            Modal(
                Column(
                    Text("Visitors see the end of tour screen. Their "
                         "downloaded stops stay on their phones."),
                    Row(
                        Expanded(Button("Cancel", variant="outline-gray",
                                        full_width=True,
                                        on_click=self.close_end)),
                        Expanded(self.end_button()),
                        gap=8,
                    ),
                    gap=16,
                ),
                open=self.end_open, on_close=self.close_end,
                title="End the tour?",
            ),
            gap=16,
        )

    def next_button(self):
        if self.moving:
            return Button("Moving...", disabled=True, size="lg",
                          rounded=True, full_width=True)
        elif self.next_title == "":
            return Button("Last stop", disabled=True, size="lg",
                          rounded=True, full_width=True)
        else:
            return Button("Next", icon="arrow-right", icon_position="right",
                          size="lg", rounded=True, full_width=True,
                          on_click=self.next_stop)

    def join_card(self):
        if viewport.compact:
            # On a phone the big join code goes under the QR, not beside it.
            return Column(
                Image(store.qr_url, alt="QR code to join this tour",
                      width=160, height=160, fit="contain", radius=8,
                      visible=store.qr_url != ""),
                Text("Visitors scan, or type", variant="muted"),
                Text(store.join_code, variant="display", weight="bold"),
                gap=8, align="center",
            )
        return Row(
            Image(store.qr_url, alt="QR code to join this tour",
                  width=128, height=128, fit="contain", radius=8,
                  visible=store.qr_url != ""),
            Expanded(Column(
                Text("Visitors scan, or type", variant="muted"),
                Text(store.join_code, variant="display", weight="bold"),
                gap=4,
            )),
            align="center", gap=16,
        )

    def captions_open_button(self):
        if viewport.compact:
            # "Speak to captions" does not fit beside Back on a phone.
            return Button("Captions", variant="outline-gray",
                          icon="microphone", size="lg", rounded=True,
                          full_width=True, on_click=self.open_captions)
        return Button("Speak to captions", variant="outline-gray",
                      icon="microphone", size="lg", rounded=True,
                      full_width=True, on_click=self.open_captions)

    def caption_button(self):
        if self.sending_caption:
            return Button("Sending...", variant="secondary-gray",
                          disabled=True, full_width=True)
        else:
            return Button("Send", variant="secondary-gray", icon="send",
                          full_width=True, on_click=self.send_caption)

    def alert_button(self):
        if self.sending_alert:
            return Button("Sending...", error=True, disabled=True,
                          full_width=True)
        else:
            return Button("Send alert", error=True, icon="alert-triangle",
                          full_width=True, on_click=self.send_alert)

    def end_button(self):
        if self.ending:
            return Button("Ending...", variant="secondary-gray",
                          disabled=True, full_width=True)
        else:
            return Button("End tour", variant="secondary-gray",
                          full_width=True, on_click=self.end_tour)
