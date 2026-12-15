// @vitest-environment jsdom
import type { ComponentProps } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Board } from "./Board";

const onMove = vi.fn();
const opening: ComponentProps<typeof Board> = {
  fen: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  legalMoves: ["e2e3", "e2e4", "g1f3"],
  bottomSide: "white",
  playerSide: "white",
  interactive: true,
  onMove,
};
const promotion = {
  ...opening,
  fen: "4k3/1P6/8/8/8/8/8/4K3 w - - 0 1",
  legalMoves: ["b7b8b", "b7b8n", "b7b8q", "b7b8r"],
};

describe("Board", () => {
  afterEach(() => {
    cleanup();
    onMove.mockClear();
  });

  const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

  it("plays a move by choosing a piece and then one of its possible moves", () => {
    render(<Board {...opening} />);
    expect(screen.getByRole("button", { name: "e7, black pawn" })).toBeTruthy();
    click("e2, white pawn");
    expect(screen.getByRole("button", { name: "e2, white pawn", pressed: true })).toBeTruthy();
    click("e4, empty, possible move");
    expect(onMove).toHaveBeenCalledExactlyOnceWith("e2e4");
  });

  it("asks which piece to promote to", () => {
    render(<Board {...promotion} />);
    click("b7, white pawn");
    click("b8, empty, possible move");
    expect(onMove).not.toHaveBeenCalled();
    click("Promote to knight");
    expect(onMove).toHaveBeenCalledExactlyOnceWith("b7b8n");
  });

  it("clears the selection and promotion choice when the game ends in the same position", () => {
    const { rerender } = render(<Board {...promotion} />);
    click("b7, white pawn");
    click("b8, empty, possible move");
    rerender(<Board {...promotion} interactive={false} legalMoves={[]} />);
    expect(screen.queryByRole("button", { name: /Promote/ })).toBeNull();
    expect(screen.queryByRole("button", { pressed: true })).toBeNull();
  });

  it("ignores clicks when it is not the player's turn", () => {
    render(<Board {...opening} interactive={false} />);
    click("e2, white pawn");
    expect(screen.queryByRole("button", { pressed: true })).toBeNull();
  });
});
