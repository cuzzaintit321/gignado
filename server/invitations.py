import os, re, time, hashlib, secrets
from urllib.parse import urlsplit
from contextlib import closing
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from app import connect

router=APIRouter()
class Invitation(BaseModel):
    provider: str
    title: str = Field(min_length=1,max_length=300)
    url: str = Field(max_length=2000)
    amount: float = Field(gt=0,le=100000)
    minutes: int | None = Field(default=None,gt=0,le=10080)

def auth(value):
    token=os.environ.get("GIGNADO_FEED_TOKEN","")
    if len(token)<32 or not secrets.compare_digest(value or "", "Bearer "+token):
        raise HTTPException(401,"Unauthorized")

def table(db):
    db.execute("CREATE TABLE IF NOT EXISTS invitations (id TEXT PRIMARY KEY, title TEXT, url TEXT, amount REAL, minutes INTEGER, provider TEXT, created INTEGER)")

@router.post("/v1/invitations")
def ingest(body: Invitation, authorization: str | None=Header(default=None)):
    auth(authorization)
    hosts={"prolific":("prolific.com",),"respondent":("respondent.io",),"usertesting":("usertesting.com",),"userinterviews":("userinterviews.com",),"connect":("cloudresearch.com",)}
    u=urlsplit(body.url)
    if u.scheme!="https" or u.username or u.password or not any(u.hostname==h or (u.hostname or "").endswith("."+h) for h in hosts.get(body.provider,())):
        raise HTTPException(400,"Unsupported opportunity URL")
    ident=hashlib.sha256((body.provider+"|"+body.url).encode()).hexdigest()
    with closing(connect()) as db:
        table(db)
        db.execute("INSERT OR IGNORE INTO invitations VALUES (?,?,?,?,?,?,?)",(ident,body.title,body.url,body.amount,body.minutes,body.provider,int(time.time())))
        db.commit()
    return {"id":ident}

@router.get("/v1/invitations")
def feed(authorization: str | None=Header(default=None)):
    auth(authorization)
    with closing(connect()) as db:
        table(db)
        db.row_factory=__import__("sqlite3").Row
        return [dict(x) for x in db.execute("SELECT id,title,url,amount,minutes,provider FROM invitations WHERE created>? ORDER BY created DESC LIMIT 500",(int(time.time())-7*86400,))]
