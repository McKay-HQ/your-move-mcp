// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { MaterialRow } from "./MaterialRow";

describe("MaterialRow", () => {
  afterEach(cleanup);

  it.each([
    [["q", "p", "p"], 2, "Captured: queen, pawn, pawn. Material: +2"],
    [["R"], -4, "Captured: rook. Material: −4"],
    [[], 0, "Captured: nothing. Material: 0"],
  ])("shows captures %j with a lead of %i", (captured, lead, label) => {
    const { container } = render(<MaterialRow captured={captured} lead={lead} />);
    expect(screen.getByRole("img", { name: label })).toBeTruthy();
    expect(container.querySelectorAll(".piece")).toHaveLength(captured.length);
  });
});
