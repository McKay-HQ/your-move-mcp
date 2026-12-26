// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PgnExport } from "./PgnExport";

describe("PgnExport", () => {
  afterEach(cleanup);

  function show(structuredContent: object, isError = false) {
    const callServerTool = vi.fn(async () => ({ content: [], structuredContent, isError }));
    render(<PgnExport app={{ callServerTool } as unknown as App} gameId="g1" />);
    return callServerTool;
  }

  it("loads the game's PGN and offers to copy it", async () => {
    const callServerTool = show({ game_id: "g1", pgn: "1. e4 e5 *" });
    expect(await screen.findByDisplayValue("1. e4 e5 *")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Copy PGN" })).toBeTruthy();
    expect(callServerTool).toHaveBeenCalledWith({ name: "get_pgn", arguments: { game_id: "g1" } });
  });

  it("shows why the PGN could not be loaded", async () => {
    show({ error: { code: "unknown_game", message: "No game with ID 'g1'." } }, true);
    expect(await screen.findByText("Could not load the PGN: No game with ID 'g1'.")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
