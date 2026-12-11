"""CORS for the Studio Peg's exact origins only (docs/SPEC.md, Cross-origin).

Only the sign-in routes and /api/v1/studio/* answer cross-origin. Public
routes are same-origin with the visit site and get no CORS headers at all.
Credentials are allowed because the SDK's http.* sends them with auth=;
that is safe only because the cloud sets and reads no cookie.
"""

from __future__ import annotations

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CORS_PATHS = (
    "/api/v1/auth/start",
    "/api/v1/auth/finish",
    "/api/v1/auth/dev-sign-in",
)
METHODS = "GET, POST, PUT, DELETE, OPTIONS"
HEADERS = "authorization, content-type"


def cors_path(path: str) -> bool:
    return path in CORS_PATHS or path.startswith("/api/v1/studio/")


class PegCors:
    def __init__(self, app: ASGIApp, origins: tuple[str, ...]):
        self.app = app
        self.origins = frozenset(origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not cors_path(scope["path"]):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        allowed = origin is not None and origin in self.origins

        if scope["method"] == "OPTIONS" and "access-control-request-method" in headers:
            if not allowed:
                await Response(status_code=403)(scope, receive, send)
                return
            answer = Response(status_code=204, headers=self.base(origin))
            answer.headers["Access-Control-Allow-Methods"] = METHODS
            answer.headers["Access-Control-Allow-Headers"] = HEADERS
            answer.headers["Access-Control-Max-Age"] = "600"
            answer.headers["Vary"] = "Origin"
            # Chrome's Private Network Access asks this before an https page
            # calls a loopback cloud during development.
            if headers.get("access-control-request-private-network") == "true":
                answer.headers["Access-Control-Allow-Private-Network"] = "true"
            await answer(scope, receive, send)
            return

        async def send_with_cors(message: Message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out.append("Vary", "Origin")
                if allowed:
                    for name, value in self.base(origin).items():
                        out[name] = value
            await send(message)

        await self.app(scope, receive, send_with_cors)

    @staticmethod
    def base(origin: str) -> dict[str, str]:
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
        }
