"""Turn the exceptions tools raise into MCP tool errors."""

from collections.abc import Awaitable, Callable
from functools import wraps
import logging
from typing import Any

from mcp.types import CallToolResult, TextContent

from your_move.model.game_error import GameError

_logger = logging.getLogger(__name__)


class ToolErrorHandler:
    """Report every failed tool call as a result with isError set, as the MCP specification asks.

    The text is for the model, and says how to recover. The structured error is for the board: a code and a message.
    """

    @classmethod
    def handle(cls, tool: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        """Decorate a tool. Place it below @mcp.tool(), which still sees the tool's own name and arguments."""

        @wraps(tool)
        async def handled(*args: Any, **kwargs: Any) -> Any:
            try:
                return await tool(*args, **kwargs)
            except GameError as error:
                return cls._result(error.code, str(error), error.recovery)
            except Exception:
                _logger.exception("Tool %s failed", tool.__name__)
                return cls._result("internal_error", "Something went wrong on the server. Try again in a moment.")

        return handled

    @staticmethod
    def _result(code: str, message: str, recovery: str = "") -> CallToolResult:
        return CallToolResult(
            isError=True,
            content=[TextContent(type="text", text=f"{message} {recovery}".strip())],
            structuredContent={"error": {"code": code, "message": message}},
        )
