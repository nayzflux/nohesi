# Relever les jardins et les petits sites patrimoniaux

`scripts/geo/gardens.py` produit `src/map/gardens.js` depuis la racine du dépôt. Le navigateur lit seulement ce module et `src/gardens.js`. La version de référence pèse 51 741 octets pour les données, dont 32 719 octets après compression gzip. Les cinq modèles complètent les bâtiments municipaux et les équipements déjà en place.

## Reproduction

Utiliser Python 3.11 et les [outils des relevés urbains](urban-surveys.md). Les dépendances directes sont NumPy, SciPy, Shapely 2.1, pyproj, osmium, pyshp, laspy avec lazrs, OpenCV, requests et fast-simplification 0.2.0. Pour un unique environnement neuf avec OpenCV 4.12, choisir NumPy 2.2.6. Le générateur utilise aussi `squares.py` pour l’occlusion ambiante et `mesh_tiles.py` pour les tuiles 3D.

Préparer `.geo/lyon.osm.pbf`, les dalles classées dans `LYON_LIDAR/global_2023`, ainsi que `root.json`, `pyramid/tileset.json` et la grille de conversion `RAF20.tac` dans le cache du photomaillage. La première commande Python ci-dessous initialise ces trois derniers fichiers si nécessaire. Pour un poste déjà préparé, passer directement au générateur.

```powershell
$env:LYON_LIDAR = 'F:/lyon-lidar'
$env:LYON_MESH = 'F:/lyon-work/mesh-2023'
$env:LYON_GARDENS = 'F:/lyon-work/squares'
$env:LYON_LANDMARK_LIB = 'F:/lyon-work/landmark/lib'
python -B -c "import sys; sys.path.insert(0,'scripts/geo'); from mesh_tiles import MeshCity; MeshCity(fetch=True)"
python -B scripts/geo/gardens.py --fetch
python -B scripts/geo/gardens.py --check
node --test test/gardens.test.js
```

Le générateur fonctionne hors ligne par défaut. `--fetch` autorise jusqu’à 12 Mo de téléchargements du photomaillage autour du monument de l’île, dans un cache distinct `LYON_GARDENS/memorial`. Le premier passage a récupéré sept fichiers b3dm et les index de secteur pour 3,46 Mo. Les extraits des cinq sites sont `sites.json` et cinq fichiers NumPy totalisant environ 82 Mo. Relancer avec `--refresh` après un changement de PBF, de dalles LiDAR ou des fenêtres `SITES`. Cette option reconstruit ces extraits, y compris si on ajoute `--check`. `--check` compare la sortie à la version embarquée sans la réécrire.

Les données sont attribuées à [OpenStreetMap et ses contributeurs](https://www.openstreetmap.org/copyright) sous ODbL, à la Métropole de Lyon et au CRAIG pour le [LiDAR classé 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), à la Métropole de Lyon pour l’[orthophoto 2023](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon) et le [photomaillage 3D](https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon) sous Licence Ouverte 2.0. [RAF20, IGN](https://geodesie.ign.fr/grilles-de-conversion) permet de convertir les altitudes. L’orthophoto a servi à la lecture visuelle des formes et au tracé de profils dans le générateur. Aucune photo n’est chargée en jeu.

## Ce que représentent les cinq modèles

Les positions de contrôle ci-dessous sont en mètres dans le repère du jeu. Les axes et les choix décoratifs sont propres à ces monuments. Les scripts ne cherchent pas à reconnaître d’autres sites à partir de ces exemples.

| Site et repère X, Z | Éléments mesurés | Choix de restitution |
| --- | --- | --- |
| [Amphithéâtre des Trois Gaules](https://www.lyon.fr/lieu/antiquite/amphitheatre-romain-des-trois-gaules), −244, −1430 | Arène OSM 113289142, murs conservés, deux accès et trois allées, profils de la cavea et altitudes de couronnement au laser | Quatre secteurs conservés, décomposés en six bandes de pierres par profil. Les assises et les fragments du bord sud sont stylisés. Les deux volées de 2,45 m de large restent libres. |
| [Cour des Voraces](https://www.visiterlyon.com/decouvrir/sites-et-monuments/sites-et-monuments-remarquables/traboule-et-cour-des-voraces), 79, −1574 | Cour 197673569, approche de 36 marches et volée de 24 marches, altitudes d’entrée et de sortie de 226,81 et 220,88 m | Les six diagonales répètent le motif de la volée relevée. Les hauteurs entre paliers, les portes et les garde-corps sont interprétés. Les accès traversant les bâtiments demeurent fermés à la voiture. |
| [Jardin Rosa Mir](https://www.lyon.fr/lieu/jardins/jardin-rosa-mir), −123, −2526 | Enceinte 217776961, axes des traverses sur la vue aérienne et hauteurs échantillonnées sur les supports | Les galets, coquillages, supports fleuris et plantes sont des motifs stylisés. Le côté nord est resserré pour la toiture voisine. |
| [Île du Souvenir](https://patrimoine.auvergnerhonealpes.fr/dossier/IA69004169), 1424, −2542 | Sculpture du photomaillage 2023 ramenée à 3 899 triangles, sommet contrôlé par LiDAR, axe des 13 marches OSM 1282727499 | Dix tons de pierre déduits du contraste local et d’une occlusion ambiante. Les détails fins des personnages restent limités par la résolution de la source. Socle et hémicycle reconstruits sur l’axe mesuré. |
| [Jardin archéologique Saint-Jean](https://www.visiterlyon.com/decouvrir/sites-et-monuments/sites-et-monuments-remarquables/jardin-archeologique), −456, −366 | Jardin 88643315, arc sur 17 sections LiDAR et courbe de l’abside ajustée au saut de niveau, rayon de 4,35 m | Les appareils de pierre, piles et contours du baptistère sont interprétés. Les vestiges du bord de rue sont reculés selon la largeur des voies et trottoirs du jeu. |

## Rendu, collisions et contrôle

Le gravier suit la triangulation du terrain, y compris les éléments redécoupés par les rues. Le rendu utilise une tuile propriétaire par site. Les volumes de collision sont répartis selon le milieu de chaque panneau et partagés avec le moteur de contact des murs. Les contacts couvrent les maçonneries, colonnes, murets et garde-corps. La conduite conserve le sol physique du jeu. Les assises décoratives et les escaliers ne constituent pas une nouvelle surface routière.

`test/gardens.test.js` vérifie les faces et les contacts devant le gabarit des rues, le dégagement du mobilier, les doubles murs et les marches. Il projette les dalles des gradins sur les deux volées pour détecter les triangles qui se replient au-dessus d’un accès malgré des murs latéraux correctement dégagés. Pour le contrôle visuel des Voraces, placer la caméra dans la cour haute vers X 77,7, Y 228,6 et Z −1580,7 en regardant le corps sud. Pour les deux escaliers des Trois Gaules, regarder vers le nord depuis l’arène.
