"""Tests for the chess game model."""

from datetime import date
import unittest
from unittest.mock import patch

import chess

from your_move.model.game import Game
from your_move.model.game_error import GameOverError, InvalidFenError, InvalidMoveError, InvalidSideError


class GameTests(unittest.TestCase):
    def test_pgn_date_is_the_day_the_game_started(self) -> None:
        with patch("your_move.model.game.date") as fake_date:
            fake_date.today.return_value = date(2026, 12, 8)
            game = Game("test-game")
        self.assertIn('[Date "2026.12.08"]', game.get_pgn())

    def test_record_rebuilds_the_same_game(self) -> None:
        fen = "rnbqkbnr/pppp1ppp/8/8/4Pp2/8/PPPP2PP/RNBQKBNR w KQkq - 0 3"  # King's Gambit Accepted
        with patch("your_move.model.game.date") as fake_date:
            fake_date.today.return_value = date(2026, 12, 8)
            game = Game("test-game", fen)
        for uci in ("g1f3", "g7g5", "h2h4"):
            game.make_move(uci)
        game.resign("black")

        rebuilt = Game.from_record(game.to_record())

        self.assertEqual(rebuilt.to_record(), game.to_record())
        self.assertEqual(rebuilt.get_fen(), game.get_fen())
        self.assertEqual(rebuilt.get_history(), ["Nf3", "g5", "h4"])
        self.assertEqual((rebuilt.get_result(), rebuilt.get_termination()), ("1-0", "resignation"))
        self.assertEqual(rebuilt.get_pgn(), game.get_pgn())

    def test_initial_state(self) -> None:
        game = Game("test-game")

        self.assertEqual(game.game_id, "test-game")
        self.assertFalse(game.is_over())
        self.assertIsNone(game.get_termination())
        self.assertEqual(game.get_turn(), "white")
        self.assertEqual(game.get_fen(), chess.STARTING_FEN)
        self.assertEqual(game.get_history(), [])
        self.assertIn("e2e4", game.get_legal_moves())

    def test_legal_move_updates_state(self) -> None:
        game = Game("test-game")

        self.assertIsNone(game.make_move("e2e4"))
        self.assertEqual(game.get_history(), ["e4"])
        self.assertIn("e7e5", game.get_legal_moves())
        self.assertNotIn("e2e4", game.get_legal_moves())
        self.assertEqual(game.get_turn(), "black")

    def test_illegal_move_is_rejected_without_state_change(self) -> None:
        game = Game("test-game")
        game.make_move("e2e4")
        fen_before = game.get_fen()
        history_before = game.get_history()

        with self.assertRaises(InvalidMoveError):
            game.make_move("e7e4")

        self.assertEqual(game.get_fen(), fen_before)
        self.assertEqual(game.get_history(), history_before)

    def test_is_over_after_checkmate(self) -> None:
        game = Game("test-game")
        for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):
            game.make_move(uci)

        self.assertTrue(game.is_over())
        self.assertEqual(game.get_termination(), "checkmate")

    def test_malformed_and_null_moves_leave_state_unchanged(self) -> None:
        game = Game("test-game")
        for uci in ("e2e", "0000"):
            with self.subTest(uci=uci):
                with self.assertRaises(InvalidMoveError):
                    game.make_move(uci)
                self.assertEqual(game.get_fen(), chess.STARTING_FEN)
                self.assertEqual(game.get_history(), [])

    def test_malformed_and_illegal_fens_are_rejected(self) -> None:
        for fen in ("not a fen", "8/8/8/8/8/8/8/K7 w - - 0 1"):
            with self.subTest(fen=fen), self.assertRaises(InvalidFenError):
                Game("test-game", fen)

    def test_resigning_needs_a_valid_side_and_ends_the_game(self) -> None:
        game = Game("test-game")
        with self.assertRaises(InvalidSideError):
            game.resign("red")

        game.resign("white")
        with self.assertRaises(GameOverError):
            game.make_move("e2e4")
        with self.assertRaises(GameOverError):
            game.resign("black")

    def test_accepts_castling_notation_normalized_by_the_parser(self) -> None:
        game = Game("test-game")
        for uci in ("g1f3", "g8f6", "g2g3", "g7g6", "f1g2", "f8g7"):
            game.make_move(uci)

        game.make_move("e1h1")

        self.assertEqual(game.get_history()[-1], "O-O")

    def test_captures_and_material_follow_en_passant_and_promotions(self) -> None:
        game = Game("test-game")
        self.assertEqual((game.get_captured(), game.get_material()), ({"white": [], "black": []}, 0))
        # Black takes en passant on d3, then both sides promote while capturing.
        for uci in ("e2e4", "d7d5", "e4d5", "c7c6", "d5c6", "e7e5", "c6b7", "e5e4", "d2d4", "e4d3", "b7a8q", "d3c2", "a8b8"):
            game.make_move(uci)
        self.assertEqual(game.get_captured(), {"white": ["r", "n", "p", "p", "p"], "black": ["P", "P"]})
        self.assertEqual(game.get_material(), 17)

        game.make_move("c2d1q")
        self.assertEqual(game.get_captured()["black"], ["Q", "P", "P"])
        self.assertEqual(game.get_material(), 0)

        rebuilt = Game.from_record(game.to_record())
        self.assertEqual((rebuilt.get_captured(), rebuilt.get_material()), (game.get_captured(), game.get_material()))

    def test_material_counts_an_uneven_start_with_nothing_captured(self) -> None:
        game = Game("test-game", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR w KQkq - 0 1")
        self.assertEqual((game.get_captured(), game.get_material()), ({"white": [], "black": []}, -9))

    def test_castling_captures_nothing(self) -> None:
        game = Game("test-game", "4k3/8/8/8/8/8/8/4K2R w K - 0 1")
        game.make_move("e1h1")
        self.assertEqual(game.get_captured(), {"white": [], "black": []})


if __name__ == "__main__":
    unittest.main()
