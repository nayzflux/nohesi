# Relevés de Bellecour à la Guillotière

[Ouvrir la coupe interactive du pont](../Cache/releves/coupe.html) · [Voir la coupe en image](../Cache/releves/coupe.png) · [Situer les rues sur la grille](../Cache/releves/grille.jpg)

Le lot couvre **1,17 km²**. En Lambert-93, ses limites sont E 842 350 à 843 650 et N 6 518 650 à 6 519 550 m. Les GeoTIFF partagent le même coin nord-ouest. L’est croît vers la droite. Le nord décroît avec les indices de lignes. Les altitudes sont absolues en mètres NGF-IGN69.

La coupe suit l’axe du pont sur 360 m, jusqu’aux deux rives, par pas de 25 cm. À 103 m de la culée ouest, la chaussée est à 172,22 m et le Rhône à 162,30 m. L’écart entre ces deux valeurs inclut la structure du pont. La hauteur libre sous la structure reste à mesurer.

## Choisir la bonne surface

Fichiers dans `Cache/releves` pour le pilote. Sur une autre emprise, les produits sont isolés dans un sous-dossier nommé avec ses quatre coordonnées.

| Fichier | Usage |
|---|---|
| `ortho.tif` | 26 000 × 18 000, RVB 8 bits, pas de 5 cm, tuiles 512², compression ZSTD. Lire par fenêtres. Les ombres et véhicules appartiennent à la photo. |
| `apercu.jpg`, `grille.jpg` | Repérage à 50 cm par pixel. La grille porte une croix tous les 50 m et un libellé tous les 100 m. |
| `sol.tif` | 5 200 × 3 600, float32, pas de 25 cm. Niveau supérieur du sol, tabliers compris. Les trois ponts concernés sont la Guillotière, Wilson et une partie du pont de l’Université. |
| `sol_naturel.tif` | Même grille avant ajout des tabliers. Le plan du Rhône est calé sur les retours LiDAR d’eau. Les étages dissimulés sous une dalle routière y sont peu fiables. |
| `tremies.tif` | Niveau bas sous Gailleton et Courmont sur la même grille. Valeur absente −9 999. Prolongement de 3,50 m aux portails et 40 cm latéralement pour les raccords. |
| `tremies.geojson`, `tremies.json` | Cinq profils de chaussée interpolés à 50 cm le long des axes, portails, directions, séparations, dévers, pentes et cotes de comparaison. |
| `qualite.tif` | Origine de chaque pixel du niveau supérieur. Une classe indique le mode de construction. Elle ne constitue pas un intervalle de confiance. |
| `controle.json`, `ecarts.csv` | Contrôles de grille, raccords, couleurs, niveaux et empreintes des produits. Le CSV recense les écarts absolus d’au moins 50 cm sur la surface supérieure. |

Les maillages routiers et ceux des ouvrages priment pour les collisions. Croiser l’identifiant du tronçon et le niveau avant de poser un véhicule. Le passage sous un tablier exige une autre surface de roulement et une découpe du terrain haut.

### Comment la surface a été construite

Les 12 dalles LAZ et 12 GeoTIFF de 500 × 500 m sont en CC46, EPSG:3946. Les coins sud-ouest sont codés en centaines de mètres dans le nom des dalles. Les coordonnées métiers et les en-têtes sont vérifiés ensemble. Les contours de localisation de certaines photos dans l’index WFS sont décalés d’environ 2 m. Une marge de 3 m lors de la consultation évite d’écarter une dalle de bord.

Une mosaïque virtuelle en projection native permet au rééchantillonnage bilinéaire de traverser les joints des photos. Les points 3D sont reprojetés séparément avec PROJ vers EPSG:2154, sans altérer leur Z. Les hauteurs des retours de classe 2 sont agrégées par cellule. Lorsque l’écart-type dépasse 17 cm, la mesure la plus basse est privilégiée. Les lacunes sont complétées à partir des plus proches voisins avec lissage progressif. Les secteurs cachés, en particulier le dessous des immeubles et des ouvrages, restent des estimations.

| Code qualité | Provenance | Part du rectangle |
|---|---|---:|
| 1 | Sol LiDAR classe 2 mesuré | 43,58 % |
| 2 | Interpolation à 1 m au plus ou correction locale d’une mesure isolée | 10,64 % |
| 3 | Interpolation entre 1 et 6 m | 23,18 % |
| 4 | Trou de plus de 6 m | 6,84 % |
| 5 | Eau, médiane de 255 048 cellules de classe 9 dans les contours hydrographiques | 14,49 % |
| 6 | Profil de la Guillotière et raccord de la culée ouest | 0,54 % |
| 7 | Autres ouvrages, ajustés sur les classes 1 et 2, et raccord de Wilson | 0,73 % |

Les empreintes du fond de plan communautaire (FPC) isolent les ouvrages. Le tablier de la Guillotière suit les profils de chaussée et de trottoirs de [l’outil pont](../Outils/pont/level.py). Une bande de 3,25 m au plus avant les culées ouest de la Guillotière et de Wilson corrige les trous au contact du quai haut, à partir de deux profils témoins. Le support sous les tabliers reste séparé.

Les altitudes des trémies FPC 1317 et 1318 s’appuient sur les retours de sol entre 1 et 7 m à l’extérieur des entrées. Chaque couloir a son propre dévers et sa pente. Une interpolation cubique de Hermite relie les deux profils. Aucune mesure aérienne ne suit la chaussée sur toute la longueur sous dalle. Pour la bande FPC 1319, les deux extrémités se trouvent au niveau haut dans le LiDAR, sans axe de voie basse identifié. Seul le niveau haut est produit.

## Vérification du premier lot

Les 24 fichiers sources totalisent **3 814 704 481 octets**. Les sorties et références locales amènent le total à environ 4,71 Go. Les [empreintes SHA-256 du lot](../Outils/releves/guillotiere.lock.json) permettent la reprise sur une autre machine. Les fichiers lourds de `Donnees` et `Cache` restent hors Git.

- 249 963 828 points lus dans les 12 LAZ. Le rectangle en contient 95 349 622, soit 81,5 points/m² toutes classes confondues, dont 30 160 620 au sol et 45 401 728 de bâti.
- Les 1 836 blocs du GeoTIFF sont lisibles. Sur 183 contrôles de couleur, dont 55 aux joints, l’écart médian au bilinéaire recalculé en CC46 est de 0,234 sur 255. Le maximum est de 0,501.
- Une seconde construction de 64 × 64 m à cheval sur deux dalles retrouve exactement les mêmes hauteurs et classes au centre du pont. L’écart maximal de couleur est de 1 sur 255.
- 18 998 positions ont servi au contrôle des deux raccords ouest. Le plus grand saut de cellule, trottoirs compris, est de 18,1 cm à la Guillotière et de 12,3 cm à Wilson.
- 2 521 points cotés FPC distincts ont été comparés à la surface supérieure. L’écart absolu médian est de 4 cm et le 95e centile de 38,7 cm. 62 écarts dépassent 1 m, dont des points comparant le niveau du Rhône ou d’un passage bas au sommet du tablier. En affectant les niveaux inférieurs probables d’après les masques et l’écart d’altitude, 32 grands écarts subsistent. Ce second calcul est un diagnostic.
- Sous Courmont et à ses entrées, 12 cotes tenues hors de l’ajustement donnent un écart absolu médian de 2,8 cm, P95 de 9,9 cm et maximum de 11,2 cm. La trémie Gailleton n’a pas de cote de contrôle intérieure. Les [points cotés FPC](https://www.data.gouv.fr/datasets/points-cotes-au-sol-3d-de-la-metropole-de-lyon) proviennent d’un modèle de terrain lissé et d’axes de voies. Les écarts comparent deux produits géographiques.

## Reproduire sur un autre PC

Depuis la racine du projet, utiliser Python 3.13 et les bibliothèques SIG de [geo-requirements.txt](../Outils/geo-requirements.txt). Seuls NumPy, SciPy, Rasterio, laspy avec lazrs, pyproj, Shapely, requests, urllib3, Pillow et OpenCV sont nécessaires aux relevés. Les scripts ne dépendent d’aucun matériel graphique.

~~~powershell
$geo = ".\.venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $geo)) {
    $geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
}

# Inventaire local, sans transfert
& $geo -B Outils/releves/collecte.py

# Reprise par étapes. Cette commande récupère au plus deux fichiers manquants.
& $geo -B Outils/releves/collecte.py --fetch --limit 2 --max-mb 500

# Compléter et vérifier le pilote. Les dalles déjà présentes sont réutilisées.
& $geo -B Outils/releves/collecte.py --fetch --verify
if ($LASTEXITCODE -ne 0) { throw "Collecte incomplète" }

# Récupérer seulement les trois couches auxiliaires de voirie requises.
& $geo -B Outils/voirie/acquisition.py --fetch fpcpont fpcplandeau fpcpointcotesol
if ($LASTEXITCODE -ne 0) { throw "FPC incomplet" }

# section_mesuree.json doit accompagner les scripts du pont.
foreach ($etape in @("ortho", "mesurer", "ouvrages", "sol", "tremies", "controle", "coupe")) {
    & $geo -B -u "Outils/releves/$etape.py"
    if ($LASTEXITCODE -ne 0) { throw "Échec de $etape" }
}
~~~

Pour contrôler les sources déjà présentes, lancer `collecte.py --verify` hors ligne. `--index` relit uniquement les fiches et les index en ligne si `--fetch` est absent. Le plafond par exécution est de 4 200 Mo par défaut, au plus 5 000 Mo de nouveaux fichiers, avec 3 Go de réserve sur le volume. Une reprise continue à la dalle suivante après contrôle des fichiers achevés. Un flux interrompu doit reprendre depuis le début de la dalle. L’outil refuse un remplacement silencieux si le fournisseur modifie une dalle de référence.

### Tester une extension

Le lot ci-dessous recoupe deux dalles du pilote déjà disponibles. Les neuf tests incluent la concordance avec le grand rectangle, un téléchargement LAZ simulé, le plafond de volume, un flux tronqué, une redirection et une divergence d’empreinte.

~~~powershell
$zone = @(842869, 6519097, 842933, 6519161)
& $geo -B Outils/releves/collecte.py --zone @zone --verify
foreach ($etape in @("ortho", "mesurer", "ouvrages", "sol", "controle")) {
    & $geo -B -u "Outils/releves/$etape.py" --zone @zone
    if ($LASTEXITCODE -ne 0) { throw "Échec de $etape" }
}
& $geo -B Outils/releves/test_releves.py
~~~

Pour une zone nouvelle, changer les limites en mètres entiers et examiner d’abord le plan local. Les traitements acceptent jusqu’à 2 km² et 2,4 km de côté par lot. Les sources CC46 restent mutualisées dans `Donnees/releves`. Hors de la couverture FPC du pilote, exécuter `mesurer.py` puis `sol.py --terrain-seul` avec la même zone. Le résultat provisoire agrège les classes 2 et 9, sans traitement de pont ni d’emprise d’eau. Chaque nouveau pont doit être qualifié avant de produire un niveau roulable. Les trémies et la coupe sont propres au secteur pilote.

## Sources et crédits

Métropole de Lyon et CRAIG, travaux cofinancés par l’Union européenne via le FEDER. Données de la [campagne LiDAR Sintégra](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) et de [l’orthophotographie GEOFIT](https://www.data.gouv.fr/datasets/dalles-dorthophotographie-2023-de-la-metropole-de-lyon) sous Licence Ouverte 2.0. Le pilote correspond au millésime 2023. Les dalles extérieures peuvent relever aussi de 2024. La Métropole annonce 10 cm en XY pour la photographie et, pour le LiDAR, 20 cm en XY et 10 cm en Z. La résolution des grilles ne garantit pas cette précision après interpolation.

Le [service WFS de la Métropole](https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?service=WFS&version=2.0.0&request=GetCapabilities) fournit les index, les empreintes des ponts, les plans d’eau et les points cotés. Chaque fichier source possède une fiche locale avec date de récupération, URL, taille et empreinte. Les sources ont été récupérées le 19 décembre 2026. Les empreintes des entrées auxiliaires et des rasters sont consignées dans `controle.json`.
