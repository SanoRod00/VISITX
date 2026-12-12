"""S3 Stops review. Artboard: docs/design/StudioStops.dc.html.

One card per stop, in order: number, title, status, text, simple text.
Edit text, Approve per draft stop, Approve all. An approved stop shows
"Generating..." until the cloud marks it ready.

API: GET tour_stops, PATCH stop { title, text, simpleText },
POST approve. In mock mode edits and approvals stay on this page, and an
approved stop turns ready a few seconds later, as generation would.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, Text, Button,
    Spinner, Modal, Input, TextInput, TextArea, Theme, biz_url, http,
    navigate, route, set_color_scheme, set_interval, set_theme, set_title,
    store, toast,
)

from components import (
    EmptyState, ErrorState, LoadingState, PageHeader, StatusTag,
)


class StopsPage(App):
    tour_id = State("")
    tour_title = State("")
    stops = State([])
    drafts = State(0)
    generating = State(0)
    loading = State(True)
    error = State("")
    busy = State(False)
    approving_all = State(False)

    editing = State(False)
    saving = State(False)
    edit_id = State("")
    edit_title = State("")
    edit_text = State("")
    edit_simple = State("")

    def url(self, name, id):
        # Real paths wrap the id: prefix + id + suffix. A mock with an empty
        # suffix is one fixed file, so the id is left out of it.
        if store.use_mocks:
            p = store.mocks[name]
            return p[0] if p[1] == "" else f"{p[0]}{id}{p[1]}"
        p = store.paths[name]
        return f"{store.api_base}{p[0]}{id}{p[1]}"

    async def on_mount(self):
        self.tour_id = route.tour_id
        set_interval(self.tick, 3000)
        store.page_title = "Stops"
        set_title("Stops")
        set_color_scheme("light")
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20",
                        fg="#16211C", muted="#3E4943", page="#F4F7F3",
                        surface="#FFFFFF", border="#E3E8E2", radius="12px",
                        font="Inter, sans-serif"))
        await self.load()

    async def load(self):
        self.loading = True
        self.error = ""
        try:
            data = await http.get(self.url("tour_stops", self.tour_id))
            self.tour_title = data["tour"]["title"]
            self.stops = data["stops"]
            self.count()
        except Exception as e:
            self.error = e.message
        self.loading = False

    def again(self):
        self.load()

    def count(self):
        self.drafts = len([s for s in self.stops
                           if s.get("status", "draft") == "draft"])
        self.generating = len([s for s in self.stops
                               if s.get("status", "draft") == "approved"])

    def set_status(self, stop_id, status):
        for s in self.stops:
            if s["id"] == stop_id:
                s["status"] = status
        self.stops = [s for s in self.stops]
        self.count()

    # Generation: real mode re-reads; mock mode finishes it.
    async def tick(self):
        if self.generating == 0 or self.busy:
            return
        if store.use_mocks:
            for s in self.stops:
                if s.get("status", "draft") == "approved":
                    s["status"] = "ready"
            self.stops = [s for s in self.stops]
            self.count()
            toast("Stops ready for visitors", kind="success")
        else:
            try:
                data = await http.get(self.url("tour_stops", self.tour_id))
                self.stops = data["stops"]
                self.count()
            except Exception as e:
                toast(e.message, kind="warning")

    # ---- Approve ---------------------------------------------------------
    async def approve_one(self, stop_id):
        if not store.use_mocks:
            await http.post(self.url("approve", stop_id), {})
        self.set_status(stop_id, "approved")

    async def approve(self, stop_id):
        if self.busy:
            return
        self.busy = True
        try:
            await self.approve_one(stop_id)
        except Exception as e:
            toast(e.message, kind="danger")
        self.busy = False

    async def approve_all(self):
        if self.busy:
            return
        self.busy = True
        self.approving_all = True
        try:
            ids = [s["id"] for s in self.stops
                   if s.get("status", "draft") == "draft"]
            for i in ids:
                await self.approve_one(i)
        except Exception as e:
            toast(e.message, kind="danger")
        self.approving_all = False
        self.busy = False

    # ---- Edit ------------------------------------------------------------
    def edit(self, stop_id):
        s = next((x for x in self.stops if x["id"] == stop_id), None)
        if s is None:
            return
        self.edit_id = stop_id
        self.edit_title = s.get("title", "")
        self.edit_text = s.get("text", "")
        self.edit_simple = s.get("simpleText", "")
        self.editing = True

    def close_edit(self):
        self.editing = False

    def set_edit_title(self, value):
        self.edit_title = value

    def set_edit_text(self, value):
        self.edit_text = value

    def set_edit_simple(self, value):
        self.edit_simple = value

    async def save_edit(self):
        if self.saving:
            return
        self.saving = True
        try:
            if not store.use_mocks:
                await http.patch(self.url("stop", self.edit_id),
                                 {"title": self.edit_title,
                                  "text": self.edit_text,
                                  "simpleText": self.edit_simple})
            for s in self.stops:
                if s["id"] == self.edit_id:
                    s["title"] = self.edit_title
                    s["text"] = self.edit_text
                    s["simpleText"] = self.edit_simple
                    s["status"] = "draft"
            self.stops = [s for s in self.stops]
            self.count()
            self.editing = False
            toast("Saved. Approve the stop again to update its formats.",
                  kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        self.saving = False

    def preview(self, stop_id):
        navigate(biz_url(f"/tours/{self.tour_id}/stops/{stop_id}"))

    def go_live(self):
        navigate(biz_url(f"/live/{self.tour_id}"))

    # ---- View ------------------------------------------------------------
    def build(self):
        return Padding(
            Column(
                self.header(),
                self.body(),
                Modal(
                    Column(
                        Input(TextInput(value=self.edit_title,
                                        on_change=self.set_edit_title),
                              label="Title"),
                        Input(TextArea(value=self.edit_text,
                                       on_change=self.set_edit_text, rows=4),
                              label="Text",
                              hint="Sign video, audio and captions use this."),
                        Input(TextArea(value=self.edit_simple,
                                       on_change=self.set_edit_simple,
                                       rows=2),
                              label="Simple text",
                              hint="Very simple words, at most 2 short "
                                   "sentences. Used for the picture guide."),
                        Row(
                            Expanded(Button("Cancel", variant="outline-gray",
                                            full_width=True,
                                            on_click=self.close_edit)),
                            Expanded(self.save_button()),
                            gap=8,
                        ),
                        gap=16,
                    ),
                    open=self.editing, on_close=self.close_edit,
                    title="Edit stop", width=640,
                ),
                gap=24,
            ),
            all=24,
        )

    def header(self):
        if self.approving_all:
            return PageHeader(self.tour_title, "Check each stop, then "
                              "approve it. Visitors only see ready stops.",
                              Button("Approving...", disabled=True,
                                     rounded=True))
        elif self.drafts > 0:
            return PageHeader(self.tour_title, "Check each stop, then "
                              "approve it. Visitors only see ready stops.",
                              Button("Approve all", icon="checks",
                                     rounded=True,
                                     on_click=self.approve_all))
        else:
            return PageHeader(self.tour_title, "Check each stop, then "
                              "approve it. Visitors only see ready stops.",
                              Button("Go live", icon="broadcast",
                                     rounded=True, on_click=self.go_live))

    def save_button(self):
        if self.saving:
            return Button("Saving...", variant="secondary-gray",
                          disabled=True, full_width=True)
        else:
            return Button("Save", variant="secondary-gray", icon="check",
                          full_width=True, on_click=self.save_edit)

    def body(self):
        if self.loading:
            return LoadingState("Loading stops...")
        elif self.error != "":
            return ErrorState(self.error,
                              Button("Try again", variant="outline-gray",
                                     icon="refresh", on_click=self.again))
        elif len(self.stops) == 0:
            return EmptyState("list-details", "No stops in this tour yet",
                              "Record or paste a talk to make stops.",
                              Button("New tour", variant="outline-gray",
                                     icon="plus", on_click=self.go_new))
        else:
            return Column(
                *[Container(
                    Row(
                        # A fixed width, so every stop's text starts at the same edge.
                        Container(Text(f"{s['position']}", variant="title"),
                                  width=32),
                        Expanded(Column(
                            Wrap(
                                Text(s.get("title", ""), variant="heading"),
                                StatusTag(s.get("status", "draft"),
                                          key=f"tag-{s['id']}"),
                                spacing=8,
                            ),
                            Text(s.get("text", "")),
                            Text(f"Simple text: {s.get('simpleText', '')}",
                                 variant="muted"),
                            Row(
                                Spinner(size=16),
                                Text("Making sign video, audio and picture "
                                     "card...", variant="muted"),
                                gap=8, align="center",
                                visible=s.get("status", "draft")
                                == "approved",
                            ),
                            Wrap(
                                Button("Edit text", variant="outline-gray",
                                       icon="pencil", rounded=True,
                                       on_click=lambda: self.edit(s["id"])),
                                Button("Approve", variant="secondary-gray",
                                       icon="check", rounded=True,
                                       visible=s.get("status", "draft")
                                       == "draft",
                                       on_click=lambda: self.approve(
                                           s["id"])),
                                Button("Preview", variant="ghost-gray",
                                       icon="eye", rounded=True,
                                       visible=s.get("status", "draft")
                                       == "ready",
                                       on_click=lambda: self.preview(
                                           s["id"])),
                                spacing=8,
                            ),
                            gap=8,
                        )),
                        gap=16, align="start",
                    ),
                    variant="card", padding=24,
                    style={"@compact": {"padding": "var(--space-md)"}},
                  ) for s in self.stops],
                gap=16,
            )

    def go_new(self):
        navigate(biz_url("/new"))
