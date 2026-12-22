# Lady Bug — Une IA génétique qui apprend à jouer

Réimplémentation en Python du jeu d'arcade *Lady Bug*, avec un algorithme génétique qui apprend à jouer. Projet Intelligence Artificielle 1 de TELECOM Nancy (2026-2027).

La coccinelle parcourt un labyrinthe de 11 × 11 points et de 20 tourniquets pivotants, ramasse les objets et évite les insectes. Ceux-ci la poursuivent par le plus court chemin (BFS) quand elle est à 3 pas ou moins, et se déplacent au hasard sinon.

## Installation

Prérequis : Python 3.10 ou plus récent, et Tkinter pour la version graphique (`sudo apt install python3-tk`).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Jouer au clavier ne demande aucune dépendance. L'apprentissage utilise `numpy` et `pygad`. Les versions figées dans `requirements.txt` peuvent exiger un Python plus récent que le jeu.

## Jouer

```bash
python3 main.py                   # version graphique
python3 main.py --mode terminal   # version terminal
```

| Touche | Action |
|---|---|
| Flèches (version graphique) ou `Z` `Q` `S` `D` | Se déplacer |
| `X` (ou Espace en version graphique) | Attendre |
| `M` (ou Échap en version graphique) | Quitter |

Dans le terminal, validez chaque commande avec Entrée.

## Agents

```bash
python3 main.py --agent best                         # meilleur génome appris
python3 main.py --agent random --seed 42             # actions aléatoires
python3 main.py --agent genotype --actions 0,3,3,4   # suite d'actions donnée
python3 main.py --mode apprentissage                 # relance l'apprentissage
```

Actions : `0` haut, `1` bas, `2` gauche, `3` droite, `4` attendre.

L'apprentissage utilise tous les cœurs du processeur, peut durer plusieurs minutes et enregistre son résultat dans `best_genome.npy`. Un agent A* est en cours de développement dans `src/IA/Astar/`.

## Tests

```bash
python3 -m unittest discover -s Tests
```

## Structure

```text
main.py             Lanceur
src/Game/           Moteur, interfaces graphique et terminal, agents
src/IA/Genetique/   Algorithme génétique
src/IA/Astar/       Recherche A* (en cours)
best_genome.npy     Meilleur génome appris
Tests/              Tests unitaires
Documentation/Game/ Règles, carte, architecture et sources
```

La [documentation du jeu](Documentation/Game/README.md) détaille les règles et les différences avec le jeu d'origine.

## Équipe

Ilyes Yattou, Wissem Zidane et Clara.
