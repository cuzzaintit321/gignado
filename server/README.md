# Licensing development backend

From this directory run docker compose up --build -d. Health: curl http://127.0.0.1:8091/health.
Issue a test license with docker compose exec licensing python manage.py issue --days 30. Keep the key private. Revoke with docker compose exec licensing python manage.py revoke DIGEST.
POST /v1/license/verify accepts JSON with a key field. The database stores only SHA-256 digests of randomly generated high-entropy keys.
This is a local development service, not a production billing system. Before exposing it publicly, add HTTPS, rate limiting, monitoring, backups, Stripe webhook verification and idempotent subscription lifecycle handling. No customer accounts or extension enforcement are implemented yet.
