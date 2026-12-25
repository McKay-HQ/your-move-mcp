import { useState } from "react";

export type DisplayMode = "inline" | "fullscreen" | "pip";

const MODE_LABELS: Record<DisplayMode, string> = { pip: "Keep board in view", fullscreen: "Focus mode", inline: "Back to chat" };

interface ControlsProps {
  /** Display modes the host offers, and the current one, from the host context. */
  available: DisplayMode[];
  mode: DisplayMode;
  onFlip: () => void;
  onRequestMode: (mode: DisplayMode) => Promise<void>;
}

/** Flip the board, and switch among the display modes the host offers. */
export function Controls({ available, mode, onFlip, onRequestMode }: ControlsProps) {
  const [failure, setFailure] = useState("");

  async function request(next: DisplayMode) {
    setFailure("");
    try {
      await onRequestMode(next);
    } catch {
      setFailure(`The host did not switch to ${MODE_LABELS[next].toLowerCase()}.`);
    }
  }

  return (
    <div className="actions">
      <button onClick={onFlip}>Flip board</button>
      {available
        .filter((next) => next !== mode)
        .map((next) => (
          <button key={next} onClick={() => request(next)}>
            {MODE_LABELS[next]}
          </button>
        ))}
      <span>{failure}</span>
    </div>
  );
}
