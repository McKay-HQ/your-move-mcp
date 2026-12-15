"""The error for a game store that cannot be reached or used."""


class GameStorageError(Exception):
    """Raised when games cannot be loaded or saved. Its message is safe to show to players."""

    def __init__(self) -> None:
        super().__init__("The game database is unavailable. Try again in a moment.")
