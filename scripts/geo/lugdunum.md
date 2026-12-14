# Lugdunum

## Rejouer le relevé

Depuis la racine du dépôt, avec l'environnement géographique de `roof_source`
et les caches locaux de l'orthophoto, des LAZ et du PBF de Lyon, lancer

```powershell
python scripts/geo/lugdunum.py --check
node --test test/lugdunum.test.js
```

`--check` compare le profil recalculé au fichier du jeu. `--write` régénère
`src/map/lugdunum.js`. `--museum` produit les vues de contrôle de l'orthophoto et du relief.
Le répertoire de travail par défaut est `F:/lyon-work/lugdunum`. Fixer
`LYON_LUGDUNUM` à un dossier vierge pour repartir des sources lors d'un
changement de millésime. Le jeu ne lit ni le nuage ni les photos.

## Mesures et choix de modélisation

Les emprises OpenStreetMap 88526502 et 88526506 et l'orthophoto donnent les
points de départ et les axes des deux scènes. Le script projette le
[LiDAR 2023 de la Métropole](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon)
sur une grille de 20 cm. Il ajuste le centre de chaque théâtre en minimisant
la dispersion des altitudes sur des arcs de cercle, puis relève les ressauts
du profil radial médian et l'étendue angulaire des rangées conservées.
La crête de l'Odéon suit les retours du mur extérieur. Les hauteurs des axes,
des rues et des gradins restent dans le même repère IGN69.

Les 25 rangées du grand théâtre et les 16 de l'Odéon sont celles de la
partie basse identifiable sur le relevé. Les autres vestiges en haut du
grand théâtre conservent leurs maçonneries cartographiées. Les matériaux,
les colonnes brisées, le bois de scène et le motif en pierres colorées
sont stylisés selon la [description des théâtres](https://lugdunum.grandlyon.com/un-musee-de-sites/theatres-romains).
Les installations temporaires du festival sont omises. Le bloc CityGML
du musée reste en place. Les deux canons à lumière du
[musée de Bernard Zehrfuss](https://lugdunum.grandlyon.com/a-museum-of-sites/museum)
et les trois petits lanterneaux suivent les ruptures du relief et l'orthophoto.
Les vitrages et l'enseigne sont une interprétation graphique.

Le contrôle des hauteurs rééchantillonne la même surface LiDAR à 50 cm
derrière les nez de marches, entre les rayons utilisés pour l'ajustement.
Il évalue la cohérence interne du modèle. Il n'est pas indépendant du relevé.
Les percentiles 50, 90 et 99 des erreurs absolues mesurées en centimètres
sur cette version sont

| Site | Points | P50 | P90 | P99 |
|---|---:|---:|---:|---:|
| Grand théâtre | 2 374 | 1,8 | 5,3 | 66,2 |
| Odéon | 1 514 | 1,0 | 2,8 | 14,7 |

Les rangées sont circulaires par construction et les extrémités sont
arrondies à trois degrés. Cette approximation laisse des écarts ponctuels
près des interruptions des rangées. Le test du jeu vérifie les altitudes
sous les roues, la jonction des tuiles, les solides et le dégagement des
chaussées aux deux niveaux de détail.
