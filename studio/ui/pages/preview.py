"""S4 Stop preview. Artboard: docs/design/StudioPreview.dc.html.

Every format of one stop in one place: sign video, audio, picture guide
with its steps, text, and the exhibit marker with a Print action.

API: GET tour_stops (the stop is found in it), POST sign_upload (multipart
field "video"), GET marker image (Sano's, opened to print). Media URLs
that start with "/" are served by the cloud, so they get api_base.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Container, Expanded, Text, Icon,
    Image, Video, Audio, Button, Badge, FileUpload, Theme, biz_url, http,
    navigate, open_url, route, set_color_scheme, set_theme, set_title, store,
    toast,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader


class PreviewPage(App):
    tour_id = State("")
    stop_id = State("")
    stop = State(None)
    sign_url = State("")
    audio_url = State("")
    picture_url = State("")
    steps = State([])
    loading = State(True)
    error = State("")
    uploading = State(False)

    def url(self, name, id):
        # Real paths wrap the id: prefix + id + suffix. A mock with an empty
        # suffix is one fixed file, so the id is left out of it.
        if store.use_mocks:
            p = store.mocks[name]
            return p[0] if p[1] == "" else f"{p[0]}{id}{p[1]}"
        p = store.paths[name]
        return f"{store.api_base}{p[0]}{id}{p[1]}"

    def media(self, u):
        if u == "" or u[:4] == "http" or store.use_mocks:
            return u
        return f"{store.api_base}{u}"

    async def on_mount(self):
        self.tour_id = route.tour_id
        self.stop_id = route.stop_id
        store.page_title = "Stop preview"
        set_title("Stop preview")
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
            s = next((x for x in data["stops"] if x["id"] == self.stop_id),
                     None)
            self.stop = s
            if s is not None:
                m = s.get("media", {})
                self.sign_url = self.media(m.get("sign", {}).get("url", ""))
                self.audio_url = self.media(
                    m.get("audio", {}).get("url", ""))
                self.picture_url = self.media(
                    m.get("picture", {}).get("url", ""))
                self.steps = m.get("picture", {}).get("steps", [])
        except Exception as e:
            self.error = e.message
        self.loading = False

    def again(self):
        self.load()

    def back(self):
        navigate(biz_url(f"/tours/{self.tour_id}"))

    async def upload_sign(self, files):
        if self.uploading or len(files) == 0:
            return
        self.uploading = True
        try:
            if store.use_mocks:
                toast("Mock mode: the video is not sent.", kind="info")
            else:
                await http.post_file(self.url("sign_upload", self.stop_id),
                                     files[0], field="video")
                toast("Sign video uploaded", kind="success")
                await self.load()
        except Exception as e:
            toast(e.message, kind="danger")
        self.uploading = False

    def print_marker(self):
        if store.use_mocks:
            toast("Markers come from the cloud. Turn off mocks to print.",
                  kind="info")
            return
        open_url(self.url("marker", f"{self.stop.get('markerId', '')}"))

    # ---- View ------------------------------------------------------------
    def build(self):
        return Padding(self.body(), all=24)

    def body(self):
        if self.loading:
            return LoadingState("Loading the stop...")
        elif self.error != "":
            return ErrorState(self.error,
                              Button("Try again", variant="outline-gray",
                                     icon="refresh", on_click=self.again))
        elif self.stop is None:
            return EmptyState("search", "This stop was not found",
                              "It may have been removed from the tour.",
                              Button("Back to stops", variant="outline-gray",
                                     icon="arrow-left", on_click=self.back))
        else:
            return Column(
                PageHeader(f"Stop {self.stop['position']}, "
                           f"{self.stop['title']}",
                           "Check every format of this stop in one place.",
                           Button("Back to stops", variant="ghost-gray",
                                  icon="arrow-left", rounded=True,
                                  on_click=self.back)),
                Wrap(
                    Container(
                        Column(
                            Row(Icon("hand-stop", size=20),
                                Text("Sign language", variant="heading"),
                                gap=8, align="center"),
                            Text("Shown with captions underneath.",
                                 variant="muted"),
                            Video(self.sign_url, controls=True, radius=12,
                                  width="100%",
                                  visible=self.sign_url != ""),
                            Text("No sign video yet.", variant="muted",
                                 visible=self.sign_url == ""),
                            FileUpload(
                                Button("Upload sign video",
                                       variant="outline-gray",
                                       icon="upload", rounded=True),
                                accept="video/*", max_size=200,
                                on_select=self.upload_sign,
                                visible=not self.uploading,
                            ),
                            Button("Uploading...", variant="outline-gray",
                                   disabled=True, rounded=True,
                                   visible=self.uploading),
                            gap=8,
                        ),
                        variant="card", padding=24,
                        width=420,
                        style={"@compact": {"padding": "var(--space-md)",
                                            "width": "100%"}},
                    ),
                    Container(
                        Column(
                            Row(Icon("volume", size=20),
                                Text("Audio", variant="heading"),
                                gap=8, align="center"),
                            Audio(self.audio_url,
                                  visible=self.audio_url != ""),
                            Text("No audio yet.", variant="muted",
                                 visible=self.audio_url == ""),
                            gap=8,
                        ),
                        variant="card", padding=24,
                        width=420,
                        style={"@compact": {"padding": "var(--space-md)",
                                            "width": "100%"}},
                    ),
                    Container(
                        Column(
                            Row(Icon("photo", size=20),
                                Text("Picture guide", variant="heading"),
                                gap=8, align="center"),
                            Image(self.picture_url,
                                  alt=f"Picture card for {self.stop['title']}",
                                  width="100%", radius=12, fit="contain",
                                  visible=self.picture_url != ""),
                            *[Row(Badge(f"{i + 1}"), Text(self.steps[i]),
                                  gap=8, align="center")
                              for i in range(len(self.steps))],
                            gap=8,
                        ),
                        variant="card", padding=24,
                        width=420,
                        style={"@compact": {"padding": "var(--space-md)",
                                            "width": "100%"}},
                    ),
                    Container(
                        Column(
                            Row(Icon("align-left", size=20),
                                Text("Text", variant="heading"),
                                gap=8, align="center"),
                            Text(self.stop.get("text", "")),
                            Text(f"Simple text: "
                                 f"{self.stop.get('simpleText', '')}",
                                 variant="muted"),
                            gap=8,
                        ),
                        variant="card", padding=24,
                        width=420,
                        style={"@compact": {"padding": "var(--space-md)",
                                            "width": "100%"}},
                    ),
                    Container(
                        Row(
                            Icon("qrcode", size=24),
                            Expanded(Column(
                                Text(f"Marker {self.stop.get('markerId', '')}",
                                     variant="heading"),
                                Text("For blind visitors to find it.",
                                     variant="muted"),
                                gap=4,
                            )),
                            Button("Print", variant="outline-gray",
                                   icon="printer", rounded=True,
                                   on_click=self.print_marker),
                            align="center", gap=16,
                        ),
                        variant="card", padding=24,
                        width=420,
                        style={"@compact": {"padding": "var(--space-md)",
                                            "width": "100%"}},
                    ),
                    spacing=16,
                ),
                gap=24,
            )
