// @vitest-environment jsdom
import { act, cleanup, renderHook } from "@testing-library/react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameState } from "./game/types";
import { useOpenInFocus } from "./useOpenInFocus";

const start: GameState = {
  game_id: "g1", fen: "start", side_to_move: "white", legal_moves: ["e2e4"], history: [],
  is_over: false, termination: null, result: "*", player_side: "white",
};
const afterWhite: GameState = { ...start, side_to_move: "black", history: ["e4"] };

describe("useOpenInFocus", () => {
  afterEach(cleanup);

  /** Load a board that first showed one state, while the server holds another. */
  async function load(shown: GameState, server: GameState = shown, canFocus = true) {
    const app = { callServerTool: vi.fn(async () => ({ content: [], structuredContent: server })) } as unknown as App;
    const focus = vi.fn(async () => {});
    const board = renderHook((props) => useOpenInFocus(app, props.shown, props.canFocus, focus), {
      initialProps: { shown, canFocus },
    });
    await act(async () => {});
    return { focus, update: (props: { shown: GameState; canFocus: boolean }) => act(async () => board.rerender(props)) };
  }

  it.each([
    ["a new game", start],
    ["a game the model opened as White", { ...afterWhite, player_side: "black" as const }],
  ])("opens %s in focus mode", async (_name, shown) => {
    expect((await load(shown)).focus).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["the player has moved", afterWhite, afterWhite],
    ["an old board reloads after the player moved", start, afterWhite],
    ["an old board reloads after the game ended", start, { ...start, is_over: true }],
  ])("stays in the chat when %s", async (_name, shown, server) => {
    expect((await load(shown, server)).focus).not.toHaveBeenCalled();
  });

  it("waits until the chat app offers focus mode, and asks only once", async () => {
    const { focus, update } = await load(start, start, false);
    expect(focus).not.toHaveBeenCalled();
    await update({ shown: start, canFocus: true });
    expect(focus).toHaveBeenCalledTimes(1);
    await update({ shown: start, canFocus: false });
    await update({ shown: { ...start }, canFocus: true });
    expect(focus).toHaveBeenCalledTimes(1);
  });

  it("carries on in the chat when the chat app refuses", async () => {
    const { focus, update } = await load(start, start, false);
    focus.mockRejectedValueOnce(new Error("Not allowed"));
    await update({ shown: start, canFocus: true });
    expect(focus).toHaveBeenCalledTimes(1);
  });
});
