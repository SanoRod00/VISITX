"""New tour (/new): a title, the guide's talk, then draft stops.

Ported from Teta's Create page (origin/teta/studio, artboard
docs/design/StudioCreate.dc.html), wired to our tables instead of her mock
API. Her layout and words are kept: "Record your talk" and "Paste text",
then "Create stops".

"Create stops":
1. gives visitx-tours the status, source_text and recording columns when
   they are missing (additive: every other column is sent back as the
   server holds it, no row changes). prepare_tour needs status and
   source_text (studio/DATA.md);
2. puts a recording, when there is one, in the business's Drive (folder
   "VisitX recordings") and keeps its file id in the tour's recording;
3. adds the tour (a new ref and a join code no other tour here has) with
   status review and the pasted text in source_text;
4. splits the text into draft stops in the page, with simple rules like
   prepare_tour's mock provider (below), and adds them to visitx-stops;
5. opens the tour's Stops page, where staff edit and approve them.

The talk is not transcribed yet, so the text must be pasted. When the
prepare_tour hook is approved, set HOOK_PREPARES = True: the tour is then
saved with status processing and the Function makes the stops instead of
this page.

Splitting rules: two or more paragraphs (a blank line between them) make a
stop each; otherwise sentences are grouped in order, about three to a
stop, three to eight stops. At most eight stops: extra paragraphs join the
last. Each stop gets a title from the first six words of its first
sentence, simple text and sign text made of whole sentences (at most 140
and 120 characters; a longer first sentence is cut at a word), an audio
description,
three picture steps and [SENSORY NOTE] and [TOUCH NOTE] placeholders for
the Stops page, as prepare_tour's mock does. Refs are <tour>-draft-N, the
Function's own.
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Container, ConstrainedBox, Expanded,
    Text, Icon, Button, Audio, Input, TextInput, TextArea, Select, Progress,
    biz_url, navigate, on_table_change, set_title,
    Theme, set_color_scheme, set_theme, store, toast, workpeg,
)
from workpeg.ui.rtc import MediaRecorder, media_devices

from components import EmptyState, ErrorState, LoadingState, PageHeader

# Table labels, as in pages/setup.py.
VENUES = "visitx-venues"
TOURS = "visitx-tours"
STOPS = "visitx-stops"
ROW_WINDOW = 500
MAX_STOPS = 8
SIMPLE_LIMIT = 140
SIGN_LIMIT = 120
AUDIO_LIMIT = 220
TEXT_LIMIT = 20000         # characters of pasted text kept
RECORD_SECONDS = 1200
RECORD_BYTES = 52428800    # 50 MiB
RECORDINGS_FOLDER = "VisitX recordings"
# False: this page makes the draft stops. True once the prepare_tour hook
# is approved: the tour is saved as processing and the Function makes them.
HOOK_PREPARES = False
LETTERS = "abcdefghijklmnopqrstuvwxyz0123456789"
WORD_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'-"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SPACES = " \t\r\n"


class CreatePage(App):
    t_venues = State("")
    t_tours = State("")
    t_stops = State("")
    venue_options = State([])  # [{value: venue ref, label: name}]
    venue = State("")
    sign_language = State("asl")
    tour_type = State("")
    # A tour's optional type, for the visit app's Explore tab (docs/SPEC.md).
    type_options = State([
        {"value": "museum", "label": "Museum"},
        {"value": "park", "label": "Park or trek"},
        {"value": "city-walk", "label": "City walk"},
        {"value": "event", "label": "Event"},
        {"value": "other", "label": "Other"},
    ])
    title = State("")
    text = State("")
    title_error = State("")
    text_error = State("")
    recorder = State(None)
    recording = State(False)
    seconds = State(0)
    clip = State(None)
    clip_url = State("")
    creating = State(False)
    step = State("")
    created_ref = State("")    # the tour this page added, for a retry
    loading = State(True)
    needs_setup = State(False)
    no_venue = State(False)
    error = State("")

    async def on_mount(self):
        store.page_title = "New tour"
        set_title("New tour")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
        on_table_change(self.changed)      # register BEFORE the first await
        await self.load()

    async def changed(self, event):
        if event["table"] == "" or event["table"] == self.t_venues:
            await self.load()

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
                self.venue_options = [{"value": v["data"]["ref"],
                                       "label": v["data"]["name"]}
                                      for v in venues]
                self.no_venue = len(venues) == 0
                if self.venue == "" and len(venues) > 0:
                    self.venue = venues[0]["data"]["ref"]
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def retry(self):
        self.loading = True
        await self.load()

    def open_setup(self):
        navigate(biz_url("/setup"))

    def set_title_value(self, value):
        self.title = value
        self.title_error = ""

    def set_text(self, value):
        self.text = value
        self.text_error = ""

    def set_venue(self, value):
        self.venue = value

    def set_sign_language(self, value):
        self.sign_language = value

    def set_tour_type(self, value):
        self.tour_type = value

    # ---- Recording ---------------------------------------------------------

    async def record(self):
        if self.recording or self.creating:
            return
        try:
            stream = await media_devices.get_user_media({"audio": True})
            rec = MediaRecorder(stream, max_seconds=RECORD_SECONDS,
                                max_bytes=RECORD_BYTES)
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
        if event["file"] is not None:
            toast("Recording kept. It is saved with the tour.", kind="info")

    def clear_clip(self):
        if self.creating:
            return
        self.clip = None
        self.clip_url = ""
        self.seconds = 0

    # ---- Text rules (no .split() in a peg: characters are walked) ----------

    def clean(self, value):
        """One line: every run of spaces, tabs and line breaks becomes one
        space."""
        out = ""
        gap = False
        for ch in value:
            if ch in SPACES:
                gap = True
            else:
                if gap and out != "":
                    out = out + " "
                out = out + ch
                gap = False
        return out

    def paragraphs(self, value):
        """Blocks of text with a blank line between them."""
        found = []
        para = ""
        line = ""
        for ch in value + "\n":
            if ch == "\n":
                if line.strip() == "":
                    if para.strip() != "":
                        found.append(self.clean(para))
                    para = ""
                else:
                    para = para + " " + line
                line = ""
            elif ch != "\r":
                line = line + ch
        if para.strip() != "":
            found.append(self.clean(para))
        return found

    def sentences(self, value):
        """A sentence ends at . ! or ? followed by a space or the end."""
        text = self.clean(value)
        found = []
        cur = ""
        for i in range(len(text)):
            ch = text[i]
            cur = cur + ch
            if ch in ".!?" and (i == len(text) - 1 or text[i + 1] == " "):
                if cur.strip() != "":
                    found.append(cur.strip())
                cur = ""
        if cur.strip() != "":
            found.append(cur.strip())
        return found

    def groups(self, value):
        """The text of each stop, in order."""
        paras = self.paragraphs(value)
        if len(paras) >= 2:
            if len(paras) <= MAX_STOPS:
                return paras
            head = [paras[i] for i in range(MAX_STOPS - 1)]
            tail = " ".join([paras[i] for i in range(MAX_STOPS - 1,
                                                       len(paras))])
            return head + [tail]
        found = self.sentences(value)
        n = len(found)
        if n == 0:
            return []
        count = int((n + 2) / 3)
        if count < 3:
            count = 3
        if count > n:
            count = n
        if count > MAX_STOPS:
            count = MAX_STOPS
        out = []
        for g in range(count):
            first = int(g * n / count)
            last = int((g + 1) * n / count)
            out.append(" ".join([found[i] for i in range(first, last)]))
        return out

    def short(self, value, limit):
        """At most limit characters, cut at a word, ending with a full
        stop."""
        text = self.clean(value)
        if len(text) <= limit:
            return text
        cut = text[:limit - 1]
        space = -1
        for i in range(len(cut)):
            if cut[i] == " ":
                space = i
        if space > 0:
            cut = cut[:space]
        # Drop punctuation left at the cut, walking back from the end.
        end = len(cut)
        done = False
        for i in range(len(cut)):
            j = len(cut) - 1 - i
            if not done and cut[j] in ",;:-.!? ":
                end = j
            else:
                done = True
        if end > 0:
            cut = cut[:end]
        return cut + "."

    def whole_sentences(self, value, limit):
        """The first sentences that fit in limit characters together; the
        first sentence cut at a word when even it is too long."""
        out = ""
        full = False
        for s in self.sentences(value):
            if not full and len(out) + 1 + len(s) <= limit:
                out = s if out == "" else out + " " + s
            else:
                full = True
        return out if out != "" else self.short(value, limit)

    def first_words(self, value, count):
        words = []
        word = ""
        for ch in value + " ":
            if ch in WORD_CHARS:
                word = word + ch
            else:
                if word != "" and len(words) < count:
                    words.append(word)
                word = ""
        return " ".join(words)

    def stop_rows(self, tour_ref, value):
        texts = self.groups(value)
        rows = []
        for i in range(len(texts)):
            body = texts[i]
            simple = self.whole_sentences(body, SIMPLE_LIMIT)
            said = self.sentences(body)
            title = self.first_words(said[0] if len(said) > 0 else body, 6)
            rows.append({"position": (i + 1) * 1000, "data": {
                "ref": f"{tour_ref}-draft-{i + 1}",
                "tour_id": tour_ref,
                "position": i + 1,
                "title": title if title != "" else f"Stop {i + 1}",
                "text": body,
                "simple_text": simple,
                "status": "draft",
                "picture_steps": ["Pause at this stop.",
                                  "Look at the object or display in front "
                                  "of you.",
                                  "Read or listen to the short "
                                  "description."],
                "audio_description": (f"At stop {i + 1}, notice this "
                                      "display: "
                                      f"{self.short(body, AUDIO_LIMIT)}"),
                "sign_text": self.whole_sentences(simple, SIGN_LIMIT),
                "sensory_note": "[SENSORY NOTE: noise, light or crowds "
                                "here]",
                "touch_note": "[TOUCH NOTE: what may be touched here]",
                "audio_more": "",
            }})
        return rows

    def slug(self, value):
        out = ""
        dash = False
        for ch in value.lower():
            if ch in LETTERS:
                if dash and out != "":
                    out = out + "-"
                out = out + ch
                dash = False
            else:
                dash = True
        out = out[:40]
        return out if out != "" else "tour"

    def code_base(self, value):
        out = ""
        for ch in value.upper():
            if ch in UPPER and len(out) < 3:
                out = out + ch
        return (out + "TOU")[:3]

    # ---- Create --------------------------------------------------------------

    async def add_tour_fields(self):
        """Give visitx-tours the status, source_text and recording columns
        when they are missing. Additive only, as Setup's add_tour_fields."""
        got = await workpeg.get_table(self.t_tours)
        columns = got.get("columns", [])
        if columns is None:
            columns = []
        have = [c.get("id", "") for c in columns]
        extra = []
        if not ("status" in have):
            extra.append({"id": "status", "name": "Status",
                          "type": "mutable_select", "position": 7000,
                          "options": {"choices": [
                              {"ref": "draft", "tag": "Draft"},
                              {"ref": "processing", "tag": "Processing"},
                              {"ref": "review", "tag": "Review"},
                          ]},
                          "description": "Saving processing starts "
                                         "prepare_tour, once its hook is "
                                         "approved."})
        if not ("source_text" in have):
            extra.append({"id": "source_text", "name": "Source text",
                          "type": "text", "position": 8000,
                          "description": "The guide's talk, pasted on the "
                                         "New tour page. Stops are made "
                                         "from it."})
        if not ("recording" in have):
            extra.append({"id": "recording", "name": "Recording",
                          "type": "text", "position": 9000,
                          "description": "Drive file id of the recorded "
                                         "talk, in VisitX recordings."})
        if len(extra) > 0:
            await workpeg.update_table(self.t_tours,
                                       {"columns": columns + extra})

    async def save_recording(self, tour_ref):
        if self.clip is None:
            return ""
        self.step = "Saving your recording..."
        folder = await workpeg.files.ensure_path(RECORDINGS_FOLDER)
        saved = await workpeg.files.upload(self.clip, path=folder["id"])
        return f"{saved['id']}"

    async def create(self):
        if self.creating or self.recording:
            return
        name = self.title.strip()
        if name == "":
            self.title_error = "Give the tour a title."
            return
        if self.text.strip() == "":
            self.text_error = ("Paste the text of your talk. Transcription "
                               "of a recording is coming soon.")
            return
        if self.venue == "":
            toast("Pick the venue first.", kind="warning")
            return
        self.creating = True
        source = self.text.strip()[:TEXT_LIMIT]
        try:
            await self.find_tables()
            if self.needs_setup:
                self.step = ""
                self.creating = False
                return
            ref = self.created_ref
            if ref == "":
                self.step = "Getting the tours table ready..."
                await self.add_tour_fields()
                tours = await workpeg.get_rows(self.t_tours,
                                               limit=ROW_WINDOW)
                refs = [t["data"]["ref"] for t in tours]
                codes = [f"{t['data']['join_code']}".upper() for t in tours]
                base = self.slug(name)
                ref = base
                for k in range(2, 100):
                    if ref in refs:
                        ref = f"{base}-{k}"
                letters = self.code_base(name)
                code = ""
                for k in range(1, 1000):
                    if code == "" and not (f"{letters}{k}" in codes):
                        code = f"{letters}{k}"
                recording = await self.save_recording(ref)
                self.step = "Creating the tour..."
                await workpeg.add_row(self.t_tours, {
                    "data": {"ref": ref, "venue_id": self.venue,
                             "title": name, "join_code": code,
                             "sign_language": self.sign_language,
                             "type": self.tour_type,
                             "status": ("processing" if HOOK_PREPARES
                                        else "review"),
                             "source_text": source,
                             "recording": recording},
                    "position": (len(tours) + 1) * 1000,
                })
                self.created_ref = ref
            if not HOOK_PREPARES:
                self.step = "Splitting your talk into stops..."
                stops = await workpeg.get_rows(self.t_stops,
                                               limit=ROW_WINDOW)
                have = [s["data"].get("ref", "") for s in stops]
                rows = self.stop_rows(ref, source)
                for i in range(len(rows)):
                    if not (rows[i]["data"]["ref"] in have):
                        await workpeg.add_row(self.t_stops, rows[i])
                toast(f"{len(rows)} draft stops are ready to check",
                      kind="success")
            else:
                toast("The tour is being prepared. Its stops appear on "
                      "the next page.", kind="success")
            self.created_ref = ""
            self.creating = False
            self.step = ""
            navigate(biz_url(f"/tours/{ref}/stops"))
        except Exception as e:
            toast(e.message, kind="danger")
            self.creating = False
            self.step = ""

    # ---- View ------------------------------------------------------------------

    def build(self):
        return Padding(
            ConstrainedBox(
                Column(
                    PageHeader("New tour", "Talk the way you always do. "
                               "VisitX turns it into stops for every "
                               "visitor.",
                               # Two buttons, one shown: a helper's call
                               # cannot be a Component's argument.
                               Row(
                                   Button("Creating...", disabled=True,
                                          visible=self.creating),
                                   Button("Create stops", icon="sparkles",
                                          on_click=self.create,
                                          visible=not self.creating
                                          and not self.loading
                                          and self.error == ""
                                          and not self.needs_setup
                                          and not self.no_venue),
                               )),
                    self.body(),
                    gap=24,
                ),
                max_width=720,
            ),
            all=24,
        )

    def body(self):
        if self.loading:
            return LoadingState("Loading...")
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
        elif self.no_venue:
            return EmptyState(
                "building", "No venue yet",
                "A tour belongs to a venue. Load a demo tour on the Setup "
                "page to add one.",
                Button("Go to Setup", on_click=self.open_setup),
            )
        else:
            return Column(
                Input(TextInput(value=self.title,
                                on_change=self.set_title_value,
                                placeholder="Gorilla trek briefing"),
                      label="Tour title", message=self.title_error),
                Row(
                    Expanded(Select(options=self.venue_options,
                                    value=self.venue,
                                    on_change=self.set_venue,
                                    label="Venue")),
                    Expanded(Select(options=[
                        {"value": "asl", "label": "ASL"},
                        {"value": "bsl", "label": "BSL"},
                    ], value=self.sign_language,
                        on_change=self.set_sign_language,
                        label="Sign language")),
                    gap=16,
                ),
                Select(options=self.type_options, value=self.tour_type,
                       on_change=self.set_tour_type, label="Type",
                       placeholder="Not set (shows as Other)",
                       hint="Visitors find the tour under this in Explore."),
                Container(
                    Column(
                        Row(
                            Icon("microphone", size=24),
                            Expanded(Column(
                                Text("Record your talk", variant="heading"),
                                Text("Give your normal briefing into the "
                                     "microphone.", variant="muted"),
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
                        Text("Transcription coming soon, paste the text "
                             "for now. The recording is saved with the "
                             "tour.", variant="caption"),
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
                                Text("Your script, brochure or audio guide "
                                     "text.", variant="muted"),
                                gap=4,
                            )),
                            align="center", gap=16,
                        ),
                        Input(TextArea(value=self.text,
                                       on_change=self.set_text, rows=8),
                              label="Text of your talk",
                              hint="Leave a blank line between stops, or "
                                   "VisitX groups your sentences into "
                                   "three to eight stops.",
                              message=self.text_error),
                        gap=16,
                    ),
                    variant="card", padding=24,
                    style={"@compact": {"padding": "var(--space-md)"}},
                ),
                Column(
                    Progress(aria_label="Creating stops"),
                    Text(self.step, variant="muted"),
                    gap=8, visible=self.creating,
                ),
                gap=24,
            )

    def record_button(self):
        if self.recording:
            return Button("Stop", variant="outline-gray",
                          icon="player-stop", on_click=self.stop)
        else:
            return Button("Record", variant="outline-gray",
                          icon="microphone", on_click=self.record)
