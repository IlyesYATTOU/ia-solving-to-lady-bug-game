"""Moteur commun du jeu Lady Bug (variante fixe du cahier des charges)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import math
import queue
import random
from typing import Iterable


Position = tuple[int, int]
Direction = tuple[int, int]
Edge = tuple[Position, Position]

MOVES: dict[str, Direction] = {
    "z": (-1, 0),
    "s": (1, 0),
    "q": (0, -1),
    "d": (0, 1),
}
NEIGHBORS: tuple[Direction, ...] = tuple(MOVES.values())
MAX_TURNS = 300
STARTING_LIVES = 3
MAP_ROWS = 11
MAP_COLUMNS = 11
# Règles du niveau 1 de l'arcade : nouveaux insectes qui sortent du centre,
# têtes de mort et légume qui apparaît à intervalles réguliers.
MAX_INSECTS = 4
INSECT_RELEASE_INTERVAL = 75  # 4 insectes au total sur les 300 tours
INSECT_PAUSE_TURNS = 6  # après une mort, les insectes restent immobiles un court instant
INSECT_MOVE_INTERVAL = 2  # les insectes ne bougent qu'un tour sur deux
VEGETABLE_TURNS = (60, 130, 200, 250)
VEGETABLE_VALUES = (100, 300, 1000, 5000)
VEGETABLE_DURATION = 40


class GameStatus(str, Enum):
    PLAYING = "playing"
    WON = "won"
    LOST_LIVES = "lost_lives"
    LOST_TIME = "lost_time"
    QUIT = "quit"


@dataclass
class Bonus:
    kind: str
    letter: str = ""
    word: str = ""


@dataclass
class Cell:
    wall: bool = False
    flower: bool = False
    bonus: Bonus | None = None
    skull: bool = False


@dataclass
class Turnstile:
    pivot: Position
    orientation: str


DEFAULT_TURNSTILES = (
    ((0, 1), "horizontal"),
    ((0, 8), "horizontal"),
    ((1, 3), "horizontal"),
    ((1, 6), "horizontal"),
    ((2, 2), "horizontal"),
    ((2, 7), "horizontal"),
    ((3, 3), "horizontal"),
    ((3, 6), "horizontal"),
    ((8, 3), "horizontal"),
    ((8, 6), "horizontal"),
    ((9, 1), "horizontal"),
    ((9, 8), "horizontal"),
    ((2, 0), "vertical"),
    ((2, 9), "vertical"),
    ((5, 2), "vertical"),
    ((5, 7), "vertical"),
    ((6, 1), "vertical"),
    ((6, 3), "vertical"),
    ((6, 6), "vertical"),
    ((6, 8), "vertical"),
)
DEFAULT_BONUS_POSITIONS = (
    (4, 4), (4, 6), (5, 5),
    (0, 4), (0, 6), (2, 2), (2, 8), (3, 1), (3, 9),
    (6, 0), (6, 10), (7, 3), (7, 7), (9, 2), (9, 8),
)
DEFAULT_SKULL_POSITIONS = ((4, 1), (4, 9))
DEFAULT_VEGETABLE_POSITION = (7, 5)

DEFAULT_HORIZONTAL_WALLS = (
    "..........",
    "P.P.PP.P.P",
    "..........",
    ".P..PP..P.",
    "..P....P..",
    ".P.PPPP.P.",
    "P........P",
    "P.P.PP.P.P",
    "..........",
    "P...PP...P",
    "..........",
)
DEFAULT_VERTICAL_WALLS = (
    "....P.P....",
    ".P.......P.",
    "....P.P....",
    ".P.......P.",
    ".P.......P.",
    ".....P.....",
    "...........",
    ".P..P.P..P.",
    ".PP.....PP.",
    "...P...P...",
)


def _edge_key(first: Position, second: Position) -> Edge:
    return (first, second) if first < second else (second, first)


def _build_default_layout() -> tuple[str, ...]:
    rows = [["*"] * MAP_COLUMNS for _ in range(MAP_ROWS)]
    rows[4][2] = "I"
    rows[5][5] = "I"
    rows[10][5] = "L"
    for (row, col), _orientation in DEFAULT_TURNSTILES:
        rows[row][col] = "O"
    return tuple("".join(row) for row in rows)


def _build_default_wall_edges() -> frozenset[Edge]:
    edges: set[Edge] = set()
    for row, links in enumerate(DEFAULT_HORIZONTAL_WALLS):
        for col, symbol in enumerate(links):
            if symbol == "P":
                edges.add(_edge_key((row, col), (row, col + 1)))
    for row, links in enumerate(DEFAULT_VERTICAL_WALLS):
        for col, symbol in enumerate(links):
            if symbol == "P":
                edges.add(_edge_key((row, col), (row + 1, col)))

    for (row, col), _orientation in DEFAULT_TURNSTILES:
        swept_edges = (
            _edge_key((row, col), (row + 1, col)),
            _edge_key((row, col + 1), (row + 1, col + 1)),
            _edge_key((row, col), (row, col + 1)),
            _edge_key((row + 1, col), (row + 1, col + 1)),
        )
        edges.difference_update(swept_edges)

    return frozenset(edges)


DEFAULT_LAYOUT = _build_default_layout()
DEFAULT_WALL_EDGES = _build_default_wall_edges()


class Game:
    """État et règles d'une partie, indépendants du terminal et de Tkinter."""

    def __init__(
        self,
        seed: int | None = None,
        layout: Iterable[str] = DEFAULT_LAYOUT,
        max_turns: int = MAX_TURNS,
    ) -> None:
        rows = tuple(layout)
        if not rows or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("Le labyrinthe doit être rectangulaire et non vide.")
        self.height = len(rows)
        self.width = len(rows[0])
        self.grid = [[Cell() for _ in range(self.width)] for _ in range(self.height)]
        self.player_start: Position | None = None
        insect_starts: list[Position] = []
        self.turnstiles: list[Turnstile] = []
        self._uses_default_layout = rows == DEFAULT_LAYOUT
        self.wall_edges = set(DEFAULT_WALL_EDGES if self._uses_default_layout else ())
        default_orientations = dict(DEFAULT_TURNSTILES) if self._uses_default_layout else {}

        for row_index, row in enumerate(rows):
            for col_index, symbol in enumerate(row):
                cell = self.grid[row_index][col_index]
                cell.wall = symbol == "#"
                cell.flower = symbol == "*"
                position = (row_index, col_index)
                if symbol == "L":
                    self.player_start = position
                elif symbol == "I":
                    insect_starts.append(position)
                elif symbol == "O":
                    orientation = default_orientations.get(position, "horizontal")
                    turnstile = Turnstile(position, orientation)
                    if self._turnstile_edges(turnstile) is None:
                        raise ValueError("Le pivot du tourniquet doit avoir deux cases libres sur son axe.")
                    self.turnstiles.append(turnstile)
                elif symbol not in "#.* ":
                    raise ValueError(f"Symbole de labyrinthe inconnu: {symbol!r}")

        if self.player_start is None or len(insect_starts) != 2:
            raise ValueError("Le labyrinthe doit contenir L et exactement deux I.")
        if self._uses_default_layout:
            for turnstile in self.turnstiles:
                original_orientation = turnstile.orientation
                for orientation in ("horizontal", "vertical"):
                    turnstile.orientation = orientation
                    if self.wall_edges.intersection(self._turnstile_edges(turnstile) or ()):
                        raise ValueError("Un tourniquet ne peut pas recouvrir un mur rose.")
                turnstile.orientation = original_orientation
        self.insect_starts = (insect_starts[0], insect_starts[1])
        self.max_turns = max_turns
        self.rng = random.Random(seed)
        self.lives = STARTING_LIVES
        self.score = 0
        self.turns = 0
        self.multiplier = 1
        self.multiplier_step = 0
        self.blue_hearts = 0
        self.special_letters: set[str] = set()
        self.extra_letters: set[str] = set()
        self.status = GameStatus.PLAYING
        self.message = "La partie commence."
        self.player = self.player_start
        # Un seul insecte au départ ; les autres sortent du centre pendant la partie.
        self.insects = list(self.insect_starts[:1]) if self._uses_default_layout else list(self.insect_starts)
        self.insect_pause = 0
        self.vegetable_position: Position | None = None
        self._vegetable_eaten_index: int | None = None
        self._place_official_bonuses()
        if self._uses_default_layout:
            self._place_skulls_and_vegetable()

    def _place_skulls_and_vegetable(self) -> None:
        for position in DEFAULT_SKULL_POSITIONS:
            row, col = position
            self.grid[row][col].flower = False
            self.grid[row][col].skull = True
        row, col = DEFAULT_VEGETABLE_POSITION
        self.grid[row][col].flower = False
        self.vegetable_position = DEFAULT_VEGETABLE_POSITION

    def vegetable_index(self) -> int | None:
        """Indice de l'apparition du légume en cours, ou None si aucun n'est visible."""
        for index, start in enumerate(VEGETABLE_TURNS):
            if start <= self.turns < start + VEGETABLE_DURATION:
                return index
        return None

    @property
    def vegetable_visible(self) -> bool:
        index = self.vegetable_index()
        return index is not None and self._vegetable_eaten_index != index

    @property
    def time_fraction(self) -> float:
        """Part du temps restant (1.0 au départ, 0.0 à la fin), affichée par la bordure."""
        return max(0.0, 1.0 - self.turns / self.max_turns)

    def _place_official_bonuses(self) -> None:
        """Ajoute les cercles et lettres sur des cases libres prédéfinies."""
        occupants = {self.player_start, *self.insect_starts}
        candidates = list(DEFAULT_BONUS_POSITIONS) if self._uses_default_layout else []
        if not self._uses_default_layout:
            candidates.extend(
                (row, col)
                for row in range(self.height)
                for col in range(self.width)
            )
        candidates = list(dict.fromkeys(
            pos for pos in candidates
            if self.in_bounds(pos)
            and not self.grid[pos[0]][pos[1]].wall
            and pos not in occupants
            and pos not in {turnstile.pivot for turnstile in self.turnstiles}
            and (self._uses_default_layout or not self.grid[pos[0]][pos[1]].flower)
        ))
        bonuses = [Bonus("heart") for _ in range(3)]
        bonuses.extend(Bonus("letter", letter, "SPECIAL") for letter in "SPECIAL")
        bonuses.extend(Bonus("letter", letter, "EXTRA") for letter in "EXTRA")
        for position, bonus in zip(candidates, bonuses):
            row, col = position
            self.grid[row][col].flower = False
            self.grid[row][col].bonus = bonus

    @property
    def flowers_left(self) -> int:
        return sum(cell.flower for row in self.grid for cell in row)

    @property
    def circle_color(self) -> str:
        """Cycle de couleur approché en ticks de 250 ms, sans horloge murale."""
        phase = self.turns % 46
        if phase < 2:
            return "red"
        if phase < 18:
            return "yellow"
        return "blue"

    def in_bounds(self, position: Position) -> bool:
        row, col = position
        return 0 <= row < self.height and 0 <= col < self.width

    def is_open(self, position: Position) -> bool:
        return self.in_bounds(position) and not self.grid[position[0]][position[1]].wall

    def step(self, command: str) -> GameStatus:
        """Joue un tour avec z/q/s/d/x, ou quitte avec m."""
        command = command.lower().strip()
        if self.status is not GameStatus.PLAYING:
            return self.status
        if command == "m":
            self.status = GameStatus.QUIT
            self.message = "Partie quittée."
            return self.status
        if command not in (*MOVES, "x"):
            raise ValueError("Commande attendue: z, q, s, d, x ou m.")

        self.turns += 1
        if command in MOVES:
            dr, dc = MOVES[command]
            destination = (self.player[0] + dr, self.player[1] + dc)
            if self.is_open(destination) and self._player_can_cross(self.player, destination):
                self.player = destination
                self._collect(self.player)

        if self.grid[self.player[0]][self.player[1]].skull:
            self.message = "Tête de mort : la coccinelle est détruite."
            self._lose_life()
        elif self._has_collision():
            self._lose_life()
        elif self.status is GameStatus.PLAYING:
            self._adjust_insects()
            self._move_pursuers()
            if self._has_collision():
                self._lose_life()


        if self.status is GameStatus.PLAYING and self.flowers_left == 0:
            self.score += 100
            self.status = GameStatus.WON
            self.message = "Victoire : toutes les fleurs sont mangées !"
        elif self.status is GameStatus.PLAYING and self.turns >= self.max_turns:
            self.status = GameStatus.LOST_TIME
            self.message = f"Défaite : les {self.max_turns} tours sont écoulés."
        return self.status

    def _collect(self, position: Position) -> None:
        cell = self.grid[position[0]][position[1]]
        if cell.flower:
            cell.flower = False
            self.score += 10 * self.multiplier
            self.message = f"Fleur mangée : +{10 * self.multiplier} points."
        index = self.vegetable_index()
        if position == self.vegetable_position and index is not None and self._vegetable_eaten_index != index:
            self._vegetable_eaten_index = index
            value = VEGETABLE_VALUES[min(index, len(VEGETABLE_VALUES) - 1)]
            self.score += value
            self.message = f"Légume mangé : +{value} points."
        bonus = cell.bonus
        if bonus is None:
            return
        color = self.circle_color
        value = {"red": 800, "yellow": 300, "blue": 100}[color]
        self.score += value * self.multiplier
        cell.bonus = None
        if bonus.kind == "heart" and color == "blue":
            self.blue_hearts = min(3, self.blue_hearts + 1)
            self._advance_multiplier()
            self.message = f"Cœur bleu : multiplicateur x{self.multiplier}."
        elif bonus.kind == "letter":
            letters = self.special_letters if color == "red" and bonus.word == "SPECIAL" else (
                self.extra_letters if color == "yellow" and bonus.word == "EXTRA" else None
            )
            required = set(bonus.word)
            if letters is not None:
                letters.add(bonus.letter)
                if letters >= required:
                    self.lives += 1
                    letters.clear()
                    self.message = f"Mot {bonus.word} complété : +1 vie."
                else:
                    self.message = f"Lettre {bonus.letter} validée pour {bonus.word}."
            else:
                self.message = f"Lettre {bonus.letter} mangée ({color}) : +{value * self.multiplier}."

    def _turnstile_edges(self, turnstile: Turnstile) -> set[Edge] | None:
        row, col = turnstile.pivot
        if turnstile.orientation == "horizontal":
            endpoints = (
                ((row, col), (row + 1, col)),
                ((row, col + 1), (row + 1, col + 1)),
            )
        else:
            endpoints = (
                ((row, col), (row, col + 1)),
                ((row + 1, col), (row + 1, col + 1)),
            )
        if any(not self.in_bounds(position) for edge in endpoints for position in edge):
            return None
        return {_edge_key(*edge) for edge in endpoints}

    def _turnstile_blocking_edge(self, source: Position, destination: Position) -> Turnstile | None:
        edge = _edge_key(source, destination)
        for turnstile in self.turnstiles:
            if edge in (self._turnstile_edges(turnstile) or set()):
                return turnstile
        return None

    def _player_can_cross(self, source: Position, destination: Position) -> bool:
        edge = _edge_key(source, destination)
        if edge in self.wall_edges:
            self.message = "Mur rose : passage bloqué."
            return False
        turnstile = self._turnstile_blocking_edge(source, destination)
        if turnstile is None:
            return True
        turnstile.orientation = "vertical" if turnstile.orientation == "horizontal" else "horizontal"
        self.message = f"Tourniquet pivoté à la verticale." if turnstile.orientation == "vertical" else "Tourniquet pivoté à l'horizontale."
        return self._turnstile_blocking_edge(source, destination) is None

    def _walkable_neighbors(self, position: Position) -> list[Position]:
        row, col = position
        return [
            (row + dr, col + dc)
            for dr, dc in NEIGHBORS
            if self.is_open((row + dr, col + dc))
            and _edge_key(position, (row + dr, col + dc)) not in self.wall_edges
            and self._turnstile_blocking_edge(position, (row + dr, col + dc)) is None
        ]

    # Trouve le chemin le plus court entre deux positions, en limitant la distance à n.
    def _shortest_step(
        self,
        start: Position,
        goal: Position,
        n: int = 3,
    ) -> Position | None:
        queue: deque[Position] = deque([start])
        previous: dict[Position, Position | None] = {start: None}
        distance: dict[Position, int] = {start: 0}

        while queue:
            current = queue.popleft()

            if current == goal:
                break

            if distance[current] >= n:
                continue

            # IMPORTANT : cette boucle doit être dans le while
            for neighbor in self._walkable_neighbors(current):
                if neighbor not in previous:
                    previous[neighbor] = current
                    distance[neighbor] = distance[current] + 1
                    queue.append(neighbor)

        if goal not in previous:
            return None

        # Remonte le chemin jusqu'à trouver la première case après start
        cursor = goal
        while previous[cursor] != start:
            parent = previous[cursor]
            if parent is None:
                return None
            cursor = parent

        return cursor
    #c'est l'insecte qui poursuit le joueur, si le joueur est trop loin, l'insecte se déplace aléatoirement
    def _move_pursuers(self) -> None:
        if self.insect_pause > 0:
            self.insect_pause -= 1
            return
        if self.turns % INSECT_MOVE_INTERVAL != 0:
            return
        # Le premier insecte poursuit la coccinelle ; les autres errent au hasard.
        for index in range(len(self.insects)):
            if index == 0:
                self._move_pursuer()
            else:
                choices = self._walkable_neighbors(self.insects[index])
                if choices:
                    self.insects[index] = self.rng.choice(choices)

    def _move_pursuer(self) -> None:
        index = 0
        insect = self.insects[index]

        # Si le joueur est à 3 déplacements ou moins, le poursuivre
        next_position = self._shortest_step(insect, self.player, n=3)

        if next_position is not None:
            self.insects[index] = next_position
            return

        # Sinon, se déplacer aléatoirement d'une case
        choices = self._walkable_neighbors(insect)
        if choices:
            self.insects[index] = self.rng.choice(choices)

    def _adjust_insects(self) -> None:
        """Un insecte de plus sort du centre à intervalles réguliers, jusqu'au maximum."""
        if not self._uses_default_layout or len(self.insects) >= MAX_INSECTS:
            return
        if self.turns % INSECT_RELEASE_INTERVAL == 0:
            self.insects.append(self.insect_starts[1])


    def _has_collision(self) -> bool:
        return self.player in self.insects

    def _lose_life(self) -> None:
        self.lives -= 1
        self.score -= 50
        self._advance_multiplier()
        if self.lives <= 0:
            self.status = GameStatus.LOST_LIVES
            self.message = "Défaite : la coccinelle n'a plus de vie."
            return
        self.player = self.player_start
        self.insect_pause = INSECT_PAUSE_TURNS
        self.message = f"Collision : -1 vie, -50 points ({self.lives} restante(s))."

    def _advance_multiplier(self) -> None:
        self.multiplier_step = min(3, self.multiplier_step + 1)
        self.multiplier = (1, 2, 3, 5)[self.multiplier_step]

    def render_rows(self) -> list[str]:
        """Retourne une vue ASCII où les connecteurs représentent les barrières."""
        output: list[str] = []
        for display_row in range(self.height * 2 + 1):
            symbols: list[str] = []
            for display_col in range(self.width * 2 + 1):
                if display_row in (0, self.height * 2) or display_col in (0, self.width * 2):
                    symbols.append("#")
                elif display_row % 2 == 1 and display_col % 2 == 1:
                    position = (display_row // 2, display_col // 2)
                    cell = self.grid[position[0]][position[1]]
                    if position == self.player:
                        symbols.append("L")
                    elif position in self.insects:
                        symbols.append("I")
                    elif cell.wall:
                        symbols.append("#")
                    elif any(turnstile.pivot == position for turnstile in self.turnstiles):
                        symbols.append("O")
                    elif cell.skull:
                        symbols.append("X")
                    elif cell.flower:
                        symbols.append("*")
                    elif cell.bonus is not None:
                        symbols.append("H" if cell.bonus.kind == "heart" else cell.bonus.letter)
                    else:
                        symbols.append(" ")
                elif display_row % 2 == 1:
                    row = display_row // 2
                    col = display_col // 2
                    source, destination = (row, col), (row, col + 1)
                    symbols.append(self._connector_symbol(source, destination, "-"))
                elif display_col % 2 == 1:
                    row = display_row // 2
                    col = display_col // 2
                    source, destination = (row, col), (row + 1, col)
                    symbols.append(self._connector_symbol(source, destination, "|"))
                else:
                    symbols.append("+")
            output.append("".join(symbols))
        return output

    def _connector_symbol(self, source: Position, destination: Position, gate_symbol: str) -> str:
        edge = _edge_key(source, destination)
        if edge in self.wall_edges:
            return "#"
        if self._turnstile_blocking_edge(source, destination) is not None:
            return gate_symbol
        return " "

    def snapshot(self) -> dict[str, object]:
        return {
            "score": self.score,
            "lives": self.lives,
            "turns": self.turns,
            "max_turns": self.max_turns,
            "flowers_left": self.flowers_left,
            "multiplier": self.multiplier,
            "circle_color": self.circle_color,
            "status": self.status.value,
            "message": self.message,
        }