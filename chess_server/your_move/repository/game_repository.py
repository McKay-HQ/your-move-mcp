"""Keep games between tool calls, where every server process can load them."""

from abc import ABC, abstractmethod
from datetime import datetime

from your_move.model.game import Game


class GameRepository(ABC):
    """Store games and hand out their IDs. Games are rebuilt on each load, so a change counts only once saved.

    Every method that reaches the store is async, so a slow store never holds up other requests, and raises
    GameStorageError if the store fails.
    """

    @abstractmethod
    def next_id(self) -> str:
        """Return a new, unguessable game ID. Anyone who knows an ID can play that game."""

    @abstractmethod
    async def create(self, game: Game) -> None:
        """Store a new game."""

    @abstractmethod
    async def find_by_id(self, game_id: str) -> Game | None:
        """Load a game, or return None if there is no game with that ID."""

    @abstractmethod
    async def count_created_since(self, cutoff: datetime) -> int:
        """Count the games created at or after cutoff, a time in UTC."""

    @abstractmethod
    async def save(self, game: Game) -> None:
        """Store a changed game, or raise StaleGameError if it changed elsewhere since this copy was loaded.

        Save each loaded copy once, then load the game again for the next change.
        """
