from src.Game.state import get_state
from src.Game.model import MOVES, Game, GameStatus
from src.Game.layout import Position, edge_key
from collections import deque

def Manhattan(node, goal):
    return abs(node[0] -goal[0]) + abs(node[1] - goal[1])

class Distances:
    def __init__(self, game: Game):
        self._game = game
        self._cache: dict[Position, dict[Position, int]] = {}

    def from_cell(self, source: Position):
        if source not in self._cache:
            game = self._game
            dist = {source:0}
            queue = deque([source])
            while queue: current= queue.popleft()
            for dr, dc in MOVES.values():
                next = (current[0] +dr, current[1]+dc)
                if next in dist or not game.is_open(next):
                    continue
                if edge_key(current, next) in game.wall_edges:
                    continue
                dist[next] = dist[current]+1
                queue.append(next)
            self._cache[source]=dist
        return self._cache[source]

def flower_positions(game: Game):
    return [(lig,col) for lig, cells in enumerate(game.grid) for col, cell in enumerate(cells) if cell.flower]

def nearest_flower(game, distances, flowers):
    if not flowers:
        return 0
    reach = distances.from_cell(game.player)
    return min(reach.get(f, 10**6) for f in flowers)

