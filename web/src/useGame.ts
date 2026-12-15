import { useCallback, useEffect, useRef, useState } from "react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { callGameTool, handTurnToModel, reasonFor } from "./host";
import { isNewerState } from "./game/sync";
import { isGameState, type GameState, type Side, type ToolResponse } from "./game/types";

const POLL_MS = 2000;
const MAX_POLLS = 90;

/**
 * Track the game shown on the board. The server is the source of truth: the board only shows
 * states returned by the chess tools, and polls get_game for changes made by the model.
 */
export function useGame(app: App | null) {
  const [game, setGame] = useState<GameState | null>(null);
  const [playerSide, setPlayerSide] = useState<Side>("white");
  const [notice, setNotice] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const [pollRound, setPollRound] = useState(0);
  const [stalled, setStalled] = useState(false);
  const [pending, setPending] = useState(false);
  const [pgn, setPgn] = useState<string | null>(null);
  const latest = useRef<GameState | null>(null);

  const receive = useCallback((response: ToolResponse) => {
    if (isGameState(response)) {
      latest.current = response;
      setGame(response);
      setStalled(false);
      setPollError(null);
      if (response.player_side) setPlayerSide(response.player_side);
    }
    setNotice(response.error ? (response.error.message ?? response.error.code) : null);
  }, []);

  /** Start a fresh round of polling, whether or not the last one has stopped. */
  const resume = useCallback(() => {
    setStalled(false);
    setPollRound((round) => round + 1);
  }, []);

  const opponentsTurn = game !== null && !game.is_over && game.side_to_move !== playerSide;

  // Poll while the game is in progress, on either side's turn, so changes made from the chat
  // (a resignation, a move played for the user) reach the board. One request at a time, and
  // responses that arrive after the effect is cleaned up are dropped.
  useEffect(() => {
    if (!app || !game || game.is_over) return;
    let alive = true;
    let polls = 0;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      if (++polls > MAX_POLLS) return setStalled(true);
      try {
        const response = await callGameTool(app, "get_game", { game_id: game.game_id });
        if (!alive) return;
        if (!isGameState(response)) {
          // The server no longer has this game, so there is nothing left to wait for.
          setPollError(response.error.message ?? response.error.code);
          return setStalled(true);
        }
        setPollError(null);
        if (isNewerState(response, latest.current)) receive(response);
      } catch (error) {
        if (alive) setPollError(reasonFor(error));
      }
      if (alive) timer = setTimeout(poll, POLL_MS);
    };
    timer = setTimeout(poll, POLL_MS);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [app, game, pollRound, receive]);

  useEffect(() => {
    setPgn(null);
    if (!app || !game?.is_over) return;
    let alive = true;
    callGameTool(app, "get_pgn", { game_id: game.game_id })
      .then((response) => {
        if (alive && "pgn" in response) setPgn(String(response.pgn));
      })
      .catch((error) => alive && setNotice(reasonFor(error)));
    return () => {
      alive = false;
    };
  }, [app, game?.game_id, game?.is_over]);

  // The move to tell the model about, kept until the model replies. Hosts gate app messages
  // differently, so the player sends it with a button or by typing in the chat.
  const [handoff, setHandoff] = useState<{ state: GameState; uci: string } | null>(null);
  const [sending, setSending] = useState(false);
  useEffect(() => {
    if (!opponentsTurn) setHandoff(null);
  }, [opponentsTurn]);

  const play = useCallback(
    async (uci: string) => {
      if (!app || !game || pending) return;
      setPending(true);
      try {
        const response = await callGameTool(app, "make_move", { game_id: game.game_id, uci });
        receive(response);
        if (isGameState(response) && !response.error) setHandoff({ state: response, uci });
      } catch (error) {
        setNotice(reasonFor(error));
      } finally {
        setPending(false);
      }
    },
    [app, game, pending, receive],
  );

  const sendToModel = useCallback(async () => {
    if (!app || !handoff || sending) return;
    setSending(true);
    try {
      await handTurnToModel(app, handoff.state, handoff.uci);
      setHandoff(null);
      setNotice(null);
      resume();
    } catch {
      setNotice("The host did not send the message. Type “your move” in the chat.");
    } finally {
      setSending(false);
    }
  }, [app, handoff, sending, resume]);

  return {
    game, playerSide, notice: pollError ?? notice, stalled, pending, opponentsTurn, pgn,
    receive, resume, play, canSend: handoff !== null, sending, sendToModel,
  };
}
