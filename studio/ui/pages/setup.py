"""VisitX data layer set-up and demo seed.

This is the seed step, not a product screen. One button, pressed by a
person (AGENTS.md section 4: never create a table on page load):

1. finds the seven VisitX tables in this business, by label;
2. creates the ones that are missing, with their columns;
3. loads the demo tour from docs/demo/demo-tour.json (Kigali Heritage
   Museum, "Museum highlights", join code DEMO1, 4 stops, all draft).

A second button, "Make demo stops ready (no generation)", is for testing
while the Function waits for review. For each DEMO1 stop it writes media
rows with the Function's fields and sha256 cache key, and sets the stop to
ready. Sign points at the real clip scripts/make_demo_clips.py saved in
cloud/media/<key>.mp4 (key: the Function's Signapse sign key); audio and
picture stay the mock provider's rows. Pressing again updates the sign rows
and skips the rest.

All three "Make ... stops ready" buttons write a sign row only for a stop
whose clip is in cloud/media under its sign cache key, with the clip's real
bytes. The page asks the cloud (GET /studio/media/<key>.mp4, after the Live
page's dev sign-in); when the cloud cannot answer, sign rows are left as
they are and the note says why. A stop without a clip says "No sign video
yet".

A third button, "Load HACK1 tour", loads the second demo tour from
docs/demo/hack-venue.json (the hackathon room, join code HACK1, sign
language bsl), with its [PLACEHOLDERS] kept for editing on the Stops page.
"Make HACK1 stops ready" writes its mock audio and picture rows, and sign
rows for any HACK1 clip in cloud/media.

"Load GOR1 tour" loads the third demo tour from docs/demo/gorilla-trek.json
(Teta's gorilla trek briefing, join code GOR1, sign language asl). "Make
GOR1 stops ready" writes mock audio rows and, as each stop's picture, Teta's
drawing at /media/gor1-picture-sN.svg (scripts/gor1_pictures.py copies them
into cloud/media), and sign rows for the clips make_demo_clips.py --tour
saved. Her own sign-sN.mp4 files are placeholders and are never used.

"Load TREK1 tour" loads the fourth demo tour from
docs/demo/gorilla-trekking.json (Gorilla trekking briefing, join code TREK1,
sign language asl, six stops). "Make TREK1 stops ready" writes mock audio
rows, Teta's GOR1 drawings as the pictures of stops 1, 3, 4, 5 and 6 (stop 2
keeps its picture steps), and sign rows for the clips make_demo_clips.py
--tour docs/demo/gorilla-trekking.json saved. Its type, park, is written too;
a tours table without the Type column drops it.

Each demo tour also gets "Know before you go" (the optional visit_info
column on visitx-tours, JSON text) from visitInfo in its docs/demo file,
only while that column is blank. Set up adds the column to an older table.

Running it twice is safe: it skips tables that exist and does not add the
venue, the tour or its stops a second time.

The stop texts below are copied from docs/demo/demo-tour.json, because a
peg cannot read files outside its own folder. Keep the two in step.
"""
import json

from workpeg.ui import (
    App, State, Padding, Column, Row, Container, Expanded, Text, Button, Tag,
    codec, dates, http, on_table_change, route, set_title,
    Theme, set_color_scheme, set_theme, store, toast,
    workpeg,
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

# The second demo tour, from docs/demo/hack-venue.json.
HACK_VENUE_REF = "hackathon-venue"
HACK_TOUR_REF = "hackathon-room-tour"
HACK_JOIN_CODE = "HACK1"

# The third demo tour, from docs/demo/gorilla-trek.json (Teta's mock tour).
GOR_VENUE_REF = "volcanoes-demo"
GOR_TOUR_REF = "gorilla-trek-briefing"
GOR_JOIN_CODE = "GOR1"

# The fourth demo tour, from docs/demo/gorilla-trekking.json.
TREK_VENUE_REF = "volcanoes-national-park-demo"
TREK_TOUR_REF = "gorilla-trekking-briefing"
TREK_JOIN_CODE = "TREK1"
TREK_STOP_COUNT = 6

# A tour's optional "Know before you go", in visit_info as JSON text:
# {"areas": [{"name", "photo", "description", "loud", "bright", "busy"}],
#  "quietSpace": "..."}, loud, bright and busy from 1 to 3 (docs/SPEC.md).
# The demo tours' copies of visitInfo in their docs/demo files.
# A tour's optional type, for the visit app's Explore tab (docs/SPEC.md):
# museum, park, city-walk, event or other; blank shows as Other.
TYPE_HELP = ("museum, park, city-walk, event or other. Explore groups tours "
             "by it; blank shows as Other. Optional.")
VISIT_INFO_HELP = ("Know before you go, as JSON: areas (name, photo, "
                   "description, loud, bright and busy from 1 to 3) and "
                   "quietSpace. Optional.")
DEMO_VISIT_INFO = "{\"quietSpace\":\"Tell your guide if you need a break, and they will take you somewhere quiet. CHECK: ask the museum which room visitors can rest in.\",\"areas\":[{\"name\":\"Entrance hall\",\"photo\":\"\",\"description\":\"You meet your guide and your group here. The floor is smooth and flat.\",\"loud\":2,\"bright\":2,\"busy\":2},{\"name\":\"Exhibition rooms\",\"photo\":\"\",\"description\":\"The royal drum and the map of Rwanda are here. People speak quietly.\",\"loud\":1,\"bright\":2,\"busy\":2},{\"name\":\"Exits\",\"photo\":\"\",\"description\":\"Exit signs show the way out. Your guide walks out with you if there is an alarm.\",\"loud\":1,\"bright\":2,\"busy\":1}]}"
HACK_VISIT_INFO = "{\"quietSpace\":\"Tell a guide or an organiser if you need a quiet place. A quieter spot is [QUIET SPOT].\",\"areas\":[{\"name\":\"Welcome desk\",\"photo\":\"\",\"description\":\"Collect your badge here and ask the organisers for help.\",\"loud\":2,\"bright\":2,\"busy\":2},{\"name\":\"Build area\",\"photo\":\"\",\"description\":\"Team tables with laptops and bright screens. Cables run along the floor, and people sometimes cheer.\",\"loud\":2,\"bright\":3,\"busy\":3},{\"name\":\"Stage\",\"photo\":\"\",\"description\":\"Teams present to the judges here. Microphones and speakers can be loud, and people clap after each talk.\",\"loud\":3,\"bright\":2,\"busy\":3}]}"
GOR_VISIT_INFO = "{\"quietSpace\":\"The bench behind the briefing hut. Tell the ranger and you can rest there at any time.\",\"areas\":[{\"name\":\"Briefing hut\",\"photo\":\"/media/gor1-picture-s1.svg\",\"description\":\"You meet your group and the ranger here. It is outdoors and under a roof.\",\"loud\":2,\"bright\":2,\"busy\":3},{\"name\":\"Forest walk\",\"photo\":\"/media/gor1-picture-s2.svg\",\"description\":\"A walk of about one hour on a muddy path. The ranger walks in front.\",\"loud\":1,\"bright\":1,\"busy\":2},{\"name\":\"Gorilla family\",\"photo\":\"/media/gor1-picture-s3.svg\",\"description\":\"Everyone stays very quiet. Gorillas may make sudden sounds.\",\"loud\":2,\"bright\":1,\"busy\":2}]}"
TREK_VISIT_INFO = "{\"quietSpace\":\"The bench behind the briefing hut. Tell the ranger and you can rest there before or after the walk. CHECK: confirm the quiet bench with the rangers.\",\"areas\":[{\"name\":\"Briefing hut\",\"photo\":\"\",\"description\":\"You meet your group and the ranger here. It is outdoors, under a roof, and can be busy.\",\"loud\":2,\"bright\":2,\"busy\":3},{\"name\":\"Forest walk\",\"photo\":\"/media/gor1-picture-s1.svg\",\"description\":\"About one hour on a muddy, steep path through shaded forest. The ranger walks in front.\",\"loud\":1,\"bright\":1,\"busy\":2},{\"name\":\"Gorilla family\",\"photo\":\"/media/gor1-picture-s2.svg\",\"description\":\"One hour with the family, seven metres away. Everyone is very quiet; gorillas may make sudden sounds.\",\"loud\":2,\"bright\":1,\"busy\":2}]}"

# How many rows one read takes. Far above the demo's needs.
ROW_WINDOW = 500

# generate_stop (studio/functions/generate_stop/app/main.py):
# cache_hash = sha256(format NUL language NUL voice NUL text). Mock URLs are
# {MEDIA_BASE_URL}/mock/{format}/{hash}.{ext}. The language is the tour's
# sign_language (asl for DEMO1, bsl for HACK1); MOCK_LANGUAGE is only the
# fallback for a tour without one. A stop has no sign_language,
# so the Function uses its DEFAULT_SIGN_LANGUAGE, "asl", as does
# scripts/make_demo_clips.py (demo-tour.json's signLanguage).
MOCK_LANGUAGE = "asl"
# Sign uses the Signapse key: make_demo_clips.py saved each real clip as
# cloud/media/<key>.mp4, which the cloud serves at /media/<key>.mp4.
SIGN_VOICE = "sign:signapse"
MOCK_AUDIO_VOICE = "mock-en-US"
MOCK_PICTURE_VOICE = "steps-v1"
NUL = "\x00"
HEX = "0123456789abcdef"
WORD = 4294967296          # 2 ** 32
DEMO_STOP_COUNT = 4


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
    stops_need_fields = State(False)  # visitx-stops made before its notes
    tours_need_fields = State(False)  # visitx-tours made before visit_info or type
    updates = State(0)         # how many tables need a new column
    demo_loaded = State(False)
    demo_venues = State(0)     # rows with the demo venue ref (1 when right)
    demo_tours = State(0)      # tours with join code DEMO1 (1 when right)
    demo_stops = State(0)      # stops of the demo tour (4 when right)
    demo_drafts = State(0)     # of those, how many are draft
    demo_refs = State(0)       # how many of the 4 expected stop refs exist
    demo_ready = State(0)      # of the demo stops, how many are ready
    readying = State(False)
    readying_tour = State("")  # the tour ref being made ready
    refreshing = State(False)  # Refresh DEMO1 texts is running
    hack_loaded = State(False)
    hack_stops = State(0)      # of the 4 HACK1 stop refs, how many exist
    hack_ready = State(0)      # of those, how many are ready
    hack_loading = State(False)
    gor_loaded = State(False)
    gor_stops = State(0)       # of the 4 GOR1 stop refs, how many exist
    gor_ready = State(0)       # of those, how many are ready
    gor_loading = State(False)
    trek_loaded = State(False)
    trek_stops = State(0)      # of the 6 TREK1 stop refs, how many exist
    trek_ready = State(0)      # of those, how many are ready
    trek_loading = State(False)
    ready_note = State("")
    seed_error = State("")     # the last set-up failure, shown on the page
    step = State("")           # what set-up was doing, for seed_error
    loading = State(True)
    error = State("")
    working = State(False)
    business_id = State("")    # from the URL; checked to be a uuid
    token = State("")          # VisitX cloud access token: page memory only
    clip_note = State("")      # why sign clips could not be checked

    async def on_mount(self):
        self.business_id = route.business_id  # capture BEFORE the first await
        store.page_title = "Data setup"
        set_title("Data setup")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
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
        self.stops_need_fields = False
        if self.t_stops != "":
            got = await workpeg.get_table(self.t_stops)
            ids = [c.get("id", "") for c in (got.get("columns", []) or [])]
            self.stops_need_fields = not ("sign_text" in ids
                                          and "sensory_note" in ids
                                          and "touch_note" in ids
                                          and "audio_more" in ids)
        self.tours_need_fields = False
        if self.t_tours != "":
            got = await workpeg.get_table(self.t_tours)
            ids = [c.get("id", "") for c in (got.get("columns", []) or [])]
            self.tours_need_fields = not ("visit_info" in ids
                                          and "type" in ids)
        self.updates = len([x for x in [self.replies_need_ref,
                                        self.stops_need_fields,
                                        self.tours_need_fields] if x])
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
        self.demo_ready = 0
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
            self.demo_ready = len([
                s for s in mine if s["data"].get("status", "") == "ready"])
            self.demo_refs = len([
                r for r in ["museum-highlights-1", "museum-highlights-2",
                            "museum-highlights-3", "museum-highlights-4"]
                if r in refs])
        # Loaded only when the venue, the tour AND all 4 stops exist.
        self.demo_loaded = (self.demo_venues > 0 and self.demo_tours > 0
                            and self.demo_refs == 4)
        await self.find_hack()

    async def find_hack(self):
        """HACK1, GOR1 and TREK1: whether each is loaded, and how many
        stops are ready."""
        self.hack_loaded = False
        self.hack_stops = 0
        self.hack_ready = 0
        self.gor_loaded = False
        self.gor_stops = 0
        self.gor_ready = 0
        self.trek_loaded = False
        self.trek_stops = 0
        self.trek_ready = 0
        if self.t_tours == "" or self.t_stops == "":
            return
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = any(t["data"].get("join_code", "") == HACK_JOIN_CODE
                   for t in tours)
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        mine = [s for s in stops
                if s["data"].get("tour_id", "") == HACK_TOUR_REF]
        refs = [s["data"].get("ref", "") for s in mine]
        self.hack_stops = len([
            r for r in ["hackathon-room-tour-1", "hackathon-room-tour-2",
                        "hackathon-room-tour-3", "hackathon-room-tour-4"]
            if r in refs])
        self.hack_ready = len([
            s for s in mine if s["data"].get("status", "") == "ready"])
        self.hack_loaded = tour and self.hack_stops == 4
        # GOR1, from the same rows.
        tour = any(t["data"].get("join_code", "") == GOR_JOIN_CODE
                   for t in tours)
        mine = [s for s in stops
                if s["data"].get("tour_id", "") == GOR_TOUR_REF]
        refs = [s["data"].get("ref", "") for s in mine]
        self.gor_stops = len([
            r for r in ["gorilla-trek-briefing-1", "gorilla-trek-briefing-2",
                        "gorilla-trek-briefing-3", "gorilla-trek-briefing-4"]
            if r in refs])
        self.gor_ready = len([
            s for s in mine if s["data"].get("status", "") == "ready"])
        self.gor_loaded = tour and self.gor_stops == 4
        # TREK1, from the same rows.
        tour = any(t["data"].get("join_code", "") == TREK_JOIN_CODE
                   for t in tours)
        mine = [s for s in stops
                if s["data"].get("tour_id", "") == TREK_TOUR_REF]
        refs = [s["data"].get("ref", "") for s in mine]
        self.trek_stops = len([
            r for r in ["gorilla-trekking-briefing-1",
                        "gorilla-trekking-briefing-2",
                        "gorilla-trekking-briefing-3",
                        "gorilla-trekking-briefing-4",
                        "gorilla-trekking-briefing-5",
                        "gorilla-trekking-briefing-6"]
            if r in refs])
        self.trek_ready = len([
            s for s in mine if s["data"].get("status", "") == "ready"])
        self.trek_loaded = tour and self.trek_stops == TREK_STOP_COUNT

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
                {"id": "visit_info", "name": "Know before you go",
                 "type": "text", "position": 6000,
                 "description": VISIT_INFO_HELP},
                {"id": "type", "name": "Type", "type": "text",
                 "position": 6500, "description": TYPE_HELP},
            ],
        })
        self.t_tours = made["uuid"]

    async def add_tour_fields(self):
        """Give a visitx-tours table made before the optional visit_info
        and type columns those columns. Additive only, as add_stop_fields."""
        got = await workpeg.get_table(self.t_tours)
        columns = got.get("columns", [])
        if columns is None:
            columns = []
        added = []
        if not any(c.get("id", "") == "visit_info" for c in columns):
            added = added + [{"id": "visit_info", "name": "Know before you go",
                              "type": "text", "position": 6000,
                              "description": VISIT_INFO_HELP}]
        if not any(c.get("id", "") == "type" for c in columns):
            added = added + [{"id": "type", "name": "Type", "type": "text",
                              "position": 6500, "description": TYPE_HELP}]
        if len(added) > 0:
            await workpeg.update_table(self.t_tours,
                                       {"columns": columns + added})
        self.tours_need_fields = False

    async def ensure_visit_info(self, tour_ref, text):
        """Give one demo tour its "Know before you go" JSON when its
        visit_info is blank, copying every other column. A venue's own
        edit is never overwritten."""
        if self.t_tours == "" or self.tours_need_fields:
            return
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = next((t for t in tours
                     if t["data"].get("ref", "") == tour_ref), None)
        if tour is None:
            return
        raw = tour["data"].get("visit_info", "")
        if raw is not None and f"{raw}".strip() != "":
            return
        self.step = "adding visit info to " + tour_ref
        data = {}
        for key in tour["data"]:
            data[key] = tour["data"][key]
        data["visit_info"] = text
        await workpeg.update_row(self.t_tours, tour["id"], {"data": data})

    async def ensure_type(self, tour_ref, value):
        """Give one demo tour its type when its type is blank, copying
        every other column. A venue's own choice is never overwritten."""
        if self.t_tours == "" or self.tours_need_fields:
            return
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = next((t for t in tours
                     if t["data"].get("ref", "") == tour_ref), None)
        if tour is None:
            return
        raw = tour["data"].get("type", "")
        if raw is not None and f"{raw}".strip() != "":
            return
        self.step = "adding a type to " + tour_ref
        data = {}
        for key in tour["data"]:
            data[key] = tour["data"][key]
        data["type"] = value
        await workpeg.update_row(self.t_tours, tour["id"], {"data": data})

    async def ensure_demo_visit_info(self):
        """The four demo tours' visit_info, from visitInfo in
        docs/demo/demo-tour.json, hack-venue.json, gorilla-trek.json and
        gorilla-trekking.json, and their types for Explore."""
        await self.ensure_visit_info(DEMO_TOUR_REF, DEMO_VISIT_INFO)
        await self.ensure_visit_info(HACK_TOUR_REF, HACK_VISIT_INFO)
        await self.ensure_visit_info(GOR_TOUR_REF, GOR_VISIT_INFO)
        await self.ensure_visit_info(TREK_TOUR_REF, TREK_VISIT_INFO)
        await self.ensure_type(DEMO_TOUR_REF, "museum")
        await self.ensure_type(HACK_TOUR_REF, "event")
        await self.ensure_type(GOR_TOUR_REF, "park")
        await self.ensure_type(TREK_TOUR_REF, "park")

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
                {"id": "sign_text", "name": "Sign text", "type": "text",
                 "position": 11000,
                 "description": "Signed instead of the guide text, when set."},
                {"id": "sensory_note", "name": "Sensory note", "type": "text",
                 "position": 12000,
                 "description": "Noise, light or crowds at this stop."},
                {"id": "touch_note", "name": "Touch note", "type": "text",
                 "position": 13000,
                 "description": "What may be touched here, and how."},
                {"id": "audio_more", "name": "More for audio", "type": "text",
                 "position": 14000,
                 "description": "Extra description for audio listeners."},
            ],
        })
        self.t_stops = made["uuid"]

    async def add_stop_fields(self):
        """Give a visitx-stops table made before the optional sign_text,
        sensory_note, touch_note and audio_more columns those columns.
        Additive only, as add_reply_ref: every other column is sent back as
        the server holds it, and no row changes."""
        got = await workpeg.get_table(self.t_stops)
        columns = got.get("columns", [])
        if columns is None:
            columns = []
        have = [c.get("id", "") for c in columns]
        extra = []
        if not ("sign_text" in have):
            extra.append({"id": "sign_text", "name": "Sign text",
                          "type": "text", "position": 11000,
                          "description": "Signed instead of the guide text, "
                                         "when set."})
        if not ("sensory_note" in have):
            extra.append({"id": "sensory_note", "name": "Sensory note",
                          "type": "text", "position": 12000,
                          "description": "Noise, light or crowds at this "
                                         "stop."})
        if not ("touch_note" in have):
            extra.append({"id": "touch_note", "name": "Touch note",
                          "type": "text", "position": 13000,
                          "description": "What may be touched here, and "
                                         "how."})
        if not ("audio_more" in have):
            extra.append({"id": "audio_more", "name": "More for audio",
                          "type": "text", "position": 14000,
                          "description": "Extra description for audio "
                                         "listeners."})
        if len(extra) > 0:
            await workpeg.update_table(self.t_stops,
                                       {"columns": columns + extra})
        self.stops_need_fields = False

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
                    "audio_description": "You are standing in the entrance hall with your group. The guide is in front of you. The floor is smooth and flat, with nothing to step around. Your phone moves to each new stop by itself, with a short chime. At any time, you can use the reply cards to ask for a break, a repeat, or help moving.",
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
                    "audio_description": "In front of you, on a low platform, is a large wooden drum. It reaches about waist height. Its body is round and a little narrower at the bottom. The top is covered with stretched cow skin, pulled tight around the edge. In old Rwanda, drums like this were a sign of the king's power, and they were played at important events.",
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
                    "audio_description": "In front of you, on a stand at chest height, is a map about the size of a large poster. Rwanda's shape is drawn in the middle. Along its western edge is a long lake. Small bumps across the map show the country's many hills. Rwanda has no sea, and it shares its borders with four countries.",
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
                    "audio_description": "This stop is about staying safe. Exit signs show the way out. If you hear an alarm, stay where you are. Your guide will come to you, and you will walk out together. You can tap \"I need help moving\" at any time, and your guide will see it straight away.",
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

    async def refresh_demo_texts(self):
        """Rewrites audio_description on the DEMO1 stop rows that already
        exist, from the texts in seed_demo. Every other column is copied
        (update_row replaces data whole); a stop that already has the text
        is not written. Safe to press twice."""
        if self.working or self.refreshing:
            return
        if self.t_stops == "":
            toast("Set up the tables first.", kind="warning")
            return
        self.refreshing = True
        self.working = True        # hold table events until the end
        texts = {  # the same texts as seed_demo
            "museum-highlights-1": "You are standing in the entrance hall with your group. The guide is in front of you. The floor is smooth and flat, with nothing to step around. Your phone moves to each new stop by itself, with a short chime. At any time, you can use the reply cards to ask for a break, a repeat, or help moving.",
            "museum-highlights-2": "In front of you, on a low platform, is a large wooden drum. It reaches about waist height. Its body is round and a little narrower at the bottom. The top is covered with stretched cow skin, pulled tight around the edge. In old Rwanda, drums like this were a sign of the king's power, and they were played at important events.",
            "museum-highlights-3": "In front of you, on a stand at chest height, is a map about the size of a large poster. Rwanda's shape is drawn in the middle. Along its western edge is a long lake. Small bumps across the map show the country's many hills. Rwanda has no sea, and it shares its borders with four countries.",
            "museum-highlights-4": "This stop is about staying safe. Exit signs show the way out. If you hear an alarm, stay where you are. Your guide will come to you, and you will walk out together. You can tap \"I need help moving\" at any time, and your guide will see it straight away.",
        }
        changed = 0
        failed = ""
        try:
            self.step = "reading stops"
            stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
            for s in stops:
                d = s["data"]
                ref = d.get("ref", "")
                if (d.get("tour_id", "") == DEMO_TOUR_REF and ref in texts
                        and d.get("audio_description", "") != texts[ref]):
                    self.step = "rewriting " + ref
                    data = {}
                    for key in d:
                        data[key] = d[key]
                    data["audio_description"] = texts[ref]
                    await workpeg.update_row(self.t_stops, s["id"],
                                             {"data": data})
                    changed = changed + 1
            self.step = ""
        except Exception as e:
            failed = f"Stopped while {self.step}: {e.message}"
        self.working = False
        self.refreshing = False
        await self.load()
        if failed == "":
            toast(f"DEMO1 texts refreshed: {changed} of {DEMO_STOP_COUNT} "
                  "stops changed. Publish the tour again for visitors.",
                  kind="success")
        else:
            toast(failed, kind="danger")

    async def seed_hack(self):
        """The HACK1 tour from docs/demo/hack-venue.json, like seed_demo:
        only missing rows are written, so pressing again adds nothing.
        Every [PLACEHOLDER] is kept as written, for editing on Stops."""
        self.step = "reading venues"
        venues = await workpeg.get_rows(self.t_venues, limit=ROW_WINDOW)
        if not any(v["data"].get("ref", "") == HACK_VENUE_REF
                   for v in venues):
            self.step = "adding the HACK1 venue"
            top = venues[0]["position"] if len(venues) > 0 else 0
            await workpeg.add_row(self.t_venues, {
                "data": {"ref": HACK_VENUE_REF,
                         "name": "Hackathon venue, KG 572 St, Kigali"},
                "position": top + 1000,
            })

        self.step = "reading tours"
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        if not any(t["data"].get("join_code", "") == HACK_JOIN_CODE
                   for t in tours):
            self.step = "adding the HACK1 tour"
            top = tours[0]["position"] if len(tours) > 0 else 0
            await workpeg.add_row(self.t_tours, {
                "data": {"ref": HACK_TOUR_REF, "venue_id": HACK_VENUE_REF,
                         "title": "Hackathon room tour",
                         "join_code": HACK_JOIN_CODE,
                         "sign_language": "bsl"},
                "position": top + 1000,
            })

        wanted = [
                {"position": 1000, "data": {
                    "ref": "hackathon-room-tour-1",
                    "tour_id": HACK_TOUR_REF,
                    "position": 1,
                    "title": "Welcome",
                    "text": "Welcome to the Workpeg Kigali Tourism Hackathon. This short tour shows you around the room: where teams build, where the judges sit, and how to leave safely.",
                    "simple_text": "Welcome. This tour shows you the room.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Stand near the welcome desk.", "Look around the room.", "Your guide will lead you to the next stop."],
                    "audio_description": "Stop 1. Welcome. You are standing by the welcome desk, [DESK POSITION]. The desk is a long table at waist height. The room is open, with team tables ahead of you. The floor is flat.",
                    "sign_text": "Welcome to the hackathon. This tour shows you the room and the exits.",
                    "sensory_note": "The room can be busy and noisy, with many people talking. A quieter spot is [QUIET SPOT].",
                    "touch_note": "You may touch the desk.",
                    "audio_more": "The welcome desk is where you collect your badge and ask the organisers for help. If you need anything during the event, come back here.",
                }},
                {"position": 2000, "data": {
                    "ref": "hackathon-room-tour-2",
                    "tour_id": HACK_TOUR_REF,
                    "position": 2,
                    "title": "Where teams build",
                    "text": "This is where teams build their projects. Each team has a table with laptops, chargers and screens. Please walk slowly between the tables because there are cables on the floor.",
                    "simple_text": "Teams build here. Watch for cables on the floor.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Walk slowly between the tables.", "Look down for cables.", "Ask before touching anything on a table."],
                    "audio_description": "Stop 2. The build area. Rows of tables are in front of you, [TABLE LAYOUT]. Each table has laptops and screens. Cables run along the floor between the tables, so walk slowly and stay close to your guide.",
                    "sign_text": "Teams build their projects here. Walk slowly. There are cables on the floor.",
                    "sensory_note": "Bright screens and cables on the floor. Sudden cheering can happen.",
                    "touch_note": "Please ask a team before touching their laptops or devices.",
                    "audio_more": "Teams have two days to build a tourism project. You may hear typing, quiet talking, and sometimes cheering when something works.",
                }},
                {"position": 3000, "data": {
                    "ref": "hackathon-room-tour-3",
                    "tour_id": HACK_TOUR_REF,
                    "position": 3,
                    "title": "The stage and the judges",
                    "text": "This is the stage where teams present to the judges. Each team has a few minutes to show their project. The judges sit at [JUDGES POSITION].",
                    "simple_text": "Teams present here. Judges watch and score.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Face the stage.", "Find the judges' table.", "Sit or stand quietly during talks."],
                    "audio_description": "Stop 3. The stage. The stage is [STAGE POSITION]. A screen behind it shows the slides. The judges sit at a table [JUDGES POSITION]. During talks, people sit facing the stage.",
                    "sign_text": "Teams present here. The judges sit at the table and give scores.",
                    "sensory_note": "Microphones and speakers can be loud. People clap after each talk.",
                    "touch_note": "Please don't touch the stage equipment.",
                    "audio_more": "Every team presents here at the end of the hackathon, including the team that built this tour.",
                }},
                {"position": 4000, "data": {
                    "ref": "hackathon-room-tour-4",
                    "tour_id": HACK_TOUR_REF,
                    "position": 4,
                    "title": "Safety, exits and toilets",
                    "text": "Here is how to stay safe. The nearest exit is [EXIT LOCATION]. The toilets are [TOILETS LOCATION]. If there is an alarm, stay calm, follow the organisers and walk to the nearest exit.",
                    "simple_text": "Exit: [EXIT LOCATION]. Toilets: [TOILETS LOCATION]. In an alarm, follow the organisers out.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Find the exit sign.", "Know where the toilets are.", "In an alarm, walk out with the group."],
                    "audio_description": "Stop 4. Safety. The nearest exit is [EXIT DIRECTIONS FROM THIS SPOT]. The toilets are [TOILETS LOCATION]. If you hear an alarm, stay where you are until a guide or organiser reaches you, then walk out together.",
                    "sign_text": "Follow the exit sign to leave. Toilets are nearby. In an alarm, stay calm and follow the organisers.",
                    "sensory_note": "Alarms are very loud and may flash. If that is hard for you, tell the guide now.",
                    "touch_note": "You may touch the walls and door handles to find your way.",
                    "audio_more": "If you need help at any time, use the \"I need help moving\" reply card in VisitX. Your guide will see it.",
                }},
        ]
        self.step = "reading stops"
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        have = [s["data"].get("ref", "") for s in stops]
        top = stops[0]["position"] if len(stops) > 0 else 0
        for i in range(len(wanted)):
            ref = wanted[i]["data"]["ref"]
            if not (ref in have):
                self.step = "adding stop " + ref
                top = top + 1000
                await workpeg.add_row(self.t_stops, {
                    "data": wanted[i]["data"], "position": top})
        self.step = ""

    async def load_hack(self):
        """The "Load HACK1 tour" button: the tables (and the new stop
        columns, which HACK1 uses) first, then the tour."""
        if self.working:
            return
        self.working = True
        self.hack_loading = True
        self.seed_error = ""
        self.step = "finding tables"
        try:
            await self.find_tables()
            self.step = "creating tables"
            await self.create_missing()
            if self.stops_need_fields:
                self.step = "adding the new stop columns"
                await self.add_stop_fields()
            if self.tours_need_fields:
                self.step = "adding the visit info column to tours"
                await self.add_tour_fields()
            await self.seed_hack()
            await self.ensure_demo_visit_info()
        except Exception as e:
            self.seed_error = f"Loading HACK1 stopped while {self.step}: {e.message}"
        await self.load()
        if self.seed_error != "":
            toast(self.seed_error, kind="danger")
        elif self.hack_loaded:
            toast("The HACK1 tour is loaded. Fill in its [PLACEHOLDERS] on "
                  "the Stops page.", kind="success")
        else:
            self.seed_error = ("The writes were accepted, but HACK1 is still "
                               "incomplete. Press the button again.")
            toast(self.seed_error, kind="warning")
        self.hack_loading = False
        self.working = False

    async def seed_gor(self):
        """The GOR1 tour from docs/demo/gorilla-trek.json, like seed_hack:
        only missing rows are written. Its CHECK: notes are kept for the
        venue to confirm; visitors never see or hear them."""
        self.step = "reading venues"
        venues = await workpeg.get_rows(self.t_venues, limit=ROW_WINDOW)
        if not any(v["data"].get("ref", "") == GOR_VENUE_REF
                   for v in venues):
            self.step = "adding the GOR1 venue"
            top = venues[0]["position"] if len(venues) > 0 else 0
            await workpeg.add_row(self.t_venues, {
                "data": {"ref": GOR_VENUE_REF, "name": "Volcanoes demo"},
                "position": top + 1000,
            })

        self.step = "reading tours"
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        if not any(t["data"].get("join_code", "") == GOR_JOIN_CODE
                   for t in tours):
            self.step = "adding the GOR1 tour"
            top = tours[0]["position"] if len(tours) > 0 else 0
            await workpeg.add_row(self.t_tours, {
                "data": {"ref": GOR_TOUR_REF, "venue_id": GOR_VENUE_REF,
                         "title": "Gorilla trek briefing",
                         "join_code": GOR_JOIN_CODE,
                         "sign_language": "asl"},
                "position": top + 1000,
            })

        wanted = [
                {"position": 1000, "data": {
                    "ref": "gorilla-trek-briefing-1",
                    "tour_id": GOR_TOUR_REF,
                    "position": 1,
                    "title": "Welcome and today’s plan",
                    "text": "Welcome to Volcanoes National Park. Today we walk for about one hour to reach a gorilla family. We spend one hour with them, then walk back together.",
                    "simple_text": "We walk to the gorillas. We stay one hour. Then we walk back.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["We walk together", "About one hour", "Then we meet the gorillas"],
                    "audio_description": "Stop 1. Welcome. You are at the briefing hut with your group and the ranger. The hut is outdoors, under a roof. Today the group walks for about one hour to reach a gorilla family, spends one hour with them, and then walks back together. CHECK: confirm the walk time with the rangers; it changes with where the family is that day.",
                    "sign_text": "We walk about one hour to the gorillas, stay one hour, then walk back together.",
                    "sensory_note": "The briefing hut can be busy, with many groups talking at once. Tell the ranger if you need a quieter place to wait.",
                    "touch_note": "You may touch the benches and the posts of the hut. CHECK: ask the rangers whether visitors may hold a walking stick here.",
                }},
                {"position": 2000, "data": {
                    "ref": "gorilla-trek-briefing-2",
                    "tour_id": GOR_TOUR_REF,
                    "position": 2,
                    "title": "Stay 7 metres away",
                    "text": "Always stay at least seven metres from the gorillas. If a gorilla comes closer, slowly step back. Never touch them.",
                    "simple_text": "Stay far from the gorillas. Seven metres.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Stand back", "Seven metres", "Stay calm"],
                    "audio_description": "Stop 2. Keep your distance. Seven metres is about the length of two cars, end to end. Stay at least that far from the gorillas at all times. If a gorilla walks towards you, take slow steps back. Never touch a gorilla, even if it comes close.",
                    "sign_text": "Always stay seven metres from the gorillas. If one comes closer, step back slowly.",
                    "sensory_note": "The forest path is quiet and shaded. It can be muddy and slippery.",
                    "touch_note": "Do not touch the gorillas or the plants they are eating. You may hold the ranger's hand or arm on steep parts of the path. CHECK: confirm with the rangers that they offer a hand on steep parts.",
                }},
                {"position": 3000, "data": {
                    "ref": "gorilla-trek-briefing-3",
                    "tour_id": GOR_TOUR_REF,
                    "position": 3,
                    "title": "How to behave near the gorillas",
                    "text": "Speak quietly and move slowly. Do not point or stare into their eyes. If a gorilla charges, crouch down, look away and stay still. The ranger will guide you.",
                    "simple_text": "Be quiet. Move slowly. If a gorilla runs at you, crouch and stay still.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Speak softly", "Move slowly", "Crouch and look away"],
                    "audio_description": "Stop 3. Near the gorillas. When you are with the family, speak softly and move slowly. Do not point at the gorillas, and do not look straight into their eyes. If a gorilla runs towards you, crouch down, look at the ground and stay still. The ranger stays beside the group and tells you what to do.",
                    "sign_text": "Be quiet and move slowly. If a gorilla charges, crouch, look away and stay still.",
                    "sensory_note": "Everyone is very quiet here. Gorillas may make sudden loud sounds, such as beating their chest or grunting.",
                    "touch_note": "Do not touch the gorillas. Keep your hands close to your body.",
                }},
                {"position": 4000, "data": {
                    "ref": "gorilla-trek-briefing-4",
                    "tour_id": GOR_TOUR_REF,
                    "position": 4,
                    "title": "Photos, noise and health",
                    "text": "Photos are allowed without flash. Keep your phone on silent. If you feel sick or have a cold, tell the ranger now, because gorillas can catch human illnesses.",
                    "simple_text": "Photos are OK. No flash. Phone on silent. Tell the ranger if you feel sick.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Photos without flash", "Phone on silent", "Feeling sick? Tell the ranger"],
                    "audio_description": "Stop 4. Photos and health. You may take photos, but turn off the flash first. Put your phone on silent now, so it does not ring near the gorillas. If you feel sick, or you have a cold or a cough, tell the ranger before the walk. Gorillas can catch illnesses from people. CHECK: confirm the rangers' rule for visitors who are unwell.",
                    "sign_text": "No flash photos. Phone on silent. If you feel sick, tell the ranger now.",
                    "sensory_note": "Camera clicks and phone sounds can startle the gorillas, so the group keeps phones silent.",
                    "touch_note": "Nothing to touch at this stop.",
                }},
        ]
        self.step = "reading stops"
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        have = [s["data"].get("ref", "") for s in stops]
        top = stops[0]["position"] if len(stops) > 0 else 0
        for i in range(len(wanted)):
            ref = wanted[i]["data"]["ref"]
            if not (ref in have):
                self.step = "adding stop " + ref
                top = top + 1000
                await workpeg.add_row(self.t_stops, {
                    "data": wanted[i]["data"], "position": top})
        self.step = ""

    async def load_gor(self):
        """The "Load GOR1 tour" button: the tables (and the new stop
        columns, which GOR1 uses) first, then the tour."""
        if self.working:
            return
        self.working = True
        self.gor_loading = True
        self.seed_error = ""
        self.step = "finding tables"
        try:
            await self.find_tables()
            self.step = "creating tables"
            await self.create_missing()
            if self.stops_need_fields:
                self.step = "adding the new stop columns"
                await self.add_stop_fields()
            if self.tours_need_fields:
                self.step = "adding the visit info column to tours"
                await self.add_tour_fields()
            await self.seed_gor()
            await self.ensure_demo_visit_info()
        except Exception as e:
            self.seed_error = f"Loading GOR1 stopped while {self.step}: {e.message}"
        await self.load()
        if self.seed_error != "":
            toast(self.seed_error, kind="danger")
        elif self.gor_loaded:
            toast("The GOR1 tour is loaded. Check its CHECK: notes on the "
                  "Stops page.", kind="success")
        else:
            self.seed_error = ("The writes were accepted, but GOR1 is still "
                               "incomplete. Press the button again.")
            toast(self.seed_error, kind="warning")
        self.gor_loading = False
        self.working = False

    async def seed_trek(self):
        """The TREK1 tour from docs/demo/gorilla-trekking.json, like
        seed_gor: only missing rows are written. Its CHECK: notes are kept
        for the park to confirm; visitors never see or hear them."""
        self.step = "reading venues"
        venues = await workpeg.get_rows(self.t_venues, limit=ROW_WINDOW)
        if not any(v["data"].get("ref", "") == TREK_VENUE_REF
                   for v in venues):
            self.step = "adding the TREK1 venue"
            top = venues[0]["position"] if len(venues) > 0 else 0
            await workpeg.add_row(self.t_venues, {
                "data": {"ref": TREK_VENUE_REF,
                         "name": "Volcanoes National Park (demo)"},
                "position": top + 1000,
            })

        self.step = "reading tours"
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        if not any(t["data"].get("join_code", "") == TREK_JOIN_CODE
                   for t in tours):
            self.step = "adding the TREK1 tour"
            top = tours[0]["position"] if len(tours) > 0 else 0
            # "type" is kept only where the tours table has the Type column
            # (Setup adds it); an older table drops it.
            await workpeg.add_row(self.t_tours, {
                "data": {"ref": TREK_TOUR_REF, "venue_id": TREK_VENUE_REF,
                         "title": "Gorilla trekking briefing",
                         "join_code": TREK_JOIN_CODE,
                         "sign_language": "asl",
                         "type": "park"},
                "position": top + 1000,
            })

        wanted = [
                {"position": 1000, "data": {
                    "ref": "gorilla-trekking-briefing-1",
                    "tour_id": TREK_TOUR_REF,
                    "position": 1,
                    "title": "Welcome and today’s plan",
                    "text": "Welcome to Volcanoes National Park. Today we walk for about one hour to reach a gorilla family. We spend one hour with them, then we all walk back together. The ranger leads the group the whole time.",
                    "simple_text": "We walk one hour to the gorillas. We stay one hour. We walk back together. The ranger leads.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Meet the ranger", "Walk about one hour", "One hour with the gorillas", "Walk back together"],
                    "audio_description": "Stop 1. Welcome. You are at the briefing hut with your group and the ranger. Here is today’s plan. First, we walk for about one hour through the forest to reach a gorilla family. Then we spend one hour with them. After that, we all walk back here together. The ranger walks in front and leads the group the whole time. CHECK: confirm the walk time with the rangers; it changes with where the family is that day.",
                    "sign_text": "We walk one hour to the gorillas, stay one hour, then walk back together.",
                    "sensory_note": "The briefing hut can be busy, with several groups talking at once. Tell the ranger if you need a quieter place to wait.",
                    "touch_note": "You may touch the benches and the posts of the hut. CHECK: ask the rangers whether visitors may hold a walking stick here.",
                    "audio_more": "The ranger knows this family well and follows trackers who found them early this morning. You can ask the ranger questions at any time, before, during or after the visit.",
                }},
                {"position": 2000, "data": {
                    "ref": "gorilla-trekking-briefing-2",
                    "tour_id": TREK_TOUR_REF,
                    "position": 2,
                    "title": "Before we walk",
                    "text": "Wear strong shoes and long trousers. Bring water and a rain jacket. If you feel sick, or you have a cold or a cough, tell the ranger now. Gorillas can catch human illnesses.",
                    "simple_text": "Strong shoes. Long trousers. Water. Rain jacket. Feeling sick? Tell the ranger now.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Strong shoes, long trousers", "Water and a rain jacket", "Feeling sick? Tell the ranger"],
                    "audio_description": "Stop 2. Before we walk. Check that you are wearing strong shoes and long trousers. Make sure you have water and a rain jacket, because it can rain in the forest at any time. If you feel sick, or you have a cold or a cough, tell the ranger now, before we leave. Gorillas can catch illnesses from people. CHECK: confirm the rangers’ rule for visitors who are unwell.",
                    "sign_text": "Strong shoes, water, a rain jacket; if you feel sick, tell the ranger now.",
                    "sensory_note": "The hut is still busy here. Rain on the roof can be loud.",
                    "touch_note": "Nothing to touch at this stop. Check your own shoes and bag.",
                    "audio_more": "Long trousers protect your legs from stinging nettles and ants on the path. CHECK: ask the rangers whether gloves and walking sticks are offered at the hut.",
                }},
                {"position": 3000, "data": {
                    "ref": "gorilla-trekking-briefing-3",
                    "tour_id": TREK_TOUR_REF,
                    "position": 3,
                    "title": "The forest walk",
                    "text": "The path is muddy, steep and slippery. Walk slowly behind the ranger and keep to the path. You can ask for a break at any time.",
                    "simple_text": "The path is muddy and steep. Walk slowly behind the ranger. Ask for a break any time.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Walk behind the ranger", "Go slowly", "Ask for a break"],
                    "audio_description": "Stop 3. The forest walk. The path goes up and down through thick forest. It is muddy, steep and slippery in places, with roots and stones underfoot. Walk slowly, stay behind the ranger, and keep to the path. You can ask for a break at any time: tap I need a break on your phone, or tell the ranger, and the whole group stops.",
                    "sign_text": "The path is muddy and steep; walk slowly behind the ranger, and rest any time.",
                    "sensory_note": "The forest is shaded and quiet, with birdsong. It can be cold and wet, and the path is slippery.",
                    "touch_note": "You may hold the ranger’s hand or arm on steep parts. Do not grab plants beside the path: some sting. CHECK: confirm with the rangers that they offer a hand on steep parts.",
                    "audio_more": "Porters can carry your bag and give you a hand on steep parts. CHECK: confirm with the park that porters are available and what they cost.",
                }},
                {"position": 4000, "data": {
                    "ref": "gorilla-trekking-briefing-4",
                    "tour_id": TREK_TOUR_REF,
                    "position": 4,
                    "title": "Stay seven metres away",
                    "text": "Always stay at least seven metres from the gorillas. If a gorilla comes closer, slowly step back. Never touch them.",
                    "simple_text": "Stay seven metres from the gorillas. If one comes closer, step back slowly. Never touch.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Stay seven metres away", "Gorilla comes closer? Step back slowly", "Never touch"],
                    "audio_description": "Stop 4. Keep your distance. Seven metres is about the length of two cars, end to end. Stay at least that far from the gorillas at all times. If a gorilla walks towards you, take slow steps back, and the ranger will help you. Never touch a gorilla, even if it comes very close or touches you first.",
                    "sign_text": "Always stay seven metres away; if one comes closer, step back; never touch.",
                    "sensory_note": "The group stands close together and very still here. Gorillas may move suddenly.",
                    "touch_note": "Do not touch the gorillas or the plants they are eating. Keep your hands close to your body.",
                    "audio_more": "Young gorillas are curious and sometimes walk up to people. Stay calm, step back slowly, and let the ranger guide you.",
                }},
                {"position": 5000, "data": {
                    "ref": "gorilla-trekking-briefing-5",
                    "tour_id": TREK_TOUR_REF,
                    "position": 5,
                    "title": "How to behave near the gorillas",
                    "text": "Speak quietly and move slowly. Do not point at the gorillas or stare into their eyes. If a gorilla charges, crouch down, look away and stay still. Follow the ranger.",
                    "simple_text": "Be quiet. Move slowly. No pointing or staring. If a gorilla runs at you: crouch, look away, stay still.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Speak softly", "Move slowly", "No pointing, no staring", "Charge? Crouch, look away"],
                    "audio_description": "Stop 5. Near the gorillas. When you are with the family, speak in a quiet voice and move slowly. Do not point at the gorillas, and do not look straight into their eyes. If a gorilla runs towards you, crouch down, look at the ground and stay still until it moves away. The ranger stays beside the group and tells you what to do.",
                    "sign_text": "Be quiet and move slowly; if a gorilla charges, crouch, look away, stay still.",
                    "sensory_note": "Everyone is very quiet here. Gorillas may make sudden loud sounds, such as chest beating or grunting.",
                    "touch_note": "Do not touch the gorillas. Keep your hands close to your body.",
                    "audio_more": "A charge is usually a warning, not an attack. The big male, the silverback, may beat his chest or run past to show he is in charge. Staying low and still tells him you are no threat.",
                }},
                {"position": 6000, "data": {
                    "ref": "gorilla-trekking-briefing-6",
                    "tour_id": TREK_TOUR_REF,
                    "position": 6,
                    "title": "Photos and leaving",
                    "text": "You may take photos, but never with flash. Keep your phone on silent. When the hour is over, we all walk back together.",
                    "simple_text": "Photos are OK. No flash. Phone on silent. We walk back together.",
                    "marker_id": None,
                    "status": "draft",
                    "picture_steps": ["Photos without flash", "Phone on silent", "Walk back together"],
                    "audio_description": "Stop 6. Photos and leaving. You may take photos, but turn off the flash first, because a bright flash can frighten the gorillas. Keep your phone on silent so it does not ring near them. When the hour is over, the ranger tells the group, and we all walk back to the briefing hut together. Nobody stays behind or walks back alone.",
                    "sign_text": "No flash photos, phone on silent, and we all walk back together.",
                    "sensory_note": "Camera clicks and phone sounds can startle the gorillas, so the group keeps phones silent.",
                    "touch_note": "Nothing to touch at this stop.",
                    "audio_more": "Back at the hut, you can ask the ranger more about the gorilla family you met. CHECK: ask the park whether visitors receive a trekking certificate.",
                }},
        ]
        self.step = "reading stops"
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        have = [s["data"].get("ref", "") for s in stops]
        top = stops[0]["position"] if len(stops) > 0 else 0
        for i in range(len(wanted)):
            ref = wanted[i]["data"]["ref"]
            if not (ref in have):
                self.step = "adding stop " + ref
                top = top + 1000
                await workpeg.add_row(self.t_stops, {
                    "data": wanted[i]["data"], "position": top})
        self.step = ""

    async def load_trek(self):
        """The "Load TREK1 tour" button: the tables and any new columns
        first, then the tour."""
        if self.working:
            return
        self.working = True
        self.trek_loading = True
        self.seed_error = ""
        self.step = "finding tables"
        try:
            await self.find_tables()
            self.step = "creating tables"
            await self.create_missing()
            if self.stops_need_fields:
                self.step = "adding the new stop columns"
                await self.add_stop_fields()
            if self.tours_need_fields:
                self.step = "adding the visit info column to tours"
                await self.add_tour_fields()
            await self.seed_trek()
            await self.ensure_demo_visit_info()
        except Exception as e:
            self.seed_error = f"Loading TREK1 stopped while {self.step}: {e.message}"
        await self.load()
        if self.seed_error != "":
            toast(self.seed_error, kind="danger")
        elif self.trek_loaded:
            toast("The TREK1 tour is loaded. Check its CHECK: notes on the "
                  "Stops page.", kind="success")
        else:
            self.seed_error = ("The writes were accepted, but TREK1 is still "
                               "incomplete. Press the button again.")
            toast(self.seed_error, kind="warning")
        self.trek_loading = False
        self.working = False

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
            if self.stops_need_fields:
                self.step = "adding the new stop columns"
                await self.add_stop_fields()
            if self.tours_need_fields:
                self.step = "adding the visit info column to tours"
                await self.add_tour_fields()
            self.step = "checking the demo"
            await self.find_demo()
            if not self.demo_loaded:
                await self.seed_demo()
            tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
            demo = next((t for t in tours
                         if t["data"].get("ref", "") == DEMO_TOUR_REF), None)
            if demo is not None:
                await self.ensure_demo_language(demo)
            await self.ensure_demo_visit_info()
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

    # ---- demo stops ready without generation -------------------------------

    async def make_demo_ready(self):
        await self.make_ready(DEMO_TOUR_REF, True, [])

    async def make_hack_ready(self):
        # Sign rows only for clips that exist in cloud/media.
        await self.make_ready(HACK_TOUR_REF, True, [])

    async def make_gor_ready(self):
        # Sign rows only for clips made by make_demo_clips.py that exist in
        # cloud/media; Teta's sign-sN.mp4 placeholders are never used. Her
        # drawings are the pictures (scripts/gor1_pictures.py).
        if self.working or self.readying or self.t_stops == "":
            return
        try:
            await self.ensure_gor_sign_text()
        except Exception as e:
            toast(f"Could not add the GOR1 sign texts: {e.message}",
                  kind="danger")
            return
        await self.make_ready(GOR_TOUR_REF, True, [0, 1, 2, 3, 4])

    async def make_trek_ready(self):
        # Sign rows only for clips make_demo_clips.py saved in cloud/media.
        # Pictures: the GOR1 drawing for each stop that has one (by
        # position; 0 keeps the picture steps), as in gorilla-trekking.json.
        await self.make_ready(TREK_TOUR_REF, True, [0, 1, 0, 1, 2, 3, 4])

    async def ensure_gor_sign_text(self):
        """GOR1 stops loaded before they had a sign_text get it (the key
        safety message, under 120 characters), copying every other column.
        A sign_text already set is never overwritten."""
        texts = {  # the same texts as seed_gor and gorilla-trek.json
            "gorilla-trek-briefing-1": "We walk about one hour to the gorillas, stay one hour, then walk back together.",
            "gorilla-trek-briefing-2": "Always stay seven metres from the gorillas. If one comes closer, step back slowly.",
            "gorilla-trek-briefing-3": "Be quiet and move slowly. If a gorilla charges, crouch, look away and stay still.",
            "gorilla-trek-briefing-4": "No flash photos. Phone on silent. If you feel sick, tell the ranger now.",
        }
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        for s in stops:
            d = s["data"]
            ref = d.get("ref", "")
            have = d.get("sign_text", "")
            if (d.get("tour_id", "") == GOR_TOUR_REF and ref in texts
                    and (have is None or f"{have}".strip() == "")):
                data = {}
                for key in d:
                    data[key] = d[key]
                data["sign_text"] = texts[ref]
                await workpeg.update_row(self.t_stops, s["id"],
                                         {"data": data})

    async def make_ready(self, tour_ref, with_sign, drawings):
        """Mock media rows for each stop of one demo tour, then status
        ready. Safe to press twice: a media row whose ref exists only has
        its url brought in line with media_base(), and a stop that is
        ready is written ready again. with_sign: point sign at the real
        clip in cloud/media, for each stop whose clip the cloud says exists
        (GET /studio/media/<key>.mp4), with its real bytes; a stop without
        a clip gets no sign row. drawings: by stop position, the number N
        of the stop's drawing, /media/gor1-picture-sN.svg, used as its
        picture instead of the mock steps file; [] or 0 for none."""
        if self.working or self.readying:
            return
        if self.t_stops == "" or self.t_media == "" or self.t_tours == "":
            toast("Set up the tables first.", kind="warning")
            return
        self.readying = True
        self.readying_tour = tour_ref
        self.working = True        # hold table events until the end
        self.ready_note = ""
        self.step = "reading the tour"
        try:
            tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
            tour = next((t for t in tours
                         if t["data"].get("ref", "") == tour_ref), None)
            language = self.sign_language_of(
                tour["data"].get("sign_language", "")
                if tour is not None else "")
            if tour is not None and tour_ref == DEMO_TOUR_REF:
                await self.ensure_demo_language(tour)
            self.step = "reading stops"
            stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
            mine = [s for s in stops
                    if s["data"].get("tour_id", "") == tour_ref]
            clips = {}
            self.clip_note = ""
            if with_sign:
                self.step = "checking the sign clips in the cloud"
                clips = await self.clip_sizes(mine, language)
            self.step = "reading media"
            media = await workpeg.get_rows(self.t_media, limit=ROW_WINDOW)
            have = [m["data"].get("ref", "") for m in media]
            top = media[0]["position"] if len(media) > 0 else 0
            base = self.media_base()
            for s in mine:
                d = s["data"]
                self.step = "making media for " + d.get("ref", "")
                for row in self.mock_media(d, base, language, clips,
                                           drawings):
                    signs = [m for m in media
                             if row["format"] == "sign"
                             and m["data"].get("stop_id", "") == row["stop_id"]
                             and m["data"].get("format", "") == "sign"]
                    if len(signs) > 0:
                        # Every sign row of this stop points at the clip, so
                        # Publish cannot pick an older one.
                        for m in signs:
                            if (m["data"].get("url", "") != row["url"]
                                    or m["data"].get("cache_hash", "")
                                    != row["cache_hash"]
                                    or m["data"].get("bytes", 0)
                                    != row["bytes"]):
                                self.step = ("updating the sign row of "
                                             + d.get("ref", ""))
                                await workpeg.update_row(
                                    self.t_media, m["id"], {"data": row})
                    elif row["ref"] in have:
                        # Same file, maybe an older absolute URL: keep
                        # the url in step with media_base().
                        for m in media:
                            if (m["data"].get("ref", "") == row["ref"]
                                    and m["data"].get("url", "")
                                    != row["url"]):
                                self.step = ("updating the " + row["format"]
                                             + " row of " + d.get("ref", ""))
                                await workpeg.update_row(
                                    self.t_media, m["id"], {"data": row})
                    else:
                        top = top + 1000
                        await workpeg.add_row(self.t_media,
                                              {"data": row, "position": top})
                        have.append(row["ref"])
                if d.get("status", "") != "ready":
                    self.step = "marking " + d.get("ref", "") + " ready"
                    data = {}
                    for key in d:
                        data[key] = d[key]   # update_row replaces data whole
                    data["status"] = "ready"
                    await workpeg.update_row(self.t_stops, s["id"],
                                             {"data": data})
            self.step = ""
        except Exception as e:
            self.ready_note = f"Stopped while {self.step}: {e.message}"
        await self.load()
        if self.ready_note == "":
            count = self.demo_ready
            if tour_ref == HACK_TOUR_REF:
                count = self.hack_ready
            total = DEMO_STOP_COUNT
            if tour_ref == GOR_TOUR_REF:
                count = self.gor_ready
            if tour_ref == TREK_TOUR_REF:
                count = self.trek_ready
                total = TREK_STOP_COUNT
            self.ready_note = f"{count} of {total} stops ready"
            if self.clip_note != "":
                self.ready_note = f"{self.ready_note}. {self.clip_note}"
                toast(self.ready_note, kind="warning")
            else:
                toast(self.ready_note, kind="success")
        else:
            toast(self.ready_note, kind="danger")
        self.working = False
        self.readying = False
        self.readying_tour = ""

    def sign_language_of(self, value):
        """A tour's sign_language as it keys media: trimmed, lower case,
        and "asl" when it is missing or blank. The Function and
        make_demo_clips.py do the same, so the clips made with
        cache_key("sign", "asl", ...) keep their names."""
        text = value if value is not None else ""
        text = f"{text}".strip().lower()
        return text if text != "" else MOCK_LANGUAGE

    async def ensure_demo_language(self, tour):
        """Give the DEMO1 tour row sign_language "asl" when it has none,
        copying every other column (update_row replaces data whole)."""
        raw = tour["data"].get("sign_language", "")
        if raw is not None and f"{raw}".strip() != "":
            return
        self.step = "setting DEMO1's sign language to asl"
        data = {}
        for key in tour["data"]:
            data[key] = tour["data"][key]
        data["sign_language"] = MOCK_LANGUAGE
        await workpeg.update_row(self.t_tours, tour["id"], {"data": data})

    def media_base(self):
        """Where the cloud serves media, as a path: /media/<key>.mp4 is
        resolved by each phone against the address it opened (a tunnel),
        and by the Studio against store.cloud_api. The Function's
        MEDIA_BASE_URL is the same "/media" (docs/SPEC.md, media)."""
        return "/media"

    def sign_key(self, stop, language):
        """The sign clip's cache key, as the Function and
        make_demo_clips.py: sign_text when set, else the text."""
        signed = stop.get("sign_text", "")
        if signed == "" or signed is None:
            signed = stop.get("text", "")
        return self.sha256_text("sign" + NUL + language + NUL
                                + SIGN_VOICE + NUL + signed)

    async def clip_sizes(self, mine, language):
        """{cache key: bytes} for the stops whose clip is in cloud/media.
        On any cloud problem: {} and a note, so no sign row is written or
        changed."""
        found = {}
        token = await self.cloud_token()
        if token == "":
            return found
        try:
            for s in mine:
                key = self.sign_key(s["data"], language)
                got = await http.get(f"{store.cloud_api}/studio/media/{key}.mp4",
                                     auth=token)
                if got.get("exists", False):
                    found[key] = got.get("bytes", 0)
        except Exception as e:
            self.clip_note = ("Sign clips could not be checked, so sign rows "
                              f"were left as they were: {e.message}")
            return {}
        return found

    def is_uuid(self, value):
        text = value if value is not None else ""
        if len(text) != 36:
            return False
        for i in range(36):
            if i == 8 or i == 13 or i == 18 or i == 23:
                if text[i] != "-":
                    return False
            elif text[i] not in HEX:
                return False
        return True

    async def cloud_token(self):
        """A VisitX cloud token (dev sign-in, as on the Live page), kept in
        page memory; "" with clip_note set when there is none."""
        if self.token != "":
            return self.token
        if not self.is_uuid(self.business_id.lower()):
            self.clip_note = ("Sign clips were not checked: this page's "
                              "business id is not a uuid.")
            return ""
        try:
            me = await workpeg.me()
            if me.get("id", "") == "" or me.get("role", "") == "":
                self.clip_note = ("Sign clips were not checked: Workpeg did "
                                  "not say who you are in this business.")
                return ""
            got = await http.post(f"{store.cloud_api}/auth/dev-sign-in", {
                "businessId": self.business_id.lower(),
                "businessName": (store.business if store.business != ""
                                 else "Workpeg business"),
                "subject": f"{me['id']}",
                "name": me.get("name", "") if me.get("name", "") != ""
                else "Studio member",
                "role": me["role"],
            })
            self.token = got["token"]
        except Exception as e:
            self.clip_note = ("Sign clips were not checked: the VisitX cloud "
                              f"at {store.cloud_api} did not sign in "
                              f"({e.message}).")
            return ""
        return self.token

    def mock_media(self, stop, base, language, clips, drawings):
        """One stop's media rows: sign for the real clip when clips has its
        key (with its real bytes),
        audio and picture as generate_stop's mock provider writes them.
        language is the tour's sign_language, as in the Function."""
        ref = stop.get("ref", "")
        text = stop.get("text", "")
        out = []
        # sign_text, when set, is what is signed, as in the Function.
        sign = self.sign_key(stop, language)
        if sign in clips:
            out.append(self.media_row(ref, "sign", sign,
                                      f"{base}/{sign}.mp4", clips[sign]))
        spoken = stop.get("audio_description", "")
        if spoken == "" or spoken is None:
            spoken = text
        audio = self.sha256_text("audio" + NUL + language + NUL
                                 + MOCK_AUDIO_VOICE + NUL + spoken)
        out.append(self.media_row(ref, "audio", audio,
                                  f"{base}/mock/audio/{audio}.mp3", 0))
        steps = stop.get("picture_steps", [])
        if steps is not None and len(steps) > 0:
            # Same as json.dumps(steps, ensure_ascii=False,
            # separators=(",", ":")) in the Function.
            steps_text = json.dumps(steps)
            picture = self.sha256_text("picture" + NUL + language + NUL
                                       + MOCK_PICTURE_VOICE + NUL + steps_text)
            n = stop.get("position", 0)
            drawn = drawings[n] if n >= 0 and n < len(drawings) else 0
            if drawn >= 1 and drawn <= 4:
                # Teta's drawing for this stop, copied into cloud/media by
                # scripts/gor1_pictures.py; sizes as copied there.
                sizes = [0, 844, 786, 570, 713]
                out.append(self.media_row(ref, "picture", picture,
                                          f"{base}/gor1-picture-s{drawn}.svg",
                                          sizes[drawn]))
            else:
                out.append(self.media_row(
                    ref, "picture", picture,
                    f"{base}/mock/picture/{picture}.json",
                    len(self.utf8(steps_text))))
        return out

    def media_row(self, stop_ref, media_format, digest, url, size):
        return {
            "ref": f"{stop_ref}-{media_format}-{digest[:16]}",
            "stop_id": stop_ref,
            "format": media_format,
            "url": url,
            "cache_hash": digest,
            "bytes": size,
            "created_at": dates.now("UTC", True),
        }

    # SHA-256 in plain arithmetic: a peg has no hash function and no bit
    # operators, so each bit is taken with // and %. Slow but exact; the
    # demo needs twelve short hashes.

    def utf8(self, text):
        units = codec.codes(text)      # UTF-16 code units
        out = []
        skip = False
        for k in range(len(units)):
            u = units[k]
            if skip:
                skip = False
            elif (u >= 55296 and u < 56320 and k + 1 < len(units)
                    and units[k + 1] >= 56320 and units[k + 1] < 57344):
                cp = 65536 + (u - 55296) * 1024 + (units[k + 1] - 56320)
                skip = True
                out.append(240 + cp // 262144)
                out.append(128 + (cp // 4096) % 64)
                out.append(128 + (cp // 64) % 64)
                out.append(128 + cp % 64)
            elif u < 128:
                out.append(u)
            elif u < 2048:
                out.append(192 + u // 64)
                out.append(128 + u % 64)
            else:
                out.append(224 + u // 4096)
                out.append(128 + (u // 64) % 64)
                out.append(128 + u % 64)
        return out

    def sha256_text(self, text):
        return self.sha256(self.utf8(text))

    def rotr(self, x, n):
        low = 2 ** n
        return x // low + (x % low) * (2 ** (32 - n))

    def xor3(self, x, y, z):
        out = 0
        p = 1
        for i in range(32):
            out = out + ((x // p + y // p + z // p) % 2) * p
            p = p * 2
        return out

    def choose(self, e, f, g):
        out = 0
        p = 1
        for i in range(32):
            if (e // p) % 2 == 1:
                out = out + ((f // p) % 2) * p
            else:
                out = out + ((g // p) % 2) * p
            p = p * 2
        return out

    def majority(self, a, b, c):
        out = 0
        p = 1
        for i in range(32):
            if (a // p) % 2 + (b // p) % 2 + (c // p) % 2 >= 2:
                out = out + p
            p = p * 2
        return out

    def word_hex(self, n):
        out = ""
        rest = n
        for i in range(8):
            out = HEX[rest % 16] + out
            rest = rest // 16
        return out

    def sha256(self, data):
        k = [1116352408, 1899447441, 3049323471, 3921009573, 961987163,
             1508970993, 2453635748, 2870763221, 3624381080, 310598401,
             607225278, 1426881987, 1925078388, 2162078206, 2614888103,
             3248222580, 3835390401, 4022224774, 264347078, 604807628,
             770255983, 1249150122, 1555081692, 1996064986, 2554220882,
             2821834349, 2952996808, 3210313671, 3336571891, 3584528711,
             113926993, 338241895, 666307205, 773529912, 1294757372,
             1396182291, 1695183700, 1986661051, 2177026350, 2456956037,
             2730485921, 2820302411, 3259730800, 3345764771, 3516065817,
             3600352804, 4094571909, 275423344, 430227734, 506948616,
             659060556, 883997877, 958139571, 1322822218, 1537002063,
             1747873779, 1955562222, 2024104815, 2227730452, 2361852424,
             2428436474, 2756734187, 3204031479, 3329325298]
        hv = [1779033703, 3144134277, 1013904242, 2773480762, 1359893119,
              2600822924, 528734635, 1541459225]
        size = len(data)
        msg = []
        for v in data:
            msg.append(v)          # a copy: data itself is never changed
        bits = size * 8
        msg.append(128)
        for z in range((55 - size % 64 + 64) % 64):
            msg.append(0)
        for i in range(8):
            msg.append((bits // (2 ** (8 * (7 - i)))) % 256)
        for blk in range(len(msg) // 64):
            o = blk * 64
            w = []
            for t in range(16):
                w.append(((msg[o + 4 * t] * 256 + msg[o + 4 * t + 1]) * 256
                          + msg[o + 4 * t + 2]) * 256 + msg[o + 4 * t + 3])
            for t in range(16, 64):
                x = w[t - 15]
                s0 = self.xor3(self.rotr(x, 7), self.rotr(x, 18), x // 8)
                y = w[t - 2]
                s1 = self.xor3(self.rotr(y, 17), self.rotr(y, 19), y // 1024)
                w.append((w[t - 16] + s0 + w[t - 7] + s1) % WORD)
            a = hv[0]
            b = hv[1]
            c = hv[2]
            d = hv[3]
            e = hv[4]
            f = hv[5]
            g = hv[6]
            hh = hv[7]
            for t in range(64):
                big1 = self.xor3(self.rotr(e, 6), self.rotr(e, 11),
                                 self.rotr(e, 25))
                t1 = (hh + big1 + self.choose(e, f, g) + k[t] + w[t]) % WORD
                big0 = self.xor3(self.rotr(a, 2), self.rotr(a, 13),
                                 self.rotr(a, 22))
                t2 = (big0 + self.majority(a, b, c)) % WORD
                hh = g
                g = f
                f = e
                e = (d + t1) % WORD
                d = c
                c = b
                b = a
                a = (t1 + t2) % WORD
            hv = [(hv[0] + a) % WORD, (hv[1] + b) % WORD, (hv[2] + c) % WORD,
                  (hv[3] + d) % WORD, (hv[4] + e) % WORD, (hv[5] + f) % WORD,
                  (hv[6] + g) % WORD, (hv[7] + hh) % WORD]
        return "".join([self.word_hex(v) for v in hv])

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
                    Text(f"{STOPS} needs its new optional columns: sign text, "
                         "sensory note, touch note and more for audio. Press "
                         "Set up to add them; no row changes.",
                         variant="muted", visible=self.stops_need_fields),
                    Text(f"{TOURS} needs its new optional Know before you "
                         "go and Type columns. Press Set up to add them; no "
                         "row changes.",
                         variant="muted", visible=self.tours_need_fields),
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
                    Row(
                        Expanded(Text(f"{self.demo_ready} of "
                                      f"{DEMO_STOP_COUNT} stops ready",
                                      variant="muted")),
                        self.ready_button(),
                        gap=16, align="center",
                        visible=self.demo_loaded,
                    ),
                    Text("For testing while the Function waits for review: "
                         "points sign at the demo clips in cloud/media (with "
                         "their real sizes), writes "
                         "mock audio and picture rows, and sets the DEMO1 "
                         "stops to ready. No media is generated.",
                         variant="caption",
                         visible=self.demo_loaded),
                    Row(
                        Expanded(Text("Rewrites the audio description of the "
                                      "DEMO1 stops with the latest demo "
                                      "texts. Every other field is kept.",
                                      variant="muted")),
                        self.refresh_button(),
                        gap=16, align="center",
                        visible=self.demo_loaded,
                    ),
                    Text(self.ready_note, tone="danger",
                         visible=self.ready_note != ""
                         and self.ready_note[:8] == "Stopped "),
                    Row(
                        Expanded(Text("Second demo tour HACK1",
                                      weight="semibold")),
                        self.hack_tag(),
                        gap=8, align="center",
                    ),
                    Row(
                        Expanded(Text("Hackathon room tour, sign language "
                                      "BSL, 4 stops. Its [PLACEHOLDERS] are "
                                      "for you to fill in on the Stops page.",
                                      variant="muted")),
                        self.hack_button(),
                        gap=16, align="center",
                    ),
                    Row(
                        Expanded(Text(f"{self.hack_ready} of "
                                      f"{DEMO_STOP_COUNT} stops ready",
                                      variant="muted")),
                        self.hack_ready_button(),
                        gap=16, align="center",
                        visible=self.hack_loaded,
                    ),
                    Text("Writes mock audio and picture rows, points sign "
                         "at any HACK1 clip in cloud/media and sets the "
                         "HACK1 stops to ready. A stop without a clip says "
                         "No sign video yet.",
                         variant="caption", visible=self.hack_loaded),
                    Row(
                        Expanded(Text("Third demo tour GOR1",
                                      weight="semibold")),
                        self.gor_tag(),
                        gap=8, align="center",
                    ),
                    Row(
                        Expanded(Text("Gorilla trek briefing at Volcanoes "
                                      "demo, sign language ASL, 4 stops. "
                                      "Check its CHECK: notes on the Stops "
                                      "page.", variant="muted")),
                        self.gor_button(),
                        gap=16, align="center",
                    ),
                    Row(
                        Expanded(Text(f"{self.gor_ready} of "
                                      f"{DEMO_STOP_COUNT} stops ready",
                                      variant="muted")),
                        self.gor_ready_button(),
                        gap=16, align="center",
                        visible=self.gor_loaded,
                    ),
                    Text("Writes mock audio rows, uses the trek drawings as "
                         "the pictures (run scripts/gor1_pictures.py once "
                         "on the cloud computer), points sign at any GOR1 "
                         "clip in cloud/media and sets the GOR1 stops to "
                         "ready.",
                         variant="caption", visible=self.gor_loaded),
                    Row(
                        Expanded(Text("Fourth demo tour TREK1",
                                      weight="semibold")),
                        self.trek_tag(),
                        gap=8, align="center",
                    ),
                    Row(
                        Expanded(Text("Gorilla trekking briefing at Volcanoes "
                                      "National Park (demo), sign language "
                                      "ASL, 6 stops. Check its CHECK: notes "
                                      "on the Stops page.", variant="muted")),
                        self.trek_button(),
                        gap=16, align="center",
                    ),
                    Row(
                        Expanded(Text(f"{self.trek_ready} of "
                                      f"{TREK_STOP_COUNT} stops ready",
                                      variant="muted")),
                        self.trek_ready_button(),
                        gap=16, align="center",
                        visible=self.trek_loaded,
                    ),
                    Text("Writes mock audio rows, uses the trek drawings as "
                         "the pictures of stops 1, 3, 4, 5 and 6 (run "
                         "scripts/gor1_pictures.py once on the cloud "
                         "computer), points sign at any TREK1 clip in "
                         "cloud/media and sets the TREK1 stops to ready.",
                         variant="caption", visible=self.trek_loaded),
                    gap=16,
                ),
                variant="card", padding=24,
                style={"@compact": {"padding": "var(--space-md)"}},
            )

    def hack_tag(self):
        if self.hack_loaded:
            return Tag("Loaded", tone="success", dot=True)
        else:
            return Tag("Not loaded", tone="neutral", dot=True)

    def hack_button(self):
        if self.hack_loading:
            return Button("Loading HACK1...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Load HACK1 tour", variant="outline-gray",
                          icon="database-import", on_click=self.load_hack,
                          visible=not self.hack_loaded and not self.working)

    def hack_ready_button(self):
        if self.readying_tour == HACK_TOUR_REF:
            return Button("Making stops ready...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Make HACK1 stops ready (no generation)",
                          variant="outline-gray", icon="circle-check",
                          on_click=self.make_hack_ready,
                          visible=not self.readying)

    def gor_tag(self):
        if self.gor_loaded:
            return Tag("Loaded", tone="success", dot=True)
        else:
            return Tag("Not loaded", tone="neutral", dot=True)

    def gor_button(self):
        if self.gor_loading:
            return Button("Loading GOR1...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Load GOR1 tour", variant="outline-gray",
                          icon="database-import", on_click=self.load_gor,
                          visible=not self.gor_loaded and not self.working)

    def gor_ready_button(self):
        if self.readying_tour == GOR_TOUR_REF:
            return Button("Making stops ready...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Make GOR1 stops ready (no generation)",
                          variant="outline-gray", icon="circle-check",
                          on_click=self.make_gor_ready,
                          visible=not self.readying)

    def trek_tag(self):
        if self.trek_loaded:
            return Tag("Loaded", tone="success", dot=True)
        else:
            return Tag("Not loaded", tone="neutral", dot=True)

    def trek_button(self):
        if self.trek_loading:
            return Button("Loading TREK1...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Load TREK1 tour", variant="outline-gray",
                          icon="database-import", on_click=self.load_trek,
                          visible=not self.trek_loaded and not self.working)

    def trek_ready_button(self):
        if self.readying_tour == TREK_TOUR_REF:
            return Button("Making stops ready...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Make TREK1 stops ready (no generation)",
                          variant="outline-gray", icon="circle-check",
                          on_click=self.make_trek_ready,
                          visible=not self.readying)

    def ready_button(self):
        if self.readying_tour == DEMO_TOUR_REF:
            return Button("Making stops ready...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Make demo stops ready (no generation)",
                          variant="outline-gray", icon="circle-check",
                          on_click=self.make_demo_ready,
                          visible=not self.readying)

    def refresh_button(self):
        if self.refreshing:
            return Button("Refreshing DEMO1 texts...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Refresh DEMO1 texts", variant="outline-gray",
                          icon="refresh", on_click=self.refresh_demo_texts,
                          visible=not self.working)

    def tables_tag(self):
        if len(self.missing) == 0 and self.updates > 1:
            return Tag(f"{self.updates} need an update", tone="warning",
                       dot=True)
        elif len(self.missing) == 0 and self.updates == 1:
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
