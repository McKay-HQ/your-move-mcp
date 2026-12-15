import { isGameState, type GameState, type ToolResponse } from "./types";

/**
 * Whether a polled state moves the shown game forward. Late or overlapping responses can
 * carry an older position, so only accept a state for the same game that has more moves
 * or newly ended.
 */
export function isNewerState(latest: GameState, current: GameState | null): boolean {
  if (!current || latest.game_id !== current.game_id) return false;
  return latest.history.length > current.history.length || (latest.is_over && !current.is_over);
}

/**
 * Whether a reply to a move arrived too late to show: it is for another game, or the board already
 * shows a later state of this one, because it has more moves or has ended.
 */
export function isOutdated(reply: ToolResponse, shown: GameState | null): boolean {
  if (!shown) return false;
  if (reply.game_id !== shown.game_id) return true;
  return isGameState(reply) && (reply.history.length < shown.history.length || (shown.is_over && !reply.is_over));
}
