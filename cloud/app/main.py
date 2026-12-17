"""FastAPI application factory for the VisitX cloud (docs/SPEC.md)."""

from __future__ import annotations

import asyncio
import io
import json
import mimetypes
import re
from contextlib import asynccontextmanager
from typing import Literal

import uuid
from urllib.parse import unquote, urlsplit

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
import segno
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .auth import issue_access_token, require_studio_member
from .config import Settings
from .cors import PegCors
from .database import Database
from .limits import RateLimit
from .live import Event, Hub
from .problems import (
    Problem, http_exception_handler, problem, problem_handler, validation_handler,
)

REF = r"^[a-z0-9_-]{1,64}$"
JOIN_CODE = r"^[A-Za-z0-9]{4,12}$"
UUID = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
FORMATS = {"sign", "audio", "picture", "captions", "text"}
PING_SECONDS = 15.0
# The ids in docs/demo/reply-cards.json.
# The only URLs /qr.png draws: a VisitX join link, optionally with a format:
# /join/<CODE>[?format=...], or (until the app's /join route lands) the
# fallback visitor page /visit.html?code=<CODE>[&format=...].
JOIN_LINK = re.compile(
    r"^https?://[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?"
    r"(/join/[A-Za-z0-9]{4,12}(\?format=(sign|audio|picture|captions|text))?"
    r"|/visit\.html\?code=[A-Za-z0-9]{4,12}(&format=(sign|captions|text))?)\Z")
REPLY_CARDS = {"yes", "no", "repeat", "write-down", "need-break", "toilet", "question", "help",
               "help-moving", "describe-again", "can-touch"}
# Older ids still accepted, stored as the current one: "write" was the card's
# id before Teta's ReplyScreen named it "write-down".
REPLY_CARD_ALIASES = {"write": "write-down"}


class DevelopmentSignIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    business_id: str = Field(alias="businessId", pattern=UUID)  # the Workpeg business
    business_name: str = Field(alias="businessName", min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    role: str


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def relative_media(url: str) -> str:
    """A file this cloud serves under /media/, named by this computer's own
    address (https://localhost:8787/media/<key>.mp4), as the path alone
    (/media/<key>.mp4). A phone resolves the path against whatever address
    it opened, such as a tunnel's. Any other URL is returned unchanged."""
    parts = urlsplit(url)
    if (parts.scheme in ("http", "https") and (parts.hostname or "") in LOCAL_HOSTS
            and parts.path.startswith("/media/")):
        return parts.path + (f"?{parts.query}" if parts.query else "")
    return url


def media_url(value: str) -> str:
    """A media URL as stored: this computer's /media/ URLs become paths, and
    anything but a /media/ path or an http(s) URL is refused."""
    value = relative_media(value)
    if value.startswith("/media/") or value.startswith("https://")             or value.startswith("http://"):
        return value
    raise ValueError("must be an http or https URL, or a /media/ path")


class Media(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    bytes: int | None = Field(default=0, ge=0)

    @field_validator("url")
    @classmethod
    def web_url(cls, value: str) -> str:
        return media_url(value)


def for_visitors(text: str) -> str:
    """Drops each sentence that is a writer's note ("CHECK: ...") or still
    holds a placeholder ("[EXIT LOCATION]"), so visitors never see or hear
    either. Text without either is returned unchanged."""
    if "CHECK:" not in text and "[" not in text:
        return text
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(s for s in sentences
                    if s and not s.startswith("CHECK:") and "[" not in s)


class PublishedStop(BaseModel):
    ref: str = Field(pattern=REF)
    position: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(max_length=10000)
    simpleText: str | None = Field(default="", max_length=10000)
    markerId: int | None = None
    pictureSteps: list[str] | str | None = None
    audioDescription: str | None = Field(default="", max_length=10000)
    signText: str | None = Field(default="", max_length=10000)
    sensoryNote: str | None = Field(default="", max_length=2000)
    touchNote: str | None = Field(default="", max_length=2000)
    audioMore: str | None = Field(default="", max_length=10000)
    media: dict[Literal["sign", "audio", "picture"], Media] = Field(default_factory=dict)

    @field_validator("pictureSteps")
    @classmethod
    def steps_list(cls, value: list[str] | str | None) -> list[str]:
        # A Workpeg text column may hold the steps one per line.
        if value is None:
            return []
        if isinstance(value, str):
            value = value.splitlines()
        steps = [for_visitors(line) for line in value]
        return [step for step in steps if step]

    @field_validator("text", "simpleText", "audioDescription", "signText",
                     "sensoryNote", "touchNote", "audioMore")
    @classmethod
    def visitor_text(cls, value: str | None) -> str | None:
        # What visitors get never holds a writer's note or a placeholder.
        return None if value is None else for_visitors(value)


class VisitArea(BaseModel):
    """One area of "Know before you go": what it is like, before arriving.
    loud, bright and busy run from 1 (a little) to 3 (a lot)."""
    name: str = Field(min_length=1, max_length=200)
    photo: str = Field(default="", max_length=2000)
    description: str = Field(default="", max_length=2000)
    loud: int = Field(ge=1, le=3)
    bright: int = Field(ge=1, le=3)
    busy: int = Field(ge=1, le=3)

    @field_validator("photo")
    @classmethod
    def photo_url(cls, value: str) -> str:
        if value == "":
            return value
        return media_url(value)

    @field_validator("name", "description")
    @classmethod
    def visitor_text(cls, value: str) -> str:
        return for_visitors(value)


class VisitInfo(BaseModel):
    """The tour's optional "Know before you go" (docs/SPEC.md)."""
    areas: list[VisitArea] = Field(default_factory=list, max_length=30)
    quietSpace: str = Field(default="", max_length=2000)

    @field_validator("quietSpace")
    @classmethod
    def visitor_text(cls, value: str) -> str:
        return for_visitors(value)


class Venue(BaseModel):
    ref: str = Field(min_length=1, max_length=64)
    name: str = Field(default="", max_length=300)


class PublishTour(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    joinCode: str = Field(pattern=JOIN_CODE)
    signLanguage: str = Field(default="asl", min_length=1, max_length=20)
    venue: Venue
    fingerprint: str = Field(min_length=1, max_length=128)
    stops: list[PublishedStop] = Field(max_length=200)
    visitInfo: VisitInfo | None = None
    # Explore groups tours by it; none shows as "other".
    type: Literal["museum", "park", "city-walk", "event", "other"] | None = None

    @field_validator("type", mode="before")
    @classmethod
    def blank_type(cls, value: object) -> object:
        # The Studio sends an empty column as "".
        return None if value == "" else value

    @field_validator("visitInfo", mode="before")
    @classmethod
    def visit_info_text(cls, value: object) -> object:
        # The Studio sends the visit_info column as it is stored: JSON text.
        if isinstance(value, str):
            if value.strip() == "":
                return None
            try:
                return json.loads(value)
            except ValueError:
                raise ValueError("must be JSON: {\"areas\": [...], \"quietSpace\": \"...\"}")
        return value


class StartSession(BaseModel):
    ref: str = Field(pattern=REF)
    tourRef: str = Field(pattern=REF)


class Cue(BaseModel):
    position: int


class Caption(BaseModel):
    text: str = Field(max_length=500)
    final: bool = False


class Reply(BaseModel):
    visitorId: str = Field(pattern=r"^[A-Za-z0-9_-]{8,64}$")
    cardId: str | None = Field(default=None, max_length=40)
    text: str | None = Field(default=None, max_length=2000)
    website: str = ""  # the honeypot: people leave it empty


class Ack(BaseModel):
    ids: list[str] = Field(max_length=500)


class Alert(BaseModel):
    type: Literal["evacuate", "pause", "info"]
    message: str = Field(default="", max_length=500)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_environment()
    settings.media_path.mkdir(parents=True, exist_ok=True)
    database = Database(settings.database_path)
    hub = Hub()
    sign_in_limit = RateLimit(120)
    reply_limit = RateLimit(30)
    qr_limit = RateLimit(120)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        database.initialize()
        yield

    application = FastAPI(title="VisitX cloud", docs_url=None, redoc_url=None,
                          openapi_url=None, lifespan=lifespan)
    application.state.settings = settings
    application.state.database = database
    application.state.hub = hub
    application.add_exception_handler(Problem, problem_handler)
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.add_exception_handler(RequestValidationError, validation_handler)
    application.add_middleware(PegCors, origins=settings.peg_origins)

    def ref_ok(value: str, what: str) -> str:
        if not re.fullmatch(REF, value):
            raise Problem(422, "invalid", f"{what}: must be 1 to 64 of a-z, 0-9, - and _")
        return value

    # ---- health and sign-in ---------------------------------------------

    @application.get("/api/v1/health")
    async def health() -> dict[str, bool]:
        return {"ok": True}

    @application.post("/api/v1/auth/dev-sign-in")
    async def development_sign_in(input: DevelopmentSignIn, request: Request) -> JSONResponse:
        """Debug only. Mints the same token as auth/finish will, so no other
        route changes when real sign-in arrives. Its subject is the Peg's
        me()["id"], not the sign-in sub, so members it makes are throwaway."""
        if not settings.debug or not settings.dev_sign_in:
            return problem(404, "not-found")
        if not sign_in_limit.allow(request.client.host if request.client else ""):
            return problem(429, "rate-limited", detail="Try again in a minute.")
        business_id = input.business_id.lower()
        if input.role not in {"owner", "admin", "member"}:
            return problem(403, "guest-refused", detail="Guests cannot use the Studio.")
        member = database.upsert_development_member(
            business_id, input.business_name, input.subject, input.name, input.role
        )
        token = issue_access_token(settings, business_id, member["id"])
        return JSONResponse(
            {
                "token": token,
                "expiresIn": 3600,
                "business": {"id": business_id, "name": input.business_name},
                "member": {"name": input.name, "role": input.role},
            }
        )

    # ---- studio: tours --------------------------------------------------

    @application.get("/api/v1/studio/whoami")
    async def studio_whoami(member: dict = Depends(require_studio_member)) -> dict:
        return member

    @application.put("/api/v1/studio/tours/{ref}")
    async def publish(ref: str, body: PublishTour,
                      member: dict = Depends(require_studio_member)) -> JSONResponse:
        ref_ok(ref, "ref")
        tour = body.model_dump()
        tour["joinCode"] = tour["joinCode"].upper()
        refs = [stop["ref"] for stop in tour["stops"]]
        if len(set(refs)) != len(refs):
            raise Problem(422, "invalid", "stops: two stops share a ref")
        tour["stops"] = sorted(tour["stops"], key=lambda stop: stop["position"])
        return JSONResponse(database.publish_tour(member["business"], ref, tour))

    @application.delete("/api/v1/studio/tours/{ref}")
    async def unpublish(ref: str, member: dict = Depends(require_studio_member)) -> Response:
        ref_ok(ref, "ref")
        business = member["business"]
        for session_ref in database.live_session_refs(business, ref):
            ended = database.end_session(business, session_ref)
            if ended is not None:
                hub.publish((business, ref), Event("end", ended, ended["seq"]))
        database.delete_tour(business, ref)
        return Response(status_code=204)

    def media_file_state(url: str) -> bool | None:
        """True or False: whether a /media/... URL's file is in cloud/media.
        None: the URL is not under /media/, so this cloud cannot tell."""
        path = unquote(urlsplit(url).path)
        if not path.startswith("/media/"):
            return None
        root = settings.media_path.resolve()
        target = (root / path[len("/media/"):]).resolve()
        if target != root and root not in target.parents:
            return False                     # ../ out of cloud/media
        return target.is_file()

    @application.get("/api/v1/studio/tours/{ref}/media")
    async def published_media(ref: str, member: dict = Depends(require_studio_member)) -> dict:
        """Which media URLs of the published tour exist in cloud/media, so
        the Studio never shows an empty player."""
        ref_ok(ref, "ref")
        stops = database.tour_stops(member["business"], ref)
        if stops is None:
            raise Problem(404, "tour-not-found", "This tour is not published.")
        return {"stops": {
            stop["ref"]: {
                fmt: {"url": relative_media(item["url"]),
                      "exists": media_file_state(item["url"])}
                for fmt, item in stop.get("media", {}).items()
            }
            for stop in stops
        }}

    @application.get("/api/v1/studio/media/{name}")
    async def media_file(name: str, member: dict = Depends(require_studio_member)) -> dict:
        """Whether one file is in cloud/media, and its size: the Studio's
        Setup page writes sign rows only for clips that exist, with their
        real bytes. A plain file name only, never a path."""
        if (len(name) > 128 or ".." in name or not name[:1].isalnum()
                or any(not (ch.isascii() and (ch.isalnum() or ch in "._-")) for ch in name)):
            raise Problem(422, "invalid", "name: a file name in cloud/media")
        target = settings.media_path / name
        if target.is_file():
            return {"name": name, "exists": True, "bytes": target.stat().st_size}
        return {"name": name, "exists": False, "bytes": 0}

    # ---- studio: sessions -----------------------------------------------

    def live_session(business: str, ref: str):
        ref_ok(ref, "ref")
        row = database.session_row(business, ref)
        if row is None:
            raise Problem(404, "session-not-found", "No session with this ref.")
        if row["status"] != "live":
            raise Problem(409, "session-ended", "This session has ended.")
        return row

    @application.post("/api/v1/studio/sessions")
    async def start_session(body: StartSession,
                            member: dict = Depends(require_studio_member)) -> JSONResponse:
        business = member["business"]
        tour = database.tour_row(business, body.tourRef)
        if tour is None:
            raise Problem(404, "tour-not-found", "Publish the tour first.")
        existing = database.session_row(business, body.ref)
        if existing is not None and existing["tour_ref"] != body.tourRef:
            raise Problem(409, "session-ref-taken", "This ref belongs to another tour.")
        ended = database.start_session(business, body.ref, body.tourRef)
        key = (business, body.tourRef)
        for old in ended:
            row = database.session_row(business, old)
            hub.publish(key, Event("end", {"seq": row["seq"], "at": row["ended_at"]}, row["seq"]))
        row = database.session_row(business, body.ref)
        return JSONResponse(
            {"ref": body.ref, "joinCode": tour["join_code"], "position": row["position"]},
            status_code=201,
        )

    @application.post("/api/v1/studio/sessions/{ref}/cue")
    async def cue(ref: str, body: Cue, member: dict = Depends(require_studio_member)) -> dict:
        business = member["business"]
        row = live_session(business, ref)
        tour = database.tour_row(business, row["tour_ref"])
        count = tour["stop_count"] if tour is not None else 0
        if body.position < 1 or body.position > count:
            raise Problem(422, "position-invalid", f"position: must be 1 to {count}")
        moved = database.cue_session(business, ref, body.position)
        hub.publish((business, row["tour_ref"]), Event("cue", moved, moved["seq"]))
        return moved

    @application.post("/api/v1/studio/sessions/{ref}/captions")
    async def captions(ref: str, body: Caption,
                       member: dict = Depends(require_studio_member)) -> Response:
        row = live_session(member["business"], ref)
        hub.publish((member["business"], row["tour_ref"]),
                    Event("caption", {"text": body.text, "final": body.final}))
        return Response(status_code=204)

    @application.post("/api/v1/studio/sessions/{ref}/alert")
    async def alert(ref: str, body: Alert,
                    member: dict = Depends(require_studio_member)) -> Response:
        row = live_session(member["business"], ref)
        hub.publish((member["business"], row["tour_ref"]),
                    Event("alert", {"type": body.type, "message": body.message}))
        return Response(status_code=204)

    @application.post("/api/v1/studio/sessions/{ref}/end")
    async def end(ref: str, member: dict = Depends(require_studio_member)) -> Response:
        business = member["business"]
        ref_ok(ref, "ref")
        row = database.session_row(business, ref)
        if row is None:
            raise Problem(404, "session-not-found", "No session with this ref.")
        ended = database.end_session(business, ref)
        if ended is not None:  # ending twice is not an error
            hub.publish((business, row["tour_ref"]), Event("end", ended, ended["seq"]))
        return Response(status_code=204)

    @application.get("/api/v1/studio/sessions/{ref}/state")
    async def studio_state(ref: str, member: dict = Depends(require_studio_member)) -> dict:
        ref_ok(ref, "ref")
        row = database.session_row(member["business"], ref)
        if row is None:
            raise Problem(404, "session-not-found", "No session with this ref.")
        live = row["status"] == "live"
        key = (member["business"], row["tour_ref"])
        return {"position": row["position"], "status": row["status"], "seq": row["seq"],
                "joined": {"count": hub.count(key) if live else 0,
                           "formats": hub.count_formats(key) if live else {}}}

    # ---- studio: replies --------------------------------------------------

    @application.get("/api/v1/studio/replies")
    async def collect_replies(limit: int = Query(default=100, ge=1, le=100),
                              member: dict = Depends(require_studio_member)) -> dict:
        return {"replies": database.lease_replies(member["business"], limit)}

    @application.post("/api/v1/studio/replies/ack")
    async def ack_replies(body: Ack, member: dict = Depends(require_studio_member)) -> dict:
        return {"deleted": database.ack_replies(member["business"], body.ids)}

    # ---- public ---------------------------------------------------------

    @application.post("/api/v1/tours/{join_code}/live/replies", status_code=202)
    async def send_reply(join_code: str, body: Reply, request: Request,
                         idempotency_key: str | None = Header(default=None, max_length=100)
                         ) -> dict:
        address = request.client.host if request.client else ""
        if not reply_limit.allow(f"{address} {join_code.upper()}"):
            raise Problem(429, "rate-limited", "Too many replies. Wait a minute.")
        if body.website != "":
            return {"id": uuid.uuid4().hex}  # a bot: accepted and dropped
        if (body.cardId is None) == (body.text is None):
            raise Problem(422, "invalid", "send either cardId or text")
        card = REPLY_CARD_ALIASES.get(body.cardId, body.cardId) if body.cardId is not None else None
        if card is not None and card not in REPLY_CARDS:
            raise Problem(422, "card-unknown", "cardId: not a reply card")
        text = body.text.strip() if body.text is not None else None
        if text is not None and (text == "" or len(text) > 280):
            raise Problem(422, "text-invalid", "text: 1 to 280 characters")
        live = database.live_by_code(join_code)
        if live is None:
            raise Problem(404, "not-live", "No session of this tour is live.")
        reply_id = database.add_reply(live["business_id"], live["ref"], body.visitorId,
                                      card, text, idempotency_key or uuid.uuid4().hex)
        return {"id": reply_id}

    def media_file_size(url: str) -> int | None:
        """The size of a /media/... URL's file in cloud/media, or None when
        it is not one this cloud has."""
        path = unquote(urlsplit(url).path)
        if not path.startswith("/media/"):
            return None
        root = settings.media_path.resolve()
        target = (root / path[len("/media/"):]).resolve()
        if root not in target.parents or not target.is_file():
            return None
        return target.stat().st_size

    def visitor_media(public_tour: dict | None) -> dict | None:
        """Media URLs as phones need them: a tour published before paths
        were kept may still name https://localhost:8787/media/... Each
        file this cloud serves reports its real size, read now, so a clip
        compressed after Publish (or a row written with 0) is right in
        the trip pack."""
        if public_tour is not None:
            for stop in public_tour["stops"]:
                for item in stop.get("media", {}).values():
                    item["url"] = relative_media(item["url"])
                    size = media_file_size(item["url"])
                    if size is not None:
                        item["bytes"] = size
            for area in (public_tour.get("visitInfo") or {}).get("areas", []):
                if area.get("photo"):
                    area["photo"] = relative_media(area["photo"])
        return public_tour

    @application.get("/api/v1/qr.png")
    async def join_qr(request: Request, url: str = Query(max_length=400)) -> Response:
        """A QR code (PNG) for a VisitX join link, for the Studio's Share
        links card. Only join links are drawn, so this is not a general QR
        service."""
        if not JOIN_LINK.match(url):
            return problem(422, "not-a-join-link")
        if not qr_limit.allow(request.client.host if request.client else ""):
            return problem(429, "too-many-requests")
        out = io.BytesIO()
        segno.make(url, error="m").save(out, kind="png", scale=8, border=4)
        return Response(out.getvalue(), media_type="image/png",
                        headers={"Cache-Control": "public, max-age=86400"})

    @application.get("/api/v1/tours")
    async def tours() -> JSONResponse:
        return JSONResponse({"tours": database.published_tours()})

    @application.get("/api/v1/tours/{join_code}")
    async def tour(join_code: str) -> JSONResponse:
        public_tour = visitor_media(database.public_tour(join_code))
        if public_tour is None:
            return problem(404, "tour-not-found")
        if public_tour["live"] is not None:
            public_tour["live"] = {"position": public_tour["live"]["position"],
                                   "status": public_tour["live"]["status"]}
        return JSONResponse(public_tour)

    @application.get("/api/v1/tours/{join_code}/pack")
    async def pack(join_code: str, format: str) -> JSONResponse:
        if format not in FORMATS:
            return problem(422, "format-invalid")
        public_tour = visitor_media(database.public_tour(join_code))
        if public_tour is None:
            return problem(404, "tour-not-found")
        files = []
        for stop in public_tour["stops"]:
            media = stop.get("media", {}).get(format)
            if media:
                files.append({"url": media["url"], "bytes": media.get("bytes") or 0})
        return JSONResponse({"files": files, "totalBytes": sum(item["bytes"] for item in files)})

    def state_of(row) -> dict:
        return {"position": row["position"], "status": row["status"], "seq": row["seq"],
                "at": row["updated_at"] or row["started_at"]}

    @application.get("/api/v1/tours/{join_code}/live/state")
    async def live_state(join_code: str, response: Response) -> dict:
        live = database.live_by_code(join_code)
        if live is None:
            raise Problem(404, "not-live", "No session of this tour is live.")
        response.headers["Cache-Control"] = "no-store"
        return state_of(live)

    @application.get("/api/v1/tours/{join_code}/live/stream")
    async def live_stream(join_code: str, request: Request,
                          format: str = Query(default="", max_length=16)) -> StreamingResponse:
        live = database.live_by_code(join_code)
        if live is None:
            raise Problem(404, "not-live", "No session of this tour is live.")
        key = (live["business_id"], live["tour_ref"])
        # ?format= says what the phone follows, for the guide's count by
        # format; anything else is counted without a format.
        queue = hub.subscribe(key, format if format in FORMATS else "")

        async def events():
            try:
                yield "retry: 2000\n\n"
                yield Event("hello", state_of(live), live["seq"]).encode()
                while True:
                    try:
                        event = await asyncio.wait_for(queue.get(), PING_SECONDS)
                    except asyncio.TimeoutError:
                        if await request.is_disconnected() or queue not in hub.listeners.get(key, ()):
                            return
                        yield ": ping\n\n"
                        continue
                    yield event.encode()
                    if event.name == "end":
                        return
            finally:
                hub.unsubscribe(key, queue)

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            # No proxy (a tunnel, nginx) may hold events back or compress
            # them: no-transform and X-Accel-Buffering: no.
            headers={"Cache-Control": "no-cache, no-store, no-transform",
                     "X-Accel-Buffering": "no"},
        )

    application.mount("/media", StaticFiles(directory=settings.media_path), name="media")

    # ---- the visit site ---------------------------------------------------
    # The built visit/dist at /, so /join/DEMO1 and the API share one origin.
    # A path that is a file in dist is that file; any other path is the
    # app's index.html (the SPA fallback), except under /api/ and /media/,
    # which stay 404 problems.
    mimetypes.add_type("text/javascript", ".js")        # Windows may say text/plain
    mimetypes.add_type("application/manifest+json", ".webmanifest")

    @application.get("/join/{code}", include_in_schema=False)
    async def join_link(code: str, format: str = "") -> Response:
        """The Studio's share links and QR codes open /join/<CODE>[?format=].
        Teta's app joins from /?code=<CODE> (its JoinScreen reads it and
        joins at once), so the cloud sends the phone there, format kept."""
        if not re.fullmatch(r"[A-Za-z0-9]{4,12}", code):
            return await visit_site(f"join/{code}")
        target = f"/?code={code.upper()}"
        if format in FORMATS:
            target += f"&format={format}"
        return Response(status_code=302, headers={"Location": target, "Cache-Control": "no-cache"})

    @application.get("/{path:path}", include_in_schema=False)
    async def visit_site(path: str) -> Response:
        if path == "api" or path.startswith("api/") or path.startswith("media/"):
            return problem(404, "not-found")
        dist = settings.visit_dist
        if dist is None or not (dist / "index.html").is_file():
            return problem(404, "visit-not-built", detail="Run npm run build in visit/.")
        root = dist.resolve()
        target = (root / path).resolve()
        inside = target == root or root in target.parents
        if path and inside and target.is_file():
            # Vite hashes the names in assets/; the rest may change any build.
            cache = ("public, max-age=31536000, immutable" if path.startswith("assets/")
                     else "no-cache")
            return FileResponse(target, headers={"Cache-Control": cache})
        if "." in path.rsplit("/", 1)[-1]:
            return problem(404, "not-found")            # a missing file, not a page
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})

    return application
