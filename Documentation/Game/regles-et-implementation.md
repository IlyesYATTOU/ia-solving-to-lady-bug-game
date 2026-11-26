# Règles et implémentation

Ce document décrit le comportement du code actuel, pas toutes les règles de la borne d’arcade.

## Déroulement

- Une partie commence avec trois vies et se termine après 300 mises à jour, lorsque toutes les fleurs sont mangées, lorsque les vies sont épuisées ou lorsque le joueur quitte.
- La partie avance en continu. L’interface graphique met à jour le moteur toutes les 220 ms ; l’interface terminale utilise des intervalles de 250 ms.
- La coccinelle se déplace sur une grille de 11×11 points. Une liaison bloquée par un mur rose ne peut pas être traversée.
- Le premier insecte cherche un plus court chemin vers la coccinelle à l’aide d’un parcours en largeur (BFS). Le second choisit aléatoirement une case voisine accessible. Les ennemis ne pivotent pas les tourniquets.
- Une collision enlève une vie et 50 points. S’il reste des vies, les acteurs retournent à leur position de départ. Les fleurs déjà mangées, le score et l’orientation acquise par les tourniquets ne sont pas restaurés.

## Objets et score

| Objet ou événement | Effet dans cette version |
| --- | --- |
| Fleur | +10 points, multipliés par le multiplicateur courant |
| Dernière fleur | +100 points et victoire |
| Cercle rouge | +800 points × multiplicateur |
| Cercle jaune | +300 points × multiplicateur |
| Cercle bleu | +100 points × multiplicateur ; un cœur bleu augmente le multiplicateur |
| Cœur bleu | Progression du multiplicateur vers ×2, ×3 puis ×5 |
| Perte de vie | −50 points, −1 vie et progression du multiplicateur |
| Lettre rouge de SPECIAL | Lettre ajoutée au mot ; compléter le mot donne une vie dans cette adaptation solo |
| Lettre jaune de EXTRA | Lettre ajoutée au mot ; compléter le mot donne une vie |

Le cycle des couleurs est approximé par le nombre de mises à jour : rouge pendant deux ticks, jaune jusqu’au tick 17, puis bleu jusqu’au retour au rouge au tick 46. Cela correspond approximativement aux durées du jeu original lorsque le tick vaut 250 ms ; la fenêtre graphique utilise un tick légèrement plus court.

## Tourniquets

Chaque tourniquet est un bras vert de deux segments avec un pivot central. Il bloque le passage perpendiculaire à son orientation. Lorsque la coccinelle tente de le franchir depuis l’un ou l’autre côté, le bras tourne de 90 degrés et la coccinelle termine le déplacement. Les murs roses restent fixes. La topologie du plateau ne change pas pendant la partie.

## Simplifications par rapport à l’arcade

Le jeu actuel reprend un seul niveau fixe, deux ennemis et la limite de 300 tours du cahier des charges du groupe. Il ne reproduit pas encore tous les systèmes de la borne originale : niveaux successifs, base d’apparition des quatre ennemis, légumes, têtes de mort, vies gratuites/crédits et cycle de niveau ne sont pas implémentés. Le bonus SPECIAL a été adapté en vie supplémentaire pour rester jouable en solo.

Les valeurs des cercles et les principes des mots SPECIAL/EXTRA s’inspirent des sources citées dans [Sources et bibliographie](sources.md). En cas de divergence, le comportement réellement codé et les règles adaptées ci-dessus décrivent cette version.
