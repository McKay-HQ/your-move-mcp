import { pieceType } from "../game/fen";
import { Piece } from "./Piece";

interface MaterialRowProps {
  /** The pieces this side has captured, as FEN letters. */
  captured: string[];
  /** This side's lead in points, negative when it is behind. */
  lead: number;
}

/** The pieces one side has captured, and how far ahead or behind it is. */
export function MaterialRow({ captured, lead }: MaterialRowProps) {
  const score = lead > 0 ? `+${lead}` : lead < 0 ? `−${-lead}` : "0";
  const label = `Captured: ${captured.map(pieceType).join(", ") || "nothing"}. Material: ${score}`;
  return (
    <div className="material" role="img" aria-label={label}>
      {captured.map((piece, index) => <Piece key={index} piece={piece} />)}
      <span className="lead">{score}</span>
    </div>
  );
}
