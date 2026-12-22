import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from Game.layout import turnstile_edges
from Game.model import Bonus, Game, GameStatus
from Game.state import get_state


SMALL_LAYOUT = (
    "#######",
    "#L*...#",
    "#..O..#",
    "#..*..#",
    "#....I#",
    "#I....#",
    "#######",
)


def quiet(game: Game) -> None:
    game._move_insects = lambda: None


class GameModelTests(unittest.TestCase):
    def test_default_game_starts_with_expected_limits_and_one_insect(self) -> None:
        game = Game(seed=4)
        self.assertEqual(game.lives, 3)
        self.assertEqual(game.max_turns, 300)
        self.assertEqual(len(game.insects), 1)
        self.assertGreater(game.flowers_left, 0)
        self.assertEqual((game.width, game.height), (11, 11))
        self.assertEqual(len(game.turnstiles), 20)
        self.assertEqual(game.player_start, (10, 5))
        signature = hashlib.sha256(
            repr((
                tuple(sorted(game.wall_edges)),
                tuple((gate.pivot, gate.orientation) for gate in game.turnstiles),
            )).encode()
        ).hexdigest()
        self.assertEqual(
            signature,
            "7b735dbf932ae2b3e619e7d7aaac16ba9c9829d43b31c7188f92ec65e10e5971",
        )

    def test_every_default_node_is_connected_around_static_walls(self) -> None:
        game = Game(seed=4)
        reached = {game.player_start}
        pending = [game.player_start]
        while pending:
            row, col = pending.pop()
            for neighbor in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
                if not game.in_bounds(neighbor):
                    continue
                edge = tuple(sorted(((row, col), neighbor)))
                if edge not in game.wall_edges and neighbor not in reached:
                    reached.add(neighbor)
                    pending.append(neighbor)
        self.assertEqual(len(reached), game.width * game.height)

    def test_turnstiles_do_not_overlap_pink_walls_in_either_orientation(self) -> None:
        game = Game(seed=4)
        for turnstile in game.turnstiles:
            original = turnstile.orientation
            for orientation in ("horizontal", "vertical"):
                turnstile.orientation = orientation
                self.assertFalse(game.wall_edges & turnstile_edges(turnstile.pivot, turnstile.orientation))
            turnstile.orientation = original

    def test_wait_consumes_a_turn_and_invalid_command_does_not(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(game)
        with self.assertRaises(ValueError):
            game.step("?")
        self.assertEqual(game.turns, 0)
        game.step("x")
        self.assertEqual(game.turns, 1)

    def test_wall_blocks_movement_but_the_turn_is_used(self) -> None:
        layout = ("#####", "#L#I#", "#...#", "#I..#", "#####")
        game = Game(seed=1, layout=layout)
        quiet(game)
        game.step("d")
        self.assertEqual(game.player, (1, 1))
        self.assertEqual(game.turns, 1)

    def test_pink_wall_edge_cannot_be_crossed(self) -> None:
        game = Game(seed=1)
        quiet(game)
        actors = {game.player, *game.insects}
        source, destination = next(
            edge for edge in game.wall_edges
            if not set(edge) & actors
            and game.blocking_turnstile(*edge) is None
        )
        game.player = source
        command = "d" if source[0] == destination[0] else "s"
        game.step(command)
        self.assertEqual(game.player, source)
        self.assertIn("Mur rose", game.message)

    def test_flower_scores_ten_and_last_flower_wins_with_bonus(self) -> None:
        layout = ("#####", "#L*I#", "#...#", "#I..#", "#####")
        game = Game(seed=1, layout=layout)
        quiet(game)
        game.step("d")
        self.assertEqual(game.score, 110)
        self.assertEqual(game.status, GameStatus.WON)

    def test_collision_removes_fifty_points_and_resets_positions_only(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(game)
        original_flowers = game.flowers_left
        game.player = game.insects[0]
        insects_before = list(game.insects)
        game.step("x")
        self.assertEqual(game.lives, 2)
        self.assertEqual(game.score, -50)
        self.assertEqual(game.multiplier, 2)
        self.assertEqual(game.player, game.player_start)
        self.assertEqual(game.insects, insects_before)
        self.assertEqual(game.flowers_left, original_flowers)

    def test_third_collision_ends_the_game(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(game)
        for expected_lives in (2, 1, 0):
            game.player = game.insects[0]
            game.step("x")
            self.assertEqual(game.lives, expected_lives)
        self.assertEqual(game.status, GameStatus.LOST_LIVES)
        self.assertEqual(game.score, -150)

    def test_blue_heart_increases_multiplier(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        game.turns = 18
        game.grid[1][2].bonus = Bonus("heart")
        game._collect((1, 2))
        self.assertEqual(game.multiplier, 2)
        self.assertEqual(game.score, 110)

    def test_completing_extra_awards_a_life(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        game.turns = 2
        for letter in "EXTRA":
            game._collect((1, 1))
            game.grid[1][1].bonus = Bonus("letter", letter, "EXTRA")
            game._collect((1, 1))
        self.assertEqual(game.lives, 4)
        self.assertFalse(game.extra_letters)

    def test_completing_special_awards_a_life_in_single_player_mode(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        game.turns = 46
        for letter in "SPECIAL":
            game.grid[1][1].bonus = Bonus("letter", letter, "SPECIAL")
            game._collect((1, 1))
        self.assertEqual(game.lives, 4)
        self.assertFalse(game.special_letters)

    def test_bonus_colors_follow_the_approximate_arcade_timing(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        game.turns = 1
        self.assertEqual(game.circle_color, "red")
        game.turns = 2
        self.assertEqual(game.circle_color, "yellow")
        game.turns = 18
        self.assertEqual(game.circle_color, "blue")
        game.turns = 46
        self.assertEqual(game.circle_color, "red")

    def test_pursuer_chooses_a_shortest_path_step(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        # Cible à 2 pas : l'insecte avance d'une case vers elle.
        self.assertEqual(game._shortest_step((4, 5), (2, 5)), (3, 5))

    def test_pursuer_ignores_a_goal_beyond_its_range(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        # Cible à 7 pas, au-delà de PURSUIT_RANGE : pas de poursuite.
        self.assertIsNone(game._shortest_step((4, 5), (1, 1)))

    def test_every_insect_pursues_a_nearby_ladybug(self) -> None:
        game = Game(seed=4)
        game.player = (10, 5)
        game.insects = [(10, 3), (10, 7), (10, 3), (10, 7)]
        game.turns = 2
        game._move_insects()
        self.assertEqual(game.insects, [(10, 4), (10, 6), (10, 4), (10, 6)])

    def test_turnstile_rotates_on_perpendicular_crossing_from_both_sides(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(game)
        turnstile = game.turnstiles[0]
        self.assertEqual(turnstile.orientation, "horizontal")

        game.player = (2, 2)
        game.step("d")
        self.assertEqual(turnstile.orientation, "horizontal")

        north_game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(north_game)
        north_gate = north_game.turnstiles[0]
        north_game.player = (2, 3)
        north_game.grid[3][3].flower = False
        flowers_before = north_game.flowers_left
        north_game.step("s")
        self.assertEqual(north_game.player, (3, 3))
        self.assertEqual(north_gate.orientation, "vertical")
        self.assertEqual(north_game.flowers_left, flowers_before)

        south_game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(south_game)
        south_gate = south_game.turnstiles[0]
        south_game.player = (3, 3)
        south_game.grid[3][3].flower = False
        south_game.step("z")
        self.assertEqual(south_game.player, (2, 3))
        self.assertEqual(south_gate.orientation, "vertical")

    def test_turn_limit_ends_the_game(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT, max_turns=1)
        quiet(game)
        game.step("x")
        self.assertEqual(game.status, GameStatus.LOST_TIME)

    def test_quit_does_not_consume_a_turn(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        game.step("m")
        self.assertEqual(game.status, GameStatus.QUIT)
        self.assertEqual(game.turns, 0)


class LevelOneRulesTests(unittest.TestCase):
    def test_skull_mark_destroys_the_ladybug(self) -> None:
        game = Game(seed=4)
        quiet(game)
        game.player = (4, 1)  # tête de mort sur le niveau 1
        game.step("x")
        self.assertEqual(game.lives, 2)
        self.assertEqual(game.player, game.player_start)

    def test_new_insect_leaves_the_centre_at_regular_intervals(self) -> None:
        game = Game(seed=4)
        quiet(game)
        game.turns = 74
        game.step("x")
        self.assertEqual(len(game.insects), 2)

    def test_vegetable_scores_once_per_appearance(self) -> None:
        game = Game(seed=4)
        game.turns = 60
        self.assertTrue(game.vegetable_visible)
        game._collect(game.vegetable_position)
        self.assertFalse(game.vegetable_visible)
        self.assertEqual(game.score, 100)

    def test_border_timer_empties_with_turns(self) -> None:
        game = Game(seed=4)
        self.assertEqual(game.time_fraction, 1.0)
        game.turns = game.max_turns // 2
        self.assertAlmostEqual(game.time_fraction, 0.5, places=2)


class GetStateTests(unittest.TestCase):
    def test_state_exposes_positions_and_legal_moves(self) -> None:
        game = Game(seed=4)
        state = get_state(game)
        self.assertEqual(state["player"], game.player_start)
        self.assertEqual(state["insects"], [game.insects[0]])
        self.assertEqual(state["lives"], 3)
        self.assertEqual(len(state["turnstiles"]), 20)
        self.assertIsInstance(state["turnstiles"][0], dict)
        self.assertTrue(set(state["legal_moves"]) <= set("zsqd"))
        self.assertGreater(len(state["legal_moves"]), 0)
        self.assertIsInstance(state["legal_moves"], list)

    def test_state_is_a_snapshot_not_a_live_view(self) -> None:
        game = Game(seed=4, layout=SMALL_LAYOUT)
        quiet(game)
        before = get_state(game)
        game.step("d")
        self.assertNotEqual(before["player"], get_state(game)["player"])
        self.assertEqual(before["player"], game.player_start)


if __name__ == "__main__":
    unittest.main()