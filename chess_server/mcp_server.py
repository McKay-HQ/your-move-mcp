"""Expose in-memory chess games over stdio or Streamable HTTP."""

import argparse
import hashlib
import os
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from auth_config import AuthConfig
from token_verifier import Auth0TokenVerifier
from game_service import GameService
from mongo_game_repository import MongoGameRepository


def transport_security() -> TransportSecuritySettings:
    """Allow local hosts plus an optional public tunnel host for Streamable HTTP."""
    allowed_hosts = ["127.0.0.1", "127.0.0.1:*", "localhost", "localhost:*"]
    allowed_origins = ["http://127.0.0.1:*", "http://localhost:*"]
    public_host = os.environ.get("CHESS_MCP_PUBLIC_HOST", "").strip()
    if any(char in public_host for char in ":/"):
        raise SystemExit(
            f"CHESS_MCP_PUBLIC_HOST must be a bare hostname such as foo.ngrok-free.app, got {public_host!r}."
        )
    if public_host:
        allowed_hosts.append(public_host)
        allowed_origins.append(f"https://{public_host}")
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )


auth_config = AuthConfig.from_env()
token_verifier = Auth0TokenVerifier(auth_config) if auth_config else None
mcp = FastMCP(
    "Your Move",
    json_response=True,
    stateless_http=True,
    transport_security=transport_security(),
    auth=auth_config.auth_settings() if auth_config else None,
    token_verifier=token_verifier,
)

if auth_config:
    # The SDK serves the metadata at /.well-known/oauth-protected-resource/mcp. Serve it at the root too,
    # where some clients look first.
    mcp.custom_route("/.well-known/oauth-protected-resource", methods=["GET", "OPTIONS"])(auth_config.metadata_endpoint())
game_service = GameService(MongoGameRepository.from_env())
BOARD_HTML = Path(__file__).parent / "ui" / "board.html"
# Hosts such as claude.ai cache the view by URI, so a content hash in the URI makes them load a changed board.
BOARD_URI = f"ui://your-move/board-{hashlib.sha256(BOARD_HTML.read_bytes()).hexdigest()[:8]}.html"


@mcp.tool()
def start_game(fen: str = "") -> dict[str, object]:
    """Start a chess game and return its ID and initial state.

    Leave fen empty for the standard starting position, or pass a FEN to start from that position.
    """
    return game_service.start_game(fen or None)


@mcp.tool()
def get_game(game_id: str) -> dict[str, object]:
    """Read the position, legal moves, history, game result, and termination reason.

    history lists the moves played since initial_fen, which is not necessarily the standard start;
    custom_start is true when it differs.
    """
    return game_service.get_game(game_id)


@mcp.tool()
def make_move(game_id: str, uci: str) -> dict[str, object]:
    """Submit a UCI move, such as e2e4 or e7e8q, to an existing game."""
    return game_service.make_move(game_id, uci)


@mcp.tool()
def get_pgn(game_id: str) -> dict[str, object]:
    """Export a game as PGN for analysis tools, including its result and how it ended."""
    return game_service.get_pgn(game_id)


@mcp.tool()
def resign(game_id: str, side: str) -> dict[str, object]:
    """Resign an ongoing game for the given side, white or black. The other side wins."""
    return game_service.resign(game_id, side)


@mcp.tool(meta={"ui": {"resourceUri": BOARD_URI}, "ui/resourceUri": BOARD_URI})
def show_board(game_id: str, side: Literal["white", "black"]) -> dict[str, object]:
    """Show an interactive board for an existing game in the chat.

    Side is the color the user plays, shown at the bottom: exactly "white" or "black", lowercase.
    """
    return {**game_service.get_game(game_id), "player_side": side}


@mcp.resource(
    BOARD_URI,
    name="chess_board",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"permissions": {"clipboardWrite": {}}}},
)
def board() -> str:
    """Serve the interactive board view."""
    return BOARD_HTML.read_text(encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address for Streamable HTTP")
    parser.add_argument("--port", type=int, default=8000, help="Port for Streamable HTTP")
    args = parser.parse_args()
    mcp.settings.host = args.host
    mcp.settings.port = args.port
    mcp.run(transport=args.transport)
