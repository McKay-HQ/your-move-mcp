"""The parent of every error reported to clients, and the errors raised by the rules of the game."""

from typing import ClassVar


class GameError(Exception):
    """Raised when a request about a game cannot be completed. Its message is safe to show to players.

    code names the reason, and stays the same if the message changes. recovery tells a model what to do next.
    """

    code: ClassVar[str]
    recovery: ClassVar[str] = ""


class InvalidFenError(GameError):
    """Raised when a FEN is malformed or describes an illegal position."""

    code = "invalid_fen"
    recovery = "Pass a legal FEN, or none for the standard start."


class InvalidMoveError(GameError):
    """Raised when a move is malformed or illegal in the current position."""

    code = "invalid_move"
    recovery = "Call get_game for the current position and legal moves."


class InvalidSideError(GameError):
    """Raised when a side is neither white nor black."""

    code = "invalid_side"


class GameOverError(GameError):
    """Raised when a finished game is asked to continue."""

    code = "game_over"
    recovery = "Call get_game for the result, or start_game for a new game."
