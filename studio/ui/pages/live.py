"""Live tour (/live): the guide's screen for one tour, picked by join code
(DEMO1 by default; HACK1, GOR1 and TREK1 are the other demo tours). The picker
lists every tour with a join code, so a tour appears once Setup loads it.
The join code, the share links and the QR code follow the picked tour.

"Start tour" adds a sessions row. Next and Back move current_position on
that row. Every change is saved in Workpeg first (the record), then sent to
the VisitX cloud (the broadcast), which pushes it to visitors' phones over
SSE (docs/SPEC.md, /studio/sessions). If the cloud call fails, the row is
already right: the page says so and offers to send it again.

Replies from visitors' phones wait on the cloud. Every 2 seconds this page
collects them (GET /studio/replies, each leased for 120 s), writes each one
to the replies table unless a row already holds its id in `ref`, then
acknowledges exactly those ids so the cloud deletes them. A lost
acknowledgement or an expired lease never writes a row twice. They show
here, newest first.

The guide's authority is their Workpeg sign-in, carried to the cloud as a
short-lived access token kept only in this page's State. The sessions
row's guide_token column is unused and stays "pending".
"""
from workpeg.ui import (
    App, State, Padding, Column, Row, Spacer, Container, Expanded, Text,
    Accordion, AccordionItem, Button, Icon, Image, Input, Modal, Tag,
    TextArea, TextInput, Select, StatusBanner, Theme, Wrap, biz_url, clock, copy,
    dates, http, navigate, on_table_change, route, set_color_scheme,
    set_interval, set_theme, set_title, store, toast, viewport, workpeg,
)

from components import EmptyState, ErrorState, LoadingState, PageHeader

# Table labels, as in pages/setup.py.
TOURS = "visitx-tours"
STOPS = "visitx-stops"
SESSIONS = "visitx-sessions"
REPLIES = "visitx-replies"
DEFAULT_CODE = "DEMO1"
CODE_SAFE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
ROW_WINDOW = 500
REPLY_WINDOW = 50
COLLECT_EVERY = 2000       # ms between reply collections
COLLECT_LIMIT = 100
VISITORS_EVERY = 5000      # ms between counts of connected phones

# A ref goes into the cloud's URL, and people can edit rows, so only these
# characters are sent.
REF_SAFE = "abcdefghijklmnopqrstuvwxyz0123456789-_"
HEX = "0123456789abcdef"
# Where the join link and the QR code open: Teta's app (docs/INTEGRATION.md).
# The cloud sends /join/<CODE>[?format=] on to /?code=<CODE>, where her join
# screen joins at once. The audio link stays /audio.html?code=, and the old
# /visit.html?code= page still works.
JOIN_PATH = "/join/"
JOIN_FORMAT = "?format="
# What the guide says out loud ("open <address><JOIN_ENTRY> and type the
# code"): the page that asks for a code, the app's home.
JOIN_ENTRY = ""

# The public address is a host name (and port) only, so a link or the QR
# code can never carry anything else.
HOST_SAFE = "abcdefghijklmnopqrstuvwxyz0123456789.-:"
SIGN_IN_EVERY = 60000      # ms between checks that the token is fresh
RENEW_BEFORE = 300000      # renew this many ms before it runs out
# The alert every phone shows full screen (docs/SPEC.md, /alert).
ALERT_TYPE = "evacuate"
ALERT_MESSAGE = "Please walk to the nearest exit with your guide."
CAPTION_MAX = 500          # the cloud's limit for one caption


class LivePage(App):
    t_tours = State("")
    t_stops = State("")
    t_sessions = State("")
    t_replies = State("")
    tour_ref = State("")
    code = State("DEMO1", persist=True)  # the picked tour's join code
    tour_options = State([])   # [{value: join code, label}] for the picker
    # Where phones open VisitX: the cloud through a public tunnel, such as
    # https://name.ngrok-free.app. A preference of this browser, not a
    # business's data, so it may persist (AGENTS.md section 8). The Studio
    # itself keeps calling the cloud at store.cloud_api.
    public_address = State("", persist=True)
    address_draft = State("")
    address_note = State("")   # why the typed address was refused
    address_public = State(False)  # set, and not localhost or 127.0.0.1
    tour_title = State("")
    titles = State([])         # stop titles in stop order
    session_id = State(0)      # Workpeg row id of the live session, 0 when none
    session = State({})        # that row's data
    position = State(1)
    current_title = State("")
    next_title = State("")     # the stop after this one, "" at the last
    joined_count = State(0)    # phones following the live session
    visitor_lines = State([])  # "2 on Sign video", ... for the Visitors card
    # Phones per format, for the tags under the count (GuideLive artboard).
    format_counts = State({"sign": 0, "audio": 0, "picture": 0,
                           "captions": 0, "text": 0})
    choosing = State(0)        # joined, no format picked yet
    visitors_note = State("")  # why the count could not be read
    counting = State(False)
    replies = State([])        # [{label, at}], newest first
    latest_reply = State("")   # the newest reply, under Back and Next
    confirming_alert = State(False)
    sending_alert = State(False)
    alert_sent = State(False)  # shown as a tag beside the live status
    alert_note = State("")     # why the alert was not sent, in its dialog
    captions_open = State(False)
    caption_text = State("")
    sending_caption = State(False)
    last_caption = State("")   # confirmed inside the dialog, not a toast
    caption_note = State("")   # why the caption was not sent
    loading = State(True)
    needs_setup = State(False)
    no_tour = State(False)
    error = State("")
    starting = State(False)
    moving = State(False)
    confirming_end = State(False)
    ending = State(False)
    token = State("")          # VisitX cloud access token: page memory only
    cloud_note = State("")     # the last cloud problem, shown until it clears
    resending = State(False)
    collecting = State(False)
    collect_note = State("")   # why replies are not arriving, "" when they are
    business_id = State("")    # from the URL; checked to be a uuid
    token_expires = State(0)   # clock.now() ms when the token runs out
    signing_in = State(False)
    sign_in_failed = State(False)  # stays until Try again: never re-asks
    sign_in_note = State("")

    async def on_mount(self):
        self.business_id = route.business_id  # capture BEFORE the first await
        store.page_title = "Live tour"
        set_title("Live tour")
        # The GuideLive artboard: dark forest page, cream text, amber Next.
        # set_theme is app-wide, so every other page puts the Studio's own
        # theme back in its on_mount (main.py's Theme, system scheme).
        set_color_scheme("dark")
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20",
                        page="#0B2A20", bg="#0B2A20", surface="#12342A",
                        sidebar="#0B2A20", fg="#FBF7EF", muted="#B9CEC3",
                        border="#2E5A4B", radius="12px"))
        on_table_change(self.changed)      # register BEFORE the first await
        set_interval(self.collect, COLLECT_EVERY)
        set_interval(self.keep_signed_in, SIGN_IN_EVERY)
        set_interval(self.count_visitors, VISITORS_EVERY)
        self.address_draft = self.public_address
        self.address_public = self.is_public(self.public_address)
        await self.load()
        await self.sign_in()

    async def changed(self, event):
        # Sessions and replies change during a tour; tours and stops may be
        # edited meanwhile. "resync" and the table list come with table "".
        if (event["table"] == "" or event["table"] == self.t_sessions
                or event["table"] == self.t_replies
                or event["table"] == self.t_stops
                or event["table"] == self.t_tours):
            await self.load()

    async def find_tables(self):
        found = await workpeg.get_tables(TOURS)
        self.t_tours = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(STOPS)
        self.t_stops = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(SESSIONS)
        self.t_sessions = found[0]["uuid"] if len(found) > 0 else ""
        found = await workpeg.get_tables(REPLIES)
        self.t_replies = found[0]["uuid"] if len(found) > 0 else ""
        self.needs_setup = (self.t_tours == "" or self.t_stops == ""
                            or self.t_sessions == "" or self.t_replies == "")

    async def load(self):
        try:
            await self.find_tables()
            if not self.needs_setup:
                await self.load_tour()
                if not self.no_tour:
                    await self.load_session()
                    await self.load_replies()
            self.error = ""
        except Exception as e:
            self.error = e.message
        self.loading = False

    def is_code(self, value):
        """A join code goes into links and the QR code: 4 to 12 letters
        and digits only."""
        text = value if value is not None else ""
        if len(text) < 4 or len(text) > 12:
            return False
        for ch in text:
            if ch not in CODE_SAFE:
                return False
        return True

    async def pick_tour(self, value):
        if value == self.code or self.starting or self.moving or self.ending:
            return
        self.code = value
        self.cloud_note = ""
        self.loading = True
        await self.load()

    async def load_tour(self):
        tours = await workpeg.get_rows(self.t_tours, limit=ROW_WINDOW)
        usable = [t for t in tours
                  if self.is_code(t["data"].get("join_code", ""))]
        self.tour_options = [{
            "value": t["data"]["join_code"],
            "label": f"{t['data']['title']} ({t['data']['join_code']})",
        } for t in usable]
        codes = [t["data"]["join_code"] for t in usable]
        if not (self.code in codes) and len(codes) > 0:
            self.code = (DEFAULT_CODE if DEFAULT_CODE in codes
                         else codes[0])
        tour = next((t for t in usable
                     if t["data"]["join_code"] == self.code), None)
        self.no_tour = tour is None
        self.tour_ref = tour["data"]["ref"] if tour is not None else ""
        self.tour_title = tour["data"]["title"] if tour is not None else ""
        stops = await workpeg.get_rows(self.t_stops, limit=ROW_WINDOW)
        mine = [s for s in stops if s["data"]["tour_id"] == self.tour_ref]
        order = sorted([s["data"]["position"] for s in mine])
        self.titles = [next((s["data"]["title"] for s in mine
                             if s["data"]["position"] == p), "")
                       for p in order]

    async def load_session(self):
        # Rows come newest first, so the first live one is the current one.
        sessions = await workpeg.get_rows(self.t_sessions, limit=ROW_WINDOW)
        live = next((s for s in sessions
                     if s["data"]["tour_id"] == self.tour_ref
                     and s["data"]["status"] == "live"), None)
        self.session_id = live["id"] if live is not None else 0
        self.session = live["data"] if live is not None else {}
        self.position = (live["data"].get("current_position", 1)
                         if live is not None else 1)
        # A stop removed mid-tour must not break the page.
        self.current_title = (self.titles[self.position - 1]
                              if self.position >= 1
                              and self.position <= len(self.titles)
                              else "")
        self.next_title = (self.titles[self.position]
                           if self.position >= 1
                           and self.position < len(self.titles)
                           else "")
        if self.session_id == 0:
            self.joined_count = 0
            self.visitor_lines = []
            self.format_counts = {"sign": 0, "audio": 0, "picture": 0,
                                  "captions": 0, "text": 0}
            self.choosing = 0
            self.visitors_note = ""

    async def load_replies(self):
        if self.session_id == 0:
            self.replies = []
            self.latest_reply = ""
            return
        rows = await workpeg.get_rows(self.t_replies, limit=REPLY_WINDOW)
        mine = [r for r in rows
                if r["data"]["session_id"] == self.session["ref"]]
        # Newest on top: Workpeg row ids grow with each new row.
        ids = sorted([r["id"] for r in mine])[::-1]
        # The words on the visitor's card (visit/src/screens/ReplyScreen.tsx,
        # and the audio guide's three), so guide and visitor read the same.
        # "write" is the card's old id, still in older rows.
        labels = {
            "yes": "Yes", "no": "No", "repeat": "Please repeat",
            "write-down": "Please write it down",
            "write": "Please write it down", "need-break": "I need a break",
            "toilet": "Where is the toilet?",
            "question": "I have a question", "help": "Help",
            "help-moving": "I need help moving",
            "describe-again": "Please describe again",
            "can-touch": "Can I touch it?",
        }
        self.replies = [next(({
            "label": labels.get(r["data"].get("card_id", ""),
                                r["data"].get("text", "")),
            # The two that need the guide to act now are highlighted.
            "urgent": (r["data"].get("card_id", "") == "help"
                       or r["data"].get("card_id", "") == "help-moving"),
            "at": dates.format(dates.to_epoch(r["created_at"][:19], "UTC"),
                               "time"),
        } for r in mine if r["id"] == i), None) for i in ids]
        # No toast for a reply: on a phone it would sit over the controls.
        # The newest one shows under Back and Next instead.
        self.latest_reply = (f"{self.replies[0]['at']}  "
                             f"{self.replies[0]['label']}"
                             if len(self.replies) > 0 else "")

    async def retry(self):
        self.loading = True
        await self.load()

    # ---- actions ------------------------------------------------------------

    async def start(self):
        if self.starting or self.session_id != 0 or self.no_tour:
            return
        self.starting = True
        ref = f"session-{clock.now()}"
        saved = False
        try:
            sessions = await workpeg.get_rows(self.t_sessions, limit=1)
            top = sessions[0]["position"] if len(sessions) > 0 else 0
            await workpeg.add_row(self.t_sessions, {
                "data": {
                    "ref": ref,
                    "tour_id": self.tour_ref,
                    "guide_token": "pending",
                    "current_position": 1,
                    "status": "live",
                    "started_at": dates.now("UTC", True),
                },
                "position": top + 1000,
            })
            saved = True
        except Exception as e:
            toast(e.message, kind="danger")
        if saved:
            self.alert_sent = False
            if await self.cloud_start(ref):
                toast(f"The tour is live. Visitors can join with "
                      f"{self.code}.",
                      kind="success")
        await self.load()
        self.starting = False

    def session_data(self, position, status):
        """Every column of the session row: update_row replaces data whole."""
        return {
            "ref": self.session["ref"],
            "tour_id": self.session["tour_id"],
            "guide_token": self.session["guide_token"],
            "current_position": position,
            "status": status,
            "started_at": self.session.get("started_at", None),
        }

    async def move(self, step):
        if self.moving or self.session_id == 0:
            return
        target = self.position + step
        if target < 1 or target > len(self.titles):
            return
        self.moving = True
        ref = self.session["ref"]
        saved = False
        try:
            await workpeg.update_row(self.t_sessions, self.session_id, {
                "data": self.session_data(target, "live"),
            })
            saved = True
        except Exception as e:
            toast(e.message, kind="danger")
        if saved:
            await self.cloud_cue(ref, target)
        await self.load()                  # show what the server holds
        self.moving = False

    async def next_stop(self):
        await self.move(1)

    async def previous_stop(self):
        await self.move(-1)

    def ask_end(self):
        self.confirming_end = True

    def keep_going(self):
        self.confirming_end = False

    async def end(self):
        if self.ending or self.session_id == 0:
            return
        self.ending = True
        ref = self.session["ref"]
        saved = False
        try:
            await workpeg.update_row(self.t_sessions, self.session_id, {
                "data": self.session_data(self.position, "ended"),
            })
            self.confirming_end = False
            saved = True
        except Exception as e:
            toast(e.message, kind="danger")
        if saved:
            self.alert_sent = False
            if await self.cloud_end(ref):
                toast("The tour has ended.", kind="success")
        await self.load()
        self.ending = False

    # ---- alert and captions: cloud only, nothing to save in Workpeg -------

    def cloud_refusal(self, e):
        """One plain sentence for a failed alert or caption."""
        if e.status == 0:
            return (f"The VisitX cloud is unreachable at {store.cloud_api}, "
                    "so visitors' phones did not get it.")
        elif e.status == 401:
            self.signed_out()
            return ("This page is not signed in to the VisitX cloud, so "
                    "visitors' phones did not get it.")
        elif e.problem == "session-ended":
            return "The cloud has already ended this tour."
        else:
            return (f"The VisitX cloud refused it ({e.status}): "
                    f"{e.message}")

    def ask_alert(self):
        self.alert_note = ""
        self.confirming_alert = True

    def close_alert(self):
        self.confirming_alert = False

    async def send_alert(self):
        if self.sending_alert or self.session_id == 0:
            return
        ref = self.safe_ref(self.session["ref"])
        if ref == "":
            self.alert_note = "This session's id cannot be sent to the cloud."
            return
        if not await self.signed_in():
            self.alert_note = ("This page is not signed in to the VisitX "
                               "cloud, so the alert cannot be sent.")
            return
        self.sending_alert = True
        try:
            await http.post(f"{store.cloud_api}/studio/sessions/{ref}/alert",
                            {"type": ALERT_TYPE, "message": ALERT_MESSAGE},
                            auth=self.token)
            self.confirming_alert = False
            # A tag beside the live status, not a toast: on a phone a toast
            # sits over the controls the guide may need next.
            self.alert_sent = True
        except Exception as e:
            self.alert_note = self.cloud_refusal(e)
        self.sending_alert = False

    def open_captions(self):
        self.last_caption = ""
        self.caption_note = ""
        self.captions_open = True

    def close_captions(self):
        self.captions_open = False

    def set_caption_text(self, value):
        self.caption_text = value

    async def send_caption(self):
        text = self.caption_text.strip()
        if self.sending_caption or self.session_id == 0 or text == "":
            return
        if len(text) > CAPTION_MAX:
            self.caption_note = (f"At most {CAPTION_MAX} characters at a "
                                 "time. Send it in parts.")
            return
        ref = self.safe_ref(self.session["ref"])
        if ref == "":
            self.caption_note = "This session's id cannot be sent to the cloud."
            return
        if not await self.signed_in():
            self.caption_note = ("This page is not signed in to the VisitX "
                                 "cloud, so captions cannot be sent.")
            return
        self.sending_caption = True
        try:
            await http.post(
                f"{store.cloud_api}/studio/sessions/{ref}/captions",
                {"text": text, "final": True}, auth=self.token)
            # Confirmed in the dialog, which stays open for the next line.
            self.caption_text = ""
            self.last_caption = text
            self.caption_note = ""
        except Exception as e:
            self.caption_note = self.cloud_refusal(e)
        self.sending_caption = False

    def open_setup(self):
        navigate(biz_url("/setup"))

    # ---- the cloud: sent after Workpeg has saved --------------------------

    def safe_ref(self, value):
        """value when it is 1 to 64 of a-z, 0-9, - and _, else ""."""
        text = value if value is not None else ""
        if len(text) == 0 or len(text) > 64:
            return ""
        for ch in text:
            if ch not in REF_SAFE:
                return ""
        return text

    def cloud_problem(self, e, what):
        """One plain sentence for a failed cloud call. *what* names what
        was saved in Workpeg but not sent."""
        if e.status == 0:
            return (f"{what} is saved, but the VisitX cloud is unreachable "
                    f"at {store.cloud_api}. It may not be running yet, so "
                    "visitors' phones did not follow.")
        elif e.status == 401:
            self.signed_out()
            return (f"{what} is saved, but this page is not signed in to "
                    "the VisitX cloud, so visitors' phones did not follow.")
        elif e.status == 404:
            return (f"{what} is saved, but the cloud does not know this tour "
                    "or session. Publish the tour on its Stops page, then "
                    "send again.")
        elif e.problem == "session-ended":
            return f"{what} is saved, but the cloud has already ended it."
        else:
            return (f"{what} is saved, but the VisitX cloud refused it "
                    f"({e.status}): {e.message}")

    async def cloud_start(self, ref):
        """POST /studio/sessions. True when the cloud took it."""
        if self.safe_ref(ref) == "" or self.safe_ref(self.tour_ref) == "":
            self.cloud_note = "This session's id cannot be sent to the cloud."
            return False
        if not await self.signed_in():
            self.cloud_note = ("The new session is saved, but this page is "
                               "not signed in to the VisitX cloud.")
            return False
        try:
            await http.post(f"{store.cloud_api}/studio/sessions",
                            {"ref": ref, "tourRef": self.tour_ref},
                            auth=self.token)
            self.cloud_note = ""
            return True
        except Exception as e:
            self.cloud_note = self.cloud_problem(e, "The new session")
            return False

    async def cloud_cue(self, ref, position):
        """POST /studio/sessions/:ref/cue. True when the cloud took it."""
        if self.safe_ref(ref) == "":
            self.cloud_note = "This session's id cannot be sent to the cloud."
            return False
        if not await self.signed_in():
            self.cloud_note = (f"Stop {position} is saved, but this page is "
                               "not signed in to the VisitX cloud.")
            return False
        try:
            await http.post(f"{store.cloud_api}/studio/sessions/{ref}/cue",
                            {"position": position}, auth=self.token)
            self.cloud_note = ""
            return True
        except Exception as e:
            self.cloud_note = self.cloud_problem(e, f"Stop {position}")
            return False

    async def cloud_end(self, ref):
        """POST /studio/sessions/:ref/end. True when the cloud took it."""
        if self.safe_ref(ref) == "":
            self.cloud_note = "This session's id cannot be sent to the cloud."
            return False
        if not await self.signed_in():
            self.cloud_note = ("The end of the tour is saved, but this page "
                               "is not signed in to the VisitX cloud.")
            return False
        try:
            await http.post(f"{store.cloud_api}/studio/sessions/{ref}/end",
                            {}, auth=self.token)
            self.cloud_note = ""
            return True
        except Exception as e:
            self.cloud_note = self.cloud_problem(e, "The end of the tour")
            return False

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

    def sign_in_retry_button(self):
        if self.signing_in:
            return Button("Signing in...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Try again", variant="outline-gray",
                          icon="refresh", on_click=self.try_sign_in)

    # ---- replies: collect from the cloud, write, then acknowledge ----------

    async def collect(self):
        """One collection round. Quiet: a problem is a note in the Replies
        card, never a toast every 2 seconds."""
        if self.collecting or self.t_replies == "":
            return
        if self.token == "":
            self.collect_note = ("Replies arrive once this page is signed in "
                                 "to the VisitX cloud.")
            return
        if self.signing_in:
            return
        self.collecting = True
        written = []
        note = ""
        try:
            got = await http.get(
                f"{store.cloud_api}/studio/replies?limit={COLLECT_LIMIT}",
                auth=self.token)
            items = got.get("replies", [])
            if items is None:
                items = []
            if len(items) > 0:
                rows = await workpeg.get_rows(self.t_replies,
                                              limit=ROW_WINDOW)
                known = [r["data"].get("ref", "") for r in rows]
                top = rows[0]["position"] if len(rows) > 0 else 0
                for item in items:
                    rid = item.get("id", "")
                    if rid != "" and rid in known:
                        written.append(rid)    # written before: ack only
                    elif rid != "":
                        top = top + 1000
                        await workpeg.add_row(self.t_replies, {
                            "data": self.reply_data(item),
                            "position": top,
                        })
                        written.append(rid)
                        known.append(rid)
        except Exception as e:
            note = self.collect_problem(e)
        # Acknowledge what is in the table, even when a later write failed.
        if len(written) > 0:
            try:
                await http.post(f"{store.cloud_api}/studio/replies/ack",
                                {"ids": written}, auth=self.token)
            except Exception as e:
                if note == "":
                    note = self.collect_problem(e)
        self.collect_note = note
        self.collecting = False

    def reply_data(self, item):
        """A visitx-replies row from one collected reply."""
        visitor = item.get("visitorId", "")
        created = item.get("createdAt", "")
        return {
            "ref": item["id"],
            "session_id": item.get("sessionRef", ""),
            "visitor_id": visitor if visitor else "unknown",
            "card_id": item.get("cardId", None),
            "text": item.get("text", None),
            # Stored as UTC without a zone, as dates.now("UTC", True) does.
            "created_at": created[:19] if created else None,
        }

    def collect_problem(self, e):
        if e.status == 0:
            return (f"Replies are not arriving: the VisitX cloud is "
                    f"unreachable at {store.cloud_api}.")
        elif e.status == 401:
            self.signed_out()
            return ("Replies are not arriving: this page is not signed in to "
                    "the VisitX cloud.")
        else:
            return f"Replies are not arriving: {e.message}"

    # ---- visitors: phones connected, by format ----------------------------

    async def count_visitors(self):
        """GET /studio/sessions/:ref/state every few seconds while a tour is
        live: how many phones follow it, and in which format. Quiet: a
        problem is a note in the Visitors card."""
        if (self.counting or self.session_id == 0 or self.token == ""
                or self.signing_in):
            return
        ref = self.safe_ref(self.session.get("ref", ""))
        if ref == "":
            return
        self.counting = True
        try:
            got = await http.get(
                f"{store.cloud_api}/studio/sessions/{ref}/state",
                auth=self.token)
            joined = got.get("joined", {})
            if joined is None:
                joined = {}
            count = joined.get("count", 0)
            formats = joined.get("formats", {})
            if formats is None:
                formats = {}
            names = {"sign": "Sign video", "audio": "Audio",
                     "picture": "Picture guide", "captions": "Large captions",
                     "text": "Text"}
            lines = []
            named = 0
            for key in ["sign", "audio", "captions", "text", "picture"]:
                n = formats.get(key, 0)
                if n > 0:
                    lines.append(f"{n} on {names[key]}")
                    named = named + n
            if count - named > 0:
                lines.append(f"{count - named} choosing a format")
            self.joined_count = count
            self.visitor_lines = lines
            self.format_counts = {
                "sign": formats.get("sign", 0),
                "audio": formats.get("audio", 0),
                "picture": formats.get("picture", 0),
                "captions": formats.get("captions", 0),
                "text": formats.get("text", 0),
            }
            self.choosing = count - named if count - named > 0 else 0
            self.visitors_note = ""
        except Exception as e:
            if e.status == 401:
                self.signed_out()
            if e.status == 0:
                self.visitors_note = ("Phones cannot be counted: the VisitX "
                                      f"cloud is unreachable at "
                                      f"{store.cloud_api}.")
            elif e.status == 404:
                self.visitors_note = ("Phones cannot be counted: the cloud "
                                      "does not know this session. Use Send "
                                      "again.")
            else:
                self.visitors_note = f"Phones cannot be counted: {e.message}"
        self.counting = False

    async def resend(self):
        """Send the live session's current stop again. When the cloud does
        not know the session yet (its start never arrived), start it there
        first, then cue."""
        if self.resending or self.moving or self.session_id == 0:
            return
        self.resending = True
        ref = self.session["ref"]
        position = self.position
        if not await self.cloud_cue(ref, position):
            if await self.cloud_start(ref):
                await self.cloud_cue(ref, position)
        if self.cloud_note == "":
            toast(f"Sent. Visitors' phones are on stop {position}.",
                  kind="success")
        self.resending = False

    # ---- view -------------------------------------------------------------
    # Top to bottom: Tour, Invite visitors, Guide the tour, Visitors,
    # Replies, End tour. The last five show once the tour is live.

    def build(self):
        return Padding(
            Column(
                PageHeader("Live tour",
                           "Start a tour, invite visitors, and guide them "
                           "stop by stop.",
                           Button("Open the visitor view", variant="link-gray",
                                  icon="external-link",
                                  on_click=self.open_visit)),
                Row(
                    Expanded(Text(self.sign_in_note, tone="danger")),
                    self.sign_in_retry_button(),
                    gap=16, align="center",
                    visible=self.sign_in_note != "",
                ),
                # While a tour is live the note sits under Next and Back,
                # with Send again; after an end it still needs saying.
                Text(self.cloud_note, tone="danger",
                     visible=self.cloud_note != "" and self.session_id == 0
                     and not self.loading),
                self.body(),
                Modal(self.end_dialog(), open=self.confirming_end,
                      on_close=self.keep_going, title="End the tour?"),
                Modal(self.alert_dialog(), open=self.confirming_alert,
                      on_close=self.close_alert,
                      title="Send an alert to every visitor?"),
                Modal(self.captions_dialog(), open=self.captions_open,
                      on_close=self.close_captions,
                      title="Speak to captions"),
                gap=24,
            ),
            all=24,
        )

    # ---- public address ---------------------------------------------------

    def is_public(self, address):
        """Phones can open it: set, and not this computer's own name."""
        text = address if address is not None else ""
        return (text != "" and "localhost" not in text
                and "127.0.0.1" not in text)

    def set_address_draft(self, value):
        self.address_draft = value
        self.address_note = ""

    def submit_address(self, value):
        self.address_draft = value
        self.save_address()

    def save_address(self):
        """Keeps https://<host>, from what was pasted: the scheme may be
        left off, a trailing / is dropped, and anything but a host name and
        port is refused. An empty box clears it."""
        text = self.address_draft.strip().lower()
        host = text
        if text[:8] == "https://":
            host = text[8:]
        elif text[:7] == "http://":
            self.address_note = ("Use the https address. Phones need https "
                                 "for the audio guide.")
            return
        for i in range(4):
            if host[len(host) - 1:] == "/":
                host = host[:len(host) - 1]
        for ch in host:
            if ch not in HOST_SAFE:
                self.address_note = ("Paste only the address, such as "
                                     "https://name.ngrok-free.app, with no "
                                     "path after it.")
                return
        self.public_address = f"https://{host}" if host != "" else ""
        self.address_draft = self.public_address
        self.address_note = ""
        self.address_public = self.is_public(self.public_address)
        if self.public_address == "":
            toast("Public address cleared", kind="info")
        elif self.address_public:
            toast("Public address saved", kind="success")
        else:
            toast("Saved, but phones cannot open localhost", kind="warning")

    def address_field(self):
        if self.address_note != "":
            return Input(
                TextInput(value=self.address_draft,
                          on_change=self.set_address_draft,
                          on_submit=self.submit_address,
                          placeholder="https://name.ngrok-free.app"),
                label="Public address",
                message=self.address_note, status="error",
            )
        else:
            return Input(
                TextInput(value=self.address_draft,
                          on_change=self.set_address_draft,
                          on_submit=self.submit_address,
                          placeholder="https://name.ngrok-free.app"),
                label="Public address",
                hint="The https address phones use to reach the VisitX "
                     "cloud, such as your ngrok address.",
            )

    def cloud_origin(self):
        """store.cloud_api without its /api/v1: the cloud on this computer."""
        api = store.cloud_api
        if len(api) > 7 and api[len(api) - 7:] == "/api/v1":
            return api[:len(api) - 7]
        return api

    # ---- share links ------------------------------------------------------
    # One link per format, from the public address (the cloud on this
    # computer until one is set). They go into WhatsApp messages and onto
    # NFC tags, so a blind visitor's phone opens straight into audio.

    def link_base(self):
        if self.address_public:
            return self.public_address
        return self.cloud_origin()

    def join_link(self, fmt):
        # For now the fallback visitor page (visit/src/visitor) and the
        # audio guide's own page (visit/src/audio); the visit app's
        # /join/<code> route replaces them once it lands.
        if fmt == "":
            return f"{self.link_base()}{JOIN_PATH}{self.code}"
        elif fmt == "audio":
            return f"{self.link_base()}/audio.html?code={self.code}"
        return f"{self.link_base()}{JOIN_PATH}{self.code}{JOIN_FORMAT}{fmt}"

    def open_visit(self):
        navigate(biz_url(f"/visit/{self.code}"))

    def copy_link(self, fmt, label):
        copy(self.join_link(fmt))
        toast(f"{label} link copied", kind="success")

    def share_row(self, label, fmt):
        return Row(
            Expanded(Column(
                Text(label, variant="label"),
                Text(self.join_link(fmt), variant="code"),
                gap=4,
            )),
            Button("Copy", variant="outline-gray", icon="copy",
                   aria_label=f"Copy the {label} link",
                   on_click=lambda: self.copy_link(fmt, label)),
            gap=16, align="center",
        )

    def plain(self, link):
        """A link as a person reads it aloud: without https://."""
        if link[:8] == "https://":
            return link[8:]
        return link

    def visitors_headline(self):
        if self.joined_count == 1:
            return "1 visitor"
        return f"{self.joined_count} visitors"

    def tour_picker(self):
        return Select(options=self.tour_options, value=self.code,
                      on_change=self.pick_tour, label="Tour",
                      visible=len(self.tour_options) > 0)

    def body(self):
        if self.loading:
            return LoadingState("Loading the tour...")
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
        elif self.no_tour or len(self.titles) == 0:
            return Column(
                self.tour_picker(),
                EmptyState(
                    "map-2", "This tour is not loaded",
                    "Load the demo tours (DEMO1, HACK1, GOR1, TREK1) on the Setup "
                    "page.",
                    Button("Go to Setup", on_click=self.open_setup),
                ),
                gap=24,
            )
        elif self.session_id != 0:
            # While live the guide needs Next and Back first, above the QR,
            # most of all on a phone.
            # GuideLive order: the stop with Next and Back, then the QR and
            # join code, visitors, replies; the tour picker; then captions,
            # Alert and End tour at the bottom.
            return Column(
                self.guide_section(),
                self.invite_section(),
                self.visitors_section(),
                self.replies_section(),
                self.tour_section(),
                self.end_section(),
                gap=24,
            )
        else:
            return Column(
                self.tour_section(),
                self.invite_section(),
                self.guide_section(),
                self.visitors_section(),
                self.replies_section(),
                self.end_section(),
                gap=24,
            )

    # 1. Tour: pick it, start it.
    def tour_section(self):
        return Container(
            Column(
                Text("Tour", variant="title", heading=2),
                self.tour_picker(),
                Text(f"{self.tour_title}: {len(self.titles)} stops. Visitors "
                     f"join with the code {self.code}.", variant="muted"),
                Row(self.start_button(), visible=self.session_id == 0),
                Row(
                    Icon("circle-check"),
                    Text(f"{self.tour_title} is live.", variant="heading",
                         tone="success"),
                    gap=8, align="center",
                    visible=self.session_id != 0,
                ),
                gap=16,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
        )

    # 2. Invite visitors: QR, short link, the code to say out loud.
    def invite_section(self):
        return Container(
            Column(
                Text("Invite visitors", variant="title", heading=2),
                Column(
                    Image(f"{store.cloud_api}/qr.png?url="
                          f"{self.public_address}{JOIN_PATH}{self.code}",
                          alt=f"QR code to join {self.tour_title} with the "
                              f"code {self.code}",
                          width=280, height=280, fit="contain", lazy=False),
                    Text(self.plain(self.join_link("")), variant="heading"),
                    gap=8, align="center",
                    visible=self.address_public,
                ),
                Row(
                    Icon("alert-triangle"),
                    Expanded(Text("Phones can't open localhost. Paste your "
                                  "public address (for example your ngrok "
                                  "https address) here.", variant="heading",
                                  tone="warning")),
                    gap=8, align="start",
                    visible=not self.address_public,
                ),
                # The field itself, here while it is needed; it is also
                # under More ways to join for changing it later.
                Column(self.address_row(), visible=not self.address_public),
                Column(
                    Text("Join code", variant="label"),
                    Text(self.code, variant="display"),
                    Text(f"Say: open {self.plain(self.link_base())}"
                         f"{JOIN_ENTRY} and type {self.code}",
                         variant="heading", visible=self.address_public),
                    gap=8, align="center",
                ),
                Accordion(
                    AccordionItem("More ways to join", self.more_ways(),
                                  icon="link"),
                ),
                gap=24,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
            visible=self.session_id != 0,
        )

    def more_ways(self):
        return Column(
            self.address_row(),
            Text("Send these in WhatsApp or write them to NFC tags. Each "
                 "opens VisitX in one format; for blind visitors use the "
                 "Audio link.", variant="muted"),
            self.share_row("Join link (visitor chooses)", ""),
            self.share_row("Sign video", "sign"),
            self.share_row("Audio", "audio"),
            self.share_row("Large captions", "captions"),
            self.share_row("Text", "text"),
            Text("Until a public address is saved, these links work only on "
                 "this computer.", variant="caption",
                 visible=not self.address_public),
            gap=16,
        )

    # 3. Guide the tour: where you are, what is next, Back and Next.
    def guide_section(self):
        return Container(
            Column(
                Row(
                    Expanded(Text("Guide the tour", variant="title",
                                  heading=2)),
                    Tag("Alert sent", tone="critical", dot=True,
                        visible=self.alert_sent),
                    Tag("Live", tone="success", dot=True),
                    gap=8, align="center",
                ),
                # role="status": a screen reader hears each new stop.
                StatusBanner(
                    Text(f"Stop {self.position} of {len(self.titles)}"),
                    tone="brand", role="status",
                ),
                Text(self.current_title, variant="display"),
                Text(f"Next: {self.next_title}", variant="muted",
                     visible=self.next_title != ""),
                Text("Last stop", variant="muted",
                     visible=self.next_title == ""),
                self.nav_row(),
                # The newest reply, where the guide looks all tour.
                Row(
                    Icon("message-circle"),
                    Expanded(Column(
                        Text("Latest reply", variant="label"),
                        Text(self.latest_reply, variant="heading"),
                        gap=4,
                    )),
                    gap=8, align="center",
                    visible=self.latest_reply != "",
                ),
                Row(
                    Icon("circle-check"),
                    Text("Visitors' phones are following.", variant="heading",
                         tone="success"),
                    gap=8, align="center",
                    visible=self.cloud_note == "",
                ),
                Row(
                    Icon("alert-triangle"),
                    Expanded(Text("Phones didn't get this stop.",
                                  variant="heading", tone="danger")),
                    self.resend_button(),
                    gap=16, align="center",
                    visible=self.cloud_note != "",
                ),
                Text(self.cloud_note, variant="caption",
                     visible=self.cloud_note != ""),
                gap=16,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
            visible=self.session_id != 0,
        )

    # 4. Visitors: phones connected, by format.
    def visitors_section(self):
        return Container(
            Column(
                Text("Visitors", variant="title", heading=2),
                Row(
                    Icon("users"),
                    Text(self.visitors_headline(), variant="heading"),
                    gap=8, align="center",
                ),
                # One tag per format in use, in the formats' own colours;
                # the words carry the meaning, the colour only helps.
                Wrap(
                    Tag(f"{self.format_counts['sign']} sign", tone="purple",
                        visible=self.format_counts["sign"] > 0),
                    Tag(f"{self.format_counts['audio']} audio", tone="info",
                        visible=self.format_counts["audio"] > 0),
                    Tag(f"{self.format_counts['picture']} picture",
                        tone="success",
                        visible=self.format_counts["picture"] > 0),
                    Tag(f"{self.format_counts['captions']} captions",
                        tone="orange",
                        visible=self.format_counts["captions"] > 0),
                    Tag(f"{self.format_counts['text']} text", tone="neutral",
                        visible=self.format_counts["text"] > 0),
                    spacing=8, run_spacing=8,
                    visible=self.joined_count > 0,
                ),
                Text(f"{self.choosing} choosing a format", variant="muted",
                     visible=self.choosing > 0),
                Text("Phones appear here when visitors open a join link.",
                     variant="muted", visible=self.joined_count == 0),
                Text(self.visitors_note, tone="warning",
                     visible=self.visitors_note != ""),
                gap=8,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
            visible=self.session_id != 0,
        )

    # 5. Replies: newest first; I need help and I need help moving stand out.
    def replies_section(self):
        return Container(
            Column(
                Text("Replies", variant="title", heading=2),
                Text("No replies yet. Visitors' reply cards appear here, "
                     "newest first.", variant="muted",
                     visible=len(self.replies) == 0),
                Text(self.collect_note, tone="warning",
                     visible=self.collect_note != ""),
                *[self.reply_line(r) for r in self.replies],
                gap=16,
            ),
            variant="card", padding=24,
            style={"@compact": {"padding": "var(--space-md)"}},
            visible=self.session_id != 0,
        )

    # 6. At the bottom, as on the GuideLive artboard: Speak to captions,
    # then Alert and End tour, each asking before it acts.
    def end_section(self):
        return Column(
            Row(Expanded(self.captions_open_button())),
            Row(
                Expanded(Button("Alert", variant="outline-gray",
                                error=True, size="lg",
                                icon="alert-triangle", full_width=True,
                                on_click=self.ask_alert)),
                Expanded(Button("End tour", variant="outline-gray",
                                error=True, size="lg", icon="player-stop",
                                full_width=True, on_click=self.ask_end)),
                gap=16, align="center",
            ),
            gap=16,
            visible=self.session_id != 0,
        )

    def nav_row(self):
        if viewport.compact:
            # Two equal halves on a phone, so Next never runs off the card.
            return Row(
                Expanded(self.phone_back_button()),
                Expanded(self.phone_next_button()),
                gap=8, align="center",
            )
        return Row(
            self.back_button(),
            Expanded(self.next_button()),
            gap=16, align="center",
        )

    # Back and Next for a phone: the same states, filling their half.
    def phone_back_button(self):
        if self.moving or self.position <= 1:
            return Button("Back", variant="outline-gray", size="lg",
                          icon="arrow-left", full_width=True, disabled=True)
        else:
            return Button("Back", variant="outline-gray", size="lg",
                          icon="arrow-left", full_width=True,
                          on_click=self.previous_stop)

    def phone_next_button(self):
        if self.moving:
            return Button("Moving...", size="lg", full_width=True,
                          disabled=True)
        elif self.position >= len(self.titles):
            return Button("Last stop", size="lg", full_width=True,
                          disabled=True)
        else:
            return Button("Next", size="lg", icon="arrow-right",
                          icon_position="right", full_width=True,
                          on_click=self.next_stop)

    def address_row(self):
        if viewport.compact:
            # The field needs the whole width on a phone.
            return Column(
                self.address_field(),
                Row(Button("Save address", variant="outline-gray",
                           icon="device-floppy",
                           on_click=self.save_address)),
                gap=8,
            )
        return Row(
            Expanded(self.address_field()),
            Button("Save address", variant="outline-gray",
                   icon="device-floppy", on_click=self.save_address),
            gap=16, align="end",
        )

    def reply_line(self, r):
        if viewport.compact:
            # The time above the reply, so the words get the full width.
            return Column(
                Row(
                    Icon("urgent", visible=r["urgent"]),
                    Text(r["at"], variant="label"),
                    gap=8, align="center",
                ),
                Text(r["label"], variant="title", tone="danger",
                     visible=r["urgent"]),
                Text(r["label"], variant="title", visible=not r["urgent"]),
                gap=4,
            )
        return Column(
            Row(
                Icon("urgent"),
                Text(r["at"], variant="heading", tone="danger"),
                Expanded(Text(r["label"], variant="title", tone="danger")),
                gap=16, align="center",
                visible=r["urgent"],
            ),
            Row(
                Text(r["at"], variant="heading"),
                Expanded(Text(r["label"], variant="title")),
                gap=16, align="center",
                visible=not r["urgent"],
            ),
            gap=0,
        )

    def captions_open_button(self):
        if viewport.compact:
            # "Speak to captions" does not fit beside Alert on a phone.
            return Button("Captions", variant="outline-gray", size="lg",
                          icon="microphone", full_width=True,
                          on_click=self.open_captions)
        else:
            return Button("Speak to captions", variant="outline-gray",
                          size="lg", icon="microphone", full_width=True,
                          on_click=self.open_captions)

    def alert_dialog(self):
        return Column(
            Text("Every visitor's phone shows this full screen: "
                 f"\"{ALERT_MESSAGE}\""),
            Text(self.alert_note, tone="danger",
                 visible=self.alert_note != ""),
            Row(
                Spacer(),
                Button("Cancel", variant="outline-gray",
                       on_click=self.close_alert),
                self.alert_send_button(),
                gap=8,
            ),
            gap=16,
        )

    def alert_send_button(self):
        if self.sending_alert:
            return Button("Sending...", error=True, disabled=True)
        else:
            return Button("Send alert", error=True, icon="alert-triangle",
                          on_click=self.send_alert)

    def captions_dialog(self):
        return Column(
            Input(TextArea(value=self.caption_text,
                           on_change=self.set_caption_text, rows=4),
                  label="What you say",
                  hint="Tap the microphone on your phone keyboard to "
                       "dictate, then send. Visitors on captions see it."),
            Text(f"Sent: {self.last_caption}", tone="success",
                 visible=self.last_caption != ""),
            Text(self.caption_note, tone="danger",
                 visible=self.caption_note != ""),
            Row(
                Spacer(),
                Button("Close", variant="outline-gray",
                       on_click=self.close_captions),
                self.caption_send_button(),
                gap=8,
            ),
            gap=16,
        )

    def caption_send_button(self):
        if self.sending_caption:
            return Button("Sending...", variant="secondary-gray",
                          disabled=True)
        else:
            return Button("Send", variant="secondary-gray", icon="send",
                          on_click=self.send_caption)

    def resend_button(self):
        if self.resending:
            return Button("Sending...", variant="outline-gray",
                          disabled=True)
        else:
            return Button("Send again", variant="outline-gray",
                          icon="refresh", on_click=self.resend)

    def start_button(self):
        if self.starting:
            return Button("Starting...", size="lg", disabled=True)
        else:
            return Button("Start tour", size="lg", icon="player-play",
                          on_click=self.start)

    def next_button(self):
        if self.moving:
            return Button("Moving...", size="lg", disabled=True)
        elif self.position >= len(self.titles):
            return Button("Last stop", size="lg", icon="arrow-right",
                          icon_position="right", disabled=True)
        else:
            return Button("Next", size="lg", icon="arrow-right",
                          icon_position="right", on_click=self.next_stop)

    def back_button(self):
        if self.moving or self.position <= 1:
            return Button("Back", variant="outline-gray", size="lg",
                          icon="arrow-left", disabled=True)
        else:
            return Button("Back", variant="outline-gray", size="lg",
                          icon="arrow-left", on_click=self.previous_stop)

    def end_dialog(self):
        return Column(
            Text("Visitors' phones stop following this tour. You can start "
                 "a new one afterwards."),
            Row(
                Spacer(),
                Button("Keep going", variant="outline-gray",
                       on_click=self.keep_going),
                self.end_button(),
                gap=8,
            ),
            gap=16,
        )

    def end_button(self):
        if self.ending:
            return Button("Ending...", error=True, disabled=True)
        else:
            return Button("End tour", error=True, on_click=self.end)
