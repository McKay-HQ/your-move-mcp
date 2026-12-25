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
 * Tell the model about the player's move, or throw if the host refuses the message. The player sees it in the chat after
 * every move, so it holds only the move: show_board's description tells the model what to do next. Hosts gate this
 * differently: Claude Desktop places it in the input box, and claude.ai asks the user to approve it and may fail or
 * deliver it late.
 */
export async function handTurnToModel(app: App, state: GameState): Promise<void> {
  const played = `I played ${state.history[state.history.length - 1]}.`;
  const text = state.is_over ? `${played} The game is over.` : played;
  const result = await app.sendMessage({ role: "user", content: [{ type: "text", text }] });
  if (result.isError) throw new Error("The host refused the message.");
}

/** Return a failure's message for the player, without the "Error:" prefix. */
export function reasonFor(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
