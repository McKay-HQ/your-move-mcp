import { useEffect, useRef } from "react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { hasPlayerMoved } from "./game/moves";
import { isGameState, type ToolResponse } from "./game/types";
import { callGameTool } from "./host";

/**
 * Open the board in focus mode once, when the player has yet to move. A chat may reload an old board with the
 * position it first showed, so ask the server for the current one before taking over the screen.
 */
export function useOpenInFocus(app: App | null, shown: ToolResponse | null, canFocus: boolean, focus: () => Promise<void>) {
  const asked = useRef(false);

  useEffect(() => {
    if (!app || !shown || !canFocus || asked.current) return;
    asked.current = true;
    void openIfNew(app, shown, focus);
  }, [app, shown, canFocus, focus]);
}

async function openIfNew(app: App, shown: ToolResponse, focus: () => Promise<void>): Promise<void> {
  if (!isGameState(shown) || !shown.player_side || shown.is_over || hasPlayerMoved(shown, shown.player_side)) return;
  try {
    const current = await callGameTool(app, "get_game", { game_id: shown.game_id });
    if (isGameState(current) && !current.is_over && !hasPlayerMoved(current, shown.player_side)) await focus();
  } catch {
    // The board works in the chat too, and the player can still choose focus mode.
  }
}
