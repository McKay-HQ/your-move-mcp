"""Play chess games for client adapters, loading and saving them through a repository."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from your_move.model.game import Game
from your_move.model.game_types import Side
from your_move.repository.game_repository import GameRepository
from your_move.repository.stale_game_error import StaleGameError
from your_move.service.responses import CapturedPieces, GameState, PgnExport
from your_move.service.too_many_games_error import TooManyGamesError
from your_move.service.unknown_game_error import UnknownGameError


class GameService:
    """Provide structured game responses for client adapters, or raise a GameError when a request fails."""

    def __init__(self, repository: GameRepository, games_per_minute: int = 30) -> None:
        """games_per_minute caps the games created by all players together, so the open demo cannot be flooded."""
        self._repository = repository
        self._games_per_minute = games_per_minute

    async def start_game(self, fen: str | None = None) -> GameState:
        game = Game(self._repository.next_id(), fen)
        await self._throttle_new_games()
        await self._repository.create(game)
        return self._game_state(game)

    async def get_game(self, game_id: str) -> GameState:
        return self._game_state(await self._load(game_id))

    async def get_pgn(self, game_id: str) -> PgnExport:
        game = await self._load(game_id)
        return PgnExport(game_id=game_id, pgn=game.get_pgn())

    async def make_move(self, game_id: str, uci: str, moves_seen: int | None = None) -> GameState:
        """Play a move, unless moves_seen is given and differs from the number of moves played so far."""
        return await self._apply(game_id, lambda game: game.make_move(uci), moves_seen)

    async def resign(self, game_id: str, side: Side) -> GameState:
        return await self._apply(game_id, lambda game: game.resign(side))

    async def _apply(self, game_id: str, action: Callable[[Game], None], moves_seen: int | None = None) -> GameState:
        game = await self._load(game_id)
        if moves_seen is not None and moves_seen != game.count_moves():
            raise StaleGameError
        action(game)
        await self._repository.save(game)
        return self._game_state(game)

    async def _load(self, game_id: str) -> Game:
        game = await self._repository.find_by_id(game_id)
        if game is None:
            raise UnknownGameError(game_id)
        return game

    async def _throttle_new_games(self) -> None:
        """Raise TooManyGamesError if the limit on new games was reached within the last minute."""
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=1)
        if await self._repository.count_created_since(cutoff) >= self._games_per_minute:
            raise TooManyGamesError

    @staticmethod
    def _game_state(game: Game) -> GameState:
        return GameState(
            game_id=game.game_id,
            fen=game.get_fen(),
            initial_fen=game.get_initial_fen(),
            custom_start=game.has_custom_start(),
            side_to_move=game.get_turn(),
            legal_moves=game.get_legal_moves(),
            history=game.get_history(),
            captured=CapturedPieces(**game.get_captured()),
            material=game.get_material(),
            is_over=game.is_over(),
            termination=game.get_termination(),
            result=game.get_result(),
        )
