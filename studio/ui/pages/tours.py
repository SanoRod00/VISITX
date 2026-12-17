"""The tours list: every VisitX tour in this business, with its venue, join
code and how many of its stops are ready. Each row opens the tour's stop
review. Tables are created on the Setup page, never here."""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Container, Text, Button, Select,
    Table,
    TableHeader, TableRow, TableCell, biz_url, navigate, on_table_change,
    set_title,
    Theme, set_color_scheme, set_theme, store, viewport, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader

# Table labels, as in pages/setup.py (the compiler does not read constants
# imported from another module).
VENUES = "visitx-venues"
TOURS = "visitx-tours"
STOPS = "visitx-stops"
ROW_WINDOW = 500


class ToursPage(App):
    t_venues = State("")
    t_tours = State("")
    t_stops = State("")
    tours = State([])          # [{id, ref, title, venue, code, type, stops, ready}]
    rows = State([])           # the tour rows as the server holds them
    saving = State(False)
    # A tour's optional type, for the visit app's Explore tab (docs/SPEC.md).
    type_options = State([
        {"value": "museum", "label": "Museum"},
        {"value": "park", "label": "Park or trek"},
        {"value": "city-walk", "label": "City walk"},
        {"value": "event", "label": "Event"},
        {"value": "other", "label": "Other"},
    ])
    saved_note = State("")
    full = State(False)        # a read came back full: there may be more
    loading = State(True)
    needs_setup = State(False)
    error = State("")

    async def on_mount(self):
        store.page_title = "Tours"
        set_title("Tours")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        await self.load()                  # whatever the kind, fetch again

    async def find_tables(self):
        found = await workpeg.get_tables(VENUES)
        self.t_venues = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(TOURS)
        self.t_tours = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(STOPS)
        self.t_stops = found[0]["uuid"] if len(found) > 0 else ""
        self.needs_setup = (self.t_venues == "" or self.t_tours == ""
                            or self.t_stops == "")

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                venues = await workpeg.get_rows(self.t_venues,
                                                limit=ROW_WINDOW)
                tours = await workpeg.get_rows(self.t_tours,
                                               limit=ROW_WINDOW)
                stops = await workpeg.get_rows(self.t_stops,
                                               limit=ROW_WINDOW)
                self.full = (len(tours) == ROW_WINDOW
                             or len(stops) == ROW_WINDOW)
                self.rows = tours
                self.tours = [{
                    "id": t["id"],
                    "ref": t["data"]["ref"],
                    "type": t["data"].get("type", "") or "",
                    "title": t["data"]["title"],
                    "code": t["data"]["join_code"],
                    "venue": next((v["data"]["name"] for v in venues
                                   if v["data"]["ref"]
                                   == t["data"]["venue_id"]), ""),
                    "stops": len([s for s in stops
                                  if s["data"]["tour_id"]
                                  == t["data"]["ref"]]),
                    "ready": len([s for s in stops
                                  if s["data"]["tour_id"] == t["data"]["ref"]
                                  and s["data"]["status"] == "ready"]),
                } for t in tours]
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def retry(self):
        self.loading = True
        await self.load()

    async def set_type(self, row_id, value):
        """Save a tour's type. data is replaced whole, so copy every column
        and change only type. Phones see it after the next Publish."""
        if self.saving or self.t_tours == "":
            return
        row = next((r for r in self.rows if r["id"] == row_id), None)
        if row is None:
            return
        self.saving = True
        data = {}
        for key in row["data"]:
            data[key] = row["data"][key]
        data["type"] = value
        try:
            await workpeg.update_row(self.t_tours, row_id, {"data": data})
            self.saved_note = ("Type saved. Publish the tour again so "
                               "phones see it.")
        except Exception as e:
            self.error = e.message
        self.saving = False
        await self.load()

    def open_setup(self):
        navigate(biz_url("/setup"))

    def open_new(self):
        navigate(biz_url("/new"))

    def open_stops(self, ref):
        navigate(biz_url(f"/tours/{ref}/stops"))

    def build(self):
        return Padding(
            Column(
                PageHeader("Tours",
                           "Open a tour to review and approve its stops.",
                           Button("New tour", icon="plus",
                                  on_click=self.open_new,
                                  visible=len(self.tours) > 0
                                  and not self.loading
                                  and self.error == ""
                                  and not self.needs_setup)),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading tours...")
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
        elif len(self.tours) == 0:
            return EmptyState(
                "map-2", "No tours yet",
                "Make one from your talk, or load the demo tours on the "
                "Setup page.",
                Button("New tour", icon="plus", on_click=self.open_new),
            )
        elif viewport.compact:
            # Five columns crush on a phone: one card per tour, with its
            # action on its own line.
            return Column(
                *[Container(
                    Column(
                        Text(t["title"], variant="heading"),
                        Text(t["venue"], variant="muted"),
                        Row(
                            Text(t["code"], variant="code"),
                            Text(f"{t['ready']} of {t['stops']} stops ready",
                                 variant="muted"),
                            gap=16, align="center",
                        ),
                        Select(options=self.type_options, value=t["type"],
                               placeholder="Not set (Other)", label="Type",
                               on_change=lambda v: self.set_type(t["id"], v)),
                        Row(
                            Button("Review stops", variant="outline-gray",
                                   icon="chevron-right",
                                   icon_position="right",
                                   on_click=lambda: self.open_stops(
                                       t["ref"])),
                        ),
                        gap=8,
                    ),
                    variant="card", padding=16,
                ) for t in self.tours],
                self.footer(),
                gap=16,
            )
        else:
            return Table(
                TableHeader(
                    TableCell(title="Tour"),
                    TableCell(title="Venue"),
                    TableCell(title="Join code"),
                    TableCell(title="Type"),
                    TableCell(title="Stops ready"),
                    TableCell(title=""),
                ),
                *[TableRow(
                    TableCell(Text(t["title"], weight="medium")),
                    TableCell(Text(t["venue"], variant="muted")),
                    TableCell(Text(t["code"], variant="code")),
                    TableCell(Select(options=self.type_options, value=t["type"],
                                     placeholder="Not set (Other)",
                                     on_change=lambda v: self.set_type(
                                         t["id"], v))),
                    TableCell(Text(f"{t['ready']} of {t['stops']}")),
                    TableCell(
                        Button("Review stops", variant="outline-gray",
                               size="sm", icon="chevron-right",
                               icon_position="right",
                               on_click=lambda: self.open_stops(t["ref"])),
                        align="end",
                    ),
                ) for t in self.tours],
                footer=self.footer(),
            )

    def footer(self):
        if self.saved_note != "":
            return Text(self.saved_note, variant="caption")
        elif self.full:
            return Row(
                Text(f"Showing the first {len(self.tours)} tours; some "
                     "counts may be incomplete.", variant="caption"),
                align="center",
            )
        else:
            return Text(f"{len(self.tours)} tours", variant="caption")
