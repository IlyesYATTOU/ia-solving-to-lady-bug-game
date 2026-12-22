import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from Game.agent import (
    GENOME_LENGTH,
    random_genome,
    run_random_genome,
    ACTION_COMMANDS,
    astar_agent,
    genotype_agent,
    make_agent,
    play_actions,
    play_astar,
)
from Game.model import Game, GameStatus


SMALL_LAYOUT = (
    "#######",
    "#L*...#",
    "#..O..#",
    "#..*..#",
    "#....I#",
    "#I....#",
    "#######",
)


class ActionMappingTests(unittest.TestCase):
    def test_actions_map_to_directions_and_wait(self) -> None:
        self.assertEqual(ACTION_COMMANDS, {0: "z", 1: "s", 2: "q", 3: "d", 4: "x"})


class GenotypeAgentTests(unittest.TestCase):
    def test_returns_one_command_per_tick_then_waits(self) -> None:
        agent = genotype_agent([0, 3, 4])
        game = Game(seed=1)
        self.assertEqual([agent(game) for _ in range(5)], ["z", "d", "x", "x", "x"])

    def test_rejects_invalid_actions_at_creation(self) -> None:
        for action in (5, -1, "z"):
            with self.subTest(action=action):
                with self.assertRaises(ValueError):
                    genotype_agent([0, action])


class AstarAgentTests(unittest.TestCase):
    def test_always_returns_the_precomputed_command(self) -> None:
        agent = astar_agent([2])
        game = Game(seed=1)
        self.assertEqual([agent(game) for _ in range(3)], ["q", "q", "q"])

    def test_rejects_lists_that_are_not_one_action(self) -> None:
        for actions in ([], [0, 1]):
            with self.subTest(actions=actions):
                with self.assertRaises(ValueError):
                    astar_agent(actions)


class MakeAgentTests(unittest.TestCase):
    def test_genotype_and_astar_names_select_the_agent(self) -> None:
        game = Game(layout=SMALL_LAYOUT)
        self.assertEqual(make_agent("genotype", [3])(game), "d")
        self.assertEqual(make_agent("astar", [2])(game), "q")

    def test_unknown_algorithm_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            make_agent("minimax", [0])


class PlayActionsTests(unittest.TestCase):
    def test_moves_follow_the_action_numbers(self) -> None:
        game = Game(layout=SMALL_LAYOUT)
        play_actions(game, [3, 1])  # droite puis bas
        self.assertEqual(game.player, (2, 2))
        self.assertEqual(game.turns, 2)

    def test_wait_action_keeps_the_player_in_place(self) -> None:
        game = Game(layout=SMALL_LAYOUT)
        play_actions(game, [4])
        self.assertEqual(game.player, (1, 1))
        self.assertEqual(game.turns, 1)

    def test_returns_the_same_game_object(self) -> None:
        game = Game(seed=1)
        self.assertIs(play_actions(game, [4, 4]), game)

    def test_invalid_action_raises_value_error(self) -> None:
        for action in (5, -1, "z"):
            with self.subTest(action=action):
                game = Game(seed=1)
                with self.assertRaises(ValueError):
                    play_actions(game, [action])
                self.assertEqual(game.turns, 0)

    def test_remaining_actions_are_ignored_once_the_game_is_over(self) -> None:
        game = Game(layout=SMALL_LAYOUT, max_turns=2)
        play_actions(game, [4, 4, 4, 4])
        self.assertEqual(game.status, GameStatus.LOST_TIME)
        self.assertEqual(game.turns, 2)

    def test_empty_sequence_changes_nothing(self) -> None:
        game = Game(seed=1)
        play_actions(game, [])
        self.assertEqual(game.turns, 0)
        self.assertEqual(game.status, GameStatus.PLAYING)


class PlayAstarTests(unittest.TestCase):
    def test_plays_one_turn_with_the_single_action(self) -> None:
        game = Game(layout=SMALL_LAYOUT)
        play_astar(game, [3])
        self.assertEqual(game.player, (1, 2))
        self.assertEqual(game.turns, 1)

    def test_rejects_lists_that_are_not_one_action(self) -> None:
        for actions in ([], [0, 1]):
            with self.subTest(actions=actions):
                game = Game(seed=1)
                with self.assertRaises(ValueError):
                    play_astar(game, actions)
                self.assertEqual(game.turns, 0)

    def test_does_nothing_once_the_game_is_over(self) -> None:
        game = Game(layout=SMALL_LAYOUT, max_turns=1)
        play_astar(game, [4])
        play_astar(game, [3])
        self.assertEqual(game.turns, 1)
        self.assertEqual(game.player, (1, 1))


class RandomGenomeTests(unittest.TestCase):
    def test_random_genome_has_300_actions_between_0_and_4(self) -> None:
        genome = random_genome()
        self.assertEqual(len(genome), GENOME_LENGTH)
        self.assertEqual(GENOME_LENGTH, 300)
        self.assertTrue(all(action in range(5) for action in genome))

    def test_same_seed_gives_the_same_game(self) -> None:
        first_game, first_genome = run_random_genome(seed=7)
        second_game, second_genome = run_random_genome(seed=7)
        self.assertEqual(first_genome, second_genome)
        self.assertEqual(first_game.score, second_game.score)
        self.assertEqual(first_game.player, second_game.player)

    def test_run_plays_the_genome_and_stops_at_most_300_turns(self) -> None:
        game, genome = run_random_genome(seed=3)
        self.assertEqual(len(genome), 300)
        self.assertLessEqual(game.turns, 300)
        self.assertNotEqual(game.status, GameStatus.PLAYING)


if __name__ == "__main__":
    unittest.main()
