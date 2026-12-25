# Production-like staging validation

The Compose stack is an isolated validation environment, not a production design.
Production requires managed TLS, KMS-backed object storage, TLS Redis, immutable
logging, managed backups, network controls and approved secrets.

## Start safely

1. Copy `config/staging.env.example` to the gitignored `.env.staging` at the
   repository root and set `BEACON_STAGING_ENV_FILE=.env.staging` in that file.
2. Replace every `CHANGE_ME` with generated staging-only values. Use a URL-safe
   database password and set `BEACON_STAGING_DB_PASSWORD` to the same value.
3. Set `BEACON_STAGING_API_URL` when the browser cannot reach `localhost:8000`.
4. If port 8080 is already in use, set `BEACON_STAGING_WEB_PORT=8081` and
   `CORS_ORIGINS=http://localhost:8081` in `.env.staging`.
5. Validate with `docker compose --env-file .env.staging -f compose.staging.yml config --quiet`.
6. Build and start with `docker compose --env-file .env.staging -f compose.staging.yml up --build`.
7. Confirm API `/health`, `/ready`, the configured frontend port, worker heartbeat, malware
   scan, Redis limiting and one Alembic head.

Use synthetic data only. Execute the role UAT and production acceptance exercise
packet; capture redacted evidence outside Git. Stop the stack normally. Destruction
of its named volumes requires explicit approval because it permanently deletes the
staging database and evidence.

The local-storage evidence backend is intentional for an isolated workstation
exercise and cannot satisfy production encryption evidence. A cloud staging
deployment must use the same managed services and controls planned for production.

## Verify account onboarding

Configure a staging-only TLS SMTP relay, a test inbox, and a reachable HTTPS
frontend URL using the API's BEACON_INVITE_* settings. Do not use production
credentials or accounts.

1. Submit an access request using synthetic data. Verify a platform admin can
   see it and that no invitation arrives before approval.
2. Approve the request for a test agency and role. Verify actual inbox delivery;
   SMTP acceptance alone is not proof of delivery.
3. Redeem the code, sign in, verify the assigned agency and role, and confirm
   the same code cannot be reused.
4. With mail unconfigured, verify an admin can share the code manually.
   Keep invitation codes and passwords out of captured evidence.
