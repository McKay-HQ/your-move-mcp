"""The error for acting on an outdated copy of a game."""

from your_move.model.game_error import GameError


class StaleGameError(GameError):
    """Raised when a game changed after the client last saw it, or after the copy being saved was loaded."""

    code = "stale_game"
    recovery = "Call get_game for the current position."

    def __init__(self) -> None:
        super().__init__("The game has changed since you last saw it. Look at the new position and try again.")
