"""An MCP server that reports every failed tool call the same way."""

import logging
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from your_move.model.game_error import GameError

_logger = logging.getLogger(__name__)


class ToolServer(FastMCP):
    """Report failed tool calls as results with isError set, as the MCP specification asks.

    The text is for the model, and says how to recover. The structured error is for the board: a code and a message.
    Errors are handled here, around the SDK's own handling, because the SDK checks whatever a tool returns against the
    tool's output schema, which an error does not match.
    """

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        """Call a tool. The SDK raises ToolError for any failure, with the tool's own exception as its cause."""
        try:
            return await super().call_tool(name, arguments)
        except ToolError as error:
            if error.__cause__ is None:
                raise  # The SDK's own error, such as an unknown tool, which it words for the client.
            return self._report(name, error.__cause__)

    @classmethod
    def _report(cls, name: str, error: BaseException) -> CallToolResult:
        if isinstance(error, GameError):
            return cls._result(error.code, str(error), error.recovery)
        # The SDK names the model it checks arguments with after the tool. Any other failed check is a bug of ours.
        if isinstance(error, ValidationError) and error.title == f"{name}Arguments":
            return cls._result("invalid_arguments", cls._argument_problems(error))
        _logger.error("Tool %s failed", name, exc_info=error)
        return cls._result("internal_error", "Something went wrong on the server. Try again in a moment.")

    @staticmethod
    def _argument_problems(error: ValidationError) -> str:
        """Name each bad argument and what is wrong with it, such as "side: Input should be 'white' or 'black'"."""
        return "; ".join(f"{'.'.join(map(str, problem['loc']))}: {problem['msg']}" for problem in error.errors())

    @staticmethod
    def _result(code: str, message: str, recovery: str = "") -> CallToolResult:
        return CallToolResult(
            isError=True,
            content=[TextContent(type="text", text=f"{message} {recovery}".strip())],
            structuredContent={"error": {"code": code, "message": message}},
        )
