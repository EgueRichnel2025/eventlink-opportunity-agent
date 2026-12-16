# syntax=docker/dockerfile:1.7
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/

WORKDIR /app

RUN groupadd --system --gid 10001 eventlink \
    && useradd --system --uid 10001 --gid eventlink --home-dir /app eventlink

COPY --chown=eventlink:eventlink backend/pyproject.toml backend/uv.lock ./

# Cache third-party dependencies separately from application source changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --no-install-project

COPY --chown=eventlink:eventlink backend/src ./src
COPY --chown=eventlink:eventlink backend/migrations ./migrations
COPY --chown=eventlink:eventlink backend/alembic.ini ./alembic.ini

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --no-editable

ENV PATH="/app/.venv/bin:${PATH}"
USER eventlink:eventlink

CMD ["python", "-m", "opportunity_agent.scheduling.runner"]
