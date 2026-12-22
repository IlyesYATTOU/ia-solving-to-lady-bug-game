import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from Game.layout import edge_key
from Game.model import Game
from IA.Astar.Astar import Distances, candidate_moves, plan


LAYOUT = (
    "#######",
    "#L.*..#",
    "#.###.#",
    "#.....#",
    "#....I#",
    "#I....#",
    "#######",
)


class DistancesTests(unittest.TestCase):
    def test_distances_cover_the_board_and_go_around_walls(self) -> None:
        distances = Distances(Game(layout=LAYOUT)).from_cell((1, 1))
        self.assertEqual(distances[(1, 1)], 0)
        self.assertEqual(distances[(1, 3)], 2)
        self.assertEqual(distances[(3, 3)], 4)
        self.assertNotIn((2, 3), distances)

    def test_pink_walls_are_not_crossed(self) -> None:
        game = Game(layout=LAYOUT)
        game.wall_edges = {edge_key((1, 1), (1, 2))}
        self.assertEqual(Distances(game).from_cell((1, 1))[(1, 2)], 11)


class PlanTests(unittest.TestCase):
    def test_candidate_moves_exclude_walls_and_keep_waiting(self) -> None:
        game = Game(layout=LAYOUT)
        self.assertEqual(candidate_moves(game), ["s", "d", "x"])
        game.wall_edges = {edge_key((1, 1), (1, 2))}
        self.assertEqual(candidate_moves(game), ["s", "x"])

    def test_plan_heads_for_the_flower_without_changing_the_game(self) -> None:
        game = Game(seed=1, layout=LAYOUT)
        self.assertEqual(plan(game), "d")
        self.assertEqual((game.player, game.turns, game.flowers_left), ((1, 1), 0, 1))


if __name__ == "__main__":
    unittest.main()
