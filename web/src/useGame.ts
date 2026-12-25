import { useCallback, useEffect, useRef, useState } from "react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { callGameTool, handTurnToModel, reasonFor } from "./host";
import { isNewerState, isOutdated } from "./game/sync";
import { isGameState, type GameState, type Side, type ToolResponse } from "./game/types";

const POLL_MS = 2000;
const MAX_POLLS = 90;

export type SendStatus = "sending" | "refused";

interface Handoff {
  state: GameState;
  uci: string;
  status: SendStatus;
}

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

  // The move being handed to the model, kept until the host takes the message. It counts only while the board shows
  // the position that move produced, so a slow message from an earlier move cannot affect a later one.
  const [handoff, setHandoff] = useState<Handoff | null>(null);
  const sendStatus = handoff && handoff.state === game ? handoff.status : null;

  const send = useCallback(
    async (state: GameState, uci: string) => {
      if (!app) return;
      setHandoff({ state, uci, status: "sending" });
      try {
        await handTurnToModel(app, state, uci);
        if (latest.current !== state) return;
        setHandoff(null);
        resume();
      } catch {
        if (latest.current === state) setHandoff({ state, uci, status: "refused" });
      }
    },
    [app, resume],
  );

  const play = useCallback(
    async (uci: string) => {
      if (!app || !game || pending) return;
      setPending(true);
      try {
        const response = await callGameTool(app, "make_move", {
          game_id: game.game_id, uci, moves_seen: game.history.length,
        });
        if (isOutdated(response, latest.current)) return;
        receive(response);
        if (isGameState(response) && !response.error) void send(response, uci);
      } catch (error) {
        setNotice(reasonFor(error));
      } finally {
        setPending(false);
      }
    },
    [app, game, pending, receive, send],
  );

  /** Send the turn again after the host refused it. */
  const sendAgain = useCallback(async () => {
    if (handoff && sendStatus === "refused") await send(handoff.state, handoff.uci);
  }, [handoff, sendStatus, send]);

  return {
    game, playerSide, notice: pollError ?? notice, stalled, pending, opponentsTurn,
    receive, resume, play, sendStatus, sendAgain,
  };
}
