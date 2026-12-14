# Altitudes NGF des bâtiments OSM

`roofTop(tile, rings, defaultTop)` renvoie le sommet nominal en mètres NGF.
Pour une toiture à pans, ce sommet est celui du profil qui sert à calculer
les égouts et le faîtage. Il ne comprend pas les cheminées. Le module peut
être lu avant le chargement des détails de façade ou de toiture. En Python,
`roof_levels()` renvoie les mêmes altitudes par numéro de tuile puis par
clé entière d’emprise.

Chaque enregistrement de `src/map/roof-level.js` occupe six octets avant
encodage en base64. Les trois premiers contiennent la clé d’emprise, les deux
suivants l’altitude en décimètres. Le dernier sert à vérifier l’enveloppe et
les cours. Les entrées de chaque tuile sont triées par clé. En l’absence de
correspondance, le jeu conserve son ancien sommet. Une nouvelle maquette ou
une modification du millésime des relevés impose de régénérer les données.

## Reproduction

Utiliser le répertoire du projet, le fichier OSM de la carte, les MNS LiDAR
2023 à 25 cm et les caches décrits dans `roof-survey.py`. Les sources des
volumes étagés et des modèles municipaux doivent être à jour.

```powershell
python -B scripts/roof-level.py
python -B scripts/roof-tests.py
node --test test/roof.test.js
node scripts/roof-check.mjs
python -B scripts/roof-level-audit.py
python -B scripts/geo/doua_survey.py --tag roof-level --update
```

Le calcul utilise `F:/lyon-work/roof/levels` par défaut. `--campus` limite le
calcul au rectangle de la Doua et préserve le reste de la table. `--report`
relit les résultats en cache et réapplique les propriétaires actuels du
campus. Utiliser `--redo` après renouvellement des grilles d’altitude.

## Décision de correction

1. Retirer les passages, les emprises ambiguës, les bâtiments dédiés du
   campus, les gares identifiées, les monuments, les profils étagés et les
   toitures complexes qui possèdent déjà des coordonnées verticales absolues.
   Écarter les constructions identifiées comme récentes ou en chantier dans
   OSM. Les modèles municipaux gardent leur géométrie propre. Leurs anciennes
   emprises sont mesurées à part pour l’affichage de secours.
2. À l’intérieur des contours, retirer les cours et une bande de 50 cm le
   long des murs, ou de 25 cm pour les petites annexes. Conserver les retours
   valides de la grille LiDAR. Les grandes emprises sont échantillonnées de
   manière déterministe à hauteur de 32 000 points au maximum.
3. Reproduire les pentes et les niveaux relatifs du toit existant. Estimer
   le décalage vertical médian sur trois cinquièmes de carrés de 1 m de côté.
   Le quatrième cinquième évalue l’amélioration, l’accord des niveaux et
   l’importance des erreurs de plus de 2,5 m. Le contrôle de régularité locale
   écarte notamment les surfaces végétales. Une translation unique ne convient
   pas à deux ailes de superficies voisines qui exigent des étages distincts.
4. Réserver le dernier cinquième pour mesurer l’erreur absolue avant et après
   décision, au décimètre exporté. Cette réserve porte sur la correction
   d’altitude à profil donné. Les anciennes pentes et la forme des
   bâtiments ont pu être mesurées auparavant sur le même millésime.

## Rapports

- `levels.csv` indique pour chaque emprise le sommet ancien, la proposition,
  le sommet retenu et le motif de la décision. `held`, `old_mae`, `mae`,
  `old_bad` et `bad` portent sur les points réservés. Les deux derniers
  champs dénombrent les écarts dépassant 2,5 m.
- `fallback.csv` isole les anciens contours des modèles municipaux.
- `levels.json` et `tiles.csv` donnent la couverture et les erreurs par carte
  et par tuile. Les moyennes par bâtiment et pondérées par le nombre de
  points sont séparées.
- `steps.csv` classe les niveaux étagés probables par surface encore mal
  représentée. Les deux modes `lower` et `upper` ainsi que leurs parts à
  ±55 cm utilisent uniquement les quatre premiers cinquièmes. Le classement
  utilise `area * check_bad` et ne consulte pas le test final.
- `campus.csv` associe les contours de la carte aux objets de l’inventaire
  local de la Doua par recouvrement. Le contrôle des bâtiments complets et
  des objets sans contour utilise le rendu de `doua_survey.py` séparément.

`roof-level-audit.py` vérifie les hauteurs sur des triangles du moteur par
interpolation barycentrique. Il compare un échantillon uniforme, puis
réexamine tous les bâtiments dont l’erreur augmente sur la réserve.
Le diagnostic sur tous les pixels intérieurs de ces bâtiments inclut les
points d’ajustement. Les résultats restent sensibles à la taille de l’emprise,
à l’âge des données et aux petits éléments dépassant des pans de toiture.
