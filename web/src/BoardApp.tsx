import { useCallback, useEffect, useState } from "react";
import { applyDocumentTheme, type McpUiHostContext } from "@modelcontextprotocol/ext-apps";
import { useApp } from "@modelcontextprotocol/ext-apps/react";
import { Board } from "./components/Board";
import { Controls, type DisplayMode } from "./components/Controls";
import { MaterialRow } from "./components/MaterialRow";
import { MoveList } from "./components/MoveList";
import { PgnExport } from "./components/PgnExport";
import { SendPrompt } from "./components/SendPrompt";
import { otherSide, type GameState, type Side } from "./game/types";
import { readResponse, reasonFor } from "./host";
import { useGame, type SendStatus } from "./useGame";
import { useOpenInFocus } from "./useOpenInFocus";

const DISPLAY_MODES: DisplayMode[] = ["inline", "fullscreen", "pip"];

export function BoardApp() {
  const [shown, setShown] = useState<GameState | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [hostContext, setHostContext] = useState<McpUiHostContext>({});
  const { app, isConnected, error } = useApp({
    appInfo: { name: "your-move-board", version: "0.1.0" },
    capabilities: { availableDisplayModes: DISPLAY_MODES },
    onAppCreated: (created) => {
      created.ontoolresult = (result) => {
        try {
          setShown(readResponse(result));
        } catch (error) {
          setFailure(reasonFor(error, "Could not load the game. Ask for the board again in the chat."));
        }
      };
      created.onhostcontextchanged = (changes) => setHostContext((current) => ({ ...current, ...changes }));
    },
  });
  const {
    game, playerSide, notice, stalled, pending, opponentsTurn,
    receive, resume, play, sendStatus, sendAgain,
  } = useGame(app);
  const [flipped, setFlipped] = useState(false);
  const bottomSide = flipped ? otherSide(playerSide) : playerSide;
  const topSide = otherSide(bottomSide);

  useEffect(() => {
    if (shown) receive(shown);
  }, [shown, receive]);

  useEffect(() => {
    if (hostContext.theme) applyDocumentTheme(hostContext.theme);
  }, [hostContext.theme]);

  useEffect(() => {
    if (isConnected && app) setHostContext((current) => ({ ...app.getHostContext(), ...current }));
  }, [isConnected, app]);

  const requestMode = useCallback(async (mode: DisplayMode) => {
    if (!app) return;
    const result = await app.requestDisplayMode({ mode });
    setHostContext((current) => ({ ...current, displayMode: result.mode }));
  }, [app]);
  const focus = useCallback(() => requestMode("fullscreen"), [requestMode]);
  const available = (hostContext.availableDisplayModes ?? []) as DisplayMode[];
  const mode = (hostContext.displayMode ?? "inline") as DisplayMode;
  useOpenInFocus(app, shown, available.includes("fullscreen") && mode === "inline", focus);

  if (error) return <p className="status">Could not connect: {error.message}</p>;
  if (!isConnected || !app) return <p className="status">Connecting…</p>;
  if (!game) return <p className="status">{failure ?? notice ?? "Waiting for the game…"}</p>;

  return (
    <main className="board-app">
      {sendStatus === "refused" && <SendPrompt onSend={sendAgain} />}
      {materialRow(game, topSide)}
      <Board
        fen={game.fen}
        legalMoves={game.legal_moves}
        bottomSide={bottomSide}
        playerSide={playerSide}
        interactive={!game.is_over && !pending && game.side_to_move === playerSide}
        onMove={play}
      />
      {materialRow(game, bottomSide)}
      <p className="info">{notice ?? lastMove(game)}</p>
      <p className="status">{status(game, opponentsTurn, stalled, sendStatus)}</p>
      {stalled && (
        <div className="actions">
          <button onClick={resume}>Refresh</button>
        </div>
      )}
      <MoveList history={game.history} fen={game.fen} />
      {game.is_over && <PgnExport key={game.game_id} app={app} gameId={game.game_id} />}
      <Controls
        available={available}
        mode={mode}
        onFlip={() => setFlipped(!flipped)}
        onRequestMode={requestMode}
      />
    </main>
  );
}

function materialRow(game: GameState, side: Side) {
  if (!game.captured || game.material === undefined) return null;
  return <MaterialRow captured={game.captured[side]} lead={side === "white" ? game.material : -game.material} />;
}

function lastMove(game: GameState): string {
  return game.history.length ? `Last move: ${game.history[game.history.length - 1]}` : "No moves yet";
}

function status(game: GameState, opponentsTurn: boolean, stalled: boolean, sendStatus: SendStatus | null): string {
  if (game.is_over) return `Game over: ${game.termination?.replaceAll("_", " ")}, ${game.result}`;
  if (sendStatus === "sending") return "Sending your move… If asked, choose Allow once.";
  if (sendStatus === "refused") return "Your move is in. Send it from above the board, or type “your move” in the chat.";
  if (stalled && opponentsTurn) return "Stopped waiting for the opponent's move.";
  if (stalled) return "Your move. The board stopped checking for changes made in the chat.";
  if (opponentsTurn) return "Waiting for the opponent’s move… If nothing happens, type “your move” in the chat.";
  return "Your move";
}
