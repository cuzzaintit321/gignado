# Changelog

All notable changes to GigNado are documented in this file.

## [Unreleased]

### Security, Reliability & Presentation Hardening
- Hardened `scripts/package.py` with `safe_extract_zip()` blocking Zip Slip traversal, absolute/Windows drive paths, null bytes, symlinks, and archive count/size bombs.
- Hardened `server/` (`app.py`, `invitations.py`, `import_mail.py`, `manage.py`) with fail-closed `GIGNADO_FEED_TOKEN` (`>= 32` chars), allowlisted HTTPS URL validation, defensive HTTP headers, generic `500` error handling, SQLite WAL/`busy_timeout`/connection closing, and `/health` DB probe.
- Hardened `server/Dockerfile` and `server/compose.yaml` (`read_only: true`, `cap_drop: ALL`, `no-new-privileges`, `HEALTHCHECK`, `server/.dockerignore`) and pinned `server/requirements.txt` (`fastapi>=0.168.4,<1`, `uvicorn>=0.58.0,<1`).
- Hardened Chrome MV3 `extension/` scripts and HTML (`extension/manifest.json`, `platforms.html`, DOM construction safety, feed parsing bounds).
- Added comprehensive Python & extension security tests (`tests/test_package.py`, `tests/test_server.py`, `tests/test_import_mail.py`, `test/extension-security.test.cjs`), `pyproject.toml`, expanded `.github/workflows/tests.yml`, `.env.example`, `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, and `docs/ARCHITECTURE.md`.

## [0.5.0] — Development Build
- Local-first Chrome MV3 extension with manual scanning, saved candidates, dashboard, payout/hourly filters, RSS/JSON feed polling, demo mode, and packaging script.
