"""The error for starting games faster than the server allows."""

from your_move.model.game_error import GameError


class TooManyGamesError(GameError):
    """Raised when all players together have reached the limit on new games."""

    code = "too_many_games"

    def __init__(self) -> None:
        super().__init__("Too many games were started in the last minute. Try again in a minute.")
