# Contributing to GigNado

Thank you for contributing to GigNado.

## Local Development Setup

### Extension Tests (Node.js 20+)

```bash
node --test test/*.test.cjs
find extension -name '*.js' -print0 | xargs -0 -r -n1 node --check
```

### Licensing & Importer Server Tests (Python 3.12+)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r server/requirements.txt pytest httpx ruff bandit pip-audit
pytest -v
ruff check scripts server tests
bandit -r scripts server -ll
pip-audit -r server/requirements.txt
docker compose -f server/compose.yaml config -q
```

### Build Extension Archive

```bash
python3 scripts/package.py --dev
```

## Contribution Guidelines

- Keep extension scripts compatible with MV3 CSP (`script-src 'self'`) and avoid `innerHTML`/`eval`/inline handlers.
- Keep `server/` endpoints fail-closed on authentication and validate external URLs before storing or requesting them.
- Never commit `.env`, real IMAP credentials, API tokens, or generated `dist/`/`release/` artifacts.
- Update tests and documentation when modifying extension parsers, packaging, or server endpoints.
