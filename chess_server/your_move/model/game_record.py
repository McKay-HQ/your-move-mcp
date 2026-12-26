"""The stored form of a chess game."""

from dataclasses import dataclass
from datetime import date

from your_move.model.game_types import Side


@dataclass(frozen=True)
class GameRecord:
    """Everything needed to rebuild a game: its start, the UCI moves since, any resignation, and the day it started.

    version counts the saves, so a save based on an older version can be rejected.
    """

    game_id: str
    initial_fen: str
    moves: tuple[str, ...]
    resigned: Side | None
    started: date
    version: int
