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
| `src/Game/__main__.py` | Sélection de l’interface avec `--mode` |
| `Tests/test_model.py` | Tests du moteur et de la carte |
| `Tests/test_terminal.py` | Tests de progression et de sortie du mode terminal |

Le moteur ne dépend pas des interfaces. Chaque interface envoie une commande au moteur, puis redessine l’état reçu. Cela permet de tester les règles sans ouvrir la fenêtre graphique.

## IA déjà présente : comportements ennemis

Chaque insecte adverse alterne entre deux comportements :

1. Poursuite : si la coccinelle est à 3 pas au plus, il calcule un plus court chemin avec un parcours en largeur (BFS), puis avance d’une liaison vers elle.
2. Errance : sinon, il choisit au hasard une liaison voisine accessible avec le générateur pseudo-aléatoire de Python. La graine `--seed` permet de rendre les essais reproductibles.
## Agent autonome joueur : à faire

La coccinelle est actuellement pilotée par les touches. **Aucun agent ne choisit encore automatiquement ses actions.** Pour répondre au sujet, une prochaine étape consiste à définir une interface d’agent (observation de l’état, action parmi les directions et l’attente), puis à implémenter une méthode de décision autre qu’un ensemble de règles préparées à la main.

Piste cohérente avec le moteur actuel : formaliser un état comprenant la position de la coccinelle, les fleurs restantes, les positions adverses et l’orientation des tourniquets, puis comparer une recherche de planification et une méthode d’apprentissage. Les critères d’évaluation peuvent inclure le taux de victoire, le score moyen, les vies restantes et le temps de calcul sur plusieurs graines. Cette piste est une proposition ; elle n’est pas encore codée.

## Boucle de jeu

À chaque tick, le moteur reçoit une commande de la coccinelle, applique les murs et les tourniquets, collecte l’objet éventuel, déplace les ennemis, vérifie les collisions et les conditions de fin. Les deux interfaces appellent ce même moteur, à leur cadence respective.
