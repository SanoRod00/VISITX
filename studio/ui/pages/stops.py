"""Stop review for one tour (/tours/[ref]/stops).

Lists the tour's stops in order. Each stop can be edited in place (title,
guide text, simple text), approved, or, when it is stuck in Approved, sent
for generation again. "Publish tour" sends the tour's Ready stops, with the
media URLs the Function wrote to visitx-media, to the VisitX cloud, which
serves them to visitors (docs/SPEC.md, PUT /studio/tours/:ref). Approving is a row save: the stops table's post-save
hook (the VisitX Function, owned by studio/functions/) is what starts media
generation. "Retry generation" saves the row again, unchanged, so the hook
runs again.
"""
import json

from workpeg.ui import (
    App, State, Padding, Column, Row, Wrap, Spacer, Container, Expanded,
    Text, Button, Input, TextInput, TextArea, Video, biz_url, clock,
    codec, http, navigate, on_table_change, route, set_interval, set_title,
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
