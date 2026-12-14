"""Create and look up in-memory chess games."""

from uuid import uuid4

from game import Game


class GameManager:
    def __init__(self) -> None:
        self._games: dict[str, Game] = {}

    def create_game(self, fen: str | None = None) -> Game:
        game_id = uuid4().hex
        game = Game(game_id, fen)
        self._games[game_id] = game
        return game

    def get_game(self, game_id: str) -> Game | None:
        return self._games.get(game_id)
