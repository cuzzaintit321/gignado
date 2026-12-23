# Security Policy

## Supported Versions

Security fixes are maintained on the `main` branch for both the Chrome MV3 extension (`extension/`) and the optional local licensing/invitation server (`server/`).

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities, credential leaks, or extension privilege escalation issues.

Report findings privately through GitHub Security Advisories or contact the maintainer via [jasonpauledwards.com](https://jasonpauledwards.com/) with:

- Affected component (`extension/`, `server/`, or `scripts/package.py`).
- Reproduction steps or proof of concept.
- Potential security impact and recommended mitigation.

## Security Design Controls

- **Extension MV3 Isolation (`extension/`):** Strict `content_security_policy` (`script-src 'self'; object-src 'none'; base-uri 'none'`), explicit optional HTTPS origin permissions (`https://*/*`), safe DOM construction without `innerHTML` HTML injection sinks, and bounded RSS/XML parsing without entity expansion.
- **API & Importer Controls (`server/`):** Fail-closed Bearer token authentication (`GIGNADO_FEED_TOKEN` >= 32 characters with constant-time comparison), allowlisted HTTPS provider URL validation without embedded credentials, SHA-256 license digest storage, defensive response headers, generic 500 error responses, and dedicated non-`INBOX` IMAP folder enforcement.
- **Packaging Safety (`scripts/package.py`):** `safe_extract_zip()` blocks Zip Slip (`..`), absolute paths, Windows drive paths, null bytes, symlinks, and archive size/count bombs.
