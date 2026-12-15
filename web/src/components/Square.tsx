import { pieceName } from "../game/fen";
import { Piece } from "./Piece";

interface SquareProps {
  /** Square name, such as e4. */
  name: string;
  piece: string | null;
  dark: boolean;
  selected: boolean;
  target: boolean;
  /** Knights on the right half face right, so each faces away from its king at the start. */
  mirrored: boolean;
  onClick: () => void;
}

export function Square({ name, piece, dark, selected, target, mirrored, onClick }: SquareProps) {
  const classes = ["square", dark ? "dark" : "light", selected && "selected", target && "target"].filter(Boolean).join(" ");
  const label = [name, piece ? pieceName(piece) : "empty", target && "possible move"].filter(Boolean).join(", ");
  return (
    <button type="button" className={classes} aria-label={label} aria-pressed={selected} onClick={onClick}>
      {piece && <Piece piece={piece} mirrored={mirrored && piece.toLowerCase() === "n"} />}
    </button>
  );
}
