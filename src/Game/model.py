"""Règles du niveau 1 de Lady Bug.

`Game.step` joue un tour. Le moteur ne dépend ni de Tkinter ni du terminal.
Pour obtenir une vue de la partie destinée à une IA, voir `state.get_state`.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from typing import Iterable

from .layout import (
    DEFAULT_BONUS_POSITIONS,
    DEFAULT_LAYOUT,
    DEFAULT_SKULL_POSITIONS,
    DEFAULT_TURNSTILE_ORIENTATIONS,
    DEFAULT_VEGETABLE_POSITION,
    DEFAULT_WALL_EDGES,
    Edge,
    Position,
    edge_key,
    turnstile_edges,
)

# Commandes : z haut, s bas, q gauche, d droite (x attendre, m quitter).
MOVES: dict[str, tuple[int, int]] = {"z": (-1, 0), "s": (1, 0), "q": (0, -1), "d": (0, 1)}

MAX_TURNS = 300
STARTING_LIVES = 3
PURSUIT_RANGE = 3  # un insecte poursuit la coccinelle si elle est à 3 pas au plus

# Insectes : un seul au départ, puis un de plus sort du centre toutes les
# INSECT_RELEASE_INTERVAL tours, jusqu'à MAX_INSECTS sur le terrain.
MAX_INSECTS = 4
INSECT_RELEASE_INTERVAL = 75
INSECT_MOVE_INTERVAL = 2  # les insectes ne bougent qu'un tour sur deux

# Légume : quatre apparitions de 40 tours, de valeur croissante.
VEGETABLE_TURNS = (60, 130, 200, 250)
VEGETABLE_VALUES = (100, 300, 1000, 5000)
VEGETABLE_DURATION = 40

# Les cercles changent de couleur selon le tour, en cycle de 46 tours.
CIRCLE_CYCLE = 46
BONUS_VALUES = {"red": 800, "yellow": 300, "blue": 100}


class GameStatus(str, Enum):
    PLAYING = "playing"
    WON = "won"
    LOST_LIVES = "lost_lives"
    LOST_TIME = "lost_time"
    QUIT = "quit"


@dataclass
class Bonus:
    """Cercle posé sur une case : cœur (``kind="heart"``) ou lettre (``kind="letter"``)."""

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
    orientation: str  # "horizontal" ou "vertical"


@lru_cache(maxsize=None)
def _board_turnstile_edges(pivot: Position, orientation: str, height: int, width: int) -> frozenset[Edge] | None:
    """Liaisons d'un tourniquet, calculées une seule fois par position et orientation."""
    edges = turnstile_edges(pivot, orientation)
    if any(not (0 <= row < height and 0 <= col < width) for edge in edges for row, col in edge):
        return None
    return frozenset(edges)


@lru_cache(maxsize=None)
def _blocking_index(
    pivots: tuple[Position, ...], orientations: tuple[str, ...], height: int, width: int
) -> dict[Edge, int]:
    """Pour chaque liaison bloquée, le rang du premier tourniquet qui la bloque."""
    index: dict[Edge, int] = {}
    for rank, (pivot, orientation) in enumerate(zip(pivots, orientations)):
        for edge in _board_turnstile_edges(pivot, orientation, height, width) or ():
            index.setdefault(edge, rank)
    return index


class Game:
    """État et règles d'une partie.

    ``layout`` accepte une carte ASCII (voir `layout.py`). Avec la carte par
    défaut, la partie est le niveau 1 complet ; avec une autre carte, seules
    les règles de base s'appliquent (fleurs, bonus, insectes fixes).
    """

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
        self.is_level_one = rows == DEFAULT_LAYOUT
        self.grid = [[Cell() for _ in range(self.width)] for _ in range(self.height)]
        self.wall_edges: set[Edge] = set(DEFAULT_WALL_EDGES) if self.is_level_one else set()
        self.turnstiles: list[Turnstile] = []

        self.player_start, self.insect_starts = self._read_layout(rows)
        self.max_turns = max_turns
        self.rng = random.Random(seed)
        self.lives = STARTING_LIVES
        self.score = 0
        self.turns = 0
        self.multiplier = 1
        self._multiplier_step = 0
        self.special_letters: set[str] = set()
        self.extra_letters: set[str] = set()
        self.status = GameStatus.PLAYING
        self.message = "La partie commence."
        self.player = self.player_start
        # Un seul insecte au départ ; les autres sortent du centre pendant la partie.
        self.insects = [self.insect_starts[0]] if self.is_level_one else list(self.insect_starts)
        self.vegetable_position: Position | None = DEFAULT_VEGETABLE_POSITION if self.is_level_one else None
        self._vegetable_eaten: int | None = None

        self._place_bonuses()
        if self.is_level_one:
            for row, col in DEFAULT_SKULL_POSITIONS:
                self.grid[row][col].flower = False
                self.grid[row][col].skull = True
            row, col = DEFAULT_VEGETABLE_POSITION
            self.grid[row][col].flower = False

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _read_layout(self, rows: tuple[str, ...]) -> tuple[Position, tuple[Position, Position]]:
        """Lit la carte ASCII : murs, fleurs, tourniquets, départs.

        Renvoie la case de départ de la coccinelle et celles des deux insectes.
        """
        player_start: Position | None = None
        insect_starts: list[Position] = []
        for row, line in enumerate(rows):
            for col, symbol in enumerate(line):
                position = (row, col)
                cell = self.grid[row][col]
                cell.wall = symbol == "#"
                cell.flower = symbol == "*"
                if symbol == "L":
                    player_start = position
                elif symbol == "I":
                    insect_starts.append(position)
                elif symbol == "O":
                    orientation = (
                        DEFAULT_TURNSTILE_ORIENTATIONS.get(position, "horizontal")
                        if self.is_level_one else "horizontal"
                    )
                    if row + 1 >= self.height or col + 1 >= self.width:
                        raise ValueError("Le pivot du tourniquet doit avoir deux cases libres sur son axe.")
                    self.turnstiles.append(Turnstile(position, orientation))
                elif symbol not in "#.* ":
                    raise ValueError(f"Symbole de labyrinthe inconnu: {symbol!r}")
        if player_start is None or len(insect_starts) != 2:
            raise ValueError("Le labyrinthe doit contenir L et exactement deux I.")
        return player_start, (insect_starts[0], insect_starts[1])

    def _place_bonuses(self) -> None:
        """Pose les 3 cœurs et les lettres SPECIAL et EXTRA sur des cases libres."""
        occupied = {self.player_start, *self.insect_starts}
        pivots = {turnstile.pivot for turnstile in self.turnstiles}
        if self.is_level_one:
            candidates = list(DEFAULT_BONUS_POSITIONS)
        else:
            candidates = [(row, col) for row in range(self.height) for col in range(self.width)]
        free = [
            position
            for position in dict.fromkeys(candidates)
            if self.is_open(position)
            and position not in occupied
            and position not in pivots
            and (self.is_level_one or not self._cell(position).flower)
        ]
        bonuses = (
            [Bonus("heart") for _ in range(3)]
            + [Bonus("letter", letter, "SPECIAL") for letter in "SPECIAL"]
            + [Bonus("letter", letter, "EXTRA") for letter in "EXTRA"]
        )
        for position, bonus in zip(free, bonuses):
            cell = self._cell(position)
            cell.flower = False
            cell.bonus = bonus

    # ------------------------------------------------------------------
    # Accès à l'état simple
    # ------------------------------------------------------------------
    @property
    def flowers_left(self) -> int:
        return sum(cell.flower for row in self.grid for cell in row)

    @property
    def time_fraction(self) -> float:
        """Part du temps restant : 1.0 au départ, 0.0 à la fin (la bordure se vide)."""
        return max(0.0, 1.0 - self.turns / self.max_turns)

    @property
    def circle_color(self) -> str:
        phase = self.turns % CIRCLE_CYCLE
        if phase < 2:
            return "red"
        if phase < 18:
            return "yellow"
        return "blue"

    @property
    def vegetable_visible(self) -> bool:
        index = self._vegetable_index()
        return index is not None and self._vegetable_eaten != index

    def _vegetable_index(self) -> int | None:
        """Numéro de l'apparition du légume en cours, ou None."""
        for index, start in enumerate(VEGETABLE_TURNS):
            if start <= self.turns < start + VEGETABLE_DURATION:
                return index
        return None

    def in_bounds(self, position: Position) -> bool:
        row, col = position
        return 0 <= row < self.height and 0 <= col < self.width

    def is_open(self, position: Position) -> bool:
        return self.in_bounds(position) and not self._cell(position).wall

    def _cell(self, position: Position) -> Cell:
        return self.grid[position[0]][position[1]]

    # ------------------------------------------------------------------
    # Tourniquets et déplacements
    # ------------------------------------------------------------------
    def is_linked(self, source: Position, destination: Position) -> bool:
        """La case d'arrivée est libre et aucun mur rose ne la sépare du départ."""
        return self.is_open(destination) and edge_key(source, destination) not in self.wall_edges

    def blocking_turnstile(self, source: Position, destination: Position) -> Turnstile | None:
        """Tourniquet dont le bras bloque la liaison, ou None."""
        index = _blocking_index(
            tuple(turnstile.pivot for turnstile in self.turnstiles),
            tuple(turnstile.orientation for turnstile in self.turnstiles),
            self.height,
            self.width,
        )
        position = index.get(edge_key(source, destination))
        return None if position is None else self.turnstiles[position]

    def _player_can_cross(self, source: Position, destination: Position) -> bool:
        """Un mur rose bloque le passage. Un tourniquet pivote et laisse passer la coccinelle."""
        if edge_key(source, destination) in self.wall_edges:
            self.message = "Mur rose : passage bloqué."
            return False
        turnstile = self.blocking_turnstile(source, destination)
        if turnstile is None:
            return True
        turnstile.orientation = "vertical" if turnstile.orientation == "horizontal" else "horizontal"
        self.message = (
            "Tourniquet pivoté à la verticale."
            if turnstile.orientation == "vertical"
            else "Tourniquet pivoté à l'horizontale."
        )
        return self.blocking_turnstile(source, destination) is None

    def _walkable_neighbors(self, position: Position) -> list[Position]:
        """Cases voisines accessibles sans passer de tourniquet (utilisé par les insectes)."""
        row, col = position
        targets = [(row + dr, col + dc) for dr, dc in MOVES.values()]
        return [
            target for target in targets
            if self.is_linked(position, target) and self.blocking_turnstile(position, target) is None
        ]

    def _shortest_step(self, start: Position, goal: Position, n: int = PURSUIT_RANGE) -> Position | None:
        """Première case du plus court chemin de ``start`` vers ``goal``, si ``goal`` est à ``n`` pas au plus."""
        seen = {start}
        # Parcours en largeur : (case, première case du chemin, distance).
        frontier: deque[tuple[Position, Position | None, int]] = deque([(start, None, 0)])
        while frontier:
            current, first_step, distance = frontier.popleft()
            if distance >= n:
                continue
            for neighbor in self._walkable_neighbors(current):
                if neighbor in seen:
                    continue
                if neighbor == goal:
                    return first_step or neighbor
                seen.add(neighbor)
                frontier.append((neighbor, first_step or neighbor, distance + 1))
        return None

    # ------------------------------------------------------------------
    # Un tour de jeu
    # ------------------------------------------------------------------
    def step(self, command: str) -> GameStatus:
        """Joue un tour avec z, s, q, d ou x (attendre). ``m`` quitte sans jouer de tour."""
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
            self._move_player(command)

        if self._cell(self.player).skull:
            self.message = "Tête de mort : la coccinelle est détruite."
            self._lose_life()
        elif self._has_collision():
            self._lose_life()
        else:
            self._release_insect()
            self._move_insects()
            if self._has_collision():
                self._lose_life()

        self._check_end()
        return self.status

    def _move_player(self, command: str) -> None:
        dr, dc = MOVES[command]
        destination = (self.player[0] + dr, self.player[1] + dc)
        if self.is_open(destination) and self._player_can_cross(self.player, destination):
            self.player = destination
            self._collect(destination)

    def _check_end(self) -> None:
        if self.status is not GameStatus.PLAYING:
            return
        if self.flowers_left == 0:
            self.score += 100
            self.status = GameStatus.WON
            self.message = "Victoire : toutes les fleurs sont mangées !"
        elif self.turns >= self.max_turns:
            self.status = GameStatus.LOST_TIME
            self.message = f"Défaite : les {self.max_turns} tours sont écoulés."

    # ------------------------------------------------------------------
    # Ramassage
    # ------------------------------------------------------------------
    def _collect(self, position: Position) -> None:
        cell = self._cell(position)
        if cell.flower:
            cell.flower = False
            self.score += 10 * self.multiplier
            self.message = f"Fleur mangée : +{10 * self.multiplier} points."
        self._collect_vegetable(position)
        if cell.bonus is None:
            return
        color = self.circle_color
        points = BONUS_VALUES[color] * self.multiplier
        self.score += points
        bonus, cell.bonus = cell.bonus, None
        if bonus.kind == "heart":
            if color == "blue":
                self._advance_multiplier()
                self.message = f"Cœur bleu : multiplicateur x{self.multiplier}."
            return
        self._collect_letter(bonus, color, points)

    def _collect_vegetable(self, position: Position) -> None:
        index = self._vegetable_index()
        if position != self.vegetable_position or index is None or index == self._vegetable_eaten:
            return
        self._vegetable_eaten = index
        value = VEGETABLE_VALUES[min(index, len(VEGETABLE_VALUES) - 1)]
        self.score += value
        self.message = f"Légume mangé : +{value} points."

    def _collect_letter(self, bonus: Bonus, color: str, points: int) -> None:
        """SPECIAL se complète sur les cercles rouges, EXTRA sur les jaunes ; un mot complet donne une vie."""
        required_color = {"SPECIAL": "red", "EXTRA": "yellow"}.get(bonus.word)
        if required_color != color:
            self.message = f"Lettre {bonus.letter} mangée ({color}) : +{points}."
            return
        letters = self.special_letters if bonus.word == "SPECIAL" else self.extra_letters
        letters.add(bonus.letter)
        if letters >= set(bonus.word):
            self.lives += 1
            letters.clear()
            self.message = f"Mot {bonus.word} complété : +1 vie."
        else:
            self.message = f"Lettre {bonus.letter} validée pour {bonus.word}."

    # ------------------------------------------------------------------
    # Insectes
    # ------------------------------------------------------------------
    def _release_insect(self) -> None:
        """Un insecte de plus sort du centre à intervalles réguliers, jusqu'au maximum."""
        if not self.is_level_one or len(self.insects) >= MAX_INSECTS:
            return
        if self.turns % INSECT_RELEASE_INTERVAL == 0:
            self.insects.append(self.insect_starts[1])

    def _move_insects(self) -> None:
        """Chaque insecte suit la coccinelle si elle est proche, sinon il erre."""
        if self.turns % INSECT_MOVE_INTERVAL != 0:
            return
        for index, position in enumerate(self.insects):
            next_position = self._shortest_step(position, self.player)
            if next_position is None:
                choices = self._walkable_neighbors(position)
                next_position = self.rng.choice(choices) if choices else position
            self.insects[index] = next_position

    def _has_collision(self) -> bool:
        return self.player in self.insects

    # ------------------------------------------------------------------
    # Vies et multiplicateur
    # ------------------------------------------------------------------
    def _lose_life(self) -> None:
        self.lives -= 1
        self.score -= 50
        self._advance_multiplier()
        if self.lives <= 0:
            self.status = GameStatus.LOST_LIVES
            self.message = "Défaite : la coccinelle n'a plus de vie."
            return
        # La coccinelle revient au départ ; les insectes gardent leur position.
        self.player = self.player_start
        self.message = f"Collision : -1 vie, -50 points ({self.lives} restante(s))."

    def _advance_multiplier(self) -> None:
        self._multiplier_step = min(3, self._multiplier_step + 1)
        self.multiplier = (1, 2, 3, 5)[self._multiplier_step]
