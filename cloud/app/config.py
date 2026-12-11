"""Strict, side-effect-free configuration for the VisitX cloud."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv


class ConfigurationError(RuntimeError):
    """Raised before serving when required server configuration is unsafe."""


def _flag(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _origin(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise ConfigurationError("VISITX_PEG_ORIGINS entries must be absolute origins.")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ConfigurationError("VISITX_PEG_ORIGINS entries cannot include a path, query, or fragment.")
    if parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ConfigurationError("Only loopback origins may use plain HTTP.")
    return f"{parsed.scheme}://{parsed.netloc}"


@dataclass(frozen=True)
class Settings:
    root: Path
    port: int
    database_path: Path
    media_path: Path
    visitx_secret: str
    public_url: str
    peg_origins: tuple[str, ...]
    workpeg_issuer: str
    workpeg_client_id: str
    workpeg_client_secret: str
    workpeg_redirect_uri: str
    debug: bool
    dev_sign_in: bool
    # The built visit site, served at / (docs/SPEC.md, Hosting). None: not
    # served.
    visit_dist: Path | None = None

    @classmethod
    def from_environment(cls, environment: dict[str, str] | None = None) -> "Settings":
        if environment is None:
            load_dotenv(Path(__file__).resolve().parents[1] / ".env")
        env = environment if environment is not None else os.environ
        root = Path(__file__).resolve().parents[1]
        secret = env.get("VISITX_SECRET", "")
        if len(secret) < 32:
            raise ConfigurationError("VISITX_SECRET must be at least 32 characters.")
        debug = _flag(env.get("VISITX_DEBUG", "0"))
        dev_sign_in = _flag(env.get("VISITX_DEV_SIGN_IN", "0"))
        if dev_sign_in and not debug:
            raise ConfigurationError("VISITX_DEV_SIGN_IN requires VISITX_DEBUG=1.")
        raw_origins = env.get(
            "VISITX_PEG_ORIGINS",
            "https://visitx.workpeg.com,https://visitx.dev.workpeg.com",
        )
        origins = tuple(_origin(value.strip()) for value in raw_origins.split(",") if value.strip())
        if not origins or any("*" in origin for origin in origins):
            raise ConfigurationError("VISITX_PEG_ORIGINS must contain explicit origins only.")
        database_value = env.get("DATABASE_PATH", "data/visitx.sqlite3")
        database_path = Path(database_value)
        if not database_path.is_absolute():
            database_path = root / database_path
        return cls(
            root=root,
            port=int(env.get("PORT", "8000")),
            database_path=database_path,
            media_path=root / "media",
            visitx_secret=secret,
            public_url=env.get("PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/"),
            peg_origins=origins,
            workpeg_issuer=env.get("WORKPEG_ISSUER", "https://workpeg.com"),
            workpeg_client_id=env.get("WORKPEG_CLIENT_ID", "visitx"),
            workpeg_client_secret=env.get("WORKPEG_CLIENT_SECRET", ""),
            workpeg_redirect_uri=env.get("WORKPEG_REDIRECT_URI", ""),
            debug=debug,
            dev_sign_in=dev_sign_in,
            visit_dist=Path(env.get("VISIT_DIST", "") or root.parent / "visit" / "dist"),
        )
