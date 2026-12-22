import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from Game.agent import GENOME_LENGTH, play_actions, random_genome


@unittest.skipUnless(importlib.util.find_spec("numpy"), "numpy n'est pas installé")
class GeneticTests(unittest.TestCase):
    def test_simulation_matches_play_actions_for_the_saved_genome(self) -> None:
        from IA.Genetique.GA import load_best_genome, new_game, simulate_solution

        genome = load_best_genome()
        self.assertEqual(len(genome), GENOME_LENGTH)
        summary = simulate_solution(genome)
        game = play_actions(new_game(), genome)
        self.assertEqual(
            (summary.status, summary.turns, summary.lives, summary.flowers_left),
            (game.status, game.turns, game.lives, game.flowers_left),
        )

    def test_guided_mutation_changes_the_child_but_not_the_parent(self) -> None:
        from IA.Genetique.GA import guided_mutation, simulate_solution

        parent = random_genome()
        copy = list(parent)
        child = guided_mutation(parent, simulate_solution(parent))
        self.assertEqual(parent, copy)
        self.assertEqual(len(child), len(parent))
        self.assertNotEqual(list(child), parent)


if __name__ == "__main__":
    unittest.main()
