# Lady Bug — Projet IA 1

**TELECOM Nancy — FISE 2A, FISA 2A — 2026–2027**  
**Projet Intelligence Artificielle 1 : Conception d’un agent pour Lady Bug**

Ce dépôt contient une réimplémentation Python jouable de Lady Bug, avec un moteur commun, une interface graphique Tkinter et une interface terminal. Le niveau fixe reprend la carte pixel art de référence : 11×11 points, murs roses fixes et 20 tourniquets verts pivotants.

## État du projet

Le jeu et les comportements des ennemis sont implémentés. Chaque insecte suit un plus court chemin, calculé par parcours en largeur (BFS), quand la coccinelle est à 3 pas au plus ; sinon il se déplace aléatoirement. **Ces comportements sont ceux des adversaires : l’agent autonome qui contrôle la coccinelle, attendu par le sujet, reste à concevoir et à intégrer.** Le détail de cette distinction et les prochaines étapes sont dans [Architecture et IA](Documentation/Game/architecture-et-ia.md).

## Démarrer

Python 3.10 ou plus récent est requis ; Tkinter est requis pour l’interface graphique.

```bash
python3 main.py --mode graphique
python3 main.py --mode terminal
python3 -m unittest discover -s Tests -v
```

## Lancer le jeu, l'agent et l'apprentissage

Tout se lance depuis la racine du dépôt avec `main.py` :

```bash
python3 main.py                                      # jeu graphique au clavier
python3 main.py --mode terminal                      # jeu dans le terminal
python3 main.py --mode apprentissage                 # lance l'apprentissage génétique (sauvegarde best_genome.npy)
python3 main.py --agent best                         # joue le meilleur génome trouvé par l'apprentissage
python3 main.py --agent random --seed 42             # joue un génome aléatoire de 300 actions (même seed = même partie)
python3 main.py --agent genotype --actions 0,3,3,4   # joue une liste d'actions donnée (0 haut, 1 bas, 2 gauche, 3 droite, 4 attendre)
```

Les options `--agent` ne fonctionnent qu'en mode graphique (le défaut). `--seed` rend les insectes reproductibles. Les parties jouées par `--agent best` utilisent le même niveau que l'apprentissage.

Vérification de la simulation génétique, depuis le dossier `src` :

```bash
cd src
python3 -m IA.Genetique.GA --test    # vérifie que la simulation donne le même résultat que le jeu
```

L'apprentissage utilise tous les cœurs du processeur et peut prendre plusieurs minutes (jusqu'à 3000 générations). Il faut installer `pygad` (voir `requirements.txt`) pour le lancer ; le jeu et `--agent best` n'en ont pas besoin.

Sous WSL, la fenêtre graphique demande `tkinter` : `sudo apt install python3-tk`. Sans lui, le lanceur l'indique. Une autre option est d'utiliser le Python Windows : `python.exe main.py --agent best`.

## Documentation

- [Index de la documentation du jeu](Documentation/Game/README.md)
- [Cadre académique et livrables](Documentation/Game/cadre-academique.md)
- [Règles et adaptations](Documentation/Game/regles-et-implementation.md)
- [Carte et tourniquets](Documentation/Game/carte.md)
- [Architecture et IA](Documentation/Game/architecture-et-ia.md)
- [Lancement et tests](Documentation/Game/tests-et-lancement.md)
- [Sources et bibliographie](Documentation/Game/sources.md)
- [Workflow de codage assisté par IA](Documentation/Game/workflow-assiste-par-ia.md)