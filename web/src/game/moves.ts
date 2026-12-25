import type { GameState, Side } from "./types";

/** Legal UCI moves that start on a square. */
export function movesFrom(legalMoves: string[], from: string): string[] {
  return legalMoves.filter((move) => move.startsWith(from));
}

/** Legal UCI moves from one square to another. More than one means a promotion choice. */
export function movesBetween(legalMoves: string[], from: string, to: string): string[] {
  return movesFrom(legalMoves, from).filter((move) => move.slice(2, 4) === to);
}

/** Whether a side has played a move since the game started, from either color and any starting position. */
export function hasPlayerMoved(game: GameState, side: Side): boolean {
  return game.history.length > 1 || (game.history.length === 1 && game.side_to_move !== side);
}

export interface MovePair {
  number: number;
  white: string;
  black?: string;
}

/**
 * Group a SAN history into numbered White and Black pairs. The current FEN gives the move number and side
 * to move, so a game started from a set position, even with Black to move, keeps its numbering.
 */
export function numberedMoves(history: string[], fen: string): MovePair[] {
  const [, turn, , , , fullmove] = fen.split(" ");
  const ply = (Number(fullmove) - 1) * 2 + (turn === "b" ? 1 : 0);
  const pairs: MovePair[] = [];
  history.forEach((move, i) => {
    const at = ply - history.length + i;
    const number = Math.floor(at / 2) + 1;
    if (at % 2 === 1 && pairs.length) pairs[pairs.length - 1].black = move;
    else if (at % 2 === 1) pairs.push({ number, white: "…", black: move });
    else pairs.push({ number, white: move });
  });
  return pairs;
}
