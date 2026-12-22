"""Algorithme génétique (PyGAD) qui apprend une séquence d'actions pour la coccinelle de Ladybug.

Un individu = séquence de MAX_TURNS actions (0 haut, 1 bas, 2 gauche, 3 droite, 4 attendre).
La fitness vient d'une simulation complète de la partie (déterministe grâce à la graine).

Depuis la racine du dépôt :
    python3 main.py --mode apprentissage      lance l'évolution (remplace best_genome.npy)
    python3 main.py --agent best              rejoue le meilleur génome

Depuis `src/` :
    python3 -m IA.Genetique.GA --test         vérifie la simulation
"""
from __future__ import annotations

import itertools
import os
import sys
from dataclasses import dataclass
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from Game.agent import command_of, genotype_agent, play_actions
from Game.model import MAX_TURNS, MOVES, Game, GameStatus
from Game.state import get_state

# ==================================================================================================
# VARIABLES GLOBALES (à modifier librement)
# ==================================================================================================
SEED = 42                         # graine de l'algorithme génétique
GAME_SEED = SEED                  # graine de la partie (la changer = changer le niveau « vu »)
N_SOLUTIONS = 150                 # taille de la population
N_GENERATIONS = 3000              # nombre maximal de générations
N_PARENTS_MATING = N_SOLUTIONS // 2   # parents sélectionnés (tournoi) à chaque génération
MUTATION_PROBA = 0.01             # probabilité de mutation aléatoire PAR GÈNE (mutation « de fond »)

CROSSOVER_PROBA = 0.6             # part des enfants obtenus par croisement (le reste = clone muté)
K_TOURNAMENT = 3                  # taille du tournoi
KEEP_ELITISM = 5                  # meilleurs individus recopiés tels quels
STAGNATION_PATIENCE = 1000         # arrêt si le meilleur ne progresse plus pendant N générations
STOP_REQUIRES_ALL_LIVES = True    # arrêt dès WON avec toutes les vies (False : dès WON)

WINDOW_MAX = 15                   # taille maximale de la fenêtre de mutation guidée
WINDOW_GENE_RATE = 0.5            # probabilité de muter chaque gène de la fenêtre
SAFE_MARGIN = 3                   # ticks de marge avant la première mort pour couper le préfixe
INIT_WAIT_PROBA = 0.05            # proba de « attendre » dans la population initiale

# Poids de la fitness
W_WIN = 100_000                   # niveau terminé
W_FLOWER_LEFT = 2_500             # par fleur restante (pénalité)
W_LIFE = 1_000                    # par vie restante
W_KILL = 100                      # par ennemi tué (toujours 0 tant que la mécanique n'existe pas)
W_TICK = 0.5                      # par tick survécu

CACHE_MAX = 50_000                # taille maximale du cache des simulations
WORKERS = os.cpu_count() or 1     # processus utilisés pour simuler une population
LOG_EVERY = 5                     # affichage toutes les N générations
PLOT = True                       # tracer la courbe de fitness à la fin (demande matplotlib)
BEST_GENOME_FILE = Path(__file__).resolve().parents[3] / "best_genome.npy"  # à la racine du dépôt

N_ACTIONS = 5
RNG = np.random.default_rng(SEED)  # hasard des opérateurs génétiques (reproductible)

ACTION_TO_COMMAND = {a: command_of(a) for a in range(N_ACTIONS)}
COMMAND_TO_ACTION = {c: a for a, c in ACTION_TO_COMMAND.items()}


# ==================================================================================================
# SIMULATION
# ==================================================================================================
@dataclass(frozen=True)
class Summary:
    """Résumé d'une partie jouée par un génome."""
    status: GameStatus
    turns: int                    # ticks joués
    lives: int                    # vies restantes
    flowers_left: int
    kills: int
    first_death: int | None       # indice du gène où la 1re vie est perdue (None : aucune mort)
    last_progress: int | None     # indice du dernier gène ayant produit un progrès (None : aucun)


def new_game() -> Game:
    return Game(seed=GAME_SEED, max_turns=MAX_TURNS)


@lru_cache(maxsize=None)
def initial_lives() -> int:
    return new_game().lives


def simulate_solution(solution) -> Summary:
    """Joue le génome sur une partie neuve et note les événements utiles aux opérateurs."""
    game = new_game()
    agent = genotype_agent([int(a) for a in solution])
    lives, flowers, insects = game.lives, game.flowers_left, len(game.insects)
    kills = 0
    first_death = last_progress = None

    while game.status is GameStatus.PLAYING:
        tick = game.turns                      # indice du gène qui va être joué
        game.step(agent(game))

        if game.lives < lives and first_death is None:
            first_death = tick
        progress = game.flowers_left < flowers
        if len(game.insects) < insects:        # ennemi tué (pas encore implémenté dans le jeu)
            kills += insects - len(game.insects)
            progress = True
        if progress:
            last_progress = tick
        lives, flowers, insects = game.lives, game.flowers_left, len(game.insects)

    return Summary(game.status, game.turns, game.lives, game.flowers_left, kills,
                   first_death, last_progress)


def fitness_of(s: Summary) -> float:
    return (W_WIN * (s.status is GameStatus.WON)
            - W_FLOWER_LEFT * s.flowers_left
            + W_LIFE * s.lives
            + W_KILL * s.kills
            + W_TICK * s.turns)


# --- cache : un génome n'est simulé qu'une fois, et ses infos restent disponibles pour les opérateurs
SUMMARY_CACHE: dict[bytes, Summary] = {}
_POOL: Pool | None = None


def genome_key(genome) -> bytes:
    return np.asarray(genome, dtype=np.int8).tobytes()


def _store(key: bytes, summary: Summary) -> None:
    SUMMARY_CACHE[key] = summary
    if len(SUMMARY_CACHE) > CACHE_MAX:         # on oublie les plus anciens
        for old in list(itertools.islice(SUMMARY_CACHE, CACHE_MAX // 2)):
            del SUMMARY_CACHE[old]


def get_summary(genome) -> Summary:
    key = genome_key(genome)
    summary = SUMMARY_CACHE.get(key)
    if summary is None:
        summary = simulate_solution(genome)
        _store(key, summary)
    return summary


def evaluate_population(population) -> None:
    """Simule en parallèle les génomes de la population qui ne sont pas encore dans le cache."""
    global _POOL
    missing: dict[bytes, np.ndarray] = {}
    for genome in population:
        key = genome_key(genome)
        if key not in SUMMARY_CACHE:
            missing.setdefault(key, genome)
    if not missing:
        return
    if _POOL is None:
        _POOL = Pool(WORKERS)
    genomes = [[int(a) for a in genome] for genome in missing.values()]
    for key, summary in zip(missing, _POOL.map(simulate_solution, genomes, chunksize=4)):
        _store(key, summary)


def fitness_func(ga_instance, solution, solution_idx):
    # Au premier individu d'une génération, toute la population est simulée d'un coup en parallèle.
    if genome_key(solution) not in SUMMARY_CACHE:
        evaluate_population(ga_instance.population)
    return fitness_of(get_summary(solution))


# ==================================================================================================
# POPULATION INITIALE
# ==================================================================================================
def initialize_population(n_solutions: int, n_genes: int) -> np.ndarray:
    p_move = (1 - INIT_WAIT_PROBA) / (N_ACTIONS - 1)
    probas = [p_move] * (N_ACTIONS - 1) + [INIT_WAIT_PROBA]   # « attendre » = dernière action
    return RNG.choice(N_ACTIONS, size=(n_solutions, n_genes), p=probas).astype(int)


# ==================================================================================================
# MUTATION GUIDÉE (appliquée à un clone d'un parent déjà évalué)
# ==================================================================================================
def leads_to_skull(state: dict, command: str) -> bool:
    delta = MOVES.get(command)
    if delta is None:
        return False
    try:
        row, col = state["player"]
        skulls = {tuple(p) for p in state["skulls"]}
        return (row + delta[0], col + delta[1]) in skulls
    except (TypeError, ValueError, KeyError):   # format inattendu : on ne filtre pas
        return False


def choose_alternative(game: Game, old_action: int) -> int:
    """Action légale (hors crâne) différente de l'ancienne ; l'ancienne si aucune autre."""
    state = get_state(game)
    commands = [*state["legal_moves"], "x"]
    candidates = [COMMAND_TO_ACTION[c] for c in commands
                  if COMMAND_TO_ACTION[c] != old_action and not leads_to_skull(state, c)]
    return int(RNG.choice(candidates)) if candidates else old_action


def pick_window(summary: Summary, n_genes: int) -> tuple[int, int]:
    """Fenêtre [start, end] de taille aléatoire (1 à WINDOW_MAX), bornée à [0, n_genes - 1]."""
    width = int(RNG.integers(1, WINDOW_MAX + 1))
    if summary.status is GameStatus.WON:                      # déjà gagnant : exploration légère
        end = int(RNG.integers(0, max(1, summary.turns)))
    elif summary.first_death is not None:                     # on termine la fenêtre à la mort
        end = summary.first_death
    else:                                                     # pas de mort : après le dernier progrès
        start0 = 0 if summary.last_progress is None else summary.last_progress + 1
        end = start0 + width - 1
    end = min(end, n_genes - 1)
    start = max(0, end - width + 1)
    return start, end


def guided_mutation(genome, summary: Summary) -> np.ndarray:
    """Rejoue le parent jusqu'à la fenêtre, y remplace quelques gènes par des actions légales."""
    parent = np.asarray(genome)
    child = parent.copy()
    start, end = pick_window(summary, len(child))
    mask = RNG.random(end - start + 1) < WINDOW_GENE_RATE
    if not mask.any():
        mask[RNG.integers(len(mask))] = True

    game = new_game()
    for t in range(end + 1):
        if game.status is not GameStatus.PLAYING:
            break
        command = ACTION_TO_COMMAND[int(child[t])]
        if t >= start and mask[t - start]:
            child[t] = choose_alternative(game, int(child[t]))
            command = ACTION_TO_COMMAND[int(child[t])]
        game.step(command)

    if np.array_equal(child, parent):          # rien n'a changé (aucune alternative) : on force
        t = int(RNG.integers(start, end + 1))
        child[t] = (int(child[t]) + int(RNG.integers(1, N_ACTIONS))) % N_ACTIONS
    return child


# ==================================================================================================
# CROISEMENT (préfixe du meilleur parent jusqu'à sa zone sûre + suite de l'autre parent)
# ==================================================================================================
def safe_end(summary: Summary) -> int:
    """Longueur du préfixe qu'on peut garder sans reproduire l'échec."""
    candidates = []
    if summary.first_death is not None:
        candidates.append(summary.first_death - SAFE_MARGIN)
    if summary.last_progress is not None:
        candidates.append(summary.last_progress + 1)
    return max(0, min(candidates)) if candidates else 0


def cross(parent_a: np.ndarray, summary_a: Summary, parent_b: np.ndarray) -> np.ndarray:
    """Coupe aléatoire dans la seconde moitié de la zone sûre de A (évite les clones)."""
    n = len(parent_a)
    high = min(safe_end(summary_a), n)
    low = high // 2
    cut = int(RNG.integers(low, high + 1))
    return np.concatenate([parent_a[:cut], parent_b[cut:]])


def crossover_func(parents, offspring_size, ga_instance):
    """Opérateur PyGAD : croisement avec proba CROSSOVER_PROBA, sinon clone muté (guidé)."""
    n_offspring, _ = offspring_size
    offspring = np.empty(offspring_size, dtype=parents.dtype)
    n_parents = len(parents)

    for k in range(n_offspring):
        if n_parents >= 2 and RNG.random() < CROSSOVER_PROBA:
            i, j = RNG.choice(n_parents, size=2, replace=False)
            a, b = parents[i], parents[j]
            sa, sb = get_summary(a), get_summary(b)
            if fitness_of(sb) > fitness_of(sa):            # le meilleur fournit le préfixe
                a, b, sa, sb = b, a, sb, sa
            child = cross(a, sa, b)
            if np.array_equal(child, a):                   # clone d'un parent : on le mute
                child = guided_mutation(a, sa)
            elif np.array_equal(child, b):
                child = guided_mutation(b, sb)
        else:
            parent = parents[RNG.integers(n_parents)]
            child = guided_mutation(parent, get_summary(parent))
        offspring[k] = child
    return offspring


# ==================================================================================================
# BOUCLE PRINCIPALE
# ==================================================================================================
def on_generation(ga_instance):
    best, best_fit, _ = ga_instance.best_solution(pop_fitness=ga_instance.last_generation_fitness)
    s = get_summary(best)
    gen = ga_instance.generations_completed
    if gen % LOG_EVERY == 0:
        print(f"gen {gen:4d} | fitness {best_fit:10.1f} | {s.status.value:10s} | "
              f"fleurs restantes {s.flowers_left:3d} | vies {s.lives} | ticks {s.turns}")
    if s.status is GameStatus.WON and (not STOP_REQUIRES_ALL_LIVES or s.lives == initial_lives()):
        print(f"Niveau terminé à la génération {gen} : arrêt.")
        return "stop"
    return None


def main() -> None:
    """Lance l'apprentissage (pygad est importé ici, pour que le rejeu ne le demande pas)."""
    import pygad

    global _POOL
    initial_population = initialize_population(N_SOLUTIONS, MAX_TURNS)
    ga_instance = pygad.GA(
        num_generations=N_GENERATIONS,
        num_parents_mating=N_PARENTS_MATING,
        initial_population=initial_population,
        fitness_func=fitness_func,
        gene_type=int,
        gene_space=list(range(N_ACTIONS)),
        parent_selection_type="tournament",
        K_tournament=K_TOURNAMENT,
        keep_elitism=KEEP_ELITISM,
        crossover_type=crossover_func,
        mutation_type="random",
        mutation_probability=MUTATION_PROBA,
        on_generation=on_generation,
        stop_criteria=f"saturate_{STAGNATION_PATIENCE}",
        random_seed=SEED,
    )
    try:
        ga_instance.run()
    finally:
        if _POOL is not None:
            _POOL.close()
            _POOL.join()
            _POOL = None

    best, best_fit, _ = ga_instance.best_solution(pop_fitness=ga_instance.last_generation_fitness)
    s = get_summary(best)
    print("\nMeilleur génome :", s)
    print(f"Fitness : {best_fit:.1f}")
    np.save(BEST_GENOME_FILE, np.asarray(best, dtype=int))
    print(f"Sauvegardé dans {BEST_GENOME_FILE} (rejouable avec genotype_agent).")
    if PLOT:
        try:
            ga_instance.plot_fitness(title="Ladybug - génération vs fitness", linewidth=3)
        except ImportError:
            print("Courbe de fitness non tracée : matplotlib n'est pas installé.")
    return best


# ==================================================================================================
# VÉRIFICATION : la simulation doit donner la même partie que play_actions
# ==================================================================================================
def self_test(n_tests: int = 10) -> bool:
    ok = True
    for i in range(n_tests):
        genome = RNG.integers(0, N_ACTIONS, size=MAX_TURNS)
        s1, s2 = simulate_solution(genome), simulate_solution(genome)
        game = play_actions(new_game(), [int(a) for a in genome])
        reference = (game.status, game.turns, game.lives, game.flowers_left)
        mine = (s1.status, s1.turns, s1.lives, s1.flowers_left)
        same = reference == mine and s1 == s2
        ok &= same
        print(f"test {i}: {'OK' if same else 'ÉCART'} | play_actions={reference} | simulate={mine}")
    print("Tous les tests passent." if ok else "Des écarts existent : vérifier la simulation.")
    return ok


def load_best_genome(path: Path | str = BEST_GENOME_FILE) -> list[int]:
    """Lit le meilleur génome sauvegardé par l'apprentissage (une action par tour)."""
    if not Path(path).exists():
        raise FileNotFoundError(f"Aucun génome trouvé dans {path} : lance d'abord l'apprentissage.")
    return [int(action) for action in np.load(path)]


def play_best_genome(path: Path | str = BEST_GENOME_FILE) -> None:
    """Ouvre la fenêtre graphique et joue le meilleur génome sur la partie de l'apprentissage."""
    from Game.graphical import run_graphical

    genome = load_best_genome(path)
    run_graphical(new_game(), genotype_agent(genome))


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(0 if self_test() else 1)
    elif "--play" in sys.argv:
        play_best_genome()
    else:
        main()