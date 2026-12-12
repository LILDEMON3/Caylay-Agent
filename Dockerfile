# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    PATH=/app/.venv/bin:$PATH
# Copy only allowlisted sources before installation. A VFS builder copies the
# entire parent filesystem for each successive layer.
COPY --chown=10001:0 . ./
RUN --mount=type=secret,id=ca_bundle \
    if [ -s /run/secrets/ca_bundle ]; then \
        export PIP_CERT=/run/secrets/ca_bundle SSL_CERT_FILE=/run/secrets/ca_bundle; \
    fi && \
    python -m pip install --no-cache-dir uv==0.13.9 && \
    uv sync --locked --no-dev --no-install-project && \
    mkdir -p /data && chown 10001:0 /data && chmod 0770 /data
USER 10001:0
CMD ["python", "-m", "uvicorn", "orgmap.app.api:create_app", "--factory", "--host", "0.0.0.0", "--no-access-log"]
