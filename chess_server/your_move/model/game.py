"""Chess game state and move validation."""

from datetime import date

import chess
import chess.pgn

from your_move.model.game_error import GameOverError, InvalidFenError, InvalidMoveError, InvalidSideError
from your_move.model.game_record import GameRecord
from your_move.model.game_types import GameResult, Side


class Game:
    """A single chess game, independent of MCP and model providers."""

    def __init__(self, game_id: str, fen: str | None = None) -> None:
        """Start from the standard position, or from a FEN, raising InvalidFenError if it is malformed or illegal."""
        self._game_id = game_id
        self._board = self._create_board(fen)
        self._captures: list[chess.Piece] = []
        self._resigned: chess.Color | None = None
        self._started = date.today()
        self._version = 0

    @classmethod
    def from_record(cls, record: GameRecord) -> "Game":
        """Rebuild a stored game by replaying its moves from its initial FEN."""
        game = cls(record.game_id, record.initial_fen)
        for uci in record.moves:
            game._play(game._board.parse_uci(uci))
        if record.resigned is not None:
            game.resign(record.resigned)
        game._started = record.started
        game._version = record.version
        return game

    def to_record(self) -> GameRecord:
        """Return the stored form of this game, at the version it was loaded or created with."""
        resigned = None if self._resigned is None else ("white" if self._resigned == chess.WHITE else "black")
        moves = tuple(move.uci() for move in self._board.move_stack)
        return GameRecord(self._game_id, self.get_initial_fen(), moves, resigned, self._started, self._version)

    @classmethod
    def _create_board(cls, fen: str | None) -> chess.Board:
        """Return the standard board, or the one a FEN describes. Raise InvalidFenError if the FEN is unusable."""
        if not fen:
            return chess.Board()
        try:
            board = chess.Board(fen)
        except ValueError as error:
            raise InvalidFenError(str(error)) from error
        if not board.is_valid():
            raise InvalidFenError(f"Illegal position: {cls._position_problems(board)}.")
        return board

    @staticmethod
    def _position_problems(board: chess.Board) -> str:
        """Name what makes the position illegal, such as 'no black king', so the sender can fix its FEN."""
        return ", ".join(flag.name.replace("_", " ").lower() for flag in board.status())

    @property
    def game_id(self) -> str:
        """Return the stable identifier assigned when the game was created."""
        return self._game_id

    def is_over(self) -> bool:
        """Return whether the game has ended."""
        return self._resigned is not None or self._outcome() is not None

    def get_termination(self) -> str | None:
        """Return why the game ended, or None while it is ongoing."""
        if self._resigned is not None:
            return "resignation"
        outcome = self._outcome()
        return outcome.termination.name.lower() if outcome is not None else None

    def get_result(self) -> GameResult:
        """Return the standard game result marker, including '*' while ongoing."""
        if self._resigned is not None:
            return "0-1" if self._resigned == chess.WHITE else "1-0"
        outcome = self._outcome()
        return outcome.result() if outcome is not None else "*"

    def _outcome(self) -> chess.Outcome | None:
        """Return the board outcome, ending the game once a threefold repetition or the 50-move rule is reached."""
        outcome = self._board.outcome()
        if outcome is None and self._board.is_repetition(3):
            return chess.Outcome(chess.Termination.THREEFOLD_REPETITION, None)
        if outcome is None and self._board.halfmove_clock >= 100:
            return chess.Outcome(chess.Termination.FIFTY_MOVES, None)
        return outcome

    def get_turn(self) -> Side:
        """Return the color of the side to move."""
        return "white" if self._board.turn == chess.WHITE else "black"

    def get_fen(self) -> str:
        """Return the current position in FEN notation."""
        return self._board.fen()

    def get_initial_fen(self) -> str:
        """Return the FEN the game started from, which is the standard start unless one was given."""
        return self._board.root().fen()

    def has_custom_start(self) -> bool:
        """Return whether the game started from a position other than the standard one."""
        return self.get_initial_fen() != chess.STARTING_FEN

    def count_moves(self) -> int:
        """Return how many moves were played since the initial FEN."""
        return len(self._board.move_stack)

    def get_history(self) -> list[str]:
        """Return the moves played since the initial FEN, in SAN notation."""
        history: list[str] = []
        replay_board = self._board.root()
        for move in self._board.move_stack:
            history.append(replay_board.san(move))
            replay_board.push(move)
        return history

    def get_captured(self) -> dict[Side, list[str]]:
        """Return the pieces each side has captured, as FEN letters."""
        self._captures.sort(key=lambda piece: piece.piece_type, reverse=True)
        return {
            "white": [p.symbol() for p in self._captures if p.color == chess.BLACK],
            "black": [p.symbol() for p in self._captures if p.color == chess.WHITE],
        }

    def get_material(self) -> int:
        """Return White's lead in points, negative when Black leads. Counts the board, so promotions are included."""
        pieces = self._board.piece_map().values()
        white = sum(self._piece_value(p) for p in pieces if p.color == chess.WHITE)
        black = sum(self._piece_value(p) for p in pieces if p.color == chess.BLACK)
        return white - black

    @staticmethod
    def _piece_value(piece: chess.Piece) -> int:
        """Return the piece's usual value. The king has none, because it is never traded."""
        match piece.piece_type:
            case chess.PAWN:
                return 1
            case chess.KNIGHT | chess.BISHOP:
                return 3
            case chess.ROOK:
                return 5
            case chess.QUEEN:
                return 9
            case _:
                return 0

    def get_pgn(self) -> str:
        """Return the game as PGN, with its start date, result, and the reason it ended as a closing comment."""
        pgn = chess.pgn.Game.from_board(self._board)
        pgn.headers["Event"] = "Your Move"
        pgn.headers["Date"] = self._started.strftime("%Y.%m.%d")
        pgn.headers["Result"] = self.get_result()
        termination = self.get_termination()
        if termination is not None:
            # The PGN standard's Termination tag uses "normal" for any over-the-board ending.
            pgn.headers["Termination"] = "normal"
            pgn.end().comment = termination.replace("_", " ")
        return str(pgn)

    def get_legal_moves(self) -> list[str]:
        """Return the position's legal moves as sorted UCI strings, or none once the game is over."""
        if self.is_over():
            return []
        return sorted(move.uci() for move in self._board.legal_moves)

    def make_move(self, uci: str) -> None:
        """Validate and apply a UCI move, or raise GameOverError or InvalidMoveError."""
        if self.is_over():
            raise GameOverError("Cannot make a move after the game is over.")
        try:
            move = self._board.parse_uci(uci)
        except ValueError as error:
            raise InvalidMoveError(str(error)) from error
        if not move:
            raise InvalidMoveError(f"Null move not allowed: {uci!r}.")

        self._play(move)

    def _play(self, move: chess.Move) -> None:
        """Play a legal move and keep what it captures. New moves and replayed ones both come through here."""
        captured = self._capture(move)
        if captured is not None:
            self._captures.append(captured)
        self._board.push(move)

    def _capture(self, move: chess.Move) -> chess.Piece | None:
        """Return the piece a move is about to capture, if any."""
        if self._board.is_en_passant(move):
            return chess.Piece(chess.PAWN, not self._board.turn)
        return self._board.piece_at(move.to_square)

    def resign(self, side: Side) -> None:
        """End the game with a win for the other side, or raise GameOverError or InvalidSideError."""
        if self.is_over():
            raise GameOverError("Cannot resign after the game is over.")
        if side not in ("white", "black"):
            raise InvalidSideError(f"Side must be 'white' or 'black', got {side!r}.")
        self._resigned = chess.WHITE if side == "white" else chess.BLACK
