# syntax=docker/dockerfile:1
# Agent image: small, no build tools, runs as an unprivileged user.
#   docker build -t agent-starter .
#   docker run --rm -it --env-file .env agent-starter

ARG PYTHON_IMAGE=python:3.12-slim

# --- build stage: install dependencies into /app/.venv ----------------------
FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Dependencies first (cached unless pyproject.toml / uv.lock change).
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project
# Then the project itself, installed as a normal (non-editable) package.
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# --- runtime stage -----------------------------------------------------------
FROM ${PYTHON_IMAGE}
RUN useradd --system --uid 10001 --home-dir /nonexistent --shell /usr/sbin/nologin agent
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    PYDANTIC_AI_NO_BANNER=1 \
    PYDANTIC_AI_NO_VERSION_CHECK=1
USER agent
WORKDIR /tmp
ENTRYPOINT ["agent-starter"]
