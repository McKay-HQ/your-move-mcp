"""Play chess games for client adapters, loading and saving them through a repository."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import chess

from your_move.model.game import Game
from your_move.repository.game_repository import GameRepository
from your_move.repository.stale_game_error import StaleGameError


class GameService:
    """Provide structured game responses for client adapters."""

    def __init__(self, repository: GameRepository, games_per_minute: int = 30) -> None:
        """games_per_minute caps the games created by all players together, so the open demo cannot be flooded."""
        self._repository = repository
        self._games_per_minute = games_per_minute

    async def start_game(self, fen: str | None = None) -> dict[str, object]:
        try:
            game = Game(self._repository.next_id(), fen)
        except ValueError as exc:
            return {"error": {"code": "invalid_fen", "message": f"{exc} Pass a legal FEN, or none for the standard start."}}
        if await self._too_many_recent_games():
            message = "Too many games were started in the last minute. Try again in a minute."
            return {"error": {"code": "too_many_games", "message": message}}
        await self._repository.create(game)
        return self._game_state(game)

    async def get_game(self, game_id: str) -> dict[str, object]:
        game = await self._repository.find_by_id(game_id)
        if game is None:
            return self._unknown_game(game_id)
        return self._game_state(game)

    async def get_pgn(self, game_id: str) -> dict[str, object]:
        game = await self._repository.find_by_id(game_id)
        if game is None:
            return self._unknown_game(game_id)
        return {"game_id": game_id, "pgn": game.get_pgn()}

    async def make_move(self, game_id: str, uci: str, moves_seen: int | None = None) -> dict[str, object]:
        """Play a move, unless moves_seen is given and differs from the number of moves played so far."""
        return await self._apply(game_id, lambda game: game.make_move(uci), "invalid_move", moves_seen)

    async def resign(self, game_id: str, side: str) -> dict[str, object]:
        return await self._apply(game_id, lambda game: game.resign(side), "invalid_side")

    async def _apply(
        self, game_id: str, action: Callable[[Game], None], invalid_code: str, moves_seen: int | None = None
    ) -> dict[str, object]:
        game = await self._repository.find_by_id(game_id)
        if game is None:
            return self._unknown_game(game_id)
        if moves_seen is not None and moves_seen != game.count_moves():
            return await self._stale_game(game_id)
        try:
            action(game)
        except ValueError as exc:
            state = self._game_state(game)
            code = "game_over" if state["is_over"] else invalid_code
            return {
                **state,
                "error": {"code": code, "message": str(exc)},
            }
        try:
            await self._repository.save(game)
        except StaleGameError:
            return await self._stale_game(game_id)
        return self._game_state(game)

    async def _too_many_recent_games(self) -> bool:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=1)
        return await self._repository.count_created_since(cutoff) >= self._games_per_minute

    async def _stale_game(self, game_id: str) -> dict[str, object]:
        """Report that the game changed since the client last saw it, with the position as it now stands."""
        message = "The game has changed since you last saw it. Look at the new position and try again."
        return {**await self.get_game(game_id), "error": {"code": "stale_game", "message": message}}

    @staticmethod
    def _unknown_game(game_id: str) -> dict[str, object]:
        message = f"No game with ID {game_id!r}. Call start_game to create one."
        return {"game_id": game_id, "error": {"code": "unknown_game", "message": message}}

    @staticmethod
    def _game_state(game: Game) -> dict[str, object]:
        return {
            "game_id": game.game_id,
            "fen": game.get_fen(),
            "initial_fen": game.get_initial_fen(),
            "custom_start": game.get_initial_fen() != chess.STARTING_FEN,
            "side_to_move": game.get_turn(),
            "legal_moves": game.get_legal_moves(),
            "history": game.get_history(),
            "captured": game.get_captured(),
            "material": game.get_material(),
            "is_over": game.is_over(),
            "termination": game.get_termination(),
            "result": game.get_result(),
        }
