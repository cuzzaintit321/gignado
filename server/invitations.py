"""Development invitation ingestion and feed endpoints."""

from __future__ import annotations

import hashlib
import math
import os
import secrets
import sqlite3
import time
from contextlib import closing
from typing import Literal
from urllib.parse import urlsplit

from app import connect
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, field_validator

router = APIRouter()

ALLOWED_HOSTS: dict[str, tuple[str, ...]] = {
    "prolific": ("prolific.com",),
    "respondent": ("respondent.io",),
    "usertesting": ("usertesting.com",),
    "userinterviews": ("userinterviews.com",),
    "connect": ("cloudresearch.com",),
}

ProviderName = Literal["prolific", "respondent", "usertesting", "userinterviews", "connect"]


class Invitation(BaseModel):
    provider: ProviderName
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=8, max_length=2000)
    amount: float = Field(gt=0, le=100000)
    minutes: int | None = Field(default=None, gt=0, le=10080)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Title cannot be empty")
        return cleaned[:300]

    @field_validator("amount")
    @classmethod
    def check_finite_amount(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Amount must be finite")
        return value


def auth(value: str | None) -> None:
    """Enforce fail-closed Bearer token authentication using constant-time comparison."""
    token = os.environ.get("GIGNADO_FEED_TOKEN", "").strip()
    if len(token) < 32 or not secrets.compare_digest(value or "", f"Bearer {token}"):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )


def validate_opportunity_url(provider: str, raw_url: str) -> str:
    """Validate that an invitation URL is credential-free HTTPS on an allowlisted host."""
    if any(ord(ch) < 32 or ch.isspace() for ch in raw_url):
        raise HTTPException(status_code=400, detail="Unsupported opportunity URL")

    try:
        parsed = urlsplit(raw_url)
        port = parsed.port
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Unsupported opportunity URL") from exc

    host = (parsed.hostname or "").rstrip(".").lower()
    allowed = ALLOWED_HOSTS.get(provider, ())
    host_ok = any(host == base or host.endswith(f".{base}") for base in allowed)
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or port not in (None, 443)
        or not host_ok
    ):
        raise HTTPException(status_code=400, detail="Unsupported opportunity URL")

    return raw_url


@router.post("/v1/invitations")
def ingest(body: Invitation, authorization: str | None = Header(default=None)) -> dict[str, str]:
    """Store a deduplicated invitation entry from an authorized importer."""
    auth(authorization)
    safe_url = validate_opportunity_url(body.provider, body.url)
    ident = hashlib.sha256(f"{body.provider}|{safe_url}".encode()).hexdigest()
    with closing(connect()) as db:
        db.execute(
            "INSERT OR IGNORE INTO invitations "
            "(id, title, url, amount, minutes, provider, created) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                ident,
                body.title,
                safe_url,
                body.amount,
                body.minutes,
                body.provider,
                int(time.time()),
            ),
        )
        db.commit()
    return {"id": ident}


@router.get("/v1/invitations")
def feed(authorization: str | None = Header(default=None)) -> list[dict[str, object]]:
    """Return non-expired invitations from the last 7 days."""
    auth(authorization)
    cutoff = int(time.time()) - 7 * 86400
    with closing(connect()) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT id, title, url, amount, minutes, provider "
            "FROM invitations WHERE created > ? ORDER BY created DESC LIMIT 500",
            (cutoff,),
        ).fetchall()
        return [dict(row) for row in rows]
