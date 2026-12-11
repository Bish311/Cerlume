FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
ENV UV_PROJECT_ENVIRONMENT=/app/.venv UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM builder AS dev-builder
RUN uv sync --frozen

FROM python:3.12-slim AS base
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --system --no-create-home --uid 10001 cerlume
WORKDIR /app

FROM base AS dev
COPY --from=dev-builder /app/.venv /app/.venv
COPY app ./app
RUN mkdir /tmp/cerlume-images && chown cerlume /tmp/cerlume-images
USER cerlume
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8080} --reload"]

FROM base AS runtime
COPY --from=builder /app/.venv /app/.venv
COPY app ./app
USER cerlume
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8080}"]
