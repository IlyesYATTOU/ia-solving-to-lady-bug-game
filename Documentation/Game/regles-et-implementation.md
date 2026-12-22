# Règles et implémentation

Ce document décrit le comportement du code actuel, pas toutes les règles de la borne d’arcade.

## Déroulement

- Une partie commence avec trois vies et se termine après 300 mises à jour, lorsque toutes les fleurs sont mangées, lorsque les vies sont épuisées ou lorsque le joueur quitte.
- La partie avance en continu. L’interface graphique met à jour le moteur toutes les 150 ms et redessine à environ 60 images par seconde : les déplacements sont interpolés entre deux tours et les tourniquets tournent en fondu. L’interface terminale utilise des intervalles de 250 ms.
- La bordure extérieure joue le rôle de chronomètre : elle se vide dans le sens horaire au fil des tours (300 au total).
- Un insecte supplémentaire sort de la cage centrale tous les 75 tours, jusqu’à quatre insectes à l’écran.
- La coccinelle se déplace sur une grille de 11×11 points. Une liaison bloquée par un mur rose ne peut pas être traversée.
- Chaque insecte situé à 3 pas au plus de la coccinelle suit un plus court chemin vers elle, trouvé par un parcours en largeur (BFS). Sinon, il choisit aléatoirement une case voisine accessible. Les ennemis ne pivotent pas les tourniquets.
- Une collision enlève une vie et 50 points. S’il reste des vies, la coccinelle retourne à sa position de départ et les insectes gardent la leur. Les fleurs déjà mangées, le score et l’orientation acquise par les tourniquets ne sont pas restaurés.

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
| Légume (carotte) | Apparaît 40 tours à quatre moments du niveau ; 100, 300, 1000 puis 5000 points selon l’apparition |
| Tête de mort | La coccinelle est détruite (une vie perdue) si elle entre dans la case |

Le cycle des couleurs est approximé par le nombre de mises à jour : rouge pendant deux ticks, jaune jusqu’au tick 17, puis bleu jusqu’au retour au rouge au tick 46. Cela correspond approximativement aux durées du jeu original lorsque le tick vaut 250 ms ; la fenêtre graphique utilise un tick légèrement plus court.

## Tourniquets

Chaque tourniquet est un bras de deux segments (bleu dans la fenêtre, `-` ou `|` dans le terminal) avec un pivot central. Il bloque le passage perpendiculaire à son orientation. Lorsque la coccinelle tente de le franchir depuis l’un ou l’autre côté, le bras tourne de 90 degrés et la coccinelle termine le déplacement. Les murs roses restent fixes. La topologie du plateau ne change pas pendant la partie.

## Simplifications par rapport à l’arcade

Le jeu actuel reprend uniquement le premier niveau fixe, avec les éléments essentiels : labyrinthe et vingt tourniquets, bordure-chronomètre, insectes ennemis (quatre au plus, tous dessinés de la même façon, sortie progressive du centre), fleurs, légumes, cœurs, lettres SPECIAL/EXTRA, têtes de mort et score. Les niveaux successifs, les crédits et les vies gratuites ne sont pas implémentés. Trois des quinze emplacements de cercles prévus sont déjà pris par un tourniquet ou un insecte : seules les lettres E et X de EXTRA sont posées, et ce mot ne peut donc pas être complété. La limite de 300 tours du cahier des charges du groupe est conservée. Le bonus SPECIAL a été adapté en vie supplémentaire pour rester jouable en solo.

Les valeurs des cercles et les principes des mots SPECIAL/EXTRA s’inspirent des sources citées dans [Sources et bibliographie](sources.md). En cas de divergence, le comportement réellement codé et les règles adaptées ci-dessus décrivent cette version.
