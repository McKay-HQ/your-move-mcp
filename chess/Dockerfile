# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

FROM base AS dev
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# The board comes from the "board" build context, which compose.yaml points at the web component's build.
FROM base AS app
COPY --exclude=test_*.py . .
COPY --from=board /board.html ui/board.html

FROM app AS test
COPY test_*.py ./
CMD ["python", "-B", "-m", "unittest", "discover", "-v"]

FROM app AS runtime
USER 10001:10001
CMD ["python", "mcp_server.py"]
