"""RFC 9457 problem responses shared by the API."""

from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse


def problem(status: int, slug: str, title: str, detail: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "type": f"https://visitx.invalid/problems/{slug}",
            "title": title,
            "status": status,
            "detail": detail,
        },
        media_type="application/problem+json",
    )


async def http_exception_handler(_: Request, error: HTTPException) -> JSONResponse:
    title = "Unauthorized" if error.status_code == 401 else "Request failed"
    return problem(error.status_code, "request-failed", title, str(error.detail))
