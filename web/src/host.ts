import type { App } from "@modelcontextprotocol/ext-apps";
import type { GameState, PgnResponse, ToolResponse } from "./game/types";

type ToolResult = Awaited<ReturnType<App["callServerTool"]>>;

/** Call a chess server tool through the host and return its structured response. */
export async function callGameTool<T = ToolResponse>(app: App, name: string, args: Record<string, unknown>): Promise<T> {
  return readResponse<T>(await app.callServerTool({ name, arguments: args }));
}

/** Return a game as PGN, or throw if the server does not have it. */
export async function getPgn(app: App, gameId: string): Promise<string> {
  const response = await callGameTool<PgnResponse>(app, "get_pgn", { game_id: gameId });
  if ("error" in response) throw new Error(response.error.message ?? response.error.code);
  return response.pgn;
}

/** Return a tool result's structured response, or throw the reason the tool failed, which hosts report in the result. */
export function readResponse<T = ToolResponse>(result: ToolResult): T {
  if (result.isError || !result.structuredContent) {
    const reason = result.content?.map((part) => (part.type === "text" ? part.text : "")).join(" ").trim();
    throw new Error(reason || "The chess server returned no game.");
  }
  return result.structuredContent as unknown as T;
}

/**
 * Post a chat message so the model takes its turn, or throw if the host refuses it. Hosts gate this differently:
 * Claude Desktop places it in the input box, and claude.ai asks the user to approve it and may fail or deliver it late.
 */
export async function handTurnToModel(app: App, state: GameState, uci: string): Promise<void> {
  const played = `I played ${state.history[state.history.length - 1]} (${uci}) on the board in game ${state.game_id}.`;
  const request = state.is_over
    ? `${played} The game is over.`
    : `${played} Your move: call get_game for the current position, choose one of its legal_moves, and submit it with make_move. Keep your reply to one short sentence; the board shows the position.`;
  const result = await app.sendMessage({ role: "user", content: [{ type: "text", text: request }] });
  if (result.isError) throw new Error("The host refused the message.");
}

/** Return a failure's message for the player, without the "Error:" prefix. */
export function reasonFor(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
