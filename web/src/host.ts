import type { App } from "@modelcontextprotocol/ext-apps";
import type { GameError, GameState, PgnResponse } from "./game/types";

type ToolResult = Awaited<ReturnType<App["callServerTool"]>>;

/** An error the chess server explained. Its message is written for the player. */
export class ToolError extends Error {
  constructor(message: string, readonly code: string) {
    super(message);
  }
}

/** Call a chess server tool through the host and return its structured response, or throw if it failed. */
export async function callGameTool<T = GameState>(app: App, name: string, args: Record<string, unknown>): Promise<T> {
  return readResponse<T>(await app.callServerTool({ name, arguments: args }));
}

/** Return a game as PGN, or throw if the server does not have it. */
export async function getPgn(app: App, gameId: string): Promise<string> {
  return (await callGameTool<PgnResponse>(app, "get_pgn", { game_id: gameId })).pgn;
}

/**
 * Return a tool result's structured response. Throw a ToolError if the server explained the failure, or a plain Error if
 * the host passed on only text, which it may have wrapped in its own.
 */
export function readResponse<T = GameState>(result: ToolResult): T {
  // Old chats may hold results from when the server sent an error without marking the call as failed.
  const { error } = (result.structuredContent ?? {}) as { error?: GameError };
  if (error?.message) throw new ToolError(error.message, error.code);
  if (result.isError || !result.structuredContent) {
    const text = result.content?.map((part) => (part.type === "text" ? part.text : "")).join(" ").trim();
    throw new Error(text || "The chess server returned no game.");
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

/** Whether the server no longer has the game, so asking again cannot help. */
export function isUnknownGame(error: unknown): boolean {
  return error instanceof ToolError && error.code === "unknown_game";
}

/** Return the server's message for the player, or the fallback for any other failure, whose details go to the console. */
export function reasonFor(error: unknown, fallback: string): string {
  if (error instanceof ToolError) return error.message;
  console.error(error);
  return fallback;
}
