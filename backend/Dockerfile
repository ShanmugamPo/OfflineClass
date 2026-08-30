# backend/Dockerfile
#
# Multi-stage build shared by the FastAPI API and the Celery worker.
# Both processes run from the *same* application image/dependencies —
# only the final CMD differs — so there is exactly one image to build,
# test, and keep patched.
#
# Build the target you need:
#
#   docker build --target backend -t tharunam-backend ./backend   # FastAPI (uvicorn)
#   docker build --target worker  -t tharunam-worker  ./backend   # Celery worker
#
# docker-compose.yml wires this up automatically via `build.target: backend`
# / `build.target: worker` on the `backend` and `worker` services.
#
# If you ever need a one-off container with the worker CMD instead of a
# build target, the equivalent manual command is:
#   docker run tharunam-backend celery -A app.workers.celery_app worker --loglevel=info

# ---------------------------------------------------------------------------
# Stage 1: builder — install Python deps into a venv (keeps build tools out
# of the final image).
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ---------------------------------------------------------------------------
# Stage 2: runtime — common base for both the API and the Celery worker.
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

WORKDIR /app

# ffmpeg: required by the Celery worker for clip cut/reframe/caption-burn-in
#         and B-roll compositing (see skills/BACKEND.md, PRP Module 5).
# libpq5: runtime counterpart of libpq-dev, needed by psycopg2-binary.
# curl:   used by the container HEALTHCHECK below.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        libpq5 \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY ./app ./app
COPY alembic.ini .
COPY ./alembic ./alembic

# /app/media: scratch space for downloaded source video / rendered clips
# before they are pushed to S3-compatible object storage. Kept minimal per
# PRP "keep source video retention minimal" guidance — treat as ephemeral.
RUN useradd -m -u 1000 appuser \
    && mkdir -p /app/media \
    && chown -R appuser:appuser /app

USER appuser

# ---------------------------------------------------------------------------
# Stage 3: backend — FastAPI served by uvicorn.
# ---------------------------------------------------------------------------
FROM runtime AS backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# --proxy-headers/--forwarded-allow-ips: trust X-Forwarded-Proto/-For from
# the nginx frontend container (which itself forwards Traefik's original
# public scheme - see frontend/nginx.conf) so FastAPI/Starlette generate
# correct https:// URLs (e.g. trailing-slash redirects) instead of http://.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]

# ---------------------------------------------------------------------------
# Stage 4: worker — Celery worker (video download / transcription / render).
# ---------------------------------------------------------------------------
FROM runtime AS worker

# ffmpeg jobs are CPU/IO heavy: keep in-process concurrency modest and scale
# out with more worker containers/replicas instead of raising this number.
# See docker-compose.yml `worker` service for CPU/memory resource notes.
CMD ["celery", "-A", "app.workers.celery_app", "worker", "--loglevel=info", "--concurrency=2"]
