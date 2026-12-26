import { useCallback, useEffect, useRef, useState } from "react";
import type { App } from "@modelcontextprotocol/ext-apps";
import { callGameTool, handTurnToModel, isUnknownGame, reasonFor } from "./host";
import { isNewerState, isOutdated } from "./game/sync";
import type { GameState, Side } from "./game/types";

const POLL_MS = 2000;
const MAX_POLLS = 90;

export type SendStatus = "sending" | "refused";

interface Handoff {
  state: GameState;
  status: SendStatus;
}

const CHECK_FAILED = "Could not check the game. Trying again…";
const GAME_UNREACHABLE =
  "Could not reach this game. It may have expired. Refresh, or start a new game in the chat.";
const MOVE_NOT_PLAYED = "Your move was not played. The board now shows the latest position.";
const GAME_CHANGED = "The game has changed. The board now shows the latest position.";
const MOVE_UNCONFIRMED = "Could not confirm your move.";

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

  const receive = useCallback((state: GameState) => {
    latest.current = state;
    setGame(state);
    setStalled(false);
    setPollError(null);
    setNotice(null);
    if (state.player_side) setPlayerSide(state.player_side);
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
    let failure: unknown = null;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      if (++polls > MAX_POLLS) {
        if (failure) setPollError(reasonFor(failure, GAME_UNREACHABLE));
        return setStalled(true);
      }
      try {
        const response = await callGameTool(app, "get_game", { game_id: game.game_id });
        if (!alive) return;
        failure = null;
        setPollError(null);
        if (isNewerState(response, latest.current)) receive(response);
      } catch (error) {
        if (!alive) return;
        failure = error;
        setPollError(reasonFor(error, CHECK_FAILED));
        if (isUnknownGame(error)) return setStalled(true);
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
    async (state: GameState) => {
      if (!app) return;
      setHandoff({ state, status: "sending" });
      try {
        await handTurnToModel(app, state);
        if (latest.current !== state) return;
        setHandoff(null);
        resume();
      } catch {
        if (latest.current === state) setHandoff({ state, status: "refused" });
      }
    },
    [app, resume],
  );

  /** Show the server's current position if it is newer than the shown one. Return it, or null if it cannot be read. */
  const refresh = useCallback(async (gameId: string): Promise<GameState | null> => {
    if (!app) return null;
    try {
      const current = await callGameTool(app, "get_game", { game_id: gameId });
      if (isNewerState(current, latest.current)) receive(current);
      return current;
    } catch {
      // Polling keeps trying, and reports the problem if it lasts.
      return null;
    }
  }, [app, receive]);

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
        void send(response);
      } catch (error) {
        // The board may be out of date. Showing a new position clears the notice, so set it afterwards.
        const current = await refresh(game.game_id);
        if (latest.current?.game_id === game.game_id) setNotice(reasonFor(error, unexplained(game, current)));
      } finally {
        setPending(false);
      }
    },
    [app, game, pending, receive, refresh, send],
  );

  /** Send the turn again after the host refused it. */
  const sendAgain = useCallback(async () => {
    if (handoff && sendStatus === "refused") await send(handoff.state);
  }, [handoff, sendStatus, send]);

  return {
    game, playerSide, notice: pollError ?? notice, stalled, pending, opponentsTurn,
    receive, resume, play, sendStatus, sendAgain,
  };
}

/** What to say when a move failed without the server's reason. If moves were added, one of them may be the player's. */
function unexplained(before: GameState, current: GameState | null): string {
  if (!current) return MOVE_UNCONFIRMED;
  return current.history.length === before.history.length ? MOVE_NOT_PLAYED : GAME_CHANGED;
}
