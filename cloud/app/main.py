"""FastAPI application factory for the VisitX cloud."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .auth import issue_access_token, require_studio_member
from .config import Settings
from .database import Database
from .problems import http_exception_handler, problem


class DevelopmentSignIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    business_id: str = Field(alias="businessId", min_length=1, max_length=200)
    business_name: str = Field(alias="businessName", min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    role: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_environment()
    settings.media_path.mkdir(parents=True, exist_ok=True)
    database = Database(settings.database_path)
    application = FastAPI(title="VisitX cloud", docs_url=None, redoc_url=None)
    application.state.settings = settings
    application.state.database = database
    application.add_exception_handler(HTTPException, http_exception_handler)

    @application.on_event("startup")
    async def initialize_database() -> None:
        database.initialize()

    @application.get("/api/v1/health")
    async def health() -> dict[str, bool]:
        return {"ok": True}

    @application.post("/api/v1/auth/dev-sign-in")
    async def development_sign_in(input: DevelopmentSignIn) -> JSONResponse:
        if not settings.debug or not settings.dev_sign_in:
            return problem(404, "not-found", "Not found")
        if input.role not in {"owner", "admin", "member"}:
            return problem(403, "guest-refused", "Guest access is not allowed")
        member = database.upsert_development_member(
            input.business_id, input.business_name, input.subject, input.name, input.role
        )
        token = issue_access_token(settings, input.business_id, member["id"])
        return JSONResponse(
            {
                "token": token,
                "expiresIn": 3600,
                "business": {"id": input.business_id, "name": input.business_name},
                "member": {"name": input.name, "role": input.role},
            }
        )

    @application.get("/api/v1/tours/{join_code}")
    async def tour(join_code: str) -> JSONResponse:
        public_tour = database.public_tour(join_code)
        if public_tour is None:
            return problem(404, "tour-not-found", "Tour not found")
        return JSONResponse(public_tour)

    @application.get("/api/v1/tours/{join_code}/pack")
    async def pack(join_code: str, format: str) -> JSONResponse:
        if format not in {"sign", "audio", "picture", "captions", "text"}:
            return problem(422, "format-invalid", "Invalid format")
        public_tour = database.public_tour(join_code)
        if public_tour is None:
            return problem(404, "tour-not-found", "Tour not found")
        files = []
        for stop in public_tour["stops"]:
            media = stop.get("media", {}).get(format)
            if media:
                files.append({"url": media["url"], "bytes": media.get("bytes", 0)})
        return JSONResponse({"files": files, "totalBytes": sum(item["bytes"] for item in files)})

    @application.get("/api/v1/studio/whoami")
    async def studio_whoami(member: dict[str, str] = Depends(require_studio_member)) -> dict[str, str]:
        return member

    application.mount("/media", StaticFiles(directory=settings.media_path), name="media")
    return application
