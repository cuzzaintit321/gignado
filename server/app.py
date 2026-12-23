"""GigNado local development licensing and invitation feed server."""

from __future__ import annotations

import hashlib
import logging
import os
import sqlite3
import time
from contextlib import closing

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger("gignado.server")

DEFAULT_DB = "licenses.sqlite3"
DB = os.environ.get("GIGNADO_DB", DEFAULT_DB)

app = FastAPI(title="GigNado Licensing", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    """Attach defensive HTTP headers to every API response."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return a generic error message without leaking internal stack traces."""
    logger.exception("Unhandled server error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def _resolve_db_path(db_path: str | None = None) -> str:
    if db_path is not None:
        return db_path
    if DB != DEFAULT_DB:
        return DB
    return os.environ.get("GIGNADO_DB", DB)


def init_schema(db: sqlite3.Connection) -> None:
    """Ensure required tables exist in SQLite."""
    db.execute(
        "CREATE TABLE IF NOT EXISTS licenses ("
        "digest TEXT PRIMARY KEY, "
        "expires INTEGER NOT NULL, "
        "revoked INTEGER NOT NULL DEFAULT 0)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS invitations ("
        "id TEXT PRIMARY KEY, "
        "title TEXT NOT NULL, "
        "url TEXT NOT NULL, "
        "amount REAL NOT NULL, "
        "minutes INTEGER, "
        "provider TEXT NOT NULL, "
        "created INTEGER NOT NULL)"
    )


def connect(db_path: str | None = None) -> sqlite3.Connection:
    """Open a configured SQLite connection with WAL mode and busy timeout."""
    target = _resolve_db_path(db_path)
    db = sqlite3.connect(target, timeout=10)
    db.execute("PRAGMA busy_timeout = 5000")
    if target != ":memory:":
        db.execute("PRAGMA journal_mode = WAL")
    init_schema(db)
    return db


def digest(key: str) -> str:
    """Compute SHA-256 hex digest for a license key."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class LicenseRequest(BaseModel):
    key: str = Field(min_length=32, max_length=256)

    @field_validator("key")
    @classmethod
    def reject_control_chars(cls, value: str) -> str:
        if any(ord(ch) < 32 for ch in value) or not value.strip():
            raise ValueError("Invalid license key format")
        return value


@app.get("/health")
def health() -> dict[str, str]:
    """Verify server and database availability."""
    try:
        with closing(connect()) as db:
            db.execute("SELECT 1").fetchone()
    except sqlite3.Error as exc:
        logger.error("Health check database failure: %s", exc)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}


@app.post("/v1/license/verify")
def verify(body: LicenseRequest) -> dict[str, bool | str | int | None]:
    """Verify whether an issued license key is active and unrevoked."""
    with closing(connect()) as db:
        row = db.execute(
            "SELECT expires, revoked FROM licenses WHERE digest = ?",
            (digest(body.key),),
        ).fetchone()
    valid = bool(row and not row[1] and row[0] > int(time.time()))
    return {
        "active": valid,
        "plan": "pro" if valid else "free",
        "expires": row[0] if valid else None,
    }


from invitations import router  # noqa: E402

app.include_router(router)
