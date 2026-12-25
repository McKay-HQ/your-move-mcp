/** Response shapes returned by the chess server's MCP tools. */

export type Side = "white" | "black";

export interface GameError {
  code: string;
  message?: string;
}

export interface GameState {
  game_id: string;
  fen: string;
  side_to_move: Side;
  legal_moves: string[];
  history: string[];
  /**
   * The pieces each side has captured, as FEN letters: uppercase is White, lowercase is Black. Like material, missing
   * from states that an old chat saved before the server sent it.
   */
  captured?: Record<Side, string[]>;
  /** White's lead in points, negative when Black leads. */
  material?: number;
  is_over: boolean;
  termination: string | null;
  result: string;
  error?: GameError;
  /** Set only by show_board: the color the user plays. */
  player_side?: Side;
}

/** An unknown game ID returns only the ID and an error. */
export type ToolResponse = GameState | { game_id: string; error: GameError };

/** What get_pgn returns: the finished or ongoing game as PGN, or an error for an unknown game ID. */
export type PgnResponse = { game_id: string; pgn: string } | { game_id: string; error: GameError };

export function isGameState(response: ToolResponse): response is GameState {
  return "fen" in response;
}

export function otherSide(side: Side): Side {
  return side === "white" ? "black" : "white";
}
