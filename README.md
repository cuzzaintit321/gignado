![GigNado](assets/cover.png)


# GigNado

[![Extension and server tests](https://github.com/cuzzaintit321/gignado/actions/workflows/tests.yml/badge.svg)](https://github.com/cuzzaintit321/gignado/actions/workflows/tests.yml)

Stop searching. Start earning.

## Engineering overview

A browser-based opportunity discovery system combining Manifest V3 extension logic, permission-scoped feed ingestion and an optional local server. Filtering and candidate storage are performed without automatically applying for jobs or guaranteeing income.

**Source map**

- [`extension`](extension) — Browser extension.
- [`server`](server) — Optional server.
- [`docs`](docs) — Technical documentation.
- [`test`](test) — Feed and engine fixtures.
- [`tests`](tests) — Server/packaging tests.

## v0.5.0 — development build
Local-first Chrome MV3 extension with manual page scanning, saved candidates, a dashboard, minimum payout and hourly filters for authorized JSON feeds, five-minute background polling and new-match badge/notification attempts.

Added a fictional demo mode, platform directory, manual payment ledger, dashboard shortcut and engine unit tests. Run `node --test test/engine.test.cjs` from the repository root. Demo entries are not real paid opportunities.

## Install
Open chrome://extensions, enable Developer mode and load the extension directory. Open extension Details > Extension options for the dashboard.

## Authorized feed setup
Add an HTTPS endpoint you own or have explicit permission to poll. Grant its origin permission when prompted. The endpoint must return a JSON array of objects with id, title, amount (USD number), minutes (optional number), and url (HTTP or HTTPS). See test/feed.json for fictional examples. Host the sample on an authorized HTTPS server to test polling. No live marketplace feeds are included. Browser must be running; polling is best effort.

RSS 2.0 support accepts authorized feeds with explicit USD reward, payout or compensation labels and optional duration labels. See test/feed.xml. Unknown payouts are skipped; no marketplace feeds are bundled. Select RSS in the dashboard when adding a feed.

## Packaging and server setup

### Package the extension
Run `python3 scripts/package.py` to run unit tests, check JavaScript syntax and generate a store ZIP with PNG icons. Extract the ZIP to a separate directory for browser smoke testing. See `release/CHECKLIST.md` and `release/STORE-LISTING.md`. Privacy policy draft: `PRIVACY.md`.

### Optional licensing and invitation server (`server/`)
Copy [`.env.example`](.env.example) to `.env`, set `GIGNADO_FEED_TOKEN` (at least 32 random characters), and start the hardened container:

```bash
docker compose -f server/compose.yaml up -d --build
```

Issue or revoke local development licenses:

```bash
python3 server/manage.py issue --days 30
python3 server/manage.py revoke <64-char-sha256-digest>
```

| Endpoint | Auth | Purpose |
| --- | --- | --- |
| `GET /health` | None | SQLite database connectivity probe |
| `POST /v1/license/verify` | License key body | Verify license key active status and expiration |
| `POST /v1/invitations` | `Bearer GIGNADO_FEED_TOKEN` | Ingest validated opportunity invitation |
| `GET /v1/invitations` | `Bearer GIGNADO_FEED_TOKEN` | List invitations from the last 7 days |

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [CHANGELOG.md](CHANGELOG.md) for architecture, security controls, contributor setup, and release notes.

## Roadmap
- Verify platform permissions and build approved adapters
- Browser integration testing and notification compatibility
- Accounts, automated earnings reconciliation and subscription billing
- Chrome Web Store release

No automatic acceptance. Candidate payouts are not verified. No affiliation with named platforms.

## Commercial Licensing

Original proprietary material is reserved to Jason Paul Edwards. Commercial use, redistribution, resale and white-label licensing require prior written authorization and agreed licensing fees, except where existing licenses, applicable law or GitHub terms permit otherwise. Third-party materials retain their respective licenses.

For pricing and licensing inquiries, visit [jasonpauledwards.com](https://jasonpauledwards.com/). See [LICENSE](LICENSE) for applicable terms.
