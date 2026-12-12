"""S1 Tours list (first cut). Artboard: docs/design/StudioTours.dc.html.

GET tours -> { tours: [{ id, title, venue, joinCode, stopCount, readyCount }] }
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Container, Expanded, Text, Icon, Button,
    Theme, biz_url, http, navigate, set_color_scheme, set_theme, set_title,
    store, viewport,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader


class HomePage(App):
    tours = State([])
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
        store.page_title = "Tours"
        set_title("Tours")
        # Back from the live page: restore the light Studio palette.
        set_color_scheme("light")
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", fg="#16211C",
                            muted="#3E4943", page="#F4F7F3", surface="#FFFFFF",
                            border="#E3E8E2", radius="12px", font="Inter, sans-serif"))
        await self.load()

    async def load(self):
        self.loading = True
        self.error = ""
        try:
            data = await http.get(self.url("tours", ""))
            self.tours = data["tours"]
        except Exception as e:
            self.error = e.message
        self.loading = False

    def again(self):
        self.load()

    def go_new(self):
        navigate(biz_url("/new"))

    def open_tour(self, tour_id):
        navigate(biz_url(f"/tours/{tour_id}"))

    def go_live(self, tour_id):
        navigate(biz_url(f"/live/{tour_id}"))

    def build(self):
        return Padding(
            Column(
                PageHeader("Tours", "Your tours, their stops and how many "
                           "are ready for visitors.",
                           Button("New tour", icon="plus", rounded=True,
                                  on_click=self.go_new)),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading tours...")
        elif self.error != "":
            return ErrorState(self.error,
                              Button("Try again", variant="outline-gray",
                                     icon="refresh", on_click=self.again))
        elif len(self.tours) == 0:
            return EmptyState("route", "No tours yet",
                              "Record or paste a talk to make your first tour.",
                              Button("New tour", variant="outline-gray",
                                     icon="plus", rounded=True,
                                     on_click=self.go_new))
        else:
            return Column(
                *[Container(self.tour_row(t), variant="card", padding=24,
                            style={"@compact": {"padding": "var(--space-md)"}})
                  for t in self.tours],
                gap=16,
            )

    def tour_about(self, t):
        return Row(
            Icon("route", size=24),
            Expanded(Column(
                Text(t["title"], weight="semibold"),
                Text(f"{t['stopCount']} stops, "
                     f"{t['readyCount']} ready, "
                     f"join code {t['joinCode']}",
                     variant="muted"),
                gap=4,
            )),
            align="center", gap=16,
        )

    def tour_row(self, t):
        if viewport.compact:
            # On a phone the actions get their own line under the tour.
            return Column(
                self.tour_about(t),
                Row(
                    Button("Open", variant="outline-gray",
                           icon="list-details", rounded=True,
                           on_click=lambda: self.open_tour(t["id"])),
                    Button("Go live", variant="ghost-gray",
                           icon="broadcast", rounded=True,
                           on_click=lambda: self.go_live(t["id"])),
                    gap=8,
                ),
                gap=16,
            )
        return Row(
            Expanded(self.tour_about(t)),
            Button("Open", variant="outline-gray",
                   icon="list-details", rounded=True,
                   on_click=lambda: self.open_tour(t["id"])),
            Button("Go live", variant="ghost-gray",
                   icon="broadcast", rounded=True,
                   on_click=lambda: self.go_live(t["id"])),
            align="center", gap=16,
        )
