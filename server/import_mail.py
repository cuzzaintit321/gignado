"""Import explicit USD opportunities from a dedicated, user-selected IMAP folder."""

from __future__ import annotations

import email
import http.client
import imaplib
import json
import os
import re
import ssl
from email import policy
from email.message import EmailMessage
from urllib.parse import SplitResult, urlsplit

PROVIDERS: dict[str, str] = {
    "prolific.com": "prolific",
    "respondent.io": "respondent",
    "usertesting.com": "usertesting",
    "userinterviews.com": "userinterviews",
    "cloudresearch.com": "connect",
}

REWARD_RE = re.compile(
    r"(?:reward|payout|compensation|incentive|payment)\s*[:\-]?\s*"
    r"(?:USD\s*\$?|US\$)\s*(\d+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
STUDY_PATH_RE = re.compile(
    r"study|studies|project|research|test|opportunit|participant",
    re.IGNORECASE,
)
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MAX_EMAIL_BYTES = 1_000_000
MAX_BODY_CHARS = 200_000
DEFAULT_API_URL = "http://127.0.0.1:8091"


def parse(msg: EmailMessage) -> dict[str, object] | None:
    """Extract an allowlisted USD invitation from a plain-text email message."""
    addr = email.utils.parseaddr(msg.get("From", ""))[1].lower().strip()
    if "@" not in addr:
        return None
    _, _, sender = addr.rpartition("@")
    sender = sender.rstrip(".")
    provider = next(
        (name for host, name in PROVIDERS.items() if sender == host or sender.endswith(f".{host}")),
        None,
    )
    if not provider:
        return None

    part = msg.get_body(preferencelist=("plain",))
    if not part:
        return None
    body = part.get_content()
    if not isinstance(body, str):
        return None
    body = body[:MAX_BODY_CHARS]

    reward = REWARD_RE.search(body)
    if not reward:
        return None

    subject = " ".join(str(msg.get("Subject") or "").split()).strip()
    title = (subject or "Invitation")[:300]

    for raw in re.findall(r"https://[^\s<>\"]+", body):
        url = raw.rstrip(".,);")
        if len(url) > 2000:
            continue
        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError:
            continue
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or port not in (None, 443)
        ):
            continue
        host = (parsed.hostname or "").rstrip(".").lower()
        if any(
            name == provider and (host == domain or host.endswith(f".{domain}"))
            for domain, name in PROVIDERS.items()
        ):
            if not STUDY_PATH_RE.search(parsed.path):
                continue
            return {
                "provider": provider,
                "title": title,
                "url": url,
                "amount": float(reward.group(1)),
            }
    return None


def validate_folder(folder: str) -> str:
    """Validate that the IMAP folder is non-empty, control-free, and not INBOX."""
    cleaned = folder.strip()
    if not cleaned or any(ord(ch) < 32 for ch in cleaned):
        raise ValueError("Invalid IMAP folder name")
    if cleaned.strip('"').upper() == "INBOX":
        raise ValueError("Use a dedicated invitation folder, not INBOX")
    return cleaned


def validate_api_url(raw_url: str) -> SplitResult:
    """Validate API endpoint URL: HTTP allowed only for loopback, HTTPS required remotely."""
    if not raw_url or any(ord(ch) < 32 or ch.isspace() for ch in raw_url):
        raise ValueError("Invalid GIGNADO_API_URL")
    parsed = urlsplit(raw_url)
    host = (parsed.hostname or "").lower()
    if not host or parsed.username or parsed.password:
        raise ValueError("GIGNADO_API_URL must include a host without credentials")
    if parsed.scheme == "https":
        return parsed
    if parsed.scheme == "http" and host in LOOPBACK_HOSTS:
        return parsed
    raise ValueError("GIGNADO_API_URL must use HTTPS (HTTP allowed only for loopback)")


def post_invitation(
    api_base: str, token: str, item: dict[str, object], *, timeout: int = 10
) -> None:
    """POST a parsed invitation payload to the local/configured GigNado API."""
    base = validate_api_url(api_base)
    host = base.hostname or ""
    port = base.port
    prefix = base.path.rstrip("/")
    path = f"{prefix}/v1/invitations"
    payload = json.dumps(item).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    conn: http.client.HTTPConnection
    if base.scheme == "https":
        conn = http.client.HTTPSConnection(
            host,
            port=port or 443,
            timeout=timeout,
            context=ssl.create_default_context(),
        )
    else:
        conn = http.client.HTTPConnection(host, port=port or 80, timeout=timeout)

    try:
        conn.request("POST", path, body=payload, headers=headers)
        res = conn.getresponse()
        body = res.read()
        if res.status >= 400:
            raise RuntimeError(f"API rejected invitation: HTTP {res.status} {body[:200]!r}")
    finally:
        conn.close()


def main() -> None:
    """Fetch recent messages from the configured IMAP folder and submit matching invitations."""
    token = os.environ["GIGNADO_FEED_TOKEN"].strip()
    if len(token) < 32:
        raise ValueError("GIGNADO_FEED_TOKEN must be at least 32 characters")

    folder = validate_folder(os.environ["GIGNADO_IMAP_FOLDER"])
    imap_host = os.environ["GIGNADO_IMAP_HOST"].strip()
    if not imap_host or any(ord(ch) < 32 or ch.isspace() for ch in imap_host):
        raise ValueError("Invalid GIGNADO_IMAP_HOST")

    api_base = os.environ.get("GIGNADO_API_URL", DEFAULT_API_URL).strip()
    validate_api_url(api_base)

    with imaplib.IMAP4_SSL(
        imap_host,
        ssl_context=ssl.create_default_context(),
        timeout=20,
    ) as mail:
        mail.login(os.environ["GIGNADO_IMAP_USER"], os.environ["GIGNADO_IMAP_PASSWORD"])
        if mail.select(folder, readonly=True)[0] != "OK":
            raise RuntimeError("Cannot open invitation folder")
        status, data = mail.uid("search", None, "ALL")
        if status != "OK" or not data:
            raise RuntimeError("Search failed")
        count = 0
        for uid in (data[0] or b"").split()[-100:]:
            status, parts = mail.uid("fetch", uid, "(BODY.PEEK[])")
            if status != "OK" or not parts:
                continue
            raw = next((x[1] for x in parts if isinstance(x, tuple)), None)
            if not raw or len(raw) > MAX_EMAIL_BYTES:
                continue
            item = parse(email.message_from_bytes(raw, policy=policy.default))
            if not item:
                continue
            post_invitation(api_base, token, item)
            count += 1
        print("Matching invitations submitted:", count)


if __name__ == "__main__":
    main()
