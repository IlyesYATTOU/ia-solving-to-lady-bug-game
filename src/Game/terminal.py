"""Interface texte du jeu Lady Bug."""

from __future__ import annotations

import select
import sys

from .layout import Position, edge_key
from .model import Game, GameStatus

TICK_SECONDS = 0.25
END_MESSAGES = {
    GameStatus.WON: "Victoire ! Score final",
    GameStatus.LOST_LIVES: "Partie terminée. Score final",
    GameStatus.LOST_TIME: "Temps écoulé. Score final",
    GameStatus.QUIT: "Partie quittée. Score final",
}


def render_rows(game: Game) -> list[str]:
    """Carte en ASCII ; les liaisons sont tracées entre les cases."""
    rows: list[str] = []
    for y in range(game.height * 2 + 1):
        symbols: list[str] = []
        for x in range(game.width * 2 + 1):
            position = (y // 2, x // 2)
            if y in (0, game.height * 2) or x in (0, game.width * 2):
                symbols.append("#")
            elif y % 2 and x % 2:
                symbols.append(_cell_symbol(game, position))
            elif y % 2:  # entre deux cases d'une même ligne
                row, col = position
                symbols.append(_link_symbol(game, (row, col - 1), position, "-"))
            elif x % 2:  # entre deux cases d'une même colonne
                row, col = position
                symbols.append(_link_symbol(game, (row - 1, col), position, "|"))
            else:
                symbols.append("+")
        rows.append("".join(symbols))
    return rows


def _cell_symbol(game: Game, position: Position) -> str:
    cell = game.grid[position[0]][position[1]]
    if position == game.player:
        return "L"
    if position in game.insects:
        return "I"
    if cell.wall:
        return "#"
    if any(turnstile.pivot == position for turnstile in game.turnstiles):
        return "O"
    if cell.skull:
        return "X"
    if cell.flower:
        return "*"
    if cell.bonus is not None:
        return "H" if cell.bonus.kind == "heart" else cell.bonus.letter
    return " "


def _link_symbol(game: Game, source: Position, destination: Position, gate: str) -> str:
    if edge_key(source, destination) in game.wall_edges:
        return "#"
    if game.blocking_turnstile(source, destination) is not None:
        return gate
    return " "


def display(game: Game, clear: bool = False) -> None:
    if clear:
        print("\033[2J\033[H", end="")
    print("\n".join(render_rows(game)))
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
    print(f"{END_MESSAGES[game.status]} : {game.score}")
