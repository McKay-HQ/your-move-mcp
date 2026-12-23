"""Give integration tests the real games collection in the test database named by MONGODB_URI."""

import os
import unittest

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection


class MongoTestCase(unittest.IsolatedAsyncioTestCase):
    """Connect for each test, on that test's event loop, and start it with an empty games collection."""

    client: AsyncMongoClient
    games: AsyncCollection

    async def asyncSetUp(self) -> None:
        self.client = AsyncMongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000)
        self.games = self.client.get_default_database().games
        await self.games.delete_many({})

    async def asyncTearDown(self) -> None:
        await self.client.close()
