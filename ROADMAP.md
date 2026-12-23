# Your Move MCP Roadmap

## Project goal

Let a human play chess against a model inside the chat, on a board that is always consistent with the game. Chat models offer text moves or a drawn board that goes wrong, and existing chess plugins support only one color or show a board a move behind. This project serves the board as an MCP App backed by a server that is the single source of truth.

The project also demonstrates a modern, secure, containerized service built with AI tools: one-command local setup, tests and security checks in CI, and a public deployment on Azure.

`chess_server/` owns game state, rules, and MCP, and serves the interactive board as an MCP App that the AI client renders in the chat. `web/` builds the board and provides a Node dev container for board work.

### Out of scope: analysis and benchmarking

Stockfish analysis, model comparison, and position retrieval move to a separate project with its own audience. Players who use the board need none of it. The two projects stay decoupled:

- The analysis project reads games only as PGN or FEN, from `get_pgn` and `get_game`. It never reads this project's database.
- A benchmark harness plays models through the same MCP tools as any other client.
- If the analysis service is itself an MCP server, a host can connect both, and the model passes a game's PGN from one to the other with no code linking them.
- This project supports it by keeping the tool interface a stable, typed contract and recording the players in PGN. It adds no export API, events, or callbacks until the analysis project needs them.

Start the analysis project after this one is deployed. Move `analysis/games/*.pgn` there.

## Milestone 1 — Play through an external MCP client

Follow the detailed implementation checklist in [chess_server/MILESTONE_1.md](chess_server/MILESTONE_1.md).

- [x] Use `python-chess` to manage standard games and validate moves. Expose `start_game`, `get_game`, and `make_move` through a local stdio MCP server with explicit game results.
- [x] Connect an external model through an MCP-compatible host and play a game using the tools.
- [x] Verify that a rejected move preserves board state and history, a legal retry continues play, and completed games report their result. Cover stalemate, promotion, and en passant.
- [x] Verify stdio and Streamable HTTP locally and document the ngrok test setup.
- [x] Verify a remote MCP connection through ngrok.

## Milestone 2 — Play on an interactive board in the chat

Serve the board as an [MCP App](https://modelcontextprotocol.io/docs/extensions/apps): a `ui://` HTML resource linked from a tool, rendered by the host in a sandboxed iframe. The board reads and changes the game only through the existing MCP tools, so the server stays the source of truth.

- [x] Build the web dev container and verify Node 22, npm, Git, and write access to the dependency volume for the non-root development user.
- [x] Spike the board in Claude Desktop over stdio. A `show_board` tool rendered an HTML board, a clicked move reached `make_move`, the board asked Claude for a reply, and the same board updated in place after Claude's move. Claude Desktop places the board's message in the input box, so the player presses Enter to hand Claude the turn. Built on the `feature/in-chat-board` branch.
- [x] Build the board from the spike with tests. The board is a React and TypeScript app in `web/`, built into one HTML file and copied into `chess/ui/board.html`. Unit tests cover FEN parsing, material, and move handling. The board supports legal-move highlights, promotion selection, orientation for the side being played (`show_board` requires `side`), a flip button, material balance, a move list, the game result, and the host's display modes (fullscreen shows it in a side panel in Claude Desktop). A `get_pgn` tool exports the game as PGN, and the board offers it for copying at game end. Server tests cover `show_board`, the board resource, and PGN export. Board behavior in the host was verified by hand in Claude Desktop.
- [x] Play a full game against Claude on the board. Played Black and won by checkmate. A rejected move from Claude and a rejected move from a stale board both left the board consistent with the server.
- [x] Verify the board in a remote host through Streamable HTTP and ngrok. claude.ai connected as a custom connector with no sign-in, listed the tools, rendered the board, and played moves both ways. claude.ai asks the user to approve each app message. With "Allow once" the message went through at once. After "Always allow", messages were delayed, and some failed or arrived twice. The board no longer sends a message after each move. It shows a "Send to model" button and asks the player to type "your move" in the chat, which works in every host. claude.ai caches the view by URI, so the server puts a hash of `board.html` in the board's URI to make hosts load a changed board. ChatGPT web also connected as a custom connector with no auth, and there the board's "Send to model" messages reached the model without an approval prompt. The board follows the host's light or dark theme, verified in ChatGPT's dark mode.
- [x] Start a game from a position. `start_game` takes an optional `fen` and rejects malformed or illegal positions with `invalid_fen`. A position that is already over starts as a finished game. Game state reports `initial_fen` and `custom_start`, and `history` lists the moves since `initial_fen`, so replaying it on `initial_fen` reaches the current FEN. PGN export records the setup, and the board numbers moves from the starting move number, including Black to move. Server and board tests pass. In claude.ai, a game from the Traxler position after 5.Nxf7, with Black to move, numbered the board's move list from 5... Bxf2+, and the server rejected an illegal Qf1 from Claude before it played Kf1.
- [x] Build and run with Docker Compose. `docker compose up --build` builds the board from `web/` into the chess image, so `board.html` is no longer committed. The built board matched the committed copy byte for byte. All 37 tests passed through `docker compose run --rm test`, and live games worked in claude.ai and ChatGPT web over ngrok, with the public host read from `.env`.
- [x] Verify Auth0 tokens when the server runs with OAuth (RS256 through the tenant's JWKS, issuer, audience equal to the MCP URL, expiry, required scopes), answer `401` with `resource_metadata` or `403` for a missing scope, and serve the protected resource metadata. Configured by `AUTH0_DOMAIN`, `MCP_RESOURCE_URL` and `REQUIRED_SCOPES`, and off without them. Tests cover valid, expired, wrong-audience, wrong-issuer and forged tokens, tokens in the query string, the `401` header, scopes and the metadata. Removed in Milestone 4, because the public demo stays open; Git history keeps the code.

## Milestone 3 — Rename the project

Top priority. "Chess Arena" collides with [ChessArena](https://arxiv.org/abs/2509.24239), an ACL 2026 benchmark where LLMs play each other for a leaderboard, and "arena" is common among chess MCP servers. This project is a human-versus-model board, not a benchmark, and its name should say so.

- [x] Choose a name: Your Move, with the repository slug `your-move-mcp`. It names the turn-taking loop the board is built around. The slug was free on GitHub, PyPI, and npm. An unrelated fitness MCP server, "Your Move Exercise Video API", shares the display name in MCP directories, so listings say chess.
- [x] Rename the project in the code and docs: the image and Compose project names, the `FastMCP` server name, the `ui://` board URI, the PGN `Event` header, the board package, the dev containers, AGENTS.md, README, ROADMAP, and `MILESTONE_1.md`. The dev container volumes have new names, so Codex needs a new sign-in. All 37 tests passed through Compose, and the server reported `Your Move` and served the board at `ui://your-move/board-<hash>.html`.
- [x] Rename `chess/` to `chess_server/`, because a folder or package named `chess` hides python-chess's `chess` module (and `mcp` would hide the MCP SDK). Updated the dev container, Compose, `.gitattributes`, and the docs. Earlier checklist entries keep the old path as they were recorded. All 37 tests passed from the new folder.
- [x] Rename the GitHub repository to `your-move-mcp`, then update the `origin` URL and the Claude Desktop config. In Claude Desktop, through a custom connector to the renamed server over ngrok, the board updated in place after the model's moves.

## Milestone 4 — Clean up the code and configuration

An in-depth pass before deployment, so the code, configuration, and docs read as a finished project.

- [x] Share game state between server processes. Claude Desktop now starts a local stdio server twice, sending the model's tool calls to one process and the board's to the other. With games in memory, the board polled a process that did not have the game and sat still. Through one HTTP server over ngrok, the same board worked. The server must not assume one process per host, and Azure with more than one replica needs the same fix.
  - [x] Store games in MongoDB: a game is one document with no relations, and Azure Cosmos DB for MongoDB has a free tier. MongoDB 8 runs as a Compose service with the `mongo-data` volume and a health check, reachable only on the Compose network. If users are ever added, put them in a relational store and link games by user ID.
  - [x] Replace `GameManager` with a persistence layer. `GameRepository` defines `next_id`, `create`, `find_by_id`, and `save`, and `MongoGameRepository` is its only implementation, so all tests run against a real database. The repository hands out game IDs as random UUIDs, which cannot be guessed, because an ID is the only key to a game. `GameRecord` is the stored form, and `GameDocumentMapper` documents and maps the `games` document: `_id`, `initial_fen`, the UCI `moves`, `resigned`, `started`, `version`, and `updated_at`. A game is rebuilt by replaying its moves.
  - [x] Reject stale moves. `save` updates a game only if its `version` is the one it was loaded with, like JPA's `@Version`, and raises `StaleGameError` otherwise. The service answers `stale_game` with the current position.
  - [x] All 47 tests passed through `docker compose run --rm test`, including seven repository integration tests, two services sharing one game, and a move from an outdated position rejected as `stale_game`. In Claude Desktop, the stdio entry joined the Compose network with `MONGODB_URI`, and the board updated in place with no tunnel. Desktop again started two processes, which received 7 and 47 tool calls and shared one game of 10 moves at version 10.
- [x] Make the database calls async before the public launch. The tools call `pymongo` synchronously, so one slow query blocks the server for everyone: with the database down, a single call stopped all other work for 5 seconds. Use PyMongo's `AsyncMongoClient` with async tools, much as Spring's reactive MongoDB support does.
  - `MongoGameRepository` uses PyMongo's `AsyncMongoClient`, and the repository, the service and the MCP tools are async. The game model and the board resource are unchanged. A new test points a repository at an unreachable database: while the lookup waits for its 1-second timeout, a timer on the same event loop keeps running, where the blocking driver stopped everything. All 47 tests passed through Compose, and the runtime image played a move over HTTP that a separate stdio process then read from MongoDB. Test runs end with a `ResourceWarning` for the server module's client, which is created on import and never closed; the server keeps it for its whole life.
- [x] Show polling errors on the board, and keep it from freezing. The board dropped error replies such as `unknown_game`, and a reply that came after polling stopped (about 3 minutes) never appeared. It now shows errors and clears them once polling works again, starts a fresh round of polling when the turn is sent to the model, and offers a "Refresh" button whenever polling has stopped. It also reports a message the host refuses and sends each turn only once. Ten `useGame` tests cover this with a fake host and clock; eight failed before the change.
- [x] Finish the fixes from the board's code review, in three commits.
  - [x] Simplify. `PgnExport` fetches its own PGN through a typed `getPgn` in `host.ts`, instead of `useGame`. `BoardApp` stores whether the board is flipped and works out the bottom side from it. Endings such as "threefold repetition" show without underscores. All 25 board tests passed, two of them new for the PGN.
  - [x] Make the board accessible. Squares are buttons with labels such as "e4, white pawn", and promotion buttons say "Promote to queen". A selected square or open promotion choice clears when the board stops being interactive. Four board tests play through the labeled buttons. Arrow-key movement between squares is left out.
  - [x] Fit the board to phones. Squares shrink below 52px when the screen is narrow, and each theme color is defined once with `light-dark()`. Checked in Chrome at 320, 390 and 700 pixels wide, in light and dark, and on a phone with ChatGPT.
- [ ] Add a Resign button to the board. Show it only while a game is in progress, and ask for confirmation in place, because chat apps may block browser pop-ups. It calls the existing `resign` tool for the player's side, so the server does not change.
- [x] Reject moves made from an outdated board. The board sends `moves_seen`, the number of moves in the position the player saw, and `make_move` answers `stale_game` with the current position if the game has changed since. Before, a move that was still legal was played in a position the player had not seen. Models may leave `moves_seen` out.
- [x] Ignore replies that arrive late. A slow reply to a move could put the board back a move, reopen a finished game, or switch back to an earlier game. The board now keeps what it shows if it is for another game or further along. Tests cover all four cases.
- [x] Hide database errors from players. `MongoGameRepository` logs what MongoDB reports and raises `GameStorageError`, whose message is safe to show. Before, the reply included the database address. The board keeps polling and recovers when the database is back.
- [x] Group the server into one `your_move` package, layered like a Spring application: `model/`, `repository/`, `service/`, and `auth/`, with the built board in `board/` and the tools in `server.py`. Dependencies go one way, from the server to the service, the repository, and the model. Tests mirror the package in `tests/`, which keeps them out of the runtime image. The server starts with `python -m your_move`. The Claude Desktop config did not change, because it runs the image with its default command. All 47 tests passed through Compose, and the runtime image answered over HTTP and stdio.

- [ ] Make `docker compose up` the only local setup. With no `.env`, the server runs locally with no auth and no tunnel, ready for local clients: Claude Code over Streamable HTTP, or Claude Desktop with the board over stdio through `docker run -i`. Web hosts such as claude.ai and ChatGPT cannot reach localhost, so they use the deployed URL.
  - With no `.env`, the server now runs locally with no sign-in and no tunnel. Still to do: document how to connect Claude Code to `http://127.0.0.1:8000/mcp`.
- [x] Make tunnels the user's choice. Rename `CHESS_MCP_PUBLIC_HOST` to a neutral name such as `PUBLIC_HOST`, remove ngrok examples from code and `.env.example`, and move the tunnel setup out of the README quickstart into optional docs. Keep dev defaults in code and production settings in the Azure deployment.
  - `PUBLIC_HOST` replaced `CHESS_MCP_PUBLIC_HOST` with the `Settings` class. The tunnel setup and the claude.ai and ChatGPT tips moved from the README to `docs/remote-access.md`, written for any tunnel with ngrok as one example. The Claude Desktop setup moved to `docs/claude-desktop.md`, with a note that custom connectors need the tunnel, and the manual tool walkthrough moved to `docs/tools.md`. The dev container guide moved to `docs/vscode.md`. The README keeps a short "Play on the board" section that links to the first three, and `.env.example` no longer names ngrok. The server code has no ngrok references.
- [x] Read all configuration through one typed `Settings` class with `pydantic-settings`, the counterpart of Spring's `@ConfigurationProperties`. It replaces the separate readers in `transport_security()` and `MongoGameRepository.from_env()`, and rejects bad values at startup. Each environment stays its own profile by setting its variables: Compose for development and tests, Azure Container App settings and secrets for production. Keep per-environment files with secrets out of the repository.
  - `your_move/config/settings.py` reads `TRANSPORT`, `BIND_HOST`, `MONGODB_URI` and `PUBLIC_HOST` (renamed from `CHESS_MCP_PUBLIC_HOST`), and counts empty values as unset. Bad values stop startup with one message that names every problem and repeats no values. The command-line options are gone, including `--port`, because Compose and Azure map the fixed port 8000: Compose sets `TRANSPORT` and `BIND_HOST`, and the image still defaults to stdio. The repository receives its URI from the server.
  - All 46 tests passed through `docker compose run --rm test`, including settings tests, a startup error that does not echo the bad value, and a `repr` that leaves out `MONGODB_URI`. The Compose server answered an HTTP `initialize` request on port 8000, accepted requests addressed to `PUBLIC_HOST`, and refused an unknown host with `421`.
- [x] Quiet the MongoDB health check. It ran `mongosh` every 5 seconds, and `mongod` logged each connection. A plain `depends_on` would not wait for MongoDB, so a cold start could fail the first tests after the client's 5-second timeout. The check now runs every second only until MongoDB answers, then once a day. From a cold start with an empty database, MongoDB was healthy after about a second, it logged one check, and all 46 tests passed.
- [x] Remove Auth0 sign-in. The public demo stays open, because a sign-in step would turn away the people it is for, so the `auth/` package, its tests, its three settings, `PyJWT` and the README setup are gone. Git history keeps them if sign-in is ever needed.
- [ ] Make the tools a typed contract. Replace `dict[str, object]` returns with typed models so each tool publishes an output schema. List the allowed values for `resign`'s `side`, as `show_board` does. Keep the tool names, keep every tool returning the full game state, and keep `get_game`, which the board polls for the model's moves and the model needs to see the position after the player's move.
- [ ] Record the players in PGN export. Fill the `White` and `Black` headers with display names, such as "Player" and the model's name, instead of `?`. There are no user accounts.
- [ ] Log tool calls by name, without game contents, to see which tools hosts and models actually use.

## Milestone 5 — Deploy to Azure with GitHub Actions

Ship a public demo that a reader can try by pasting one URL into claude.ai or ChatGPT.

- [x] Pin exact Python package versions, so a rebuild cannot bring in different libraries.
  - `requirements.in` lists the four direct dependencies, and `pip-compile` generates `requirements.txt` with exact versions and hashes for all 32 packages. The server now depends on `chess` directly instead of the `python-chess` placeholder. The board was already pinned by `package-lock.json` and `npm ci`. All 46 server tests passed with the pinned packages.
- [x] Run CI on every pull request: the server tests through Compose, the board tests, and the image build. Add Dependabot and a security scan such as CodeQL or Trivy.
  - `.github/workflows/ci.yml` runs the server tests through Compose, the board tests through a new `test` stage in `web/Dockerfile`, and a Trivy scan of the runtime image that fails on fixable high or critical vulnerabilities. `codeql.yml` analyzes Python, TypeScript and the workflows on every pull request and weekly. `dependabot.yml` updates pip, npm, the Dockerfiles, the Compose MongoDB image and the Actions weekly. Actions are pinned to commits, and Trivy runs from its own image, whose version is updated by hand. Locally, the 46 server tests and 34 board tests passed, Trivy found nothing in the runtime image, and `actionlint` found no problems. On GitHub, the first run failed to build: the runner's Compose did not add the board when building the test image, so the workflow now builds the board explicitly. On GitHub, CI and CodeQL then passed on the fix's pull request, on `main`, and on Dependabot's board update. CodeQL takes under a minute per language.
- [ ] Upgrade major versions on purpose, one at a time, each with its own tests: `mcp` 2, `chess` 2, MongoDB 9, Python 3.15 and Node 26. Dependabot proposed all five in its first week, and Python 3.15's image failed the Trivy scan with `setuptools` 70.3.0 (CVE-2025-47273). Dependabot now skips major updates and new Python versions.
- [ ] Harden the open demo. Limit request size and the rate of game creation, and delete games idle for more than a set number of days. Keep the container non-root and the database access limited to the games collection, with nothing else in its resource group.
- [ ] Define the infrastructure in Bicep: Azure Container Apps with HTTPS ingress, and Azure Cosmos DB for MongoDB on its free tier. Check the free tier terms of the RU and vCore options, and that the driver calls work against Cosmos DB. Pass the connection string as a Container App secret. Cap the replica count and set a budget alert. With games persisted, the app can scale to zero.
- [ ] Deploy from GitHub Actions on merge to `main`: push the image to GHCR and deploy with OIDC federated credentials, so the repository stores no Azure secrets.
- [ ] Verify a full game on the deployed URL in claude.ai and ChatGPT web.

## Milestone 6 — Finish the README

- [ ] Lead with the live URL, a demo GIF, and the CI badge. Follow with the one-command quickstart, an architecture diagram, and the design decisions: the server as the source of truth, stale-move rejection, typed tools, and the open demo's hardening.
- [ ] Then keep the project maintained and start the analysis project.

## Milestone 7 — List in the Claude and ChatGPT directories

Anyone can add the deployed server by URL, so a listing is optional. It needs the deployed URL and the finished README first.

- [ ] Read the full, current submission rules of both directories and turn them into a checklist here.
- [ ] Give every tool a title and a read-only or destructive hint, which the Claude directory requires.
- [ ] Confirm that every tool returns meaningful text content alongside the board, as the MCP Apps specification requires.
- [ ] Prepare the listing materials, such as screenshots, and submit.

## Working with Codex

Keep this file at the repo root and keep detailed implementation checklists with the component they cover. When reopening a dev container scoped to `chess_server/`, use `chess_server/MILESTONE_1.md` to resume if the root is outside the mounted workspace. Mark milestones complete after verifying their acceptance checks. Keep the quickstart in the README, other setup in `docs/`, and credentials outside the repository.
