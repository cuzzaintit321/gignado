"""CLI utility to issue or revoke local development license keys."""

from __future__ import annotations

import argparse
import re
import secrets
import time
from contextlib import closing

from app import connect, digest

DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


def issue_license(days: int) -> tuple[str, str]:
    """Issue a high-entropy license key valid for ``days`` days and store its SHA-256 digest."""
    if not 1 <= days <= 366:
        raise ValueError("days must be 1–366")
    key = secrets.token_urlsafe(48)
    hashed = digest(key)
    expires = int(time.time()) + days * 86400
    with closing(connect()) as db:
        db.execute(
            "INSERT INTO licenses (digest, expires) VALUES (?, ?)",
            (hashed, expires),
        )
        db.commit()
    return key, hashed


def revoke_license(digest_hex: str) -> bool:
    """Revoke a license by its 64-character lowercase SHA-256 hex digest."""
    if not DIGEST_RE.fullmatch(digest_hex):
        raise ValueError("digest must be a 64-character lowercase SHA-256 hex string")
    with closing(connect()) as db:
        cur = db.execute(
            "UPDATE licenses SET revoked = 1 WHERE digest = ?",
            (digest_hex,),
        )
        db.commit()
    return cur.rowcount > 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage GigNado local development licenses.")
    sub = parser.add_subparsers(dest="action", required=True)
    issue = sub.add_parser("issue", help="Issue a new license key")
    issue.add_argument("--days", type=int, default=30, help="Validity period in days (1-366)")
    revoke = sub.add_parser("revoke", help="Revoke a license key by SHA-256 digest")
    revoke.add_argument("digest", help="64-character hex digest returned on issuance")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.action == "issue":
        try:
            key, hashed = issue_license(args.days)
        except ValueError as exc:
            parser.error(str(exc))
        print("License key (shown once):", key)
        print("Revocation identifier:", hashed)
        return 0

    try:
        revoked = revoke_license(args.digest)
    except ValueError as exc:
        parser.error(str(exc))
    print("Revoked" if revoked else "Not found")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
