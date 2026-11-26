"""Interface texte du jeu Lady Bug."""

from __future__ import annotations

import select
import sys

from .model import Game, GameStatus

TICK_SECONDS = 0.25


def display(game: Game, clear: bool = False) -> None:
    if clear:
        print("\033[2J\033[H", end="")
    print("\n".join(game.render_rows()))
    print(
        f"Score {game.score:>6} | Vies {game.lives} | Tours {game.turns}/{game.max_turns} "
        f"| Fleurs {game.flowers_left} | x{game.multiplier} ({game.circle_color})"
    )
    print("L=coccinelle I=insecte *=fleur #=mur rose O=pivot -/|=bras vert H=cœur Lettre=bonus")
    print(game.message)


def read_command(timeout: float) -> str:
    readable, _, _ = select.select([sys.stdin], [], [], timeout)
    if not readable:
        return "x"
    line = sys.stdin.readline()
    return line.strip().lower()[:1] if line else "m"


def run_terminal(game: Game) -> None:
    print("LADY BUG - version terminale")
    print("z haut | s bas | q gauche | d droite | x attendre | m quitter")
    print("La partie avance automatiquement; entre une commande puis valide avec Entrée.")
    try:
        while game.status is GameStatus.PLAYING:
            try:
                game.step(read_command(TICK_SECONDS))
            except ValueError as error:
                game.message = str(error)
            if game.status is GameStatus.PLAYING:
                display(game, clear=sys.stdout.isatty())
    except KeyboardInterrupt:
        game.step("m")
        game.message = "Partie interrompue par Ctrl+C."
    display(game, clear=sys.stdout.isatty())
    if game.status is GameStatus.WON:
        print(f"Victoire ! Score final : {game.score}")
    elif game.status is GameStatus.LOST_LIVES:
        print(f"Partie terminée. Score final : {game.score}")
    elif game.status is GameStatus.LOST_TIME:
        print(f"Temps écoulé. Score final : {game.score}")
    else:
        print(f"Partie quittée. Score final : {game.score}")