"""VisitX data layer set-up and demo seed.

This is the seed step, not a product screen. One button, pressed by a
person (AGENTS.md section 4: never create a table on page load):

1. finds the seven VisitX tables in this business, by label;
2. creates the ones that are missing, with their columns;
3. loads the demo tour from docs/demo/demo-tour.json (Kigali Heritage
   Museum, "Museum highlights", join code DEMO1, 4 stops, all draft).

Running it twice is safe: it skips tables that exist and does not add the
venue, the tour or its stops a second time.

The stop texts below are copied from docs/demo/demo-tour.json, because a
peg cannot read files outside its own folder. Keep the two in step.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Container, Expanded, Text, Button, Tag,
    on_table_change, set_title, store, toast, workpeg,
)

from components import ErrorState, LoadingState, PageHeader

# Each table's own label: its `namespace` (found with get_tables(LABEL)) and
# its `alias`. Not the peg namespace (`visitx`, in workpeg.json). The compiler
# does not read constants imported from another module, so every page that
# finds a VisitX table repeats its label. The labels are listed in
# studio/DATA.md; change them there and in every page together.
VENUES = "visitx-venues"
TOURS = "visitx-tours"
STOPS = "visitx-stops"
MEDIA = "visitx-media"
SESSIONS = "visitx-sessions"
REPLIES = "visitx-replies"
STAT_EVENTS = "visitx-stat-events"

# Owner everything, staff read and write, guests nothing.
PERMISSION = "760"

# The demo tour from docs/demo/demo-tour.json.
DEMO_VENUE_REF = "kigali-heritage-museum"
DEMO_TOUR_REF = "museum-highlights"
DEMO_JOIN_CODE = "DEMO1"

# How many rows one read takes. Far above the demo's needs.
ROW_WINDOW = 500


class SetupPage(App):
    # Per page: a table uuid belongs to ONE business (AGENTS.md section 8).
    t_venues = State("")
    t_tours = State("")
    t_stops = State("")
    t_media = State("")
    t_sessions = State("")
    t_replies = State("")
    t_stat_events = State("")
    missing = State([])        # labels of the tables not found here
    replies_need_ref = State(False)  # visitx-replies made before its ref column
    demo_loaded = State(False)
    demo_venues = State(0)     # rows with the demo venue ref (1 when right)
    demo_tours = State(0)      # tours with join code DEMO1 (1 when right)
    demo_stops = State(0)      # stops of the demo tour (4 when right)
    demo_drafts = State(0)     # of those, how many are draft
    demo_refs = State(0)       # how many of the 4 expected stop refs exist
    seed_error = State("")     # the last set-up failure, shown on the page
    step = State("")           # what set-up was doing, for seed_error
    loading = State(True)
    error = State("")
    working = State(False)

    async def on_mount(self):
        store.page_title = "Data setup"
        set_title("Data setup")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        # Set-up's own writes come back as events. Reloading in the middle
        # of set-up would overwrite the table uuids it is writing to with a
        # stale lookup, so set-up reloads once itself when it ends.
        if self.working:
            return
        await self.load()

    # ---- find -------------------------------------------------------------

    async def find_tables(self):
        found = await workpeg.get_tables(VENUES)
        self.t_venues = found[0]["uuid"] if len(found) > 0 else ""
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
        self.replies_need_ref = False
        if self.t_replies != "":
            got = await workpeg.get_table(self.t_replies)
            columns = got.get("columns", [])
            self.replies_need_ref = not any(
                c.get("id", "") == "ref" for c in (columns or []))
        found = await workpeg.get_tables(STAT_EVENTS)
        self.t_stat_events = found[0]["uuid"] if len(found) > 0 else ""
        pairs = [
            [VENUES, self.t_venues], [TOURS, self.t_tours],
            [STOPS, self.t_stops], [MEDIA, self.t_media],
            [SESSIONS, self.t_sessions], [REPLIES, self.t_replies],
            [STAT_EVENTS, self.t_stat_events],
        ]
        self.missing = [p[0] for p in pairs if p[1] == ""]

    async def find_demo(self):
        self.demo_loaded = False
        self.demo_venues = 0
        self.demo_tours = 0
        self.demo_stops = 0
        self.demo_drafts = 0
        self.demo_refs = 0
        if self.t_venues != "":
            venues = await workpeg.get_rows(self.t_venues, limit=ROW_WINDOW)
            self.demo_venues = len([
                v for v in venues
                if v["data"].get("ref", "") == DEMO_VENUE_REF])
        if self.t_tours != "":
            tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
            self.demo_tours = len([
                t for t in tours
                if t["data"].get("join_code", "") == DEMO_JOIN_CODE])
        if self.t_stops != "":
            stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
            # tour_id holds the tour's ref ("museum-highlights"), never
            # Workpeg's numeric row id.
            mine = [s for s in stops
                    if s["data"].get("tour_id", "") == DEMO_TOUR_REF]
            refs = [s["data"].get("ref", "") for s in mine]
            self.demo_stops = len(mine)
            self.demo_drafts = len([
                s for s in mine if s["data"].get("status", "") == "draft"])
            self.demo_refs = len([
                r for r in ["museum-highlights-1", "museum-highlights-2",
                            "museum-highlights-3", "museum-highlights-4"]
                if r in refs])
        # Loaded only when the venue, the tour AND all 4 stops exist.
        self.demo_loaded = (self.demo_venues > 0 and self.demo_tours > 0
                            and self.demo_refs == 4)

    async def load(self):
        try:
            await self.find_tables()
            await self.find_demo()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def retry(self):
        self.loading = True
        await self.load()

    # ---- create: one method per table, columns as in studio/DATA.md --------

    async def create_venues(self):
        made = await workpeg.create_table({
            "name": "VisitX venues",
            "namespace": VENUES,
            "alias": VENUES,
            "permission": PERMISSION,
            "columns": [
                {"id": "ref", "name": "VisitX id", "type": "text",
                 "position": 1000, "required": True,
                 "description": "Stable id shared with the cloud (venues.id)."},
                {"id": "name", "name": "Name", "type": "text",
                 "position": 2000, "required": True},
            ],
        })
        self.t_venues = made["uuid"]

    async def create_tours(self):
        made = await workpeg.create_table({
            "name": "VisitX tours",
            "namespace": TOURS,
            "alias": TOURS,
            "permission": PERMISSION,
            "columns": [
                {"id": "ref", "name": "VisitX id", "type": "text",
                 "position": 1000, "required": True,
                 "description": "Stable id shared with the cloud (tours.id)."},
                {"id": "venue_id", "name": "Venue", "type": "text",
                 "position": 2000, "required": True,
                 "description": "The ref of a row in VisitX venues."},
                {"id": "title", "name": "Title", "type": "text",
                 "position": 3000, "required": True},
                {"id": "join_code", "name": "Join code", "type": "text",
                 "position": 4000, "required": True,
                 "description": "Short code visitors type. Unique per business."},
                {"id": "sign_language", "name": "Sign language",
                 "type": "text", "position": 5000,
                 "description": "Sign language code, asl by default."},
            ],
        })
        self.t_tours = made["uuid"]

    async def create_stops(self):
        made = await workpeg.create_table({
            "name": "VisitX stops",
            "namespace": STOPS,
            "alias": STOPS,
            "permission": PERMISSION,
            "columns": [
                {"id": "ref", "name": "VisitX id", "type": "text",
                 "position": 1000, "required": True,
                 "description": "Stable id shared with the cloud (stops.id)."},
                {"id": "tour_id", "name": "Tour", "type": "text",
                 "position": 2000, "required": True,
                 "description": "The ref of a row in VisitX tours."},
                {"id": "position", "name": "Position", "type": "number",
                 "position": 3000, "required": True,
                 "options": {"min": 1, "decimal_places": 0}},
                {"id": "title", "name": "Title", "type": "text",
                 "position": 4000, "required": True},
                {"id": "text", "name": "Guide text", "type": "text",
                 "position": 5000, "required": True,
                 "description": "What the guide says. Also what is signed."},
                {"id": "simple_text", "name": "Simple text", "type": "text",
                 "position": 6000},
                {"id": "marker_id", "name": "Marker", "type": "number",
                 "position": 7000,
                 "options": {"min": 0, "decimal_places": 0},
                 "description": "AprilTag tag36h11 id printed at the exhibit."},
                {"id": "status", "name": "Status", "type": "mutable_select",
                 "position": 8000, "required": True,
                 "options": {"choices": [
                     {"ref": "draft", "tag": "Draft"},
                     {"ref": "approved", "tag": "Approved"},
                     {"ref": "ready", "tag": "Ready"},
                 ]}},
                {"id": "picture_steps", "name": "Picture steps",
                 "type": "many_to_many", "position": 9000,
                 "metadata": {"datatype": "text"},
                 "description": "Three short steps for the picture guide."},
                {"id": "audio_description", "name": "Audio description",
                 "type": "text", "position": 10000,
                 "description": "Richer description for blind visitors."},
            ],
        })
        self.t_stops = made["uuid"]

    async def create_media(self):
        made = await workpeg.create_table({
            "name": "VisitX media",
            "namespace": MEDIA,
            "alias": MEDIA,
            "permission": PERMISSION,
            "columns": [
                {"id": "ref", "name": "VisitX id", "type": "text",
                 "position": 1000, "required": True},
                {"id": "stop_id", "name": "Stop", "type": "text",
                 "position": 2000, "required": True,
                 "description": "The ref of a row in VisitX stops."},
                {"id": "format", "name": "Format", "type": "mutable_select",
                 "position": 3000, "required": True,
                 "options": {"choices": [
                     {"ref": "sign", "tag": "Sign video"},
                     {"ref": "audio", "tag": "Audio"},
                     {"ref": "picture", "tag": "Picture guide"},
                     {"ref": "captions", "tag": "Captions"},
                     {"ref": "text", "tag": "Text"},
                 ]}},
                {"id": "url", "name": "URL", "type": "text",
                 "position": 4000, "required": True},
                {"id": "cache_hash", "name": "Cache hash", "type": "text",
                 "position": 5000, "required": True,
                 "description": "sha256(format + language + voice/avatar + text)."},
                {"id": "bytes", "name": "Bytes", "type": "number",
                 "position": 6000,
                 "options": {"min": 0, "decimal_places": 0}},
                {"id": "created_at", "name": "Generated at",
                 "type": "datetime", "position": 7000,
                 "metadata": {"type": "datetime"}},
            ],
        })
        self.t_media = made["uuid"]

    async def create_sessions(self):
        made = await workpeg.create_table({
            "name": "VisitX sessions",
            "namespace": SESSIONS,
            "alias": SESSIONS,
            "permission": PERMISSION,
            "columns": [
                {"id": "ref", "name": "VisitX id", "type": "text",
                 "position": 1000, "required": True,
                 "description": "The cloud session id."},
                {"id": "tour_id", "name": "Tour", "type": "text",
                 "position": 2000, "required": True},
                {"id": "guide_token", "name": "Guide token", "type": "text",
                 "position": 3000, "required": True,
                 "description": "Never the raw token: pending, or sha256:<hex>."},
                {"id": "current_position", "name": "Current stop",
                 "type": "number", "position": 4000,
                 "options": {"min": 1, "decimal_places": 0}},
                {"id": "status", "name": "Status", "type": "mutable_select",
                 "position": 5000, "required": True,
                 "options": {"choices": [
                     {"ref": "live", "tag": "Live"},
                     {"ref": "ended", "tag": "Ended"},
                 ]}},
                {"id": "started_at", "name": "Started at",
                 "type": "datetime", "position": 6000,
                 "metadata": {"type": "datetime"}},
            ],
        })
        self.t_sessions = made["uuid"]

    async def create_replies(self):
        made = await workpeg.create_table({
            "name": "VisitX replies",
            "namespace": REPLIES,
            "alias": REPLIES,
            "permission": PERMISSION,
            "columns": [
                {"id": "ref", "name": "VisitX id", "type": "text",
                 "position": 500,
                 "description": "The cloud's reply id. The collector "
                                "skips ids already written."},
                {"id": "session_id", "name": "Session", "type": "text",
                 "position": 1000, "required": True},
                {"id": "visitor_id", "name": "Visitor", "type": "text",
                 "position": 2000, "required": True,
                 "description": "Anonymous id from the visitor's phone."},
                {"id": "card_id", "name": "Card", "type": "text",
                 "position": 3000,
                 "description": "An id from docs/demo/reply-cards.json."},
                {"id": "text", "name": "Text", "type": "text",
                 "position": 4000,
                 "description": "Free text, when no card was used."},
                {"id": "created_at", "name": "Sent at", "type": "datetime",
                 "position": 5000, "metadata": {"type": "datetime"}},
            ],
        })
        self.t_replies = made["uuid"]

    async def add_reply_ref(self):
        """Give a visitx-replies table made before the ref column that
        column, once. Additive only: every other column is sent back as
        the server holds it, so nothing in the table changes. (The same
        approach as Formnow's ensure_link_column; Formnow is MIT licensed,
        Copyright (c) 2026 Workpeg.) Not required: older rows have no ref."""
        got = await workpeg.get_table(self.t_replies)
        columns = got.get("columns", [])
        if columns is None:
            columns = []
        if any(c.get("id", "") == "ref" for c in columns):
            self.replies_need_ref = False
            return
        await workpeg.update_table(self.t_replies, {"columns": columns + [{
            "id": "ref", "name": "VisitX id", "type": "text",
            "position": 500,
            "description": "The cloud's reply id. The collector skips ids "
                           "already written."}]})
        self.replies_need_ref = False

    async def create_stat_events(self):
        made = await workpeg.create_table({
            "name": "VisitX stat events",
            "namespace": STAT_EVENTS,
            "alias": STAT_EVENTS,
            "permission": PERMISSION,
            "columns": [
                {"id": "type", "name": "Type", "type": "text",
                 "position": 1000, "required": True},
                {"id": "venue_id", "name": "Venue", "type": "text",
                 "position": 2000},
                {"id": "tour_id", "name": "Tour", "type": "text",
                 "position": 3000},
                {"id": "format", "name": "Format", "type": "text",
                 "position": 4000},
                {"id": "stop_id", "name": "Stop", "type": "text",
                 "position": 5000},
                {"id": "created_at", "name": "At", "type": "datetime",
                 "position": 6000, "metadata": {"type": "datetime"}},
            ],
        })
        self.t_stat_events = made["uuid"]

    async def create_missing(self):
        if self.t_venues == "":
            await self.create_venues()
        if self.t_tours == "":
            await self.create_tours()
        if self.t_stops == "":
            await self.create_stops()
        if self.t_media == "":
            await self.create_media()
        if self.t_sessions == "":
            await self.create_sessions()
        if self.t_replies == "":
            await self.create_replies()
        if self.t_stat_events == "":
            await self.create_stat_events()

    # ---- seed -------------------------------------------------------------

    async def seed_demo(self):
        # Every write is its own add_row, so a refused row raises with the
        # server's own message, and only the rows that are missing are
        # written: pressing again never makes a duplicate.
        self.step = "reading venues"
        venues = await workpeg.get_rows(self.t_venues, limit=ROW_WINDOW)
        if not any(v["data"].get("ref", "") == DEMO_VENUE_REF
                   for v in venues):
            self.step = "adding the venue"
            await workpeg.add_row(self.t_venues, {
                "data": {"ref": DEMO_VENUE_REF,
                         "name": "Kigali Heritage Museum"},
                "position": 1000,
            })

        self.step = "reading tours"
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        if not any(t["data"].get("join_code", "") == DEMO_JOIN_CODE
                   for t in tours):
            self.step = "adding the tour"
            await workpeg.add_row(self.t_tours, {
                "data": {"ref": DEMO_TOUR_REF, "venue_id": DEMO_VENUE_REF,
                         "title": "Museum highlights",
                         "join_code": DEMO_JOIN_CODE, "sign_language": "asl"},
                "position": 1000,
            })

        wanted = [
                {"position": 1000, "data": {
                    "ref": "museum-highlights-1",
                    "tour_id": DEMO_TOUR_REF,
                    "position": 1,
                    "title": "Welcome and how the visit works",
                    "text": "Welcome to the Kigali Heritage Museum. I will show you four stops. Your phone will change when we move to the next stop.",
                    "simple_text": "Welcome to the museum. Your phone shows each stop.",
                    "marker_id": 1,
                    "status": "draft",
                    "picture_steps": ["Meet your guide", "Look at your phone", "Walk to next stop"],
                    "audio_description": "You are in the entrance hall of the museum, with the guide standing in front of the group. CHECK: describe the size of the hall, the floor surface, and exactly where the group stands. Your phone follows the guide and moves to each new stop by itself. You can use the reply cards on your phone at any time to ask for help, a break, or a repeat.",
                }},
                {"position": 2000, "data": {
                    "ref": "museum-highlights-2",
                    "tour_id": DEMO_TOUR_REF,
                    "position": 2,
                    "title": "The royal drum",
                    "text": "This is a royal drum. In old Rwanda, drums were a sign of the king's power. Drums were also played at big events.",
                    "simple_text": "This is a big drum. It was a sign of the king.",
                    "marker_id": 2,
                    "status": "draft",
                    "picture_steps": ["Look at the drum", "Drum means king", "Look, do not touch"],
                    "audio_description": "Rwandan drums like this one are usually carved from a single piece of wood and covered with stretched cow skin. CHECK: confirm this drum is wood with a cow skin top, and how the skin is held, for example laces or wooden pegs down the sides. CHECK: give the real height and width, for example compared to a person's waist or chest. CHECK: give the real colours of the wood and the skin. CHECK: say where the drum stands in the room, for example on a low platform in the centre, and whether it is behind a rope or glass.",
                }},
                {"position": 3000, "data": {
                    "ref": "museum-highlights-3",
                    "tour_id": DEMO_TOUR_REF,
                    "position": 3,
                    "title": "The old map of Rwanda",
                    "text": "This is an old map of Rwanda. Rwanda has many hills and many lakes. It has no sea and shares borders with four countries.",
                    "simple_text": "This is an old map of Rwanda. Rwanda has many hills.",
                    "marker_id": 3,
                    "status": "draft",
                    "picture_steps": ["Look at the map", "Find the lakes", "Find the borders"],
                    "audio_description": "The map hangs on a wall in a frame. CHECK: say which wall, the height, the real size, the age, and whether it is behind glass. CHECK: describe the real colours and material, for example printed paper or hand drawn. Today, Rwanda is a small country with no coast, with Lake Kivu along its western border, and its neighbours are Uganda to the north, Tanzania to the east, Burundi to the south, and the Democratic Republic of the Congo to the west. CHECK: an old map may show different borders, names, or neighbours, so confirm what this map actually shows.",
                }},
                {"position": 4000, "data": {
                    "ref": "museum-highlights-4",
                    "tour_id": DEMO_TOUR_REF,
                    "position": 4,
                    "title": "Safety and exits",
                    "text": "Here is how to stay safe. Exit signs show the way out. If you hear an alarm, stay with me and walk to the nearest exit.",
                    "simple_text": "Exit signs show the way out. If there is an alarm, stay with your guide.",
                    "marker_id": 4,
                    "status": "draft",
                    "picture_steps": ["Find exit sign", "Stay with guide", "Walk to exit"],
                    "audio_description": "CHECK: describe where each exit is from this spot, for example the main door behind you and a side door to your left, with the number of steps. CHECK: describe the exit signs, for example a green and white sign with a running person, and say if exits have sound beacons or tactile floor guides. If the alarm sounds, stay where you are and the guide or a staff member will come to you and walk with you to the nearest exit. CHECK: confirm this matches the museum's real evacuation procedure. You can also tap the I need help card at any time and the guide will come to you.",
                }},
        ]
        self.step = "reading stops"
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        have = [s["data"].get("ref", "") for s in stops]
        for i in range(len(wanted)):
            ref = wanted[i]["data"]["ref"]
            if not (ref in have):
                self.step = "adding stop " + ref
                await workpeg.add_row(self.t_stops, wanted[i])
        self.step = ""

    async def set_up(self):
        if self.working:
            return
        self.working = True
        self.seed_error = ""
        self.step = "finding tables"
        try:
            await self.find_tables()       # someone may have set up already
            self.step = "creating tables"
            await self.create_missing()
            if self.replies_need_ref:
                self.step = "adding the ref column to replies"
                await self.add_reply_ref()
            self.step = "checking the demo"
            await self.find_demo()
            if not self.demo_loaded:
                await self.seed_demo()
        except Exception as e:
            self.seed_error = f"Set-up stopped while {self.step}: {e.message}"
        # Read back what the server now holds; that, not the writes, decides
        # what the page says.
        await self.load()
        if self.seed_error != "":
            toast(self.seed_error, kind="danger")
        elif self.demo_loaded:
            toast("Tables are ready and the demo tour is loaded.",
                  kind="success")
        else:
            self.seed_error = ("The writes were accepted, but the demo is "
                               "still incomplete. Press the button again.")
            toast(self.seed_error, kind="warning")
        self.working = False

    # ---- view -------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                PageHeader(
                    "Data setup",
                    "Creates the VisitX tables and loads the demo tour.",
                    self.action(),
                ),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def action(self):
        if self.working:
            return Button("Setting up...", disabled=True)
        else:
            return Button("Set up and load demo", icon="database-import",
                          on_click=self.set_up,
                          visible=not self.loading and self.error == "")

    def body(self):
        if self.loading:
            return LoadingState("Looking for the VisitX tables...")
        elif self.error != "":
            return ErrorState(
                self.error,
                Button("Try again", variant="outline-gray", icon="refresh",
                       on_click=self.retry),
            )
        else:
            return Container(
                Column(
                    Row(
                        Expanded(Text("Tables", weight="semibold")),
                        self.tables_tag(),
                        gap=8, align="center",
                    ),
                    Text("Missing here, or you do not have access: "
                         + ", ".join(self.missing),
                         variant="muted", visible=len(self.missing) > 0),
                    Text(f"{REPLIES} needs its new VisitX id column. Press "
                         "Set up to add it; no row changes.",
                         variant="muted", visible=self.replies_need_ref),
                    Row(
                        Expanded(Text("Demo tour DEMO1", weight="semibold")),
                        self.demo_tag(),
                        gap=8, align="center",
                    ),
                    Text(f"Venues named Kigali Heritage Museum: "
                         f"{self.demo_venues}. Tours with code DEMO1: "
                         f"{self.demo_tours}. Demo stops: {self.demo_stops}, "
                         f"of which draft: {self.demo_drafts}.",
                         variant="muted"),
                    Text(self.seed_error, tone="danger",
                         visible=self.seed_error != ""),
                    gap=16,
                ),
                variant="card", padding=24,
            )

    def tables_tag(self):
        if len(self.missing) == 0 and self.replies_need_ref:
            return Tag("1 needs an update", tone="warning", dot=True)
        elif len(self.missing) == 0:
            return Tag("All 7 ready", tone="success", dot=True)
        else:
            return Tag(f"{len(self.missing)} missing", tone="warning", dot=True)

    def demo_tag(self):
        if self.demo_loaded:
            return Tag("Loaded", tone="success", dot=True)
        else:
            return Tag("Not loaded", tone="neutral", dot=True)
