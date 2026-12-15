"""Test storing games in MongoDB, against the real database."""

from datetime import datetime
import re

from pymongo import MongoClient

from your_move.model.game import Game
from your_move.repository.game_storage_error import GameStorageError
from your_move.repository.mongo_game_repository import MongoGameRepository
from your_move.repository.stale_game_error import StaleGameError
from tests.mongo_support import MongoTestCase

KINGS_GAMBIT_ACCEPTED = "rnbqkbnr/pppp1ppp/8/8/4Pp2/8/PPPP2PP/RNBQKBNR w KQkq - 0 3"


class MongoGameRepositoryTests(MongoTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repository = MongoGameRepository(self.games)

    def _create_game(self, fen: str | None = None) -> Game:
        game = Game(self.repository.next_id(), fen)
        self.repository.create(game)
        return game

    def test_next_id_is_a_new_random_uuid_each_time(self) -> None:
        ids = {self.repository.next_id() for _ in range(100)}
        self.assertEqual(len(ids), 100)
        self.assertTrue(all(re.fullmatch("[0-9a-f]{32}", game_id) for game_id in ids))

    def test_created_game_is_found_as_it_was_stored(self) -> None:
        game = Game(self.repository.next_id(), KINGS_GAMBIT_ACCEPTED)
        for uci in ("g1f3", "g7g5", "h2h4"):
            game.make_move(uci)
        game.resign("black")
        self.repository.create(game)

        found = self.repository.find_by_id(game.game_id)

        self.assertEqual(found.to_record(), game.to_record())
        self.assertEqual(found.get_pgn(), game.get_pgn())

    def test_stored_document_follows_the_contract(self) -> None:
        game = self._create_game()

        document = self.games.find_one({"_id": game.game_id})

        self.assertEqual(
            set(document), {"_id", "initial_fen", "moves", "resigned", "started", "version", "updated_at"}
        )
        self.assertEqual((document["moves"], document["resigned"], document["version"]), ([], None, 0))
        self.assertIsInstance(document["started"], datetime)
        self.assertIsInstance(document["updated_at"], datetime)

    def test_unknown_id_is_not_found(self) -> None:
        self.assertIsNone(self.repository.find_by_id("no-such-game"))

    def test_creating_an_existing_id_is_rejected(self) -> None:
        game = self._create_game()
        with self.assertRaises(GameStorageError), self.assertLogs(level="ERROR"):
            self.repository.create(Game(game.game_id))

    def test_save_stores_the_change_and_advances_the_version(self) -> None:
        game_id = self._create_game().game_id
        loaded = self.repository.find_by_id(game_id)
        loaded.make_move("e2e4")

        self.repository.save(loaded)

        stored = self.repository.find_by_id(game_id)
        self.assertEqual((stored.get_history(), stored.to_record().version), (["e4"], 1))

    def test_save_from_an_outdated_copy_is_rejected_and_changes_nothing(self) -> None:
        game_id = self._create_game().game_id
        first = self.repository.find_by_id(game_id)
        second = self.repository.find_by_id(game_id)
        first.make_move("e2e4")
        self.repository.save(first)
        second.make_move("d2d4")

        with self.assertRaises(StaleGameError):
            self.repository.save(second)
        self.assertEqual(self.repository.find_by_id(game_id).get_history(), ["e4"])

    def test_unreachable_database_is_reported_without_its_details(self) -> None:
        client = MongoClient("mongodb://127.0.0.1:1/your_move_test", serverSelectionTimeoutMS=100)
        self.addCleanup(client.close)
        repository = MongoGameRepository(client.get_default_database().games)
        game = Game(repository.next_id())

        for name, call in (
            ("create", lambda: repository.create(game)),
            ("find", lambda: repository.find_by_id(game.game_id)),
            ("save", lambda: repository.save(game)),
        ):
            with self.subTest(name), self.assertLogs(level="ERROR") as logs:
                with self.assertRaises(GameStorageError) as raised:
                    call()
                self.assertEqual(str(raised.exception), "The game database is unavailable. Try again in a moment.")
                self.assertIn("127.0.0.1:1", logs.output[0])
