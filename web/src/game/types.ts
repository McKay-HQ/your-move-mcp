/** Response shapes returned by the chess server's MCP tools. */

export type Side = "white" | "black";

/** Why a tool call failed, sent with the failed result. */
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
  /** Set only by show_board: the color the user plays. */
  player_side?: Side;
}

/** What get_pgn returns: the finished or ongoing game as PGN. */
export interface PgnResponse {
  game_id: string;
  pgn: string;
}

export function otherSide(side: Side): Side {
  return side === "white" ? "black" : "white";
}
