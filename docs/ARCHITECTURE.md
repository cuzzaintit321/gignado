# GigNado Architecture

## Overview

GigNado combines a local-first Chrome Manifest V3 extension (`extension/`) with an optional self-hosted FastAPI + SQLite licensing and invitation feed service (`server/`), an optional IMAP email importer (`server/import_mail.py`), and a deterministic package builder/extractor (`scripts/package.py`).

```mermaid
flowchart LR
    Browser["Chrome MV3 Extension (extension/)"] -->|Optional HTTPS JSON/RSS poll| Feeds["Authorized JSON/RSS Feeds"]
    Browser -->|Optional Bearer auth| Server["FastAPI Licensing & Feed Server (server/app.py)"]
    Imap["IMAP Importer (server/import_mail.py)"] -->|IMAP4_SSL + allowlist| Mail["Dedicated Mail Folder"]
    Imap -->|HTTPS / Loopback POST /v1/invitations| Server
    CLI["manage.py CLI"] --> DB[("SQLite WAL: licenses.sqlite3")]
    Server --> DB
    Pack["scripts/package.py"] --> Zip["Verified Chrome Web Store ZIP"]
```

## Components

- **`extension/`**: MV3 background service worker (`background.js`), popup (`popup.js`), dashboard (`dashboard.js`), opportunity scoring/filtering (`engine.js`), bounded JSON/RSS parser (`feed-parser.js`), and optional license/invitation clients (`subscription.js`, `invitations.js`).
- **`server/app.py` & `server/invitations.py`**: FastAPI service (OpenAPI/Swagger disabled by default) exposing `GET /health`, `POST /v1/license/verify`, `POST /v1/invitations`, and `GET /v1/invitations` backed by SQLite WAL storage.
- **`server/manage.py`**: CLI (`issue --days N`, `revoke <sha256>`) generating 48-byte tokens while storing only SHA-256 digests in SQLite.
- **`server/import_mail.py`**: Connects over `IMAP4_SSL` to a user-specified non-`INBOX` folder, extracts allowlisted provider study links with explicit USD rewards, and posts them over HTTPS (or loopback HTTP) to `/v1/invitations`.
- **`scripts/package.py`**: Generates deterministic PNG icons, validates manifest & JS checks, packages release/dev extension ZIPs, and provides `safe_extract_zip()` for secure extraction.
