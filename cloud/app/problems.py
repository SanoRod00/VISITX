"""RFC 9457 problem responses shared by the API.

Clients read `status` and the last segment of `type`, never `detail`
(docs/SPEC.md, Cloud API).
"""

from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

TITLES = {
    400: "Bad request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not found",
    405: "Method not allowed",
    409: "Conflict",
    422: "Unprocessable content",
    429: "Too many requests",
}


class Problem(Exception):
    """Raise anywhere in a route to answer with a problem document."""

    def __init__(self, status: int, slug: str, detail: str = ""):
        super().__init__(slug)
        self.status = status
        self.slug = slug
        self.detail = detail


def problem(status: int, slug: str, title: str = "", detail: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "type": f"https://visitx.invalid/problems/{slug}",
            "title": title or TITLES.get(status, "Request failed"),
            "status": status,
            "detail": detail,
        },
        media_type="application/problem+json",
    )


async def problem_handler(_: Request, error: Problem) -> JSONResponse:
    return problem(error.status, error.slug, detail=error.detail)


async def http_exception_handler(_: Request, error: HTTPException) -> JSONResponse:
    slugs = {401: "unauthorized", 404: "not-found", 405: "method-not-allowed"}
    return problem(error.status_code, slugs.get(error.status_code, "request-failed"),
                   detail=str(error.detail))


async def validation_handler(_: Request, error: RequestValidationError) -> JSONResponse:
    """422 whose detail names the first bad field, e.g. `body.stops.0.title`."""
    errors = error.errors()
    first = errors[0] if errors else {}
    where = ".".join(str(part) for part in first.get("loc", ()))
    message = first.get("msg", "invalid")
    return problem(422, "invalid", detail=f"{where}: {message}" if where else message)
