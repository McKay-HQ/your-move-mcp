"""Store games in a MongoDB collection."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
import logging
import os
from uuid import uuid4

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import ConfigurationError, PyMongoError

from your_move.model.game import Game
from your_move.repository.game_document_mapper import GameDocumentMapper
from your_move.repository.game_repository import GameRepository
from your_move.repository.game_storage_error import GameStorageError
from your_move.repository.stale_game_error import StaleGameError

_logger = logging.getLogger(__name__)


class MongoGameRepository(GameRepository):
    """Keep each game as one document in the games collection, described in GameDocumentMapper."""

    def __init__(self, games: Collection) -> None:
        self._games = games

    @classmethod
    def from_env(cls) -> "MongoGameRepository":
        """Connect to the database named in MONGODB_URI, such as mongodb://mongo:27017/your_move."""
        uri = os.environ.get("MONGODB_URI", "").strip()
        if not uri:
            raise SystemExit("Set MONGODB_URI to the MongoDB database for games, such as mongodb://mongo:27017/your_move.")
        client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        try:
            database = client.get_default_database()
        except ConfigurationError:
            raise SystemExit("MONGODB_URI must name a database, such as mongodb://mongo:27017/your_move.") from None
        return cls(database.games)

    def next_id(self) -> str:
        """Return a random UUID in hex: 122 random bits, so IDs cannot be guessed or enumerated."""
        return uuid4().hex

    def create(self, game: Game) -> None:
        with self._hiding_database_errors():
            self._games.insert_one(GameDocumentMapper.to_document(game.to_record(), self._now()))

    def find_by_id(self, game_id: str) -> Game | None:
        with self._hiding_database_errors():
            document = self._games.find_one({"_id": game_id})
        return Game.from_record(GameDocumentMapper.to_record(document)) if document is not None else None

    def save(self, game: Game) -> None:
        """Update the game only if its stored version is still the one it was loaded with, then advance the version."""
        record = game.to_record()
        document = GameDocumentMapper.to_document(record, self._now())
        del document["_id"]
        document["version"] = record.version + 1
        with self._hiding_database_errors():
            result = self._games.update_one({"_id": record.game_id, "version": record.version}, {"$set": document})
        if result.matched_count == 0:
            raise StaleGameError(record.game_id)

    @staticmethod
    @contextmanager
    def _hiding_database_errors() -> Iterator[None]:
        """Log what MongoDB reports, which can include its address, and raise an error that players may see."""
        try:
            yield
        except PyMongoError as error:
            _logger.error("MongoDB failed: %s", error)
            raise GameStorageError from error

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)
