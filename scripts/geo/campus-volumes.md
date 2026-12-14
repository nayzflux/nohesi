# Toitures et ailes de La Doua

Le relevé complémentaire traite 30 emprises du campus. Il comprend 23
profils de bâtiments et sept petites annexes dont la hauteur d'origine
était trop élevée. La géométrie des rez-de-chaussée, les cours et les
clés des tuiles restent celles du jeu.

## Reproduire et contrôler

Depuis la racine du dépôt, avec l'environnement de `doua_survey.py` et
Shapely 2.1, le générateur reprend les contours et altitudes de la carte.
Les cotes lues sur les relevés sont consignées en mètres dans les
fonctions de chaque site. La génération n'a besoin d'aucune photographie.

```powershell
python -B scripts/geo/campus_volumes.py --dry-run
python -B scripts/geo/campus_volumes.py
python -B scripts/geo/campus_volumes.py --check
node --test --test-concurrency=1 test/campus-volumes.test.js test/volumes.test.js
```

Le contrôle examine les profils compilés, les empreintes exactes et
le partage des arêtes entre pans. L'audit ci-dessous compare les
triangles réellement produits par le moteur aux retours LiDAR.
Il utilise les 30 mêmes objets du fichier de référence
`F:/lyon-work/campus/survey/terraced.csv`, sauvegardé avant l'ajout.
Le score compte les points mesurés absents ou décalés de plus de 2,5 m.
Le photomaillage, les grilles laser et les orthophotos 2023 sont ceux
du cache local de la Métropole de Lyon et du CRAIG.

```powershell
python -B scripts/geo/doua_survey.py --tag campus-volumes --update
python -B scripts/geo/campus_volumes.py --audit campus-volumes
python -B scripts/geo/campus_volumes.py --plates sapin grignard astree pasteur berthollet
python -B scripts/geo/campus_volumes.py --mesh sapin grignard astree pasteur berthollet
node scripts/campus-review.mjs --street gym gymFront gymWing gymNorth astree jacquardRoof pasteur berthollet
```

Les planches de diagnostic vont dans `F:/lyon-work/campus/volumes` et les
captures du jeu dans le répertoire parent. Les plans et les élévations
emploient une échelle de six pixels par mètre. Les coordonnées de chaque
croquis suivent le quadrillage du campus et prennent pour origine le coin
nord-ouest de la boîte englobante du contour dans ce repère.

## Rendu et collisions

Les enveloppes supérieures restent emboîtées après quantification au
décimètre. Chaque pli de toiture est triangulé et attaché à la terrasse
qui le porte. Les lanternons de Jacquard ont un plan en losange, tandis
que les bandes d'Astrée et de Lissmann changent de sens selon les ailes.
Les installations de laboratoire sont des regroupements géométriques
simplifiés des volumes techniques visibles sur les relevés.

Dans le format des couronnements, les trois premiers champs portent les
sommets, triangles et arêtes libres. Le quatrième est réservé au mât. Une
surface nulle au cinquième champ désigne une couverture partielle, le
sixième donne sa teinte de bardage. Les toits partiels n'étendent pas la
collision de tout le bâtiment jusqu'à son point culminant. La collision
suit la projection de chaque triangle et retient la plus haute de ses
trois cotes, une approximation conservatrice sur les plans inclinés.
Le gymnase Sapin emploie une texture procédurale continue sur toutes
les terrasses et réserve le vitrage aux travées identifiées.
