"""Stop review for one tour (/tours/[ref]/stops).

Lists the tour's stops in order. Each stop can be edited in place (title,
guide text, simple text), approved, or, when it is stuck in Approved, sent
for generation again. "Publish tour" sends the tour's Ready stops, with the
media URLs the Function wrote to visitx-media, to the VisitX cloud, which
serves them to visitors (docs/SPEC.md, PUT /studio/tours/:ref). Approving is a row save: the stops table's post-save
hook (the VisitX Function, owned by studio/functions/) is what starts media
generation. "Retry generation" saves the row again, unchanged, so the hook
runs again.

"Make stops ready (no generation)" works for any tour, for testing while
the Function waits for review: no provider is called. For each stop it
points sign at the stop's clip when the cloud has one in cloud/media under
its sign cache key (GET /studio/media/<key>.mp4, with its real bytes), adds
the mock provider's audio and picture rows only where the stop has none
(a generated or drawn file is kept), and sets the stop to ready. A stop
without a clip gets no sign row and says "No sign video yet".
"""
import json

from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Spacer, Container, Expanded,
    Text, Button, Input, TextInput, TextArea, Video, biz_url, clock,
    codec, dates, http, navigate, on_table_change, route, set_interval, set_title,
    Theme, set_color_scheme, set_theme,
    store, toast, viewport, workpeg,
)

from components import (
    EmptyState, ErrorState, LoadingState, PageHeader, StopStatusTag,
)

# Table labels, as in pages/setup.py.
VENUES = "visitx-venues"
TOURS = "visitx-tours"
STOPS = "visitx-stops"
MEDIA = "visitx-media"
ROW_WINDOW = 500

# A ref goes into the cloud's URL, and people can edit rows, so only these
# characters are sent.
REF_SAFE = "abcdefghijklmnopqrstuvwxyz0123456789-_"
HEX = "0123456789abcdef"
MOD_A = 4294967291
MOD_B = 4294967279
MOD_C = 4294967231
MOD_D = 4294967197
# generate_stop's cache key: sha256(format NUL language NUL voice NUL text),
# as in pages/setup.py. Mock URLs are /media/mock/{format}/{hash}.{ext}.
SIGN_VOICE = "sign:signapse"
MOCK_AUDIO_VOICE = "mock-en-US"
MOCK_PICTURE_VOICE = "steps-v1"
NUL = "\x00"
WORD = 4294967296          # 2 ** 32
SIGN_IN_EVERY = 60000      # ms between checks that the token is fresh
RENEW_BEFORE = 300000      # renew this many ms before it runs out


class StopsPage(App):
    tour_ref = State("")
    tour_title = State("")
    t_tours = State("")
    t_stops = State("")
    sign_play = State({})      # stop ref -> a published sign URL that plays
    media_checked = State(False)   # the cloud answered for the published tour
    media_note = State("")     # why the clips could not be checked
    stops = State([])          # this tour's stop rows, in stop order
    drafts = State(0)
    ready = State(0)
    loading = State(True)
    needs_setup = State(False)
    no_tour = State(False)
    error = State("")
    busy_id = State(0)         # the row being written, 0 when none
    approving_all = State(False)
    editing = State(0)         # the row being edited, 0 when none
    edit_title = State("")
    edit_text = State("")
    edit_simple = State("")
    edit_sign = State("")
    edit_sensory = State("")
    edit_touch = State("")
    edit_more = State("")
    token = State("")          # VisitX cloud access token: page memory only
    publishing = State(False)
    readying = State(False)    # Make stops ready is running
    cloud_note = State("")     # the last cloud problem, shown until it clears
    business_id = State("")    # from the URL; checked to be a uuid
    token_expires = State(0)   # clock.now() ms when the token runs out
    signing_in = State(False)
    sign_in_failed = State(False)  # stays until Try again: never re-asks
    sign_in_note = State("")

    async def on_mount(self):
        self.tour_ref = route.ref           # capture BEFORE the first await
        self.business_id = route.business_id
        store.page_title = "Stops"
        set_title("Stops")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")
        on_table_change(self.changed)      # register BEFORE the first await
        set_interval(self.keep_signed_in, SIGN_IN_EVERY)
        await self.load()
        await self.sign_in()
        await self.check_media()

    async def changed(self, event):
        # Only the tours and stops tables matter here; "resync" and the
        # table list come with table "" and always reload.
        if (event["table"] == "" or event["table"] == self.t_stops
                or event["table"] == self.t_tours):
            await self.load()

    async def find_tables(self):
        found = await workpeg.get_tables(TOURS)
        self.t_tours = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(STOPS)
        self.t_stops = found[0]["uuid"] if len(found) > 0 else ""
        self.needs_setup = self.t_tours == "" or self.t_stops == ""

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
                tour = next((t for t in tours
                             if t["data"]["ref"] == self.tour_ref), None)
                self.no_tour = tour is None
                self.tour_title = (tour["data"]["title"]
                                   if tour is not None else "")
                if tour is not None:
                    store.page_title = self.tour_title
                    set_title(f"{self.tour_title}: stops")
                rows = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
                mine = [s for s in rows
                        if s["data"]["tour_id"] == self.tour_ref]
                # Stop order is the position column, not the row order.
                order = sorted([s["data"]["position"] for s in mine])
                self.stops = [next((s for s in mine
                                    if s["data"]["position"] == p), None)
                              for p in order]
                self.drafts = len([s for s in mine
                                   if s["data"]["status"] == "draft"])
                self.ready = len([s for s in mine
                                  if s["data"]["status"] == "ready"])
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    async def check_media(self):
        """Ask the cloud which published sign clips exist in cloud/media
        (GET /studio/tours/:ref/media), so no stop shows an empty player.
        A clip the cloud cannot check (not under /media/) is shown."""
        ref = self.safe_ref(self.tour_ref)
        if ref == "" or self.token == "":
            return
        try:
            got = await http.get(
                f"{store.cloud_api}/studio/tours/{ref}/media",
                auth=self.token)
            play = {}
            for stop_ref in got["stops"]:
                sign = got["stops"][stop_ref].get("sign", None)
                if sign is not None and sign.get("exists", None) != False:
                    play[stop_ref] = self.from_cloud(sign["url"])
            self.sign_play = play
            self.media_checked = True
            self.media_note = ""
        except Exception as e:
            self.sign_play = {}
            self.media_checked = False
            # "Not published" only when the cloud says exactly that: any
            # other 404 (a route this cloud process does not have) says so.
            if e.status == 404 and e.problem == "tour-not-found":
                self.media_note = ("This tour is not published yet. Publish "
                                   "it to check its sign videos.")
            elif e.status == 404:
                self.media_note = ("The sign videos could not be checked: "
                                   f"the VisitX cloud answered {e.message} "
                                   "for its media check. It may be running "
                                   "older code than this page: restart "
                                   "cloud/dev.ps1.")
            elif e.status == 0:
                self.media_note = ("The VisitX cloud is unreachable at "
                                   f"{store.cloud_api}, so the sign videos "
                                   "cannot be checked.")
            elif e.status == 401:
                self.signed_out()
                self.media_note = ""
            else:
                self.media_note = ("The sign videos could not be checked "
                                   f"({e.status}): {e.message}")

    def from_cloud(self, url):
        """A media path (/media/<key>.mp4), as phones get it, made into a
        URL this page can play: on the cloud at store.cloud_api."""
        if url[:1] != "/":
            return url
        api = store.cloud_api
        if len(api) > 7 and api[len(api) - 7:] == "/api/v1":
            return api[:len(api) - 7] + url
        return api + url

    async def retry(self):
        self.loading = True
        await self.load()

    def stop_data(self, d, status):
        """Every column of a stop row, from d, with this status:
        update_row replaces data whole. The four notes are optional
        columns, so an older row may not have them."""
        return {
            "ref": d["ref"],
            "tour_id": d["tour_id"],
            "position": d["position"],
            "title": d["title"],
            "text": d["text"],
            "simple_text": d.get("simple_text", ""),
            "marker_id": d.get("marker_id", None),
            "status": status,
            "picture_steps": d.get("picture_steps", []),
            "audio_description": d.get("audio_description", ""),
            "sign_text": d.get("sign_text", ""),
            "sensory_note": d.get("sensory_note", ""),
            "touch_note": d.get("touch_note", ""),
            "audio_more": d.get("audio_more", ""),
        }

    # ---- edit in place ----------------------------------------------------

    def start_edit(self, row_id):
        row = next((s for s in self.stops if s["id"] == row_id), None)
        if row is None:
            return
        self.edit_title = row["data"]["title"]
        self.edit_text = row["data"]["text"]
        self.edit_simple = row["data"].get("simple_text", "")
        self.edit_sign = self.blank(row["data"].get("sign_text", ""))
        self.edit_sensory = self.blank(row["data"].get("sensory_note", ""))
        self.edit_touch = self.blank(row["data"].get("touch_note", ""))
        self.edit_more = self.blank(row["data"].get("audio_more", ""))
        self.editing = row_id

    def blank(self, value):
        return value if value is not None else ""

    def cancel_edit(self):
        self.editing = 0

    def set_edit_title(self, value):
        self.edit_title = value

    def set_edit_text(self, value):
        self.edit_text = value

    def set_edit_simple(self, value):
        self.edit_simple = value

    def set_edit_sign(self, value):
        self.edit_sign = value

    def set_edit_sensory(self, value):
        self.edit_sensory = value

    def set_edit_touch(self, value):
        self.edit_touch = value

    def set_edit_more(self, value):
        self.edit_more = value

    async def save_edit(self):
        if self.busy_id != 0 or self.editing == 0:
            return
        row = next((s for s in self.stops if s["id"] == self.editing), None)
        if row is None:
            self.editing = 0
            return
        if self.edit_title.strip() == "" or self.edit_text.strip() == "":
            toast("A stop needs a title and a guide text.", kind="warning")
            return
        self.busy_id = row["id"]
        # Changed words make any generated media stale, so an edited stop
        # goes back to Draft and is approved again.
        data = self.stop_data(row["data"], "draft")
        data["title"] = self.edit_title.strip()
        data["text"] = self.edit_text.strip()
        data["simple_text"] = self.edit_simple.strip()
        data["sign_text"] = self.edit_sign.strip()
        data["sensory_note"] = self.edit_sensory.strip()
        data["touch_note"] = self.edit_touch.strip()
        data["audio_more"] = self.edit_more.strip()
        try:
            await workpeg.update_row(self.t_stops, row["id"], {"data": data})
            self.editing = 0
            toast("Stop saved. Approve it again when it is right.",
                  kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        await self.load()                  # show what the server holds
        self.busy_id = 0

    # ---- approve and retry --------------------------------------------------

    async def set_status(self, row, status):
        await workpeg.update_row(self.t_stops, row["id"], {
            "data": self.stop_data(row["data"], status),
        })

    async def approve(self, row_id):
        if self.busy_id != 0 or self.approving_all:
            return
        row = next((s for s in self.stops if s["id"] == row_id), None)
        if row is None or row["data"]["status"] != "draft":
            return
        self.busy_id = row_id
        try:
            await self.set_status(row, "approved")
            toast(f"Approved: {row['data']['title']}", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        await self.load()
        self.busy_id = 0

    async def approve_all(self):
        if self.busy_id != 0 or self.approving_all:
            return
        self.approving_all = True
        drafts = [s for s in self.stops if s["data"]["status"] == "draft"]
        failed = ""
        for i in range(len(drafts)):
            try:
                await self.set_status(drafts[i], "approved")
            except Exception as e:
                failed = e.message
        await self.load()
        if failed != "":
            toast(f"Some stops were not approved: {failed}", kind="danger")
        else:
            toast(f"Approved {len(drafts)} stops", kind="success")
        self.approving_all = False

    async def retry_generation(self, row_id):
        if self.busy_id != 0 or self.approving_all:
            return
        row = next((s for s in self.stops if s["id"] == row_id), None)
        if row is None or row["data"]["status"] != "approved":
            return
        self.busy_id = row_id
        try:
            # Saved unchanged: the save itself runs the post-save hook again.
            await self.set_status(row, "approved")
            toast("Generation requested again.", kind="success")
        except Exception as e:
            toast(e.message, kind="danger")
        await self.load()
        self.busy_id = 0

    def preview(self, stop_ref):
        navigate(biz_url(f"/tours/{self.tour_ref}/stops/{stop_ref}"))

    def back(self):
        navigate(biz_url("/tours"))

    # ---- ready without generation ------------------------------------------

    async def make_ready(self):
        """The "Make stops ready (no generation)" button, for this tour."""
        if (self.readying or self.publishing or self.busy_id != 0
                or self.approving_all or self.editing != 0):
            return
        self.readying = True
        step = "finding the media table"
        note = ""
        made = 0
        signed = 0
        try:
            found = await workpeg.get_tables(MEDIA)
            t_media = found[0]["uuid"] if len(found) > 0 else ""
            if t_media == "" or self.t_stops == "" or self.t_tours == "":
                note = ("The media table is not set up here. Press Set up on "
                        "the Setup page first.")
            else:
                step = "reading the tour"
                tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
                tour = next((t for t in tours
                             if t["data"].get("ref", "") == self.tour_ref),
                            None)
                language = self.sign_language_of(
                    tour["data"].get("sign_language", "")
                    if tour is not None else "")
                step = "reading stops"
                rows = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
                mine = [r for r in rows
                        if r["data"].get("tour_id", "") == self.tour_ref]
                step = "checking the sign clips in the cloud"
                clips = {}
                checked = False
                if await self.signed_in():
                    try:
                        for r in mine:
                            key = self.sign_key(r["data"], language)
                            got = await http.get(
                                f"{store.cloud_api}/studio/media/{key}.mp4",
                                auth=self.token)
                            if got.get("exists", False):
                                clips[key] = got.get("bytes", 0)
                        checked = True
                    except Exception as e:
                        clips = {}
                        note = ("Sign clips could not be checked, so sign "
                                f"rows were left as they were: {e.message}")
                else:
                    note = ("Not signed in to the VisitX cloud, so sign "
                            "clips were not checked and sign rows were left "
                            "as they were.")
                step = "reading media"
                media = await workpeg.get_rows(t_media, limit=ROW_WINDOW)
                top = media[0]["position"] if len(media) > 0 else 0
                for r in mine:
                    d = r["data"]
                    ref = d.get("ref", "")
                    step = "making media for " + ref
                    sign = self.sign_key(d, language)
                    if checked and sign in clips:
                        signed = signed + 1
                        row = self.media_row(ref, "sign", sign,
                                             f"/media/{sign}.mp4",
                                             clips[sign])
                        signs = [m for m in media
                                 if m["data"].get("stop_id", "") == ref
                                 and m["data"].get("format", "") == "sign"]
                        # Every sign row of the stop points at the clip, so
                        # Publish cannot pick an older one.
                        for m in signs:
                            if (m["data"].get("url", "") != row["url"]
                                    or m["data"].get("bytes", 0)
                                    != row["bytes"]):
                                await workpeg.update_row(t_media, m["id"],
                                                         {"data": row})
                        if len(signs) == 0:
                            top = top + 1000
                            await workpeg.add_row(t_media, {
                                "data": row, "position": top})
                    if not any(m["data"].get("stop_id", "") == ref
                               and m["data"].get("format", "") == "audio"
                               for m in media):
                        spoken = d.get("audio_description", "")
                        if spoken == "" or spoken is None:
                            spoken = d.get("text", "")
                        audio = self.sha256_text(
                            "audio" + NUL + language + NUL
                            + MOCK_AUDIO_VOICE + NUL + spoken)
                        top = top + 1000
                        await workpeg.add_row(t_media, {
                            "data": self.media_row(
                                ref, "audio", audio,
                                f"/media/mock/audio/{audio}.mp3", 0),
                            "position": top})
                    steps = d.get("picture_steps", [])
                    if (steps is not None and len(steps) > 0
                            and not any(
                                m["data"].get("stop_id", "") == ref
                                and m["data"].get("format", "") == "picture"
                                for m in media)):
                        # Same as json.dumps(steps, ensure_ascii=False,
                        # separators=(",", ":")) in the Function.
                        steps_text = json.dumps(steps)
                        picture = self.sha256_text(
                            "picture" + NUL + language + NUL
                            + MOCK_PICTURE_VOICE + NUL + steps_text)
                        top = top + 1000
                        await workpeg.add_row(t_media, {
                            "data": self.media_row(
                                ref, "picture", picture,
                                f"/media/mock/picture/{picture}.json",
                                len(self.utf8(steps_text))),
                            "position": top})
                    if d.get("status", "") != "ready":
                        step = "marking " + ref + " ready"
                        await self.set_status(r, "ready")
                    made = made + 1
                step = ""
        except Exception as e:
            note = f"Stopped while {step}: {e.message}"
        await self.load()
        if note != "" and step != "":
            toast(note, kind="danger")
        elif note != "":
            toast(f"{made} stops ready. {note}", kind="warning")
        else:
            toast(f"{made} stops ready, {signed} with a sign video. Publish "
                  "the tour so phones get them.", kind="success")
        self.readying = False

    def sign_key(self, stop, language):
        """The sign clip's cache key, as the Function and
        make_demo_clips.py: sign_text when set, else the text."""
        signed = stop.get("sign_text", "")
        if signed == "" or signed is None:
            signed = stop.get("text", "")
        return self.sha256_text("sign" + NUL + language + NUL
                                + SIGN_VOICE + NUL + signed)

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
    # operators, so each bit is taken with // and %. Slow but exact. A copy
    # of pages/setup.py's: a page cannot call another page's methods.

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
        return "".join([self.hex8(v) for v in hv])

    # ---- publish to the cloud -----------------------------------------------

    def safe_ref(self, value):
        """value when it is 1 to 64 of a-z, 0-9, - and _, else ""."""
        text = value if value is not None else ""
        if len(text) == 0 or len(text) > 64:
            return ""
        for ch in text:
            if ch not in REF_SAFE:
                return ""
        return text

    def hash_codes(self, codes):
        """A fingerprint of a text's character codes: 32 hex digits from
        four polynomial hashes. It tells a changed tour from an unchanged
        one; it is not a cryptographic hash and guards nothing. (Formnow's
        hash_codes; Formnow is MIT licensed, Copyright (c) 2026 Workpeg.)"""
        a = 17
        b = 31
        c = 101
        d = 7919
        for code in codes:
            a = (a * 31 + code) % MOD_A
            b = (b * 37 + code) % MOD_B
            c = (c * 131 + code) % MOD_C
            d = (d * 257 + code) % MOD_D
        a = (a * 31 + len(codes)) % MOD_A
        return self.hex8(a) + self.hex8(b) + self.hex8(c) + self.hex8(d)

    def sign_language_of(self, value):
        # As in pages/setup.py: trimmed, lower case, "asl" when blank.
        text = value if value is not None else ""
        text = f"{text}".strip().lower()
        return text if text != "" else "asl"

    def hex8(self, n):
        out = ""
        rest = n
        for i in range(8):
            out = HEX[rest % 16] + out
            rest = rest // 16
        return out

    def cloud_problem(self, e):
        """One plain sentence for a failed cloud call."""
        if e.status == 0:
            return (f"The VisitX cloud is unreachable at {store.cloud_api}. "
                    "It may not be running yet. Nothing was published.")
        elif e.status == 401:
            self.signed_out()
            return ("Not signed in to the VisitX cloud. Sign in again, then "
                    "publish again.")
        elif e.problem == "join-code-taken":
            return ("Another business already uses this join code on the "
                    "VisitX cloud. Change the tour's join code.")
        else:
            return f"The VisitX cloud refused it ({e.status}): {e.message}"

    # ---- signing in to the VisitX cloud ----------------------------------
    # The same in every page that calls the cloud (docs/SPEC.md, Sign in).
    # Today this is the debug-only dev sign-in. Real sign-in replaces only
    # sign_in(): auth/start, sso.approve, auth/finish answer the same shape.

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

    def sign_in_problem(self, e):
        if e.status == 0:
            return (f"The VisitX cloud is unreachable at {store.cloud_api}. "
                    "It may not be running yet.")
        elif e.status == 404:
            return ("The VisitX cloud has dev sign-in turned off. Set "
                    "VISITX_DEBUG=1 and VISITX_DEV_SIGN_IN=1 in cloud/.env.")
        elif e.status == 403:
            return "Guests cannot sign in to the VisitX cloud."
        elif e.status == 429:
            return "Too many sign-ins. Try again in a minute."
        else:
            return (f"The VisitX cloud refused the sign-in ({e.status}): "
                    f"{e.message}")

    async def sign_in(self):
        """One attempt. On failure the page says why and waits for Try
        again; it never asks again by itself."""
        if self.signing_in:
            return
        if not self.is_uuid(self.business_id.lower()):
            self.sign_in_failed = True
            self.sign_in_note = ("This page's business id is not a uuid, so "
                                 "it cannot sign in to the VisitX cloud.")
            return
        self.signing_in = True
        try:
            me = await workpeg.me()
            if me.get("id", "") == "" or me.get("role", "") == "":
                self.token = ""
                self.sign_in_failed = True
                self.sign_in_note = ("Workpeg did not say who you are in "
                                     "this business, so the VisitX cloud "
                                     "cannot be used.")
            else:
                got = await http.post(f"{store.cloud_api}/auth/dev-sign-in", {
                    "businessId": self.business_id.lower(),
                    "businessName": (store.business if store.business != ""
                                     else "Workpeg business"),
                    "subject": f"{me['id']}",   # may be a number
                    "name": me.get("name", "") if me.get("name", "") != ""
                    else "Studio member",
                    "role": me["role"],
                })
                self.token = got["token"]
                self.token_expires = clock.now() + got["expiresIn"] * 1000
                self.sign_in_failed = False
                self.sign_in_note = ""
        except Exception as e:
            self.token = ""
            self.sign_in_failed = True
            self.sign_in_note = self.sign_in_problem(e)
        self.signing_in = False

    async def signed_in(self):
        """True when there is a token, signing in first if this page has
        not tried yet."""
        if self.token == "" and not self.sign_in_failed:
            await self.sign_in()
        return self.token != ""

    async def keep_signed_in(self):
        # Renew five minutes before the hour ends.
        if (self.token != "" and not self.signing_in
                and clock.now() > self.token_expires - RENEW_BEFORE):
            await self.sign_in()

    def signed_out(self):
        """After a 401: the token is no good any more."""
        self.token = ""
        self.sign_in_failed = True
        self.sign_in_note = ("The sign-in to the VisitX cloud has expired "
                             "or was refused.")

    async def try_sign_in(self):
        self.sign_in_failed = False
        await self.sign_in()
        await self.check_media()           # the check needs the token

    def sign_in_retry_button(self):
        if self.signing_in:
            return Button("Signing in...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Try again", variant="outline-gray",
                          icon="refresh", on_click=self.try_sign_in)

    async def publish(self):
        if self.publishing or self.busy_id != 0 or self.approving_all:
            return
        ref = self.safe_ref(self.tour_ref)
        if ref == "":
            toast("This tour's id has characters a web address cannot "
                  "carry.", kind="danger")
            return
        self.publishing = True
        self.cloud_note = ""
        body = None
        try:
            body = await self.publish_body(ref)
        except Exception as e:
            toast(e.message, kind="danger")
        if body is not None and len(body["stops"]) == 0:
            toast("No stop is Ready yet. Approve stops and wait for their "
                  "media.", kind="warning")
            body = None
        if body is not None and not await self.signed_in():
            self.cloud_note = ("Not signed in to the VisitX cloud, so "
                               "nothing was published.")
            body = None
        if body is not None:
            try:
                answer = await http.put(
                    f"{store.cloud_api}/studio/tours/{ref}", body,
                    auth=self.token)
                if answer.get("unchanged", False):
                    toast("Already published. Nothing changed.",
                          kind="info")
                else:
                    toast(f"Published {len(body['stops'])} stops. Visitors "
                          f"can join with {body['joinCode']}.",
                          kind="success")
            except Exception as e:
                self.cloud_note = self.cloud_problem(e)
                toast(self.cloud_note, kind="danger")
            await self.check_media()       # after every Publish
        self.publishing = False

    async def publish_body(self, ref):
        """The public copy of this tour: its Ready stops with their media,
        read fresh from the tables (docs/SPEC.md, "Published stop JSON")."""
        found = await workpeg.get_tables(VENUES)
        t_venues = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(MEDIA)
        t_media = found[0]["uuid"] if len(found) > 0 else ""
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        tour = next((t for t in tours if t["data"]["ref"] == ref), None)
        if tour is None:
            return None
        venues = []
        if t_venues != "":
            venues = await workpeg.get_rows(t_venues, limit=ROW_WINDOW)
        venue = next((v for v in venues
                      if v["data"]["ref"] == tour["data"]["venue_id"]), None)
        media_rows = []
        if t_media != "":
            media_rows = await workpeg.get_rows(t_media, limit=ROW_WINDOW)
        rows = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        ready = [s for s in rows if s["data"]["tour_id"] == ref
                 and s["data"]["status"] == "ready"]
        order = sorted([s["data"]["position"] for s in ready])
        stops = []
        for p in order:
            s = next((x for x in ready if x["data"]["position"] == p), None)
            d = s["data"]
            media = {}
            for m in media_rows:
                md = m["data"]
                if md.get("stop_id", "") == d["ref"]:
                    media[md.get("format", "")] = {
                        "url": md.get("url", ""),
                        "bytes": md.get("bytes", 0),
                    }
            stops.append({
                "ref": d["ref"],
                "position": d["position"],
                "title": d["title"],
                "text": d["text"],
                "simpleText": d.get("simple_text", ""),
                "markerId": d.get("marker_id", None),
                "pictureSteps": d.get("picture_steps", []),
                "audioDescription": d.get("audio_description", ""),
                "signText": self.blank(d.get("sign_text", "")),
                "sensoryNote": self.blank(d.get("sensory_note", "")),
                "touchNote": self.blank(d.get("touch_note", "")),
                "audioMore": self.blank(d.get("audio_more", "")),
                "media": media,
            })
        body = {
            "title": tour["data"]["title"],
            "joinCode": tour["data"]["join_code"],
            "signLanguage": self.sign_language_of(
                tour["data"].get("sign_language", "")),
            "venue": {
                "ref": tour["data"]["venue_id"],
                "name": venue["data"]["name"] if venue is not None else "",
            },
            "stops": stops,
            # "Know before you go" as the column holds it: JSON text, which
            # the cloud reads and checks; "" when the tour has none.
            "visitInfo": self.blank(tour["data"].get("visit_info", "")),
            # For Explore: museum, park, city-walk, event or other; "" when
            # the tour has none (the cloud lists it as other).
            "type": self.blank(tour["data"].get("type", "")),
        }
        body["fingerprint"] = self.hash_codes(codec.codes(json.dumps(body)))
        return body

    # ---- view -------------------------------------------------------------

    def build(self):
        return Padding(
            Column(
                Row(
                    Button("All tours", variant="link-gray",
                           icon="arrow-left", on_click=self.back),
                ),
                PageHeader(
                    self.header_title(),
                    f"{len(self.stops)} stops: {self.drafts} draft, "
                    f"{self.ready} ready.",
                    # Wrap: on a phone the two buttons take two lines.
                    Wrap(
                        self.publish_button(),
                        self.approve_all_button(),
                        self.ready_button(),
                        spacing=8,
                    ),
                ),
                Row(
                    Expanded(Text(self.sign_in_note, tone="danger")),
                    self.sign_in_retry_button(),
                    gap=16, align="center",
                    visible=self.sign_in_note != "",
                ),
                Text(self.cloud_note, tone="danger",
                     visible=self.cloud_note != ""),
                Text(self.media_note, variant="muted",
                     visible=self.media_note != ""),
                self.body(),
                gap=24,
            ),
            all=24,
        )

    def header_title(self):
        if self.tour_title != "":
            return self.tour_title
        else:
            return "Stops"

    def publish_button(self):
        # One primary per view: Publish is primary once nothing is Draft.
        if self.publishing:
            return Button("Publishing...", disabled=True)
        elif self.drafts > 0:
            return Button("Publish tour", variant="outline-gray",
                          icon="cloud-upload", on_click=self.publish,
                          visible=self.ready > 0 and self.busy_id == 0
                          and not self.approving_all)
        else:
            return Button("Publish tour", icon="cloud-upload",
                          on_click=self.publish,
                          visible=self.ready > 0 and self.busy_id == 0)

    def ready_button(self):
        if self.readying:
            return Button("Making stops ready...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Make stops ready (no generation)",
                          variant="outline-gray", icon="circle-check",
                          on_click=self.make_ready,
                          visible=len(self.stops) > 0 and self.busy_id == 0
                          and not self.approving_all and not self.publishing)

    def approve_all_button(self):
        if self.approving_all:
            return Button("Approving...", disabled=True)
        else:
            return Button("Approve all", icon="checks",
                          on_click=self.approve_all,
                          visible=self.drafts > 0 and self.busy_id == 0)

    def body(self):
        if self.loading:
            return LoadingState("Loading stops...")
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
                Button("All tours", variant="outline-gray",
                       on_click=self.back),
            )
        elif self.no_tour:
            return EmptyState(
                "map-2", "Tour not found",
                "It may have been removed, or it is in another business.",
                Button("All tours", variant="outline-gray",
                       on_click=self.back),
            )
        elif len(self.stops) == 0:
            return EmptyState(
                "list-check", "This tour has no stops yet",
                "Stops appear here when they are added to the tour.",
                Button("All tours", variant="outline-gray",
                       on_click=self.back),
            )
        else:
            return Column(*[self.stop_card(s) for s in self.stops], gap=16)

    def stop_card(self, s):
        if self.editing == s["id"]:
            return Container(
                Column(
                    Text(f"Stop {s['data']['position']}: editing",
                         variant="heading"),
                    Input(TextInput(value=self.edit_title,
                                    on_change=self.set_edit_title),
                          label="Title"),
                    Input(TextArea(value=self.edit_text,
                                   on_change=self.set_edit_text, rows=4),
                          label="Guide text",
                          hint="What the guide says, and what is signed. "
                               "At most 3 short sentences, common words."),
                    Input(TextArea(value=self.edit_simple,
                                   on_change=self.set_edit_simple, rows=3),
                          label="Simple text",
                          hint="Very simple words, at most 2 short "
                               "sentences."),
                    Input(TextArea(value=self.edit_sign,
                                   on_change=self.set_edit_sign, rows=3),
                          label="Sign text (optional)",
                          hint="Signed instead of the guide text. Leave "
                               "empty to sign the guide text."),
                    Input(TextArea(value=self.edit_sensory,
                                   on_change=self.set_edit_sensory, rows=2),
                          label="Sensory note (optional)",
                          hint="Noise, light or crowds at this stop."),
                    Input(TextArea(value=self.edit_touch,
                                   on_change=self.set_edit_touch, rows=2),
                          label="Touch note (optional)",
                          hint="What may be touched here, and how."),
                    Input(TextArea(value=self.edit_more,
                                   on_change=self.set_edit_more, rows=3),
                          label="More for audio (optional)",
                          hint="Extra description for audio listeners."),
                    Text("Saving sets this stop back to Draft.",
                         variant="caption"),
                    Row(
                        Spacer(),
                        Button("Cancel", variant="ghost-gray",
                               on_click=self.cancel_edit),
                        self.save_button(),
                        gap=8,
                    ),
                    gap=16,
                ),
                variant="card", padding=24,
                style={"@compact": {"padding": "var(--space-md)"}},
            )
        else:
            return Container(
                Column(
                    Row(
                        Expanded(Text(f"{s['data']['position']}. "
                                      f"{s['data']['title']}",
                                      variant="heading")),
                        StopStatusTag(s["data"]["status"]),
                        gap=8, align="center",
                    ),
                    Column(
                        Text("Guide text", variant="label"),
                        Text(s["data"]["text"]),
                        gap=4,
                    ),
                    Column(
                        Text("Simple text", variant="label"),
                        Text(s["data"].get("simple_text", ""),
                             variant="muted"),
                        gap=4,
                    ),
                    Column(
                        Text("Sign text", variant="label"),
                        Text(self.blank(s["data"].get("sign_text", ""))),
                        Text("Signed instead of the guide text.",
                             variant="caption"),
                        gap=4,
                        visible=self.blank(s["data"].get("sign_text", ""))
                        != "",
                    ),
                    Column(
                        Text("Sensory note", variant="label"),
                        Text(self.blank(s["data"].get("sensory_note", ""))),
                        gap=4,
                        visible=self.blank(s["data"].get("sensory_note", ""))
                        != "",
                    ),
                    Column(
                        Text("Touch note", variant="label"),
                        Text(self.blank(s["data"].get("touch_note", ""))),
                        gap=4,
                        visible=self.blank(s["data"].get("touch_note", ""))
                        != "",
                    ),
                    Column(
                        Text("More for audio", variant="label"),
                        Text(self.blank(s["data"].get("audio_more", ""))),
                        gap=4,
                        visible=self.blank(s["data"].get("audio_more", ""))
                        != "",
                    ),
                    Text("Approved. Waiting for media to be generated.",
                         variant="caption",
                         visible=s["data"]["status"] == "approved"),
                    self.sign_video(s),
                    self.stop_actions(s),
                    gap=16,
                ),
                variant="card", padding=24,
                style={"@compact": {"padding": "var(--space-md)"}},
            )

    def stop_actions(self, s):
        if viewport.compact:
            # On a phone the buttons wrap from the left edge.
            return Column(
                Text("Saving...", variant="muted",
                     visible=self.busy_id == s["id"]),
                Wrap(
                    Button("Preview", variant="ghost-gray", icon="eye",
                           on_click=lambda: self.preview(s["data"]["ref"]),
                           visible=self.busy_id == 0 and not self.approving_all),
                    Button("Edit", variant="ghost-gray", icon="pencil",
                           on_click=lambda: self.start_edit(s["id"]),
                           visible=self.busy_id == 0 and not self.approving_all),
                    Button("Retry generation", variant="outline-gray",
                           icon="rotate-clockwise",
                           on_click=lambda: self.retry_generation(s["id"]),
                           visible=s["data"]["status"] == "approved"
                           and self.busy_id == 0 and not self.approving_all),
                    Button("Approve", variant="outline-gray", icon="check",
                           on_click=lambda: self.approve(s["id"]),
                           visible=s["data"]["status"] == "draft"
                           and self.busy_id == 0 and not self.approving_all),
                    spacing=8,
                ),
                gap=8,
            )
        return Row(
            Text("Saving...", variant="muted",
                 visible=self.busy_id == s["id"]),
            Spacer(),
            Button("Preview", variant="ghost-gray", icon="eye",
                   on_click=lambda: self.preview(s["data"]["ref"]),
                   visible=self.busy_id == 0 and not self.approving_all),
            Button("Edit", variant="ghost-gray", icon="pencil",
                   on_click=lambda: self.start_edit(s["id"]),
                   visible=self.busy_id == 0 and not self.approving_all),
            Button("Retry generation", variant="outline-gray",
                   icon="rotate-clockwise",
                   on_click=lambda: self.retry_generation(s["id"]),
                   visible=s["data"]["status"] == "approved"
                   and self.busy_id == 0 and not self.approving_all),
            Button("Approve", variant="outline-gray", icon="check",
                   on_click=lambda: self.approve(s["id"]),
                   visible=s["data"]["status"] == "draft"
                   and self.busy_id == 0 and not self.approving_all),
            gap=8, align="center",
        )

    def sign_video(self, s):
        # A player only for a clip the cloud has: never an empty player.
        if s["data"]["status"] != "ready":
            return Text("", visible=False)
        elif self.sign_play.get(s["data"]["ref"], "") != "":
            return Column(
                Text("Sign video", variant="label"),
                Video(self.sign_play.get(s["data"]["ref"], ""),
                      controls=True, width=480, radius=8),
                Text("What visitors get from the last Publish.",
                     variant="caption"),
                gap=4,
            )
        elif self.media_checked:
            return Text("No sign video yet. Visitors on Sign video will see "
                        "captions.", variant="caption")
        else:
            return Text("", visible=False)

    def save_button(self):
        if self.busy_id != 0:
            return Button("Saving...", variant="outline-gray", disabled=True)
        else:
            return Button("Save stop", variant="outline-gray",
                          icon="device-floppy", on_click=self.save_edit)
