"""Test storing games in MongoDB, against the real database."""

import asyncio
from datetime import datetime, timedelta, timezone
import re

from pymongo import AsyncMongoClient

from your_move.model.game import Game
from your_move.repository.game_storage_error import GameStorageError
from your_move.repository.mongo_game_repository import MongoGameRepository
from your_move.repository.stale_game_error import StaleGameError
from tests.mongo_support import MongoTestCase

KINGS_GAMBIT_ACCEPTED = "rnbqkbnr/pppp1ppp/8/8/4Pp2/8/PPPP2PP/RNBQKBNR w KQkq - 0 3"


class MongoGameRepositoryTests(MongoTestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.repository = MongoGameRepository(self.games)

    async def _create_game(self, fen: str | None = None) -> Game:
        game = Game(self.repository.next_id(), fen)
        await self.repository.create(game)
        return game

    async def test_next_id_is_a_new_random_uuid_each_time(self) -> None:
        ids = {self.repository.next_id() for _ in range(100)}
        self.assertEqual(len(ids), 100)
        self.assertTrue(all(re.fullmatch("[0-9a-f]{32}", game_id) for game_id in ids))

    async def test_created_game_is_found_as_it_was_stored(self) -> None:
        game = Game(self.repository.next_id(), KINGS_GAMBIT_ACCEPTED)
        for uci in ("g1f3", "g7g5", "h2h4"):
            game.make_move(uci)
        game.resign("black")
        await self.repository.create(game)

        found = await self.repository.find_by_id(game.game_id)

        self.assertEqual(found.to_record(), game.to_record())
        self.assertEqual(found.get_pgn(), game.get_pgn())

    async def test_stored_document_follows_the_contract(self) -> None:
        game = await self._create_game()

        document = await self.games.find_one({"_id": game.game_id})

        self.assertEqual(
            set(document), {"_id", "initial_fen", "moves", "resigned", "started", "version", "updated_at", "created_at"}
        )
        self.assertEqual((document["moves"], document["resigned"], document["version"]), ([], None, 0))
        self.assertIsInstance(document["started"], datetime)
        self.assertIsInstance(document["updated_at"], datetime)

    async def test_unknown_id_is_not_found(self) -> None:
        self.assertIsNone(await self.repository.find_by_id("no-such-game"))

    async def test_creating_an_existing_id_is_rejected(self) -> None:
        game = await self._create_game()
        with self.assertRaises(GameStorageError), self.assertLogs(level="ERROR"):
            await self.repository.create(Game(game.game_id))

    async def test_creation_time_is_kept_by_saves_and_counted(self) -> None:
        before = datetime.now(timezone.utc) - timedelta(seconds=1)
        game_id = (await self._create_game()).game_id
        created_at = (await self.games.find_one({"_id": game_id}))["created_at"]
        loaded = await self.repository.find_by_id(game_id)
        loaded.make_move("e2e4")
        await self.repository.save(loaded)

        self.assertEqual((await self.games.find_one({"_id": game_id}))["created_at"], created_at)
        self.assertEqual(await self.repository.count_created_since(before), 1)
        self.assertEqual(await self.repository.count_created_since(datetime.now(timezone.utc) + timedelta(seconds=1)), 0)

    async def test_games_idle_for_a_week_are_set_to_expire(self) -> None:
        await self._create_game()

        indexes = await self.games.index_information()

        expiring = {index["key"][0][0]: index["expireAfterSeconds"] for index in indexes.values() if "expireAfterSeconds" in index}
        self.assertEqual(expiring, {"updated_at": 7 * 24 * 60 * 60})

    async def test_save_stores_the_change_and_advances_the_version(self) -> None:
        game_id = (await self._create_game()).game_id
        loaded = await self.repository.find_by_id(game_id)
        loaded.make_move("e2e4")

        await self.repository.save(loaded)

        stored = await self.repository.find_by_id(game_id)
        self.assertEqual((stored.get_history(), stored.to_record().version), (["e4"], 1))

    async def test_save_from_an_outdated_copy_is_rejected_and_changes_nothing(self) -> None:
        game_id = (await self._create_game()).game_id
        first = await self.repository.find_by_id(game_id)
        second = await self.repository.find_by_id(game_id)
        first.make_move("e2e4")
        await self.repository.save(first)
        second.make_move("d2d4")

        with self.assertRaises(StaleGameError):
            await self.repository.save(second)
        self.assertEqual((await self.repository.find_by_id(game_id)).get_history(), ["e4"])

    async def test_unreachable_database_is_reported_without_its_details(self) -> None:
        repository = self._unreachable_repository(timeout_ms=100)
        game = Game(repository.next_id())

        for name, call in (
            ("create", lambda: repository.create(game)),
            ("find", lambda: repository.find_by_id(game.game_id)),
            ("save", lambda: repository.save(game)),
            ("count", lambda: repository.count_created_since(datetime.now(timezone.utc))),
        ):
            with self.subTest(name), self.assertLogs(level="ERROR") as logs:
                with self.assertRaises(GameStorageError) as raised:
                    await call()
                self.assertEqual(str(raised.exception), "The game database is unavailable. Try again in a moment.")
                self.assertIn("127.0.0.1:1", logs.output[0])

    async def test_waiting_for_the_database_leaves_the_server_free_for_other_requests(self) -> None:
        # A blocking driver stopped every other request until the database answered or timed out.
        repository = self._unreachable_repository(timeout_ms=1000)
        ticks = 0

        async def tick() -> None:
            nonlocal ticks
            while True:
                await asyncio.sleep(0.05)
                ticks += 1

        ticker = asyncio.create_task(tick())
        with self.assertLogs(level="ERROR"), self.assertRaises(GameStorageError):
            await repository.find_by_id("any-game")
        ticker.cancel()

        self.assertGreater(ticks, 10)

    def _unreachable_repository(self, timeout_ms: int) -> MongoGameRepository:
        """A repository whose database never answers, so each call waits for the timeout and fails."""
        client = AsyncMongoClient("mongodb://127.0.0.1:1/your_move_test", serverSelectionTimeoutMS=timeout_ms)
        self.addAsyncCleanup(client.close)
        return MongoGameRepository(client.get_default_database().games)
