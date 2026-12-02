"""Vue de la partie destinée à une IA (ou à des tests).

`get_state(game)` renvoie un dictionnaire ordinaire, composé de listes, de
dictionnaires, de nombres et de chaînes. Le résultat est une copie : le
modifier ne change pas la partie, et il peut être conservé tel quel.

Exemple :

    state = get_state(game)
    if state["legal_moves"]:
        game.step(choose(state))
"""

from __future__ import annotations

from typing import Callable

from .layout import Position, edge_key
from .model import MOVES, Cell, Game


def get_state(game: Game) -> dict[str, object]:
    """Donne la situation actuelle de la partie, sous forme simple.

    Le résultat est un dictionnaire. Les positions sont des couples (ligne, colonne).

    - player : où est la coccinelle
    - insects : où sont les insectes
    - flowers : où sont les fleurs (10 points)
    - bonuses : les cercles (cœurs et lettres) avec leur position
    - skulls : où sont les têtes de mort (à éviter)
    - vegetable : où est le légume, ou None s'il n'est pas là
    - turnstiles : les tourniquets et leur sens (horizontal ou vertical)
    - wall_edges : les murs roses fixes
    - status, lives, score, multiplier, turns, max_turns, circle_color : l'état de la partie
    - legal_moves : les déplacements possibles, parmi "z", "s", "q", "d"

    Attention : legal_moves ne regarde pas les insectes ni les têtes de mort,
    un coup possible peut donc être mortel. "x" (attendre) n'est pas listé
    car il est toujours possible.

    Le résultat est une copie : le modifier ne change pas la partie.
    """
    row_of_player, col_of_player = game.player
    legal_moves = [
        command
        for command, (dr, dc) in MOVES.items()
        if game.is_open((row_of_player + dr, col_of_player + dc))
        and edge_key(game.player, (row_of_player + dr, col_of_player + dc)) not in game.wall_edges
    ]
    return {
        "status": game.status.value,
        "player": game.player,
        "insects": list(game.insects),
        "flowers": _positions(game, lambda cell: cell.flower),
        "bonuses": [
            {"position": position, "kind": cell.bonus.kind, "letter": cell.bonus.letter}
            for position, cell in _cells(game)
            if cell.bonus is not None
        ],
        "skulls": _positions(game, lambda cell: cell.skull),
        "vegetable": game.vegetable_position if game.vegetable_visible else None,
        "turnstiles": [
            {"pivot": turnstile.pivot, "orientation": turnstile.orientation}
            for turnstile in game.turnstiles
        ],
        "wall_edges": [list(edge) for edge in sorted(game.wall_edges)],
        "lives": game.lives,
        "score": game.score,
        "multiplier": game.multiplier,
        "turns": game.turns,
        "max_turns": game.max_turns,
        "circle_color": game.circle_color,
        "legal_moves": legal_moves,
    }


def _cells(game: Game) -> list[tuple[Position, Cell]]:
    return [
        ((row, col), cell)
        for row, cells_in_row in enumerate(game.grid)
        for col, cell in enumerate(cells_in_row)
    ]


def _positions(game: Game, keep: Callable[[Cell], bool]) -> list[Position]:
    return [position for position, cell in _cells(game) if keep(cell)]
