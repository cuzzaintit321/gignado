import hashlib
import hmac
import os
import sqlite3
import time
from contextlib import closing
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="GigNado Licensing", docs_url=None, redoc_url=None)
DB = os.environ.get("GIGNADO_DB", "licenses.sqlite3")

def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS licenses (digest TEXT PRIMARY KEY, expires INTEGER NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)")
    return db

def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()

class LicenseRequest(BaseModel):
    key: str = Field(min_length=32, max_length=256)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/v1/license/verify")
def verify(body: LicenseRequest):
    with closing(connect()) as db:
        row = db.execute("SELECT expires, revoked FROM licenses WHERE digest=?", (digest(body.key),)).fetchone()
    valid = bool(row and not row[1] and row[0] > int(time.time()))
    return {"active": valid, "plan": "pro" if valid else "free", "expires": row[0] if valid else None}

from invitations import router
app.include_router(router)
