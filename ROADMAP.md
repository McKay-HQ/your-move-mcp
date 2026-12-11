# Chess Arena MCP Roadmap

## Project goal

Play chess against a model on a responsive board that stays in place between moves. Let other agents play through the same game tools. Use Stockfish to review moves and compare model behavior under repeatable conditions.

The root coordinates three areas. `chess/` owns game state, rules, and MCP, and serves the interactive board as an MCP App that the AI client renders in the chat. `web/` provides a Node dev container for board frontend work if the board needs a build step. `analysis/` is the planned home for Stockfish integration and evaluation. Each can evolve independently. Decide how to run or deploy them as the need arises.

## Milestone 1 — Play through an external MCP client

Follow the detailed implementation checklist in [chess/MILESTONE_1.md](chess/MILESTONE_1.md).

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
- [ ] Require sign-in for remote hosts with Auth0 as the OAuth authorization server, chosen over self-hosted Keycloak to avoid running an identity provider. The server is a resource server only.
  - [x] Verify Auth0 tokens (RS256 through the tenant's JWKS, issuer, audience equal to the MCP URL, expiry, required scopes), answer `401` with `resource_metadata` or `403` for a missing scope, and serve the protected resource metadata. Configured by `AUTH0_DOMAIN`, `MCP_RESOURCE_URL` and `REQUIRED_SCOPES`, and off without them. Tests cover valid, expired, wrong-audience, wrong-issuer and forged tokens, tokens in the query string, the `401` header, scopes and the metadata.
  - [ ] Set up the Auth0 tenant from the README checklist: the API, the Resource Parameter Compatibility Profile, registration, and callback URLs.
  - [ ] Sign in and play through claude.ai and ChatGPT over ngrok.
  - Not yet: tying games to signed-in users. That comes with player roles in Milestone 3.

## Milestone 3 — Support other agents and models

- [ ] Reorganize the server before adding to it. Rename `chess/` to `chess_server/`, because a folder or package named `chess` would hide python-chess's `chess` module (and `mcp` would hide the MCP SDK). Group its modules into packages, such as `game/`, `auth/` and `board/`, with tests alongside, keeping one class per file. Update the imports, the dev container, the Dockerfile and `docker build` commands, AGENTS.md, README, ROADMAP, `MILESTONE_1.md`, the board copy path, and the Claude Desktop config.

- [ ] Let independently connected clients join the same game through a shared backend. Preserve the tool names and structured game responses from Milestone 1.
- [ ] Track player roles and turns. Reject wrong-turn and stale submissions so two clients cannot accidentally advance the same position twice.
- [ ] Make the board optional on the server. Move the board resource, its URI and `show_board`'s UI link out of `mcp_server.py` into one board view that the server registers only when `ui/board.html` is present. Today the server reads `board.html` at startup and cannot start without it, even for clients that use only the tools.
- [ ] Record the players in PGN export. Fill the `White` and `Black` headers from the player roles, such as the user and the model, instead of `?`, so saved games show who played each side.
- [ ] Add model selection through a client-side provider interface. Demonstrate the same game tools with a second client or model. Add model-vs-model play after human-vs-model play is stable.

## Milestone 4 — Add Stockfish analysis

- [ ] Run Stockfish as a local executable and call it through the Python UCI integration. Keep analysis separate from game state.
- [ ] Return a recommended move, evaluation with explicit perspective, and a short continuation. Handle engine unavailability and terminal positions.
- [ ] Analyze a completed move or a saved position, starting with the Traxler Counterattack. Keep engine suggestions out of unassisted model games.

## Milestone 5 — Compare model behavior

- [ ] Build a suite of 8–10 positions, including the Traxler, positions from personal games, and stalemate.
- [ ] Hold position, prompts, available tools, and engine settings constant within each comparison. Track tool use, move legality, recovery from rejected moves, and move quality. Score explanation accuracy separately when the model receives engine output.
- [ ] Save the results, a reproducible command, and at least one observed failure with an explanation of how the evaluation caught it.

## Milestone 6 — Retrieve positions from saved games

- [ ] Import personal PGNs and index exact positions or opening sequences.
- [ ] Return matching games and move references through a read-only tool. Verify that a known position returns the expected game and that an unmatched position returns an empty result.
- [ ] Consider similar-position search after exact lookup is useful.

## Working with Codex

Keep this file at the repo root and keep detailed implementation checklists with the component they cover. When reopening a dev container scoped to `chess/`, use `chess/MILESTONE_1.md` to resume if the root is outside the mounted workspace. Mark milestones complete after verifying their acceptance checks. Keep setup commands in the README and credentials outside the repository.
