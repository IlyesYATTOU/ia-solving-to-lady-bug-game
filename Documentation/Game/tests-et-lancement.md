# Lancement et tests

## Prérequis

- Python 3.10 ou plus récent.
- Tkinter pour le mode graphique. Le mode terminal utilise la bibliothèque standard.
- Aucune dépendance Python externe n’est actuellement requise.

## Lancer une partie

Depuis la racine du dépôt :

```bash
python3 main.py --mode graphique
python3 main.py --mode terminal
```

Sans `--mode`, l’interface graphique est lancée. Une graine peut être fournie pour rendre les choix aléatoires des insectes reproductibles :

```bash
python3 main.py --mode terminal --seed 17
```

En mode graphique, les flèches ou `z`, `q`, `s`, `d` dirigent la coccinelle ; maintenir une touche répète le déplacement. `x` ou espace attend ; `m` ou Échap quitte.

En mode terminal, saisir une lettre puis valider avec Entrée : `z`, `q`, `s`, `d`, `x` ou `m`. Le jeu continue d’avancer pendant l’attente. `Ctrl+C` quitte proprement.

## Lancer les tests

```bash
python3 -m unittest discover -s Tests -v
```

La suite actuelle contient 21 tests. Elle vérifie notamment :

- dimensions et empreinte fixe de la carte ;
- accessibilité des points, murs roses et superposition des tourniquets ;
- rotation des tourniquets lors d’un passage depuis les deux côtés ;
- BFS de poursuite des insectes ;
- score, cœurs, lettres et multiplicateur ;
- collisions, vies et conditions de fin ;
- progression sans entrée, EOF et interruption dans le terminal.

Des contrôles Tkinter complémentaires ont vérifié le rendu du plateau 11×11, les nombres de segments affichés et l’absence de textes HUD coupés. La comparaison pixel des murs à l’image de référence est un contrôle de transcription effectué pendant le développement ; le fichier image lui-même n’est pas une dépendance d’exécution du projet.
