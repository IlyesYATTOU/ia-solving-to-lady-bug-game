"""Interface graphique Tkinter du jeu Lady Bug."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Sequence

from .model import Game, GameStatus, Turnstile


class LadyBugWindow:
    TILE = 45
    TICK_MS = 160
    ANIMATION_FRAMES = 5
    ANIMATION_FRAME_MS = 16

    COLORS = {
        "background": "#03040a",
        "wall": "#ed68dd",
        "turnstile": "#3af34d",
        "pivot": "#9b83ff",
        "flower": "#42f2f4",
        "white": "#f2f2f2",
        "muted": "#aaaab5",
        "red": "#ff363f",
        "yellow": "#f2ec37",
        "blue": "#28b9fa",
    }
    PLAYER_SPRITE = (
        "...GGG...",
        "..GGYGG..",
        ".GGYRYGG.",
        "GGRRRRRGG",
        "GRRBRBRRG",
        "GRRRBRRRG",
        ".GRRRRRG.",
        "..GGRRG..",
        "...GGG...",
    )
    INSECT_SPRITE = (
        "...PP....",
        "..PPPP...",
        ".PPCCPP..",
        "PPCCCPPP.",
        "PPCCCPPP.",
        ".PPPPPP..",
        "..P..P...",
        ".P....P..",
        ".........",
    )
    PIXEL_COLORS = {
        "G": "#34ed4c",
        "Y": "#f2ed36",
        "R": "#ff3038",
        "B": "#11121a",
        "P": "#bd4cff",
        "C": "#48efff",
    }

    def __init__(self, root: tk.Tk, game: Game) -> None:
        self.root = root
        self.game = game
        self.held_command = "x"
        self.pending_command: str | None = None
        self._animating = False
        self._resize_pending = False
        self._last_canvas_size = (0, 0)
        self.display_scale = 1.0

        self.board_x = 16
        self.board_y = 48
        self.play_x = self.board_x + self.TILE
        self.play_y = self.board_y + self.TILE

        # Dimensions logiques du jeu, indépendantes de la taille de la fenêtre.
        self.base_width = (game.width + 2) * self.TILE + 36
        self.base_height = (game.height + 2) * self.TILE + 120

        self.root.title("LADY BUG")
        self.root.configure(bg=self.COLORS["background"])
        self.root.geometry("1920x1080")
        self.root.minsize(640, 360)
        self.root.resizable(True, True)

        self.root.bind("<KeyPress>", self._on_key)
        self.root.bind("<KeyRelease>", self._on_key_release)
        self.root.bind("<FocusOut>", self._on_focus_out)
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self.canvas = tk.Canvas(
            self.root,
            bg=self.COLORS["background"],
            highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.root.after_idle(self._render_scaled)
        self.root.after(100, self.root.focus_force)
        self.root.after(self.TICK_MS, self._tick)

    def _on_canvas_resize(self, event: tk.Event) -> None:
        size = (event.width, event.height)

        if event.width <= 1 or event.height <= 1:
            return

        if size == self._last_canvas_size:
            return

        self._last_canvas_size = size

        # Ne pas redessiner pendant une animation : cela interromprait
        # le déplacement des sprites.
        if self._animating:
            self._resize_pending = True
            return

        self._render_scaled(event.width, event.height)

    def _render_scaled(self, width: int | None = None, height: int | None = None) -> None:
        if width is None:
            width = self.canvas.winfo_width()
        if height is None:
            height = self.canvas.winfo_height()

        if width <= 1 or height <= 1:
            return

        # Échelle uniforme : le jeu conserve ses proportions.
        self.display_scale = min(
            width / self.base_width,
            height / self.base_height,
        )

        # Centrage : les espaces restants restent noirs.
        offset_x = (width - self.base_width * self.display_scale) / 2
        offset_y = (height - self.base_height * self.display_scale) / 2

        self._render()
        self.canvas.scale(
            "all",
            0,
            0,
            self.display_scale,
            self.display_scale,
        )
        self.canvas.move("all", offset_x, offset_y)
    
    def _render(self) -> None:
        self.canvas.delete("all")
        self._draw_hud()
        self._draw_border()
        self._draw_maze()
        self._draw_footer()
        if self.game.status is not GameStatus.PLAYING:
            self._draw_end_message()

    def _draw_hud(self) -> None:
        font = ("DejaVu Sans Mono", 15, "bold")
        canvas_width = self.base_width
        extra_x = int(canvas_width * 0.39)
        multiplier_start = canvas_width - 205
        self.canvas.create_text(20, 7, text="SPECIAL", fill=self.COLORS["white"], anchor="nw", font=font)
        self.canvas.create_text(extra_x, 7, text="EXTRA", fill=self.COLORS["white"], anchor="nw", font=font)
        self._draw_letter_meter(20, 30, "SPECIAL", self.game.special_letters, self.COLORS["red"])
        self._draw_letter_meter(extra_x, 30, "EXTRA", self.game.extra_letters, self.COLORS["yellow"])

        x_positions = (multiplier_start, multiplier_start + 65, multiplier_start + 130)
        for multiplier, x in zip((2, 3, 5), x_positions):
            active = self.game.multiplier >= multiplier
            color = self.COLORS["blue"] if active and multiplier == 2 else (
                self.COLORS["white"] if active else self.COLORS["muted"]
            )
            self.canvas.create_text(
                x, 12, text=f"x{multiplier}", fill=color, anchor="nw", font=font,
            )

    def _draw_letter_meter(self, x: int, y: int, word: str, collected: set[str], color: str) -> None:
        for index, letter in enumerate(word):
            left = x + index * 21
            fill = color if letter in collected else self.COLORS["white"]
            self.canvas.create_rectangle(left, y, left + 18, y + 15, fill=fill, outline="")

    def _draw_border(self) -> None:
        for col in range(self.game.width + 2):
            self._draw_border_tile(self.board_x + col * self.TILE, self.board_y)
            self._draw_border_tile(
                self.board_x + col * self.TILE,
                self.board_y + (self.game.height + 1) * self.TILE,
            )
        for row in range(self.game.height):
            for col in (0, self.game.width + 1):
                self._draw_border_tile(
                    self.board_x + col * self.TILE,
                    self.play_y + row * self.TILE,
                )
        self.canvas.create_rectangle(
            self.play_x,
            self.play_y,
            self.play_x + self.game.width * self.TILE,
            self.play_y + self.game.height * self.TILE,
            outline=self.COLORS["wall"],
            width=5,
        )

    def _draw_border_tile(self, x: int, y: int) -> None:
        self.canvas.create_rectangle(
            x + 1, y + 1, x + self.TILE - 1, y + self.TILE - 1,
            fill=self.COLORS["white"], outline=self.COLORS["background"], width=2,
        )

    def _draw_maze(self) -> None:
        phase_colors = {
            "red": self.COLORS["red"],
            "yellow": self.COLORS["yellow"],
            "blue": self.COLORS["blue"],
        }
        for row_index, row in enumerate(self.game.grid):
            for col_index, cell in enumerate(row):
                center_x, center_y = self._node_center((row_index, col_index))
                if cell.wall:
                    self.canvas.create_rectangle(
                        center_x - 5, center_y - 5, center_x + 5, center_y + 5,
                        fill=self.COLORS["wall"], outline="",
                    )
                    continue
                if cell.flower:
                    self._draw_flower(center_x, center_y)
                if cell.bonus is not None:
                    self._draw_bonus(
                        cell.bonus.kind, cell.bonus.letter, center_x, center_y,
                        phase_colors[self.game.circle_color],
                    )

        for edge in self.game.wall_edges:
            self._draw_edge(edge, self.COLORS["wall"], 7, "pink-wall")
        for turnstile in self.game.turnstiles:
            self._draw_turnstile(turnstile)

        player_x, player_y = self._node_center(self.game.player)
        self._draw_sprite(player_x, player_y, self.PLAYER_SPRITE, tag="player")

        for index, insect in enumerate(self.game.insects):
            insect_x, insect_y = self._node_center(insect)
            self._draw_sprite(
                insect_x, insect_y, self.INSECT_SPRITE, tag=f"insect-{index}"
            )

    def _node_center(self, position: tuple[int, int]) -> tuple[int, int]:
        row, col = position
        return (
            self.play_x + col * self.TILE + self.TILE // 2,
            self.play_y + row * self.TILE + self.TILE // 2,
        )

    def _draw_edge(self, edge: tuple[tuple[int, int], tuple[int, int]], color: str, thickness: int, tag: str) -> None:
        first_x, first_y = self._node_center(edge[0])
        second_x, second_y = self._node_center(edge[1])
        if first_y == second_y:
            boundary_x = (first_x + second_x) // 2
            bounds = (
                boundary_x - thickness // 2, first_y - self.TILE // 2,
                boundary_x + thickness // 2, first_y + self.TILE // 2,
            )
        else:
            boundary_y = (first_y + second_y) // 2
            bounds = (
                first_x - self.TILE // 2, boundary_y - thickness // 2,
                first_x + self.TILE // 2, boundary_y + thickness // 2,
            )
        self.canvas.create_rectangle(*bounds, fill=color, outline="", tags=(tag,))

    def _draw_turnstile(self, turnstile: Turnstile) -> None:
        row, col = turnstile.pivot
        top_left = self._node_center((row, col))
        top_right = self._node_center((row, col + 1))
        bottom_left = self._node_center((row + 1, col))
        center_x = (top_left[0] + top_right[0]) // 2
        center_y = (top_left[1] + bottom_left[1]) // 2
        horizontal = turnstile.orientation == "horizontal"
        if horizontal:
            bounds = (
                center_x - self.TILE, center_y - 4,
                center_x + self.TILE, center_y + 4,
            )
        else:
            bounds = (
                center_x - 4, center_y - self.TILE,
                center_x + 4, center_y + self.TILE,
            )
        self.canvas.create_rectangle(
            *bounds, fill=self.COLORS["turnstile"], outline="",
            tags=("turnstile-arm",),
        )
        self.canvas.create_rectangle(
            center_x - 3, center_y - 3, center_x + 3, center_y + 3,
            fill=self.COLORS["pivot"], outline="", tags=("turnstile-pivot",),
        )

    def _draw_flower(self, center_x: int, center_y: int) -> None:
        color = self.COLORS["flower"]
        pixels = ((-3, 0), (-1, -2), (1, -2), (3, 0), (-1, 2), (1, 2), (-1, 0), (1, 0))
        for dx, dy in pixels:
            self.canvas.create_rectangle(
                center_x + dx, center_y + dy,
                center_x + dx + 2, center_y + dy + 2,
                fill=color, outline="",
            )

    def _draw_bonus(self, kind: str, letter: str, center_x: int, center_y: int, color: str) -> None:
        if kind == "heart":
            heart = (".XX.XX.", "XXXXXXX", "XXXXXXX", ".XXXXX.", "..XXX..", "...X...")
            self._draw_pixel_pattern(center_x, center_y, heart, {"X": color}, 2)
            return
        self.canvas.create_rectangle(
            center_x - 9, center_y - 9, center_x + 9, center_y + 9,
            fill=color, outline=self.COLORS["white"], width=1,
        )
        self.canvas.create_text(
            center_x, center_y, text=letter, fill=self.COLORS["background"],
            font=("DejaVu Sans Mono", 10, "bold"),
        )

    def _draw_sprite(
        self,
        center_x: int,
        center_y: int,
        rows: Sequence[str],
        tag: str | None = None,
    ) -> None:
        self._draw_pixel_pattern(
            center_x, center_y, rows, self.PIXEL_COLORS, 4, tag=tag
        )

    def _draw_pixel_pattern(
        self,
        center_x: int,
        center_y: int,
        rows: Sequence[str],
        palette: dict[str, str],
        pixel_size: int,
        tag: str | None = None,
    ) -> None:
        width = max(len(row) for row in rows)
        left = center_x - width * pixel_size // 2
        top = center_y - len(rows) * pixel_size // 2
        for row_index, row in enumerate(rows):
            for col_index, pixel in enumerate(row):
                color = palette.get(pixel)
                if color is None:
                    continue
                x0 = left + col_index * pixel_size
                y0 = top + row_index * pixel_size
                self.canvas.create_rectangle(
                    x0, y0, x0 + pixel_size, y0 + pixel_size,
                    fill=color, outline="", tags=(tag,) if tag else (),
                )

    def _draw_footer(self) -> None:
        y = self.board_y + (self.game.height + 2) * self.TILE + 12
        self._draw_sprite(40, y + 14, self.PLAYER_SPRITE)
        status = (
            f"VIES {self.game.lives}   TOURS {self.game.turns}/{self.game.max_turns}   "
            f"FLEURS {self.game.flowers_left}   x{self.game.multiplier}"
        )
        self.canvas.create_text(
            78, y + 3, text=status, fill=self.COLORS["muted"], anchor="nw",
            font=("DejaVu Sans Mono", 10, "bold"),
        )
        self.canvas.create_text(
            78, y + 23, text="ZQSD / FLECHES   X ATTENDRE   M QUITTER",
            fill=self.COLORS["muted"], anchor="nw", font=("DejaVu Sans Mono", 8),
        )
        self.canvas.create_text(
            self.board_x + (self.game.width + 2) * self.TILE - 4,
            y + 20,
            text=str(self.game.score),
            fill=self.COLORS["white"],
            anchor="e",
            font=("DejaVu Sans Mono", 22, "bold"),
        )

    def _draw_end_message(self) -> None:
        center_x = self.play_x + self.game.width * self.TILE // 2
        center_y = self.play_y + self.game.height * self.TILE // 2
        color = self.COLORS["yellow"] if self.game.status is GameStatus.WON else self.COLORS["red"]
        self.canvas.create_rectangle(
            center_x - 190, center_y - 32, center_x + 190, center_y + 32,
            fill=self.COLORS["background"], outline=color, width=3,
        )
        self.canvas.create_text(
            center_x, center_y, text=self.game.message, fill=color,
            font=("DejaVu Sans Mono", 12, "bold"),
        )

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

    def _tick(self) -> None:
        if self.game.status is not GameStatus.PLAYING:
            return

        old_positions = [self.game.player, *self.game.insects]

        command = self.pending_command or self.held_command
        self.pending_command = None
        self.game.step(command)

        new_positions = [self.game.player, *self.game.insects]
        self._render_scaled()

        if self.game.status is GameStatus.PLAYING:
            self._animate_sprites(old_positions, new_positions)

    def _animate_sprites(
        self,
        old_positions: list[tuple[int, int]],
        new_positions: list[tuple[int, int]],
    ) -> None:
        movements = []

        for index, (old, new) in enumerate(zip(old_positions, new_positions)):
            if old == new:
                continue

            tag = "player" if index == 0 else f"insect-{index - 1}"
            old_x, old_y = self._node_center(old)
            new_x, new_y = self._node_center(new)

            # _render() a dessiné les sprites sur leurs nouvelles cases.
            # On les replace au départ pour lancer l'animation.
            self.canvas.move(
                tag,
                (old_x - new_x) * self.display_scale,
                (old_y - new_y) * self.display_scale,
            )

            movements.append((
                            tag,
                            (new_x - old_x) * self.display_scale / self.ANIMATION_FRAMES,
                            (new_y - old_y) * self.display_scale / self.ANIMATION_FRAMES,
                        ))

        if not movements:
            if self._resize_pending:
                self._resize_pending = False
                self._render_scaled()

            self._schedule_next_tick()
            return

        self._animating = True
        frame = 0

        def animate_frame() -> None:
            nonlocal frame
            frame += 1

            for tag, dx, dy in movements:
                self.canvas.move(tag, dx, dy)

            if frame < self.ANIMATION_FRAMES:
                self.root.after(self.ANIMATION_FRAME_MS, animate_frame)
            else:
                self._animating = False

                if self._resize_pending:
                    self._resize_pending = False
                    self._render_scaled()

                self._schedule_next_tick()

        animate_frame()

    def _schedule_next_tick(self) -> None:
        if self.game.status is GameStatus.PLAYING:
            self.root.after(self.TICK_MS, self._tick)

    def _quit(self) -> None:
        if self.game.status is GameStatus.PLAYING:
            self.game.step("m")
        self.root.destroy()


def run_graphical(game: Game) -> None:
    root = tk.Tk()
    LadyBugWindow(root, game)
    root.mainloop()
