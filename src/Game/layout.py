"""Carte du niveau 1 : murs roses, tourniquets, départs, bonus et têtes de mort.

Les positions sont des couples ``(ligne, colonne)``. Une case est un point du
graphe : la coccinelle et les insectes se déplacent de point en point, et une
liaison entre deux points peut être bloquée par un mur rose ou un tourniquet.
"""

from __future__ import annotations

Position = tuple[int, int]
Edge = tuple[Position, Position]

MAP_ROWS = 11
MAP_COLUMNS = 11

# Pivot et orientation initiale de chaque tourniquet vert.
# "horizontal" : le bras bloque les liaisons verticales du bloc 2x2 autour du pivot.
DEFAULT_TURNSTILE_ORIENTATIONS: dict[Position, str] = {
    (0, 1): "horizontal", (0, 8): "horizontal",
    (1, 3): "horizontal", (1, 6): "horizontal",
    (2, 2): "horizontal", (2, 7): "horizontal",
    (3, 3): "horizontal", (3, 6): "horizontal",
    (8, 3): "horizontal", (8, 6): "horizontal",
    (9, 1): "horizontal", (9, 8): "horizontal",
    (2, 0): "vertical", (2, 9): "vertical",
    (5, 2): "vertical", (5, 7): "vertical",
    (6, 1): "vertical", (6, 3): "vertical",
    (6, 6): "vertical", (6, 8): "vertical",
}

# Cases qui reçoivent un cercle (point bonus, cœur ou lettre).
DEFAULT_BONUS_POSITIONS: tuple[Position, ...] = (
    (4, 4), (4, 6), (5, 5),
    (0, 4), (0, 6), (2, 2), (2, 8), (3, 1), (3, 9),
    (6, 0), (6, 10), (7, 3), (7, 7), (9, 2), (9, 8),
)
DEFAULT_SKULL_POSITIONS: tuple[Position, ...] = ((4, 1), (4, 9))
DEFAULT_VEGETABLE_POSITION: Position = (7, 5)
DEFAULT_INSECT_STARTS: tuple[Position, Position] = ((4, 2), (5, 5))
DEFAULT_PLAYER_START: Position = (10, 5)

# "P" marque une liaison occupée par un mur rose fixe, "." une liaison libre.
# DEFAULT_HORIZONTAL_WALLS[r][c] concerne la liaison (r, c)-(r, c+1).
# DEFAULT_VERTICAL_WALLS[r][c] concerne la liaison (r, c)-(r+1, c).
DEFAULT_HORIZONTAL_WALLS: tuple[str, ...] = (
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
DEFAULT_VERTICAL_WALLS: tuple[str, ...] = (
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


def edge_key(first: Position, second: Position) -> Edge:
    """Forme canonique d'une liaison, indépendante de l'ordre des extrémités."""
    return (first, second) if first < second else (second, first)


def turnstile_edges(pivot: Position, orientation: str) -> set[Edge]:
    """Les deux liaisons que le bras d'un tourniquet bloque dans cette orientation."""
    row, col = pivot
    if orientation == "horizontal":
        pairs = (((row, col), (row + 1, col)), ((row, col + 1), (row + 1, col + 1)))
    else:
        pairs = (((row, col), (row, col + 1)), ((row + 1, col), (row + 1, col + 1)))
    return {edge_key(*pair) for pair in pairs}


def _sweep_edges(pivot: Position) -> set[Edge]:
    """Les quatre liaisons du bloc 2x2 autour du pivot : réservées au bras vert."""
    return turnstile_edges(pivot, "horizontal") | turnstile_edges(pivot, "vertical")


def build_default_wall_edges() -> frozenset[Edge]:
    """Murs roses fixes, sans les liaisons balayées par un tourniquet."""
    edges: set[Edge] = set()
    for row, links in enumerate(DEFAULT_HORIZONTAL_WALLS):
        for col, symbol in enumerate(links):
            if symbol == "P":
                edges.add(edge_key((row, col), (row, col + 1)))
    for row, links in enumerate(DEFAULT_VERTICAL_WALLS):
        for col, symbol in enumerate(links):
            if symbol == "P":
                edges.add(edge_key((row, col), (row + 1, col)))
    for pivot in DEFAULT_TURNSTILE_ORIENTATIONS:
        edges -= _sweep_edges(pivot)
    return frozenset(edges)


def build_default_layout() -> tuple[str, ...]:
    """Carte ASCII : ``*`` point, ``O`` pivot, ``I`` insecte, ``L`` coccinelle, ``.`` vide."""
    rows = [["*"] * MAP_COLUMNS for _ in range(MAP_ROWS)]
    for row, col in DEFAULT_INSECT_STARTS:
        rows[row][col] = "I"
    row, col = DEFAULT_PLAYER_START
    rows[row][col] = "L"
    for row, col in DEFAULT_TURNSTILE_ORIENTATIONS:
        rows[row][col] = "O"
    return tuple("".join(line) for line in rows)


DEFAULT_LAYOUT = build_default_layout()
DEFAULT_WALL_EDGES = build_default_wall_edges()
