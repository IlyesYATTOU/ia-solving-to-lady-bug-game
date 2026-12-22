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

## Documentation

- [Index de la documentation du jeu](Documentation/Game/README.md)
- [Cadre académique et livrables](Documentation/Game/cadre-academique.md)
- [Règles et adaptations](Documentation/Game/regles-et-implementation.md)
- [Carte et tourniquets](Documentation/Game/carte.md)
- [Architecture et IA](Documentation/Game/architecture-et-ia.md)
- [Lancement et tests](Documentation/Game/tests-et-lancement.md)
- [Sources et bibliographie](Documentation/Game/sources.md)
- [Workflow de codage assisté par IA](Documentation/Game/workflow-assiste-par-ia.md)