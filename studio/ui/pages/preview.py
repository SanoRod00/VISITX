"""Stop preview (/tours/[ref]/stops/[stop]): one stop in every format, as
visitors get it, on one page. Opened from a stop on the Stops page.

Everything is read from the business's own tables: the stop row from
visitx-stops and its media from visitx-media (the Function writes those
rows). A media path (/media/...) is played from the VisitX cloud's origin,
as on the Stops and Visit pages. Visitor text is shown without writer's
notes ("CHECK: ...") or [PLACEHOLDERS], as the cloud publishes it
(docs/SPEC.md, Published stop JSON). Nothing is written here: edit a stop
on the Stops page.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, Text,
    Button, Icon, Image, Video, Audio, biz_url, navigate, on_table_change,
    route, set_title,
    Theme, set_color_scheme, set_theme, store, workpeg,
)

from components import (
    EmptyState, ErrorState, LoadingState, PageHeader, StopStatusTag,
)

# Table labels, as in pages/setup.py.
TOURS = "visitx-tours"
STOPS = "visitx-stops"
MEDIA = "visitx-media"
ROW_WINDOW = 500


class PreviewPage(App):
    tour_ref = State("")
    stop_ref = State("")
    tour_title = State("")
    t_tours = State("")
    t_stops = State("")
    t_media = State("")
    stop = State({})           # the stop's data, visitor text cleaned
    status = State("draft")
    steps = State([])          # picture steps, numbered
    sign_url = State("")
    audio_url = State("")
    picture_url = State("")
    loading = State(True)
    needs_setup = State(False)
    no_stop = State(False)
    error = State("")

    async def on_mount(self):
        self.tour_ref = route.ref          # capture BEFORE the first await
        self.stop_ref = route.stop
        store.page_title = "Stop preview"
        set_title("Stop preview")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        if (event["table"] == "" or event["table"] == self.t_stops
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
        self.needs_setup = self.t_tours == "" or self.t_stops == ""

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                await self.load_stop()
                if not self.no_stop:
                    await self.load_media()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def load_stop(self):
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = next((t for t in tours
                     if t["data"]["ref"] == self.tour_ref), None)
        self.tour_title = tour["data"]["title"] if tour is not None else ""
        rows = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        row = next((s for s in rows if s["data"]["ref"] == self.stop_ref
                    and s["data"]["tour_id"] == self.tour_ref), None)
        self.no_stop = row is None
        if row is None:
            return
        picked = row["data"]
        self.status = picked["status"]
        stop = {}
        for key in picked:
            stop[key] = picked[key]
        stop["text"] = self.for_visitors(picked.get("text", ""))
        stop["simple_text"] = self.for_visitors(picked.get("simple_text", ""))
        stop["sign_text"] = self.for_visitors(picked.get("sign_text", ""))
        stop["audio_description"] = self.for_visitors(
            picked.get("audio_description", ""))
        stop["audio_more"] = self.for_visitors(picked.get("audio_more", ""))
        stop["sensory_note"] = self.for_visitors(picked.get("sensory_note", ""))
        stop["touch_note"] = self.for_visitors(picked.get("touch_note", ""))
        self.stop = stop
        title = f"Stop {picked['position']}, {picked['title']}"
        store.page_title = title
        set_title(title)
        raw = picked.get("picture_steps", [])
        if raw is None:
            raw = []
        numbered = []
        for i in range(len(raw)):
            step = self.for_visitors(raw[i])
            if step != "":
                numbered.append(f"{len(numbered) + 1}. {step}")
        self.steps = numbered

    async def load_media(self):
        sign = ""
        audio = ""
        picture = ""
        if self.t_media != "":
            media = await workpeg.get_rows(self.t_media, limit=ROW_WINDOW)
            for m in media:
                md = m["data"]
                url = md.get("url", "")
                if url is None or md.get("stop_id", "") != self.stop_ref:
                    url = ""
                if url[:1] == "/":
                    # A path on the cloud (/media/...): reach it at
                    # store.cloud_api's origin.
                    url = self.cloud_origin() + url
                kind = md.get("format", "")
                if kind == "sign" and url != "":
                    sign = url
                elif kind == "audio" and url != "" and not ("/mock/" in url):
                    # The mock provider writes no file: no empty player.
                    audio = url
                elif kind == "picture" and url != "" and not ("/mock/" in url):
                    picture = url
        self.sign_url = sign
        self.audio_url = audio
        self.picture_url = picture

    def cloud_origin(self):
        api = store.cloud_api
        if len(api) > 7 and api[len(api) - 7:] == "/api/v1":
            return api[:len(api) - 7]
        return api

    def for_visitors(self, text):
        """Drops each sentence that is a writer's note ("CHECK: ...") or still
        holds a placeholder ("[EXIT LOCATION]"); visitors never see either.
        The same rule as the Visit page and the cloud."""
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

    def text_of(self, key):
        value = self.stop.get(key, "")
        return value if value is not None else ""

    async def retry(self):
        self.loading = True
        await self.load()

    def back(self):
        navigate(biz_url(f"/tours/{self.tour_ref}/stops"))

    def open_setup(self):
        navigate(biz_url("/setup"))

    # ---- view -------------------------------------------------------------

    def build(self):
        return Padding(self.body(), all=24)

    def body(self):
        if self.loading:
            return LoadingState("Loading the stop...")
        elif self.error != "":
            return ErrorState(self.error,
                              Button("Try again", variant="outline-gray",
                                     icon="refresh", on_click=self.retry))
        elif self.needs_setup:
            return EmptyState(
                "database-cog", "VisitX is not set up here yet",
                "The tables are missing in this business, or you cannot "
                "see them.",
                Button("Go to Setup", on_click=self.open_setup),
            )
        elif self.no_stop:
            return EmptyState("search", "This stop was not found",
                              "It may have been removed from the tour.",
                              Button("Back to stops", variant="outline-gray",
                                     icon="arrow-left", on_click=self.back))
        else:
            return Column(
                PageHeader(f"Stop {self.text_of('position')}, "
                           f"{self.text_of('title')}",
                           f"{self.tour_title}: every format of this stop, "
                           "as visitors get it.",
                           Button("Back to stops", variant="link-gray",
                                  icon="arrow-left", on_click=self.back)),
                Row(
                    StopStatusTag(self.status),
                    Text("Approve this stop on the Stops page to make its "
                         "media.", variant="caption",
                         visible=self.status == "draft"),
                    Text("Media is being made.", variant="caption",
                         visible=self.status == "approved"),
                    gap=8, align="center",
                ),
                Wrap(
                    self.sign_card(),
                    self.audio_card(),
                    self.picture_card(),
                    self.text_card(),
                    self.notes_card(),
                    spacing=16,
                ),
                gap=24,
            )

    def sign_card(self):
        return Container(
            Column(
                Row(Icon("hand-stop"),
                    Text("Sign language", variant="heading"),
                    gap=8, align="center"),
                Text("Shown with captions underneath.", variant="muted"),
                Video(self.sign_url, controls=True, width=372, radius=8,
                      visible=self.sign_url != ""),
                # The page reads the media row, not the cloud's files: the
                # Stops page checks the files after a Publish.
                Text("If it does not play, the clip is not on the VisitX "
                     "cloud yet: publish the tour on its Stops page.",
                     variant="caption", visible=self.sign_url != ""),
                Text("No sign video yet. Visitors on Sign video will see "
                     "captions.", variant="caption",
                     visible=self.sign_url == ""),
                Text(self.text_of("sign_text"), variant="muted",
                     visible=self.text_of("sign_text") != ""),
                Text(self.text_of("text"), variant="muted",
                     visible=self.text_of("sign_text") == ""),
                gap=8,
            ),
            variant="card", padding=24, width=420,
            style={"@compact": {"padding": "var(--space-md)",
                                "width": "100%"}},
        )

    def audio_card(self):
        return Container(
            Column(
                Row(Icon("volume"), Text("Audio", variant="heading"),
                    gap=8, align="center"),
                Audio(self.audio_url, controls=True,
                      visible=self.audio_url != ""),
                Text("No audio yet.", variant="caption",
                     visible=self.audio_url == ""),
                Text(self.text_of("audio_description"),
                     visible=self.text_of("audio_description") != ""),
                Text(self.text_of("audio_more"), variant="muted",
                     visible=self.text_of("audio_more") != ""),
                gap=8,
            ),
            variant="card", padding=24, width=420,
            style={"@compact": {"padding": "var(--space-md)",
                                "width": "100%"}},
        )

    def picture_card(self):
        return Container(
            Column(
                Row(Icon("photo"), Text("Picture guide", variant="heading"),
                    gap=8, align="center"),
                Image(self.picture_url,
                      alt=f"Picture card for {self.text_of('title')}",
                      width=372, fit="contain", radius=8,
                      visible=self.picture_url != ""),
                *[Text(step, variant="heading") for step in self.steps],
                Text("No picture steps yet.", variant="caption",
                     visible=len(self.steps) == 0),
                gap=8,
            ),
            variant="card", padding=24, width=420,
            style={"@compact": {"padding": "var(--space-md)",
                                "width": "100%"}},
        )

    def text_card(self):
        return Container(
            Column(
                Row(Icon("align-left"),
                    Text("Large captions and text", variant="heading"),
                    gap=8, align="center"),
                Text(self.text_of("text")),
                Text(f"Simple text: {self.text_of('simple_text')}",
                     variant="muted",
                     visible=self.text_of("simple_text") != ""),
                gap=8,
            ),
            variant="card", padding=24, width=420,
            style={"@compact": {"padding": "var(--space-md)",
                                "width": "100%"}},
        )

    def notes_card(self):
        return Container(
            Column(
                Row(Icon("info-circle"),
                    Text("Notes and marker", variant="heading"),
                    gap=8, align="center"),
                Column(
                    Text("Sensory note", variant="label"),
                    Text(self.text_of("sensory_note")),
                    gap=4,
                    visible=self.text_of("sensory_note") != "",
                ),
                Column(
                    Text("Touch note", variant="label"),
                    Text(self.text_of("touch_note")),
                    gap=4,
                    visible=self.text_of("touch_note") != "",
                ),
                Row(
                    Icon("qrcode"),
                    Expanded(Text(f"Marker {self.text_of('marker_id')}: "
                                  "blind visitors find this stop by it.")),
                    gap=8, align="center",
                    visible=self.text_of("marker_id") != "",
                ),
                Text("No notes for this stop.", variant="caption",
                     visible=self.text_of("sensory_note") == ""
                     and self.text_of("touch_note") == ""
                     and self.text_of("marker_id") == ""),
                gap=8,
            ),
            variant="card", padding=24, width=420,
            style={"@compact": {"padding": "var(--space-md)",
                                "width": "100%"}},
        )
