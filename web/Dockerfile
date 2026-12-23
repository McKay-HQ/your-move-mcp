FROM node:22-bookworm-slim AS dev

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory /workspaces/your-move-mcp

WORKDIR /workspaces/your-move-mcp/web

RUN install -d -o node -g node node_modules \
    && install -d -m 0700 -o node -g node /home/node/.codex

FROM node:22-bookworm-slim AS build

WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Run with: docker build --target test web
FROM build AS test
RUN npm test

# The board is one self-contained HTML file, the only output other components use.
FROM scratch AS board
COPY --from=build /web/dist/index.html /board.html
