"""S2 Create content. Artboard: docs/design/StudioCreate.dc.html.

Tour title, then "Record your talk" (the SDK's MediaRecorder) or "Paste
text", then "Create stops", which shows progress while the talk is split.

API: POST create_tour { title } -> { id }, then POST split with the audio
file (multipart field "audio", plus "title") or { text } -> draft stops.
Then the stops review opens. In mock mode both calls read mock files.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Container, ConstrainedBox, Expanded,
    Text, Icon, Button, Audio, Input, TextInput, TextArea, Progress, Theme,
    biz_url, http, navigate, set_color_scheme, set_theme, set_title, store,
    toast,
)
from workpeg.ui.rtc import MediaRecorder, media_devices

from components import PageHeader


class CreatePage(App):
    title = State("")
    text = State("")
    title_error = State("")
    recorder = State(None)
    recording = State(False)
    seconds = State(0)
    clip = State(None)
    clip_url = State("")
    creating = State(False)
    step = State("")

    def url(self, name, id):
        # Real paths wrap the id: prefix + id + suffix. A mock with an empty
        # suffix is one fixed file, so the id is left out of it.
        if store.use_mocks:
            p = store.mocks[name]
            return p[0] if p[1] == "" else f"{p[0]}{id}{p[1]}"
        p = store.paths[name]
        return f"{store.api_base}{p[0]}{id}{p[1]}"

    def on_mount(self):
        store.page_title = "New tour"
        set_title("New tour")
        set_color_scheme("light")
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20",
                        fg="#16211C", muted="#3E4943", page="#F4F7F3",
                        surface="#FFFFFF", border="#E3E8E2", radius="12px",
                        font="Inter, sans-serif"))

    def set_title_value(self, value):
        self.title = value
        self.title_error = ""

    def set_text(self, value):
        self.text = value

    # ---- Recording -------------------------------------------------------
    async def record(self):
        if self.recording:
            return
        try:
            stream = await media_devices.get_user_media({"audio": True})
            rec = MediaRecorder(stream, max_seconds=600)
            rec.add_event_listener("dataavailable", self.on_data)
            rec.add_event_listener("stop", self.on_stop)
            rec.start()
            self.recorder = rec
            self.clip = None
            self.clip_url = ""
            self.seconds = 0
            self.recording = True
        except Exception as e:
            toast(f"The microphone did not start: {e.message}",
                  kind="danger")

    def stop(self):
        if self.recording and self.recorder is not None:
            self.recorder.stop()

    def on_data(self, event):
        self.seconds = event["seconds"]

    def on_stop(self, event):
        self.recording = False
        self.clip = event["file"]
        self.clip_url = (event["file"]["url"]
                         if event["file"] is not None else "")
        self.seconds = event["seconds"]

    def clear_clip(self):
        self.clip = None
        self.clip_url = ""
        self.seconds = 0

    # ---- Create ----------------------------------------------------------
    async def create(self):
        if self.creating:
            return
        name = self.title.strip()
        if name == "":
            self.title_error = "Give the tour a title."
            return
        if self.clip is None and self.text.strip() == "":
            toast("Record your talk or paste text first.", kind="warning")
            return
        self.creating = True
        try:
            self.step = "Creating the tour..."
            if store.use_mocks:
                tour = await http.get(self.url("create_tour", ""))
            else:
                tour = await http.post(self.url("create_tour", ""),
                                       {"title": name})
            self.step = "Splitting your talk into stops..."
            if store.use_mocks:
                await http.get(self.url("split", tour["id"]))
            elif self.clip is not None:
                await http.post_file(self.url("split", tour["id"]),
                                     self.clip, field="audio",
                                     fields={"title": name})
            else:
                await http.post(self.url("split", tour["id"]),
                                {"text": self.text.strip()})
            toast("Draft stops are ready to check", kind="success")
            navigate(biz_url(f"/tours/{tour['id']}"))
        except Exception as e:
            toast(e.message, kind="danger")
        self.creating = False
        self.step = ""

    # ---- View ------------------------------------------------------------
    def build(self):
        return Padding(
            ConstrainedBox(
                Column(
                    PageHeader("New tour", "Talk the way you always do. "
                               "VisitX turns it into stops for every "
                               "visitor.", self.create_button()),
                    Input(TextInput(value=self.title,
                                    on_change=self.set_title_value,
                                    placeholder="Gorilla trek briefing"),
                          label="Tour title", message=self.title_error),
                    Container(
                        Column(
                            Row(
                                Icon("microphone", size=24),
                                Expanded(Column(
                                    Text("Record your talk",
                                         variant="heading"),
                                    Text("Give your normal briefing into "
                                         "the microphone.", variant="muted"),
                                    gap=4,
                                )),
                                self.record_button(),
                                align="center", gap=16,
                            ),
                            Text(f"{self.seconds} seconds recorded...",
                                 tone="danger", weight="semibold",
                                 visible=self.recording),
                            Row(
                                Expanded(Audio(self.clip_url)),
                                Button("", icon="trash",
                                       aria_label="Delete the recording",
                                       variant="ghost-gray",
                                       on_click=self.clear_clip),
                                align="center", gap=8,
                                visible=self.clip_url != "",
                            ),
                            gap=16,
                        ),
                        variant="card", padding=24,
                        style={"@compact": {"padding": "var(--space-md)"}},
                    ),
                    Container(
                        Column(
                            Row(
                                Icon("file-text", size=24),
                                Expanded(Column(
                                    Text("Paste text", variant="heading"),
                                    Text("Your script, brochure or audio "
                                         "guide text.", variant="muted"),
                                    gap=4,
                                )),
                                align="center", gap=16,
                            ),
                            Input(TextArea(value=self.text,
                                           on_change=self.set_text, rows=8),
                                  label="Text of your talk"),
                            gap=16,
                        ),
                        variant="card", padding=24,
                        style={"@compact": {"padding": "var(--space-md)"}},
                    ),
                    Column(
                        Progress(),
                        Text(self.step, variant="muted"),
                        gap=8, visible=self.creating,
                    ),
                    gap=24,
                ),
                max_width=720,
            ),
            all=24,
        )

    def create_button(self):
        if self.creating:
            return Button("Creating...", disabled=True, rounded=True)
        else:
            return Button("Create stops", icon="sparkles", rounded=True,
                          on_click=self.create)

    def record_button(self):
        if self.recording:
            return Button("Stop", variant="outline-gray",
                          icon="player-stop", rounded=True,
                          on_click=self.stop)
        else:
            return Button("Record", variant="outline-gray",
                          icon="microphone", rounded=True,
                          on_click=self.record)
