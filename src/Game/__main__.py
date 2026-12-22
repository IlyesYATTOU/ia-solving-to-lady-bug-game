"""Point d'entrée unique du projet (lancé par `python main.py` depuis la racine).

    python main.py                                  jeu graphique au clavier
    python main.py --mode terminal                  jeu dans le terminal
    python main.py --mode apprentissage             lance l'apprentissage génétique
    python main.py --agent best                     joue le meilleur génome trouvé
    python main.py --agent random --seed 42         joue un génome aléatoire de 300 actions
    python main.py --agent genotype --actions 0,3,3 joue une liste d'actions donnée

`--agent best` joue la partie de l'apprentissage (graine GAME_SEED) et ignore `--seed`.
`--agent astar` répète l'unique action de `--actions` ; il ne lance pas la recherche A*.
"""

from __future__ import annotations

import argparse
import random

from .agent import GENOME_LENGTH, genotype_agent, make_agent, random_genome
from .model import Game

AGENTS = ("clavier", "random", "best", "genotype", "astar")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lady Bug, jeu de labyrinthe")
    parser.add_argument(
        "--mode", choices=("graphique", "terminal", "apprentissage"), default="graphique",
        help="graphique (défaut), terminal, ou apprentissage (lance l'algorithme génétique)",
    )
    parser.add_argument(
        "--agent", choices=AGENTS, default="clavier",
        help="qui joue en mode graphique : le clavier (défaut), un génome aléatoire, "
             "le meilleur génome de l'apprentissage, un génotype, ou une action unique répétée (astar)",
    )
    parser.add_argument(
        "--actions", default="",
        help="actions séparées par des virgules, par ex. 0,3,3,4 (pour genotype ou astar)",
    )
    parser.add_argument("--seed", type=int, default=None, help="graine pour rendre les insectes reproductibles")
    args = parser.parse_args(argv)
    if args.mode != "graphique" and args.agent != "clavier":
        parser.error("--agent n'est disponible qu'en mode graphique.")
    if args.agent in ("genotype", "astar") and not args.actions:
        parser.error("--actions est obligatoire avec --agent genotype ou astar.")
    args.parser = parser
    return args


def build_game(args: argparse.Namespace) -> Game:
    """Partie à jouer : celle de l'apprentissage pour le meilleur génome, sinon la graine demandée."""
    if args.agent == "best":
        from IA.Genetique.GA import new_game

        return new_game()
    return Game(seed=args.seed)


def build_agent(args: argparse.Namespace):
    """Pilote de la fenêtre graphique, ou None pour jouer au clavier."""
    if args.agent == "clavier":
        return None
    if args.agent == "random":
        genome = random_genome(GENOME_LENGTH, random.Random(args.seed))
        print(f"Génome aléatoire ({len(genome)} actions) : {','.join(map(str, genome))}")
        return genotype_agent(genome)
    if args.agent == "best":
        from IA.Genetique.GA import load_best_genome

        return genotype_agent(load_best_genome())
    try:
        actions = [int(value) for value in args.actions.split(",")]
        return make_agent(args.agent, actions)
    except ValueError as error:
        args.parser.error(str(error))


def run_graphical_mode(args: argparse.Namespace) -> None:
    try:
        from .graphical import run_graphical
    except ImportError as error:
        args.parser.exit(
            1,
            f"Interface graphique indisponible ({error}).\n"
            "Sous WSL, installe tkinter : sudo apt install python3-tk\n"
            "Ou lance le jeu avec le Python Windows : python.exe main.py --agent best\n",
        )
    run_graphical(build_game(args), build_agent(args))


def run_terminal_mode(args: argparse.Namespace) -> None:
    from .terminal import run_terminal

    run_terminal(build_game(args))


def run_learning_mode() -> None:
    from IA.Genetique.GA import main as learn

    learn()


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.mode == "apprentissage":
        run_learning_mode()
    elif args.mode == "terminal":
        run_terminal_mode(args)
    else:
        run_graphical_mode(args)


if __name__ == "__main__":
    main()
