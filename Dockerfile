# ==============================================================================
# Andar 42 -- Azure App Service image (Linux container). One image, two Web Apps:
# APP_ROLE=web serves the API and the built SPA, APP_ROLE=worker runs the background workers (FC3).
#   Stage 1 (frontend-builder) builds frontend/ to frontend/dist
#   Stage 2 (python-builder)   installs the pinned Python dependencies into a virtualenv
#   Stage 3 (runtime)          Python 3.11 on Debian 13, unprivileged user, no compiler, no sshd
# Base images are pinned by digest (the same ones as Kirya Core); bump them with --build-arg.
# Post-quantum rule: OpenSSL 3.5 or later for the interpreter and for the psycopg driver. The python:3.11-slim digest
# below is Debian 13, whose libssl is 3.5.x; the build fails here if either stack goes below 3.5.
# ==============================================================================

ARG NODE_IMAGE=node:20-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0
ARG PYTHON_IMAGE=python:3.11-slim@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535

# -- Stage 1: frontend bundle -------------------------------------------------
FROM ${NODE_IMAGE} AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# -- Stage 2: Python dependencies ---------------------------------------------
FROM ${PYTHON_IMAGE} AS python-builder
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --only-binary=:all: -r requirements.txt

# -- Stage 3: runtime ---------------------------------------------------------
FROM ${PYTHON_IMAGE} AS runtime
RUN groupadd --system --gid 10001 andar42 \
    && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin andar42

# PGSSLROOTCERT: the trust store libpq uses for sslmode=verify-full. psycopg-binary bundles its own OpenSSL, whose
# default certificate paths (/usr/lib/psycopg-openssl) do not exist in this image, so libpq is pointed at Debian's
# bundle, which holds the roots of Azure Database for PostgreSQL (DigiCert Global Root G2, Microsoft RSA Root CA 2017).
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PATH=/opt/venv/bin:$PATH \
    PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt
WORKDIR /app

COPY --from=python-builder /opt/venv /opt/venv
# Fails the build when the interpreter's OpenSSL or the one bundled in the psycopg-binary wheel is below 3.5.
COPY scripts/check_runtime_tls_stack.py /tmp/check_runtime_tls_stack.py
RUN python /tmp/check_runtime_tls_stack.py && rm /tmp/check_runtime_tls_stack.py

COPY alembic.ini ./alembic.ini
COPY backend/ ./backend/
COPY templates/ ./templates/
# Served by the API (APP_ROLE=web).
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist/
COPY --chmod=0555 deploy/startup.sh /app/startup.sh

USER 10001:10001
# App Service sends traffic to WEBSITES_PORT (8000, set by the OpenTofu stack).
EXPOSE 8000
# For plain `docker run`; App Service uses its own Health check (path set by the OpenTofu stack).
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health/live' % os.environ.get('WEBSITES_PORT', '8000'), timeout=5)"]
CMD ["/app/startup.sh"]
