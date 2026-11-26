"""Point d'entrée : python main.py --mode terminal|graphique"""

from __future__ import annotations

import argparse

from .model import Game


def main() -> None:
    parser = argparse.ArgumentParser(description="Lady Bug, jeu de labyrinthe")
    parser.add_argument(
        "--mode", choices=("terminal", "graphique"), default="graphique",
        help="interface à lancer (graphique par défaut)",
    )
    parser.add_argument("--seed", type=int, default=None, help="graine pour rendre l'insecte errant reproductible")
    args = parser.parse_args()
    game = Game(seed=args.seed)
    if args.mode == "terminal":
        from .terminal import run_terminal

        run_terminal(game)
    else:
        from .graphical import run_graphical

        run_graphical(game)


if __name__ == "__main__":
    main()