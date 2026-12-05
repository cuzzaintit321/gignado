import argparse
import secrets
import time
from contextlib import closing
from app import connect, digest

p=argparse.ArgumentParser()
sub=p.add_subparsers(dest="action",required=True)
issue=sub.add_parser("issue")
issue.add_argument("--days",type=int,default=30)
revoke=sub.add_parser("revoke")
revoke.add_argument("digest")
args=p.parse_args()
with closing(connect()) as db:
    if args.action=="issue":
        if not 1 <= args.days <= 366: p.error("days must be 1–366")
        key=secrets.token_urlsafe(48)
        hashed=digest(key)
        db.execute("INSERT INTO licenses(digest,expires) VALUES (?,?)",(hashed,int(time.time())+args.days*86400))
        db.commit()
        print("License key (shown once):",key)
        print("Revocation identifier:",hashed)
    else:
        cur=db.execute("UPDATE licenses SET revoked=1 WHERE digest=?",(args.digest,))
        db.commit()
        print("Revoked" if cur.rowcount else "Not found")
