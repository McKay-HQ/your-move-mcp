# Develop in the VS Code dev containers

Open `chess_server/` or `web/` in VS Code and run **Dev Containers: Reopen in Container**. Run the commands below from the repository root unless a step says otherwise.

## Server

The `chess_server/` container mounts the repository, so the server tests need a built board at `chess_server/your_move/board/board.html`, which Git ignores. Build it in the `web/` container, as below, then copy it:

```sh
mkdir -p chess_server/your_move/board
cp web/dist/index.html chess_server/your_move/board/board.html
```

The tests store games in MongoDB, so start Compose on the host (`docker compose up -d mongo`) before opening the `chess_server/` container. The container joins the Compose network and uses the `your_move_test` database. Run the tests with `python -B -m unittest discover -v`.

### Change Python packages

`chess_server/requirements.in` lists the direct dependencies with version ranges. `requirements.txt` pins every package, indirect ones included, to an exact version with hashes, and is what the images install. Dependabot updates it weekly. After editing `requirements.in`, regenerate it from the repository root:

```sh
docker run --rm -v "$PWD/chess_server:/work" -w /work python:3.12-slim-bookworm \
  sh -c "pip install -q pip-tools && pip-compile -q --generate-hashes --strip-extras --no-emit-index-url -o requirements.txt requirements.in"
```

## Board

The board's source is in `web/`: React and TypeScript, built by Vite into one self-contained HTML file, as MCP Apps require. In the `web/` container, run:

```sh
npm install
npm test
npm run build
```

`docker compose build` builds the board the same way and copies it into the chess image, so the chess server never depends on `web/` source. The server serves the board as is.
