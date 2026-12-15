"""Tests for the in-memory chess game state."""

from datetime import date
import unittest
from unittest.mock import patch

import chess

from your_move.model.game import Game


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

        with self.assertRaises(chess.IllegalMoveError):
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
        for uci, error in (
            ("e2e", chess.InvalidMoveError),
            ("0000", ValueError),
        ):
            with self.subTest(uci=uci):
                with self.assertRaises(error):
                    game.make_move(uci)
                self.assertEqual(game.get_fen(), chess.STARTING_FEN)
                self.assertEqual(game.get_history(), [])

    def test_accepts_castling_notation_normalized_by_the_parser(self) -> None:
        game = Game("test-game")
        for uci in ("g1f3", "g8f6", "g2g3", "g7g6", "f1g2", "f8g7"):
            game.make_move(uci)

        game.make_move("e1h1")

        self.assertEqual(game.get_history()[-1], "O-O")


if __name__ == "__main__":
    unittest.main()
