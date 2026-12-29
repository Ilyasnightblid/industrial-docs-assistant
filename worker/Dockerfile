FROM ghcr.io/astral-sh/uv:0.14.0-python3.12-trixie-slim AS build
WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --extra parse --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --extra parse --no-editable

FROM python:3.12-slim-trixie
# libgl and glib are required by the image libraries Docling depends on.
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0t64 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home app && mkdir /models /files && chown app /models /files
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH HF_HOME=/models/hf PYTHONUNBUFFERED=1
USER app
CMD ["python", "-m", "worker_service.main"]
