"""Interface graphique Tkinter du niveau 1.

Le moteur joue des tours discrets (`Game.step`). Cette fenêtre interpole la
position des acteurs entre deux tours et redessine une soixantaine de fois par
seconde, pour que les déplacements et les rotations des tourniquets restent fluides.

Le dessin se fait dans un repère logique (cases de 50 unités) qui est mis à
l'échelle pour remplir la fenêtre.
"""

from __future__ import annotations

import math
import time
import tkinter as tk
from dataclasses import dataclass

from .agent import Agent
from .layout import Position
from .model import GameStatus, Game

CELL = 50.0  # taille d'une case
MARGIN = 30.0
HUD_HEIGHT = 96.0
FOOTER_HEIGHT = 64.0
BOARD_CELLS = 13  # 11 cases de jeu, plus une case de bordure de chaque côté
BORDER_INSET = 4.0
TICK_MS = 150.0  # durée d'un tour à l'écran
TURN_MS = 180.0  # durée de rotation d'un tourniquet
FRAME_MS = 16  # ~60 images par seconde
FONT = "Impact"
WALL_WIDTH = 6.0

# Palette : le fond et quatre couleurs, plus le blanc et le gris.
BG = "#150a30"
PINK = "#ff00c8"
MAUVE = "#b78cff"
LIGHT = "#de0000"
BLUE = "#0015ff"
GREY = "#8c8c9c"
WHITE = "#ffffff"

INSECT_BODY = LIGHT
LADYBUG_BODY = PINK


@dataclass
class _TurnAnimation:
    """Rotation d'un tourniquet : il tourne de ``start`` à ``end`` à partir de ``t0``."""

    orientation: str
    start: float
    end: float
    t0: float


class LadyBugWindow:
    def __init__(self, root: tk.Tk, game: Game, agent: Agent | None = None) -> None:
        self.root = root
        self.game = game
        self.agent = agent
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
        self._items_key: object = None
        self.ring = _border_ring(game)

        self.root.title("LADY BUG")
        self.root.configure(bg=BG)
        self.root.geometry("1100x900")
        self.root.minsize(480, 420)
        self.root.bind("<KeyPress>", self._on_key)
        self.root.bind("<KeyRelease>", self._on_key_release)
        self.root.bind("<FocusOut>", self._on_focus_out)
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_resize)

        # Positions des acteurs (coccinelle, puis insectes) en coordonnées de cases.
        self.cur_nodes = self._model_nodes()
        self.prev_nodes = list(self.cur_nodes)
        self.facing = [0.0] * len(self.cur_nodes)
        self.facing_target = [0.0] * len(self.cur_nodes)
        self.tick_started = time.perf_counter()

        self.turns: dict[Position, _TurnAnimation] = {}
        for turnstile in game.turnstiles:
            angle = 0.0 if turnstile.orientation == "horizontal" else 90.0
            self.turns[turnstile.pivot] = _TurnAnimation(turnstile.orientation, angle, angle, 0.0)

        self.root.after(100, self.root.focus_force)
        self.root.after(FRAME_MS, self._frame)

    # ------------------------------------------------------------------
    # Géométrie : repère logique -> pixels
    # ------------------------------------------------------------------
    def _pt(self, x: float, y: float) -> tuple[float, float]:
        return (self.offset_x + x * self.scale, self.offset_y + y * self.scale)

    @staticmethod
    def _node_xy(row: float, col: float) -> tuple[float, float]:
        """Centre d'une case, en repère logique."""
        return (MARGIN + (col + 1.5) * CELL, HUD_HEIGHT + (row + 1.5) * CELL)

    @staticmethod
    def _pivot_xy(row: int, col: int) -> tuple[float, float]:
        """Coin commun aux quatre cases autour d'un pivot."""
        return (MARGIN + (col + 2) * CELL, HUD_HEIGHT + (row + 2) * CELL)

    def _model_nodes(self) -> list[tuple[float, float]]:
        return [(float(row), float(col)) for row, col in [self.game.player, *self.game.insects]]

    def _compute_layout(self) -> None:
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        self.scale = min(width / self.logical_width, height / self.logical_height)
        self.offset_x = (width - self.logical_width * self.scale) / 2
        self.offset_y = (height - self.logical_height * self.scale) / 2

    # ------------------------------------------------------------------
    # Primitives de dessin (coordonnées locales à un objet, puis logiques)
    # ------------------------------------------------------------------
    def _rot(self, cx: float, cy: float, angle: float, points, k: float = 1.0) -> list[float]:
        """Transforme des points locaux (rotation ``angle``, échelle ``k``) en pixels."""
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        flat: list[float] = []
        for lx, ly in points:
            lx, ly = lx * k, ly * k
            flat.extend(self._pt(cx + lx * cos_a - ly * sin_a, cy + lx * sin_a + ly * cos_a))
        return flat

    def _poly(self, cx, cy, angle, points, fill, outline="", width=0.0, k=1.0, tag="dyn") -> None:
        self.canvas.create_polygon(
            *self._rot(cx, cy, angle, points, k),
            fill=fill, outline=outline, width=width * k * self.scale, tags=tag,
        )

    def _line(self, cx, cy, angle, points, width, fill, k=1.0, tag="dyn") -> None:
        self.canvas.create_line(
            *self._rot(cx, cy, angle, points, k),
            fill=fill, width=max(1.0, width * k * self.scale),
            capstyle=tk.ROUND, joinstyle=tk.ROUND, tags=tag,
        )

    def _disc(self, cx, cy, angle, lx, ly, radius, fill, k=1.0, tag="dyn") -> None:
        px, py = self._rot(cx, cy, angle, [(lx, ly)], k)
        r = radius * k * self.scale
        self.canvas.create_oval(px - r, py - r, px + r, py + r, fill=fill, outline="", tags=tag)

    def _sparkle(self, x: float, y: float, radius: float, fill: str, tag: str = "items") -> None:
        """Étoile à quatre branches."""
        k = 0.28
        points = ((0, -radius), (radius * k, -radius * k), (radius, 0), (radius * k, radius * k),
                  (0, radius), (-radius * k, radius * k), (-radius, 0), (-radius * k, -radius * k))
        flat: list[float] = []
        for dx, dy in points:
            flat.extend(self._pt(x + dx, y + dy))
        self.canvas.create_polygon(*flat, fill=fill, outline="", tags=tag)

    def _rect(self, x0, y0, x1, y1, fill="", outline="", width=0.0, tag="items") -> None:
        px0, py0 = self._pt(x0, y0)
        px1, py1 = self._pt(x1, y1)
        self.canvas.create_rectangle(px0, py0, px1, py1, fill=fill, outline=outline,
                                     width=width * self.scale, tags=tag)

    def _text(self, x, y, text, size, color, anchor="nw", bold=True, family=FONT, tag="items") -> None:
        font = (family, max(6, int(round(size * self.scale))), "bold" if bold else "normal")
        px, py = self._pt(x, y)
        self.canvas.create_text(px, py, text=text, fill=color, anchor=anchor, font=font, tags=tag)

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
        """Joue un tour, puis prépare les interpolations vers les nouvelles positions."""
        if self.agent is not None:
            command = self.agent(self.game)
        else:
            command = self.pending_command or self.held_command
        self.pending_command = None
        before = self.cur_nodes
        self.game.step(command)
        after = self._model_nodes()

        # Un déplacement d'une case est interpolé ; un retour au départ ou une
        # nouvelle apparition est affiché directement.
        self.prev_nodes = []
        for index, new in enumerate(after):
            old = before[index] if index < len(before) else new
            if abs(old[0] - new[0]) + abs(old[1] - new[1]) > 1.01:
                old = new
            elif old != new:
                self._set_facing(index, math.atan2(new[0] - old[0], new[1] - old[1]))
            self.prev_nodes.append(old)
        self.cur_nodes = after
        self._ensure_actor_arrays(len(after))
        self.tick_started = now

        for turnstile in self.game.turnstiles:
            anim = self.turns[turnstile.pivot]
            if anim.orientation != turnstile.orientation:
                self.turns[turnstile.pivot] = _TurnAnimation(
                    turnstile.orientation,
                    self._turn_angle(turnstile.pivot, now),
                    anim.end + 90.0,
                    now,
                )

    def _ensure_actor_arrays(self, count: int) -> None:
        while len(self.facing) < count:
            self.facing.append(0.0)
            self.facing_target.append(0.0)

    def _set_facing(self, index: int, angle: float) -> None:
        self._ensure_actor_arrays(index + 1)
        self.facing_target[index] = angle

    def _turn_angle(self, pivot: Position, now: float) -> float:
        anim = self.turns[pivot]
        t = min(1.0, max(0.0, (now - anim.t0) * 1000.0 / TURN_MS))
        eased = 1.0 - (1.0 - t) ** 3
        return anim.start + (anim.end - anim.start) * eased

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
            self._items_key = None

        key = self._items_state()
        if key != self._items_key:
            self.canvas.delete("items")
            self._draw_items()
            self._items_key = key

        # L'orientation de chaque acteur se rapproche doucement de sa cible.
        for index in range(len(self.facing)):
            diff = (self.facing_target[index] - self.facing[index] + math.pi) % (2 * math.pi) - math.pi
            self.facing[index] += diff * min(1.0, dt * 14.0)

        self.canvas.delete("dyn")
        for pivot in self.turns:
            self._draw_turnstile(pivot, self._turn_angle(pivot, now))
        if self.game.vegetable_visible and self.game.vegetable_position is not None:
            self._draw_vegetable(now)

        positions = self._actor_positions(now)
        for index in range(1, len(positions)):
            x, y = self._node_xy(*positions[index])
            self._draw_insect(x, y, self.facing[index])
        if positions:
            x, y = self._node_xy(*positions[0])
            self._draw_ladybug(x, y, self.facing[0])

    def _items_state(self) -> tuple:
        """Résumé de ce qui apparaît dans la couche « items » : elle n'est redessinée que s'il change."""
        game = self.game
        return (
            game.flowers_left,
            sum(1 for row in game.grid for cell in row if cell.bonus is not None),
            game.vegetable_visible,
            round(game.time_fraction * len(self.ring)),
            game.score,
            game.lives,
            game.multiplier,
            frozenset(game.special_letters),
            frozenset(game.extra_letters),
            game.status,
            game.message,
        )

    def _draw_static(self) -> None:
        """Fond, plateau et murs : dessinés une fois par changement de taille."""
        self._rect(0, 0, self.logical_width, self.logical_height, fill=BG, tag="static")
        board_left, board_top = MARGIN, HUD_HEIGHT
        size = BOARD_CELLS * CELL
        self._rect(board_left, board_top, board_left + size, board_top + size, fill=BG, tag="static")
        # Contour blanc du plateau, visible même quand la bordure s'est vidée.
        self._rect(board_left + CELL, board_top + CELL, board_left + size - CELL, board_top + size - CELL,
                   fill=BG, outline=WHITE, width=2, tag="static")
        for edge in sorted(self.game.wall_edges):
            (x1, y1), (x2, y2) = self._wall_points(edge)
            self.canvas.create_line(*self._pt(x1, y1), *self._pt(x2, y2), fill=PINK,
                                    width=WALL_WIDTH * self.scale, capstyle=tk.ROUND, tags="static")

    def _wall_points(self, edge) -> tuple[tuple[float, float], tuple[float, float]]:
        """Segment logique d'un mur rose, posé sur la frontière entre deux cases."""
        (r1, c1), (r2, c2) = edge
        if r1 == r2:
            boundary_x = MARGIN + (max(c1, c2) + 1) * CELL
            centre_y = self._node_xy(r1, 0)[1]
            return (boundary_x, centre_y - CELL / 2), (boundary_x, centre_y + CELL / 2)
        boundary_y = HUD_HEIGHT + (max(r1, r2) + 1) * CELL
        centre_x = self._node_xy(0, c1)[0]
        return (centre_x - CELL / 2, boundary_y), (centre_x + CELL / 2, boundary_y)

    def _draw_items(self) -> None:
        """Bordure-chronomètre, points, bonus, têtes de mort, HUD et message de fin."""
        game = self.game
        remaining = round(game.time_fraction * len(self.ring))
        for index, (row, col) in enumerate(self.ring):
            x = MARGIN + (col + 1) * CELL
            y = HUD_HEIGHT + (row + 1) * CELL
            filled = index < remaining
            self._rect(x + BORDER_INSET, y + BORDER_INSET, x + CELL - BORDER_INSET,
                       y + CELL - BORDER_INSET, fill=WHITE if filled else BG)

        for row, cells in enumerate(game.grid):
            for col, cell in enumerate(cells):
                x, y = self._node_xy(row, col)
                if cell.skull:
                    self._draw_skull(x, y)
                    continue
                if cell.flower:
                    self._sparkle(x, y, 5.5, MAUVE)
                if cell.bonus is not None:
                    self._draw_bonus(cell.bonus.kind, cell.bonus.letter, x, y)

        self._draw_hud()
        if game.status is not GameStatus.PLAYING:
            self._draw_end_message()

    def _draw_bonus(self, kind: str, letter: str, x: float, y: float) -> None:
        if kind == "heart":
            self._text(x, y, "❤️", 16, PINK, anchor="center", family="Segoe UI Emoji")
        else:
            self._text(x, y, letter, 15, WHITE, anchor="center", family="Arial")

    def _draw_skull(self, x: float, y: float) -> None:
        self.canvas.create_oval(*self._pt(x - 10, y - 9.5), *self._pt(x + 10, y + 9.5),
                                fill=WHITE, outline="", tags="items")
        self._rect(x - 6, y + 4, x + 6, y + 11, fill=WHITE, tag="items")
        for ex in (-4.2, 4.2):
            self.canvas.create_oval(*self._pt(x + ex - 2.6, y - 2.5), *self._pt(x + ex + 2.6, y + 2.8),
                                    fill=BG, outline="", tags="items")
        self.canvas.create_polygon(*self._pt(x, y + 1), *self._pt(x - 1.6, y + 4.4),
                                   *self._pt(x + 1.6, y + 4.4), fill=BG, outline="", tags="items")

    def _draw_hud(self) -> None:
        game = self.game
        box, step = 24.0, 28.0
        for index, letter in enumerate("SPECIAL"):
            x = MARGIN + index * step
            done = letter in game.special_letters
            self._rect(x, 14, x + box, 14 + box, fill=PINK if done else BG, outline=PINK, width=1.5)
            self._text(x + box / 2, 14 + box / 2, letter, 12, WHITE if done else PINK, anchor="center")
        extra_x = MARGIN + 7 * step + 34
        for index, letter in enumerate("EXTRA"):
            x = extra_x + index * step
            done = letter in game.extra_letters
            self._rect(x, 14, x + box, 14 + box, fill=MAUVE if done else BG, outline=MAUVE, width=1.5)
            self._text(x + box / 2, 14 + box / 2, letter, 12, BG if done else MAUVE, anchor="center")

        multiplier_x = extra_x + 5 * step + 22
        for offset, value in zip((0, 40, 80), (2, 3, 5)):
            active = game.multiplier >= value
            self._text(multiplier_x + offset, 16, f"x{value}", 14, LIGHT if active else MAUVE)

        self._text(self.logical_width - MARGIN, 10, "SCORE", 10, MAUVE, anchor="ne")
        self._text(self.logical_width - MARGIN, 26, f"{game.score:07d}", 20, MAUVE, anchor="ne")
        self._text(MARGIN, 52, "NIVEAU 1", 10, MAUVE)
        self._text(MARGIN + 110, 52, f"TOURS {game.turns}/{game.max_turns}", 10, MAUVE)
        self._text(MARGIN + 300, 52, f"FLEURS {game.flowers_left}", 10, MAUVE)

        footer_y = HUD_HEIGHT + BOARD_CELLS * CELL + 22
        for index in range(max(0, game.lives)):
            self._draw_ladybug(MARGIN + 14 + index * 34, footer_y + 10, 0.0, k=0.42, tag="items")
        self._text(MARGIN + 14 + 3 * 34, footer_y + 2, "ZQSD / FLÈCHES  X ATTENDRE  M QUITTER",
                   9, MAUVE, bold=False)
        self._text(MARGIN + 14 + 3 * 34, footer_y + 20, game.message, 9, WHITE, bold=False)

    def _draw_end_message(self) -> None:
        game = self.game
        color = LIGHT if game.status is GameStatus.WON else PINK
        centre_x = MARGIN + BOARD_CELLS * CELL / 2
        centre_y = HUD_HEIGHT + BOARD_CELLS * CELL / 2
        self._rect(centre_x - 230, centre_y - 40, centre_x + 230, centre_y + 40,
                   fill=BG, outline=color, width=3)
        self._text(centre_x, centre_y - 8, game.message, 11, color, anchor="n")

    def _draw_turnstile(self, pivot: Position, angle_deg: float) -> None:
        cx, cy = self._pivot_xy(*pivot)
        theta = math.radians(angle_deg)
        length = CELL * 0.9
        dx, dy = math.cos(theta) * length, math.sin(theta) * length
        x1, y1 = self._pt(cx - dx, cy - dy)
        x2, y2 = self._pt(cx + dx, cy + dy)
        self.canvas.create_line(x1, y1, x2, y2, fill=BLUE, width=WALL_WIDTH * self.scale,
                                capstyle=tk.ROUND, tags="dyn")
        px, py = self._pt(cx, cy)
        r = 4.2 * self.scale
        self.canvas.create_oval(px - r, py - r, px + r, py + r, fill=GREY, outline="", tags="dyn")

    def _draw_vegetable(self, now: float) -> None:
        row, col = self.game.vegetable_position
        x, y = self._node_xy(row, col)
        y += math.sin(now * 4.0) * 1.5  # léger balancement
        for end in ((-17, -6), (-18, 0), (-17, 6)):
            self._line(x, y, 0.0, [(-10, 0), end], 2.5, LIGHT)
        self._poly(x, y, 0.0, [(-10, -4), (6, -6), (11, 0), (6, 6), (-10, 4)], MAUVE, MAUVE, 1.0)

    def _draw_ladybug(self, cx: float, cy: float, angle: float, k: float = 1.0, tag: str = "dyn") -> None:
        self._poly(cx, cy, angle, _ellipse(17, 13), LADYBUG_BODY, BG, 1.2, k, tag)
        self._line(cx, cy, angle, [(-14, 0), (9, 0)], 1.2, BG, k, tag)
        for lx, ly in ((-8, -6.5), (-8, 6.5), (4, -6.5), (4, 6.5)):
            self._disc(cx, cy, angle, lx, ly, 3.2, BG, k, tag)
        self._poly(cx, cy, angle, _ellipse(8, 7, cx=19), BG, k=k, tag=tag)

    def _draw_insect(self, cx: float, cy: float, angle: float) -> None:
        self._poly(cx, cy, angle, _ellipse(14, 9), INSECT_BODY, BG, 1.2)
        self._poly(cx, cy, angle, _ellipse(6.5, 6.5, cx=15), BG)
        self._line(cx, cy, angle, [(19, -3), (27, -9)], 1.2, BG)
        self._line(cx, cy, angle, [(19, 3), (27, 9)], 1.2, BG)

    # ------------------------------------------------------------------
    # Clavier et fermeture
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
        if keys.get(event.keysym) == self.held_command:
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


def _ellipse(rx: float, ry: float, cx: float = 0.0, steps: int = 20) -> list[tuple[float, float]]:
    return [
        (cx + rx * math.cos(2 * math.pi * i / steps), ry * math.sin(2 * math.pi * i / steps))
        for i in range(steps)
    ]


def _border_ring(game: Game) -> list[Position]:
    """Cases de la bordure, dans l'ordre où elles se vident (sens horaire, depuis le coin haut gauche)."""
    last_col, last_row = game.width - 1, game.height - 1
    ring: list[Position] = [(-1, c) for c in range(-1, last_col + 2)]
    ring += [(r, last_col + 1) for r in range(0, last_row + 2)]
    ring += [(last_row + 1, c) for c in range(last_col, -2, -1)]
    ring += [(r, -1) for r in range(last_row, -1, -1)]
    return ring


def run_graphical(game: Game, agent: Agent | None = None) -> None:
    root = tk.Tk()
    LadyBugWindow(root, game, agent)
    root.mainloop()
