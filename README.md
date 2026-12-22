# IA Solving to Lady Bug Game

Réimplémentation en Python du jeu d'arcade *Lady Bug*, avec un algorithme génétique qui apprend à jouer. Projet Intelligence Artificielle 1 de TELECOM Nancy (2026-2027).

La coccinelle parcourt un labyrinthe de 11 × 11 points et de 20 tourniquets pivotants, ramasse les objets et évite les insectes. Ceux-ci la poursuivent par le plus court chemin (BFS) quand elle est à 3 pas ou moins, et se déplacent au hasard sinon.

**Technologies** : Python, Tkinter, NumPy, PyGAD

## Aperçu

Une partie jouée par le meilleur génome appris (`python3 main.py --agent best`) :

![La coccinelle dirigée par l'IA ramasse les fleurs et fait tourner les tourniquets](captures/partie-ia.gif)

Extrait des tours 37 à 110 environ. Le résultat complet de cette partie est donné [plus bas](#résultat-du-meilleur-génome).

## Installation

Prérequis : Python 3.12 ou plus récent, et Tkinter pour la version graphique (`sudo apt install python3-tk`).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Jouer au clavier ne demande aucune dépendance. Rejouer le meilleur génome demande `numpy`, et l'apprentissage `numpy` et `pygad`. C'est la version de `numpy` figée dans `requirements.txt` qui exige Python 3.12.

## Jouer

```bash
python3 main.py                   # version graphique
python3 main.py --mode terminal   # version terminal
python3 main.py --seed 17         # insectes reproductibles
```

| Touche | Action |
|---|---|
| Flèches (version graphique) ou `Z` `Q` `S` `D` | Se déplacer |
| `X` (ou Espace en version graphique) | Attendre |
| `M` (ou Échap en version graphique) | Quitter |

Dans le terminal, validez chaque commande avec Entrée. La partie avance même sans commande. Extrait d'une partie lancée avec `--mode terminal --seed 17` (les 12 dernières lignes du plateau sont omises) :

```text
#######################
#* O * * H * S * O * *#
# +|+|+ +#+ +#+ +|+|+ #
#*#* *#O *#*#O *#* *#*#
# +#+ +|+|+ +|+|+ +#+ #
#O-* O * * * * O P O-*#
# + +|+|+#+ +#+|+|+ + #
#*-E#* O *#*#O * *#C-*#
# +#+ +|+|+ +|+|+ +#+ #
#* X  #* H * H *#* X *#
# +#+ + + + + + + +#+ #
[...]
Score     20 | Vies 3 | Tours 12/300 | Fleurs 81 | x1 (yellow)
```

`*` est une fleur, `#` un mur, `O` un pivot, `-` et `|` un bras de tourniquet, `H` un cœur et `X` une tête de mort (ou la lettre X d'EXTRA).

## Agents

```bash
python3 main.py --agent best                         # meilleur génome appris
python3 main.py --agent random --seed 42             # actions aléatoires
python3 main.py --agent genotype --actions 0,3,3,4   # suite d'actions donnée
python3 main.py --mode apprentissage                 # relance l'apprentissage
```

Actions : `0` haut, `1` bas, `2` gauche, `3` droite, `4` attendre.

Les agents jouent dans la fenêtre graphique. `--agent best` utilise toujours la partie de l'apprentissage (graine 42).

L'apprentissage utilise tous les cœurs du processeur, sur 3000 générations au plus, et **remplace** `best_genome.npy` à la fin. La courbe de progression n'est tracée que si `matplotlib` est installé.

### Résultat du meilleur génome

Avec les règles actuelles, `best_genome.npy` **perd la partie** : ses 3 vies sont épuisées au tour 202, avec 1470 points et 31 fleurs restantes sur 83.

Il a été appris avant que tous les insectes ne poursuivent la coccinelle. Avec les règles de l'époque, il finissait les 300 tours avec 3 vies, 3310 points et 2 fleurs restantes. L'apprentissage doit être relancé pour l'adapter.

### Recherche A* (en cours)

`plan(game)`, dans `src/IA/Astar/Astar.py`, calcule le prochain coup vers la fleur la plus proche. Elle fonctionne, mais n'est pas encore reliée à `main.py` : `--agent astar --actions 3` répète seulement l'action donnée. Son état est décrit dans [Architecture et IA](Documentation/Game/architecture-et-ia.md).

## Tests

```bash
python3 -m unittest discover -s Tests
```

Les 55 tests couvrent le moteur, le terminal, les agents, l'algorithme génétique et les bases d'A*. Les deux tests de l'algorithme génétique sont ignorés si `numpy` est absent.

## Structure

```text
main.py             Lanceur
src/Game/           Moteur, interfaces graphique et terminal, agents
src/IA/Genetique/   Algorithme génétique
src/IA/Astar/       Recherche A* (en cours)
best_genome.npy     Meilleur génome appris
Tests/              Tests unitaires
Documentation/Game/ Règles, carte, architecture et sources
captures/           Images de ce README
```

La [documentation du jeu](Documentation/Game/README.md) détaille les règles et les différences avec le jeu d'origine.

## Limites

- Seul le premier niveau est reproduit.
- Un génome est une suite fixe d'actions : il ne s'adapte ni à une autre graine, ni à un changement de règles.
- Le mot EXTRA ne peut pas être complété, car seules ses lettres E et X sont posées sur la carte.

## Équipe

Ilyes Yattou, Wissem Zidane et Clara.
