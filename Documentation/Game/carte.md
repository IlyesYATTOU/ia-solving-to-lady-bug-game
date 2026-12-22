# Carte et tourniquets

## Référence

La carte est reprise du lien suivant : 
https://egofree71.github.io/ladybug-web/
## Représentation logique

La carte est un graphe : les points sont les positions possibles des acteurs et les liaisons déterminent où ils peuvent se déplacer.

- `DEFAULT_HORIZONTAL_WALLS` décrit, rangée par rangée, les liaisons horizontales : `P` indique un mur rose, `.` une liaison sans mur fixe.
- `DEFAULT_VERTICAL_WALLS` décrit les liaisons entre rangées selon la même convention.
- `DEFAULT_TURNSTILE_ORIENTATIONS` contient le pivot et l’orientation initiale de chaque bras.
- `DEFAULT_WALL_EDGES` est construit une fois à partir de ces données. Les quatre liaisons balayées par chaque tourniquet sont réservées au bras et retirées des murs roses à l’initialisation, afin qu’une liaison ne soit pas dessinée à la fois comme mur et comme bras. Cette réservation ne change plus après le démarrage : aucun mur fixe n’est déplacé ou généré pendant la partie.

Les murs sont dessinés sur les frontières des cases, tandis que les personnages et les fleurs sont centrés sur les points. Ainsi, les acteurs ne se déplacent pas visuellement sur les murs.

## Tourniquets

Chaque entrée de tourniquet est de la forme `(pivot, orientation)`. Le bras occupe deux liaisons autour du pivot :

- orientation `horizontal` : le bras bloque les liaisons verticales du bloc 2×2 ;
- orientation `vertical` : le bras bloque les liaisons horizontales du bloc 2×2.

Le passage de la coccinelle provoque le changement d’orientation et le mouvement se termine de l’autre côté. Les deux côtés sont traversables. Les insectes considèrent le bras dans son orientation courante comme une barrière et ne le font pas pivoter.

La position des acteurs au début d’une partie est définie dans `layout.py` (`build_default_layout()`). Les changements d’orientation sont des états de jeu ; les murs roses et les emplacements du plateau restent fixes.
