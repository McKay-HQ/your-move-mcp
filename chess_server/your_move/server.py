"""Define the MCP tools and board resource, and wire the server together."""

import hashlib
from pathlib import Path

from mcp.types import ToolAnnotations
from starlette.types import ASGIApp

from your_move.config.settings import Settings
from your_move.model.game_types import Side
from your_move.repository.mongo_game_repository import MongoGameRepository
from your_move.service.game_service import GameService
from your_move.service.responses import GameState, PgnExport, ShownGame
from your_move.transport.request_size_limit import RequestSizeLimit
from your_move.transport.tool_server import ToolServer

# Real requests are well under 1 KiB: a move, or a FEN to start from.
MAX_REQUEST_BYTES = 64 * 1024

# Hints that help chat apps decide when to ask the user first. Every tool works only on games stored here, so none
# reaches the open world.
READS = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
WRITES = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
CANNOT_BE_UNDONE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)

settings = Settings.load()
mcp = ToolServer(
    "Your Move",
    host=settings.bind_host,
    json_response=True,
    stateless_http=True,
    transport_security=settings.transport_security(),
)
game_service = GameService(MongoGameRepository.connect(settings.mongodb_uri))
BOARD_HTML = Path(__file__).parent / "board" / "board.html"
# Hosts such as claude.ai cache the view by URI, so a content hash in the URI makes them load a changed board.
BOARD_URI = f"ui://your-move/board-{hashlib.sha256(BOARD_HTML.read_bytes()).hexdigest()[:8]}.html"


def http_app() -> ASGIApp:
    """The Streamable HTTP app, refusing request bodies over MAX_REQUEST_BYTES. Build it once per server."""
    return RequestSizeLimit(mcp.streamable_http_app(), MAX_REQUEST_BYTES)


@mcp.tool(title="Start game", annotations=WRITES)
async def start_game(fen: str = "") -> GameState:
    """Start a chess game and return its ID and initial state.

    Leave fen empty for the standard starting position, or pass a FEN to start from that position.

    To play in the chat, call show_board next with the game_id and the user's side.
    """
    return await game_service.start_game(fen or None)


@mcp.tool(title="Get game", annotations=READS)
async def get_game(game_id: str) -> GameState:
    """Read the position, legal moves, history, game result, and termination reason.

    history lists the moves played since initial_fen, which is not necessarily the standard start;
    custom_start is true when it differs.
    """
    return await game_service.get_game(game_id)


@mcp.tool(title="Make move", annotations=WRITES)
async def make_move(game_id: str, uci: str, moves_seen: int | None = None) -> GameState:
    """Submit a UCI move, such as e2e4 or e7e8q, to an existing game.

    Play only your own side, and only when side_to_move is your side, unless the user asks you to move for them.

    moves_seen is optional: the length of history in the position you chose the move from. If the game has
    changed since, the move is not played: call get_game for the current position and choose again.
    """
    return await game_service.make_move(game_id, uci, moves_seen)


@mcp.tool(title="Export game as PGN", annotations=READS)
async def get_pgn(game_id: str) -> PgnExport:
    """Export a game as PGN for analysis tools, including its result and how it ended."""
    return await game_service.get_pgn(game_id)


@mcp.tool(title="Resign game", annotations=CANNOT_BE_UNDONE)
async def resign(game_id: str, side: Side) -> GameState:
    """Resign an ongoing game for the given side, white or black. The other side wins."""
    return await game_service.resign(game_id, side)


@mcp.tool(
    title="Show board", annotations=READS, meta={"ui": {"resourceUri": BOARD_URI}, "ui/resourceUri": BOARD_URI},
)
async def show_board(game_id: str, side: Side) -> ShownGame:
    """Show an interactive board for an existing game in the chat.

    Side is the color the user plays, shown at the bottom: exactly "white" or "black", lowercase.

    The user moves on the board, which then posts a message such as "I played Nf3." in the chat. Take your turn when
    you see it, or when the user says "your move": call get_game with this game_id for the current position, choose
    one of its legal_moves, and submit it with make_move. If it is not your turn, do not move. Reply in one short
    sentence. The board updates itself, so do not describe the position or call show_board again after each move.
    """
    return ShownGame(**dict(await game_service.get_game(game_id)), player_side=side)


@mcp.resource(
    BOARD_URI,
    name="chess_board",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"permissions": {"clipboardWrite": {}}}},
)
def board() -> str:
    """Serve the interactive board view."""
    return BOARD_HTML.read_text(encoding="utf-8")
