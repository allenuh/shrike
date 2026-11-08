FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv
FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY packages/backend packages/backend
COPY services/api services/api
COPY services/worker services/worker
RUN uv sync --locked --no-dev --all-packages --all-extras --python /usr/local/bin/python

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
ENV PATH=/app/.venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
WORKDIR /app
COPY --from=build /app /app
COPY alembic.ini ./
COPY infra/docker/rds-ca-bundle.crt /etc/ssl/certs/shrike-rds.crt
RUN groupadd --gid 10001 shrike && useradd --uid 10001 --gid 10001 --no-create-home shrike \
    && mkdir -p /run/shrike-health /run/shrike-secrets /run/shrike-tls && chown -R 10001:10001 /run/shrike-health /run/shrike-secrets /run/shrike-tls
VOLUME ["/tmp", "/run/shrike-health", "/run/shrike-secrets", "/run/shrike-tls"]
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 CMD ["python", "-m", "shrike.container", "health"]
CMD ["uvicorn", "shrike_api.main:create_app", "--factory", "--host", "127.0.0.1", "--port", "8000", "--no-access-log"]
