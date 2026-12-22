"""Point d'entrée : python main.py --mode terminal|graphique [--agent clavier|genotype|astar --actions 0,3,3]"""

from __future__ import annotations

import argparse

from .agent import make_agent
from .model import Game


def main() -> None:
    parser = argparse.ArgumentParser(description="Lady Bug, jeu de labyrinthe")
    parser.add_argument(
        "--mode", choices=("terminal", "graphique"), default="graphique",
        help="interface à lancer (graphique par défaut)",
    )
    parser.add_argument(
        "--agent", choices=("clavier", "genotype", "astar"), default="clavier",
        help="qui joue : le clavier (défaut), un génotype ou A* (graphique seulement)",
    )
    parser.add_argument(
        "--actions", default="",
        help="actions séparées par des virgules, par ex. 0,3,3,4 (pour genotype ou astar)",
    )
    parser.add_argument("--seed", type=int, default=None, help="graine pour rendre les insectes reproductibles")
    args = parser.parse_args()
    agent = None
    if args.agent != "clavier":
        if args.mode != "graphique":
            parser.error("--agent n'est disponible qu'en mode graphique.")
        if not args.actions:
            parser.error("--actions est obligatoire avec --agent genotype ou astar.")
        try:
            agent = make_agent(args.agent, [int(value) for value in args.actions.split(",")])
        except ValueError as error:
            parser.error(str(error))

    game = Game(seed=args.seed)
    if args.mode == "terminal":
        from .terminal import run_terminal

        run_terminal(game)
    else:
        from .graphical import run_graphical

        run_graphical(game, agent)


if __name__ == "__main__":
    main()
