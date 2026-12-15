import { pieceType } from "../game/fen";
import type { Side } from "../game/types";
import { Piece } from "./Piece";

interface PromotionPickerProps {
  /** The four promotion moves to the same square, such as b7a8q. */
  moves: string[];
  side: Side;
  onPick: (uci: string) => void;
}

const ORDER = "qrbn";

export function PromotionPicker({ moves, side, onPick }: PromotionPickerProps) {
  const sorted = [...moves].sort((a, b) => ORDER.indexOf(a[4]) - ORDER.indexOf(b[4]));
  return (
    <div className="promotion">
      Promote to:
      {sorted.map((move) => (
        <button key={move} onClick={() => onPick(move)} aria-label={`Promote to ${pieceType(move[4])}`}>
          <Piece piece={side === "white" ? move[4].toUpperCase() : move[4]} />
        </button>
      ))}
    </div>
  );
}
