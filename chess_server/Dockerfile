# syntax=docker/dockerfile:1
FROM python:3.15-slim-bookworm AS base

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
COPY your_move ./your_move
COPY --from=board /board.html your_move/board/board.html

FROM app AS test
COPY tests ./tests
CMD ["python", "-B", "-m", "unittest", "discover", "-v"]

FROM app AS runtime
USER 10001:10001
CMD ["python", "-m", "your_move"]
