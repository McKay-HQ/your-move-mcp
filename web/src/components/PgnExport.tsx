import { useEffect, useRef, useState } from "react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { getPgn, reasonFor } from "../host";

/** Show a finished game's PGN with a copy button. Falls back to selecting the text if clipboard access is blocked. */
export function PgnExport({ app, gameId }: { app: App; gameId: string }) {
  const text = useRef<HTMLTextAreaElement>(null);
  const [pgn, setPgn] = useState<string | null>(null);
  const [status, setStatus] = useState("");

  useEffect(() => {
    let alive = true;
    getPgn(app, gameId)
      .then((loaded) => alive && setPgn(loaded))
      .catch((error) => alive && setStatus(`Could not load the PGN: ${reasonFor(error, "ask for it in the chat.")}`));
    return () => {
      alive = false;
    };
  }, [app, gameId]);

  async function copy(loaded: string) {
    try {
      await navigator.clipboard.writeText(loaded);
      setStatus("copied");
    } catch {
      text.current?.select();
      setStatus(document.execCommand("copy") ? "copied" : "selected: press Ctrl+C to copy");
    }
  }

  if (pgn === null) return <p className="status">{status}</p>;
  return (
    <div className="export">
      <textarea ref={text} value={pgn} readOnly />
      <div className="actions">
        <button onClick={() => copy(pgn)}>Copy PGN</button>
        <span>{status}</span>
      </div>
    </div>
  );
}
