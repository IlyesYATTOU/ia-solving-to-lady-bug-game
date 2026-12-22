"""Pilotes qui choisissent la commande de chaque tour, à partir d'actions numérotées.

Chaque action est un entier :

    0 : haut    1 : bas    2 : gauche    3 : droite    4 : attendre

Un pilote est une fonction qui reçoit la partie et renvoie une commande
(`z`, `s`, `q`, `d` ou `x`). L'interface graphique l'appelle à chaque tour.

- `genotype_agent` : joue la liste d'actions, un élément par tour, puis attend.
- `astar_agent` : renvoie à chaque tour la commande déjà calculée par A*.
- `make_agent` : choisit le pilote à partir du nom de l'algorithme.
- `play_actions` et `play_astar` : jouent directement sur une partie, sans affichage.
"""

from __future__ import annotations

import random
from typing import Callable, Iterable, Sequence

from .model import MAX_TURNS, Game, GameStatus

# Action numérotée -> commande attendue par `Game.step`.
ACTION_COMMANDS: dict[int, str] = {0: "z", 1: "s", 2: "q", 3: "d", 4: "x"}

Agent = Callable[[Game], str]

GENOME_LENGTH = MAX_TURNS  # nombre d'actions dans un génome : une par tour


def command_of(action: int) -> str:
    """Commande correspondant à une action ; `ValueError` si l'action est inconnue."""
    if action not in ACTION_COMMANDS:
        raise ValueError(f"Action attendue: un entier entre 0 et 4, reçu {action!r}.")
    return ACTION_COMMANDS[action]


def genotype_agent(genome: Iterable[int]) -> Agent:
    """Pilote qui joue le génotype dans l'ordre, puis attend (`x`) une fois la liste finie."""
    commands = [command_of(action) for action in genome]
    remaining = iter(commands)

    def choose(game: Game) -> str:
        return next(remaining, "x")

    return choose


def astar_agent(actions: Sequence[int]) -> Agent:
    """Pilote qui renvoie toujours la commande calculée par A* (liste d'un seul élément)."""
    if len(actions) != 1:
        raise ValueError(f"A* attend une liste d'une seule action, reçu {len(actions)} éléments.")
    command = command_of(actions[0])

    def choose(game: Game) -> str:
        return command

    return choose


def make_agent(algo: str, actions: Sequence[int]) -> Agent:
    """Construit le pilote correspondant au nom de l'algorithme."""
    match algo:
        case "genotype":
            return genotype_agent(actions)
        case "astar":
            return astar_agent(actions)
        case _:
            raise ValueError(f"Algorithme inconnu: {algo!r}. Attendu: 'genotype' ou 'astar'.")


def play_actions(game: Game, actions: Sequence[int]) -> Game:
    """Joue tout le génotype sur la partie, sans affichage, et renvoie la même partie.

    Les actions restantes sont ignorées dès que la partie n'est plus en cours.
    """
    commands = [command_of(action) for action in actions]  # tout valider avant de jouer
    for command in commands:
        if game.status is not GameStatus.PLAYING:
            break
        game.step(command)
    return game


def play_astar(game: Game, actions: Sequence[int]) -> Game:
    """Joue un seul tour avec la commande A*, si la partie est en cours."""
    agent = astar_agent(actions)
    if game.status is GameStatus.PLAYING:
        game.step(agent(game))
    return game


def random_genome(length: int = GENOME_LENGTH, rng: random.Random | None = None) -> list[int]:
    """Génome aléatoire : ``length`` actions tirées au hasard parmi 0, 1, 2, 3 et 4."""
    rng = rng or random.Random()
    return [rng.choice(list(ACTION_COMMANDS)) for _ in range(length)]


def run_random_genome(seed: int | None = None, length: int = GENOME_LENGTH) -> tuple[Game, list[int]]:
    """Joue un génome aléatoire de ``length`` actions sur une nouvelle partie, sans affichage.

    Le même ``seed`` donne toujours le même génome et la même partie.
    Renvoie la partie terminée et le génome joué.
    """
    genome = random_genome(length, random.Random(seed))
    game = play_actions(Game(seed=seed), genome)
    return game, genome
