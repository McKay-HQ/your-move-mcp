"""Store games in a MongoDB collection."""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import logging
from uuid import uuid4

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import PyMongoError

from your_move.model.game import Game
from your_move.repository.game_document_mapper import GameDocumentMapper
from your_move.repository.game_repository import GameRepository
from your_move.repository.game_storage_error import GameStorageError
from your_move.repository.stale_game_error import StaleGameError

_logger = logging.getLogger(__name__)

# MongoDB deletes a game this long after it was last written. Its cleanup runs about once a minute.
IDLE_GAME_LIFETIME = timedelta(days=7)


class MongoGameRepository(GameRepository):
    """Keep each game as one document in the games collection, described in GameDocumentMapper.

    A game not written for IDLE_GAME_LIFETIME is deleted by MongoDB, so the open demo does not keep games forever.
    """

    def __init__(self, games: AsyncCollection) -> None:
        self._games = games
        self._indexes_ready = False

    @classmethod
    def connect(cls, uri: str) -> "MongoGameRepository":
        """Use the database the URI names, such as mongodb://mongo:27017/your_move. The client connects on first use."""
        client = AsyncMongoClient(uri, serverSelectionTimeoutMS=5000)
        return cls(client.get_default_database().games)

    def next_id(self) -> str:
        """Return a random UUID in hex: 122 random bits, so IDs cannot be guessed or enumerated."""
        return uuid4().hex

    async def create(self, game: Game) -> None:
        with self._hiding_database_errors():
            await self._ensure_indexes()
            await self._games.insert_one(GameDocumentMapper.to_new_document(game.to_record(), self._now()))

    async def find_by_id(self, game_id: str) -> Game | None:
        with self._hiding_database_errors():
            document = await self._games.find_one({"_id": game_id})
        return Game.from_record(GameDocumentMapper.to_record(document)) if document is not None else None

    async def save(self, game: Game) -> None:
        """Update the game only if its stored version is still the one it was loaded with, then advance the version."""
        record = game.to_record()
        document = GameDocumentMapper.to_document(record, self._now())
        del document["_id"]
        document["version"] = record.version + 1
        with self._hiding_database_errors():
            result = await self._games.update_one({"_id": record.game_id, "version": record.version}, {"$set": document})
        if result.matched_count == 0:
            raise StaleGameError(record.game_id)

    async def count_created_since(self, cutoff: datetime) -> int:
        with self._hiding_database_errors():
            await self._ensure_indexes()
            return await self._games.count_documents({"created_at": {"$gte": cutoff}})

    async def _ensure_indexes(self) -> None:
        """Create the indexes once per process, on first use: the async client must be used on the server's event loop.

        Creating an index that already exists does nothing, so every process can do it.
        """
        if self._indexes_ready:
            return
        await self._games.create_index("created_at")
        await self._games.create_index("updated_at", expireAfterSeconds=int(IDLE_GAME_LIFETIME.total_seconds()))
        self._indexes_ready = True

    @staticmethod
    @contextmanager
    def _hiding_database_errors() -> Generator[None, None, None]:
        """Log what MongoDB reports, which can include its address, and raise an error that players may see."""
        try:
            yield
        except PyMongoError as error:
            _logger.error("MongoDB failed: %s", error)
            raise GameStorageError from error

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)
