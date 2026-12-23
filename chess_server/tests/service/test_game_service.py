"""Test game operations through the shared service, storing games in the real test database."""

from datetime import datetime, timedelta, timezone

import chess
from pymongo.asynchronous.collection import AsyncCollection

from your_move.model.game import Game
from your_move.service.game_service import GameService
from your_move.repository.mongo_game_repository import MongoGameRepository
from tests.mongo_support import MongoTestCase


class RacingRepository(MongoGameRepository):
    """Let another client play a move between this client's load and save, as a second server process could."""

    def __init__(self, games: AsyncCollection, competing_move: str) -> None:
        super().__init__(games)
        self._competing_move: str | None = competing_move

    async def find_by_id(self, game_id: str) -> Game | None:
        game = await super().find_by_id(game_id)
        if game is not None and self._competing_move is not None:
            other_client = await super().find_by_id(game_id)
            other_client.make_move(self._competing_move)
            await self.save(other_client)
            self._competing_move = None
        return game


def quiet_moves_without_repetition(count: int) -> list[str]:
    """Pick non-capture, non-pawn, non-checking moves that never revisit a position."""
    board = chess.Board()
    seen = {board.epd()}
    moves: list[str] = []
    while len(moves) < count:
        move = next(
            move for move in sorted(board.legal_moves, key=chess.Move.uci)
            if not board.is_capture(move) and not board.gives_check(move)
            and board.piece_type_at(move.from_square) != chess.PAWN
            and _position_after(board, move) not in seen
        )
        board.push(move)
        seen.add(board.epd())
        moves.append(move.uci())
    return moves


def _position_after(board: chess.Board, move: chess.Move) -> str:
    board.push(move)
    position = board.epd()
    board.pop()
    return position


class GameServiceTests(MongoTestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.service = GameService(MongoGameRepository(self.games))

    async def test_game_creation_is_limited_per_minute_for_all_players_together(self) -> None:
        limited = GameService(MongoGameRepository(self.games), games_per_minute=2)
        for _ in range(2):
            self.assertNotIn("error", await limited.start_game())

        refused = await limited.start_game()
        self.assertEqual(refused["error"]["code"], "too_many_games")
        self.assertEqual(await self.games.count_documents({}), 2)

        a_minute_ago = datetime.now(timezone.utc) - timedelta(minutes=1, seconds=1)
        await self.games.update_many({}, {"$set": {"created_at": a_minute_ago}})
        self.assertNotIn("error", await limited.start_game())

    async def test_services_sharing_the_database_play_the_same_game(self) -> None:
        # Hosts such as Claude Desktop send the model's calls and the board's calls to separate server processes.
        board_side = GameService(MongoGameRepository(self.games))
        game_id = (await self.service.start_game())["game_id"]

        await board_side.make_move(game_id, "e2e4")
        await self.service.make_move(game_id, "e7e5")

        self.assertEqual((await board_side.get_game(game_id))["history"], ["e4", "e5"])

    async def test_move_from_an_outdated_position_is_rejected_with_the_current_one(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        racing = GameService(RacingRepository(self.games, competing_move="e2e4"))

        state = await racing.make_move(game_id, "d2d4")

        self.assertEqual(state["error"]["code"], "stale_game")
        self.assertEqual(state["history"], ["e4"])
        self.assertEqual((await self.service.get_game(game_id))["history"], ["e4"])

    async def test_move_chosen_from_a_position_seen_earlier_is_rejected(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        for uci in ("e2e4", "e7e5", "g1f3", "b8c6"):
            current = await self.service.make_move(game_id, uci)

        rejected = await self.service.make_move(game_id, "d2d4", moves_seen=2)

        self.assertEqual(rejected.pop("error")["code"], "stale_game")
        self.assertEqual(rejected, current)
        self.assertEqual(await self.service.get_game(game_id), current)
        accepted = await self.service.make_move(game_id, "d2d4", moves_seen=4)
        self.assertNotIn("error", accepted)
        self.assertEqual(accepted["history"], ["e4", "e5", "Nf3", "Nc6", "d4"])

    async def test_start_game_returns_distinct_and_independent_games(self) -> None:
        first = await self.service.start_game()
        second = await self.service.start_game()
        self.assertNotEqual(first["game_id"], second["game_id"])
        self.assertEqual(await self.service.get_game(first["game_id"]), first)

        updated = await self.service.make_move(first["game_id"], "e2e4")
        self.assertEqual(updated["history"], ["e4"])
        self.assertEqual(await self.service.get_game(first["game_id"]), updated)
        self.assertEqual(await self.service.get_game(second["game_id"]), second)

    async def test_standard_start_reports_the_standard_initial_fen(self) -> None:
        state = await self.service.start_game()
        self.assertEqual((state["initial_fen"], state["custom_start"], state["history"]), (chess.STARTING_FEN, False, []))

    async def test_start_from_fen_reports_the_start_and_history_since_it(self) -> None:
        fen = "rnbqkbnr/pppp1ppp/8/8/4Pp2/8/PPPP2PP/RNBQKBNR w KQkq - 0 3"  # King's Gambit Accepted
        state = await self.service.start_game(fen)
        self.assertEqual((state["fen"], state["initial_fen"], state["custom_start"], state["history"]), (fen, fen, True, []))

        state = await self.service.make_move(state["game_id"], "g1f3")
        self.assertEqual(state["history"], ["Nf3"])
        self.assertEqual(await self.service.get_game(state["game_id"]), state)

    async def test_start_with_black_to_move_numbers_from_the_fen(self) -> None:
        fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 3"
        state = await self.service.make_move((await self.service.start_game(fen))["game_id"], "e7e5")
        self.assertEqual(state["history"], ["e5"])
        pgn = (await self.service.get_pgn(state["game_id"]))["pgn"]
        self.assertIn('[SetUp "1"]', pgn)
        self.assertIn(f'[FEN "{fen}"]', pgn)
        self.assertTrue(pgn.endswith("3... e5 *"))

    async def test_history_replayed_on_initial_fen_reaches_the_current_fen(self) -> None:
        state = await self.service.start_game("rnbqkbnr/pppp1ppp/8/8/4Pp2/8/PPPP2PP/RNBQKBNR w KQkq - 0 3")
        for uci in ("g1f3", "g7g5", "f1c4", "g5g4"):
            state = await self.service.make_move(state["game_id"], uci)
        board = chess.Board(state["initial_fen"])
        for san in state["history"]:
            board.push_san(san)
        self.assertEqual(board.fen(), state["fen"])

    async def test_start_from_fen_rejects_malformed_and_illegal_positions(self) -> None:
        for fen, detail in (
            ("not a fen", "expected"),
            ("8/8/8/8/8/8/8/K7 w - - 0 1", "no black king"),
            ("4k3/8/8/8/8/8/8/K3Q3 w - - 0 1", "opposite check"),
        ):
            with self.subTest(fen=fen):
                state = await self.service.start_game(fen)
                self.assertNotIn("game_id", state)
                self.assertEqual(state["error"]["code"], "invalid_fen")
                self.assertIn(detail, state["error"]["message"])

    async def test_start_from_a_finished_position_reports_it_over(self) -> None:
        state = await self.service.start_game("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
        self.assertIs(state["is_over"], True)
        self.assertEqual((state["termination"], state["result"], state["legal_moves"]), ("stalemate", "1/2-1/2", []))

    async def test_unknown_game_is_rejected(self) -> None:
        message = "No game with ID 'missing'. Call start_game to create one."
        expected = {"game_id": "missing", "error": {"code": "unknown_game", "message": message}}
        self.assertEqual(await self.service.get_game("missing"), expected)
        self.assertEqual(await self.service.make_move("missing", "e2e4"), expected)

    async def test_rejected_move_preserves_state_and_allows_retry(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        rejected_promotion = await self.service.make_move(game_id, "e2e4q")
        self.assertEqual(rejected_promotion["error"]["code"], "invalid_move")

        before = await self.service.make_move(game_id, "f2f3")
        rejected = await self.service.make_move(game_id, "e7e4")
        self.assertEqual(rejected.pop("error")["code"], "invalid_move")
        self.assertEqual(rejected, before)
        self.assertEqual(await self.service.get_game(game_id), before)

        updated = await self.service.make_move(game_id, "e7e5")
        self.assertEqual(updated["history"], ["f3", "e5"])
        self.assertEqual(await self.service.get_game(game_id), updated)

    async def test_move_after_checkmate_is_rejected(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):
            finished = await self.service.make_move(game_id, uci)
        self.assertIs(finished["is_over"], True)
        self.assertEqual(finished["termination"], "checkmate")
        self.assertEqual(finished["result"], "0-1")

        rejected = await self.service.make_move(game_id, "g4g5")
        self.assertEqual(rejected.pop("error")["code"], "game_over")
        self.assertEqual(rejected, finished)
        self.assertEqual(await self.service.get_game(game_id), finished)

    async def test_resignation_ends_the_game_for_the_other_side(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        before = await self.service.make_move(game_id, "e2e4")
        rejected = await self.service.resign(game_id, "red")
        self.assertEqual(rejected.pop("error")["code"], "invalid_side")
        self.assertEqual(rejected, before)

        resigned = await self.service.resign(game_id, "white")
        self.assertIs(resigned["is_over"], True)
        self.assertEqual(resigned["termination"], "resignation")
        self.assertEqual(resigned["result"], "0-1")
        self.assertEqual(resigned["legal_moves"], [])
        self.assertEqual(resigned["history"], ["e4"])

        for rejected in (await self.service.make_move(game_id, "e7e5"), await self.service.resign(game_id, "black")):
            self.assertEqual(rejected.pop("error")["code"], "game_over")
            self.assertEqual(rejected, resigned)
        self.assertEqual(await self.service.get_game(game_id), resigned)

        other_id = (await self.service.start_game())["game_id"]
        self.assertEqual((await self.service.resign(other_id, "black"))["result"], "1-0")
        self.assertEqual((await self.service.resign("missing", "white"))["error"]["code"], "unknown_game")

    async def test_stalemate_reports_draw_and_rejects_further_moves(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        for uci in (
            "e2e3", "a7a5", "d1h5", "a8a6", "h5a5", "h7h5", "a5c7", "a6h6",
            "h2h4", "f7f6", "c7d7", "e8f7", "d7b7", "d8d3", "b7b8", "d3h7",
            "b8c8", "f7g6", "c8e6",
        ):
            state = await self.service.make_move(game_id, uci)
            self.assertNotIn("error", state)

        self.assertIs(state["is_over"], True)
        self.assertEqual(state["termination"], "stalemate")
        self.assertEqual(state["result"], "1/2-1/2")
        self.assertEqual(state["legal_moves"], [])
        rejected = await self.service.make_move(game_id, "g6h6")
        self.assertEqual(rejected.pop("error")["code"], "game_over")
        self.assertEqual(rejected, state)

    async def test_pgn_export_reports_moves_result_and_termination(self) -> None:
        mated = (await self.service.start_game())["game_id"]
        for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):
            await self.service.make_move(mated, uci)
        pgn = (await self.service.get_pgn(mated))["pgn"]
        self.assertIn('[Event "Your Move"]', pgn)
        self.assertIn('[Result "0-1"]', pgn)
        self.assertIn('[Termination "normal"]', pgn)
        self.assertTrue(pgn.endswith("1. f3 e5 2. g4 Qh4# { checkmate } 0-1"))

        resigned = (await self.service.start_game())["game_id"]
        await self.service.make_move(resigned, "e2e4")
        await self.service.resign(resigned, "white")
        pgn = (await self.service.get_pgn(resigned))["pgn"]
        self.assertIn('[Result "0-1"]', pgn)
        self.assertIn('[Termination "normal"]', pgn)
        self.assertTrue(pgn.endswith("1. e4 { resignation } 0-1"))

        ongoing = (await self.service.start_game())["game_id"]
        await self.service.make_move(ongoing, "e2e4")
        pgn = (await self.service.get_pgn(ongoing))["pgn"]
        self.assertNotIn("Termination", pgn)
        self.assertTrue(pgn.endswith("1. e4 *"))
        self.assertEqual((await self.service.get_pgn("missing"))["error"]["code"], "unknown_game")

    async def test_threefold_repetition_ends_the_game_only_once_reached(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        shuffle = ["g1f3", "g8f6", "f3g1", "f6g8"] * 2
        for uci in shuffle[:-1]:
            state = await self.service.make_move(game_id, uci)
            self.assertNotIn("error", state)
        self.assertIs(state["is_over"], False)

        drawn = await self.service.make_move(game_id, shuffle[-1])
        self.assertIs(drawn["is_over"], True)
        self.assertEqual(drawn["termination"], "threefold_repetition")
        self.assertEqual(drawn["result"], "1/2-1/2")
        self.assertEqual(drawn["legal_moves"], [])
        rejected = await self.service.make_move(game_id, "g1f3")
        self.assertEqual(rejected.pop("error")["code"], "game_over")
        self.assertEqual(rejected, drawn)

    async def test_fifty_move_rule_ends_the_game_after_one_hundred_quiet_halfmoves(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        moves = quiet_moves_without_repetition(100)
        for uci in moves[:-1]:
            state = await self.service.make_move(game_id, uci)
            self.assertNotIn("error", state)
        self.assertIs(state["is_over"], False)

        drawn = await self.service.make_move(game_id, moves[-1])
        self.assertIs(drawn["is_over"], True)
        self.assertEqual(drawn["termination"], "fifty_moves")
        self.assertEqual(drawn["result"], "1/2-1/2")

    async def test_promotion_requires_a_piece_and_accepts_underpromotion(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        for uci in ("a2a4", "h7h5", "a4a5", "h5h4", "a5a6", "h4h3", "a6b7", "h3g2"):
            state = await self.service.make_move(game_id, uci)
            self.assertNotIn("error", state)

        moves = {move for move in state["legal_moves"] if move.startswith("b7a8")}
        self.assertEqual(moves, {"b7a8q", "b7a8r", "b7a8b", "b7a8n"})
        rejected = await self.service.make_move(game_id, "b7a8")
        self.assertEqual(rejected.pop("error")["code"], "invalid_move")
        self.assertEqual(rejected, state)

        promoted = await self.service.make_move(game_id, "b7a8n")
        self.assertEqual(promoted["history"][-1], "bxa8=N")
        self.assertEqual(chess.Board(promoted["fen"]).piece_at(chess.A8), chess.Piece.from_symbol("N"))

    async def test_en_passant_removes_the_captured_pawn(self) -> None:
        game_id = (await self.service.start_game())["game_id"]
        for uci in ("e2e4", "a7a6", "e4e5", "d7d5"):
            state = await self.service.make_move(game_id, uci)
            self.assertNotIn("error", state)

        self.assertIn("e5d6", state["legal_moves"])
        self.assertEqual(chess.Board(state["fen"]).ep_square, chess.D6)
        captured = await self.service.make_move(game_id, "e5d6")
        board = chess.Board(captured["fen"])
        self.assertEqual(captured["history"][-1], "exd6")
        self.assertIsNone(board.piece_at(chess.D5))
        self.assertEqual(board.piece_at(chess.D6), chess.Piece.from_symbol("P"))
