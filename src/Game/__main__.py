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
    parser.add_argument("--seed", type=int, default=None, help="graine pour rendre l'insecte errant reproductible")
    args = parser.parse_args()
    if args.agent != "clavier" and args.mode != "graphique":
        parser.error("--agent n'est disponible qu'en mode graphique.")
    if args.agent != "clavier" and not args.actions:
        parser.error("--actions est obligatoire avec --agent genotype ou astar.")

    game = Game(seed=args.seed)
    if args.mode == "terminal":
        from .terminal import run_terminal

        run_terminal(game)
    else:
        from .graphical import run_graphical

        agent = None
        if args.agent != "clavier":
            try:
                actions = [int(value) for value in args.actions.split(",")]
                agent = make_agent(args.agent, actions)
            except ValueError as error:
                parser.error(str(error))
        run_graphical(game, agent)


if __name__ == "__main__":
    main()
