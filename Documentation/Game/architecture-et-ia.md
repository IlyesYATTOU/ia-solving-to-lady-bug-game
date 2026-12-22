# Architecture et IA

## Structure du dépôt

| Fichier | Responsabilité |
| --- | --- |
| `main.py` | Lance le paquet depuis la racine du dépôt |
| `src/Game/layout.py` | Carte du niveau 1 : murs roses, tourniquets, départs, bonus, têtes de mort |
| `src/Game/model.py` | Règles du jeu : `Game.step`, score, objets, collisions, tourniquets, insectes |
| `src/Game/state.py` | `get_state(game)` : vue de la partie pour l'IA, documentée clé par clé |
| `src/Game/graphical.py` | Fenêtre Tkinter, rendu lissé (interpolation, ~60 images/s), commandes clavier |
| `src/Game/terminal.py` | Rendu ASCII, lecture non bloquante et boucle temps réel du terminal |
| `src/Game/agent.py` | Agents : suite d'actions, action répétée, génome aléatoire |
| `src/Game/__main__.py` | Options de la ligne de commande : `--mode`, `--agent`, `--actions`, `--seed` |
| `src/IA/Genetique/GA.py` | Apprentissage génétique et lecture du meilleur génome |
| `src/IA/Astar/Astar.py` | Recherche A*, en cours |
| `Tests/test_model.py` | Tests du moteur et de la carte |
| `Tests/test_terminal.py` | Tests de progression et de sortie du mode terminal |
| `Tests/test_agent.py` | Tests des agents et des suites d'actions |
| `Tests/test_genetique.py` | Tests de la simulation et de la mutation guidée (ignorés sans `numpy`) |
| `Tests/test_astar.py` | Tests des distances, des coups possibles et de `plan` |

Le moteur ne dépend pas des interfaces. Chaque interface envoie une commande au moteur, puis redessine l’état reçu. Cela permet de tester les règles sans ouvrir la fenêtre graphique.

## IA déjà présente : comportements ennemis

Chaque insecte adverse alterne entre deux comportements :

1. Poursuite : si la coccinelle est à 3 pas au plus, il calcule un plus court chemin avec un parcours en largeur (BFS), puis avance d’une liaison vers elle.
2. Errance : sinon, il choisit au hasard une liaison voisine accessible avec le générateur pseudo-aléatoire de Python. La graine `--seed` permet de rendre les essais reproductibles.

## Agents qui jouent la coccinelle

Un agent est une fonction qui reçoit la partie et renvoie une commande (`src/Game/agent.py`).

### Algorithme génétique

`src/IA/Genetique/GA.py` fait évoluer, avec PyGAD, des suites de 300 actions (une par tour). Chaque génome est évalué par une partie complète, toujours avec la graine 42. La fitness récompense la victoire, les vies et les tours joués, et pénalise les fleurs restantes. Les croisements gardent le début du meilleur parent, avant sa première mort, et les mutations guidées remplacent quelques actions par d'autres coups possibles.

Le génome est une suite fixe : il ne réagit pas à ce qui se passe et n'est adapté qu'à la partie et aux règles de son apprentissage. `best_genome.npy` date d'avant la règle qui fait poursuivre la coccinelle par tous les insectes proches :

| Règles | Issue | Score | Vies | Fleurs restantes | Tours |
| --- | --- | --- | --- | --- | --- |
| Au moment de l'apprentissage (commit `2b4961e`) | Temps écoulé | 3310 | 3 | 2 | 300 |
| Actuelles | Plus de vie | 1470 | 0 | 31 | 202 |

Il faut relancer l'apprentissage pour obtenir un génome adapté aux règles actuelles.

### Recherche A* (en cours)

`src/IA/Astar/Astar.py` fournit `plan(game)`, qui renvoie la prochaine commande vers la fleur la plus proche en simulant des copies de la partie. Un chemin qui perd une vie est écarté.

- La fonction s'exécute et ses bases sont testées dans `Tests/test_astar.py`. Appelée à chaque tour, elle a gagné les 30 parties essayées (graines 1 à 29 et 42) sans perdre de vie.
- Les copies contiennent aussi le générateur aléatoire de la partie : la recherche connaît donc à l'avance les déplacements des insectes. Ces résultats ne valent pas pour un agent qui ne verrait que l'état visible.
- Elle n'est pas reliée au lanceur : `--agent astar --actions 3` répète seulement l'action donnée.
- `Manhattan` n'est pas encore utilisée.

## Boucle de jeu

À chaque tick, le moteur reçoit une commande de la coccinelle, applique les murs et les tourniquets, collecte l’objet éventuel, déplace les ennemis, vérifie les collisions et les conditions de fin. Les deux interfaces appellent ce même moteur, à leur cadence respective.
