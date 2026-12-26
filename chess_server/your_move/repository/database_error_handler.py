"""Turn MongoDB failures into an error that players may see."""

from collections.abc import Awaitable, Callable
from functools import wraps
import logging
from typing import ParamSpec, TypeVar

from pymongo.errors import PyMongoError

from your_move.repository.game_storage_error import GameStorageError

_logger = logging.getLogger(__name__)
P = ParamSpec("P")
T = TypeVar("T")


class DatabaseErrorHandler:
    """Log what MongoDB reports, which can include its address, and raise GameStorageError in its place."""

    @staticmethod
    def handle(method: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
        """Decorate an async method that uses the database. Every such method needs this."""

        @wraps(method)
        async def handled(*args: P.args, **kwargs: P.kwargs) -> T:
            try:
                return await method(*args, **kwargs)
            except PyMongoError as error:
                _logger.error("MongoDB failed: %s", error)
                raise GameStorageError from error

        return handled
