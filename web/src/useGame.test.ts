// @vitest-environment jsdom
import { act, cleanup, renderHook } from "@testing-library/react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameState } from "./game/types";
import { useGame } from "./useGame";

const POLL = 2_000;
const LONGER_THAN_POLLING_LASTS = 200_000;

const start: GameState = {
  game_id: "g1", fen: "start", side_to_move: "white", legal_moves: ["e2e4"], history: [],
  is_over: false, termination: null, result: "*", player_side: "white",
};
const afterMyMove: GameState = { ...start, fen: "after e4", side_to_move: "black", history: ["e4"] };
const afterReply: GameState = { ...start, fen: "after e5", history: ["e4", "e5"] };

/** What a chat app was seen to pass on when the server refused a move: the text wrapped in its own, and no code. */
const WRAPPED = `{"detail":"Error code: INVALID_ARGUMENT; Error: RuntimeException: Error calling MCP tool: [TextContent(type='text', text='Cannot make a move after the game is over. Call get_game for the result, or start_game for a new game.', annotations=None, meta=None)]"}`;

/** Stands in for the chat app, which cannot run in a test. `server` is the game the chess server holds. */
class FakeHost {
  server: GameState = start;
  callServerTool = vi.fn(async ({ name }: { name: string }) => {
    if (name === "make_move") this.server = afterMyMove;
    return this.reply(this.server);
  });
  sendMessage = vi.fn(async (): Promise<{ isError?: boolean }> => ({}));

  /** Leave the next message unanswered, as while the player decides whether to allow it, until the result is called. */
  holdMessage() {
    let answer = (_result: { isError?: boolean }) => {};
    this.sendMessage.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    return (result: { isError?: boolean }) => answer(result);
  }

  reply(structuredContent: object) {
    return { content: [], structuredContent: { ...structuredContent } } as object;
  }

  refusal(code: string, message: string) {
    return { ...this.failure(`${message} Call get_game.`), structuredContent: { error: { code, message } } };
  }

  failure(text: string) {
    return { isError: true, content: [{ type: "text", text }] };
  }
}

describe("useGame", () => {
  let host: FakeHost;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.spyOn(console, "error").mockImplementation(() => {});
    host = new FakeHost();
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  function showBoard() {
    const { result } = renderHook(() => useGame(host as unknown as App));
    act(() => result.current.receive(start));
    return result;
  }

  const wait = (ms: number) => act(async () => void (await vi.advanceTimersByTimeAsync(ms)));

  it("shows the model's reply while polling", async () => {
    const board = showBoard();
    await act(() => board.current.play("e2e4"));
    host.server = afterReply;
    await wait(POLL);
    expect(board.current.game?.history).toEqual(["e4", "e5"]);
  });

  it.each([
    ["a move", afterMyMove, "I played e4."],
    ["a move that ends the game", { ...afterMyMove, history: ["Qxf7#"], is_over: true, termination: "checkmate", result: "1-0" },
      "I played Qxf7#. The game is over."],
  ])("sends %s to the model as soon as it is played", async (_name, played, text) => {
    const board = showBoard();
    host.callServerTool.mockResolvedValueOnce(host.reply(played));
    await act(() => board.current.play("e2e4"));
    expect(host.sendMessage).toHaveBeenCalledTimes(1);
    expect(host.sendMessage).toHaveBeenCalledWith({ role: "user", content: [{ type: "text", text }] });
    expect(board.current.sendStatus).toBeNull();
  });

  it("shows the model's reply when the player allows the message after polling stopped", async () => {
    const board = showBoard();
    const answer = host.holdMessage();
    await act(() => board.current.play("e2e4"));
    await wait(LONGER_THAN_POLLING_LASTS);
    expect(board.current.stalled).toBe(true);
    expect(board.current.sendStatus).toBe("sending");

    await act(async () => answer({}));
    expect(board.current.stalled).toBe(false);
    host.server = afterReply;
    await wait(POLL);
    expect(board.current.game?.history).toEqual(["e4", "e5"]);
  });

  it("gives the model the full wait when the message is allowed just before polling stops", async () => {
    const board = showBoard();
    const answer = host.holdMessage();
    await act(() => board.current.play("e2e4"));
    await wait(170_000);
    await act(async () => answer({}));
    await wait(60_000);
    host.server = afterReply;
    await wait(POLL);
    expect(board.current.game?.history).toEqual(["e4", "e5"]);
  });

  it("checks again on request, on the player's own turn too", async () => {
    const board = showBoard();
    await wait(LONGER_THAN_POLLING_LASTS);
    expect(board.current.stalled).toBe(true);
    host.server = { ...start, is_over: true, termination: "resignation", result: "0-1" };
    act(() => board.current.resume());
    await wait(POLL);
    expect(board.current.game?.is_over).toBe(true);
  });

  it("reports a game the server no longer has, and stops polling", async () => {
    const board = showBoard();
    host.callServerTool.mockImplementation(async () =>
      host.refusal("unknown_game", "No game with ID 'g1'."));
    await wait(POLL);
    expect(board.current.notice).toBe("No game with ID 'g1'.");
    expect(board.current.stalled).toBe(true);
    const calls = host.callServerTool.mock.calls.length;
    await wait(POLL * 5);
    expect(host.callServerTool).toHaveBeenCalledTimes(calls);
  });

  it("clears a connection error once polling works again", async () => {
    const board = showBoard();
    host.callServerTool.mockRejectedValueOnce(new Error("Connection lost"));
    await wait(POLL);
    expect(board.current.notice).toBe("Could not check the game. Trying again…");
    await wait(POLL);
    expect(board.current.notice).toBeNull();
  });

  it("keeps polling after an error that may pass", async () => {
    const board = showBoard();
    host.callServerTool.mockResolvedValueOnce(host.refusal("storage_unavailable", "Database unavailable."));
    await wait(POLL);
    expect(board.current.notice).toBe("Database unavailable.");
    expect(board.current.stalled).toBe(false);
    await wait(POLL);
    expect(board.current.notice).toBeNull();
  });

  it("keeps the reason a move was rejected while polling", async () => {
    const board = showBoard();
    host.callServerTool.mockResolvedValueOnce(
      host.refusal("invalid_move", "Illegal move."));
    await act(() => board.current.play("e2e5"));
    await wait(POLL * 3);
    expect(board.current.notice).toBe("Illegal move.");
    expect(host.sendMessage).not.toHaveBeenCalled();
  });

  it("tells the server which position the move was chosen from, and shows the new one if it is out of date", async () => {
    const board = showBoard();
    host.server = afterReply;
    host.callServerTool.mockResolvedValueOnce(host.refusal("stale_game", "The game has changed."));
    await act(() => board.current.play("e2e4"));
    expect(host.callServerTool).toHaveBeenCalledWith({
      name: "make_move", arguments: { game_id: "g1", uci: "e2e4", moves_seen: 0 },
    });
    expect(board.current.game?.history).toEqual(["e4", "e5"]);
    expect(board.current.notice).toBe("The game has changed.");
    expect(host.sendMessage).not.toHaveBeenCalled();
  });

  describe("when the reply to a move arrives late", () => {
    const afterResigning: GameState = { ...afterMyMove, is_over: true, termination: "resignation", result: "0-1" };

    /** Play a move whose reply is held back while the board receives another state, then deliver the reply. */
    async function replyAfter(shown: GameState, reply: (host: FakeHost) => object) {
      const board = showBoard();
      let deliver = () => {};
      host.callServerTool.mockImplementationOnce(() => new Promise((resolve) => (deliver = () => resolve(reply(host)))));
      act(() => void board.current.play("e2e4"));
      host.server = shown;
      if (shown.game_id === start.game_id) await wait(POLL);
      else act(() => board.current.receive(shown));
      await act(async () => deliver());
      return board;
    }

    const accepted = (host: FakeHost) => host.reply(afterMyMove);
    const refused = (host: FakeHost) => host.refusal("stale_game", "The game has changed.");

    it.each([
      ["keeps a newer position", afterReply, accepted],
      ["keeps a game that has ended", afterResigning, accepted],
      ["keeps a newer position when the move was refused", afterReply, refused],
      ["keeps another game shown since", { ...start, game_id: "g2" }, accepted],
      ["keeps another game shown since when the move was refused", { ...start, game_id: "g2" }, refused],
    ])("%s", async (_name, shown, reply) => {
      const board = await replyAfter(shown, reply);
      expect(board.current.game).toEqual(shown);
      expect(host.sendMessage).not.toHaveBeenCalled();
      expect(board.current.pending).toBe(false);
    });
  });

  describe("when the chat app hides the server's reason", () => {
    const resigned: GameState = { ...start, is_over: true, termination: "resignation", result: "0-1" };

    it.each([
      ["throws", () => Promise.reject(new Error(WRAPPED))],
      ["returns only text", async () => host.failure(WRAPPED)],
    ])("shows its own message and the finished game when the app %s", async (_name, fail) => {
      const board = showBoard();
      host.server = resigned;
      host.callServerTool.mockImplementationOnce(fail);
      await act(() => board.current.play("e2e4"));
      expect(board.current.notice).toBe("Your move was not played. The board now shows the latest position.");
      expect(board.current.game?.is_over).toBe(true);
      expect(console.error).toHaveBeenCalled();
      expect(host.sendMessage).not.toHaveBeenCalled();
    });

    it("does not say the move was refused when the game has moved on", async () => {
      const board = showBoard();
      host.server = afterMyMove;
      host.callServerTool.mockRejectedValueOnce(new Error("Timed out"));
      await act(() => board.current.play("e2e4"));
      expect(board.current.notice).toBe("The game has changed. The board now shows the latest position.");
      expect(board.current.game?.history).toEqual(["e4"]);
    });

    it("says the move is unconfirmed when the position cannot be read either", async () => {
      const board = showBoard();
      host.callServerTool.mockRejectedValueOnce(new Error(WRAPPED)).mockRejectedValueOnce(new Error(WRAPPED));
      await act(() => board.current.play("e2e4"));
      expect(board.current.notice).toBe("Could not confirm your move.");
    });

    it("says the game may have expired once polling gives up", async () => {
      const board = showBoard();
      host.callServerTool.mockImplementation(() => Promise.reject(new Error(WRAPPED)));
      await wait(LONGER_THAN_POLLING_LASTS);
      expect(board.current.stalled).toBe(true);
      expect(board.current.notice).toContain("It may have expired.");
    });
  });

  it("offers to send again when the host refuses the message, and sends once for two clicks", async () => {
    const board = showBoard();
    host.sendMessage.mockResolvedValueOnce({ isError: true });
    await act(() => board.current.play("e2e4"));
    expect(board.current.sendStatus).toBe("refused");

    const answer = host.holdMessage();
    act(() => void board.current.sendAgain());
    act(() => void board.current.sendAgain());
    await act(async () => answer({}));
    expect(host.sendMessage).toHaveBeenCalledTimes(2);
    expect(board.current.sendStatus).toBeNull();
  });

  it("sends the next move while an earlier message is unanswered, and ignores its late refusal", async () => {
    const board = showBoard();
    const answerFirst = host.holdMessage();
    await act(() => board.current.play("e2e4"));
    host.server = afterReply;
    await wait(POLL);
    expect(board.current.sendStatus).toBeNull();

    const afterSecondMove: GameState = { ...afterMyMove, fen: "after Nf3", history: ["e4", "e5", "Nf3"] };
    host.callServerTool.mockResolvedValueOnce(host.reply(afterSecondMove));
    const answerSecond = host.holdMessage();
    await act(() => board.current.play("g1f3"));
    expect(host.sendMessage).toHaveBeenCalledTimes(2);
    await act(async () => answerFirst({ isError: true }));
    expect(board.current.sendStatus).toBe("sending");
    await act(async () => answerSecond({}));
    expect(board.current.sendStatus).toBeNull();
  });
});
