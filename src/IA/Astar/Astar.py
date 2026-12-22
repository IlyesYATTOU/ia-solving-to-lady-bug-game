import copy
import heapq
import itertools
from collections import deque

from Game.layout import Position, edge_key
from Game.model import MOVES, Game, GameStatus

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
            while queue:
                current = queue.popleft()
                for dr, dc in MOVES.values():
                    neighbor = (current[0] + dr, current[1] + dc)
                    if neighbor in dist or not game.is_open(neighbor):
                        continue
                    if edge_key(current, neighbor) in game.wall_edges:
                        continue
                    dist[neighbor] = dist[current] + 1
                    queue.append(neighbor)
            self._cache[source]=dist
        return self._cache[source]

def flower_positions(game: Game):
    return [(lig,col) for lig, cells in enumerate(game.grid) for col, cell in enumerate(cells) if cell.flower]

def nearest_flower(game, distances, flowers): #distance réelle jusqu'à la fleur la plus proche, 0 si aucune fleur
    if not flowers:
        return 0
    reach = distances.from_cell(game.player)
    return min(reach.get(f, 10**6) for f in flowers)

def candidate_moves(game):
    lig, col = game.player
    moves=[]
    for command, (dr,dc) in MOVES.items():
        target = (lig+dr, col+dc)
        if game.is_open(target) and edge_key(game.player, target) not in game.wall_edges:
            moves.append(command)
    moves.append("x")
    return moves

def state_key(game):
    return(game.player, tuple(game.insects), game.turns, game.lives, game.flowers_left, tuple(t.orientation for t in game.turnstiles))

def plan(game, max_nodes: int =3000): #renvoie la prochaine commande (z,q,s,d ou x)
    #A* sur des copies du jeu
    #cout d'un pas =1
    #un noeud où une vie est perdue est élagué
    
    distances = Distances(game)
    flowers = flower_positions(game)
    start_lives = game.lives
    start_flowers = game.flowers_left
    start_turns = game.turns

    counter = itertools.count()
    root = copy.deepcopy(game)
    heap = [(nearest_flower(root, distances, flowers), next(counter), 0, root, None)]
    seen = {state_key(root)}
    fallback: tuple[tuple[int, int], str] | None = None
    expanded = 0
    while heap and expanded < max_nodes:
        _, _, g_cost, node, first = heapq.heappop(heap)
        expanded += 1
        for command in candidate_moves(node):
            child = copy.deepcopy(node)
            child.step(command)
            if child.lives < start_lives:
                continue
            first_move = first or command
            if child.flowers_left < start_flowers or child.status is not GameStatus.PLAYING:
                return first_move
            key = state_key(child)
            if key in seen:
                continue
            seen.add(key)
            h = nearest_flower(child, distances, flowers)
            quality = (child.turns - start_turns, -h)
            if fallback is None or quality > fallback[0]:
                fallback = (quality, first_move)
            heapq.heappush(heap, (g_cost + 1 + h, next(counter), g_cost + 1, child, first_move))
    if fallback:
        return fallback[1] 
    else :
        return "x"
