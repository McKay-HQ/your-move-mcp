"""The error for a save based on an outdated copy of a game."""


class StaleGameError(Exception):
    """Raised when a game changed in storage after the copy being saved was loaded."""

    def __init__(self, game_id: str) -> None:
        super().__init__(f"Game {game_id!r} changed since it was loaded.")
        self.game_id = game_id
