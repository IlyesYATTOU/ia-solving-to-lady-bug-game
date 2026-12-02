"""Interface graphique Tkinter du jeu Lady Bug (niveau 1, rendu lissé).

Le moteur reste découpé en tours discrets (`Game.step`) ; cette fenêtre
interpole les positions entre deux tours et redessine à environ 60 images
par seconde pour que les déplacements, les rotations des tourniquets et
les pattes des insectes restent fluides.
"""

from __future__ import annotations

import math
import time
import tkinter as tk

from .model import Game, GameStatus, Position

# Dimensions logiques : toutes les coordonnées du rendu sont exprimées dans
# ce repère, puis mises à l'échelle pour remplir la fenêtre.
CELL = 50.0
MARGIN = 30.0
HUD_HEIGHT = 96.0
FOOTER_HEIGHT = 64.0
BORDER_INSET = 4.0
BOARD_CELLS = 13  # 11 cases de jeu + une case de bordure de chaque côté

TICK_MS = 150.0  # durée d'un tour de jeu
TURN_MS = 180.0  # durée de la rotation d'un tourniquet
FRAME_MS = 16  # ~60 images par seconde
FONT = "Impact"

COLORS = {
    # Quatre couleurs seulement : fond, rose (murs), mauve (points), bleu clair (insectes).
    "void": "#150a30",
    "board_frame": "#150a30",
    "board": "#150a30",
    "board_edge": "#150a30",
    "wall_dark": "#ff4fd8",
    "wall_glow": "#ff4fd8",
    "wall": "#ff4fd8",
    "wall_light": "#ff4fd8",
    "turnstile": "#3a4cff",
    "turnstile_dark": "#3a4cff",
    "pivot": "#8c8c9c",
    "border": "#ffffff",
    "border_empty": "#150a30",
    "flower": "#b78cff",
    "flower_center": "#b78cff",
    "heart": "#ff4fd8",
    "red": "#ff4fd8",
    "yellow": "#b78cff",
    "blue": "#8fe3ff",
    "white": "#b78cff",
    "muted": "#b78cff",
    "ladybug_red": "#ff4fd8",
    "ladybug_dark": "#150a30",
    "ladybug_glow": "#150a30",
    "black": "#150a30",
    "carrot": "#b78cff",
    "carrot_dark": "#b78cff",
    "leaf": "#8fe3ff",
    "skull": "#ffffff",
    "star_pink": "#150a30",
    "star_blue": "#150a30",
}


# Insectes du niveau 1 : tous bleu clair, seul le contour change.
INSECT_STYLES = (
    {"body": "#8fe3ff", "dark": "#150a30"},
    {"body": "#8fe3ff", "dark": "#150a30"},
    {"body": "#8fe3ff", "dark": "#150a30"},
    {"body": "#8fe3ff", "dark": "#150a30"},
)


def _ellipse(rx: float, ry: float, cx: float = 0.0, steps: int = 20) -> list[tuple[float, float]]:
    return [
        (cx + rx * math.cos(2 * math.pi * i / steps), ry * math.sin(2 * math.pi * i / steps))
        for i in range(steps)
    ]


HEART_SHAPE = [
    (
        0.5 * 16 * math.sin(t) ** 3,
        -0.5 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)),
    )
    for t in (2 * math.pi * i / 24 for i in range(24))
]


def _border_ring() -> list[Position]:
    """Cases de la bordure, dans l'ordre où elles disparaissent (sens horaire)."""
    last = BOARD_CELLS - 3  # indice de la dernière case de jeu (11 cases : 0 à 10)
    ring: list[Position] = [(-1, c) for c in range(-1, last + 2)]
    ring += [(r, last + 1) for r in range(0, last + 2)]
    ring += [(last + 1, c) for c in range(last, -2, -1)]
    ring += [(r, -1) for r in range(last, -1, -1)]
    return ring


class LadyBugWindow:
    def __init__(self, root: tk.Tk, game: Game) -> None:
        self.root = root
        self.game = game
        self.held_command = "x"
        self.pending_command: str | None = None
        self._closed = False
        self._last_frame = time.perf_counter()

        self.logical_width = 2 * MARGIN + BOARD_CELLS * CELL
        self.logical_height = HUD_HEIGHT + BOARD_CELLS * CELL + FOOTER_HEIGHT
        self.scale = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self._layout_dirty = True
        self._items_signature: object = None
        self.ring = _border_ring()

        self.root.title("LADY BUG")
        self.root.configure(bg=COLORS["void"])
        self.root.geometry("1100x900")
        self.root.minsize(480, 420)
        self.root.resizable(True, True)

        self.root.bind("<KeyPress>", self._on_key)
        self.root.bind("<KeyRelease>", self._on_key_release)
        self.root.bind("<FocusOut>", self._on_focus_out)
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self.canvas = tk.Canvas(self.root, bg=COLORS["void"], highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_resize)

        # Positions des acteurs (joueur, puis insectes) en coordonnées de cases.
        self.cur_nodes: list[tuple[float, float]] = self._model_nodes()
        self.prev_nodes: list[tuple[float, float]] = list(self.cur_nodes)
        self.facing_now = [0.0] * len(self.cur_nodes)
        self.facing_target = [0.0] * len(self.cur_nodes)
        self.tick_started = time.perf_counter()

        # État visuel de chaque tourniquet : orientation connue et animation.
        self.turn_state: dict[Position, dict[str, float | str]] = {}
        for turnstile in game.turnstiles:
            angle = 0.0 if turnstile.orientation == "horizontal" else 90.0
            self.turn_state[turnstile.pivot] = {
                "orient": turnstile.orientation,
                "from": angle,
                "to": angle,
                "t0": 0.0,
            }

        self.root.after(100, self.root.focus_force)
        self.root.after(FRAME_MS, self._frame)

    # ------------------------------------------------------------------
    # Géométrie
    # ------------------------------------------------------------------
    def _pt(self, x: float, y: float) -> tuple[float, float]:
        return (self.offset_x + x * self.scale, self.offset_y + y * self.scale)

    @staticmethod
    def _node_xy(row: float, col: float) -> tuple[float, float]:
        return (MARGIN + (col + 1.5) * CELL, HUD_HEIGHT + (row + 1.5) * CELL)

    @staticmethod
    def _pivot_xy(row: int, col: int) -> tuple[float, float]:
        return (MARGIN + (col + 2) * CELL, HUD_HEIGHT + (row + 2) * CELL)

    def _model_nodes(self) -> list[tuple[float, float]]:
        return [
            (float(row), float(col))
            for row, col in [self.game.player, *self.game.insects]
        ]

    def _compute_layout(self) -> None:
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        self.scale = min(width / self.logical_width, height / self.logical_height)
        self.offset_x = (width - self.logical_width * self.scale) / 2
        self.offset_y = (height - self.logical_height * self.scale) / 2

    def _rot(
        self,
        cx: float,
        cy: float,
        angle: float,
        points: list[tuple[float, float]],
        k: float = 1.0,
    ) -> list[float]:
        """Transforme des points locaux (repère de l'objet) en pixels du canevas."""
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        flat: list[float] = []
        for lx, ly in points:
            lx *= k
            ly *= k
            x = cx + lx * cos_a - ly * sin_a
            y = cy + lx * sin_a + ly * cos_a
            flat.extend(self._pt(x, y))
        return flat

    def _poly(self, cx, cy, angle, points, k, fill, outline="", width=0.0, tag="dyn") -> None:
        self.canvas.create_polygon(
            *self._rot(cx, cy, angle, points, k),
            fill=fill, outline=outline, width=max(0.0, width * k * self.scale), tags=tag,
        )

    def _line(self, cx, cy, angle, points, width, k, fill, tag="dyn") -> None:
        self.canvas.create_line(
            *self._rot(cx, cy, angle, points, k),
            fill=fill, width=max(1.0, width * k * self.scale),
            capstyle=tk.ROUND, joinstyle=tk.ROUND, tags=tag,
        )

    def _disc(self, cx, cy, angle, lx, ly, radius, k, fill, outline="", tag="dyn") -> None:
        px, py = self._rot(cx, cy, angle, [(lx, ly)], k)
        r = radius * k * self.scale
        self.canvas.create_oval(
            px - r, py - r, px + r, py + r,
            fill=fill, outline=outline, width=max(0.0, self.scale), tags=tag,
        )

    def _round_rect(self, x0, y0, x1, y1, radius, fill="", outline="", width=0.0, tag="items") -> None:
        """Rectangle aux coins arrondis, tracé comme polygone lissé."""
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        corners = (
            (x1 - r, y0 + r, -math.pi / 2, 0.0),
            (x1 - r, y1 - r, 0.0, math.pi / 2),
            (x0 + r, y1 - r, math.pi / 2, math.pi),
            (x0 + r, y0 + r, math.pi, 3 * math.pi / 2),
        )
        flat: list[float] = []
        for cx, cy, a0, a1 in corners:
            for i in range(6):
                a = a0 + (a1 - a0) * i / 5
                flat.extend(self._pt(cx + r * math.cos(a), cy + r * math.sin(a)))
        self.canvas.create_polygon(
            *flat, fill=fill, outline=outline,
            width=max(0.0, width * self.scale), smooth=True, tags=tag,
        )

    def _text(self, x, y, text, size, color, anchor="nw", bold=True, tag="items", family=FONT) -> None:
        font = (family, max(6, int(round(size * self.scale))), "bold" if bold else "normal")
        px, py = self._pt(x, y)
        self.canvas.create_text(px, py, text=text, fill=color, anchor=anchor, font=font, tags=tag)

    def _rect(self, x0, y0, x1, y1, fill="", outline="", width=0.0, tag="items") -> None:
        px0, py0 = self._pt(x0, y0)
        px1, py1 = self._pt(x1, y1)
        self.canvas.create_rectangle(
            px0, py0, px1, py1, fill=fill, outline=outline,
            width=max(0.0, width * self.scale), tags=tag,
        )

    # ------------------------------------------------------------------
    # Boucle d'animation
    # ------------------------------------------------------------------
    def _on_resize(self, _event: tk.Event) -> None:
        self._layout_dirty = True

    def _frame(self) -> None:
        if self._closed:
            return
        now = time.perf_counter()
        dt = min(0.05, now - self._last_frame)
        self._last_frame = now

        if self.game.status is GameStatus.PLAYING and (now - self.tick_started) * 1000 >= TICK_MS:
            self._tick(now)

        self._render(now, dt)
        self.root.after(FRAME_MS, self._frame)

    def _tick(self, now: float) -> None:
        command = self.pending_command or self.held_command
        self.pending_command = None
        before = self.cur_nodes
        self.game.step(command)
        after = self._model_nodes()

        # Les positions ne sont interpolées que pour un déplacement d'une case ;
        # un retour au départ ou une création d'insecte apparaît directement.
        prev: list[tuple[float, float]] = []
        for index, new in enumerate(after):
            old = before[index] if index < len(before) else new
            if abs(old[0] - new[0]) + abs(old[1] - new[1]) > 1.01:
                old = new
            elif old != new:
                self._set_facing(index, math.atan2(new[0] - old[0], new[1] - old[1]))
            prev.append(old)
        self.prev_nodes = prev
        self.cur_nodes = after
        self._ensure_actor_arrays(len(after))
        self.tick_started = now

        for turnstile in self.game.turnstiles:
            state = self.turn_state[turnstile.pivot]
            if state["orient"] != turnstile.orientation:
                state.update(
                    orient=turnstile.orientation,
                    **{"from": self._turn_angle(turnstile.pivot, now), "to": float(state["to"]) + 90.0},
                    t0=now,
                )

    def _ensure_actor_arrays(self, count: int) -> None:
        while len(self.facing_now) < count:
            self.facing_now.append(0.0)
            self.facing_target.append(0.0)

    def _set_facing(self, index: int, angle: float) -> None:
        self._ensure_actor_arrays(index + 1)
        self.facing_target[index] = angle

    def _turn_angle(self, pivot: Position, now: float) -> float:
        state = self.turn_state[pivot]
        t = min(1.0, max(0.0, (now - float(state["t0"])) * 1000.0 / TURN_MS))
        eased = 1.0 - (1.0 - t) ** 3
        start, end = float(state["from"]), float(state["to"])
        return start + (end - start) * eased

    def _actor_positions(self, now: float) -> list[tuple[float, float]]:
        t = min(1.0, max(0.0, (now - self.tick_started) * 1000.0 / TICK_MS))
        return [
            (old[0] + (new[0] - old[0]) * t, old[1] + (new[1] - old[1]) * t)
            for old, new in zip(self.prev_nodes, self.cur_nodes)
        ]

    # ------------------------------------------------------------------
    # Rendu
    # ------------------------------------------------------------------
    def _render(self, now: float, dt: float) -> None:
        if self.canvas.winfo_width() <= 1 or self.canvas.winfo_height() <= 1:
            return
        if self._layout_dirty:
            self._compute_layout()
            self._layout_dirty = False
            self.canvas.delete("static")
            self._draw_static()
            self._items_signature = None

        signature = self._items_signature_value()
        if signature != self._items_signature:
            self.canvas.delete("items")
            self._draw_items()
            self._items_signature = signature

        # Les facings suivent doucement la direction de déplacement.
        for index in range(len(self.facing_now)):
            diff = (self.facing_target[index] - self.facing_now[index] + math.pi) % (2 * math.pi) - math.pi
            self.facing_now[index] += diff * min(1.0, dt * 14.0)

        self.canvas.delete("dyn")
        phase = now * 14.0
        for pivot in self.turn_state:
            self._draw_turnstile(pivot, self._turn_angle(pivot, now))
        if self.game.vegetable_visible and self.game.vegetable_position is not None:
            self._draw_vegetable(now)

        positions = self._actor_positions(now)
        for index in range(1, len(positions)):
            row, col = positions[index]
            x, y = self._node_xy(row, col)
            self._draw_insect(x, y, self.facing_now[index], index, phase + index * 1.7)
        if positions:
            row, col = positions[0]
            x, y = self._node_xy(row, col)
            self._draw_ladybug(x, y, self.facing_now[0], phase)

    def _items_signature_value(self) -> tuple:
        game = self.game
        bonuses = sum(1 for row in game.grid for cell in row if cell.bonus is not None)
        return (
            game.flowers_left,
            bonuses,
            game.vegetable_visible,
            round(game.time_fraction * len(self.ring)),
            game.circle_color,
            game.score,
            game.lives,
            game.multiplier,
            frozenset(game.special_letters),
            frozenset(game.extra_letters),
            game.status,
            game.message,
        )

    def _draw_static(self) -> None:
        self._rect(0, 0, self.logical_width, self.logical_height, fill=COLORS["void"], tag="static")
        board_left, board_top = MARGIN, HUD_HEIGHT
        board_right = MARGIN + BOARD_CELLS * CELL
        board_bottom = HUD_HEIGHT + BOARD_CELLS * CELL
        size = BOARD_CELLS * CELL
        self._rect(board_left, board_top, board_left + size, board_bottom,
                   fill=COLORS["board_frame"], tag="static")
        # Contour blanc du plateau de jeu, visible même quand la bordure s'est vidée.
        self._rect(board_left + CELL, board_top + CELL, board_right - CELL, board_bottom - CELL,
                   fill=COLORS["board"], outline="#ffffff", width=2, tag="static")
        segments = [self._wall_points(edge) for edge in sorted(self.game.wall_edges)]
        # Plusieurs passes superposées : les murs qui se touchent se fondent en
        # une seule paroi néon, avec une lueur autour.
        passes = ((COLORS["wall"], 6),)
        for color, width in passes:
            for (x1, y1), (x2, y2) in segments:
                self.canvas.create_line(
                    *self._pt(x1, y1), *self._pt(x2, y2),
                    fill=color, width=width * self.scale, capstyle=tk.ROUND, tags="static",
                )

    def _sparkle(self, x: float, y: float, radius: float, fill: str, tag: str = "items") -> None:
        """Étoile à quatre branches, comme les reflets des yeux néon."""
        k = 0.28
        points = ((0, -radius), (radius * k, -radius * k), (radius, 0), (radius * k, radius * k),
                  (0, radius), (-radius * k, radius * k), (-radius, 0), (-radius * k, -radius * k))
        flat: list[float] = []
        for dx, dy in points:
            flat.extend(self._pt(x + dx, y + dy))
        self.canvas.create_polygon(*flat, fill=fill, outline="", tags=tag)

    def _wall_points(self, edge: tuple[Position, Position]) -> tuple[tuple[float, float], tuple[float, float]]:
        (r1, c1), (r2, c2) = edge
        if r1 == r2:
            # Liaison horizontale : la barrière est verticale, entre deux colonnes.
            boundary_x = MARGIN + (max(c1, c2) + 1) * CELL
            centre_y = self._node_xy(r1, 0)[1]
            return (boundary_x, centre_y - CELL / 2), (boundary_x, centre_y + CELL / 2)
        boundary_y = HUD_HEIGHT + (max(r1, r2) + 1) * CELL
        centre_x = self._node_xy(0, c1)[0]
        return (centre_x - CELL / 2, boundary_y), (centre_x + CELL / 2, boundary_y)

    def _draw_items(self) -> None:
        game = self.game
        remaining = round(game.time_fraction * len(self.ring))

        # Chronomètre : la bordure se vide dans le sens horaire.
        for index, (row, col) in enumerate(self.ring):
            x = MARGIN + (col + 1) * CELL
            y = HUD_HEIGHT + (row + 1) * CELL
            inset = BORDER_INSET
            filled = index < remaining
            self._rect(
                x + inset, y + inset, x + CELL - inset, y + CELL - inset,
                fill=COLORS["border"] if filled else COLORS["border_empty"],
                outline="",
            )

        phase_color = {"red": COLORS["red"], "yellow": COLORS["yellow"], "blue": COLORS["blue"]}[game.circle_color]
        for row, cells in enumerate(game.grid):
            for col, cell in enumerate(cells):
                x, y = self._node_xy(row, col)
                if cell.skull:
                    self._draw_skull(x, y)
                    continue
                if cell.flower:
                    self._draw_flower(x, y)
                if cell.bonus is not None:
                    self._draw_bonus(cell.bonus.kind, cell.bonus.letter, x, y, phase_color)

        self._draw_hud()
        if game.status is not GameStatus.PLAYING:
            self._draw_end_message()

    def _draw_flower(self, x: float, y: float) -> None:
        self._sparkle(x, y, 5.5, COLORS["flower"])
        self._sparkle(x, y, 2.6, COLORS["flower_center"])

    def _draw_bonus(self, kind: str, letter: str, x: float, y: float, color: str) -> None:
        if kind == "heart":
            self._text(x, y, "❤️", 16, COLORS["heart"], anchor="center",
                       tag="items", family="Segoe UI Emoji")
            return
        # Lettre seule, en blanc, sans cercle.
        self._text(x, y, letter, 15, "#ffffff", anchor="center", tag="items", family="Arial")

    def _draw_skull(self, x: float, y: float) -> None:
        self._poly(x, y, 0.0, _ellipse(10, 9.5, steps=18), 1.0, fill=COLORS["skull"], tag="items")
        self._rect(x - 6, y + 4, x + 6, y + 11, fill=COLORS["skull"], tag="items")
        for ex in (-4.2, 4.2):
            self.canvas.create_oval(
                *self._pt(x + ex - 2.6, y - 2.5), *self._pt(x + ex + 2.6, y + 2.8),
                fill=COLORS["void"], outline="", tags="items",
            )
        self._poly(x, y, 0.0, [(0, 1), (-1.6, 4.4), (1.6, 4.4)], 1.0, fill=COLORS["void"], tag="items")

    def _draw_hud(self) -> None:
        game = self.game
        box = 24.0
        step = 28.0
        # Mot SPECIAL (rouge) puis EXTRA (jaune).
        for index, letter in enumerate("SPECIAL"):
            x = MARGIN + index * step
            done = letter in game.special_letters
            self._rect(x, 14, x + box, 14 + box,
                       fill=COLORS["red"] if done else COLORS["board_edge"],
                       outline=COLORS["red"], width=1.5)
            self._text(x + box / 2, 14 + box / 2, letter, 12,
                       COLORS["white"] if done else COLORS["red"], anchor="center")
        extra_x = MARGIN + 7 * step + 34
        for index, letter in enumerate("EXTRA"):
            x = extra_x + index * step
            done = letter in game.extra_letters
            self._rect(x, 14, x + box, 14 + box,
                       fill=COLORS["yellow"] if done else COLORS["board_edge"],
                       outline=COLORS["yellow"], width=1.5)
            self._text(x + box / 2, 14 + box / 2, letter, 12,
                       COLORS["void"] if done else COLORS["yellow"], anchor="center")

        # Multiplicateur des points (cœurs bleus).
        for value, x in zip((2, 3, 5), (extra_x + 5 * step + 22, extra_x + 5 * step + 62, extra_x + 5 * step + 102)):
            active = game.multiplier >= value
            self._text(x, 16, f"x{value}", 14,
                       COLORS["blue"] if active else COLORS["muted"])
        # Score et heure.
        self._text(self.logical_width - MARGIN, 10, "SCORE", 10, COLORS["muted"], anchor="ne")
        self._text(self.logical_width - MARGIN, 26, f"{game.score:07d}", 20, COLORS["white"], anchor="ne")
        self._text(MARGIN, 52, "NIVEAU 1", 10, COLORS["muted"])
        self._text(MARGIN + 110, 52, f"TOURS {game.turns}/{game.max_turns}", 10, COLORS["muted"])
        self._text(MARGIN + 300, 52, f"FLEURS {game.flowers_left}", 10, COLORS["muted"])

        # Vies (mini-coccinelles) et aide.
        footer_y = HUD_HEIGHT + BOARD_CELLS * CELL + 22
        for index in range(max(0, game.lives)):
            self._draw_ladybug(MARGIN + 14 + index * 34, footer_y + 10, 0.0, 0.0, k=0.42, tag="items")
        self._text(MARGIN + 14 + 3 * 34, footer_y + 2, "ZQSD / FLÈCHES  X ATTENDRE  M QUITTER",
                   9, COLORS["muted"], bold=False)
        self._text(MARGIN + 14 + 3 * 34, footer_y + 20, game.message, 9, COLORS["white"], bold=False)

    def _draw_end_message(self) -> None:
        game = self.game
        color = COLORS["yellow"] if game.status is GameStatus.WON else COLORS["red"]
        centre_x = MARGIN + BOARD_CELLS * CELL / 2
        centre_y = HUD_HEIGHT + BOARD_CELLS * CELL / 2
        self._rect(centre_x - 230, centre_y - 40, centre_x + 230, centre_y + 40,
                   fill=COLORS["void"], outline=color, width=3)
        self._text(centre_x, centre_y - 8, game.message, 11, color, anchor="n")

    def _draw_turnstile(self, pivot: Position, angle_deg: float) -> None:
        cx, cy = self._pivot_xy(*pivot)
        theta = math.radians(angle_deg)
        length = CELL * 0.9
        dx, dy = math.cos(theta) * length, math.sin(theta) * length
        x1, y1 = self._pt(cx - dx, cy - dy)
        x2, y2 = self._pt(cx + dx, cy + dy)
        # Même épaisseur que les murs fixes.
        self.canvas.create_line(x1, y1, x2, y2, fill=COLORS["turnstile"],
                                width=6 * self.scale, capstyle=tk.ROUND, tags="dyn")
        px, py = self._pt(cx, cy)
        r = 4.2 * self.scale
        self.canvas.create_oval(px - r, py - r, px + r, py + r,
                                fill=COLORS["pivot"], outline="", tags="dyn")

    def _draw_vegetable(self, now: float) -> None:
        row, col = self.game.vegetable_position
        x, y = self._node_xy(row, col)
        bob = math.sin(now * 4.0) * 1.5
        self._line(x, y + bob, 0.0, [(-10, 0), (-17, -6)], 2.5, 1.0, COLORS["leaf"])
        self._line(x, y + bob, 0.0, [(-10, 0), (-18, 0)], 2.5, 1.0, COLORS["leaf"])
        self._line(x, y + bob, 0.0, [(-10, 0), (-17, 6)], 2.5, 1.0, COLORS["leaf"])
        self._poly(x, y + bob, 0.0, [(-10, -4), (6, -6), (11, 0), (6, 6), (-10, 4)], 1.0,
                   fill=COLORS["carrot"], outline=COLORS["carrot_dark"], width=1.0)

    def _draw_ladybug(self, cx: float, cy: float, angle: float, phase: float,
                      k: float = 1.0, tag: str = "dyn") -> None:
        self._poly(cx, cy, angle, _ellipse(17, 13), k, fill=COLORS["ladybug_red"],
                   outline=COLORS["ladybug_dark"], width=1.2, tag=tag)
        self._line(cx, cy, angle, [(-14, 0), (9, 0)], 1.2, k, COLORS["ladybug_dark"], tag)
        for lx, ly in ((-8, -6.5), (-8, 6.5), (4, -6.5), (4, 6.5)):
            self._disc(cx, cy, angle, lx, ly, 3.2, k, COLORS["black"], tag=tag)
        self._poly(cx, cy, angle, _ellipse(8, 7, cx=19), k, fill=COLORS["black"], tag=tag)

    def _draw_insect(self, cx: float, cy: float, angle: float, index: int, phase: float = 0.0) -> None:
        style = INSECT_STYLES[index % len(INSECT_STYLES)]
        self._poly(cx, cy, angle, _ellipse(14, 9), 1.0, fill=style["body"],
                   outline=style["dark"], width=1.2)
        self._poly(cx, cy, angle, _ellipse(6.5, 6.5, cx=15), 1.0, fill=style["dark"])
        self._line(cx, cy, angle, [(19, -3), (27, -9)], 1.2, 1.0, COLORS["black"])
        self._line(cx, cy, angle, [(19, 3), (27, 9)], 1.2, 1.0, COLORS["black"])

    # ------------------------------------------------------------------
    # Clavier
    # ------------------------------------------------------------------
    def _on_key(self, event: tk.Event) -> None:
        keys = {
            "Up": "z", "Down": "s", "Left": "q", "Right": "d",
            "z": "z", "s": "s", "q": "q", "d": "d",
            "x": "x", "space": "x", "m": "m", "Escape": "m",
        }
        command = keys.get(event.keysym)
        if command is None:
            return
        if command == "m":
            self._quit()
            return
        self.pending_command = command
        self.held_command = command

    def _on_key_release(self, event: tk.Event) -> None:
        keys = {
            "Up": "z", "Down": "s", "Left": "q", "Right": "d",
            "z": "z", "s": "s", "q": "q", "d": "d",
            "x": "x", "space": "x",
        }
        command = keys.get(event.keysym)
        if command == self.held_command:
            self.held_command = "x"

    def _on_focus_out(self, _event: tk.Event) -> None:
        self.held_command = "x"

    def _quit(self) -> None:
        if self._closed:
            return
        if self.game.status is GameStatus.PLAYING:
            self.game.step("m")
        self._closed = True
        self.root.destroy()


def run_graphical(game: Game) -> None:
    root = tk.Tk()
    LadyBugWindow(root, game)
    root.mainloop()
