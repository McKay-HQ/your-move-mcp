"""Exercise the chess tools over stdio and Streamable HTTP."""

from contextlib import asynccontextmanager
import os
import subprocess
import sys
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from starlette.testclient import TestClient

from your_move.server import mcp


@asynccontextmanager
async def connect():
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "your_move"],
        # The SDK passes only a few safe variables by default. Add just what the server needs.
        env={**get_default_environment(), "MONGODB_URI": os.environ["MONGODB_URI"]},
    )
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            yield session


async def call(session, name, **arguments):
    result = await session.call_tool(name, arguments)
    if result.isError or result.structuredContent is None:
        raise RuntimeError(f"{name} did not return a structured response: {result.content}")
    return result.structuredContent


class MCPServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_lists_chess_tools_and_arguments(self) -> None:
        async with connect() as session:
            tools = await session.list_tools()
            expected = {
                "start_game": {"fen"},
                "get_game": {"game_id"},
                "make_move": {"game_id", "uci", "moves_seen"},
                "get_pgn": {"game_id"},
                "resign": {"game_id", "side"},
                "show_board": {"game_id", "side"},
            }
            optional = {"fen", "moves_seen"}
            self.assertEqual({tool.name for tool in tools.tools}, expected.keys())
            for tool in tools.tools:
                with self.subTest(tool=tool.name):
                    properties = tool.inputSchema.get("properties", {})
                    self.assertEqual(properties.keys(), expected[tool.name])
                    self.assertEqual(set(tool.inputSchema.get("required", [])), expected[tool.name] - optional)
                    for name in properties.keys() - {"moves_seen"}:
                        self.assertEqual(properties[name]["type"], "string")

    async def test_show_board_links_to_the_board_view(self) -> None:
        async with connect() as session:
            tools = {tool.name: tool for tool in (await session.list_tools()).tools}
            uri = tools["show_board"].meta["ui"]["resourceUri"]
            board = (await session.read_resource(uri)).contents[0]
            self.assertEqual(board.mimeType, "text/html;profile=mcp-app")
            self.assertIn("ui/initialize", board.text)

            game_id = (await call(session, "start_game"))["game_id"]
            state = await call(session, "get_game", game_id=game_id)
            for side in ("white", "black"):
                self.assertEqual(await call(session, "show_board", game_id=game_id, side=side), {**state, "player_side": side})
            for arguments in ({"game_id": game_id}, {"game_id": game_id, "side": "red"}):
                self.assertTrue((await session.call_tool("show_board", arguments)).isError)

    async def test_returns_structured_state_and_rejection_over_stdio(self) -> None:
        async with connect() as session:
            initial = await call(session, "start_game")
            game_id = initial["game_id"]
            self.assertIsInstance(game_id, str)
            self.assertIs(initial["is_over"], False)
            self.assertIsNone(initial["termination"])
            self.assertEqual(initial["result"], "*")

            updated = await call(session, "make_move", game_id=game_id, uci="e2e4")
            self.assertEqual(updated["history"], ["e4"])
            self.assertEqual(await call(session, "get_game", game_id=game_id), updated)

            rejected = await call(session, "make_move", game_id=game_id, uci="e7e4")
            self.assertEqual(rejected.pop("error")["code"], "invalid_move")
            self.assertEqual(rejected, updated)
            self.assertEqual(await call(session, "get_game", game_id=game_id), updated)

            for uci in ("f7f6", "d2d4", "g7g5", "d1h5"):
                finished = await call(session, "make_move", game_id=game_id, uci=uci)
                self.assertNotIn("error", finished)

            self.assertEqual(finished["history"], ["e4", "f6", "d4", "g5", "Qh5#"])
            self.assertIs(finished["is_over"], True)
            self.assertEqual(finished["termination"], "checkmate")
            self.assertEqual(finished["result"], "1-0")
            self.assertEqual(await call(session, "get_game", game_id=game_id), finished)


class MCPHTTPTests(unittest.TestCase):
    def test_http_tools_share_game_state_across_requests(self) -> None:
        headers = {"Accept": "application/json, text/event-stream"}
        with TestClient(mcp.streamable_http_app(), base_url="http://localhost") as client:
            def rpc(method, params=None):
                response = client.post(
                    "/mcp", headers=headers,
                    json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                )
                self.assertEqual(response.status_code, 200, response.text)
                return response.json()["result"]

            init = rpc("initialize", {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "chess-test", "version": "1"},
            })
            headers["MCP-Protocol-Version"] = init["protocolVersion"]
            tools = rpc("tools/list")["tools"]
            self.assertEqual({tool["name"] for tool in tools}, {"start_game", "get_game", "make_move", "get_pgn", "resign", "show_board"})

            initial = rpc("tools/call", {"name": "start_game"})["structuredContent"]
            game_id = initial["game_id"]
            move = rpc("tools/call", {
                "name": "make_move", "arguments": {"game_id": game_id, "uci": "e2e4"},
            })["structuredContent"]
            current = rpc("tools/call", {
                "name": "get_game", "arguments": {"game_id": game_id},
            })["structuredContent"]
            self.assertEqual(current, move)
            self.assertEqual(current["history"], ["e4"])

            rejected = client.post(
                "/mcp", json={}, headers={**headers, "Origin": "https://untrusted.example"},
            )
            self.assertEqual(rejected.status_code, 403)


class StartupTests(unittest.TestCase):
    def test_bad_settings_stop_the_server_before_it_starts(self) -> None:
        for value in ("https://chess.example", "chess.example/", "chess.example:443"):
            with self.subTest(value=value):
                server = subprocess.run(
                    [sys.executable, "-m", "your_move"],
                    env={**os.environ, "PUBLIC_HOST": value},
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
                )
                self.assertNotEqual(server.returncode, 0)
                self.assertIn("PUBLIC_HOST: must be a bare hostname", server.stderr)
                self.assertNotIn(value, server.stderr)
