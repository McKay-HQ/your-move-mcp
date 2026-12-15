import { useEffect, useState } from "react";
import { FILES, parsePlacement, squareName } from "../game/fen";
import { movesBetween, movesFrom } from "../game/moves";
import type { Side } from "../game/types";
import { PromotionPicker } from "./PromotionPicker";
import { Square } from "./Square";

interface BoardProps {
  fen: string;
  legalMoves: string[];
  bottomSide: Side;
  /** The side the player moves; its pieces are selectable when interactive. */
  playerSide: Side;
  interactive: boolean;
  onMove: (uci: string) => void;
}

const INDICES = [0, 1, 2, 3, 4, 5, 6, 7];

/** Click a piece, then a highlighted square, to move. */
export function Board({ fen, legalMoves, bottomSide, playerSide, interactive, onMove }: BoardProps) {
  const [selected, setSelected] = useState<string | null>(null);
  const [promotion, setPromotion] = useState<string[] | null>(null);

  // Start over when the position changes or the board stops accepting moves, such as after a resignation.
  useEffect(() => {
    setSelected(null);
    setPromotion(null);
  }, [fen, interactive]);

  const grid = parsePlacement(fen);
  const order = bottomSide === "white" ? INDICES : [...INDICES].reverse();
  const targets = new Set(selected ? movesFrom(legalMoves, selected).map((move) => move.slice(2, 4)) : []);

  function select(square: string) {
    if (!interactive) return;
    const moves = selected ? movesBetween(legalMoves, selected, square) : [];
    if (moves.length > 1) return setPromotion(moves);
    if (moves.length === 1) {
      setSelected(null);
      return onMove(moves[0]);
    }
    setPromotion(null);
    setSelected(movesFrom(legalMoves, square).length > 0 ? square : null);
  }

  function promote(uci: string) {
    setPromotion(null);
    setSelected(null);
    onMove(uci);
  }

  return (
    <>
      <div className="board-frame">
        <div className="ranks">
          {order.map((row) => <span key={row}>{8 - row}</span>)}
        </div>
        <div className="board">
          {order.flatMap((row) =>
            order.map((col, displayCol) => {
              const name = squareName(row, col);
              return (
                <Square
                  key={name}
                  name={name}
                  piece={grid[row][col]}
                  dark={(row + col) % 2 === 1}
                  selected={name === selected}
                  target={targets.has(name)}
                  mirrored={displayCol >= 4}
                  onClick={() => select(name)}
                />
              );
            }),
          )}
        </div>
        <span />
        <div className="files">
          {order.map((col) => <span key={col}>{FILES[col]}</span>)}
        </div>
      </div>
      {promotion && <PromotionPicker moves={promotion} side={playerSide} onPick={promote} />}
    </>
  );
}
