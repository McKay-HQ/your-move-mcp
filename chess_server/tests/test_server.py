"""Exercise the chess tools over stdio and Streamable HTTP."""

from contextlib import asynccontextmanager
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from starlette.testclient import TestClient

from your_move.repository.game_storage_error import GameStorageError
from your_move.server import MAX_REQUEST_BYTES, game_service, http_app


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

    async def test_tools_publish_what_they_take_and_return(self) -> None:
        state = {"game_id", "fen", "initial_fen", "custom_start", "side_to_move", "legal_moves", "history", "captured",
                 "material", "is_over", "termination", "result"}
        returned = {"get_pgn": {"game_id", "pgn"}, "show_board": state | {"player_side"}}
        async with connect() as session:
            tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        for name, tool in tools.items():
            with self.subTest(tool=name):
                fields = returned.get(name, state)
                self.assertEqual(tool.outputSchema["properties"].keys(), fields)
                self.assertEqual(set(tool.outputSchema["required"]), fields)
        for name in ("resign", "show_board"):
            self.assertEqual(tools[name].inputSchema["properties"]["side"]["enum"], ["white", "black"])

    async def test_tools_have_titles_and_say_what_they_change(self) -> None:
        expected = {  # Title, read-only, destructive
            "start_game": ("Start game", False, False),
            "get_game": ("Get game", True, False),
            "make_move": ("Make move", False, False),
            "get_pgn": ("Export game as PGN", True, False),
            "resign": ("Resign game", False, True),
            "show_board": ("Show board", True, False),
        }
        async with connect() as session:
            tools = (await session.list_tools()).tools
        actual = {t.name: (t.title, t.annotations.readOnlyHint, t.annotations.destructiveHint) for t in tools}
        self.assertEqual(actual, expected)
        self.assertEqual({tool.annotations.openWorldHint for tool in tools}, {False})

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

            rejected = await session.call_tool("make_move", {"game_id": game_id, "uci": "e7e4"})
            self.assertTrue(rejected.isError)
            self.assertEqual(rejected.structuredContent["error"]["code"], "invalid_move")
            self.assertIn("Call get_game", rejected.content[0].text)
            self.assertNotIn("get_game", rejected.structuredContent["error"]["message"])
            self.assertEqual(await call(session, "get_game", game_id=game_id), updated)

            for uci in ("f7f6", "d2d4", "g7g5", "d1h5"):
                finished = await call(session, "make_move", game_id=game_id, uci=uci)

            self.assertEqual(finished["history"], ["e4", "f6", "d4", "g5", "Qh5#"])
            self.assertIs(finished["is_over"], True)
            self.assertEqual(finished["termination"], "checkmate")
            self.assertEqual(finished["result"], "1-0")
            self.assertEqual(await call(session, "get_game", game_id=game_id), finished)


class MCPHTTPTests(unittest.TestCase):
    """Call the HTTP app as served, through one client: the SDK runs its session manager only once per server."""

    HEADERS = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"}
    client: TestClient

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(http_app(), base_url="http://localhost")
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)

    def rpc(self, method: str, params: dict | None = None) -> dict:
        response = self.client.post(
            "/mcp", headers=self.HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["result"]

    def test_http_tools_share_game_state_across_requests(self) -> None:
        init = self.rpc("initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "chess-test", "version": "1"},
        })
        self.assertEqual(init["protocolVersion"], "2025-06-18")
        tools = self.rpc("tools/list")["tools"]
        self.assertEqual({tool["name"] for tool in tools}, {"start_game", "get_game", "make_move", "get_pgn", "resign", "show_board"})

        game_id = self.rpc("tools/call", {"name": "start_game"})["structuredContent"]["game_id"]
        move = self.rpc("tools/call", {"name": "make_move", "arguments": {"game_id": game_id, "uci": "e2e4"}})["structuredContent"]
        current = self.rpc("tools/call", {"name": "get_game", "arguments": {"game_id": game_id}})["structuredContent"]
        self.assertEqual(current, move)
        self.assertEqual(current["history"], ["e4"])

    def test_every_tool_reports_an_unknown_game_as_an_error(self) -> None:
        for name, arguments in (("get_game", {}), ("get_pgn", {}), ("make_move", {"uci": "e2e4"}),
                                ("resign", {"side": "white"}), ("show_board", {"side": "white"})):
            with self.subTest(tool=name):
                result = self.rpc("tools/call", {"name": name, "arguments": {"game_id": "missing", **arguments}})
                self.assertIs(result["isError"], True)
                self.assertEqual(
                    result["structuredContent"],
                    {"error": {"code": "unknown_game", "message": "No game with ID 'missing'."}},
                )

    def test_an_illegal_start_is_reported_as_an_error(self) -> None:
        result = self.rpc("tools/call", {"name": "start_game", "arguments": {"fen": "not a fen"}})
        self.assertIs(result["isError"], True)
        self.assertEqual(result["structuredContent"]["error"]["code"], "invalid_fen")

    def test_wrong_arguments_are_named_in_the_error(self) -> None:
        for name, arguments, message in (
            ("show_board", {"game_id": "any", "side": "red"}, "side: Input should be 'white' or 'black'"),
            ("resign", {"game_id": "any", "side": "red"}, "side: Input should be 'white' or 'black'"),
            ("make_move", {"game_id": "any"}, "uci: Field required"),
        ):
            with self.subTest(tool=name):
                result = self.rpc("tools/call", {"name": name, "arguments": arguments})
                self.assertIs(result["isError"], True)
                self.assertEqual(
                    result["structuredContent"], {"error": {"code": "invalid_arguments", "message": message}},
                )

    def test_an_unknown_tool_is_named_in_the_error(self) -> None:
        result = self.rpc("tools/call", {"name": "castle"})
        self.assertIs(result["isError"], True)
        self.assertIn("Unknown tool: castle", result["content"][0]["text"])

    def test_unexpected_errors_are_logged_and_hidden_from_the_client(self) -> None:
        with (patch.object(game_service, "get_game", side_effect=KeyError("secret-detail")),
              self.assertLogs("your_move", "ERROR") as logs):
            result = self.rpc("tools/call", {"name": "get_game", "arguments": {"game_id": "any"}})
        self.assertIs(result["isError"], True)
        self.assertEqual(result["structuredContent"]["error"]["code"], "internal_error")
        self.assertNotIn("secret-detail", json.dumps(result))
        self.assertIn("Traceback", logs.output[0])
        self.assertIn("secret-detail", logs.output[0])

    def test_database_errors_keep_their_own_code_and_message(self) -> None:
        with patch.object(game_service, "get_game", side_effect=GameStorageError):
            result = self.rpc("tools/call", {"name": "get_game", "arguments": {"game_id": "any"}})
        self.assertIs(result["isError"], True)
        self.assertEqual(
            result["structuredContent"]["error"], {"code": "storage_unavailable", "message": str(GameStorageError())},
        )

    def test_requests_from_other_origins_are_refused(self) -> None:
        rejected = self.client.post("/mcp", json={}, headers={**self.HEADERS, "Origin": "https://untrusted.example"})
        self.assertEqual(rejected.status_code, 403)

    def test_oversized_bodies_are_refused_before_they_are_read(self) -> None:
        padding = "x" * MAX_REQUEST_BYTES
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": "get_game", "arguments": {"game_id": padding}}}).encode()
        declared = self.client.post("/mcp", content=body, headers={**self.HEADERS, "Content-Type": "application/json"})
        chunked = self.client.post("/mcp", content=iter([body[:1000], body[1000:]]),
                                   headers={**self.HEADERS, "Content-Type": "application/json"})
        for name, response in (("declared length", declared), ("chunked", chunked)):
            with self.subTest(name):
                self.assertEqual(response.status_code, 413)
        self.rpc("tools/list")


class StartupTests(unittest.TestCase):
    def test_bad_settings_stop_the_server_before_it_starts(self) -> None:
        for value in ("https://chess.example", "chess.example/", "chess.example:443",
                      "play.example,https://chess.example"):
            with self.subTest(value=value):
                server = subprocess.run(
                    [sys.executable, "-m", "your_move"],
                    env={**os.environ, "PUBLIC_HOST": value},
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
                )
                self.assertNotEqual(server.returncode, 0)
                self.assertIn("PUBLIC_HOST: must be a bare hostname", server.stderr)
                self.assertNotIn(value, server.stderr)
