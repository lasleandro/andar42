#!/bin/bash
# Container entrypoint of the Andar 42 image on App Service (both Web Apps run this image).
#
# APP_ROLE tells the two apps apart: "web" (API plus the built SPA) and "worker" (background workers, D-22): the flow
# worker's loop, which fires timers and moves runs on, behind a small /health/live endpoint (backend/app/worker_app.py).
set -euo pipefail
cd /app

port="${WEBSITES_PORT:-8000}"

# Schema migrations run once per start, before the API serves; /health/ready answers 503 schema_not_current until then.
# Only the web app migrates, so two apps never race on the same migration.
if [ "${APP_ROLE:-web}" = "web" ]; then
    python -m alembic upgrade head
fi

if [ "${APP_ROLE:-web}" = "worker" ]; then
    application="backend.app.worker_app:app"
else
    application="backend.app.main:app"
fi

# TLS ends at the App Service front end; the container serves plain HTTP on the port App Service gives.
exec python -m uvicorn "$application" \
    --host 0.0.0.0 \
    --port "$port" \
    --workers 1 \
    --log-level "$(echo "${LOG_LEVEL:-info}" | tr '[:upper:]' '[:lower:]')"
