"""The error for a game ID that matches no stored game."""

from your_move.model.game_error import GameError


class UnknownGameError(GameError):
    """Raised when there is no game with the given ID."""

    code = "unknown_game"
    recovery = "Call start_game to create one."

    def __init__(self, game_id: str) -> None:
        super().__init__(f"No game with ID {game_id!r}.")
