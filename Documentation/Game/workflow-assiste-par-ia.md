# Workflow de codage assisté par IA

## Agent et outils utilisés

GitHub Copilot a servi d’assistant de programmation pendant la réalisation : recherche dans le dépôt, propositions de code et de tests, explication des erreurs, puis vérification des changements. Cela décrit le **workflow de développement**, pas le joueur artificiel du jeu.

Les outils utilisés par l’agent étaient :

| Outil | Utilisation dans ce projet |
| --- | --- |
| Recherche et lecture du workspace VS Code (`file_search`, `grep_search`, `read_file`, `list_dir`) | Examiner l’arborescence, retrouver les fichiers utiles et lire le code et la documentation avant modification. |
| Consultation de pages web (`fetch_webpage`) | Consulter les pages Wikipédia et StrategyWiki fournies comme références de règles. |
| Outils Python/Pylance (`configure_python_environment`, `mcp_pylance_mcp_s_pylanceRunCodeSnippet`) | Configurer l’interpréteur du projet et exécuter des contrôles ciblés du moteur, de la carte, de Tkinter et des simulations. |
| Diagnostics Pylance (`get_errors`) | Vérifier les erreurs de langage et les diagnostics dans les fichiers Python modifiés. |
| Terminal (`run_in_terminal`) | Lancer `unittest`, démarrer les interfaces et contrôler l’état du dépôt avec Git. |
| Édition du workspace (`apply_patch`) | Appliquer les changements de code, tests et documentation de manière ciblée. |
| Visualisation d’images (`view_image`) | Examiner les images de référence jointes et comparer les versions du plateau. |

Pour la carte, l’image locale a aussi été échantillonnée avec `tkinter.PhotoImage` dans un contrôle Python : les couleurs aux centres des 220 liaisons ont été comparées à la topologie encodée. Les tests et contrôles d’affichage ont ensuite vérifié la transcription. Ce contrôle ne remplace pas une validation visuelle du groupe.

## Démarche suivie

1. Partir du cahier des charges et séparer le moteur des interfaces terminale et graphique.
2. Implémenter les règles par incréments, puis écrire des tests unitaires pour les collisions, scores, objets, fins de partie et déplacements.
3. Vérifier les interfaces avec des démarrages Tkinter et des simulations courtes, en plus de la suite `unittest`.
4. Comparer les retours du groupe à la fenêtre réellement affichée et corriger le rendu ou le modèle lorsqu’un décalage était observé.
5. Transcrire le plateau de référence à partir de l’image locale. Les pixels roses et verts ont été échantillonnés aux centres des 220 liaisons de la grille ; le modèle encode ensuite les 51 murs fixes et 20 tourniquets. Une empreinte de la carte est testée pour empêcher les modifications involontaires.
6. Relancer les tests et les diagnostics après les changements de règles ou de carte.

## Vérification humaine et limites

Les propositions de code ne sont pas considérées comme une preuve de conformité : les règles sont confrontées au cahier des charges et aux sources, puis le comportement est contrôlé par des tests ou une exécution réelle. Le groupe doit pouvoir expliquer chaque choix, vérifier les règles retenues et assumer le code présenté.

L’IA de développement n’a pas conçu ni entraîné de joueur artificiel. Le BFS et le déplacement aléatoire actuellement présents contrôlent les insectes ennemis ; ils servent de comportements de simulation et ne répondent pas, à eux seuls, à l’exigence d’un agent autonome pour la coccinelle.
