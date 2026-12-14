# Végétation de Lyon

## Arbres d’alignement

Le relevé des [arbres d’alignement de la Métropole de Lyon](https://www.data.gouv.fr/datasets/arbres-dalignement-de-la-metropole-de-lyon)
est diffusé sous Licence Ouverte 2.0. Le 14 décembre 2026, le WFS a renvoyé
72 333 emplacements sur l’emprise extraite. Pour éviter d’attribuer l’essence
au mauvais arbre, la jointure exige le même identifiant et les mêmes
coordonnées que le relevé d’origine, puis un seul tronc à cet emplacement
dans la carte au décimètre. Les six positions ambiguës sont exclues.

Dans `src/map/canopy-species.js`, chaque enregistrement de six octets complète
un arbre existant. On obtient 63 694 troncs associés à un genre, dont 62 314
avec une espèce et 14 644 avec une variété. Le dictionnaire contient 500
combinaisons et 105 genres. Le nombre d’arbres visibles dépend ensuite du
filtrage des obstacles et de la distance d’affichage.

Le modèle utilise la hauteur et le diamètre du houppier de la carte. La
hauteur du fût est connue pour 59 837 troncs. Le port, l’entretien et le
milieu de plantation déterminent la distribution des branches. Des familles
de silhouettes et de couleurs distinguent notamment les platanes, pins,
cyprès, tilleuls, saules et arbres à feuillage pourpre. Les essences moins
courantes partagent une silhouette générique. Le bois et les feuillages
gardent les matériaux instanciés existants. Les gabarits des voies et des
passerelles contraignent chaque branche.

## Strates basses

La [végétation stratifiée 2018 de la Métropole de Lyon](https://www.data.gouv.fr/datasets/vegetation-stratifiee-2018-de-la-metropole-de-lyon)
provient des travaux d’Arnaud Bellec et Thomas Boutreux (2021), Labex
Intelligence des Mondes Urbains et École Urbaine de Lyon. La base dérivée
`src/map/canopy-ground.js` est diffusée sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Le raster métrique CC46 a été rapproché du [LiDAR 2023 de la Métropole de Lyon](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon),
des modèles de terrain et de surface et des chemins © les contributeurs
d’[OpenStreetMap](https://www.openstreetmap.org/copyright).

L’extraction retient les lisières herbacées et les massifs arbustifs
cohérents sur plusieurs pixels. Lorsque les petits végétaux ne sont pas
identifiés dans les classes laser disponibles, il faut à la fois une zone
arbustive en 2018 et une élévation de surface contiguë en 2023. Les strates
hautes servent à estimer l’ombrage, sans ajouter de nouveaux troncs.
L’axe principal du voisinage donne l’orientation des haies. Les touffes et
leurs teintes sont une interprétation graphique de ces mesures.

Les contrôles en coordonnées du jeu écartent notamment les chaussées,
quais de transport, passages piétons, bâtiments, clôtures, fortes ruptures
de pente et équipements déjà implantés. La séparation minimale entre
enveloppes végétales est de 1,4 m, y compris entre deux tuiles. Chaque
massif de cinq octets produit deux à quatre instances, sans collision
solide supplémentaire. La limite est de 59 massifs par tuile de 240 m.

Le calcul du 14 décembre 2026 a examiné 749 dalles laser et retenu 84 764
massifs sur 2 759 tuiles. Il y a 22 777 touffes herbacées, 5 995 buissons
bas et 55 992 arbustes. Parmi eux, 36 146 sont en lisière ombragée et
24 444 disposent d’un axe privilégié. Les deux fichiers supplémentaires
de la carte occupent ensemble environ 720 Kio après compression gzip.

## Régénération

Depuis la racine du dépôt, disposer de Python 3.11+, NumPy, SciPy, Rasterio,
PyProj et Shapely 2. Les données existantes nécessaires sont les tuiles
de la carte, `.geo/trees.json`, `.geo/paths.pkl`, les caches de rues
correspondants et `survey-1m/*.npz`, `mnt_1m.tif`, `mns_1m.tif` dans le
dossier LiDAR. Le dossier de travail reçoit les pages WFS, le GeoTIFF,
leurs empreintes SHA-256 et les rapports de filtrage. Ajouter `--offline`
à la première commande Python pour imposer les sources déjà en cache.

```powershell
$env:LYON_CANOPY = 'F:/lyon-work/canopy'
$env:LYON_LIDAR = 'F:/lyon-lidar'
$env:LYON_STREET_CACHE = 'F:/lyon-work/streets'
python scripts/geo/canopy_sources.py
python scripts/geo/canopy_species.py
python scripts/geo/canopy_strata.py
node scripts/canopy-fit.mjs
node test/canopy.test.js
node test/tree-clearance.test.js
```

Le dernier calcul peut être relancé seul si les rues ou le mobilier
changent. Il lit les tuiles précompilées de la version courante. Le
navigateur ne télécharge ni les rasters ni le relevé brut.
