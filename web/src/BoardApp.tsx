import { useCallback, useEffect, useState } from "react";
import { applyDocumentTheme, type McpUiHostContext } from "@modelcontextprotocol/ext-apps";
import { useApp } from "@modelcontextprotocol/ext-apps/react";
import { Board } from "./components/Board";
import { Controls, type DisplayMode } from "./components/Controls";
import { MaterialRow } from "./components/MaterialRow";
import { MoveList } from "./components/MoveList";
import { PgnExport } from "./components/PgnExport";
import { otherSide, type GameState, type Side, type ToolResponse } from "./game/types";
import { readResponse, reasonFor } from "./host";
import { useGame } from "./useGame";

export function BoardApp() {
  const [shown, setShown] = useState<ToolResponse | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [hostContext, setHostContext] = useState<McpUiHostContext>({});
  const { app, isConnected, error } = useApp({
    appInfo: { name: "your-move-board", version: "0.1.0" },
    capabilities: {},
    onAppCreated: (created) => {
      created.ontoolresult = (result) => {
        try {
          setShown(readResponse(result));
        } catch (error) {
          setFailure(reasonFor(error));
        }
      };
      created.onhostcontextchanged = (changes) => setHostContext((current) => ({ ...current, ...changes }));
    },
  });
  const {
    game, playerSide, notice, stalled, pending, opponentsTurn, pgn,
    receive, resume, play, canSend, sending, sendToModel,
  } = useGame(app);
  const [bottomSide, setBottomSide] = useState<Side>("white");

  useEffect(() => {
    if (shown) receive(shown);
  }, [shown, receive]);

  useEffect(() => setBottomSide(playerSide), [playerSide]);

  useEffect(() => {
    if (hostContext.theme) applyDocumentTheme(hostContext.theme);
  }, [hostContext.theme]);

  useEffect(() => {
    if (isConnected && app) setHostContext((current) => ({ ...app.getHostContext(), ...current }));
  }, [isConnected, app]);

  const requestMode = useCallback(
    async (mode: DisplayMode) => {
      if (!app) return;
      const result = await app.requestDisplayMode({ mode });
      setHostContext((current) => ({ ...current, displayMode: result.mode }));
    },
    [app],
  );

  if (error) return <p className="status">Could not connect: {error.message}</p>;
  if (!isConnected || !app) return <p className="status">Connecting…</p>;
  if (!game) return <p className="status">{failure ?? notice ?? "Waiting for the game…"}</p>;

  return (
    <main className="board-app">
      <MaterialRow fen={game.fen} side={otherSide(bottomSide)} />
      <Board
        fen={game.fen}
        legalMoves={game.legal_moves}
        bottomSide={bottomSide}
        playerSide={playerSide}
        interactive={!game.is_over && !pending && game.side_to_move === playerSide}
        onMove={play}
      />
      <MaterialRow fen={game.fen} side={bottomSide} />
      <p className="info">{notice ?? lastMove(game)}</p>
      <p className="status">{status(game, opponentsTurn, stalled, canSend)}</p>
      {canSend && (
        <div className="actions">
          <button onClick={sendToModel} disabled={sending}>Send to model</button>
          <span>If asked, choose Allow once.</span>
        </div>
      )}
      {stalled && (
        <div className="actions">
          <button onClick={resume}>Refresh</button>
        </div>
      )}
      <MoveList history={game.history} fen={game.fen} />
      {pgn && <PgnExport pgn={pgn} />}
      <Controls
        available={(hostContext.availableDisplayModes ?? []) as DisplayMode[]}
        mode={(hostContext.displayMode ?? "inline") as DisplayMode}
        onFlip={() => setBottomSide(otherSide)}
        onRequestMode={requestMode}
      />
    </main>
  );
}

function lastMove(game: GameState): string {
  return game.history.length ? `Last move: ${game.history[game.history.length - 1]}` : "No moves yet";
}

function status(game: GameState, opponentsTurn: boolean, stalled: boolean, canSend: boolean): string {
  if (game.is_over) return `Game over: ${game.termination}, ${game.result}`;
  if (canSend) return "Your move is in. Type “your move” in the chat, or send it from here.";
  if (stalled && opponentsTurn) return "Stopped waiting for the opponent's move.";
  if (stalled) return "Your move. The board stopped checking for changes made in the chat.";
  if (opponentsTurn) return "Waiting for the opponent's move…";
  return "Your move";
}
