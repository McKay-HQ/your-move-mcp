"""Give integration tests the real games collection in the test database named by MONGODB_URI."""

import os
import unittest

from pymongo import MongoClient
from pymongo.collection import Collection


class MongoTestCase(unittest.TestCase):
    """Connect once per test class and start every test with an empty games collection."""

    client: MongoClient
    games: Collection

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000)
        cls.games = cls.client.get_default_database().games

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()

    def setUp(self) -> None:
        self.games.delete_many({})
