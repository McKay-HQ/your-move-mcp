"""What the tools return. FastMCP publishes these as each tool's output schema, descriptions included."""

from pydantic import BaseModel, Field

from your_move.model.game_types import GameResult, Side


class CapturedPieces(BaseModel):
    """The pieces each side has captured since initial_fen, as FEN letters: uppercase is White, lowercase is Black."""

    white: list[str] = Field(description="Black pieces that White captured")
    black: list[str] = Field(description="White pieces that Black captured")


class GameState(BaseModel):
    """A game as it stands."""

    game_id: str
    fen: str = Field(description="The current position")
    initial_fen: str = Field(description="The position the game started from")
    custom_start: bool = Field(description="Whether the game started from a position other than the standard one")
    side_to_move: Side
    legal_moves: list[str] = Field(description="Every legal move in UCI notation. Empty once the game is over")
    history: list[str] = Field(description="The moves played since initial_fen, in SAN notation")
    captured: CapturedPieces
    material: int = Field(description="White's lead in points, negative when Black leads")
    is_over: bool
    termination: str | None = Field(description="Why the game ended, such as checkmate or resignation, or null")
    result: GameResult = Field(description="The result, or * while the game is ongoing")


class ShownGame(GameState):
    """A game shown on the board."""

    player_side: Side = Field(description="The color the user plays, shown at the bottom")


class PgnExport(BaseModel):
    """A finished or ongoing game as PGN."""

    game_id: str
    pgn: str
