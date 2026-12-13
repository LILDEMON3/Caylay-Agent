FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    PATH=/app/.venv/bin:$PATH
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca_bundle \
    if [ -f /run/secrets/ca_bundle ]; then \
      export SSL_CERT_FILE=/run/secrets/ca_bundle PIP_CERT=/run/secrets/ca_bundle; \
    fi \
    && python -m pip install --no-cache-dir uv==0.13.9 \
    && uv sync --locked --no-dev --no-install-project \
    && mkdir -p /data \
    && chown 10001:0 /data \
    && chmod 0770 /data
COPY --chown=10001:0 orgmap ./orgmap
COPY --chown=10001:0 config ./config
USER 10001:0
CMD ["python", "-m", "uvicorn", "orgmap.app.api:create_app", "--factory", "--host", "0.0.0.0", "--no-access-log"]
