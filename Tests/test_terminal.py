import os
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from Game.model import Game, GameStatus
from Game.terminal import read_command, render_rows, run_terminal


TERMINAL_LAYOUT = (
    "#####",
    "#L*I#",
    "#...#",
    "#I..#",
    "#####",
)


def quiet(game: Game) -> None:
    game._move_insects = lambda: None


def _wall_cells(game: Game) -> int:
    return sum(cell.wall for row in game.grid for cell in row)


class TerminalTests(unittest.TestCase):
    def test_idle_terminal_keeps_advancing_until_turn_limit(self) -> None:
        game = Game(seed=1, layout=TERMINAL_LAYOUT, max_turns=2)
        quiet(game)
        with patch("Game.terminal.read_command", side_effect=("x", "x")):
            with redirect_stdout(StringIO()):
                run_terminal(game)
        self.assertEqual(game.turns, 2)
        self.assertEqual(game.status, GameStatus.LOST_TIME)

    def test_terminal_eof_quits_cleanly(self) -> None:
        game = Game(seed=1, layout=TERMINAL_LAYOUT)
        with patch("Game.terminal.read_command", return_value="m"):
            with redirect_stdout(StringIO()):
                run_terminal(game)
        self.assertEqual(game.status, GameStatus.QUIT)

    def test_ctrl_c_quits_without_traceback(self) -> None:
        game = Game(seed=1, layout=TERMINAL_LAYOUT)
        with patch("Game.terminal.read_command", side_effect=KeyboardInterrupt):
            with redirect_stdout(StringIO()):
                run_terminal(game)
        self.assertEqual(game.status, GameStatus.QUIT)
        self.assertIn("Ctrl+C", game.message)

    def test_links_are_drawn_between_the_two_cells_they_separate(self) -> None:
        game = Game(seed=1, layout=TERMINAL_LAYOUT)
        game.wall_edges = {((1, 1), (1, 2)), ((1, 3), (2, 3))}
        rows = render_rows(game)
        # La case (ligne, colonne) est dessinée en (2 * ligne + 1, 2 * colonne + 1).
        self.assertEqual(rows[3][4], "#")  # entre (1, 1) et (1, 2)
        self.assertEqual(rows[4][7], "#")  # entre (1, 3) et (2, 3)
        self.assertEqual(sum(row[1:-1].count("#") for row in rows[1:-1] if row), 2 + _wall_cells(game))

    def test_read_command_handles_input_and_eof(self) -> None:
        read_fd, write_fd = os.pipe()
        try:
            with os.fdopen(read_fd, "r") as input_stream:
                with patch("Game.terminal.sys.stdin", input_stream):
                    os.write(write_fd, b"d\n")
                    os.close(write_fd)
                    self.assertEqual(read_command(0.1), "d")
                    self.assertEqual(read_command(0.1), "m")
        finally:
            try:
                os.close(write_fd)
            except OSError:
                pass


if __name__ == "__main__":
    unittest.main()