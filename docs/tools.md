# Try the tools without the board

These steps call the MCP tools directly, as any MCP client can. They need a connected host, such as Claude Desktop from [Play on the board in Claude Desktop](claude-desktop.md). The automated tests cover the same behavior.

1. List the tools and confirm that `start_game`, `get_game`, `make_move`, `resign`, `get_pgn`, and `show_board` appear.
2. Call `start_game` with `{}`. Save the returned `game_id` and use it in all subsequent calls. The initial `result` is `*`.
3. Call `make_move` with the `game_id` and `uci` set to `e2e4`. Call `get_game` with the same ID and confirm that the history contains `e4` and Black is to move.
4. Deliberately submit the illegal move `e7e4`. Expect a failed call (`isError: true`) with `error.code` set to `invalid_move`. Call `get_game` and check that the FEN and history have not changed.
5. Retry with `f7f6`, then play `d2d4`, `g7g5`, and `d1h5` in order. The final response has `is_over: true`, `termination: "checkmate"`, and `result: "1-0"`.
6. Start another game and call `resign` with its `game_id` and `side` set to `white`. Expect `termination: "resignation"`, `result: "0-1"`, and no legal moves.
7. Call `get_pgn` with the same `game_id`. Expect PGN text with `[Result "0-1"]`, `[Termination "normal"]`, and a closing `{ resignation }` comment, ready to paste into an analysis tool.
8. Call `start_game` with `fen` set to `rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1`. Expect Black to move, an empty history, `initial_fen` equal to that FEN, and `custom_start: true`. A standard game reports the standard `initial_fen` and `custom_start: false`. `history` always lists the moves played since `initial_fen`. After `e7e5`, `get_pgn` includes `[SetUp "1"]` and the starting `[FEN ...]` and ends with `1... e5 *`. A malformed or illegal FEN fails with `error.code` `invalid_fen` and starts no game.

A failed call has `isError: true`. Its text says what went wrong and, where it helps, what to do next. Its structured content holds only `error`, with a `code` and a `message`:

| Code | Meaning |
| --- | --- |
| `invalid_fen` | The FEN is malformed or describes an illegal position |
| `invalid_move` | The move is malformed or illegal in the current position |
| `invalid_side` | The side is neither `white` nor `black` |
| `game_over` | The game has already ended |
| `stale_game` | The game changed since the client last saw it |
| `unknown_game` | No game has this ID |
| `too_many_games` | Too many games were started in the last minute |
| `storage_unavailable` | The game database cannot be reached |
| `internal_error` | An unexpected error, recorded in the server log |

Arguments of the wrong type also fail with `isError: true`, but without a code, because the MCP SDK rejects them first.

To play a game through the tools alone, ask a model in the host to start a game, play Black, and wait for you to supply White's moves. Have the model read the latest state and submit each of its moves through `make_move`, using one `game_id` until `is_over` is true.
