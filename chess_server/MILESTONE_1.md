# Your Move MCP — Milestone 1

## Goal

Connect an external AI model through an MCP-compatible host and play a standard chess game using the exposed tools.

## Layout and boundaries

- List Python dependencies in `chess_server/requirements.txt` for now. Python modules sat directly in `chess_server/` during this milestone. They have since moved into the `your_move` package, so the paths below are the original ones.
- `game.py` owns board state, move validation, and history with `python-chess`. Keep it independent of MCP, model providers, and user interfaces.
- `game_manager.py` generates game IDs, passes them to `Game`, and stores games in memory.
- `game_service.py` uses `GameManager` and provides structured responses for starting games, reading state, and submitting moves.
- `mcp_server.py` forwards stdio tool calls to a `GameService` instance. Each server process owns its own games for this milestone.
- Use the existing dev container and project conventions. Inspect the files and run the existing checks before changing anything.

## Build order

- [x] Implement the game logic and the three MCP tools. Verified with `python -m unittest discover -v`. All 12 tests passed, including nine stdio integration tests covering tool discovery, game state, and move handling.
- [x] Extract the shared game service and test it directly. All nine tests passed with `python -B -m unittest discover -v`, including four service tests and two stdio tests for tool schemas and structured responses.
- [x] Move game ID generation and registration into `GameManager`. All nine tests passed, including distinct game IDs and lookup through the existing MCP tools.
- [x] Add `Game.is_over()` and `Game.get_turn()` for direct backend queries. All 10 tests passed, including turn changes and checkmate.
- [x] Add direct getters for FEN, SAN history, and legal UCI moves. The state snapshot uses the same getters. All 10 tests passed.
- [x] Use board-aware UCI parsing for move validation and handle `ValueError` in the service. All 12 tests passed, including rejection of malformed and null moves and acceptance of castling notation normalized by the parser.
- [x] Have `Game.make_move()` apply a move or raise. `GameService` builds the resulting snapshot for MCP. All 12 tests passed.
- [x] Expose `is_over` and `termination` in game responses. All 12 tests passed, including ongoing games over MCP and checkmate through the service.
- [x] Add `Game.get_termination()` and reuse it in snapshots. All 12 tests passed, including direct checks for an ongoing game and checkmate.
- [x] Move snapshot assembly into `GameService` and remove `Game.get_state()`. All 12 tests passed, including the structured MCP response checks.
- [x] Set the Docker runtime command to `python mcp_server.py`. Built the runtime image, verified all three MCP tools over stdio using its default command, and ran all 12 tests inside the container.
- [x] Document connecting an external client over stdio and assess Streamable HTTP for remote clients.
- [x] Add Git and Docker build-context exclusions for local credentials and generated files.
- [x] Apply code review fixes. The server exits with a clear error unless `CHESS_MCP_PUBLIC_HOST` is a bare hostname, `--port` sets the HTTP port, and the `mcp` minimum is 1.30, the version installed in Docker. All 17 tests passed in the runtime image with `chess/` mounted, and the server answered an HTTP `initialize` request on port 9001.

## MCP tool contract

| Tool | Input | Result |
| --- | --- | --- |
| `start_game` | No arguments for a standard game | A new game ID and initial state |
| `get_game` | Game ID | FEN, side to move, legal moves in UCI, move history in SAN, `is_over` boolean, `termination` reason or `null`, and a standard `result` marker |
| `make_move` | Game ID and a UCI move | Updated state on success. A failed call (`isError: true`) with an error code and message on rejection. |
| `resign` | Game ID and the resigning side, `white` or `black` | Final state with `termination: "resignation"` and a win for the other side. `invalid_arguments` or `game_over` on rejection. |

The `result` marker is `*` while the game is ongoing, `1-0` for a White win, `0-1` for a Black win, or `1/2-1/2` for a draw. Reject malformed or illegal moves, unknown game IDs, and moves after game end. A rejection must leave the board and history intact.

## Acceptance checks

- [x] Verify tool discovery, game creation, move submission, state retrieval, and recovery from a rejected move over stdio. An SDK client played a scripted game through checkmate.
- [x] Verify explicit win and draw results, stalemate, promotion, and en passant. All 15 tests passed with `python -B -m unittest discover -v` in the chess Docker runtime environment.
- [x] Verify the opt-in Streamable HTTP endpoint locally. All 16 tests passed in Docker, including HTTP initialization, tool discovery, game creation, move submission, state retrieval, and rejection of an untrusted Origin.
- [x] Install ngrok on Windows and verify HTTP initialization and all three tools through the Docker port published on Windows loopback.
- [x] Verify the ngrok HTTPS tunnel to Windows loopback port 8000. An unauthenticated request received HTTP 401. An authenticated protocol test initialized the session, discovered all three tools, created a game, submitted a move, and retrieved the updated state.
- [x] Verify a live model can play a reply through the remote MCP server. The Codex CLI used the authenticated ngrok endpoint to submit White's `e2e4`, read the position, choose and submit Black's `e7e5`, and retrieve `1. e4 e5` under the same game ID.
- [x] Connect a live external model through an MCP-compatible host, play a game, and confirm it stops submitting moves after the server reports game end. Claude Desktop on Windows (Microsoft Store install) connected over stdio using the README's Docker command. An illegal move was rejected and play continued. A second game, 1. f3 e5 2. g4 Qh4#, ended with `is_over: true`, `termination: "checkmate"`, `result: "0-1"`, and no legal moves, and Claude made no further moves. The Store install reads its config from `%LOCALAPPDATA%\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json`.
- [x] Add a `resign` tool so a game can end without checkmate. A resignation reports `termination: "resignation"`, the other side's win, and no legal moves, and later moves and resignations return `game_over`. All 18 tests passed in the runtime image with `chess/` mounted. In Claude Desktop, White resigned a new game before any moves. The response and a later `get_game` both showed `termination: "resignation"`, `result: "0-1"`, and no legal moves.

See [Play on the board in Claude Desktop](../docs/claude-desktop.md) for client setup and [Try the tools without the board](../docs/tools.md) for a reproducible tool sequence.

## Resume after reopening the container

Open the host `chess_server/` folder in VS Code and run **Dev Containers: Reopen in Container**. The configuration mounts the parent repository at `/workspaces/your-move-mcp` and opens its `chess_server/` subfolder. From the container terminal, `git rev-parse --show-toplevel` should return `/workspaces/your-move-mcp`.

- [x] Built the dev image and verified the configured mount in Docker. Git found the repository root from `chess/`, and all three game tests passed.
- [x] Added the root README with dev container setup and the test command. All three game tests passed using the VS Code dev container image.
- [x] Verify Codex sign-in from the reopened VS Code container. `codex login status` reported a ChatGPT login. This verified account sign-in. The external MCP model play test is pending.
- [x] Verify game-owned IDs with the dev container's Python. All 12 tests passed with `python -B -m unittest discover -v`, including the stdio tests for distinct IDs and game lookup. The Docker image installs the test dependencies into the container's Python environment.

Read this file, inspect the current code and Git status, run the relevant checks, and continue from the first unfinished item. Update the checklist with verified results and leave a short note if work is blocked.

The in-chat board, independently connected agents sharing a game, Stockfish analysis, model comparisons, and PGN retrieval are follow-up milestones.
