"""The errors a game raises when it refuses a request."""

from typing import ClassVar


class GameError(ValueError):
    """Raised when the rules refuse a request. The code names the reason, and stays the same if the message changes."""

    code: ClassVar[str]


class InvalidFenError(GameError):
    """Raised when a FEN is malformed or describes an illegal position."""

    code = "invalid_fen"


class InvalidMoveError(GameError):
    """Raised when a move is malformed or illegal in the current position."""

    code = "invalid_move"


class InvalidSideError(GameError):
    """Raised when a side is neither white nor black."""

    code = "invalid_side"


class GameOverError(GameError):
    """Raised when a finished game is asked to continue."""

    code = "game_over"
