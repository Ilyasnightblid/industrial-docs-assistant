FROM ghcr.io/astral-sh/uv:0.14.0-python3.12-trixie-slim AS build
WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --extra model --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --extra model --no-editable

FROM python:3.12-slim-trixie
RUN useradd --uid 10001 --create-home app && mkdir /models && chown app /models
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH HF_HOME=/models/hf PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
CMD ["uvicorn", "ai_service.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
