"""The error for a game store that cannot be reached or used."""

from your_move.model.game_error import GameError


class GameStorageError(GameError):
    """Raised when games cannot be loaded or saved."""

    code = "storage_unavailable"

    def __init__(self) -> None:
        super().__init__("The game database is unavailable. Try again in a moment.")
