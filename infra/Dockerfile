# Research-to-Report API image. Build with the build context set to the repo root (the dir holding
# orchestrakit/, apps/, and pyproject.toml) — this matches docker-compose.yml's `context: ..`:
#   docker build -f infra/Dockerfile -t orchestrakit-api ..
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ORK_MAX_CONCURRENCY=8

WORKDIR /app

# Install the package first (better layer caching) — copy only what's needed to install.
COPY pyproject.toml README.md ./
COPY orchestrakit ./orchestrakit
RUN pip install --no-cache-dir -e .

# The demo app lives outside the package; copy it and put it on the path.
COPY apps ./apps
ENV PYTHONPATH=/app/apps/research-report

# Run as a non-root user (never run a network service as root).
RUN adduser --system --no-create-home app && chown -R app /app
USER app

EXPOSE 8000

# Liveness probe against the app's own /api/health endpoint.
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD \
    python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health').status==200 else 1)"

# Run the API with uvicorn. `--proxy-headers --forwarded-allow-ips='*'` makes uvicorn trust the
# nginx X-Forwarded-For header so the rate limiter keys on the real client IP, not the LB's.
# Scale by running multiple replicas behind a load balancer (see compose).
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
