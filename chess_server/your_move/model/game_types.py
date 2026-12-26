"""Types shared by the game, its stored form and the tools."""

from typing import Literal

Side = Literal["white", "black"]
GameResult = Literal["1-0", "0-1", "1/2-1/2", "*"]
