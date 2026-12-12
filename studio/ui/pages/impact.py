"""S6 Impact. Artboard: docs/design/StudioImpact.dc.html.

Counters (stops ready, formats per stop, visitors, replies) and a bar
chart of visitors by format. Canvas is the one place raw colours are
normal, so the bars use the design's format colours.

API: GET impact (venue store.venue_id) -> { stopsReady, formatsPerStop,
visitorsByFormat: { sign, audio, picture, captions, text? }, replies }
"""
from workpeg.ui import (
    App, State, Padding, Column, Wrap, Container, Text, Button, Canvas, Rect,
    CanvasText, Theme, http, set_color_scheme, set_theme, set_title, store,
)

from components import ErrorState, LoadingState, PageHeader, StatCard


class ImpactPage(App):
    stops_ready = State(0)
    formats_per_stop = State(0)
    visitors = State(0)
    replies = State(0)
    bars = State([])
    loading = State(True)
    error = State("")

    def url(self, name, id):
        # Real paths wrap the id: prefix + id + suffix. A mock with an empty
        # suffix is one fixed file, so the id is left out of it.
        if store.use_mocks:
            p = store.mocks[name]
            return p[0] if p[1] == "" else f"{p[0]}{id}{p[1]}"
        p = store.paths[name]
        return f"{store.api_base}{p[0]}{id}{p[1]}"

    async def on_mount(self):
        store.page_title = "Impact"
        set_title("Impact")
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
            d = await http.get(self.url("impact", store.venue_id))
            v = d.get("visitorsByFormat", {})
            self.stops_ready = d.get("stopsReady", 0)
            self.formats_per_stop = d.get("formatsPerStop", 0)
            self.replies = d.get("replies", 0)
            rows = [
                {"label": "Sign language", "n": v.get("sign", 0),
                 "color": "#5B21B6"},
                {"label": "Audio", "n": v.get("audio", 0),
                 "color": "#1D4ED8"},
                {"label": "Picture guide", "n": v.get("picture", 0),
                 "color": "#1F6B43"},
                {"label": "Large captions", "n": v.get("captions", 0),
                 "color": "#9A4A06"},
                {"label": "Text", "n": v.get("text", 0),
                 "color": "#334155"},
            ]
            total = 0
            top = 1
            for r in rows:
                total += r["n"]
                if r["n"] > top:
                    top = r["n"]
            self.visitors = total
            # Bar widths precomputed here: build() cannot compute.
            self.bars = [
                {"label": rows[i]["label"], "n": rows[i]["n"],
                 "color": rows[i]["color"], "y": 8 + i * 44,
                 "w": 4 + int(rows[i]["n"] * 420 / top)}
                for i in range(len(rows))
            ]
        except Exception as e:
            self.error = e.message
        self.loading = False

    def again(self):
        self.load()

    def build(self):
        return Padding(
            Column(
                PageHeader("Impact", "What your venue made accessible, "
                           "from today's tours.",
                           Button("Refresh", variant="outline-gray",
                                  icon="refresh", rounded=True,
                                  on_click=self.again)),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading impact...")
        elif self.error != "":
            return ErrorState(self.error,
                              Button("Try again", variant="outline-gray",
                                     icon="refresh", on_click=self.again))
        else:
            return Column(
                Wrap(
                    StatCard("Stops ready", f"{self.stops_ready}",
                             "ready for every visitor", key="stops"),
                    StatCard("Formats per stop", f"{self.formats_per_stop}",
                             "sign, audio, picture, text", key="formats"),
                    StatCard("Visitors", f"{self.visitors}",
                             "across all formats", key="visitors"),
                    StatCard("Replies", f"{self.replies}",
                             "sent to guides", key="replies"),
                    spacing=16,
                ),
                Container(
                    Column(
                        Text("Visitors by format", variant="heading"),
                        Canvas(
                            *[CanvasText(f"{b['label']}  {b['n']}",
                                         x=0, y=b["y"] + 14,
                                         fill="#3E4943",
                                         font="600 14px Inter, sans-serif")
                              for b in self.bars],
                            *[Rect(x=0, y=b["y"] + 20, w=b["w"], h=14,
                                   radius=7, fill=b["color"])
                              for b in self.bars],
                            width=440, height=230,
                        ),
                        gap=16,
                    ),
                    variant="card", padding=24,
                    style={"@compact": {"padding": "var(--space-md)"}},
                ),
                gap=24,
            )
